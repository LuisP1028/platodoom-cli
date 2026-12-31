# Implementation Blueprint (Auto-Bridged Stage 2 for FS-050 Part 1 Run `20261231T163307-813-2aie`)

## FS-050 PART 1 OF 7 Governance, 12-Prompt Loader, Universal LLM Registry, 3-Tier Thinking & 3-Manifest Packaging Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`). Fail fast with structured actionable diagnostics; never silently drop requested thinking parameters and retry, never strip images to compile blind, never swallow provider HTTP 200 in-body errors, and never leak API keys/tokens into logs, status payloads, or project `.platodoom.json`.
- **STRICT PART 1 SCOPE ONLY (`platodoom/prompt_loader.py`, `platodoom/llm_providers.py`, 5 new `.md` prompts in `platodoom/films_prompts/`, `platodoom/config.py`, `package.json`, `bin/platodoom.mjs`, `platodoom/bundle.py` & Part 1 pytest suite):**
  1. **Dynamic 12-Prompt Loader & 5 Externalized Compiler Prompts (§3.1, B-02, EC-02):**
     - Create `platodoom/prompt_loader.py` loading any of the 12 canonical prompts from `<active_runtime_root>/platodoom/films_prompts/<name>.md` as raw UTF-8 text (zero YAML frontmatter, zero hardcoded fallback); missing/empty/unreadable file raises fail-fast `PromptFileMissingError` (`PROMPT_FILE_MISSING`) naming the filename and resolved path.
     - Create the 5 compiler `.md` prompt files in `platodoom/films_prompts/`: `minimax_h3_ref2va.md` (pure native audio only, 6-section Ref2VA, zero `<Audio N>`), `qwen_image_2_1_t2i.md` (third-person declarative, zero `<imageK>`, zero unquoted ratios/resolutions), `qwen_image_2_1_edit.md` (1-image imperative without `<image1>` vs multi-ref explicit `<image1>..<imageK>`), `character_swap_true_replace.md`, and `character_swap_refiner.md`. Verify all 12 prompts satisfy all 4 authoring invariants (zero examples, strictly affirmative phrasing, zero stopwatch guessing, channel-agnostic & species-/appearance-neutral).
  2. **Universal Provider-Agnostic LLM Registry & Runtime `"auto"` Resolution (§3.6.1, B-06, EC-01, EC-08):**
     - Create `platodoom/llm_providers.py` implementing Lane 1 HTTP APIs (`hf_router` at `https://router.huggingface.co/v1` defaulting to `Qwen/Qwen4-35B-A3B` at `"high"` effort; `openai_compat` accepting arbitrary `base_url`/`api_key`/`model_id` plus non-normative quick-fill presets for OpenRouter, OpenAI, xAI/Grok, Ollama, LM Studio, `llama.cpp`, MLX, Warm Colab Supervisor, Custom URL; `anthropic` at `https://api.anthropic.com/v1/messages`; `gemini` at `https://generativelanguage.googleapis.com/v1beta/models`) and Lane 2 local headless CLIs (`agy`, `claude`, `codex`, `gemini` auto-discovered on `PATH` without failing when absent; isolated `0o700` scratch dir, `stdin=DEVNULL`, `start_new_session=True`, `8.0 GiB` host-bounded Lane 2 concurrency `<= 2` default / hard max `<= 3`).
     - Implement exact runtime `"auto"` resolution: (1) local `agy` if executable on `PATH` -> `agy-local`; (2) else if `HF_TOKEN` configured -> HF Router `Qwen/Qwen4-35B-A3B` at `"high"`; (3) else highest-priority configured Lane 1 API or installed Lane 2 CLI; (4) else fail fast (`HTTP 503`, `NO_LLM_COMPILER_CONFIGURED`).
     - Implement universal secret redaction scrubbing `hf_`, `sk-`, `sk-ant-`, `sk-or-`, `xai-`, `AIza`, `ya29.`, `Bearer `, and any exact configured secret values across all errors, status payloads, and logs.
  3. **Canonical 3-Tier Thinking Capability, Live Probing, Wire Mapping & Extraction (§3.6.2, B-06, B-07, EC-03..EC-07, EC-18):**
     - Normalize operator intent (`default`, `off`, `minimal`, `low`, `medium`, `high`, `xhigh`, `max`) and cache per-model capability descriptors (`ttl <= 300 s`, refreshable).
     - Tier 1 live probes: HF Router `/v1/models` + `:provider` suffix stripping (`:featherless`->`featherless-ai`, `:fireworks`->`fireworks-ai`) for `/v1/models/{base_id}` + Hub `https://huggingface.co/api/models/{base_id}` (`pipeline_tag`, `gated`) whenever `architecture.input_modalities` is absent; reject `providers: []` or 0 `status=='live'` (`HF_ROUTER_MODEL_UNROUTABLE`) and missing pinned provider (`HF_ROUTER_PROVIDER_UNAVAILABLE`); send strictly ONE wire control (`reasoning_effort` OR `reasoning` object per provider `supported_parameters`, zero `chat_template_kwargs`), map `"off"`->`"none"` (fail fast if `mandatory: true`), cap explicit `max_tokens` strictly `<=` active/min eligible provider `max_completion_tokens` (or omit if unbounded); implement OpenRouter, Direct Anthropic (adaptive vs legacy `budget_tokens`, omit `temperature`/`top_p`/`top_k` when thinking active), xAI, Ollama (`POST /api/show`, emit `reasoning_effort: "none"`), LM Studio, `llama.cpp` (`/props`), Colab Supervisor (`/v1/models`), and `agy models` cache enforcing strict mutual exclusion (effort-suffixed `--model` XOR base `--model` + `--effort`, always `--print-timeout 0s`).
     - Tier 2 partial probe + family rules: Direct Gemini (`GET /v1beta/models/{id}`, 2.5 `thinkingBudget` vs 3+ `thinkingLevel`, never both, omit low `temperature` on thinking, exclude `part.thought == True` from visible JSON) & Direct OpenAI (`o`-series/`gpt-5*`, `max_completion_tokens`, omit `temperature`/`top_p`/`logprobs`, `/v1/responses` for reasoning+tools, unknown IDs default strictly to `"Model Default"`).
     - Tier 3 unprobed custom URLs / MLX (strict `"Model Default"` + opt-in wire override) & remaining CLIs (`claude`: `--effort`, strip `CLAUDE_CODE_EFFORT_LEVEL`, pair `--verbose` with `stream-json`; `codex`: `-c 'model_reasoning_effort="<lvl>"'` + `--skip-git-repo-check --ephemeral` + `--output-schema`; `gemini`: ephemeral `GEMINI_CLI_SYSTEM_SETTINGS_PATH` + Python schema validation).
     - Implement exclusive 5-channel reasoning extraction (`message.reasoning` > `message.reasoning_content` > `message.reasoning_details` > Anthropic `type=='thinking'` / Gemini `part.thought==True` > `<think>...</think>`), verbatim multi-turn opaque signature echoing (`signature`, `redacted_thinking`, `thoughtSignature`, `/v1/responses` reasoning items), HTTP 200 non-streaming & SSE error inspection, `COMPLETION_TRUNCATED_LENGTH` on empty-content length stop, and strict fail-fast `UNSUPPORTED_THINKING_EFFORT` / `THINKING_PARAM_REJECTED_BY_PROVIDER` / `VISION_NOT_SUPPORTED` / `TOOL_CALLING_UNSUPPORTED_BY_MODEL`.
  4. **Zero Arbitrary Compile Timeouts, Cancellable Async Job Engine, Fresh Defaults & 3-Manifest Packaging (§3.1, §3.6.3, B-01, B-08, EC-01, EC-02, EC-18):**
     - Build a reusable cancellable async compile job manager in `platodoom/llm_providers.py` (`compile_job_id`, states `queued|compiling|repairing|completed|failed|cancelled`, bounded TCP/TLS connect `<= 10s`, unbounded LLM read/stream timeout, active cancellation aborting HTTP sockets and killing Lane 2 POSIX process groups `os.killpg(pgid, SIGTERM)` -> `<= 3s` -> `SIGKILL` -> `<= 2s` reap + `0o700` scratch cleanup).
     - Update `platodoom/config.py` and `bin/platodoom.mjs`: fresh configs emit `compiler_backend: "auto"` uniformly (fixing `default_compiler_backend` key drift on `character-swap` while still reading legacy keys cleanly), `colab.max_concurrent_sessions: 1`, omit `batch.compile_timeout_sec`, remove legacy compile timeout constants from `config.py`, store all provider API keys strictly in `~/.platodoom/config.json` (`0o600` atomic write) reusing `auth.hf_token` & `films.gemini_api_key`, and strip all secret keys from project `.platodoom.json` (`_FORBIDDEN_PROJECT_SECRET_KEYS`).
     - Remove `"!platodoom/films_prompts/**"` from `package.json` and update `bin/platodoom.mjs` and `platodoom/bundle.py` (`RUNTIME_BUNDLE_MANIFEST`) identically with all 12 `.md` prompts, `platodoom/prompt_loader.py`, and `platodoom/llm_providers.py`.
  - **STRICTLY OUT OF SCOPE FOR PART 1 (DO NOT TOUCH):** Do NOT edit `LANGUAGE.md`, `platodoom/visual_styles.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/image_prompt_compiler.py`, `platodoom/image_studio.py`, `platodoom/character_swap.py`, `platodoom/batch_queue.py`, `platodoom/dialogue_assembler.py`, `platodoom/cli.py`, `platodoom/leases.py`, `platodoom/films_colab.py`, `platodoom/batch_orchestrator.py`, `platodoom/films.py`, `platodoom/gemini_compiler.py`, `platodoom/web_api.py`, `platodoom/voice_studio.py`, `curation/`, `scripts/`, `notebooks/`, `web/`, `server/`, `platodoom/afk/`, `platodoom/rsi/`, `.sandcastle/scan-plan-implement-fs050-part{2..7}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 1 files and pytest suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs050_part1_llm_providers_prompts_and_packaging.py` plus verify `node --check bin/platodoom.mjs`, `npm pack --dry-run` 3-manifest parity across `package.json`/`bin/platodoom.mjs`/`platodoom/bundle.py` (all 12 `.md` prompts + new modules included), `PROMPT_FILE_MISSING` fail-fast on missing prompt, all 4 prompt authoring invariants across all 12 `.md` files, fresh config defaults (`compiler_backend=='auto'`, `colab.max_concurrent_sessions==1`, no `batch.compile_timeout_sec`, `0o600` secret persistence & redaction), `live/local HTTP test server verification of HF Router (`Qwen/Qwen4-35B-A3B` `["xhigh","high","low","none"]`, `providers: []` -> `HF_ROUTER_MODEL_UNROUTABLE`, `:featherless`/`:fireworks` suffix stripping + Hub `/api/models/{base_id}` fallback, single wire control, `max_tokens` cap, HTTP 200 in-body/SSE errors, `COMPLETION_TRUNCATED_LENGTH`), Anthropic/Gemini/OpenAI/Ollama/LM Studio/llama.cpp/agy/claude/codex/gemini wire contracts & mutual-exclusion guards, and real POSIX subprocess-group cancellation (`0` orphan PIDs within `<= 5s`).

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_050.md`
- Primary-Source Reference Docs: `platodoom/films_prompts/README.md`, `docs/qwen_image_2_1_prompt_syntax_research.md`, `docs/voice_cloning_and_minimax_h3_research.md`
- Refined Specification & Codebase Map: `wayfinder/20261231T163307-813-2aie/refined-specification.md`, `wayfinder/20261231T163307-813-2aie/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261231T163307-813-2aie/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Module Contracts & Execution DAG — FS-050 Part 1 of 7 (`architecture-planner`)

**Run ID:** `20261231T163307-813-2aie`  
**Branch:** `agent/architecture-planner-20261231T163307-813-2aie`  
**Target Implementer (Single-Owner Stage 3):** `architecture-implementer` (zero worktree merge collisions)  
**Authoritative Inputs:**
- [refined-specification.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261231T163307-813-2aie/wayfinder/20261231T163307-813-2aie/refined-specification.md) (FS-050 Part 1 Governance + `functional_specification_050.md`)
- [codebase-map.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261231T163307-813-2aie/wayfinder/20261231T163307-813-2aie/codebase-map.md)
- [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261231T163307-813-2aie/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)
- `RULE[user_global]` (First-Principles Modeling, Root-Cause Architectural Ownership, Fail Fast, Runtime Reality Verification)

---

## 1. Executive Scope Reconciliation & Strict Partition Boundaries

### 1.1 Resolution of Module Naming & Consolidation (`refined-specification.md` vs `codebase-map.md`)
To eliminate all ambiguity before Stage 3 implementation, the governing FS-050 Part 1 contract in `refined-specification.md` takes authoritative precedence over preliminary naming in `codebase-map.md`:

| Concern | `codebase-map.md` Draft Name | **Authoritative Part 1 Architecture** | Rationale |
|---|---|---|---|
| Dynamic 12-Prompt Loader | `platodoom/films_prompts_loader.py` | **`platodoom/prompt_loader.py`** | Mandated verbatim across `refined-specification.md` Roster & Packaging specs; avoids path bloat and aligns Parts 2..7 imports. |
| Cancellable Async Compile Job Engine | Separate `platodoom/compile_jobs.py` | **Consolidated inside `platodoom/llm_providers.py`** | Mandated verbatim in `refined-specification.md` §4 ("Build a reusable cancellable async compile job manager in `platodoom/llm_providers.py`"), keeping the exact 2 new Python modules in `RUNTIME_BUNDLE_MANIFEST`. |
| `RUNTIME_BUNDLE_MANIFEST` Parity Count | `199` (`184 + 12 + 3`) | **`198` (`184 + 12 + 2`)** | `184` existing + `12` canonical `.md` prompts (`platodoom/films_prompts/*.md`) + `2` new Python modules (`platodoom/llm_providers.py`, `platodoom/prompt_loader.py`) = **`198`**, identical 1:1 in `platodoom/bundle.py` and `bin/platodoom.mjs`, and 100% covered by `package.json` (`npm pack --dry-run`). |

### 1.2 Strict Part 1 File Ownership vs. Deferred Parts 2..7 Boundaries

**Authorized Part 1 Application Files (Owned Solely by `architecture-implementer`):**
1. **New Externalized Compiler Prompts (5 files in `platodoom/films_prompts/`):**
   - `platodoom/films_prompts/minimax_h3_ref2va.md`
   - `platodoom/films_prompts/qwen_image_2_1_t2i.md`
   - `platodoom/films_prompts/qwen_image_2_1_edit.md`
   - `platodoom/films_prompts/character_swap_true_replace.md`
   - `platodoom/films_prompts/character_swap_refiner.md`
2. **New Pure-Stdlib Runtime Modules (2 files):**
   - `platodoom/prompt_loader.py`
   - `platodoom/llm_providers.py`
3. **Modified Existing Packaging & Configuration Files (4 primary + 2 surgical root-cause parity files):**
   - `package.json` (remove `"!platodoom/films_prompts/**"`)
   - `platodoom/config.py` (fresh defaults, omit `batch.compile_timeout_sec`, recursive `_FORBIDDEN_PROJECT_SECRET_KEYS` stripping, `0o600` secret detection, `get_user_config_value` `UnboundLocalError` fix, `llm_providers` config schema)
   - `bin/platodoom.mjs` (`198`-entry `RUNTIME_BUNDLE_MANIFEST`, fresh `defaultCfg`: `colab.max_concurrent_sessions: 1`, omit `batch.compile_timeout_sec`, `compiler_backend: "auto"` uniformly including fixing `character-swap` `default_compiler_backend` drift)
   - `platodoom/bundle.py` (`198`-entry `RUNTIME_BUNDLE_MANIFEST` identical 1:1 to `bin/platodoom.mjs`, docstring update)
   - `src/index.mjs` *(1-line root-cause parity fix, outside DO NOT TOUCH list)*: `colab.max_concurrent_sessions: 3` → `1` so Node SDK `resolvePlatoConfig()` never drifts from `config.py` / `bin/platodoom.mjs`.
   - `platodoom/security.py` *(targeted root-cause redaction parity fix, outside DO NOT TOUCH list)*: add `xai-`, `sk-or-`, and new provider secret field names (`openrouter_api_key`, `xai_api_key`, `custom_api_key`, `llm_api_key`, `provider_api_key`) to `_INLINE_TOKEN_PATTERNS`, `_UNREDACTED_SECRET_CANARY_PATTERNS`, `SECRET_ENDPOINT_KEYS`, and `DISPLAY_SECRET_FIELD_NAMES`. (Note: `platodoom/llm_providers.py` ALSO carries a complete self-contained secret redactor so redaction has defense-in-depth.)
4. **Test Files:**
   - **New comprehensive Part 1 verification suite:** `tests/test_fs050_part1_llm_providers_prompts_and_packaging.py`
   - **Updated legacy test assertions (11 files):**
     - `10` files asserting `len(RUNTIME_BUNDLE_MANIFEST) == 184` → `198` (`test_fs015_local_control_plane.py:130`, `test_fs026_part1_afk_foundation.py:1432`, `test_fs026_part2_afk_factory_e2e.py:704`, `test_fs032_part1_manual_colab_launch.py:440`, `test_fs032_part2_engine_native_sizing.py:310`, `test_fs037_part1_image_studio_engine.py:1562`, `test_fs041_part1_voice_studio_contracts_and_store.py:1595`, `test_fs041_part2_colab_voice_notebook.py:2117`, `test_fs043_part2_dialogue_timeline_and_compiler.py:1721`, `test_fs047_part1_compiler_acoustics_and_dialogue_guards.py:1293`).
     - `1` file asserting `cfg["batch"]["compile_timeout_sec"] == 45.0` → `"compile_timeout_sec" not in cfg["batch"]` (`test_batch_storage_and_compiler.py:775`).

**STRICTLY DEFERRED TO PARTS 2..7 (DO NOT EDIT IN PART 1):**
`LANGUAGE.md`, `platodoom/visual_styles.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/image_prompt_compiler.py`, `platodoom/image_studio.py`, `platodoom/character_swap.py`, `platodoom/batch_queue.py`, `platodoom/dialogue_assembler.py`, `platodoom/cli.py`, `platodoom/leases.py`, `platodoom/films_colab.py`, `platodoom/batch_orchestrator.py`, `platodoom/films.py`, `platodoom/gemini_compiler.py`, `platodoom/web_api.py`, `platodoom/voice_studio.py`, `curation/`, `scripts/`, `notebooks/`, `web/`, `server/`, `platodoom/afk/`, `platodoom/rsi/`, `.sandcastle/scan-plan-implement-fs050-part{2..7}.mts`, stock `.sandcastle/*.md`.

*(Zero cross-part regressions verified in `codebase-map.md` §5.3: `channels.py:8121` gracefully maps `"auto"` until Part 2; `batch_orchestrator.py:169` & `web_api.py:2568,2908` use `.get("compile_timeout_sec", 45.0)` until Part 7; inline prompt constants stay untouched in `episode_compiler.py`/`image_prompt_compiler.py`/`character_swap.py` until Part 2 switches them to `platodoom/prompt_loader.py`.)*

---

## 2. First-Principles Physical & Operational Budget Model

Every architectural decision in Part 1 is derived from measured workstation and protocol constraints:

1. **100% Pure Python Standard Library Constraint:**
   - Verified runtime fact (`codebase-map.md` §2.2): system `python3` and `~/.platodoom/venv/bin/python3` (`python3.14`) lack `httpx`, `requests`, `urllib3`, `google.genai`, `yaml`, and `pydantic`. Existing cold-import tests (`test_fs047_part1_compiler_acoustics_and_dialogue_guards.py:1296`) enforce `0` eager heavy imports (`numpy`, `scipy`, `torch`, `PIL`, `librosa`, `soundfile`, `google`) and `<= 500 ms` cold import.
   - **Architectural Enforcement:** Both `platodoom/prompt_loader.py` and `platodoom/llm_providers.py` MUST use **100% Python stdlib** (`http.client`, `ssl`, `socket`, `urllib.parse`, `subprocess`, `signal`, `errno`, `threading`, `tempfile`, `shutil`, `json`, `re`, `os`, `pathlib`, `time`, `base64`, `mimetypes`, `secrets`, `dataclasses`, `typing`, `copy`). Expected cold import time: `<= 30 ms`.
2. **HTTP Socket Physics (Bounded Connect + Unbounded LLM Read + Instant Cancellation):**
   - `urllib.request.urlopen(timeout=...)` conflates TCP/TLS connect and read timeouts and exposes no socket abort handle for active cancellation.
   - **Architectural Enforcement:** Implement a pure-stdlib `http.client.HTTPSConnection` / `HTTPConnection` transport (`_StdlibHttpTransport`):
     1. Connect with bounded `timeout = 10.0 s` (`CONNECT_TIMEOUT_SEC = 10.0`, probes `<= 8.0 s`).
     2. Register an immediate socket abort hook on `CancellationToken` (`sock.shutdown(socket.SHUT_RDWR)` + `conn.close()`).
     3. Immediately after TCP/TLS connect completes on LLM generation calls, invoke `conn.sock.settimeout(None)` so deep `"high"`/`"xhigh"` reasoning streams run with **zero arbitrary read/wall-clock cutoff** while still aborting in `< 50 ms` when `CancellationToken.cancel()` fires.
     4. For SSE responses (`Content-Type: text/event-stream`), read line-by-line via `resp.readline()` inspecting every chunk for in-body errors and cancellation before accumulating text/reasoning/signatures.
3. **Host RAM Ceiling (`8.0 GiB`) & Lane Concurrency Bounds:**
   - Verified workstation measurement: `8.0 GiB` total RAM; cold `agy --version` alone allocates `138.9 MiB` RSS; live CLI agents allocate `250–450 MiB` each.
   - **Architectural Enforcement:** Enforce bounded module-level `threading.BoundedSemaphore` pools:
     - Lane 2 Local Headless CLIs (`agy`, `claude`, `codex`, `gemini`): default **`2`**, hard ceiling **`3`** (`min(3, max(1, configured))`), bounding peak CLI RAM to `<= ~1.35 GiB` even under burst load.
     - Lane 1 HTTP APIs: default **`4`** (configurable).
     - Local single-GPU servers (`ollama`, `lmstudio`, `llamacpp`, `mlx`, `colab_supervisor`): default **`2`**.
4. **POSIX Process-Group Cancellation Budget (`<= 5.0 s`, `0` Orphan PIDs):**
   - All Lane 2 CLIs spawn with `stdin=subprocess.DEVNULL`, `start_new_session=True` (`pgid == proc.pid`), isolated `cwd=<0o700 scratch dir>`.
   - On `CancellationToken.cancel()`, execute `os.killpg(pgid, signal.SIGTERM)` → poll `0.05 s` up to `<= 3.0 s` grace → if alive, `os.killpg(pgid, signal.SIGKILL)` → poll/reap up to `<= 2.0 s` (reaping zombies via `os.waitpid(-pgid, os.WNOHANG)` and handling macOS `EPERM` on zombie session leaders cleanly, matching `platodoom/afk/process_groups.py` without importing `platodoom.afk.state`) → immediately delete `0o700` scratch dir. Total worst-case teardown `<= 5.0 s`, `0` leaked child or grandchild PIDs.
5. **Disk Read & Capability Probe Latency:**
   - Prompt files range `0.3–9 KiB`; uncached UTF-8 disk reads in `prompt_loader.py` cost `< 0.2 ms` (`O(file_bytes)`) while ensuring runtime deletions fail fast immediately with `PROMPT_FILE_MISSING`.
   - Capability descriptors cache in memory with `ttl_sec <= 300.0` (refreshable via `refresh=True`); probe calls enforce bounded HTTP/CLI timeouts (`5.0–8.0 s`, warm Colab discovery `<= 0.8 s`).

---

## 3. End-to-End System Architecture & Dataflow

```mermaid
flowchart TD
    subgraph Packaging["3-Manifest Packaging & Fresh Workspace Defaults"]
        PKG["package.json<br/>(ships platodoom/films_prompts/)"]
        MJS["bin/platodoom.mjs<br/>(198-entry manifest + auto/1-GPU defaults)"]
        BND["platodoom/bundle.py<br/>(198-entry manifest + digest parity)"]
        CFG["platodoom/config.py<br/>(5-level config, 0o600 secrets,<br/>recursive .platodoom.json strip)"]
        IDX["src/index.mjs<br/>(colab.max_concurrent_sessions=1)"]
        SEC["platodoom/security.py<br/>(xai-/sk-or- + provider key scrubbing)"]
    end

    subgraph Prompts["Dynamic 12-Prompt Markdown Subsystem"]
        DIR["platodoom/films_prompts/<br/>7 Director .md + 5 Compiler .md"]
        PL["platodoom/prompt_loader.py<br/>(PLATODOOM_RUNTIME_ROOT -> raw UTF-8<br/>fail-fast PROMPT_FILE_MISSING)"]
        DIR --> PL
    end

    subgraph Providers["platodoom/llm_providers.py — Universal LLM & Async Compile Engine"]
        AUTO["Runtime 'auto' Resolver<br/>1. agy on PATH -> agy-local<br/>2. HF_TOKEN -> hf_router Qwen4 @ high<br/>3. Configured API / Installed CLI<br/>4. 503 NO_LLM_COMPILER_CONFIGURED"]
        CRED["Credential Store & Redactor<br/>(reuses auth.hf_token & films.gemini_api_key;<br/>0o600 ~/.platodoom/config.json;<br/>scrubs hf_/sk-/sk-ant-/sk-or-/xai-/AIza/ya29./Bearer)"]
        PROBE["3-Tier Capability Prober & Cache<br/>(TTL <= 300s, refreshable)<br/>Tier 1: HF+Hub, OpenRouter, Anthropic, xAI,<br/>Ollama, LM Studio, llama.cpp, Colab, agy<br/>Tier 2: Gemini, OpenAI<br/>Tier 3: Custom/MLX, claude/codex/gemini CLI"]
        PRE["Pre-Flight Guard & Wire Builders<br/>(VISION_NOT_SUPPORTED, TOOL_CALLING_UNSUPPORTED,<br/>UNSUPPORTED_THINKING_EFFORT, strict single control,<br/>max_tokens cap, agy suffix XOR --effort)"]
        EXEC["Dual-Lane Bounded Execution<br/>Lane 1: Stdlib http.client (connect<=10s, read=None)<br/>Lane 2: 0o700 scratch + start_new_session (conc<=2..3)"]
        EXT["5-Channel Reasoning Extractor,<br/>Opaque Signature Passthrough,<br/>HTTP 200 Error & Truncation Guard"]
        JOBS["CompileJobManager + CancellationToken<br/>(queued|compiling|repairing|completed|failed|cancelled;<br/>instant socket abort + PGID SIGTERM->3s->SIGKILL->2s)"]

        AUTO --> PROBE
        CRED --> AUTO
        CRED --> PROBE
        CRED --> EXEC
        PROBE --> PRE
        PRE --> EXEC
        EXEC --> EXT
        JOBS --> EXEC
        JOBS --> CRED
    end

    subgraph Callers["Downstream Callers (Wired in Parts 2..7 — Read-Only in Part 1)"]
        C1["episode_compiler.py / character_swap.py"]
        C2["image_prompt_compiler.py"]
        C3["Parallel Director Production Room"]
        C4["web_api.py / gemini_compiler.py / films.py"]
    end

    MJS -.syncs 198 files.-> DIR
    BND -.syncs 198 files.-> DIR
    CFG --> CRED
    SEC -.defense-in-depth.-> CRED
    PL --> C1
    PL --> C2
    PL --> C3
    JOBS --> C1
    JOBS --> C2
    JOBS --> C3
    JOBS --> C4
```

### 3.1 Critical Dataflows Mapped End-to-End

1. **Packaging & Fresh Workspace Bootstrap Dataflow:**
   - `npm pack` reads `package.json` (`"files"` includes `"platodoom/"`, no `"!platodoom/films_prompts/**"`), bundling all 12 `.md` prompts and both new Python modules.
   - `bin/platodoom.mjs` and `platodoom/bundle.py` hash the exact same `198`-entry ordered `RUNTIME_BUNDLE_MANIFEST` (`${rel}:${buf.length}\0` + bytes → SHA-256 hex `[:16]`) to sync `<workspace>/.platodoom/runtime/` and export `PLATODOOM_RUNTIME_ROOT`.
   - On fresh workspace creation, both `bin/platodoom.mjs` and `platodoom/config.py` write `0o600` `config.json` with `colab.max_concurrent_sessions: 1`, `films.channels.knightcore.compiler_backend: "auto"`, `films.channels["character-swap"].compiler_backend: "auto"` (zero `default_compiler_backend` drift), `llm_providers` defaults, and **zero `batch.compile_timeout_sec`**.
2. **Dynamic 12-Prompt Loading Dataflow:**
   - Caller calls `load_prompt("minimax_h3_ref2va.md", env=env)` → `prompt_loader.py` resolves `PLATODOOM_RUNTIME_ROOT` (falling back to package root) → validates filename against path traversal (`..`, `/`, `\`) → reads `<root>/platodoom/films_prompts/<name>` directly from disk as strict UTF-8 → verifies non-empty and zero YAML frontmatter → returns raw text. Any missing, unreadable, or empty file raises `PromptFileMissingError` (`code="PROMPT_FILE_MISSING"`) naming both `filename` and `resolved_path`.
3. **LLM Invocation & 3-Tier Thinking Dataflow:**
   - Caller invokes `invoke_llm_structured_json(...)` (synchronously or inside `CompileJobManager.submit(...)`).
   - Step 1: Resolve backend/provider (`"auto"` 4-step cascade or explicit Lane 1 / Lane 2 provider + preset) and credentials (`0o600` `~/.platodoom/config.json` / env vars; `auth.hf_token` & `films.gemini_api_key` reused directly).
   - Step 2: Resolve `ModelCapabilityDescriptor` via `probe_model_capabilities(...)` using `<= 300 s` TTL cache (Tier 1 live probe, Tier 2 partial probe + family rules, or Tier 3 unprobed manual default).
   - Step 3: Run `validate_preflight_capabilities(...)` — fail fast on `VISION_NOT_SUPPORTED`, `TOOL_CALLING_UNSUPPORTED_BY_MODEL`, or `UNSUPPORTED_THINKING_EFFORT` before touching the network/CLI.
   - Step 4: Build provider-specific wire payload or CLI command via pure builder functions enforcing every protocol invariant (strictly 1 HF wire control, HF `max_tokens` ceiling clamp, Anthropic/Gemini/OpenAI sampling omission when thinking active, OpenAI `/v1/responses` routing for reasoning + tools, Ollama `reasoning_effort: "none"`, `agy` effort-suffixed `--model` XOR `--effort` + `--print-timeout 0s`, `claude` env strip + `--verbose`, `codex` `--skip-git-repo-check --ephemeral --output-schema`, `gemini` ephemeral `GEMINI_CLI_SYSTEM_SETTINGS_PATH`).
   - Step 5: Execute under lane concurrency semaphore (`<= 2..3` CLI / `<= 4` API) with `CancellationToken` wired to socket/PGID/scratch dir and unbounded generation read deadline.
   - Step 6: Inspect HTTP status & HTTP `200` in-body/SSE errors (`PROVIDER_AUTH_ERROR`, `THINKING_PARAM_REJECTED_BY_PROVIDER`, `PROVIDER_IN_BODY_ERROR`) → extract reasoning via exclusive 5-channel precedence → preserve opaque multi-turn signatures verbatim → detect empty-content length truncation (`COMPLETION_TRUNCATED_LENGTH`) → parse & validate structured JSON (`validate_json_against_schema`) → return scrubbed `LLMInvocationResult`.
4. **Cancellable Async Compile Job Dataflow:**
   - `CompileJobManager.submit(worker_fn, ...)` mints `compile_job_id`, initializes `CancellationToken` + event buffer (`state="queued"`), and starts background thread transitioning `queued` → `compiling` → (`repairing`) → `completed | failed | cancelled`.
   - `cancel_job(compile_job_id)` invokes `cancel_token.cancel()` immediately aborting active `http.client` socket or terminating Lane 2 POSIX process group (`SIGTERM` → `<= 3 s` → `SIGKILL` → `<= 2 s` reap) + deleting `0o700` scratch dirs + emitting scrubbed `"cancelled"` event.

---

## 4. Discrete Modules, Exact Contracts & Data Structures

### 4.1 Module 1: 5 Extracted Externalized Compiler Prompts (`platodoom/films_prompts/*.md`)

All 5 files MUST be raw UTF-8 Markdown (zero YAML frontmatter, zero commentary, trailing newline) obeying all 4 universal prompt authoring invariants: **(1) zero examples / sample lists (`"such as"`, `"for example"`, `"e.g."`), (2) strictly affirmative phrasing (zero prohibitive negatives `"do not"`, `"never"`, `"avoid"`, `"must not"`, `"don't"`, `"forbid"`), (3) zero stopwatch guessing, and (4) channel-agnostic & species-/appearance-neutral**.

| File | Read-Only Source Reference | Required JSON Schema Contract | Exact Authoring Polish on Extraction |
|---|---|---|---|
| `platodoom/films_prompts/minimax_h3_ref2va.md` | `platodoom/episode_compiler.py:151-199` | 7 keys: `subject_definitions` (`str[]`), `summary` (`str`), `retention_analysis` (`str[]`), `style_opening` (`str`), `detailed_description` (`str`), `overall_soundscape` (`str`), `non_diegetic_music` (`str`). Pure native audio ONLY (zero `<Audio N>`). | (1) Replace `"appearance, anatomy, attire, and setting details"` → `"appearance, form, markings, coverings, and setting details"`. (2) Replace `"using compound IDs such as (S1,S2) when multiple speakers vocalize simultaneously"` → `"combining co-speaking IDs inside one comma-separated parenthesized group when multiple speakers vocalize simultaneously"`. (3) Preserve exact two-bucket World-Delta rules (`ALREADY VISIBLE ON ATTACHED REFERENCE` vs `OCCURS IN THIS SHOT`), pinned keyframe phrases, locked retention markers, 6-key `SPEAKER VOICE PROFILES`, and exact off-screen syntax: `says in an off-screen voiceover: <d>[Language] ...</d> while on-screen characters' lips remain closed.` |
| `platodoom/films_prompts/qwen_image_2_1_t2i.md` | `platodoom/image_prompt_compiler.py:73-88` | 3 keys: `rewritten_prompt` (`str`), `wh_ratio` (`str`), `ratio_follow` (`""`). | Preserve verbatim third-person declarative observer voice, single continuous paragraph (multi-paragraph strictly for multi-panel/multi-card layouts), opening/spatial/craft/visible-text/lighting rules, and canvas sizing strictly in `wh_ratio` (`ratio_follow: ""`, zero `<imageK>` tags or unquoted ratios/resolutions in prose). Already obeys all 4 invariants cleanly. |
| `platodoom/films_prompts/qwen_image_2_1_edit.md` | `platodoom/image_prompt_compiler.py:90-108` | 3 keys: `rewritten_prompt` (`str`, single-line), `wh_ratio` (`str`), `ratio_follow` (`"<image1>".."<imageN>"` or `""`; mutually exclusive with `wh_ratio`). | (1) Replace `"using role nouns such as the image, the subject, the object, or the background"` → `"using plain descriptive role nouns for the visible canvas and elements"`. (2) Replace `"For new-scene compositions with no base canvas"` → `"For new-scene compositions placing referenced elements into a newly constructed unified scene"`. (3) Preserve single-image (`N == 1`, imperative action verb, zero `<image1>` in prose, concise abstract preservation clause, `ratio_follow: "<image1>"`) vs multi-image (`N == 2..10`, exact lowercase zero-space `<image1>..<imageN>`, explicit per-slot roles). |
| `platodoom/films_prompts/character_swap_true_replace.md` | `platodoom/character_swap.py:868-872` | 1 key: `prompt` (`str`). | Polish `"reference character"` → `"reference subject"` for complete species neutrality; preserve 1–2 clear, natural, affirmative sentences replacing targeted subject in `<Video 1>` with `<Picture 1>`. |
| `platodoom/films_prompts/character_swap_refiner.md` | `platodoom/character_swap.py:883-891` | 8 keys: `lead_line`, `subject_1_def`, `subject_2_def`, `video_1_def`, `summary`, `detailed_description`, `overall_soundscape`, `non_diegetic_music`. | Polish `"body mechanics, gestures, gaze, expressions, mouth motion"` → `"movement mechanics, gestures, gaze, expressions, vocal articulation"` for full species neutrality; preserve 6-section `[video editing + reference generation]`, `<Video 1>`, `<Picture 1>`, `<Subject 1>` retention marker alignment, `<Subject 2>` environment preservation, `<Video 1>` audio preservation (or silence), and zero `r34l1sm`. |

*(Also verify in Stage 3 tests that all 7 existing Director prompts `00_scene_marker.md`..`05c_asset_visual_brief.md` pass `audit_prompt_invariants()` alongside the 5 new compiler prompts = all 12 verified.)*

---

### 4.2 Module 2: `platodoom/prompt_loader.py` (New Pure-Stdlib Module)

**Dependencies:** 100% Python stdlib (`os`, `pathlib`, `re`, `typing`). Zero imports from any other `platodoom.*` module (Layer 0 leaf module — guarantees zero circular imports and `< 5 ms` cold import).

**Constants & Types:**
- `PROMPT_FILE_MISSING_CODE: str = "PROMPT_FILE_MISSING"`
- `CANONICAL_DIRECTOR_PROMPTS: Tuple[str, ...]` = 7 filenames (`00_scene_marker.md`, `01_screenwriter.md`, `02_entity_finder.md`, `04_shot_director.md`, `05a_subject_visual_brief.md`, `05b_setting_visual_brief.md`, `05c_asset_visual_brief.md`).
- `CANONICAL_COMPILER_PROMPTS: Tuple[str, ...]` = 5 filenames (`minimax_h3_ref2va.md`, `qwen_image_2_1_t2i.md`, `qwen_image_2_1_edit.md`, `character_swap_true_replace.md`, `character_swap_refiner.md`).
- `CANONICAL_FILMS_PROMPTS: Tuple[str, ...] = CANONICAL_DIRECTOR_PROMPTS + CANONICAL_COMPILER_PROMPTS` (12 total).
- `class PromptFileMissingError(RuntimeError)`:
  - Attributes: `code: str = "PROMPT_FILE_MISSING"`, `status_code: int = 500`, `filename: str`, `resolved_path: str`, `reason: str`, `details: Dict[str, Any]`.
  - Message ALWAYS includes `[PROMPT_FILE_MISSING]`, exact `filename`, exact `resolved_path`, and `reason`.
  - Method `to_dict() -> Dict[str, Any]`.

**Functions & Exact Responsibilities:**
1. `resolve_active_runtime_root(runtime_root: Optional[Path | str] = None, env: Optional[Mapping[str, str]] = None) -> Path`
   - Precedence: explicit `runtime_root` → `eff_env["PLATODOOM_RUNTIME_ROOT"]` → `Path(__file__).resolve().parent.parent`.
2. `resolve_films_prompts_dir(runtime_root: Optional[Path | str] = None, env: Optional[Mapping[str, str]] = None) -> Path`
   - Returns `resolve_active_runtime_root(runtime_root=runtime_root, env=env) / "platodoom" / "films_prompts"`.
3. `normalize_prompt_filename(name: str, *, require_canonical: bool = False) -> str`
   - Strips whitespace; appends `.md` if caller passed bare stem (e.g. `"minimax_h3_ref2va"` → `"minimax_h3_ref2va.md"`).
   - Rejects empty strings, null bytes, `/`, `\`, `..`, leading dots, or non-`.md` names by raising `PromptFileMissingError`.
   - If `require_canonical=True` and name not in `CANONICAL_FILMS_PROMPTS`, raises `PromptFileMissingError`.
4. `load_prompt(name: str, *, runtime_root: Optional[Path | str] = None, env: Optional[Mapping[str, str]] = None, require_canonical: bool = False) -> str`
   - Resolves `prompts_dir` and `target = (prompts_dir / filename).resolve()`.
   - Verifies containment: `target.parent == prompts_dir.resolve()` (fail-fast `PromptFileMissingError` on traversal/symlink escape).
   - Reads directly from disk on every invocation (zero stale caching; zero inline fallback strings).
   - Fails fast with `PromptFileMissingError` if file does not exist, is not a regular file, fails `OSError`/`UnicodeDecodeError`, is empty/whitespace-only, or opens with YAML frontmatter (`---\n` / `---\r\n`).
   - Returns raw UTF-8 prompt string stripped only of trailing newline normalization as needed (preserving exact internal Markdown formatting).
5. `load_films_prompt` — direct alias for `load_prompt` (for ergonomics across downstream callers).
6. `load_all_films_prompts(*, runtime_root: Optional[Path | str] = None, env: Optional[Mapping[str, str]] = None) -> Dict[str, str]`
   - Loads all 12 `CANONICAL_FILMS_PROMPTS`; raises `PromptFileMissingError` on first missing/invalid file.
7. `verify_all_films_prompts_present(*, runtime_root: Optional[Path | str] = None, env: Optional[Mapping[str, str]] = None) -> Dict[str, Any]`
   - Inspects all 12 canonical files; returns `{"ok": bool, "prompts_dir": str, "present": List[str], "missing": List[Dict[str, str]], "count": int, "expected_count": 12}`.
8. `audit_prompt_invariants(text: str, *, filename: str = "") -> List[Dict[str, str]]`
   - Deterministic linter checking: (a) non-empty UTF-8 & zero YAML frontmatter, (b) zero example phrases (`\b(?:such as|for example|e\.g\.|i\.e\.)\b`), (c) zero prohibitive negative directives (`\b(?:do not|don't|never|avoid|must not|should not|forbid|prohibit)\b`), (d) zero stopwatch guessing (`\b(?:words per second|seconds per word|syllables per second|wpm)\b`). Returns list of violations (`[]` = clean).

---

### 4.3 Module 3: `platodoom/llm_providers.py` (New Pure-Stdlib Universal Provider, 3-Tier Thinking & Async Compile Job Engine)

**Dependencies:** 100% Python stdlib + `platodoom.config` (`load_user_config`, `save_user_config`, `resolve_platodoom_config`). Optionally delegates to `platodoom.security.redact_secrets_strict` inside a lazy `try/except` while keeping its own full redactor self-contained. Lazily imports `scripts.provision_colab_serving.discover_warm_colab_endpoints` ONLY when the `colab_supervisor` preset is explicitly probed.

#### 4.3.1 Data Structures & Error Taxonomy
- **`LLMProviderError(RuntimeError)`:**
  - Fields: `code: str`, `message: str` (scrubbed), `status_code: int`, `provider_id: Optional[str]`, `model_id: Optional[str]`, `retryable: bool`, `details: Dict[str, Any]` (scrubbed).
  - Canonical error codes: `NO_LLM_COMPILER_CONFIGURED` (`503`), `UNKNOWN_LLM_PROVIDER` (`400`), `HF_ROUTER_MODEL_UNROUTABLE` (`422`), `HF_ROUTER_PROVIDER_UNAVAILABLE` (`503`), `HF_MODEL_GATED_ACCESS_DENIED` (`403`), `VISION_NOT_SUPPORTED` (`422`), `TOOL_CALLING_UNSUPPORTED_BY_MODEL` (`422`), `UNSUPPORTED_THINKING_EFFORT` (`400`), `THINKING_PARAM_REJECTED_BY_PROVIDER` (`400`/`422`), `COMPLETION_TRUNCATED_LENGTH` (`502`), `PROVIDER_AUTH_ERROR` (`401`/`402`/`403`), `PROVIDER_IN_BODY_ERROR` (`502`), `LLM_REQUEST_CANCELLED` (`499`), `PROVIDER_TRANSPORT_ERROR` (`502`/`503`), `CLI_EXECUTION_ERROR` (`502`), `SCHEMA_VALIDATION_ERROR` (`422`).
- **`@dataclass(frozen=True) class ResolvedProvider`:**
  - `provider_id: str` (`"hf_router" | "openai_compat" | "anthropic" | "gemini" | "agy_local" | "claude_cli" | "codex_cli" | "gemini_cli"`)
  - `backend_alias: str` (e.g. `"agy-local"`, `"hf-router"`, `"gemini"`, `"anthropic"`, `"openai-compat"`, `"claude-cli"`, `"codex-cli"`, `"gemini-cli"`)
  - `lane: str` (`"api" | "cli"`)
  - `preset_id: Optional[str]` (`"openrouter" | "openai" | "xai" | "ollama" | "lmstudio" | "llamacpp" | "mlx" | "colab_supervisor" | "custom" | None`)
  - `base_url: Optional[str]`
  - `model_id: Optional[str]`
  - `default_thinking: str` (`"default"` or `"high"` for HF Router default)
  - `executable_path: Optional[str]` (for Lane 2 CLIs)
  - `resolution_reason: str`
- **`@dataclass(frozen=True) class ModelCapabilityDescriptor`:**
  - `provider_id: str`, `preset_id: Optional[str]`, `model_id: str`, `base_model_id: str`, `pinned_provider: Optional[str]`, `routing_policy: Optional[str]`, `tier: int` (`1 | 2 | 3`), `supports_thinking: bool`, `control_kind: str` (`"none" | "toggle" | "effort" | "budget" | "manual"`), `mandatory: bool`, `supported_efforts: Tuple[str, ...]`, `default_effort: Optional[str]`, `wire_control: str`, `supported_parameters: Tuple[str, ...]`, `supports_vision: Optional[bool]`, `supports_tools: Optional[bool]`, `max_completion_tokens: Optional[int]`, `gated: Optional[bool]`, `pipeline_tag: Optional[str]`, `live_providers: Tuple[Dict[str, Any], ...]`, `agy_effort_slug_map: Dict[str, str]`, `probed_at: float`, `ttl_sec: float` (`<= 300.0`), `raw_probe_source: str`.
  - Method `to_dict() -> Dict[str, Any]` (JSON-serializable, UI-ready).
- **`@dataclass class ExtractedResponse`:**
  - `content: str` (visible text with reasoning stripped), `reasoning: str`, `reasoning_channel: Optional[str]` (`"message.reasoning" | "message.reasoning_content" | "message.reasoning_details" | "structured_thinking_block" | "think_tag_fallback" | None`), `tool_calls: List[Dict[str, Any]]`, `opaque_turn_state: Dict[str, Any]`, `finish_reason: Optional[str]`, `usage: Dict[str, Any]`.
- **`@dataclass class LLMInvocationResult`:**
  - `ok: bool`, `provider_id: str`, `preset_id: Optional[str]`, `model_id: str`, `lane: str`, `thinking_requested: str`, `thinking_applied: Optional[str]`, `wire_control_used: str`, `content: str`, `parsed_json: Optional[Any]`, `reasoning: str`, `reasoning_channel: Optional[str]`, `tool_calls: List[Dict[str, Any]]`, `opaque_turn_state: Dict[str, Any]`, `finish_reason: Optional[str]`, `usage: Dict[str, Any]`, `elapsed_ms: float`, `descriptor: ModelCapabilityDescriptor`.
  - Method `to_dict() -> Dict[str, Any]`.

#### 4.3.2 Universal Secret Redaction & Credential Management Functions
1. `collect_configured_secrets(*, config=None, env=None, extra_secrets=()) -> Tuple[str, ...]`
   - Gathers every non-empty secret value from `env` (`PLATODOOM_HF_TOKEN`, `HF_TOKEN`, `HUGGING_FACE_HUB_TOKEN`, `PLATODOOM_GEMINI_API_KEY`, `GEMINI_API_KEY`, `PLATODOOM_ANTHROPIC_API_KEY`, `ANTHROPIC_API_KEY`, `PLATODOOM_OPENAI_API_KEY`, `OPENAI_API_KEY`, `PLATODOOM_OPENROUTER_API_KEY`, `OPENROUTER_API_KEY`, `PLATODOOM_XAI_API_KEY`, `XAI_API_KEY`, `PLATODOOM_LLM_API_KEY`) and `config` (`auth.*`, `films.gemini_api_key`, `llm_providers.providers.*.api_key`), deduplicated and sorted longest-first.
2. `scrub_secrets_text(text: str, *, extra_secrets: Sequence[str] = ()) -> str`
   - Scrubs exact secret literals first, then applies precompiled regex patterns covering: `hf_`, `sk-ant-`, `sk-or-`, `sk-plato-`, `sk-`, `xai-`, `AIza`, `ya29.`, `Bearer <tok>`, `Basic <tok>`, and `x-api-key` / `x-goog-api-key` / `authorization` key-value pairs.
3. `redact_llm_payload(obj: Any, *, extra_secrets: Sequence[str] = ()) -> Any`
   - Recursively scrubs dict keys matching `_SECRET_FIELD_NAMES` and every string/list/tuple leaf.
4. `mask_secret_preview(secret: Optional[str]) -> Optional[str]`
   - Returns safe redacted preview (or `None` if absent); never returns full keys.
5. `resolve_provider_credential(provider_id: str, *, preset_id=None, explicit_api_key=None, config=None, env=None) -> Tuple[Optional[str], Optional[str]]`
   - Reuses `auth.hf_token` for `hf_router` and `films.gemini_api_key` for `gemini`; resolves `llm_providers.providers.<id>.api_key` + env vars for `anthropic` and `openai_compat` presets. Returns `(secret_or_none, source_label)`.
6. `save_provider_credential(provider_id: str, *, api_key=None, base_url=None, model_id=None, default_thinking=None, preset_id=None, env=None, config_path=None) -> Dict[str, Any]`
   - Atomically writes `~/.platodoom/config.json` with `0o600` via `platodoom.config.save_user_config`, routing `hf_router` → `auth.hf_token`, `gemini` → `films.gemini_api_key`, others → `llm_providers.providers.<slot>`. Returns strictly redacted status (zero raw secrets).

#### 4.3.3 Registry, Lane 2 Discovery & Runtime `"auto"` Resolution Functions
1. `OPENAI_COMPAT_PRESETS: Dict[str, Dict[str, Any]]`
   - Defines all 9 quick-fill presets: `openrouter`, `openai`, `xai`, `ollama`, `lmstudio`, `llamacpp`, `mlx`, `colab_supervisor`, `custom`.
2. `discover_local_clis(*, env: Optional[Mapping[str, str]] = None) -> Dict[str, Dict[str, Any]]`
   - Probes `PATH` for `agy` (`agy_local`), `claude` (`claude_cli`), `codex` (`codex_cli`), `gemini` (`gemini_cli`). Never raises if any or all are missing.
3. `normalize_provider_spec(backend: str, *, preset=None, base_url=None, model_id=None, config=None, env=None) -> Tuple[str, Optional[str]]`
   - Maps all aliases (`"agy-local"`/`"agy"` → `("agy_local", None)`, `"hf-router"`/`"hf_router"`/`"huggingface"` → `("hf_router", None)`, `"qwen3.8-27b"`/`"colab-supervisor"` → `("openai_compat", "colab_supervisor")`, `"openrouter"`/`"openai"`/`"xai"`/`"ollama"`/`"lmstudio"`/`"llamacpp"`/`"mlx"`/`"custom"` → `("openai_compat", <preset>)`, `"anthropic"` → `("anthropic", None)`, `"gemini"` → `("gemini", None)`, `"claude-cli"`/`"claude"` → `("claude_cli", None)`, `"codex-cli"`/`"codex"` → `("codex_cli", None)`, `"gemini-cli"` → `("gemini_cli", None)`).
4. `resolve_auto_provider(*, config=None, env=None, probe_warm_colab: bool = False) -> ResolvedProvider`
   - Exact 4-step precedence:
     1. Local `agy` executable on `PATH` → `agy_local` (`backend_alias="agy-local"`).
     2. Else if `HF_TOKEN` configured → `hf_router` with `model_id="Qwen/Qwen4-35B-A3B"`, `default_thinking="high"`.
     3. Else highest-priority configured Lane 1 API (`anthropic` → `gemini` → `openrouter` → `openai` → `xai` → configured `custom` with `base_url` → optional warm `colab_supervisor` if `probe_warm_colab=True`) or installed Lane 2 CLI (`claude_cli` → `codex_cli` → `gemini_cli`).
     4. Else raise `LLMProviderError("NO_LLM_COMPILER_CONFIGURED", status_code=503, ...)`.
5. `get_llm_providers_status(*, config=None, env=None, refresh: bool = False) -> Dict[str, Any]`
   - Returns complete redacted status payload: `"auto"` resolution (or `NO_LLM_COMPILER_CONFIGURED` diagnostic without throwing on status read), Lane 1 providers & presets (configured booleans + masked previews only), Lane 2 discovered CLIs, concurrency limits.

#### 4.3.4 3-Tier Capability Probing & TTL Cache (`<= 300 s`) Functions
1. `parse_hf_model_id(model_id: str) -> Tuple[str, Optional[str], Optional[str]]`
   - Splits `base_model_id`, `pinned_provider` (normalizing `:featherless` → `featherless-ai`, `:fireworks` → `fireworks-ai`), `routing_policy` (`"fastest"` / `"cheapest"`).
2. `parse_agy_models_output(stdout: str) -> Dict[str, Dict[str, Any]]`
   - Parses `agy models` stdout (`Fetching available models...` ignored; `<slug>\t<Display Name>` parsed), grouping effort-suffixed slugs (`-(low|medium|high|xhigh|max)$`) under their base slug + non-suffixed slugs separately.
3. `probe_hf_router_capabilities(model_id, *, api_key=None, base_url=..., transport_fn=None, cancel_token=None, refresh=False) -> ModelCapabilityDescriptor`
   - Uses cached `GET /v1/models` catalog (or single-model `GET /v1/models/{quote(base_id, safe="/")}`), strips `:provider` suffix, calls Hub `GET https://huggingface.co/api/models/{quote(base_id, safe="/")}` whenever `architecture.input_modalities` is absent (`pipeline_tag` → `supports_vision`, `gated` → `bool`), fails fast with `HF_ROUTER_MODEL_UNROUTABLE` on HTTP `404` or `providers: []` or `0` `status == "live"` providers, fails fast with `HF_ROUTER_PROVIDER_UNAVAILABLE` if pinned provider is absent/non-live, computes strict single wire control (`reasoning_effort` XOR `reasoning_object`, zero `chat_template_kwargs`), extracts exact `supported_efforts` (`["xhigh", "high", "low", "none"]` for `Qwen/Qwen4-35B-A3B`), and computes safe `max_completion_tokens` ceiling (pinned ceiling or `min(...)` across live eligible providers).
4. `probe_openrouter_capabilities(...)`, `probe_anthropic_capabilities(...)`, `probe_xai_capabilities(...)`, `probe_ollama_capabilities(...)`, `probe_lmstudio_capabilities(...)`, `probe_llamacpp_capabilities(...)`, `probe_colab_supervisor_capabilities(...)`, `probe_agy_cli_capabilities(...)` — implementing every Tier 1 probe specified in §3.6.2(1).
5. `probe_gemini_capabilities(...)`, `resolve_openai_family_capabilities(...)` — implementing Tier 2 partial probe + versioned family rules (`gemini-2.5*` `thinkingBudget` vs `gemini-3+` `thinkingLevel`; `o`-series / `gpt-5*` rules; unknown pasted IDs strictly `"default"` / `"omit"`).
6. `resolve_tier3_capabilities(...)` — implementing Tier 3 custom OpenAI-compat URLs, MLX (strict `"Model Default"` + opt-in `manual_wire_protocol`), and `claude`/`codex`/`gemini` CLIs.
7. `probe_model_capabilities(provider_id, model_id, *, ...) -> ModelCapabilityDescriptor` & `clear_capability_cache() -> None`
   - Thread-safe TTL cache (`ttl_sec = min(300.0, max(1.0, configured_ttl))`) with `refresh=True` bypass.

#### 4.3.5 Pre-Flight Guard & Pure Wire Payload / CLI Command Builders
1. `normalize_thinking_intent(raw: Any) -> str`
   - Normalizes into `("default", "off", "on", "minimal", "low", "medium", "high", "xhigh", "max")`; raises `UNSUPPORTED_THINKING_EFFORT` (`400`) on invalid tokens.
2. `validate_preflight_capabilities(descriptor, *, thinking="default", has_images=False, has_tools=False, manual_wire_protocol=None) -> str`
   - Enforces fail-fast `VISION_NOT_SUPPORTED`, `TOOL_CALLING_UNSUPPORTED_BY_MODEL`, and `UNSUPPORTED_THINKING_EFFORT` (including mandatory-thinking `"off"` rejection, unsupported effort tier rejection, and Tier 3 manual opt-in enforcement).
3. Pure Lane 1 payload builders (returning `(endpoint_url, headers, json_body, wire_control_used, thinking_sent_bool)`):
   - `build_hf_router_request(...)` — strictly ONE control (`reasoning_effort` OR `reasoning` object), `"off"`→`"none"`, zero `chat_template_kwargs`, explicit `max_tokens <= descriptor.max_completion_tokens`.
   - `build_openai_compat_request(...)` — handles OpenRouter (`reasoning` object), OpenAI (`max_completion_tokens`, omit `temperature`/`top_p`/`logprobs`, route reasoning+tools to `/v1/responses`), xAI (`reasoning_effort`), Ollama (`reasoning_effort`, `"none"` to disable, zero `think: false`), LM Studio (`reasoning_effort`), `llama.cpp`, Colab Supervisor, and Tier 3 custom/MLX opt-in `manual_wire_protocol`.
   - `build_anthropic_request(...)` — adaptive (`thinking: {"type": "adaptive"}` + `output_config: {"effort": ...}`) vs legacy (`thinking: {"type": "enabled", "budget_tokens": N}` with `max_tokens > N`); strictly omits `temperature`, `top_p`, `top_k` whenever thinking enabled.
   - `build_gemini_request(...)` — `x-goog-api-key` header (zero query-param key), `thinkingBudget` (2.5) XOR `thinkingLevel` (3+), strictly omits `temperature` whenever thinking enabled, structured `responseMimeType`/`responseJsonSchema`.
4. Pure Lane 2 CLI command builders (returning `(argv, child_env, output_path_or_none, wire_control_used)`):
   - `build_agy_cli_command(...)` — enforces strict mutual exclusion (`effort-suffixed --model` XOR `base --model + --effort`), always `--print-timeout 0s`, `--output-format json`, `--disable-slash-commands`, `--dangerously-skip-permissions`, optional `--json-schema`, optional `--add-dir`, zero hardcoded `"medium"` / `"gemini-4-hydrogen-low"`.
   - `build_claude_cli_command(...)` — `--effort <lvl>`, ALWAYS strips `CLAUDE_CODE_EFFORT_LEVEL` from child env, ALWAYS pairs `--verbose` with `--output-format stream-json`, optional `--json-schema`.
   - `build_codex_cli_command(...)` — `exec --skip-git-repo-check --ephemeral`, `-c 'model_reasoning_effort="<lvl>"'`, `--output-schema <path>`, `-o <out_path>`.
   - `build_gemini_cli_command(...)` — writes ephemeral `modelConfigs` `thinkingConfig` JSON into `0o700` scratch dir and sets `GEMINI_CLI_SYSTEM_SETTINGS_PATH` in child env.

#### 4.3.6 5-Channel Extraction, Opaque Signatures, Error/Truncation Inspection & Schema Validation
1. `inspect_http200_and_sse_errors(payload: Any, *, provider_id=None, model_id=None, thinking_sent=False) -> None`
   - Inspects non-streaming bodies AND every SSE chunk for `error`, `response.error`, `choice.error`, `finish_reason == "error"`, `type == "error"`; fails fast immediately (`PROVIDER_IN_BODY_ERROR` / `THINKING_PARAM_REJECTED_BY_PROVIDER` / `PROVIDER_AUTH_ERROR`).
2. `extract_reasoning_and_content(payload: Mapping[str, Any], *, provider_kind: str, provider_id=None, model_id=None, thinking_sent=False) -> ExtractedResponse`
   - Runs `inspect_http200_and_sse_errors()` first.
   - Extracts reasoning strictly from the **first populated channel only**:
     1. `message.reasoning`
     2. `message.reasoning_content`
     3. `message.reasoning_details`
     4. Anthropic `content[].type == "thinking"` / Gemini `parts[].thought == True` / OpenAI Responses `output[].type == "reasoning"`
     5. `<think>...</think>` stripping fallback (strictly when channels 1–4 are empty)
   - Extracts visible `content` cleanly with all thinking blocks excluded (fixing Gemini `part.thought == True` leak).
   - Preserves opaque multi-turn signatures verbatim (`signature`, `redacted_thinking`, `thoughtSignature`, `/v1/responses` reasoning items, `reasoning_details`).
   - Enforces `COMPLETION_TRUNCATED_LENGTH` (`502`) whenever `finish_reason in ("length", "max_tokens", "MAX_TOKENS", "max_output_tokens")` AND `content.strip() == ""`.
3. `append_assistant_turn_with_signatures(messages: List[Dict[str, Any]], result: LLMInvocationResult) -> List[Dict[str, Any]]`
   - Appends assistant turn preserving opaque signatures verbatim for multi-turn tool calls across Anthropic, Gemini, OpenAI Responses, and OpenRouter/HF.
4. `parse_strict_json_output(text: str) -> Any` & `validate_json_against_schema(payload: Any, schema: Mapping[str, Any], *, path: str = "$") -> List[str]`
   - Pure-stdlib JSON parser (cleanly handling fenced ` ```json ... ``` ` only if needed after reasoning removal) + Draft-7 subset schema validator (`type`, `required`, `properties`, `additionalProperties`, `items`, `minItems`, `maxItems`, `enum`, `minimum`, `maximum`, `minLength`, `anyOf`, `oneOf`). Enforced unconditionally on `gemini_cli` and whenever `response_schema` is supplied!

#### 4.3.7 Pure-Stdlib Transport, POSIX PGID Teardown & Reusable Cancellable Async Compile Job Manager
1. `terminate_process_group_cleanly(proc_or_pgid: subprocess.Popen | int, *, grace_sec: float = 3.0, reap_sec: float = 2.0) -> Dict[str, Any]`
   - Pure-stdlib POSIX PGID teardown: refuses `pgid <= 1` or `pgid == os.getpgrp()`; sends `os.killpg(pgid, SIGTERM)` → polls every `0.05 s` up to `grace_sec` (`<= 3.0 s`) → if still alive, `os.killpg(pgid, SIGKILL)` → polls/reaps via `os.waitpid(-pgid, os.WNOHANG)` + `proc.wait()` up to `reap_sec` (`<= 2.0 s`), handling macOS `EPERM` on zombie session leaders cleanly and closing stdio pipes. Returns `{"pgid", "terminated", "escalated_sigkill", "elapsed_ms"}`.
2. `class CancellationToken`
   - Thread-safe cancellation handle supporting: `cancel(reason="operator_cancelled") -> Dict[str, Any]`, `is_cancelled() -> bool`, `raise_if_cancelled() -> None`, `register_abort_callback(fn)`, `unregister_abort_callback(fn)`, `register_process(proc)`, `unregister_process(proc)`, `register_scratch_dir(path)`, `unregister_scratch_dir(path)`.
3. `class IsolatedScratchDir`
   - Context manager creating `0o700` temp directory, registering with active `CancellationToken`, and removing immediately on exit or cancel.
4. `COMPILE_JOB_STATES = ("queued", "compiling", "repairing", "completed", "failed", "cancelled")`
5. `class CompileJobContext`
   - Passed into worker functions: exposes `.compile_job_id`, `.cancel_token`, `.set_state("compiling" | "repairing", detail=...)`, `.emit_event(event_type, payload=None)`.
6. `class CompileJobManager`
   - Thread-safe async background job registry (ZERO arbitrary wall-clock kill timers):
     - `submit(worker_fn, *, kind="compile", provider_id=None, model_id=None, metadata=None) -> Dict[str, Any]`
     - `get_job(compile_job_id, *, since_seq: int = 0) -> Optional[Dict[str, Any]]`
     - `list_jobs(*, limit: int = 50, state: Optional[str] = None) -> List[Dict[str, Any]]`
     - `cancel_job(compile_job_id, *, reason: str = "operator_cancelled") -> Dict[str, Any]`
     - `subscribe(compile_job_id, callback)` / `unsubscribe(compile_job_id, callback)`
     - `wait_for_job(compile_job_id, *, timeout: Optional[float] = None) -> Dict[str, Any]`
     - `shutdown_all(reason: str = "manager_shutdown") -> None`
   - Every stored result, event, and error snapshot passes through `redact_llm_payload(...)` before persistence or broadcast.
7. `get_default_compile_job_manager() -> CompileJobManager`
8. `invoke_llm_structured_json(...) -> LLMInvocationResult` (high-level drop-in facade orchestrating all steps above cleanly, with injectable `transport_fn` and `subprocess_fn` for deterministic testing and live local HTTP server testing).

---

### 4.4 Module 4: `platodoom/config.py` Edits (Exact Targets)

| Target Area | Exact Required Change |
|---|---|
| `DEFAULT_USER_CONFIG_SCHEMA["colab"]["max_concurrent_sessions"]` (L61) | `3` → `1` |
| `DEFAULT_USER_CONFIG_SCHEMA["films"]["channels"]["knightcore"]["compiler_backend"]` (L118) | `"agy-local"` → `"auto"` |
| `DEFAULT_USER_CONFIG_SCHEMA["films"]["channels"]["character-swap"]["compiler_backend"]` (L133) | `"agy-local"` → `"auto"` |
| `DEFAULT_USER_CONFIG_SCHEMA["batch"]` (L158) | Delete `"compile_timeout_sec": 45.0` |
| `DEFAULT_USER_CONFIG_SCHEMA["llm_providers"]` (new block) | Add non-secret defaults (`default_provider: "auto"`, `lane2_cli_concurrency: 2`, `lane1_api_concurrency: 4`, `capability_cache_ttl_sec: 300`, `providers: {hf_router, anthropic, gemini, openai_compat}` without duplicating `auth.hf_token` or `films.gemini_api_key`). |
| `_FORBIDDEN_PROJECT_SECRET_KEYS` (L186-211) | Add `"anthropic_api_key"`, `"openai_api_key"`, `"openrouter_api_key"`, `"xai_api_key"`, `"custom_api_key"`, `"llm_api_key"`, `"provider_api_key"`, `"x_api_key"`, `"x-api-key"`, `"x-goog-api-key"`. |
| `_strip_forbidden_secret_keys_recursive(obj, source_label="")` (new helper) | Recursively strips every key matching `_FORBIDDEN_PROJECT_SECRET_KEYS` at ANY nesting depth inside dicts and lists; wire into BOTH `load_project_config()` (L687) and `init_project_config()` (L714). |
| `atomic_write_json()` (L256-271) | Add recursive `_dict_contains_secret_keys(data)` check over `_FORBIDDEN_PROJECT_SECRET_KEYS` so any nested provider API key enforces `0o600` automatically. |
| `get_user_config_value()` (L597-598) | Delete dead lines `if canonical_key == "colab.launch_mode": coerced = normalize_colab_launch_mode(coerced)` fixing latent `UnboundLocalError`. |
| `resolve_platodoom_config()` (L939) | Remove `("PLATODOOM_BATCH_COMPILE_TIMEOUT_SEC", "compile_timeout_sec", float)` binding. |
| `resolve_channel_compiler_backend(channel_cfg, *, default="auto") -> str` (new helper) | Reads `compiler_backend`, gracefully falling back to legacy `default_compiler_backend` on existing user installs while fresh configs emit strictly `compiler_backend: "auto"`. |

---

### 4.5 Module 5: 3-Manifest Packaging (`package.json`, `bin/platodoom.mjs`, `platodoom/bundle.py`) & Parity Fixes (`src/index.mjs`, `platodoom/security.py`)

1. **`package.json`:** Remove line 37 `"!platodoom/films_prompts/**"`.
2. **`platodoom/bundle.py` & `bin/platodoom.mjs` (`RUNTIME_BUNDLE_MANIFEST` — Exact `198` Entries in Identical Order):**
   - Insert the following `14` entries in exact identical positions in BOTH files:
     - Right after `"platodoom/films_colab.py"`, insert the 12 canonical prompts in sorted order:
       - `"platodoom/films_prompts/00_scene_marker.md"`
       - `"platodoom/films_prompts/01_screenwriter.md"`
       - `"platodoom/films_prompts/02_entity_finder.md"`
       - `"platodoom/films_prompts/04_shot_director.md"`
       - `"platodoom/films_prompts/05a_subject_visual_brief.md"`
       - `"platodoom/films_prompts/05b_setting_visual_brief.md"`
       - `"platodoom/films_prompts/05c_asset_visual_brief.md"`
       - `"platodoom/films_prompts/character_swap_refiner.md"`
       - `"platodoom/films_prompts/character_swap_true_replace.md"`
       - `"platodoom/films_prompts/minimax_h3_ref2va.md"`
       - `"platodoom/films_prompts/qwen_image_2_1_edit.md"`
       - `"platodoom/films_prompts/qwen_image_2_1_t2i.md"`
     - Right after `"platodoom/leases.py"`, insert: `"platodoom/llm_providers.py"`
     - Right after `"platodoom/person_ortho.py"`, insert: `"platodoom/prompt_loader.py"`
   - Update `platodoom/bundle.py:427` docstring comment (`76` → `198`).
3. **`bin/platodoom.mjs` Fresh `defaultCfg` (`L301-405`):**
   - `colab.max_concurrent_sessions: 1` (L309)
   - Remove `batch.compile_timeout_sec: 45.0` (L319)
   - `films.channels.knightcore.compiler_backend: "auto"` (L373)
   - `films.channels["character-swap"]`: replace `default_compiler_backend: "agy-local"` (L387) with `compiler_backend: "auto"`
   - Add matching `llm_providers` defaults block matching `platodoom/config.py`.
4. **`src/index.mjs` (1-line parity fix):** Change `max_concurrent_sessions: 3` → `1` (L70).
5. **`platodoom/security.py` (targeted redaction parity fix):**
   - Extend `_INLINE_TOKEN_PATTERNS` & `_UNREDACTED_SECRET_CANARY_PATTERNS` with `\bxai-[A-Za-z0-9_-]{12,}` and explicit `or-` inside `sk-(?:proj-|ant-|or-|live-|test-)?`.
   - Add `openrouter_api_key`, `xai_api_key`, `custom_api_key`, `llm_api_key`, `provider_api_key` to `SECRET_ENDPOINT_KEYS` and `DISPLAY_SECRET_FIELD_NAMES`.

---

## 5. Module Dependency Graph & Stage 3 Execution DAG

### 5.1 Acyclic Module Dependency Graph (Zero Circular Imports)

```mermaid
flowchart LR
    P5["5 New Compiler .md Prompts<br/>(platodoom/films_prompts/*.md)"]
    PL["platodoom/prompt_loader.py<br/>(Layer 0 — Pure Stdlib)"]
    SEC["platodoom/security.py<br/>(Layer 0 — Pure Stdlib)"]
    CFG["platodoom/config.py<br/>(Layer 0 — Pure Stdlib)"]
    LLM["platodoom/llm_providers.py<br/>(Layer 1 — Pure Stdlib + config)"]
    BND["platodoom/bundle.py<br/>(Layer 1 — Manifest + config)"]
    MJS["bin/platodoom.mjs & src/index.mjs<br/>(Node ESM Launcher & SDK)"]
    PKG["package.json<br/>(npm pack manifest)"]
    TST["tests/test_fs050_part1_*.py<br/>+ 11 Updated Legacy Tests"]

    P5 -.loaded at runtime.-> PL
    CFG --> LLM
    SEC -.optional secondary redactor.-> LLM
    CFG --> BND
    P5 -.listed in 198-entry manifest.-> BND
    PL -.listed in 198-entry manifest.-> BND
    LLM -.listed in 198-entry manifest.-> BND
    BND <--1:1 manifest parity--> MJS
    PKG -.ships all 198 entries.-> BND
    PL --> TST
    LLM --> TST
    CFG --> TST
    BND --> TST
    MJS --> TST
    PKG --> TST
```

### 5.2 Stage 3 Execution DAG (`architecture-implementer` — Parallel Waves & Sequential Sync Gates)

```mermaid
flowchart TD
    W1A["Wave 1A (Parallel)<br/>Create 5 compiler .md prompts<br/>in platodoom/films_prompts/"]
    W1B["Wave 1B (Parallel)<br/>Create platodoom/prompt_loader.py<br/>(pure stdlib + invariant linter)"]
    W1C["Wave 1C (Parallel)<br/>Edit platodoom/config.py,<br/>platodoom/security.py, src/index.mjs"]

    W2["Wave 2 (Sequential after W1C)<br/>Create platodoom/llm_providers.py<br/>(Registry, 3-Tier Probes, Wire Builders,<br/>5-Channel Extractor, Stdlib Transport,<br/>CompileJobManager + PGID Cancel)"]

    W3A["Wave 3A (Parallel after W1A, W1B, W2)<br/>Sync package.json, platodoom/bundle.py,<br/>bin/platodoom.mjs (198-entry parity<br/>+ fresh auto/1-GPU defaults)"]
    W3B["Wave 3B (Parallel after W3A)<br/>Update 11 existing test assertions<br/>(10x 184->198 + 1x compile_timeout_sec)"]
    W3C["Wave 3C (Parallel after W2, W3A)<br/>Create tests/test_fs050_part1_llm_providers_<br/>prompts_and_packaging.py"]

    V1["Verification Gate 1 (Static & Packaging)<br/>node --check bin/platodoom.mjs && node --check src/index.mjs<br/>npm pack --dry-run (verify all 198 entries)<br/>Cold import <= 500ms & 0 heavy imports"]
    V2["Verification Gate 2 (Live & Real-Runtime Suite)<br/>pytest Part 1 suite + all 11 updated legacy tests<br/>(Local ThreadingHTTPServer HTTP/SSE mocks,<br/>real POSIX PGID kill <= 5s with 0 orphans,<br/>live agy models parse check, 0o600 permissions)"]

    W1A --> W3A
    W1B --> W3A
    W1C --> W2
    W2 --> W3A
    W2 --> W3C
    W3A --> W3B
    W3A --> W3C
    W3B --> V1
    W3C --> V1
    V1 --> V2
```

**Strict Sequential Ordering Guarantees:**
1. **Wave 1 (`W1A`, `W1B`, `W1C` — independent, parallelizable):** Author the 5 compiler `.md` prompts, build `platodoom/prompt_loader.py`, and apply `platodoom/config.py` + `platodoom/security.py` + `src/index.mjs` edits first so `llm_providers.py` imports finalized config schemas and recursive secret protections.
2. **Wave 2 (`W2` — depends on `W1C`):** Implement `platodoom/llm_providers.py` completely (pure stdlib, zero third-party deps).
3. **Wave 3 (`W3A` → `W3B` & `W3C`):** Sync the 3 packaging manifests (`package.json`, `platodoom/bundle.py`, `bin/platodoom.mjs`) ONLY AFTER all 5 `.md` prompts and both new `.py` files exist on disk so `compute_bundle_digest()` and `npm pack --dry-run` validate real bytes immediately; then update the 11 impacted legacy test assertions and write `tests/test_fs050_part1_llm_providers_prompts_and_packaging.py`.
4. **Verification Gates (`V1` → `V2`):** Execute live runtime checks — NEVER claim success from static inspection alone.

---

## 6. Measurable `{correct required outputs}` & Live Verification Matrix (Part 1 `{sufficient}` Gate)

`tests/test_fs050_part1_llm_providers_prompts_and_packaging.py` plus live CLI probes MUST verify every row below against real runtime mechanics (real local `ThreadingHTTPServer`, real `npm pack --dry-run`, real `node`, real subprocesses/PGIDs, real filesystem `0o600`/`0o700` stat modes):

| # | Spec Coverage | Real-Runtime Verification Proof & Measurable `{correct required outputs}` |
|---|---|---|
| 1 | §3.1, B-01, B-02, EC-02 | `verify_all_films_prompts_present()` returns `ok=True, count=12`; `audit_prompt_invariants()` returns `[]` (0 violations) across all 12 `.md` files (7 existing + 5 extracted). Deleting or emptying any `.md` in a temp `PLATODOOM_RUNTIME_ROOT` immediately raises `PromptFileMissingError` (`code == "PROMPT_FILE_MISSING"`) naming both filename and resolved path; traversal (`../config.py`) raises `PromptFileMissingError`. |
| 2 | §3.1, B-01 | `platodoom/bundle.py` and `bin/platodoom.mjs` `RUNTIME_BUNDLE_MANIFEST` are identical `198`-entry lists (`compute_bundle_digest()` matches Node `computeSourceDigest()` hex digest); `node --check bin/platodoom.mjs` & `node --check src/index.mjs` exit `0`; `npm pack --dry-run` includes all 12 `platodoom/films_prompts/*.md`, `platodoom/prompt_loader.py`, and `platodoom/llm_providers.py` (0 excluded prompt files). |
| 3 | §3.1, §3.6.3, B-01, B-08 | Fresh configs from `platodoom/config.py`, `bin/platodoom.mjs`, and `src/index.mjs` emit `colab.max_concurrent_sessions == 1`, `compiler_backend == "auto"` on `knightcore` AND `character-swap` (zero `default_compiler_backend`), omit `batch.compile_timeout_sec`, strip nested secrets at depth 3+ from `.platodoom.json`, write `~/.platodoom/config.json` with `stat.S_IMODE == 0o600`, and `get_user_config_value("colab.launch_mode")` returns `"ask"` without `UnboundLocalError`. |
| 4 | §3.6.1, EC-01, EC-08 | `"auto"` resolves: (a) mock executable `agy` on isolated `PATH` → `agy_local`; (b) empty `PATH` + `HF_TOKEN` → `hf_router` (`model_id == "Qwen/Qwen4-35B-A3B"`, `default_thinking == "high"`); (c) empty `PATH` + no `HF_TOKEN` + `ANTHROPIC_API_KEY` → `anthropic`; (d) empty `PATH` + `claude` on `PATH` → `claude_cli`; (e) nothing configured → `NO_LLM_COMPILER_CONFIGURED` (`status_code == 503`). Secret redaction scrubs `hf_`, `sk-`, `sk-ant-`, `sk-or-`, `xai-`, `AIza`, `ya29.`, `Bearer `, and exact configured keys from all errors, status payloads, and job events. |
| 5 | §3.6.2, B-07, EC-03, EC-06, EC-07 | Against a real local `http.server.ThreadingHTTPServer` implementing HF Router + Hub endpoints: (a) `Qwen/Qwen4-35B-A3B` yields `supported_efforts == ("xhigh", "high", "low", "none")`, `"off"`→`"none"`, `"medium"` fails fast with `UNSUPPORTED_THINKING_EFFORT`; (b) `:featherless` / `:fireworks` strip suffix cleanly before `GET /v1/models/{base_id}` and fall back to Hub `/api/models/{base_id}` when `architecture.input_modalities` is absent (`pipeline_tag` → `supports_vision`, `gated`); (c) HTTP `200` with `providers: []` or 0 live providers raises `HF_ROUTER_MODEL_UNROUTABLE`, missing pinned provider raises `HF_ROUTER_PROVIDER_UNAVAILABLE`; (d) emitted JSON contains strictly ONE wire control (`reasoning_effort` XOR `reasoning`, NEVER `chat_template_kwargs`), clamps explicit `max_tokens` to `min(max_completion_tokens)` (`32768`), inspects HTTP `200` non-streaming & SSE `error` payloads (`PROVIDER_IN_BODY_ERROR`), and raises `COMPLETION_TRUNCATED_LENGTH` when `finish_reason == "length"` yields empty visible `content`. |
| 6 | §3.6.2, B-06, EC-04..EC-06 | Real local HTTP server tests verify: (a) Anthropic adaptive vs legacy `budget_tokens` (`max_tokens > budget_tokens`), strict omission of `temperature`/`top_p`/`top_k`, and verbatim `signature` + `redacted_thinking` passthrough; (b) Gemini 2.5 `thinkingBudget` XOR Gemini 3+ `thinkingLevel`, omission of `temperature`, filtering `part.thought == True` out of visible JSON, verbatim `thoughtSignature`, unknown Gemini ID → `"default"`; (c) OpenAI `o`-series/`gpt-5*` (`max_completion_tokens`, omit `temperature`/`top_p`/`logprobs`, `/v1/responses` routing for reasoning + tools with opaque item passthrough, unknown ID → `"default"`); (d) OpenRouter, xAI, Ollama (`POST /api/show` + `reasoning_effort: "none"`), LM Studio (`reasoning.allowed_options`), `llama.cpp` (`/props`), Colab Supervisor (`supports_enable_thinking` OR `reasoning`), Tier 3 Custom/MLX (`"default"` + opt-in manual wire); (e) Pre-flight `VISION_NOT_SUPPORTED` (never strips images), `TOOL_CALLING_UNSUPPORTED_BY_MODEL`, and HTTP `400`/`422` → `THINKING_PARAM_REJECTED_BY_PROVIDER` (0 retries). |
| 7 | §3.6.2, B-06, EC-18 | Lane 2 CLI wire & parser proofs: (a) `parse_agy_models_output()` parses real live `agy models` stdout cleanly (plus fixture tests), `build_agy_cli_command()` enforces strict mutual exclusion (suffixed `--model` XOR `--effort`, always `--print-timeout 0s`, zero hardcoded `"medium"`/`"gemini-4-hydrogen-low"`); (b) `claude` strips `CLAUDE_CODE_EFFORT_LEVEL` and pairs `--verbose` with `stream-json`; (c) `codex` emits `--skip-git-repo-check --ephemeral -c 'model_reasoning_effort=...' --output-schema`; (d) `gemini` writes `0o700` ephemeral `GEMINI_CLI_SYSTEM_SETTINGS_PATH` and fails fast with `SCHEMA_VALIDATION_ERROR` on invalid JSON schema. |
| 8 | §3.6.2, §3.6.3, EC-18 | Exclusive 5-channel reasoning extractor verifies exact precedence (1 > 2 > 3 > 4 > 5, never duplicating across channels). Real `CompileJobManager` + `CancellationToken` test spawns a real POSIX shell process group spawning a background child (`sleep 60 & sleep 60 & wait`) inside a `0o700` scratch dir, cancels the job, and asserts: state transitions cleanly to `"cancelled"`, BOTH parent and grandchild PIDs are dead within `<= 5.0 s` (`0` orphan PIDs via `os.kill(pid, 0)`), and the `0o700` scratch dir is deleted immediately. Separate local HTTP slow-stream test confirms `cancel_job()` aborts an active HTTP socket in `< 1.0 s`. |
| 9 | Operational Budget | Cold-import subprocess probe importing `platodoom.prompt_loader`, `platodoom.llm_providers`, `platodoom.config`, and `platodoom.bundle` completes in `<= 500 ms` with `0` eager heavy imports (`numpy`, `scipy`, `torch`, `PIL`, `librosa`, `soundfile`, `google`, `httpx`, `requests`, `yaml`, `pydantic`). All 11 updated legacy test suites pass cleanly alongside the new Part 1 suite. |

