# Refined Specification — FS-032 Part 1 of 2 (Auto-Bridged Stage 1 for Run `20261224T214009-140-2zlo`)

## Active FS-032 Part 1 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, 0 MCPs, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261224T214009-140-2zlo/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 1 plan (`wayfinder/20261224T214009-140-2zlo/architecture-and-dag.md`) strictly covering §2, §6.1, and Part 1 rows of §4–§5 in `functional_specification_032.md`, and MUST start immediately without waiting on or replying to disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (0 MCPs):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns all FS-032 Part 1 CLI/REPL/session/config/provisioner/lease/manifest edits and isolated verification tests).
- **Stage 4 & 5 Disabled:** Finished Part 1 code stays cleanly on `agent/plan-20261224T214009-140-2zlo` for human review before merging.

## FS-032 PART 1 OF 2 Governance, Scope Boundaries & Acceptance Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`). Own root causes end-to-end; never swallow exceptions, add arbitrary timeouts (preserve FS-029 zero-boot-timer discipline), or attempt to bypass/spoof Google Colab anti-automation or GPU scheduling controls.
- **STRICT PART 1 SCOPE ONLY (Part 2 Deferred to `scan-plan-implement-fs032-part2.mts`):**
  - **IN SCOPE (§2, §6.1, Part 1 of §4 & §5):**
    1. **Interactive Startup Prompt with Explicit Warning (§2.1–§2.2):** Whenever a new Colab runtime must be provisioned in an interactive session (after honoring `--endpoint`, `--no-colab`, explicit launch-mode CLI/config overrides, and compatible warm-GPU reuse unless `--new-gpu` is passed), ask the user BEFORE spawning any headless browser or daemon whether they want **Manual launch (Recommended)** or **Background launch (Headless Selenium)**, prominently warning that **Google Colab prefers manual launches**. Bare `Enter` MUST select Manual launch; `Ctrl+C`/`Esc` MUST cancel cleanly with `0` browsers/daemons spawned.
    2. **CLI Flag, Config & Non-Interactive Parity (§2.3):** Support explicit manual vs. background launch mode via CLI flag/config while guaranteeing non-interactive invocations (`-p`, piped stdin, automated pipelines) NEVER hang on a TTY prompt.
    3. **Ready-to-Run Manual Notebook Handoff — Zero Drive OAuth Requirement (§2.4 State 1):** Synthesize a local `0o600` `.ipynb` stamped with selected model, engine preference, vision/context flags, and session-scoped bearer token (`<= 2.0 s`). Sync to Drive when valid OAuth is available (`<= 10.0 s` bounded), and on missing/expired/revoked Drive auth (`invalid_grant`) fall back cleanly to the local `.ipynb` file path + clear browser upload/GPU-selection instructions without failing.
    4. **Dual Connection Handoff & Live Verification Without Daemon-PID Rejection (§2.4 States 2–3):** Support direct tunnel URL paste at the waiting prompt (plus in-session `/connect` parity) and automatic discovery when configured, paired automatically with the session bearer token and verified live against `/health` + auth + `/v1/models` with zero hardcoded wait cutoff (FS-029). Explicitly exempt manual-owned endpoints from local Selenium Keep-Alive Daemon PID rejection (`FR-7.1`) while preserving protection against orphaned background tunnels.
    5. **Truthful Status, Lease/Warm-Borrow Parity, Honest Exit Notice & Background Preservation (§2.4 State 4 & §2.5):** Mark manual sessions truthfully as Manual Colab in banners/status, participate cleanly in leases and warm borrowing, remind the user on exit that their manual Colab browser tab remains under their control, and keep Background (Headless Selenium) mode working with zero regression.
  - **STRICTLY OUT OF SCOPE FOR PART 1 (DO NOT TOUCH):** Do **NOT** implement FS-032 Part 2 (§3 / §6.2 — removing hand-rolled `vLLM` / `llama.cpp` memory/context math). Do **NOT** edit `curation/colab_server.py`, `platodoom/catalog.py`, `notebooks/serve_sandcastle_vllm.ipynb`, `platodoom/films*.py`, `platodoom/channels*.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/visual_styles.py`, `platodoom/afk/`, `platodoom/rsi/`, `channels/`, `styles/`, `web/`, `server/`, `notebooks/MiniMax_H3_*.ipynb`, `/Users/diesel/desktop/mycastle`, `~/.rsi/`, existing `.sandcastle/scan-plan-implement-fs003..031*.mts`, `.sandcastle/scan-plan-implement-fs032-part2.mts`, or stock `.sandcastle/*.md` files.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 1 edits, `RUNTIME_BUNDLE_MANIFEST` sync (`platodoom/bundle.py`, `bin/platodoom.mjs`) if any new module is added, and comprehensive isolated tests.
- **Runtime Verification Hygiene:** Verify all §6.1 criteria in isolated temp homes with real loopback OpenAI-compatible HTTP servers (testing manual prompt rendering + warning + Enter default + Ctrl+C cancel + zero spawned Selenium processes, Drive `invalid_grant` fallback to local `0o600` `.ipynb`, manual URL paste + auth failure retry + live `/health` & `/v1/models` acceptance without daemon PID, lease/warm-borrow compatibility, manual status & exit notice, non-interactive non-blocking behavior, and background mode parity). Leave zero stray processes and never touch live `~/.platodoom/sessions/`.

## Seed Specification (`functional_specification_032.md`) — Implement PART 1 ONLY (§2, §6.1, Part 1 of §4 & §5)
# Functional Specification 032: Manual vs. Background Colab Launch Selection & Engine-Native `vLLM` / `llama.cpp` Memory and Context Sizing

**Document ID:** `functional_specification_032`  
**Status:** Pure Requirements Specification — Implementation-Free Handoff (`DO NOT CODE YET`)  
**Target Product:** `platodoom-cli` (Interactive CLI/REPL Startup, Colab Notebook Provisioning & Connection Lifecycle, and Dual-Engine Colab LLM Serving via `vLLM` and `llama.cpp`)  
**Builds On:** [functional_specification_015.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_015.md) (Engine-Delegated LLM Serving Stack), [functional_specification_024.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_024.md) (Terminal UX & Warm-GPU Adoption), and [functional_specification_029.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_029.md) (Native Engine Lifecycle Ownership / Zero Boot Timers)  
**Authoritative Glossary & Evaluation Taxonomy:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and `RULE[user_global]`.

---

## 1. Executive Summary, Scope Boundaries & Non-Negotiable Mandates

### 1.1 Business & Operator Objective
Running large modern models (such as 35B+ Qwen 4 variants) from `platodoom` on Google Colab currently suffers from two distinct, compounding problems:

1. **No Manual Colab Launch Option at Startup:** Today, starting a new Colab-backed `platodoom` session defaults unconditionally to launching Google Colab headlessly in the background via Selenium. In practice, Google Colab frequently downgrades headless automated sessions all the way down to smaller GPUs (such as an L4 with ~22 GiB VRAM, which cannot hold large models like Qwen 4 effectively), whereas launching a notebook manually in a regular browser via the official Google Colab UI reliably leases the requested high-tier GPU class (or an adjacent capable GPU such as A100-40GB, A100-80GB, H100, or G4). Operators need a first-class startup choice to launch Colab notebooks **manually** in their own browser — with a clear upfront warning that Google Colab prefers manual launches — instead of having headless Selenium as the sole path.
2. **Reinventing the Wheel on Memory & Context Sizing:** Even when Google Colab leases a capable GPU (whether the exact requested GPU or a capable neighbor such as A100-40GB High-RAM, A100-80GB High-RAM, H100, or G4), the serving layer must stop hand-rolling or hardcoding memory, VRAM, KV-cache, offload, or context-window math. Both `vLLM` and `llama.cpp` (`llama-server`) already include native, battle-tested runtime memory profiling, automatic context-window fitting, unified KV-cache management, and GPU/CPU offloading. `platodoom` must remove all residual hardcoded/hand-rolled memory and context math and let `vLLM` and `llama.cpp` perform the memory and context sizing work they were built to do.

### 1.2 Core Desired `{functionality}` Summary
When this specification is satisfied, the system MUST deliver two clean, orthogonal capabilities:

1. **Part 1 — Interactive Startup Colab Launch Mode Choice (Manual vs. Background):**
   - At startup (whenever a new Colab notebook launch is required), `platodoom` asks the user whether they want to **launch the Colab notebook manually** or **let `platodoom` launch it in the background**, explicitly warning that **Google Colab prefers manual launches**.
   - In **Manual Launch** mode, `platodoom` prepares a ready-to-run Colab notebook, provides the user a direct Colab link and/or local `.ipynb` file path to open in their regular browser, lets the user lease their GPU directly through Google Colab's own UI and execute the notebook, and connects cleanly to the resulting live authenticated server without requiring a background Selenium process.
   - In **Background Launch** mode, existing headless Selenium provisioning continues to work as an explicit secondary option.
2. **Part 2 — Engine-Native Memory & Context Sizing (`vLLM` and `llama.cpp`, Zero Hand-Rolled Math):**
   - All residual hardcoded or hand-rolled memory budgeting, VRAM headroom equations, KV-cache sizing math, context-length clamping, arbitrary retry safety multipliers, manual layer-split heuristics, and static GPU rejection math are removed.
   - Whichever capable GPU and host RAM Colab actually leases (A100-40GB, A100-80GB, H100, G4, etc.), the Colab serving stack delegates memory profiling, KV-cache sizing, context-length fitting, and GPU/CPU offloading natively to `vLLM` and `llama.cpp` (`llama-server`), and reports the live engine-measured values truthfully back to `platodoom`.

### 1.3 Strict Prohibitions & Scope Boundaries (`DO NOT CODE YET`)
- **Zero Implementation Instructions:** This specification describes exclusively desired `{functionality}`, external interface contracts, operational budgets, edge cases, and objectively measurable `{correct required outputs}`. It intentionally omits production code syntax, internal file/function/variable blueprints, existing-code audits, and step-by-step coding diffs; downstream codebase discovery and architectural planning are the responsibility of downstream agents.
- **Zero Attempts to Circumvent Colab Scheduling or Anti-Automation Controls:** Do **NOT** attempt to defeat, spoof, or bypass Google Colab's headless GPU allocation policies, anti-bot gates, or browser checks. Manual browser launch is the sanctioned, user-controlled path for leasing GPUs through Google Colab's official UI.
- **Zero Band-Aid Replacement Math:** Do **NOT** replace existing hand-rolled memory/context formulas with new fudge factors, arbitrary percentage margins, crash-scrape-and-scale heuristics, or renamed calculators. Native engine capabilities in `vLLM` and `llama.cpp` are the sole authority for memory and context sizing.
- **Zero Regression to Unrelated Subsystems:** Existing capabilities outside this scope — including `platodoom films`, `platodoom rsi`, `omp` agent integration, warm GPU borrowing and active-lease protection, OpenAI-compatible HTTP serving parity, vision modality gating, and FS-029's zero-boot-timer lifecycle contract — MUST remain intact.

---

## 2. Part 1 — Desired `{functionality}`: Startup Colab Launch Mode Selection (Manual vs. Background)

### 2.1 Startup Prompt Trigger Conditions
Whenever a `platodoom` interactive session requires provisioning a new Colab LLM runtime, the startup flow MUST evaluate conditions in the following deterministic order:

1. **Already-Connected / Bypass Paths (Do NOT Prompt Unnecessarily):**
   - If the user supplied an explicit live endpoint URL (e.g., via `--endpoint` or equivalent environment variable), connect directly to that endpoint without prompting for Colab launch mode.
   - If the user invoked warm-only / no-Colab mode (e.g., `--no-colab`), enforce existing warm-only behavior without prompting to boot a new notebook.
   - If a compatible warm Colab GPU endpoint is already active and eligible for reuse/adoption — and the user did NOT explicitly request a fresh dedicated GPU (e.g., `--new-gpu`) — adopt the warm endpoint without prompting to boot a new notebook.
   - If the user already specified their launch mode explicitly on the command line or via an explicit non-prompting configuration flag, honor that explicit choice without re-prompting.
2. **New Colab Launch Required (MUST Prompt Interactively):**
   - Whenever a new Colab notebook must be launched in an interactive terminal session, `platodoom` MUST pause **before** spawning any headless browser or background Keep-Alive Daemon and ask the user to choose their launch mode.

### 2.2 Required Startup Prompt Content & Warning
The interactive launch-mode prompt MUST clearly communicate:

1. **Two Distinct Choices:**
   - **Option 1 — Manual launch (Recommended):** `platodoom` prepares the notebook and lets the user open it in their own browser, select the desired GPU directly in Google Colab's UI, and run it.
   - **Option 2 — Background launch (Headless Selenium):** `platodoom` launches and executes the notebook automatically in a headless background browser.
2. **Explicit Google Colab Preference Warning:**
   - The prompt MUST prominently warn the user that **Google Colab prefers manual launches** (manual launches in a regular browser reliably lease the GPU tier selected in Colab's UI, whereas automated background launches via headless Selenium are frequently downgraded to smaller GPUs such as an L4).
3. **Clear Default & Cancellation Behavior:**
   - Pressing `Enter` at the prompt MUST select **Manual launch** as the safe recommended default (never silently launching Selenium on bare `Enter`).
   - Pressing `Ctrl+C` or `Esc` (or selecting cancel) MUST abort startup cleanly with zero background browser or daemon processes spawned.

### 2.3 CLI Flag, Configuration & Non-Interactive Parity
- **Explicit Mode Flags / Config:** Users MUST be able to specify manual vs. background launch mode directly via CLI flag and/or saved user preference (while retaining an option to keep prompting at startup).
- **Non-Interactive Execution Safety:** When `platodoom` runs non-interactively (e.g., one-shot prompt mode, non-TTY stdin, automated subagents, or scripted pipelines), it MUST NEVER hang waiting for interactive keyboard input:
  - If an explicit launch mode is configured via CLI flag/env/config, follow it deterministically.
  - If manual mode is explicitly requested in a non-interactive environment where no live endpoint URL is supplied and no interactive paste/auto-discovery completes, fail fast with a clear actionable message explaining how to supply the manual endpoint URL (or switch to background mode).
  - Default non-interactive scripted runs without an explicit manual flag MUST preserve non-blocking automated behavior rather than stalling on a TTY prompt.

### 2.4 End-to-End Manual Launch Workflow & State Transitions

When **Manual launch** is chosen, the system MUST progress cleanly through four observable states:

#### State 1 — Ready-to-Run Notebook Preparation & Handoff
- `platodoom` synthesizes a complete, self-contained Colab notebook configured for the user's selected model, engine preference (`auto` / `vLLM` / `llama.cpp`), vision setting, optional explicit context override, and a freshly generated session-scoped bearer authentication token.
- The synthesized notebook MUST be saved locally with owner-only (`0o600`) file permissions so it is immediately accessible to the user.
- If valid Google Drive sync credentials are configured and active, `platodoom` also syncs the notebook to Google Drive and displays the clickable `https://colab.research.google.com/drive/...` URL.
- **Zero Hard Dependency on Google Drive OAuth:** If Google Drive OAuth is missing, expired, or revoked (e.g., `invalid_grant`), Manual Launch MUST NOT fail or abort. Instead, it MUST seamlessly present the exact local `.ipynb` file path (and an optional concise note that Drive sync is currently unavailable) with plain instructions to open Google Colab in the user's browser, upload the `.ipynb` file, select the desired GPU under *Runtime → Change runtime type*, and click *Run all*.

#### State 2 — Live Connection Handoff (Paste URL or Auto-Discovery)
- While waiting for the user's manually booted notebook to finish starting its server and public HTTPS tunnel, `platodoom` MUST provide a clear, non-jargon waiting interface that supports:
  1. **Direct Tunnel URL Input:** The user can paste the public HTTPS tunnel URL emitted by the Colab notebook directly into the `platodoom` prompt at any time (and can also attach or reconnect later during a session via an in-session connect command). `platodoom` automatically pairs the pasted URL with the session's baked-in bearer token — the user MUST NOT have to manually copy-paste secrets unless overriding with an external token.
  2. **Automatic Discovery (When Configured):** If remote/shared endpoint discovery is configured and the manual notebook publishes its redacted tunnel URL for that session, `platodoom` may detect and connect to it automatically without requiring manual copy-paste.
  3. **No Artificial Wait Cutoff:** Consistent with FS-029, waiting for the user to select a GPU, run cells, download weights, and boot the engine MUST NOT impose a hardcoded wall-clock timeout that aborts a manual session while the user is setting it up.
  4. **Clean Cancellation:** The user MUST be able to interrupt the wait cleanly (`Ctrl+C` / `Esc`) at any point without leaving corrupt session state or orphaned background processes.

#### State 3 — Live Endpoint Verification Without Headless Daemon Rejection
- Once a candidate manual endpoint URL is provided or discovered, `platodoom` MUST verify end-to-end readiness against the live server before transitioning the session to `Online`:
  - Authenticate with the session bearer token (failing fast with a clear diagnostic on HTTP `401`/`403` token mismatch rather than retrying indefinitely).
  - Verify live server health (`/health`) and OpenAI model discovery (`/v1/models`).
  - Capture authoritative live metadata from the running server: active serving engine (`vLLM` vs. `llama.cpp`), actual allocated GPU name and VRAM, host RAM, memory placement (`gpu_resident`, `gpu_with_cpu_ple_offload`, or `hybrid_gpu_cpu_offload`), active context length, vision readiness, and served model identifier(s).
- **Mandatory Acceptance of Manual Endpoints (No Daemon-PID Rejection):** Existing safeguards that reject orphaned background endpoints lacking a local Selenium Keep-Alive Daemon PID MUST explicitly recognize and accept **manual-launch** endpoints. A manually launched notebook runs inside the user's own browser tab and has no local Selenium Keep-Alive Daemon PID; rejecting it as an "unattended tunnel" is a strict `{errors}` violation.

#### State 4 — Active Operation, Status Visibility & Honest Teardown
- Once `Online`, a manually launched Colab session MUST provide full feature parity with a background-launched session: streaming and non-streaming chat, `omp` coding-agent execution, multimodal vision (when enabled), live model hot-switching, active-lease protection, and warm GPU reuse/borrowing by sibling sessions.
- Session banners and status views MUST truthfully identify the session as **Manual Colab** (distinguishing it from headless background ownership) alongside the actual engine, GPU, memory placement, and active context length.
- **Honest Local Exit & Optional Remote Unassign:** When the user exits `platodoom`, the CLI releases its local session lease cleanly without claiming to have closed the user's browser tab, and clearly reminds the user if their manually launched Colab tab is still running so they can disconnect it in Colab (or explicitly request remote runtime unassignment through `platodoom` if desired).

### 2.5 Background Launch Option Preservation
- Selecting **Background launch (Headless Selenium)** MUST continue to run the automated headless provisioning and Keep-Alive Daemon workflow with full backward compatibility, while automatically inheriting all Part 2 native engine sizing improvements.

---

## 3. Part 2 — Desired `{functionality}`: Engine-Native Memory & Context Sizing (Zero Hand-Rolled Math)

### 3.1 Core Architectural Mandate — Zero Reinventing the Wheel
`platodoom` MUST act strictly as a **thin launcher, hardware observer, and live-telemetry reporter** — never as a custom inference memory solver. Specifically, the system MUST completely remove all hardcoded and hand-rolled memory and context sizing math across local provisioning, model/hardware catalog routing, and in-Colab serving orchestration, including:

- Hardcoded or hand-rolled KV-cache byte-per-token calculations, block-alignment math, and recurrent/SSM state memory formulas.
- Hand-rolled VRAM headroom subtractions, activation/CUDA-graph workspace overhead estimates, and custom GPU memory utilization curves.
- Hand-rolled context-length clamping equations, hardcoded default fallback context lengths (such as placeholder `32768` overrides), and crash-scrape-and-multiply retry heuristics (such as multiplying an error-scraped length by an arbitrary safety ratio and reloading the model a second time).
- Hand-rolled GPU-vs-CPU layer-count calculators, manual MoE expert-split formulas, and manual combined `VRAM + RAM` subtraction gates that override what `llama.cpp` can natively fit.
- Overly rigid static GPU allow-lists or inflated static weight gates that reject a model before `vLLM` or `llama.cpp` can run it on a capable GPU that Colab actually leased.

### 3.2 Hardware-Adaptive Serving Across Any Capable Leased GPU
Google Colab may lease a neighboring GPU tier rather than the exact tier requested (for example: requesting `G4` and receiving `A100-80GB High-RAM`; requesting `H100` and receiving `A100-40GB High-RAM` or `G4`; requesting `A100-80GB` and receiving `A100-40GB`).

1. **Inspect Real Hardware Once, Adapt Cleanly:**
   - Upon notebook execution, the Colab runtime inspects the actual physical accelerator (GPU name, actual VRAM, compute capability) and actual host RAM/disk.
   - Receiving a different capable GPU than initially requested MUST NOT trigger a hardcoded VRAM-mismatch abort when the model can run natively on that GPU via either `vLLM` or `llama.cpp` (unless the user explicitly pinned an incompatible engine/format that cannot physically execute on the allocated device).
2. **Simple, Math-Free Engine Selection Policy:**
   - **Explicit User Engine Preference Honored Strictly:** If the user explicitly selects `vLLM` or `llama.cpp` (or supplies an explicit GGUF artifact), run that requested engine directly without silently switching engines.
   - **Automatic Mode (`auto`):** Choose between `vLLM` (preferred for models whose checkpoint runs cleanly in GPU VRAM, including native CPU-offloaded embedding/KV features) and `llama.cpp` GGUF (for checkpoints that benefit from native GPU + High-RAM hybrid offloading on the detected GPU) using simple factual artifact availability and physical feasibility — delegating all exact memory layout, offload placement, and context-window calculation to the chosen engine itself.
   - **No Silent CPU-Only Fallback or Custom Python LLM Loops:** CUDA LLM serving MUST use exclusively native `vLLM` or native `llama.cpp` (`llama-server`).

### 3.3 Native `vLLM` Memory & Context Delegation Contract
When serving via `vLLM` (`vllm serve`), `platodoom` MUST rely strictly on `vLLM`'s own built-in memory and context management mechanisms:

1. **Native GPU Memory Budgeting:**
   - Delegate GPU memory partitioning (model weights, peak activations, CUDA graphs, and KV cache pool) natively to `vLLM` via its standard memory-utilization interface (`--gpu-memory-utilization`), without custom utilization-curve math.
2. **Native Automatic Context-Length Sizing (Single-Boot Convergence):**
   - Whenever the user has **not** explicitly specified a context length, delegate context-length sizing directly to `vLLM`'s native automatic context-length capability (`--max-model-len auto` / `-1`).
   - Desired outcome: `vLLM` itself profiles actual post-load free GPU memory during startup, uses the model's full native context length when it fits, or dynamically scales down to the largest context length that safely fits in the available KV-cache pool — all within a **single startup pass**.
   - Eliminate multi-boot crash-scrape-retry loops, log-regex context scrapers, arbitrary safety multipliers (e.g., `0.85x`), and hardcoded context-length fallbacks.
3. **Native Host-RAM Offloading on High-RAM Runtimes:**
   - On Google Colab High-RAM runtimes (`83.5 GB`–`180 GB` system RAM), when GPU VRAM is tight relative to desired context or model footprint, leverage `vLLM`'s native host-memory offloading capabilities (such as native KV-cache CPU offloading via `--kv-offloading-size` and/or native CPU weight/embedding offloading where supported by the model architecture and `vLLM` build) rather than imposing hand-rolled artificial context caps or premature rejections.
4. **Native Precision, Quantization & ISA Compatibility:**
   - Delegate checkpoint quantization detection, compute dtype selection (`--dtype auto`, respecting hardware limits such as FP16-only on pre-Ampere GPUs), prefix caching, and chunked prefill natively to `vLLM`.
   - Do not force incompatible KV-cache dtypes onto GPUs/kernels where the engine does not cleanly support them; let `vLLM` use safe, ISA-compatible native KV cache settings.
5. **Engine Capability Verification (No Blind Flag Crashes):**
   - Because `platodoom` runs against specific upstream `vLLM` distributions (standard `vLLM` and Qwen4-capable `vLLM`), the launcher MUST verify that any native `vLLM` sizing/offloading flags it passes are actually supported by the installed `vLLM` binary (rather than crashing blindly with `unrecognized arguments`).
   - If a pinned `vLLM` distribution lacks native automatic context-length support (`--max-model-len auto` / `-1`), align to a `vLLM` build that provides it — or surface the upstream capability gap explicitly rather than silently re-introducing hand-rolled memory math.
6. **Explicit User Overrides Honored Verbatim:**
   - If the user explicitly supplies a context length override, forward it verbatim to `vLLM` without altering or clamping it with custom equations.
7. **Live Engine Reporting as Single Source of Truth:**
   - Immediately upon `vLLM` passing `/health`, query `vLLM`'s live `/v1/models` endpoint to read the authoritative active context length (`max_model_len`) and served model metadata. All downstream surfaces (Colab health endpoint, local registry, CLI status banners, and OpenAI clients) MUST display and use that exact engine-reported value — never a guessed or hardcoded placeholder.

### 3.4 Native `llama.cpp` (`llama-server`) Memory & Context Delegation Contract
When serving via `llama.cpp` (`llama-server`), `platodoom` MUST rely strictly on `llama-server`'s own built-in memory auto-fitting and KV-cache management capabilities:

1. **Exclusive Native Auto-Fitting (`--fit on`):**
   - Delegate all GPU-vs-CPU layer offloading, MoE expert tensor placement, compute buffer allocation, and context sizing exclusively to `llama-server`'s built-in parameter fitter (`--fit on` / `llama_params_fit`).
   - Zero hand-rolled `-ngl` layer counts, zero manual tensor-override (`-ot`) math, and zero custom pre-flight memory-subtraction formulas that prematurely block a GGUF artifact `llama-server --fit on` can fit into combined VRAM + Colab High-RAM.
2. **Unified KV Cache Pool & Concurrency Efficiency (`--kv-unified`):**
   - Enable `llama-server`'s native unified KV cache buffer (`--kv-unified`) so parallel slots dynamically share one unified context pool instead of statically partitioning total context across slots.
   - Align slot concurrency (`--parallel`) to actual usage demand (avoiding hardcoded excess idle slots for solo interactive sessions, or using automatic slot management), ensuring a single active user receives 100% of the fitted context window rather than losing half or more of it to idle slots.
3. **Context-Preserving Native Fit Bounds (`--ctx-size 0`, `--fit-ctx`, `--fit-target`):**
   - Unless the user explicitly overrides context length, configure `llama-server` to start from the model's native context ceiling (`--ctx-size 0`) paired with a free-VRAM safety margin (`--fit-target`) and a meaningful minimum context floor (`--fit-ctx`) appropriate for large-context coding/chat workflows on High-RAM Colab instances.
   - Desired outcome: when VRAM is tight on a High-RAM Colab box (e.g., 40 GB A100 with 83.5 GB system RAM), `llama-server`'s native fitter prioritizes offloading excess layers or MoE tensors into host RAM to preserve a generous usable context window, rather than shrinking context down toward `llama.cpp`'s minimal `4096`-token default.
4. **Native Flash Attention & Quantized KV Cache:**
   - Keep `llama-server`'s built-in Flash Attention enabled (`--flash-attn on`) and leverage its built-in KV-cache quantization (`--cache-type-k` / `--cache-type-v`, e.g., `q8_0`) so `llama_params_fit` achieves roughly double the usable context per GiB of VRAM natively with negligible quality impact.
5. **Clean CUDA Binary Provisioning (No Silent CPU Fallback & No Runaway Download Loops):**
   - Provisioning `llama-server` on Colab MUST deterministically select or build a CUDA-enabled binary compatible with the VM's live NVIDIA driver/CUDA runtime without looping through incompatible release archives indefinitely, and MUST verify CUDA GPU enumeration before serving (refusing silent CPU-only execution).
6. **Explicit User Overrides Honored Verbatim:**
   - If the user explicitly supplies a context length override, pass it verbatim via `--ctx-size` without custom arithmetic adjustment.
7. **Live Engine Reporting as Single Source of Truth:**
   - Immediately upon `llama-server` passing `/health`, query its live `/props` and `/v1/models` endpoints to obtain the exact active context length (`n_ctx`), active slot count, multimodal vision status, and true memory placement (`gpu_resident` vs. `hybrid_gpu_cpu_offload`), propagating those exact live facts across all local and remote status views.

### 3.5 Fail-Fast Integrity & Clean Resource Release
- If `vLLM` or `llama-server` itself determines after real hardware profiling that a requested model genuinely cannot fit or initialize on the allocated VM (for example, disk exhausted or weights exceeding combined physical VRAM + host RAM), the system MUST:
  1. Fail fast immediately with the engine's exact, verbatim root-cause diagnostic (never masking it behind generic wrappers or arbitrary fallbacks).
  2. In automated/background sessions (and fatal notebook cell exits where appropriate), actively unassign the Colab runtime so compute units are not burned on a failed session.
  3. Never fabricate a fallback context length, fake `Online` status, or silent unaccelerated CPU-only session.

---

## 4. Operational, Latency & Reliability Budgets

All runtime targets below are grounded in physical hardware, network, and Google Colab runtime constraints:

| Operational Domain | Mandatory Budget / Constraint | Observable Verification Basis |
|---|---|---|
| **Startup Launch Prompt Rendering** | `<= 100 ms` from CLI invocation to interactive prompt display; `0` background browsers or daemons spawned prior to user selection. | Process inspection confirms zero headless Chrome/Brave/chromedriver processes before selection. |
| **Manual Notebook Synthesis (Local)** | `<= 2.0 s` to generate and atomically write the `0o600` `.ipynb` file on local disk. | File mtime/stat, `0o600` permissions, and valid `.ipynb` JSON with stamped bearer token & model config. |
| **Manual Drive Sync Degraded Fallback** | `<= 10.0 s` bounded Drive OAuth check/upload attempt; on auth failure (`invalid_grant`, expired, missing), transitions cleanly to local `.ipynb` handoff with `0` fatal crash. | Live test with expired/missing Drive token succeeds in manual handoff immediately. |
| **Manual Endpoint Verification Probe** | `<= 5.0 s` per live HTTP probe (`/health`, `/v1/models`) with bounded DNS propagation retries for freshly opened tunnels; `0` hardcoded wall-clock boot timeout while awaiting user execution in Colab (FS-029 invariant). | Live manual notebook connection succeeds regardless of how long the user takes to pick a GPU and boot the model. |
| **Single-Pass Engine Startup** | Strictly `1` startup attempt under native auto-sizing (`0` crash-scrape-reload double-load cycles for `vLLM` or `llama.cpp`). | Engine logs show single load and clean transition to `/health` HTTP `200`. |
| **Ephemeral Disk Discipline** | Strictly `1` checkpoint format downloaded per run (`safetensors` for `vLLM` OR `GGUF` for `llama.cpp`), staying safely inside Colab's `~195–205 GB` free ephemeral disk ceiling. | Colab `/content` disk usage reflects only the active engine's format. |
| **Hybrid Offload Throughput Honesty** | Hybrid `llama.cpp` GPU+CPU-RAM offload runs at physical PCIe/DRAM speed (slower than VRAM-resident `vLLM`) without premature proxy timeouts or misleading VRAM-only labels. | Live status truthfully reports `hybrid_gpu_cpu_offload` and completes long-context turns cleanly. |
| **Lease & Warm-Reuse Compatibility** | Manual endpoints register valid session leases and support warm borrowing/switch protection identically to background endpoints, with `0` false rejections from local daemon-PID checks. | Second `platodoom` session can inspect/borrow a healthy manually launched endpoint cleanly. |

---

## 5. Edge Cases, Failure Modes & Deterministic Recovery

| Edge Case / Failure Mode | Mandatory Deterministic Behavior |
|---|---|
| **Google Drive OAuth expired or revoked (`invalid_grant`) during Manual Launch** | Do NOT abort manual launch. Print a concise non-fatal note that Drive sync is unavailable, emit the exact local `.ipynb` file path, and proceed normally to wait for the user's manual Colab connection. |
| **User pastes malformed URL, offline URL, or mismatched bearer token** | Validate URL syntax and live `/health` + bearer-token authentication immediately. On invalid URL, HTTP `401`/`403`, or unreachable host, display the exact reason and allow the user to re-paste a corrected URL or cancel cleanly without crashing the CLI. |
| **User interrupts Manual Launch wait (`Ctrl+C` / `Esc`)** | Exit cleanly with zero background processes left running, leaving local endpoint status cleanly `Offline` (never stuck in `Provisioning` or `Online`). |
| **Non-interactive invocation (one-shot `-p`, piped stdin, CI, subagents)** | Never block on an interactive TTY launch-mode prompt. Honor explicit CLI/config launch mode, or proceed deterministically with non-blocking automated behavior; fail fast with clear diagnostics if manual mode was explicitly requested without a reachable endpoint. |
| **Compatible warm GPU endpoint is already active** | Reuse/adopt the warm endpoint without displaying the Manual-vs-Background launch prompt, unless the user explicitly requested a dedicated new GPU (`--new-gpu`). |
| **Colab leases a different capable GPU than requested (e.g., requested H100/G4, got A100-40GB 83.5 GB RAM)** | Do NOT abort with a hand-rolled VRAM mismatch error. Adapt natively on the leased GPU using `vLLM` or `llama.cpp --fit on` according to the engine policy and report the real detected GPU, engine, memory placement, and active context length truthfully. |
| **Colab leases an undersized GPU where the model genuinely cannot fit even with native auto-fit/offloading** | Allow the engine to report the real physical failure verbatim, fail fast cleanly, release the Colab runtime (in automated/fatal flows), and never silently fall back to unaccelerated CPU-only serving. |
| **Installed `vLLM` wheel does not support a newer native auto-sizing or offloading flag** | Detect engine CLI capability before spawning (zero opaque `unrecognized arguments` crashes). Align to a `vLLM` build with native support or fail fast transparently — never silently re-introduce hand-rolled KV/context math. |
| **User manually closes or disconnects their Colab browser tab mid-session** | Subsequent requests or health checks detect the dead tunnel cleanly, mark the endpoint `Offline` with an accurate diagnostic (not a misleading daemon-crash message), and allow reconnecting or launching a fresh session cleanly. |
| **Model hot-switching (`/model` / switch API) on a manually launched notebook** | Works seamlessly over the authenticated live endpoint; after switching engines or models, re-reads live engine metadata (`/v1/models` or `/props`) and updates active context length, engine, and placement truthfully. |
| **Explicit user context override (`--max-model-len`)** | Passed verbatim to `vLLM` or `llama-server` without custom clamping; if the explicit value exceeds physical memory, the engine's own native error surfaces verbatim. |

---

## 6. Objectively Measurable `{correct required outputs}` & Acceptance Criteria

Implementation is **`{sufficient}`** if and only if **every** criterion below is objectively verified against live runtime execution (not mocks alone):

### 6.1 Part 1 Acceptance Criteria (Manual vs. Background Launch)
1. **Startup Prompt & Warning:** Starting `platodoom` interactively when a new Colab runtime is needed displays a prompt offering **Manual launch (Recommended)** and **Background launch (Headless Selenium)**, containing an explicit warning that **Google Colab prefers manual launches**, before any headless browser is started.
2. **Safe Default & Clean Cancel:** Pressing `Enter` selects Manual launch; interrupting cancels cleanly with `0` Chrome/Brave/chromedriver/daemon processes spawned.
3. **Zero-Drive-OAuth Manual Handoff:** Even when Google Drive OAuth credentials are missing or revoked (`invalid_grant`), selecting Manual launch succeeds within `<= 2.0 s` (after bounded Drive check), writes a `0o600` `.ipynb` file containing the session's model/engine config and bearer token, and prints clear manual upload/run instructions.
4. **Manual Endpoint Connection & Daemon-Gate Exemption:** Running the generated notebook manually in a regular browser on Google Colab (e.g., on an A100-40GB, A100-80GB, H100, or G4 leased via Colab's UI) and supplying/discovering its tunnel URL connects `platodoom` cleanly to `Online` status, passes authenticated `/health`, `/v1/models`, and live chat completion verification, and is **never** rejected for missing a local Selenium Keep-Alive Daemon PID.
5. **Truthful Ownership & Exit Notice:** Session status identifies the connection as Manual Colab alongside real GPU, engine, placement, and active context length; exiting releases local leases and reminds the user that their manual Colab browser tab remains under their control.
6. **Non-Interactive & Background Parity:** Non-interactive runs never block on the prompt; selecting Background launch (or passing the background flag) executes headless Selenium provisioning without regression.

### 6.2 Part 2 Acceptance Criteria (Engine-Native `vLLM` & `llama.cpp` Sizing)
7. **Zero Residual Hand-Rolled Memory/Context Math:** Codebase verification confirms elimination of custom KV-cache byte calculators, VRAM headroom equations, context-clamping formulas, crash-scrape-and-multiply retry loops, manual layer-split math, and hardcoded context-length fallbacks across the LLM serving stack.
8. **Native `vLLM` Auto-Sizing Verified Live:** Booting a model via `vLLM` without an explicit context override uses `vLLM`'s native automatic context-length fitting (and native CPU KV/embedding offloading where applicable on Colab High-RAM) to reach `/health` HTTP `200` in **one single boot pass** with zero crash-retry reload, and `platodoom` reports the exact `max_model_len` returned by live `/v1/models`.
9. **Native `llama.cpp` Auto-Fit Verified Live:** Booting a large/oversized GGUF model (such as Qwen 4 35B on a 40 GB A100 with 83.5 GB System RAM) via `llama-server` uses native `--fit on`, `--kv-unified`, `--flash-attn on`, native KV quantization (`q8_0`), `--ctx-size 0`, and context-preserving `--fit-ctx` / `--fit-target` settings without manual layer math; solo sessions are not split across idle parallel slots; and `platodoom` reports the exact `n_ctx` and GPU/CPU placement returned by live `/props` and `/v1/models`.
10. **Adaptive Boot Across Neighboring Big GPUs:** A notebook initially generated for one high-tier GPU (e.g., G4 or H100) boots and serves Qwen 4 cleanly when Google Colab leases an A100-40GB High-RAM, A100-80GB High-RAM, H100, or G4 — without false hardcoded VRAM-mismatch rejections.
11. **Fail-Fast Truthfulness Verified Live:** Attempting to run an explicitly incompatible or physically oversized configuration surfaces the engine's verbatim root-cause diagnostic immediately, never silently falls back to CPU-only execution, and cleanly releases billed runtimes on automated fatal failure.

---

## 7. Physical Feasibility Verdict & Pre-Implementation Verification Notes

**Feasibility Verdict:** **`FEASIBLE`**

All requirements in Parts 1 and 2 are physically achievable within Google Colab's real hardware envelopes (`A100-40GB / 83.5 GB RAM`, `A100-80GB / 167 GB RAM`, `H100 / 167 GB RAM`, `G4 / 180 GB RAM`, `~195–205 GB` free disk) and directly match documented native features of `vLLM` and `llama.cpp` (`llama-server`). Two empirical realities MUST be verified live by downstream planning/implementation agents rather than assumed:

1. **Upstream `vLLM` Build Compatibility for Native Auto-Context & KV Offloading:** Before committing exact flag invocations for `vLLM`, downstream verification MUST empirically confirm against the live installed `vLLM` runtime(s) (both standard `vLLM` and the Qwen4-capable `vLLM` wheel) that `--max-model-len auto` / `-1` and `--kv-offloading-size` are supported on those exact builds (upgrading/aligning the pinned build if needed rather than re-introducing custom memory math), and verify safe KV-cache dtype behavior across Ampere (`sm_80`), Hopper (`sm_90`), and Blackwell (`sm_120`).
2. **Physical Throughput Envelope on Hybrid Offload:** On a 40 GB A100 (`83.5 GB` System RAM), hybrid `llama.cpp` GGUF execution with CPU-RAM offload for large models and large context windows is physically bounded by host DRAM and PCIe bandwidth. Operational expectations and status displays must reflect this truthfully as hybrid GPU+CPU offload rather than VRAM-only speed.


## Discovery Artifact: `codebase-map.md`
# Codebase & Dataflow Map — FS-032 Part 1 of 2 (Manual vs. Background Colab Launch Selection)

**Run ID:** `20261224T214009-140-2zlo`  
**Specification Scope:** [functional_specification_032.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261224T214009-140-2zlo/functional_specification_032.md) **Part 1 ONLY** (`§2`, `§6.1`, and Part 1 rows of `§4` & `§5`), per Blackboard Scope Override `[seq=#1]`.  
**Deferred Scope (Out of Bounds for Part 1):** Part 2 (`§3` / `§6.2` engine-native `vLLM` / `llama.cpp` memory and context sizing math in `curation/colab_server.py`, `platodoom/catalog.py`, and `notebooks/serve_sandcastle_vllm.ipynb` — inspected read-only strictly for HTTP endpoint/metadata/tunnel/shutdown contracts).  
**Excluded Subsystems:** `platodoom/films*.py`, `platodoom/channels*.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/visual_styles.py`, `platodoom/afk/`, `platodoom/rsi/`, `web/`, `server/`, `notebooks/MiniMax_H3_*.ipynb`.  
**Authoritative Vocabulary:** Aligned with [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261224T214009-140-2zlo/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`).

---

## 1. Current Project Shape & Active Entry Points

`platodoom-cli` is a dual Node-launcher + Python-runtime CLI (`v1.6.1`, [package.json](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261224T214009-140-2zlo/package.json)):

```text
platodoom-cli/
├── bin/platodoom.mjs                     # Node bin entrypoint: bootstraps <ws>/.platodoom/runtime/ & spawns `python -m platodoom.cli`
├── src/index.mjs                         # Node JS SDK config resolver (`resolvePlatoConfig`) & CLI wrapper
├── platodoom/
│   ├── bundle.py                         # Hermetic runtime bundler (`RUNTIME_BUNDLE_MANIFEST`, 177 entries, mirrored in bin/platodoom.mjs)
│   ├── config.py                         # 5-level hierarchical config store & atomic 0o600 JSON persistence
│   ├── cli.py                            # Python CLI parser (`build_arg_parser`) & startup / subcommand dispatcher (`main`)
│   ├── repl.py                           # Interactive REPL loop, banners, startup prompts, slash UI, goodbye handling
│   ├── session.py                        # `PlatoSession`: warm attach, endpoint lifecycle, `/status`, `/exit`, `/shutdown`, slash router
│   ├── terminal_ui.py                    # Pure-stdlib POSIX TTY raw-mode guard, key decoder (`Esc`, `Ctrl+C`, `Ctrl+O`), line editor, picker
│   ├── leases.py                         # `fcntl.flock(LOCK_EX)` per-endpoint ownership/borrower lease registry (`<home>/leases/`)
│   ├── onboarding.py                     # First-run 3-step onboarding & `platodoom auth` / `/auth` status
│   ├── swarm.py                          # Multi-directory/multi-model swarm & `list_active_sessions()` (consumed by `platodoom sessions`)
│   └── standby.py                        # Small-tier (`T4`/`v5e-1`) standby registry sync & watchdog
├── scripts/
│   ├── provision_colab_serving.py        # Notebook synthesis (Cells 1–6), Drive upload, local `.ipynb` writer, headless Selenium Keep-Alive Daemon, warm discovery, FR-7.1 daemon-liveness enforcement
│   └── qwen_worktree_agent.py            # Non-interactive worktree agent caller of `ensure_colab_serving_endpoint`
├── curation/
│   ├── api_client.py                     # URL normalization, bearer token resolution, `/health` & `/v1/models` probes, registry read/write
│   └── colab_server.py                   # [Read-only contract] Port-8000 Colab supervisor (`/health`, `/v1/models`, `/v1/chat/completions`, `/v1/internal/switch-model`, `/v1/internal/shutdown`)
├── notebooks/
│   └── serve_sandcastle_vllm.ipynb       # [Read-only template] Checked-in secret-free 7-cell template (1 markdown + 6 code cells)
└── tests/
    ├── test_fs015_local_control_plane.py # Bundle parity (asserts 177 items), config, api_client, switch/shutdown/status tests
    ├── test_fs024_terminal_ux_and_routing.py # Real PTY tests (editor, Ctrl+O, /clear, /resume), warm attach, bundle parity
    ├── test_fs029_native_engine_lifecycle_no_timers.py # Zero-boot-timer signatures, checked-in notebook byte parity, bundle parity
    ├── test_qwen4_cli_session_vision.py  # `cli.main()` TTY startup prompt tests (mocks `prompt_preboot_vision_choice` & `run_interactive_repl`)
    ├── test_colab_auth_dbsc_sync.py      # Headless Chrome profile DBSC/cookie sync tests
    └── test_colab_drive_notebook_sync.py # Drive OAuth/upload test harness (films Drive sync; reference pattern for loopback HTTP Drive tests)
```

### Active Startup & Invocation Entry Points
1. **CLI Shell Entry (`bin/platodoom.mjs` L1–536 -> `platodoom/cli.py:main` L702–1580):**
   - `bin/platodoom.mjs` materializes `<cwd>/.platodoom/{runtime,sessions,leases,cache,standby,config.json}` (mirroring `platodoom/bundle.py:RUNTIME_BUNDLE_MANIFEST` and `DEFAULT_USER_CONFIG_SCHEMA`), sets `PLATODOOM_HOME`, `PLATODOOM_USER_HOME`, `PLATODOOM_HOME_IS_WORKSPACE=1`, `PLATODOOM_WORKSPACE_HOME`, and spawns `python -m platodoom.cli <argv>`.
   - `platodoom/cli.py:main()` handles early-exit subcommands (`skills`, `sandcastle`, `rsi`, `afk`, `standby`, `films`, `web-api`, `batch`, `watchdog`, `auth`, `models`, `sessions`/`history`, `config`, `init`, `swarm`, `cache-model`), then enters the **interactive REPL** or **one-shot `-p/--prompt`** path (L1026–1580).
2. **Interactive Startup Path Today (`platodoom/cli.py` L1026–1579 -> `platodoom/repl.py:run_interactive_repl` L2002–3099):**
   - Resolves 5-level config via `_resolve_config(cli_overrides=...)` (`platodoom/config.py:resolve_platodoom_config`).
   - Handles `--resume` picker if requested (L1069–1144).
   - If `args.prompt is None and not args.json` and `not args.non_interactive` and `not args.no_colab` and `not args.endpoint` and `sys.stdin.isatty()`: checks `should_run_first_run_onboarding(cfg)` (L1172–1191).
   - Instantiates `session = PlatoSession(**session_kwargs)` (L1265–1306):
     - Inside `PlatoSession.__init__` (L1993–2030), if `self.endpoint_url is None` and `default_backend == "colab"` and `_should_attempt_warm_discovery()` (false when `--new-gpu`), attempts fast warm attach (`allow_inplace_switch=False`, `probe_timeout_sec=0.65`).
   - Second warm-attach attempt in `cli.py` (L1318–1337): if still `session.endpoint_url is None` and `not args.endpoint` and `not args.new_gpu`, runs `session.try_attach_warm_endpoint(..., allow_inplace_switch=not args.no_colab, probe_timeout_sec=0.65, force_switch=args.force_switch)`.
   - Pre-boot Vision prompt in `cli.py` (L1347–1399): if `args.prompt is None and session.endpoint_url is None and args.enable_vision is None` and `should_prompt_preboot_vision(...)`, calls `prompt_preboot_vision_choice(...)`.
   - **Important Current Behavior (Lazy Provisioning):** `cli.py` (L1579) calls `run_interactive_repl(session)` with `auto_provision_on_start=False`. Neither `cli.py` nor `run_interactive_repl()` currently triggers Colab provisioning until the user submits their **first chat turn**, at which point `PlatoSession.run_turn()` (L7911–7912) unconditionally calls `self.ensure_endpoint(auto_provision=not self._no_colab, headless_launch=True)`.
   - **Other Provisioning Triggers:**
     - `platodoom/repl.py:run_interactive_repl` L2204–2207 (when `auto_provision_on_start=True`): calls `session.ensure_endpoint(auto_provision=True, headless_launch=True)`.
     - `platodoom/session.py:switch_model` L5285–5315 (when `transition_mode == "isolated_gpu"` due to active leases on existing warm GPU): calls `ensure_colab_serving_endpoint(..., headless_launch=True)` directly.
     - `platodoom/cli.py:main` L1417–1577 (one-shot `-p`): calls `session.run_turn()` -> `session.ensure_endpoint(auto_provision=not self._no_colab, headless_launch=True)`.
     - `platodoom/swarm.py:run_single_gpu_multi_model_agents` L1001–1014, `platodoom/standby.py:provision_standby_small_instance` L409–422, `scripts/qwen_worktree_agent.py` L407/788/834, and `scripts/provision_colab_serving.py:main` L8359–8707: non-interactive / automated callers of `ensure_colab_serving_endpoint`.

---

## 2. Current End-to-End Runtime Dataflow & Storage Topology

### 2.1 Configuration Hierarchy (5 Levels)
Implemented in [platodoom/config.py:resolve_platodoom_config](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261224T214009-140-2zlo/platodoom/config.py#L722-L1018) (mirrored in `src/index.mjs:resolvePlatoConfig` L35–134 and `bin/platodoom.mjs` L286–406):
1. **Level 1:** `cli_overrides` dict from `platodoom/cli.py` flags.
2. **Level 2:** Environment variables (`PLATODOOM_MODEL`, `PLATODOOM_GPU`, `PLATODOOM_ENGINE`, `PLATODOOM_ENDPOINT_URL`/`SANDCASTLE_VLLM_URL`, `PLATODOOM_TUNNEL_TOKEN`/`SANDCASTLE_VLLM_API_KEY`, `PLATODOOM_HF_TOKEN`/`HF_TOKEN`, `NGROK_AUTHTOKEN`, `PLATODOOM_GCS_BUCKET`, etc.).
3. **Level 3:** `<workspace_root>/.platodoom.json` (git-safe, `0o644`, secret keys stripped by `_FORBIDDEN_PROJECT_SECRET_KEYS`).
4. **Level 4:** `<platodoom_home>/config.json` (`0o600`, written atomically via `atomic_write_json` + `set_user_config_value`).
5. **Level 5:** `DEFAULT_USER_CONFIG_SCHEMA` (`platodoom/config.py` L26–146). Currently `colab` contains only `max_concurrent_sessions`, `subscription_tier`, `keepalive_interval_sec` — **no `launch_mode` key exists yet**.

### 2.2 Session State, Endpoint Registries, Leases & Notebook Artifacts on Disk
| Storage Path | Mode | Writer / Reader | Purpose & Fields |
|---|---|---|---|
| `<platodoom_home>/config.json` | `0o600` | `platodoom/config.py` (`load_user_config`, `save_user_config`, `set_user_config_value`) | User defaults, `colab.*`, `auth.*`, `storage.*`, `onboarding.*` |
| `<platodoom_home>/sessions/<session_slug>/endpoint.json` & `colab_endpoint.json` | `0o600` | `PlatoSession.save_state()` (`session.py` L2110–2198), `register_colab_qwen_endpoint()` (`provision_colab_serving.py` L807–879, `api_client.py` L1000–1090) | Active `endpoint_url`, `bearer_token`, `active_model`, `gpu_tier`, `vram_total_gb`, `active_engine`, `memory_placement`, `active_context_length`, `gpu_role`, `owner_session_slug`, `owned_daemon_pid`, `adopted_daemon_pid`, `daemon_pid`, `daemon_session_slug`, `status` |
| `<platodoom_home>/sessions/<session_slug>/session.json` & `messages.json` & `transcript.jsonl` | `0o600` | `PlatoSession.save_state()`, `append_transcript_event()` | Secret-redacted conversation metadata, history, and JSONL events |
| `<platodoom_home>/sessions/<session_slug>/serve_platodoom_<session_slug>.ipynb` | `0o600` | `_write_ephemeral_local_notebook()` (`provision_colab_serving.py` L5083–5138) | Synthesized self-contained notebook with stamped model/engine/vision/context config & bearer token |
| `<platodoom_home>/sessions/<session_slug>/keepalive.{lock,pid}` & `colab_keepalive.pid` & `keepalive_daemon.log` | `0o644` / `0o600` | `resolve_directory_lock_paths()`, `try_acquire_directory_lock()`, `write_directory_daemon_pid_record()` | Local headless Selenium Keep-Alive Daemon lock & PID tracking (**absent for Manual Launch**) |
| `<platodoom_home>/leases/<sha256_24(norm_url)>.{json,lock}` | `0o600` | `platodoom/leases.py` (`acquire_lease`, `inspect_endpoint_leases`, `release_lease`, `heartbeat_lease`, `try_claim_idle_gpu_for_switch`, `rebind_session_lease`, `mark_endpoint_forced_offline`, `migrate_endpoint_leases`) | `fcntl.flock(LOCK_EX)` atomic multi-session ownership & borrower coordination; stores `owner_session_slug`, `owner_pid`, `owner_daemon_pid`, `daemon_session_slug`, `status`, `offline_reason`, `leases{}` |
| `<platodoom_home>/standby/endpoint.json` | `0o600` | `platodoom/standby.py` (`write_standby_endpoint`, `sync_standby_from_live_small_endpoint`) | Small-tier (`T4`/`v5e-1`) warm endpoint mirror |
| `<project_root>/.sandcastle/colab_qwen_endpoint.json` & `~/.sandcastle/daemons/<dir_slug>/colab_qwen_endpoint.json` | `0o600`/`0o644` | `register_colab_qwen_endpoint()` (pipeline/directory mode, when `session_slug is None`) | Directory-scoped endpoint registry for non-interactive pipelines |
| `~/.mcp-colab/token.json` & `~/.mcp-colab/credentials.json` | `0o600` | `_get_valid_drive_access_token()` (`provision_colab_serving.py` L1991–2056) | Google Drive OAuth token/refresh credentials (optional; may be missing, expired, or `invalid_grant`) |
| `gs://<bucket>/endpoints/colab_qwen_endpoint_<slug>.json` | Remote (redacted) | Cell 5 (`_build_cell5_tunnel_code` L2921–2933) / `publish_endpoint_to_gcs()` & `fetch_gcs_published_endpoint()` (`provision_colab_serving.py` L1908–1979) | Optional remote auto-discovery blob with `bearer_token` stripped (`auth_required: true`) |

### 2.3 Current Colab Provisioning & Endpoint Verification Dataflow
```text
[CLI/REPL/Session]
  1. Warm check: PlatoSession.try_attach_warm_endpoint()
       -> discover_warm_colab_endpoints() scans standby/, .sandcastle/, sessions/*/endpoint.json in parallel
       -> probes /v1/models (and /health if generic "A100" tier needs VRAM disambiguation)
       -> checks platodoom.leases.inspect_endpoint_leases()
       -> exact_model_loaded => _adopt_warm_endpoint_record(role="borrower") + acquire_lease()
       -> compatible_warm_switch (if idle) => try_claim_idle_gpu_for_switch() + switch_model()

  2. Provisioning (currently headless-only): PlatoSession.ensure_endpoint(auto_provision=True, headless_launch=True)
       -> scripts/provision_colab_serving.py:ensure_colab_serving_endpoint(...)
         Step 0: if explicit_url -> probe_colab_qwen_endpoint() -> register_colab_qwen_endpoint()
         Step 1: check local registry -> probe -> FR-7.1 gate: is_endpoint_daemon_verified()
         Step 1b: cross-registry warm discovery
         Step 2: check GCS blob (fetch_gcs_published_endpoint) -> probe -> FR-7.1 gate: is_endpoint_daemon_verified()
         Step 3: optional SANDCASTLE_COLAB_PROVISION_CMD
         Step 4: if is_directory_daemon_alive() -> wait_for_directory_daemon_endpoint()
         Step 5: mint `sk-plato-<64hex>` bearer token if missing -> spawn_directory_keepalive_daemon()
                 -> child `--keepalive-daemon` calls sync_serve_notebook_to_google_drive()
                 -> falls back to _write_ephemeral_local_notebook() + _upload_local_notebook_in_colab_browser()
                 -> run_headless_colab_session() runs headless Selenium Chrome (`headless_<slug>`)
                 -> parent polls endpoint.json via wait_for_directory_daemon_endpoint()
         Return: registers owner lease via acquire_lease(role="owner", daemon_pid=...)
```

### 2.4 Colab Notebook & Server Contract (Read-Only Awareness for Part 1)
- **Notebook Synthesis (`_build_headless_drive_notebook_bytes`, `provision_colab_serving.py` L3737–4043):**
  - Loads `notebooks/serve_sandcastle_vllm.ipynb` in memory (never mutates the checked-in template) and regenerates Cells 1–6.
  - Stamps `PLATODOOM_MODEL`, `PLATODOOM_GPU`, `PLATODOOM_ENGINE`, `PLATODOOM_GGUF_REPO`, `PLATODOOM_GGUF_FILE`, `PLATODOOM_MAX_MODEL_LEN`, `SANDCASTLE_VLLM_ENABLE_VISION`, `PLATODOOM_TUNNEL_TOKEN`, `SANDCASTLE_VLLM_API_KEY`, `PLATODOOM_HF_TOKEN`, `HF_TOKEN`, `PLATODOOM_TUNNEL_PROVIDER`, `NGROK_AUTHTOKEN`, `SANDCASTLE_DIR_SLUG`, and `PLATODOOM_CATALOG_PAYLOAD`.
  - **Gap for State 2 GCS Auto-Discovery:** Currently `_build_headless_drive_notebook_bytes` does **not** stamp `PLATODOOM_GCS_BUCKET` / `PLATODOOM_GCS_PROJECT` into `extra_env_lines` (even when configured in `config.json`/env), so Cell 5's `if _c5_bucket_name:` GCS publication block (L2924–2935) only runs if `PLATODOOM_GCS_BUCKET` is injected into the notebook environment.
  - **Gap for Manual Cell 6 Behavior:** Cell 1 & `env_bootstrap` currently hardcode `SANDCASTLE_HEADLESS_SERVING = '1'`. In Cell 6 (L3160–3186), `HEADLESS_SERVING=True` performs DNS retry + loopback fallback (actually helpful for manual launches too!), while Cell 5 prints:
    `PLATODOOM DUAL-ENGINE PUBLIC ENDPOINT (<engine>): <public_url>/v1/chat/completions` and `SANDCASTLE_COLAB_ENDPOINT_JSON:{...}`.
- **Port-8000 HTTP Surface (`curation/colab_server.py` L7233–7580):**
  - Auth: `_is_authenticated()` validates `Authorization: Bearer <expected_token>` against `PLATODOOM_TUNNEL_TOKEN` / `SANDCASTLE_VLLM_API_KEY`; returns HTTP `401` JSON on mismatch.
  - `GET /health`: returns `status`, `loaded`, `model`, `engine`, `checkpoint_id`, `memory_placement`, `accelerator_name`, `gpu_tier`, `compute_capability`, `vram_total_gib`, `vram_free_gib`, `host_ram_total_gib`, `host_ram_available_gib`, `active_context_length`, `vision`.
  - `GET /v1/models`: returns `{"object": "list", "data": [...]}` with `id`, `root`, `engine`, `backend`, `memory_placement`, `max_model_len`, `active_context_length`, `gpu_tier`, `compute_capability`, `vram_total_gib`, `host_ram_total_gib`, `vision`, `input_modalities`.
  - `POST /v1/internal/switch-model` & `GET /v1/internal/switch-status`: authenticated live model hot-swap (works identically on manually launched Colab notebooks!).
  - `POST /v1/internal/shutdown`: authenticated remote teardown with `{"unassign_runtime": true, "reason": ...}` that calls `google.colab.runtime.unassign()` inside Colab (usable for optional explicit remote unassignment on `/shutdown` from Manual Colab!).

---

## 3. Existing Modules & Functions to Reuse (Zero Shadow Code)

Downstream planners and implementers MUST reuse and extend these existing primitives rather than writing duplicate implementations:

### 3.1 Notebook Synthesis, Local `.ipynb` Write & Drive Sync (`scripts/provision_colab_serving.py`)
- `_build_headless_drive_notebook_bytes(gpu_profile=None, repo_dir=None, notebook_path=None, session_slug=None, model_alias=None, bearer_token=None, gpu_override=None, stack_preset=None, stack_models=None, agent_counts=None, model_allocations=None, enable_vision=None, engine_preference=None, gguf_repo_id=None, gguf_file=None, max_model_len=None, catalog_payload=None, include_local_secrets=True) -> bytes` (L3737–4043)
  - Already synthesizes complete 7-cell `.ipynb` bytes in memory with stamped model/engine/vision/context config and bearer token without mutating `notebooks/serve_sandcastle_vllm.ipynb`.
- `_write_ephemeral_local_notebook(gpu_profile=None, *, repo_dir=None, session_slug=None, model_alias=None, bearer_token=None, gpu_override=None, stack_preset=None, stack_models=None, agent_counts=None, model_allocations=None, enable_vision=None, engine_preference=None, gguf_repo_id=None, gguf_file=None, max_model_len=None) -> Optional[Path]` (L5083–5138)
  - Writes `<session_dir>/serve_platodoom_<effective_slug>.ipynb` with `0o600` permissions. **Upgrade in-place** to atomic write (`tempfile.mkstemp` + `os.fchmod(fd, 0o600)` + `fsync` + `os.replace`) so there is zero `umask` permission window (FS-032 `§4`).
- `sync_serve_notebook_to_google_drive(..., raise_on_error=False) -> Optional[str]` (L4067–4236) + `get_last_drive_sync_error() -> Optional[str]` (L1986–1988) + `_get_valid_drive_access_token(raise_on_error=False) -> Optional[str]` (L1991–2056)
  - Already returns `https://colab.research.google.com/drive/<file_id>` on success, or `None` with diagnostic stored in `LAST_DRIVE_SYNC_ERROR` / `LAST_DRIVE_AUTH_ERROR` on `invalid_grant` / missing / expired OAuth!
  - **Budget Gap to Fix in Place:** Currently uses per-request `timeout=10` (OAuth) + `timeout=10` (search) + `timeout=20` (upload) = up to `40s` worst-case; add a bounded `timeout_budget_sec: float = 10.0` parameter so Manual Launch enforces FS-032 `§4`'s `<= 10.0 s` bounded Drive check/upload budget cleanly.
- `fetch_gcs_published_endpoint(repo_dir=None, include_global=False, session_slug=None) -> Optional[Dict[str, Any]]` (L1908–1950)
  - Already polls `gs://<bucket>/endpoints/colab_qwen_endpoint_<session_slug>.json` with `timeout=5` when GCS is configured; reusable directly for FS-032 `§2.4 State 2` automatic discovery!
- `register_colab_qwen_endpoint(...)` (L807–879), `update_registry_status(...)` (L1835–1884), `mark_endpoint_offline(...)` (L1887–1905), `_extract_live_probe_model_metadata(...)` (L688–804)
  - Reuse for registering, updating, and cleaning up manual-launch endpoints identically to background endpoints.

### 3.2 Endpoint Probing, URL Normalization & Bearer Token Resolution (`curation/api_client.py`)
- `normalize_colab_endpoint_url(raw_url: str) -> str` (L819–832): normalizes bare host, `/v1`, or `/v1/chat/completions` into canonical `.../v1`.
- `resolve_serving_bearer_token(bearer_token=None, api_key=None, record=None) -> str` (L1251–1273).
- `is_transient_tunnel_dns_error(exc, endpoint_url="") -> bool` (L1389–1415).
- `probe_colab_health(endpoint_url, *, bearer_token=None, api_key=None, timeout_sec=5.0) -> Dict[str, Any]` (L1418–1481).
- `probe_colab_qwen_endpoint(endpoint_url, api_key=None, timeout_sec=5.0, verify_inference=False, verify_vision_inference=False, inference_timeout_sec=None, expected_model=None, bearer_token=None, dns_retry_window_sec=0.0, dns_retry_interval_sec=1.5, allow_local_loopback_fallback=False, fetch_health=False, ...) -> Dict[str, Any]` (L1516–2154).
  - Already enforces `strict_timeout <= 5.0 s`, bounded `dns_retry_window_sec` DNS propagation retries, `fetch_health=True` live telemetry extraction, and structured `endpoint_state` (`healthy`, `unauthorized`, `model_mismatch`, `switching`, `engine_crashed`, `engine_unloaded`, `tunnel_unreachable`).
  - **Specific Gap to Extend:** Currently classifies only HTTP `401` as `auth_error=True` / `endpoint_state="unauthorized"`; HTTP `403` falls through to `tunnel_unreachable` (L1581, L1712, L2115). FS-032 `§2.4 State 3` & `§5` explicitly require fail-fast auth diagnostics on **both** HTTP `401` and `403`!

### 3.3 Lease & Multi-Session Ownership Coordination (`platodoom/leases.py`)
- `acquire_lease(...)` (L412–531), `inspect_endpoint_leases(...)` (L822–876), `release_lease(...)` (L643–699), `heartbeat_lease(...)` (L702–751), `rebind_session_lease(...)` (L754–819), `try_claim_idle_gpu_for_switch(...)` (L534–640), `mark_endpoint_forced_offline(...)` (L931–980), `migrate_endpoint_leases(...)` (L983–1085), `list_all_endpoint_leases(...)` (L1132–1159).
- Note: `owner_alive` (`_build_inspection_summary` L353) already uses `owner_pid` (the CLI process PID, NOT `owner_daemon_pid`), so active manual sessions naturally show `owner_alive=True` and support warm borrowing and switch protection with zero hacks!

### 3.4 Interactive POSIX Terminal UI (`platodoom/terminal_ui.py` & `platodoom/repl.py`)
- `platodoom/terminal_ui.py`:
  - `is_interactive_tty(fd=None, *, check_stdout=True) -> bool` (L61–77)
  - `RawTerminalGuard(fd, *, enable_bracketed_paste=False, hide_cursor=False, stream=None)` (L146–247)
  - `read_key_event(fd, *, disambig_sec=0.035) -> KeyEvent` (L283–463): cleanly distinguishes `enter`, `esc`, `ctrl_c`, `ctrl_d`, `eof`, `up`, `down`, `paste`, `char`.
  - `InteractiveLineEditor` (L514–840): supports bracketed paste (crucial for pasting long Colab tunnel URLs cleanly!).
- `platodoom/repl.py`:
  - `should_prompt_preboot_vision(...)` (L782–803) & `prompt_preboot_vision_choice(...)` (L806–828): exact structural pattern to follow for `should_prompt_colab_launch_mode(...)` & `prompt_colab_launch_mode(...)`.
  - `render_session_banner(session)` (L989–1129), `render_compact_top_left_welcome(session)` (L1457–1522), `emit_terminal_goodbye(...)` (L405–436).

### 3.5 Session Lifecycle & Remote Unassign (`platodoom/session.py`)
- `PlatoSession._generate_bearer_token()` (L410–413) / `platodoom.security.generate_ephemeral_tunnel_token()` (L524–526): mints `sk-plato-<64hex>`.
- `PlatoSession._ingest_live_telemetry(payload)` (L3083–3153): already ingests live `engine`, `gpu_tier`, `vram_total_gib`, `vram_free_gib`, `host_ram_total_gib`, `host_ram_available_gib`, `memory_placement`, `active_context_length`, `vision`, and reconciles physical GPU tier.
- `PlatoSession._request_remote_colab_shutdown(endpoint_url, *, reason, timeout_sec=6.0)` (L3155–3196): already sends authenticated `POST <origin>/v1/internal/shutdown` with `{"unassign_runtime": true, "reason": ...}`!
- `PlatoSession._adopt_warm_endpoint_record(...)` (L3225–3385) & `PlatoSession.try_attach_warm_endpoint(...)` (L3387–3614).

---

## 4. Required Code Edits, New Components, Callers & Empirical Traps

### 4.1 Configuration & CLI Flag Parity
| File | Exact Targets | Required Changes |
|---|---|---|
| [platodoom/config.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261224T214009-140-2zlo/platodoom/config.py) | `DEFAULT_USER_CONFIG_SCHEMA["colab"]` (L35–39), `_CONFIG_KEY_ALIASES` (L574–593), `resolve_platodoom_config()` (L722–1018) | Add `colab.launch_mode` (e.g., `"ask"` default for interactive prompting, with valid values `"ask"`, `"manual"`, `"background"`), config alias (`"colab_launch_mode"` / `"launch_mode"` -> `"colab.launch_mode"`), Level 3 `.platodoom.json` support, Level 2 env var (`PLATODOOM_COLAB_LAUNCH` / `PLATODOOM_COLAB_LAUNCH_MODE`), Level 1 CLI override normalization, and top-level convenience key. |
| [bin/platodoom.mjs](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261224T214009-140-2zlo/bin/platodoom.mjs) & [src/index.mjs](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261224T214009-140-2zlo/src/index.mjs) | `defaultCfg.colab` (`bin/platodoom.mjs` L294–298), `base.colab` & env/override parsing (`src/index.mjs` L45–134), `RUNTIME_BUNDLE_MANIFEST` (`bin/platodoom.mjs` L14–185 & `platodoom/bundle.py` L29–207) | Mirror `colab.launch_mode` default in `bin/platodoom.mjs` & `src/index.mjs`. **Bundle Manifest Trap:** `tests/test_fs015_local_control_plane.py` L128 asserts `len(RUNTIME_BUNDLE_MANIFEST) == 177`, and 6 test files assert exact list parity between `platodoom/bundle.py` and `bin/platodoom.mjs`. Keep Part 1 inside existing modules (no new files needed -> manifest stays 177), OR if a new file is added, update BOTH manifests and `test_fs015_local_control_plane.py` L128. |
| [platodoom/cli.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261224T214009-140-2zlo/platodoom/cli.py) | `build_arg_parser()` (L598–690), `main()` (L1026–1580) | Add explicit CLI flags (e.g., `--colab-launch {ask,manual,background}` and/or `--manual-colab` / `--background-colab` mutually exclusive helpers). Forward into `cli_overrides` and `PlatoSession(**session_kwargs)`. Implement deterministic FS-032 `§2.1` startup gate order **before** any headless browser/daemon is spawned: (1) bypass on `--endpoint`, `--no-colab`, warm GPU attached (unless `--new-gpu`), or explicit launch mode; (2) interactive TTY prompt (with `<= 100 ms` render, explicit warning that **Google Colab prefers manual launches**, `Enter` -> Manual default, `Ctrl+C`/`Esc` -> clean abort with 0 processes spawned); (3) non-interactive safety (`-p`, `--non-interactive`, `--json`, piped non-TTY stdin): NEVER block on keyboard input; if manual explicitly requested without endpoint, fail fast with actionable message; default non-interactive preserves non-blocking background behavior. |

### 4.2 Startup Prompt, Manual Launch Handoff & In-Session `/connect`
| File | Exact Targets | Required Changes |
|---|---|---|
| [platodoom/repl.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261224T214009-140-2zlo/platodoom/repl.py) | Add launch-mode selector & manual-handoff wait UI near L770–830; update `render_session_banner()` (L989–1129), `render_compact_top_left_welcome()` (L1457–1522), `run_interactive_repl()` (L2002–3099) | - Add `should_prompt_colab_launch_mode(...)` and `prompt_colab_launch_mode(...)` presenting **[1] Manual launch (Recommended)** and **[2] Background launch (Headless Selenium)** with prominent warning that **Google Colab prefers manual launches**, `Enter` defaulting to Manual, and instant `Esc`/`Ctrl+C` cancellation (using `terminal_ui.RawTerminalGuard` + `read_key_event` on interactive TTY, with `input_fn` fallback for tests).<br>- Add interactive Manual Launch handoff workflow (`run_manual_colab_launch_flow(...)`): displays clickable Drive Colab URL (when Drive sync succeeds) AND/OR exact `0o600` local `.ipynb` path + plain upload/GPU-select/Run-all steps (zero crash on missing/expired/`invalid_grant` Drive OAuth); waits with **zero hardcoded wall-clock cutoff** accepting direct pasted HTTPS tunnel URL (paired automatically with session's baked-in bearer token, or optional external token override) while optionally polling GCS auto-discovery (`fetch_gcs_published_endpoint`) when GCS is configured; validates malformed URLs, HTTP `401`/`403`, or unreachable hosts immediately and lets user re-paste or cancel cleanly (`Ctrl+C`/`Esc`) leaving status `Offline` and 0 orphaned processes.<br>- Update `render_session_banner()` and `render_compact_top_left_welcome()` to truthfully label **Manual Colab** vs **Background Colab** alongside engine, GPU, memory placement, and active context length.<br>- Update `run_interactive_repl()` exit handlers (L2386–2394, L3075–3088) so exiting a Manual Colab session releases local lease without claiming to have closed the browser tab and reminds the user their manual Colab tab is still running. |
| [platodoom/terminal_ui.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261224T214009-140-2zlo/platodoom/terminal_ui.py) | `RawTerminalGuard` (L146–247), `read_key_event` (L283–463), `InteractiveLineEditor.readline` (L598–840) | Reuse directly for `Esc`/`Ctrl+C` responsiveness at the launch-mode prompt and URL paste wait. Note: `InteractiveLineEditor.readline` currently ignores `esc` (L839); if used for the manual-URL paste prompt (which needs `Esc` to cancel AND optional background auto-discovery wakeup), add an optional `cancel_on_esc: bool = False` (or `poll_callback` / `select` wakeup) parameter without breaking existing REPL idle editing (`cancel_on_esc=False` default). |
| [platodoom/session.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261224T214009-140-2zlo/platodoom/session.py) | `BUILTIN_SLASH_COMMANDS` (L99–133), `__init__` (L1569–2031), `save_state` (L2079–2208), `resume_conversation` (L2520–2735), `_adopt_warm_endpoint_record` (L3225–3385), `ensure_endpoint` (L3616–3948), `_is_bound_daemon_alive` (L3950–3975), `switch_model` (L4784–5420), `shutdown` (L5616–5848), `handle_slash_command` (L5850–7241), `_recover_or_classify_endpoint` (L7394–7693), `run_turn` (L7911–7915) | - Track `self.colab_launch_mode` (`"ask"`/`"manual"`/`"background"`) and active endpoint `self.launch_mode` / `self.ownership_mode` (`"manual"`/`"background"`/`"external"`), persisted in `endpoint.json`/`colab_endpoint.json`/`session.json` and preserved across `resume_conversation`, `start_new_conversation`, `clear_conversation`, `_adopt_warm_endpoint_record`, and `switch_model`.<br>- Add `connect_manual_endpoint(url, *, bearer_token=None, verify_inference=False)` method that normalizes/validates URL, probes live `/health` + `/v1/models` with `fetch_health=True` & bounded DNS retries (`dns_retry_window_sec`), fails fast on HTTP `401`/`403`, ingests full live telemetry (`_ingest_live_telemetry`), registers endpoint with `launch_mode="manual"`, `daemon_pid=None`, `owned_daemon_pid=None`, acquires owner lease (`acquire_lease(role="owner", daemon_pid=None, launch_mode="manual")`), saves state, and syncs standby if small tier.<br>- Add `/connect [<url>] [--token <tok>]` to `BUILTIN_SLASH_COMMANDS`, `handle_slash_command()`, and `/help` so operators can attach/reconnect a manual Colab URL anytime mid-session (`§2.4 State 2`).<br>- Update `ensure_endpoint()` and `run_turn()` so when `colab_launch_mode == "manual"` and no endpoint is connected, it never silently spawns headless Selenium (`headless_launch=True`) — instead invokes manual handoff callback (interactive) or fails fast with actionable instructions (non-interactive).<br>- Update `/status` (L6317–6463) to truthfully report **Manual Colab** ownership (distinct from Background/Selenium) + engine, GPU, memory placement, and active context length.<br>- Update `/exit` (L6886–6906) and `shutdown()` (L5616–5848): on `/exit` for Manual Colab, release local lease and remind user their manual browser tab remains running (mentioning `/shutdown` if they want remote unassign); on `/shutdown` for Manual Colab owner, issue authenticated `POST /v1/internal/shutdown` (`unassign_runtime=True`), skip Selenium daemon termination, mark endpoint offline across registries/leases, and note browser tab itself stays open.<br>- Update `_is_bound_daemon_alive()` (L3950–3975) and `_recover_or_classify_endpoint()` (L7675–7693) so mid-session manual browser tab closure cleanly marks endpoint `Offline` with an accurate manual-tab-disconnected diagnostic (never a daemon-crash message). |

### 4.3 Daemon-Liveness Exemption (FR-7.1), Notebook Preparation, Probing & Leases
| File | Exact Targets | Required Changes |
|---|---|---|
| [scripts/provision_colab_serving.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261224T214009-140-2zlo/scripts/provision_colab_serving.py) | `is_endpoint_daemon_verified()` (L1335–1370), `_get_valid_drive_access_token()` (L1991–2056), `_build_headless_drive_notebook_bytes()` (L3737–4043), `sync_serve_notebook_to_google_drive()` (L4067–4236), `_write_ephemeral_local_notebook()` (L5083–5138), `discover_warm_colab_endpoints()` (L6493–6918), `ensure_colab_serving_endpoint()` (L7400–8356) | - **FR-7.1 Exemption (CRITICAL):** Update `is_endpoint_daemon_verified(record, repo_dir, session_slug)` to explicitly recognize manual-launch endpoints (e.g. `record.get("launch_mode") == "manual"` or `record.get("manual_launch") is True` or `record.get("ownership_mode") == "manual_colab"`, AND when the associated lease record in `platodoom.leases` confirms `launch_mode == "manual"`), returning `True` without requiring a local Selenium Keep-Alive Daemon PID while STILL rejecting genuinely orphaned/unattended background tunnels!<br>- Add `prepare_manual_colab_notebook(...)` helper reusing `_build_headless_drive_notebook_bytes()`, atomic `0o600` `_write_ephemeral_local_notebook()`, and bounded (`<= 10.0 s` total) `sync_serve_notebook_to_google_drive(..., raise_on_error=False)`: always mints a `sk-plato-...` bearer token if missing, writes local `.ipynb` atomically (`0o600`) in `<= 2.0 s`, attempts Drive upload within `<= 10.0 s` without ever raising on missing/expired/`invalid_grant` OAuth, and returns `{local_notebook_path, colab_url, drive_synced, drive_error, bearer_token, session_slug, gpu_profile, gcs_discovery_enabled}`.<br>- Propagate `PLATODOOM_GCS_BUCKET` / `PLATODOOM_GCS_PROJECT` into `_build_headless_drive_notebook_bytes(..., include_local_secrets=True)` when configured locally so manual notebooks publish their redacted tunnel URL for State 2 GCS auto-discovery (**preserve `render_checked_in_serve_notebook_bytes()` byte-for-byte identity** where `include_local_secrets=False` so `test_fs029_native_engine_lifecycle_no_timers.py` L169 passes!).<br>- Update `ensure_colab_serving_endpoint()` (L7714, L8083, L8170) to preserve `launch_mode="manual"` metadata during re-registration and GCS discovery, and support `launch_mode` / `manual_launch` without spawning Selenium.<br>- Update `discover_warm_colab_endpoints()` (L6695–6750, L6865–6895) to preserve `launch_mode` / `ownership_mode` from discovered records and lease metadata so sibling sessions borrowing a manually launched GPU know its ownership truthfully. |
| [curation/api_client.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261224T214009-140-2zlo/curation/api_client.py) | `probe_colab_qwen_endpoint()` (L1581, L1712, L2115), `probe_colab_health()` (L1418–1481) | Treat HTTP **`403`** identically to HTTP **`401`** (`auth_error: True`, `endpoint_state: "unauthorized"`, `error_code: "COLAB_ENDPOINT_UNAUTHORIZED"`, clear diagnostic) across `/v1/models`, `/health`, and `/v1/chat/completions` probes so invalid/mismatched tokens fail fast per FS-032 `§2.4 State 3` & `§5`. |
| [platodoom/leases.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261224T214009-140-2zlo/platodoom/leases.py) | `_make_empty_record()` (L143–168), `_build_inspection_summary()` (L294–409), `acquire_lease()` (L412–531), `migrate_endpoint_leases()` (L983–1085) | Add optional `launch_mode: Optional[str] = None` (defaulting to `"background"` when `daemon_pid` is set or `None` when unspecified) to lease records, inspection summaries, and rotation migrations so borrowers, `platodoom sessions`, `/status`, and FR-7.1 checks share a single atomic source of truth for Manual vs. Background Colab ownership. |
| [platodoom/swarm.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261224T214009-140-2zlo/platodoom/swarm.py) | `list_active_sessions()` -> `_enrich_daemon_liveness()` (L568–615) | Recognize manual-launch records (`launch_mode == "manual"` or lease `launch_mode == "manual"`) so `platodoom sessions` reports `liveness_status = "manual_colab"` (not `"unattended"`!) when `daemon_pid is None`. |
| [platodoom/standby.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261224T214009-140-2zlo/platodoom/standby.py) | `sync_standby_from_live_small_endpoint()` (L311–380) | Preserve `launch_mode` and do NOT fabricate `daemon_pid: os.getpid()` when syncing a manual-launch T4/v5e-1 endpoint to `standby/endpoint.json`. |

### 4.4 Upstream Callers & Affected Existing Tests (Regression Hazards to Watch)
1. **[tests/test_qwen4_cli_session_vision.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261224T214009-140-2zlo/tests/test_qwen4_cli_session_vision.py) (L284–455):**
   - `test_cli_main_prompts_vision_on_fresh_tty_bootup_and_respects_explicit_flags` and `test_cli_main_skips_prompt_for_non_tty_oneshot_flags_and_warm_attach` invoke `plato_cli.main([...])` with `sys.stdin.isatty` mocked to `True` and `run_interactive_repl` mocked to return `0`, **without mocking stdin `input()`** for a second startup prompt!
   - Any new interactive startup prompt inserted into `cli.py:main()` MUST either update these test mocks (or coordinate placement cleanly) so existing tests never fail with pytest stdin-capture errors.
2. **[tests/test_fs015_local_control_plane.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261224T214009-140-2zlo/tests/test_fs015_local_control_plane.py) (L67–135):**
   - Enforces zero forbidden serving-math symbols across all Slice A files AND exact `RUNTIME_BUNDLE_MANIFEST` parity (`len == 177`) between `platodoom/bundle.py` and `bin/platodoom.mjs`.
3. **[tests/test_fs029_native_engine_lifecycle_no_timers.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261224T214009-140-2zlo/tests/test_fs029_native_engine_lifecycle_no_timers.py) (L155–235):**
   - Asserts `notebooks/serve_sandcastle_vllm.ipynb` equals `pcs.render_checked_in_serve_notebook_bytes()` byte-for-byte with zero embedded secrets, and asserts zero hardcoded boot-timeout parameters on key provisioning/probe signatures.
4. **[tests/test_fs024_terminal_ux_and_routing.py](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261224T214009-140-2zlo/tests/test_fs024_terminal_ux_and_routing.py) (L490–720, L1338–1356):**
   - Exercises real PTY sessions (`pty.openpty()`) and live loopback `/v1/models` + `/health` servers; good blueprint for Part 1's live PTY + loopback verification tests. (Note: L1344 already had a pre-existing stale `len(py_manifest) == 95` assertion vs current 177; keep `bundle.py` and `bin/platodoom.mjs` 100% identical.)
5. **Non-interactive upstream callers of `ensure_colab_serving_endpoint()` that MUST remain unaffected (non-blocking background behavior preserved):**
   - `platodoom/standby.py:provision_standby_small_instance` (L409)
   - `platodoom/swarm.py:run_single_gpu_multi_model_agents` (L1003)
   - `scripts/qwen_worktree_agent.py` (L407, L788, L834)
   - `scripts/provision_colab_serving.py:main` (L8679)
   - `platodoom/cli.py:main` `-p` one-shot mode without explicit manual flag (L1417–1577)

---

## 5. Summary of Gaps vs. FS-032 Part 1 Requirements

1. **Missing Startup Colab Launch Mode Prompt & Warning (`§2.1`, `§2.2`):** No interactive choice between Manual (Recommended, `Enter` default) vs. Background (Headless Selenium) exists, and no warning that Google Colab prefers manual launches is displayed before provisioning.
2. **Missing CLI Flag & Config Preference (`§2.3`):** No `--colab-launch` / `--manual-colab` / `--background-colab` CLI flags or `colab.launch_mode` config/env setting exist in `cli.py`, `config.py`, `bin/platodoom.mjs`, or `src/index.mjs`.
3. **Missing Manual Launch Handoff & Wait Workflow (`§2.4 States 1–2`):** No orchestrator prepares the atomic `0o600` `.ipynb` + bounded `<= 10.0 s` Drive sync with graceful `invalid_grant`/missing-OAuth fallback, prints manual Colab instructions, accepts pasted tunnel URLs (paired automatically with the session bearer token) + optional GCS auto-discovery with zero artificial wall-clock cutoff, and cancels cleanly on `Ctrl+C`/`Esc`.
4. **Missing In-Session `/connect` Command (`§2.4 State 2`):** No `/connect` slash command exists in `PlatoSession` / `repl.py`.
5. **FR-7.1 Daemon-PID Rejection & `"unattended"` Misclassification (`§2.4 State 3`):** `is_endpoint_daemon_verified()` rejects manual endpoints lacking a local Selenium Keep-Alive Daemon PID; `swarm.py:list_active_sessions()` labels them `"unattended"`; `probe_colab_qwen_endpoint()` fails to classify HTTP `403` as an auth mismatch.
6. **Missing Truthful Manual Colab Ownership & Exit UX (`§2.4 State 4`):** `render_session_banner()`, `render_compact_top_left_welcome()`, `/status`, `/exit`, `Ctrl+C`/`Ctrl+D` REPL exit, `/shutdown`, `_recover_or_classify_endpoint()`, and `platodoom/leases.py` do not distinguish Manual Colab from headless Background Colab ownership.

