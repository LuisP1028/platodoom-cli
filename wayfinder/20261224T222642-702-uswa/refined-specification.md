# Refined Specification — FS-032 Part 2 of 2 (Auto-Bridged Stage 1 for Run `20261224T222642-702-uswa`)

## Active FS-032 Part 2 Sandcastle Roster (3 Agents Total — All Gemini 4 Neon XHigh, 0 MCPs, Single-Owner Stage 3)
- **Stage 1 Completed (1 Mapper, 0 MCPs):** `codebase-mapper` (`gemini-4-neon-xhigh` -> `wayfinder/20261224T222642-702-uswa/codebase-map.md`).
- **Stage 2 Active Planner ONLY (0 MCPs):** `architecture-planner` (`gemini-4-neon-xhigh`; all other planners and coordinators are DISABLED). `architecture-planner` owns the complete unified Part 2 plan (`wayfinder/20261224T222642-702-uswa/architecture-and-dag.md`) strictly covering §3, §6.2, §7, and Part 2 rows of §4–§5 in `functional_specification_032.md`, and MUST start immediately without waiting on or replying to disabled coordinators/peers.
- **Stage 3 Active Implementer ONLY (0 MCPs):** `architecture-implementer` (`gemini-4-neon-xhigh`, single worktree, zero parallel Stage 3 collision risk; owns all FS-032 Part 2 serving/catalog/provisioner/notebook/session/manifest edits and isolated verification tests).
- **Stage 4 & 5 Disabled:** Finished Part 2 code stays cleanly on `agent/plan-20261224T222642-702-uswa` for human review before merging.

## FS-032 PART 2 OF 2 Governance, Anti-Band-Aid Mandate & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`). Never guess upstream CLI flags without verifying capability, never introduce band-aid replacement math, and preserve FS-029's zero-boot-timer invariant.
- **NON-NEGOTIABLE ANTI-WHEEL-REINVENTION MANDATE:**
  - **STRICTLY FORBIDDEN:** Do NOT replace old hardcoded memory/context formulas with new fudge factors, arbitrary safety multipliers (e.g., `0.85x`), crash-scrape-and-reload retry loops, hardcoded `32768` context placeholders, manual `-ngl` / `-ot` layer math, or rigid static VRAM-mismatch rejections that block capable leased GPUs. Any band-aid replacement math is automatically `{insufficient}`.
- **STRICT PART 2 SCOPE ONLY (Part 1 Deferred to `scan-plan-implement-fs032-part1.mts`):**
  - **IN SCOPE (§3, §6.2, §7, Part 2 of §4 & §5):**
    1. **Hardware-Adaptive Boot Across Any Capable Leased GPU (§3.2):** When Google Colab leases a neighboring capable GPU (e.g., A100-40GB 83.5 GB RAM, A100-80GB 167 GB RAM, H100, G4), inspect real hardware once after boot and run cleanly via `vLLM` or `llama.cpp` (strictly honoring explicit engine requests) without throwing hardcoded VRAM-mismatch aborts or silently degrading to CPU-only execution.
    2. **Native `vLLM` Memory & Context Delegation (§3.3):** Delegate GPU memory budgeting to `--gpu-memory-utilization`; delegate automatic context sizing to `vLLM`'s native `--max-model-len auto` / `-1` (verified against installed `vLLM` binary capability so flags never crash with `unrecognized arguments`, aligning pinned wheels if required rather than re-introducing custom math) for single-boot convergence; leverage native `--kv-offloading-size` / host-RAM offloading where supported on Colab High-RAM; use safe ISA-compatible KV cache dtypes across `sm_80`/`sm_90`/`sm_120`; honor explicit `--max-model-len` overrides verbatim; and propagate live `/v1/models` context length as sole source of truth.
    3. **Native `llama.cpp` (`llama-server`) Auto-Fit Delegation (§3.4):** Delegate GPU/CPU layer/expert placement and context fitting exclusively to `--fit on` (`llama_params_fit`); enable `--kv-unified` and align `--parallel` to real demand (zero wasted idle slots halving solo context); start from `--ctx-size 0` with context-preserving `--fit-ctx` and `--fit-target` bounds (unless user explicitly overrides `--ctx-size`); pair `--flash-attn on` with native KV cache quantization (`--cache-type-k` / `--cache-type-v`, e.g., `q8_0`); ensure clean deterministic CUDA binary provisioning (no runaway release loops, refuse silent CPU-only execution); and propagate live `/props` + `/v1/models` truth (`n_ctx`, slots, placement).
    4. **Fail-Fast Integrity & Clean Runtime Release (§3.5):** Surface verbatim native engine diagnostics immediately on true physical incompatibility and cleanly invoke `runtime.unassign()` on fatal automated exits.
    5. **Synchronized Notebook & Bundle Artifacts:** Regenerate and AST-verify `notebooks/serve_sandcastle_vllm.ipynb` cleanly from live generators, and keep `RUNTIME_BUNDLE_MANIFEST` (`platodoom/bundle.py` & `bin/platodoom.mjs`) synchronized if any new module is introduced.
  - **STRICTLY OUT OF SCOPE FOR PART 2 (DO NOT TOUCH):** Do **NOT** implement FS-032 Part 1 (§2 / §6.1 — interactive startup Manual-vs-Background Colab launch prompt or manual browser connection UX). Do **NOT** edit `platodoom/cli.py`, `platodoom/repl.py`, `platodoom/films*.py`, `platodoom/channels*.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/visual_styles.py`, `platodoom/afk/`, `platodoom/rsi/`, `channels/`, `styles/`, `web/`, `server/`, `notebooks/MiniMax_H3_*.ipynb`, `/Users/diesel/desktop/mycastle`, `~/.rsi/`, existing `.sandcastle/scan-plan-implement-fs003..031*.mts`, `.sandcastle/scan-plan-implement-fs032-part1.mts`, or stock `.sandcastle/*.md` files.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 2 edits across `curation/colab_server.py`, `platodoom/catalog.py`, `scripts/provision_colab_serving.py`, `notebooks/serve_sandcastle_vllm.ipynb`, `platodoom/session.py`, `curation/api_client.py`, `platodoom/bundle.py`, `bin/platodoom.mjs`, and verification tests.
- **Runtime Verification Hygiene:** Verify all §6.2 criteria with real isolated subprocess + loopback HTTP tests (verifying zero residual hand-rolled memory/context math & zero crash-scrape-0.85x retry loops, `vLLM` native flag synthesis + capability probing + live `/v1/models` readback, `llama-server` native `--fit on` + `--kv-unified` + `--ctx-size 0` + `--fit-ctx` + `--flash-attn on` + KV quant + live `/props` readback, hardware-adaptive A100-40GB/A100-80GB/H100/G4 routing, fail-fast verbatim diagnostics, notebook regeneration parity, and full existing FS-015/FS-025/FS-029/Qwen4 pytest suites). Never mutate live `~/.platodoom/sessions/` and leave zero stray processes.

## Seed Specification (`functional_specification_032.md`) — Implement PART 2 ONLY (§3, §6.2, §7, Part 2 of §4 & §5)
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
# Codebase & Runtime Dataflow Map — FS-032 Part 2 of 2 (Engine-Native `vLLM` & `llama.cpp` Memory and Context Sizing)

**Run ID:** `20261224T222642-702-uswa`  
**Branch:** `agent/codebase-mapper-20261224T222642-702-uswa` (based on `5cfab1b`, after FS-032 Part 1 merge)  
**Target Scope:** `functional_specification_032.md` §3, §6.2, §7, and Part 2 rows of §4 & §5 ONLY (per Blackboard Scope Override `seq=#1`).  
**Explicitly Deferred / Out of Scope:**
- FS-032 Part 1 (§2 / §6.1): Interactive startup Manual-vs-Background launch prompt and manual browser handoff UX in `platodoom/cli.py` and `platodoom/repl.py` (already merged in `5cfab1b`; no UX edits mapped here).
- Out-of-scope subsystems: `platodoom/films*.py`, `platodoom/channels*.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/visual_styles.py`, `platodoom/afk/`, `platodoom/rsi/`, `web/`, `server/`, `notebooks/MiniMax_H3_*.ipynb`.

**Evaluation Vocabulary:** Strictly aligned with `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and `RULE[user_global]`.

---

## 1. Current Project Shape, Entry Points & Runtime Packaging

### 1.1 Relevant Workspace Layout
| File | Lines | Role in FS-032 Part 2 Serving & Sizing Stack |
|---|---:|---|
| `platodoom/catalog.py` | 8,877 | Authoritative Single Source of Truth (SSOT) for 8 Colab hardware tiers (`GPU_TIER_SPECS`), 17 text/vision + 3 image models (`BUILTIN_MODEL_CATALOG`), pinned vLLM & llama.cpp runtime specs, local dual-engine router (`select_engine_and_artifact`), stack compatibility (`verify_stack_vram_compatibility`, `resolve_multi_model_agent_allocation`), and `export_colab_catalog_payload()` (`schema_version=2`). |
| `curation/colab_server.py` | 7,977 | Single-sourced Port-8000 Dual-Engine Colab Supervisor (`# === BEGIN_COLAB_SUPERVISOR_CORE ===` .. `# === END_COLAB_SUPERVISOR_CORE ===` + `_CELL4_RUNTIME_BOOTSTRAP_TEMPLATE`, extracted verbatim into Cell 4 by `get_cell4_supervisor_source()`). Owns hardware detection, in-Colab router (`select_colab_engine_and_artifact`), on-demand vLLM/llama.cpp binary installers, `build_vllm_serve_args()`, `build_llama_server_args()`, subprocess spawners, live `/v1/models` & `/props` readback, `BatchedQwen35ServingEngine`, OpenAI HTTP proxy, and active `google.colab.runtime.unassign()`. |
| `scripts/provision_colab_serving.py` | 9,091 | Synthesizes 7-cell Colab notebooks (Cells 1–6 code generators + `render_checked_in_serve_notebook_bytes()`), runs headless Selenium and Manual notebook prep (`prepare_manual_colab_notebook()`), probes live endpoints, extracts live `/v1/models` metadata (`_extract_live_probe_model_metadata()`), registers endpoint JSON, manages warm discovery (`discover_warm_colab_endpoints()`), and handles in-place switches. |
| `notebooks/serve_sandcastle_vllm.ipynb` | 9,494 (652,490 B) | Checked-in canonical 7-cell Colab serving template (1 markdown + 6 code cells). **Currently 100% byte-identical** to `scripts.provision_colab_serving.render_checked_in_serve_notebook_bytes()`. |
| `platodoom/session.py` | 9,402 | Interactive/one-shot `PlatoSession` lifecycle, warm endpoint adoption, manual endpoint connection (`connect_manual_endpoint()`), live telemetry ingestion (`_ingest_live_telemetry()`), model/stack switching (`switch_model()`, `configure_stack()`, `configure_multi_model_agents()`), and `/status` rendering. |
| `curation/api_client.py` | 3,619 | Pooled HTTP client (`_open_http_request`), coarse multi-agent GPU router (`route_gpu_for_model_count()`, `route_gpu_for_multi_model_agents()`), endpoint registry persistence (`register_colab_qwen_endpoint()`), and live `/health` + `/v1/models` probers (`probe_colab_health()`, `_extract_primary_live_telemetry()`, `probe_colab_qwen_endpoint()`). |
| `platodoom/bundle.py` & `bin/platodoom.mjs` | 532 / 537 | Self-bootstrapping hermetic runtime bundler (`.platodoom/runtime/`) and Node CLI launcher. Both maintain identical **177-file** `RUNTIME_BUNDLE_MANIFEST` arrays (currently in exact parity) containing all serving modules and `notebooks/serve_sandcastle_vllm.ipynb`. |
| `scripts/omp_qwen_adapter.py` | 6,851 | Bridges live Colab serving endpoints to `omp`; consumes live `/v1/models` `active_context_length`/`max_model_len` and handles `llama.cpp` `n_ctx` overflow diagnostics (`_LLAMACPP_N_CTX_RE`, L1833, L2043). |
| `platodoom/cli.py`, `platodoom/repl.py`, `platodoom/standby.py`, `platodoom/swarm.py` | 1,723 / 3,672 / 923 / 1,362 | Upstream callers of `platodoom.catalog` compatibility/routing helpers (`verify_vram_compatibility`, `validate_model_gpu_compatibility`, `get_stack_presets_for_tier`) and display consumers of `GPU_TIER_SPECS` / `session` live telemetry. |

### 1.2 Active Entry Points & Pinned Upstream Engine Runtimes
- **CLI Entry:** `bin/platodoom.mjs` -> syncs `RUNTIME_BUNDLE_MANIFEST` into `<workspace>/.platodoom/runtime/` -> spawns `python3 -m platodoom.cli`.
- **Standard vLLM Runtime:** `/opt/vllm-venv/bin/vllm`, pinned to **`vllm==0.33.0`** (`platodoom/catalog.py:282-286`, `curation/colab_server.py:77-79`, `scripts/provision_colab_serving.py:398-400`).
- **Qwen4 Isolated vLLM Runtime:** `/opt/vllm-qwen4-venv/bin/vllm`, pinned to **`vllm-0.35.0rc1.dev448+g54d590dfe`** (commit `54d590dfea08569e5b366ac52fa78aea37015697`, `transformers>=5.25.0,<5.26.0`) (`platodoom/catalog.py:265-280`, `curation/colab_server.py:81-89`, `scripts/provision_colab_serving.py:401-404`).
- **`llama.cpp` Runtime:** `/opt/llama-cpp/bin/llama-server`, `min_release_tag="b5420"`, `qwen4_pr_ref="ggml-org/llama.cpp#33626"` (`platodoom/catalog.py:288-293`, `curation/colab_server.py:91-94`, `scripts/provision_colab_serving.py:405-408`).

---

## 2. End-to-End Runtime Dataflow & Storage

### 2.1 Pre-Boot Routing & Notebook Synthesis Flow (Both Manual & Background Launches)
1. **CLI / Session Config:** `platodoom/cli.py` parses `--model`, `--gpu`, `--engine`, `--gguf-repo`, `--gguf-file`, `--max-model-len`, `--vision`/`--no-vision`, `--stack`, `--models-agents` -> constructs `PlatoSession` (`platodoom/session.py:1726-2218`).
   - `PlatoSession.__init__` initializes `self.explicit_max_model_len` (only when operator supplied a positive integer) and pre-boot informational `self.max_model_len` via `_resolve_effective_max_model_len()` (`L724-746`), leaving `self.active_context_length = None` until live telemetry arrives.
2. **Pre-Boot Routing & Notebook Synthesis:**
   - Manual path: `prepare_manual_colab_notebook()` (`scripts/provision_colab_serving.py:5254-5415`) -> `read_gpu_routing_profile()` (`L1708-1832`) -> `_build_headless_drive_notebook_bytes()` (`L3785-4097`) -> `_write_ephemeral_local_notebook()` (`0o600`) + optional bounded Drive upload.
   - Background path: `ensure_colab_serving_endpoint()` (`L7720-8736`) -> `spawn_directory_keepalive_daemon()` -> `run_headless_colab_session()` -> `_build_headless_drive_notebook_bytes()`.
   - Checked-in template sync: `render_checked_in_serve_notebook_bytes()` (`L4100-4118`) calls `_build_headless_drive_notebook_bytes(..., session_slug="default", model_alias="qwen3.8-27b", gpu_override="A100", enable_vision=False, bearer_token="", engine_preference="auto", include_local_secrets=False)`.
3. **Notebook 6-Code-Cell Execution Pipeline inside Colab:**
   - **Cell 1 (`_build_cell1_setup_code`, L2545-2668):** Writes `PLATODOOM_CATALOG_PAYLOAD` JSON (from `export_colab_catalog_payload()`, `schema_version=2`) to memory & `/tmp/platodoom_catalog.json`, sets env vars (`PLATODOOM_MODEL`, `PLATODOOM_GPU`, `PLATODOOM_ENGINE`, `PLATODOOM_MAX_MODEL_LEN`, etc.), defines `_colab_fail_and_unassign(stage, reason)`, installs lightweight host utils (`uv`, `huggingface_hub[hf_transfer]`, `hf_transfer`, `requests`, `pyngrok`).
   - **Cell 2 (`_build_cell2_hardware_code`, L3242-3717):** Measures actual `torch.cuda` GPU name, total/free VRAM (binary GiB), compute capability, `/proc/meminfo` host RAM, and `/content` free disk; runs an **inline duplicate** of the dual-engine router against `PLATODOOM_CATALOG_PAYLOAD`; provisions strictly the selected engine (`/opt/vllm-qwen4-venv` OR `/opt/vllm-venv` OR `/opt/llama-cpp`); prints `Detected GPU: ... (tier=..., sm=..., precision=..., ram=..., disk=..., engine=..., placement=...)`.
   - **Cell 3 (`_build_cell3_dual_source_code`, L2107-2542):** Single-format staging (`safetensors` excluding `*.gguf`/`gguf/*` for `vllm`, OR target `.gguf` shards + optional `mmproj` excluding `*.safetensors` for `llama.cpp`), probing canonical `/content/drive/MyDrive/platodoom_models` (both `<safe_repo_slug>` and `<model_alias_slug>`) before HF Hub / optional GCS, with `DISK_SAFETY_MARGIN_GIB = 15.0` LRU eviction.
   - **Cell 4 (`_build_cell4_unified_server_code`, L2992-2999 -> `curation/colab_server.py::get_cell4_supervisor_source`):** Runs `BatchedQwen35ServingEngine` + Port-8000 `ThreadingHTTPServer`. Boots child engine on `127.0.0.1:8001+` via `_default_spawn_vllm_process_slot()` or `_default_spawn_llama_server_process_slot()`, waits on child `/health` (zero wall-clock boot timers per FS-029), queries live child metadata (`_query_live_engine_metadata()`), executes loopback warmup chat (+ vision warmup if enabled), and exposes authenticated `/health`, `/v1/models`, `/v1/chat/completions`, `/v1/internal/switch-model`, `/v1/internal/load-stack`, `/v1/internal/switch-status`, and `/v1/internal/shutdown`.
   - **Cell 5 (`_build_cell5_tunnel_code`, L2771-2989):** Exposes port 8000 over `ngrok` or `cloudflared` and emits `SANDCASTLE_COLAB_ENDPOINT_JSON`.
   - **Cell 6 (`_build_cell6_verification_code`, L3002-3239):** Verifies live `/health`, `/v1/models`, and `/v1/chat/completions` (plus vision probe if active) with DNS retry + gateway-timeout loopback fallback.

### 2.2 Live Telemetry Readback & Propagation Dataflow
```
Child Engine Process (127.0.0.1:8001)
  ├── vLLM: GET /v1/models -> data[0].max_model_len
  └── llama-server: GET /props -> default_generation_settings.n_ctx, total_slots, modalities.vision
                    GET /v1/models -> data[0].max_model_len / meta.n_ctx_train (fallback!)
                    Log file -> _detect_llama_server_memory_placement()
         │
         ▼
curation/colab_server.py::_query_live_engine_metadata() [L3849-3906]
  -> updates EngineProcessSlot.{max_model_len, active_context_length, max_num_seqs, memory_placement}
  -> bound into LoadedModelSlot via BatchedQwen35ServingEngine._bind_engine_process_slot() [L5820-5855]
  -> served on Port 8000:
       GET /health    -> {engine, checkpoint_id, accelerator_name, gpu_tier, compute_capability,
                          vram_total_gib, vram_free_gib, host_ram_total_gib, host_ram_available_gib,
                          active_context_length, max_model_len, memory_placement, vision, max_num_seqs, ...}
       GET /v1/models -> data[i]: {id, root, precision, max_model_len, context_length, active_context_length,
                                   max_output_tokens, reasoning, vision, engine, backend, checkpoint_id,
                                   memory_placement, gpu_tier, compute_capability, vram_total_gib, host_ram_total_gib, ...}
         │
         ▼
curation/api_client.py::probe_colab_qwen_endpoint() [L1529-2207] & probe_colab_health() [L1418-1494]
  -> _extract_primary_live_telemetry() [L1497-1526]
         │
         ├──► scripts/provision_colab_serving.py::_extract_live_probe_model_metadata() [L691-807]
         │      -> register_colab_qwen_endpoint() [L810-882] -> persists endpoint JSON
         ├──► platodoom/session.py::_ingest_live_telemetry() [L3300-3370]
         │      & _extract_probe_model_vision_and_context() [L753-824]
         │      -> updates PlatoSession.{active_engine, checkpoint_id, memory_placement, gpu_tier,
         │                               vram_total_gb, vram_free_gib, host_ram_total_gib,
         │                               host_ram_available_gib, active_context_length, max_model_len, warm_vision_enabled}
         └──► scripts/omp_qwen_adapter.py [L1234-1290]
                -> resolves omp contextWindow from live_model_record.{active_context_length, max_model_len}
```

### 2.3 Persistent & Ephemeral Storage Locations
- **Local Endpoint Registries:** `<project_root>/.sandcastle/colab_qwen_endpoint.json`, `~/.platodoom/sessions/<session_slug>/endpoint.json` (`0o600`), `~/.sandcastle/daemons/<dir_slug>/colab_qwen_endpoint.json`, `<platodoom_home>/standby/`.
- **Local GPU Routing Profile:** `<project_root>/.sandcastle/colab_gpu_routing.json`.
- **In-Colab SSOT Catalog Snapshot:** `/tmp/platodoom_catalog.json` + in-memory `PLATODOOM_CATALOG_PAYLOAD`.
- **In-Colab Engine Ready Sentinels:**
  - `/opt/vllm-qwen4-venv/.platodoom_qwen4_ready.json`
  - `/opt/vllm-venv/.platodoom_vllm_ready.json` (Cell 2 only; note `colab_server.py` checks `vllm` & `python` files directly)
  - `/opt/llama-cpp/.platodoom_llama_cpp_ready.json` (**Schema mismatch bug found** — see §4.2!)
- **In-Colab Model Cache & Logs:** `/content/models/<repo_slug>`, `/content/drive/MyDrive/platodoom_models/`, `/tmp/platodoom_vllm_slot_<port>.log`, `/tmp/platodoom_llama_slot_<port>.log`.

---

## 3. Exhaustive Audit of Residual Hardcoded / Hand-Rolled Memory, Context, Concurrency & Static GPU-Rejection Logic

Every residual hand-rolled calculation, hardcoded threshold, static GPU allow-list, placeholder context fallback, and retry multiplier found across the codebase is cataloged below.

### 3.1 `curation/colab_server.py`
| Line(s) | Symbol / Site | Exact Residual Logic | FS-032 Part 2 Gap / `{errors}` Classification |
|---|---|---|---|
| `L99`, `L3490-3511`, `L3538-3549`, `L3610`, `L3682`, `L3739`, `L3795`, `L3956`, `L3965`, `L4081-4103` | `_VLLM_ESTIMATED_MAX_LEN_RE`, `VLLMStartupError.reported_max_model_len`, `parse_vllm_reported_max_model_len()`, `_default_spawn_vllm_process_slot()` | 2-attempt crash-scrape-and-multiply retry loop: catches vLLM crash with `estimated maximum model length is <N>`, computes `retry_len = max(4096, (int(int(reported_max) * 0.85) // 1024) * 1024)`, and boots the entire model a second time. | **Direct violation of §3.1, §3.3(2), §4 (Single-Pass Engine Startup), §6.2(7-8).** Must be eliminated in favor of vLLM native `--max-model-len auto` / `-1` (verified via CLI capability probe) in a single boot pass. |
| `L859-863` | `select_colab_engine_and_artifact()` -> `_eval_vllm_variant()` | Static `allowed = var.get("allowed_gpus")` check rejecting detected `tier not in allowed`. | **Violation of §3.1 & §3.2(1):** Static GPU allow-list blocks neighboring capable GPUs (e.g., `qwen4-35b-official@BF16` blocked on `A100-80GB`/`H100`). |
| `L867-871` | `select_colab_engine_and_artifact()` -> `_eval_vllm_variant()` | Hand-rolled VRAM headroom subtraction: `gpu_w > (vram_total - 1.5)`. | **Residual hand-rolled VRAM headroom equation (§3.1).** |
| `L873-882`, `L2256-2292`, `L2954-2969` | `_eval_vllm_variant()`, `_check_host_ram_for_ple_offload()`, `build_vllm_serve_args()` | Hand-rolled PLE host-RAM subtraction gate: hardcoded `38.15 if BF16 else 19.07` + `required_avail_gib = eff_ple_gib + 4.0`, raising `RuntimeError` if `MemAvailable < ple + 4.0` unless `PLATODOOM_ALLOW_PLE_DISK_OFFLOAD=1`. | **Residual hand-rolled host-RAM headroom subtraction (§3.1, §3.3(3)).** |
| `L997-1006` | `select_colab_engine_and_artifact()` -> `_eval_gguf_artifact()` | Hand-rolled combined VRAM+RAM subtraction gate: `combined_cap = vram_total + eff_ram_avail - 6.0` (`if est_tot > combined_cap`). | **Direct violation of §3.1 & §3.4(1):** Manual combined `VRAM + RAM - 6.0` subtraction gate overrides what `llama-server --fit on` can natively fit! |
| `L1014-1018` | `select_colab_engine_and_artifact()` -> `_build_gguf_selection()` | Hand-rolled placement threshold `est_tot > (vram_total - 2.0)` to guess `gpu_resident` vs `hybrid_gpu_cpu_offload`. | **Residual hand-rolled VRAM threshold (§3.1, §3.4(7)).** Truthful placement comes from live `llama-server` startup telemetry (`_detect_llama_server_memory_placement()`). |
| `L2922-2927` | `build_vllm_serve_args()` | Hardcoded `if is_qwen4 and cc_int >= 89: kv_cache_dtype = "nvfp4"; indexer_kv_dtype = "fp8"`. | **Verify against §3.3(4) & §7(1):** Must confirm ISA-safe native KV dtype across `sm_80`, `sm_89`, `sm_90`, `sm_120` (note: L4 is `sm_89`, H100 `sm_90`, G4 `sm_120`; do not force incompatible KV dtypes). |
| `L2971-2976` | `build_vllm_serve_args()` | Hardcoded `gpu_util = 0.90` (multi-slot: `max(0.20, 0.90 / active_slot_count)`; explicit clamp `min(0.94, max(0.15, slot_vram_fraction))`). | Single-slot `0.90` is clean standard `--gpu-memory-utilization`; review whether multi-slot division stays coarse or needs adjustment. |
| `L2978-2984` | `build_vllm_serve_args()` | Hand-rolled Qwen4 concurrency cap with hardcoded VRAM thresholds: `q4_cap = 16 if (eff_total_vram < 70.0 or (resolved_precision == "BF16" and eff_total_vram < 88.0)) else 32`. | **Residual hardcoded VRAM-threshold concurrency cap (§3.1, Blackboard item 1).** |
| `L2986-2988`, `L3055` | `build_vllm_serve_args()` | Hardcoded VRAM threshold `tight_qwen4_bf16 = bool(is_qwen4 and resolved_precision == "BF16" and eff_total_vram < 88.0)` forcing `--enforce-eager` and disabling MTP. | **Residual hardcoded VRAM threshold (`< 88.0`).** |
| `L3009-3010` | `build_vllm_serve_args()` | Emits `--max-model-len` ONLY when caller supplied explicit `max_model_len`; omits it completely otherwise (causing vLLM to try full 1M/262K and crash-retry!). Also zero `--kv-offloading-size` emission on High-RAM Colab runtimes and zero vLLM CLI capability probe. | **Missing native vLLM delegation (§3.3(2), §3.3(3), §3.3(5)).** |
| `L3071-3115` | `build_vllm_serve_args()` | Hardcoded placeholder fallbacks in `resolved_flags`: `native_max_pos` fallback `(1048576 if is_qwen4 else 32768)` (`L3076`), `resolved_flags["max_model_len"]` falls back to `native_max_pos` (`L3099`), `max_num_seqs` falls back to `32` (`L3101`), `max_num_batched_tokens` falls back to `16384` (`L3102`). | **Placeholder context/concurrency fallbacks (§3.1, §3.3(7)).** |
| `L3141`, `L3199-3228`, `L4135`, `L6308-6330` | `build_llama_server_args()`, `_default_spawn_llama_server_process_slot()`, `_spawn_for_selection()` | Hardcoded `parallel_slots: int = 2` (clamped `1..4`) and `_spawn_for_selection()` never passes `parallel_slots=agent_count`! Missing `--kv-unified`, missing `--ctx-size 0`, missing `--fit-ctx <floor>`, missing `--cache-type-k q8_0 --cache-type-v q8_0`! | **Direct violation of §3.4(2)-(4) & §6.2(9):** Solo sessions split context across 2 idle slots without unified KV, omit `--ctx-size 0` + `--fit-ctx`, and omit native `q8_0` KV cache quantization. |
| `L2091`, `L4209-4210`, `L5534-5535`, `L5655`, `L5821`, `L6945` | `EngineProcessSlot`, `_default_spawn_llama_server_process_slot()`, `LoadedModelSlot`, `BatchedQwen35ServingEngine.__init__`, `_bind_engine_process_slot()`, `load_model_stack()` | Hardcoded **`32768`** placeholder fallback for `max_model_len` / `active_context_length` across 6 sites (plus `max_num_batched_tokens=16384`, `max_num_seqs=32`). | **Direct violation of §3.1 & §3.3(7)/§3.4(7):** Fabricated `32768` fallback can leak into `/health` and `/v1/models` if live readback returns empty. |
| `L3849-3906` | `_query_live_engine_metadata()` | Silently swallows HTTP/JSON exceptions (`except Exception: pass`); for `llama.cpp`, falls back to `/v1/models` `meta.n_ctx_train` (training context ceiling, NOT fitted active `n_ctx`!). | **Silent swallow + `{correctness}` hazard (§3.3(7), §3.4(7), `RULE[user_global]`).** |

### 3.2 `platodoom/catalog.py`
| Line(s) | Symbol / Site | Exact Residual Logic | FS-032 Part 2 Gap / `{errors}` Classification |
|---|---|---|---|
| `L769-802` | `_compute_supported_hardware_tiers()` | Checks static `allowed_gpus`, hand-rolled `gpu_w <= vram - 1.5`, `ple_ram + 4.0 <= ram`, and `est_tot <= (vram + ram - 6.0)`. | **Residual hand-rolled memory subtraction & static GPU gates (§3.1, §3.2).** |
| `L1014`, `L1030`, `L1049`, `L1065`, `L1081`, `L1121`, `L1141`, `L4638-4639`, `L7611-7612` | `_VARIANTS_QWEN4_OFFICIAL`, `_VARIANTS_QWEN4_CYBERFROST`, `_VARIANTS_QWEN4_OBLITERATUS`, `resolve_model_precision_variant()`, `export_colab_catalog_payload()` | Static `allowed_gpus` allow-lists on every Qwen4 variant — notably `_VARIANTS_QWEN4_OFFICIAL["BF16"]["allowed_gpus"] = ["G4"]` (blocking `A100-80GB`/`H100` despite identical `65.26 GiB` weights to `OBLITERATUS`/`Cyber-Frost` BF16!) and `qwen4-35b-official` has `gguf_artifacts: []` and `supported_hardware_tiers: ["G4", "H100", "A100-80GB"]` (no A100-40GB path at all). | **Static GPU allow-list rejection (§3.1, §3.2, §6.2(10)).** |
| `L1174-2247` | `BUILTIN_MODEL_CATALOG` | Every non-Qwen4 text model carries hardcoded placeholder `max_model_len: 16384` (7 models) or `max_model_len: 32768` (7 models) alongside true `native_max_position_embeddings: 131072 / 262144`. | **Hardcoded placeholder context lengths (§3.1).** Can leak into `omp_qwen_adapter.py` / `session.py` fallbacks. |
| `L4698-4752` | `_match_gguf_artifact()` | Hand-rolled `combined_budget = float(vram_total_gib) + float(host_ram_avail_gib) - 6.0` (`L4734`) rejecting GGUF before `llama-server --fit on` runs. | **Direct violation of §3.1 & §3.4(1).** |
| `L4931-4958`, `L4991`, `L5047-5051` | `select_engine_and_artifact()` (`_check_vllm_variant`, `_build_gguf_success`, `_evaluate_llama_cpp`) | Static `allowed_gpus` check (`L4933-4937`); hand-rolled `gpu_w > (eff_vram - 1.5)` (`L4941`); `(ple_g + 4.0) > eff_ram` (`L4950`); `est_tot > (eff_vram - 2.0)` (`L4991`); static `supported_hardware_tiers` block inside `_evaluate_llama_cpp` (`L5048-5051`). | **Residual hand-rolled headroom equations & static GPU gates (§3.1, §3.2, §3.4(1)).** |
| `L5327-5342`, `L5575-5588` | `route_gpu_for_model_alias()`, `select_optimal_gpu_tier()` | Static `allowed_gpus` checks and hand-rolled `usable_vram_gib < req_w + 1.5` headroom math. | **Residual headroom subtraction & static allow-list.** |
| `L5380-5427` | `_check_hardware_tier_and_precision_eligibility()` | Static `supported_hardware_tiers` & `allowed_gpus` rejection gate (called by `verify_stack_vram_compatibility` & `resolve_multi_model_agent_allocation`). | **Static GPU rejection gate (§3.1, §3.2).** |
| `L6107`, `L6298`, `L6505` | `verify_stack_vram_compatibility()`, `resolve_multi_model_agent_allocation()` | Hand-rolled `total_weights_gb <= (avail_mem - 1.5)` + `_check_hardware_tier_and_precision_eligibility()`. | **Residual VRAM headroom subtraction & static gate.** |

### 3.3 `scripts/provision_colab_serving.py` & `notebooks/serve_sandcastle_vllm.ipynb`
| Line(s) | Symbol / Site | Exact Residual Logic | FS-032 Part 2 Gap / `{errors}` Classification |
|---|---|---|---|
| `L3288` | `_build_cell2_hardware_code()` -> `_c2_read_host_ram_gib()` | Fabricates `avail = tot * 0.85` fallback if `MemAvailable` is absent. | **Arbitrary `0.85` multiplier fallback (`RULE[user_global]`, §3.1).** |
| `L3358-3372` | `_build_cell2_hardware_code()` -> `_c2_vllm_fits()` | **Duplicated** static `allowed_gpus` rejection, `gw > (vram_gb - 1.5)`, and `(ple + 4.0) > host_ram_avail_gib`. | **Duplicated static GPU gate & hand-rolled VRAM/RAM subtraction (§3.1, §3.2).** |
| `L3376-3387` | `_build_cell2_hardware_code()` -> `_c2_gguf_fits()` | **Duplicated** `combined_avail = vram_gb + host_ram_avail_gib - 6.0` subtraction gate. | **Duplicated manual VRAM+RAM subtraction gate overriding `llama-server --fit on` (§3.1, §3.4(1)).** |
| `L3418-3419` | `_build_cell2_hardware_code()` (stack check) | Hand-rolled `_tot_w > (vram_gb - 1.5)` fatal unassign check. | **Residual headroom subtraction.** |
| `L3492`, `L3518` | `_build_cell2_hardware_code()` (GGUF selection) | Hand-rolled `MEMORY_PLACEMENT = 'gpu_resident' if (_g_tot > 0 and _g_tot <= (vram_gb - 2.0)) else 'hybrid_gpu_cpu_offload'`. | **Residual VRAM threshold guess.** |
| `L3612-3698` | `_build_cell2_hardware_code()` (inline `llama.cpp` installer) | **TWO BUGS:** (1) **Runaway multi-release download loop** (`for _rel in _rels` over 10 releases with NO `break` after first release publishing CUDA tarballs — unlike `colab_server.py:2618`, if prebuilt tarballs fail CUDA check, it downloads every tarball across all 10 releases!). Also omits `cu13` matching and `--version` verification. (2) **Sentinel schema mismatch:** writes `{'server_bin': ..., 'cuda_devices': ..., 'ts': ...}` WITHOUT `'cuda_verified': True`, whereas `colab_server.py:2464` checks `sdata.get('cuda_verified') is True`! | **Direct violation of §3.4(5) ("without looping through incompatible release archives indefinitely") + Cell 2/Cell 4 sentinel `{correctness}` bug.** |
| `L48`, `L852-856`, `L1858`, `L8735` | `register_colab_qwen_endpoint()`, `read_registered_endpoint()`, `ensure_colab_serving_endpoint()` | Hardcoded `MAX_MODEL_LEN = 16384`, `MAX_PARALLEL_AGENTS = 12`, `MAX_NUM_BATCHED_TOKENS = 16384` defaults written into endpoint registry JSON (can mask missing live context length!). | **Hardcoded placeholder context-length fallback (§3.1, §3.3(7)).** |
| `L1774`, `L3923` | `read_gpu_routing_profile()`, `_build_headless_drive_notebook_bytes()` | Defaults `max_seqs = 32` (`4 if is_tpu_tier else 32`), injected into Cell 1 `SANDCASTLE_MAX_PARALLEL_AGENTS` and `nb.metadata.colab.routed_max_num_seqs`. | Concurrency default propagated into notebook metadata. |
| `notebooks/serve_sandcastle_vllm.ipynb` | Cells 1, 2, 4 | Contains rendered copies of Cell 1 (`PLATODOOM_CATALOG_PAYLOAD` with `allowed_gpus`), Cell 2 (duplicated math + runaway llama.cpp loop), and Cell 4 (verbatim `colab_server.py` with `0.85x` retry loop + missing native vLLM/llama.cpp flags). | **Must be regenerated via `render_checked_in_serve_notebook_bytes()`** after editing `catalog.py`, `colab_server.py`, and `provision_colab_serving.py`. |

### 3.4 `platodoom/session.py` & `curation/api_client.py` (Plus Secondary Consumers)
| File & Line(s) | Symbol / Site | Exact Residual Logic | FS-032 Part 2 Gap / `{errors}` Classification |
|---|---|---|---|
| `curation/api_client.py:306-308, 1040-1043` | `MAX_PARALLEL_AGENTS = 12`, `MAX_MODEL_LEN = 16384`, `MAX_NUM_BATCHED_TOKENS = 16384`, `register_colab_qwen_endpoint()` | Hardcodes `"max_model_len": 16384` as default in registered endpoint JSON before/without live `/v1/models` telemetry. | **Hardcoded placeholder context-length default (§3.1, §3.3(7)).** |
| `platodoom/session.py:724-746, 827, 2020-2024` | `_resolve_effective_max_model_len()`, `_compact_messages()`, `PlatoSession.__init__` | Falls back to catalog `max_model_len` or hardcoded `32768` before live telemetry arrives. | Keep strictly as pre-connection compaction ceiling only if needed, never reporting it as live `active_context_length`. |
| `platodoom/session.py:3808-3809, 3876` | `connect_manual_endpoint()` | Falls back to `self.active_context_length or self.max_model_len` when registering/returning manual endpoint metadata — can write guessed pre-boot `max_model_len` into registry if live probe omitted `active_context_length`. | **Must report live engine-measured `active_context_length` truthfully (§3.3(7), §3.4(7)).** |
| `platodoom/session.py:4864-4880, 5052-5070` | `configure_stack()`, `configure_multi_model_agents()` | After `post_probe = probe_colab_qwen_endpoint(...)`, neither method calls `self._ingest_live_telemetry(post_probe)` (nor passes `fetch_health=True`), so `active_context_length`, `active_engine`, and `memory_placement` are not refreshed after stack load! | **Missing live telemetry readback after stack load (§3.3(7), §3.4(7)).** |
| `platodoom/session.py:5624-5625` | `switch_model()` | Injects `req_body["precision"] = str(vram_check["selected_precision"])` computed locally from potentially stale/generic `self.vram_total_gb` even when the user did NOT pass an explicit `@PRECISION`, overriding the Colab supervisor's hardware-adaptive selection on neighboring GPUs! | **Cross-tier adaptation hazard (§3.2):** Only forward `precision` when user explicitly specified one (`@PRECISION`). |
| `scripts/omp_qwen_adapter.py:1258-1284` | Context resolution helper | Prefers `live_model_record` (`active_context_length` / `max_model_len`) first (good!), then falls back to `registry_record["max_model_len"]` (vulnerable to `api_client.py`'s `16384` default!), legacy `max_model_len_a100` (`<= 32768`), or `16384`. | Once server & registry always carry real live `active_context_length`, `omp_qwen_adapter` picks it up automatically via `live:active_context_length`. |

---

## 4. Detailed Engine Architecture Maps

### 4.1 `vLLM` (`vllm serve`) Mechanics Map (`curation/colab_server.py`)
- **Arg Builder:** `build_vllm_serve_args(...)` (`curation/colab_server.py:2803-3131`) returns `{"argv": List[str], "env": Dict[str, str], "resolved_flags": Dict[str, Any]}`.
  - Currently emits: `[resolved_bin, "serve", ckpt_str, "--host", host, "--port", port, "--served-model-name", clean_alias, "--dtype", ("float16" if cc_int < 80 else "auto"), "--kv-cache-dtype", kv_cache_dtype, "--gpu-memory-utilization", f"{gpu_util:.4f}", "--enable-prefix-caching", "--enable-chunked-prefill"]` + optional `--attention-config.indexer_kv_dtype`, `--max-model-len` (ONLY if explicit), `--max-num-seqs`, `--max-num-batched-tokens`, `--quantization`, `--quantization-config`, `--load-format fastsafetensors`, `--mamba-ssm-cache-dtype auto`, `--language-model-only` / `--limit-mm-per-prompt`, `--enforce-eager`, `--disable-flashinfer-autotune`, `--engram-config '{"disk_offload":true}'`, `--trust-remote-code`, tool/reasoning parsers, `--speculative-config`.
- **What Is Missing for FS-032 Part 2 (§3.3):**
  1. **Cached CLI Capability Detection (`vllm serve --help`):** Zero capability probing exists today! Needs an O(1)-cached helper (e.g., `_detect_vllm_serve_capabilities(resolved_bin)`) inspecting `vllm serve --help` (or Python CLI schema) for:
     - Native automatic context length (`--max-model-len auto` / `-1`)
     - Native CPU KV-cache offloading (`--kv-offloading-size`, `--kv-offloading-backend`)
     - Native CPU weight/embedding offloading if applicable
     - Must fail fast or surface capability gaps transparently per §3.3(5) without crashing blindly on `unrecognized arguments` and without reverting to hand-rolled math.
  2. **Single-Boot Native Auto-Context:** When caller omits `max_model_len`, emit `--max-model-len auto` (or `-1`, whichever the verified `vLLM` build supports) so `vLLM` profiles free post-load VRAM and sizes context in **strictly 1 startup pass**. When caller provides explicit `max_model_len`, forward verbatim.
  3. **Native High-RAM CPU KV-Cache Offloading:** On Colab High-RAM VMs (`83.5–180 GB` host RAM), when VRAM is tight and the verified `vLLM` binary supports `--kv-offloading-size`, enable native KV CPU offloading rather than artificial caps or rejections.
  4. **Removal of 2-Pass `0.85x` Crash-Scrape Retry Loop:** Delete `_VLLM_ESTIMATED_MAX_LEN_RE`, `parse_vllm_reported_max_model_len()`, `reported_max_model_len` scraping, and the `for attempt in (1, 2)` / `0.85x` retry logic in `_default_spawn_vllm_process_slot()`.
  5. **ISA-Safe Native KV Cache Dtype:** Verify `--kv-cache-dtype` behavior on `sm_80`, `sm_89`, `sm_90`, `sm_120` (avoid forcing `nvfp4` KV onto unsupported GPUs/kernels).
  6. **Strict Live `/v1/models` Readback:** Immediately after `/health` HTTP 200, query `GET /v1/models` (`_query_live_engine_metadata()`) and require/propagate the live `max_model_len` as the single source of truth (zero `32768` fallback fabrication).

### 4.2 `llama.cpp` (`llama-server`) Mechanics Map (`curation/colab_server.py` + `scripts/provision_colab_serving.py`)
- **Binary Provisioning (Currently Duplicated in 2 Places):**
  1. `curation/colab_server.py`: `_select_llama_cpp_cuda_release_assets()` (`L2549-2620`) + `_ensure_llama_cpp_installed()` (`L2623-2796`) + `_verify_llama_server_cuda_binary()` (`L2500-2518`) + `_is_llama_cpp_sentinel_ready()` (`L2456-2467`).
     - Properly breaks on the first GitHub release with Ubuntu x64 CUDA assets (`if selected: break` at `L2618`), pairs companion `cudart-*` archive, verifies `--version` and `--list-devices` (refusing silent CPU-only fallback), falls back to single-arch CUDA `cmake` build (`-DCMAKE_CUDA_ARCHITECTURES=<sm>`), and writes sentinel with `"cuda_verified": True`.
  2. `scripts/provision_colab_serving.py` Cell 2 (`L3584-3701`):
     - **Bug 1 (Runaway loop):** Iterates up to 10 releases without breaking after the first matching CUDA release (`if _installed: break` only stops on success), repeatedly downloading incompatible release archives.
     - **Bug 2 (Missing `cu13` + `--version`):** Matches only `cuda`/`cu12` (missing `cu13`) and omits `--version` check.
     - **Bug 3 (Sentinel mismatch):** Omits `"cuda_verified": True` in `/opt/llama-cpp/.platodoom_llama_cpp_ready.json`, disagreeing with `_is_llama_cpp_sentinel_ready()` in Cell 4!
- **Arg Builder (`build_llama_server_args()`, `curation/colab_server.py:3134-3251`):**
  - Currently emits:
    ```
    llama-server --model <gguf> --host <host> --port <port> --alias <alias>
      --fit on --fit-target 1024 --flash-attn on --jinja --reasoning-format auto
      --metrics --parallel <max(1, min(4, parallel_slots or 2))>
      [--ctx-size <explicit_max_model_len>] [--mmproj <mmproj_path>]
    ```
  - **What Is Missing / Broken for FS-032 Part 2 (§3.4 & §6.2(9)):**
    1. **Missing `--kv-unified`:** Without `--kv-unified`, `--parallel N` statically divides total context across `N` slots!
    2. **Hardcoded `--parallel 2` for solo sessions:** `parallel_slots` defaults to `2` (`L3141, L4135`) and `_spawn_for_selection()` (`L6308-6330`) never forwards `parallel_slots=agent_count`! Solo interactive sessions (`agent_count=1`) should pass `--parallel 1` (or align strictly to `agent_count` alongside `--kv-unified`), so 1 active user gets 100% of fitted context.
    3. **Missing `--ctx-size 0` & `--fit-ctx <floor>` when no explicit override:** Currently omits `--ctx-size` and `--fit-ctx` completely! Without `--ctx-size 0` + `--fit-ctx <generous_floor>` + `--fit-target <mib>`, `llama_params_fit` can shrink context down toward `llama.cpp`'s minimal `4096`-token floor instead of offloading layers/MoE tensors into Colab High-RAM (`83.5–180 GB`) to preserve a large coding/chat context window!
    4. **Missing native KV-cache quantization (`--cache-type-k q8_0 --cache-type-v q8_0`):** Missing today; needed with `--flash-attn on` for ~2× usable context per GiB of VRAM natively.
    5. **Explicit `--ctx-size` verbatim override:** Preserve verbatim `--ctx-size <explicit_max_model_len>` when operator passes `--max-model-len` (and omit/avoid conflicting `--fit-ctx` adjustment against explicit user override).
    6. **Hardcoded `32768` fallback in `_default_spawn_llama_server_process_slot()` (`L4209-4210`):** Remove `or 32768` placeholder; rely on live `/props` readback (`default_generation_settings.n_ctx` / `n_ctx`), falling back to `/v1/models` ONLY for active fitted context (NOT `meta.n_ctx_train` which is training max, not runtime fitted `n_ctx`!).

---

## 5. Existing Modules & Functions to Reuse (Do Not Duplicate)

| Module | Function / Class | Signature & Return Contract | Reuse Role in FS-032 Part 2 |
|---|---|---|---|
| `platodoom/catalog.py` | `GPU_TIER_SPECS`, `reconcile_physical_gpu_tier()`, `format_gpu_tier_label()` | `reconcile_physical_gpu_tier(raw_tier, *, vram_total_gib, compute_capability, accelerator_name) -> Tuple[str, float]` | Canonical binary GiB hardware tier reconciliation across `A100` (39.5 GiB), `A100-80GB` (79.25 GiB), `H100` (79.25 GiB), `G4` (95.0 GiB). |
| `platodoom/catalog.py` | `export_colab_catalog_payload(config=None)` | Returns `schema_version=2` JSON-serializable dict consumed by Cells 1–4. | Single declarative SSOT snapshot for runtime specs, model repos, GGUF artifacts, and parser specs (strip static `allowed_gpus` / placeholder `max_model_len` math). |
| `platodoom/catalog.py` | `select_engine_and_artifact(...)`, `verify_vram_compatibility(...)`, `validate_model_gpu_compatibility(...)` | Returns `{compatible, code, engine, memory_placement, alias, tier, selected_precision, selected_repo, variant, gguf_artifact, diagnostic, ...}`. | Reuse and simplify to pure factual artifact/format feasibility (zero VRAM/RAM subtraction equations or static `allowed_gpus` gates) while keeping return keys compatible for `cli.py`, `session.py`, `swarm.py`, `standby.py`, `provision_colab_serving.py`. |
| `curation/colab_server.py` | `_detect_colab_hardware()`, `classify_gpu_tier()`, `_read_host_ram_gib()`, `_read_disk_free_gib()` | Returns measured `{accelerator_type, accelerator_name, gpu_tier, compute_capability_tuple, compute_capability, vram_total_gib, vram_free_gib, host_ram_total_gib, host_ram_available_gib, disk_free_gib, is_tpu}`. | Authoritative live hardware measurement inside Colab. |
| `curation/colab_server.py` | `_select_llama_cpp_cuda_release_assets()`, `_verify_llama_server_cuda_binary()`, `_ensure_llama_cpp_installed()` | Returns verified CUDA `llama-server` path & writes sentinel with `cuda_verified=True`. | Reuse pattern (and mirror/fix identically in Cell 2 so Cell 2 stops looping across 10 releases and writes matching sentinel!). |
| `curation/colab_server.py` | `build_vllm_serve_args()`, `build_llama_server_args()`, `_query_live_engine_metadata()`, `_detect_llama_server_memory_placement()` | Synthesizes native engine CLI argv & queries live `/v1/models` + `/props` + log placement. | Extend in-place with native vLLM capability probe + `--max-model-len auto`/`-1` + `--kv-offloading-size`, and native llama-server `--ctx-size 0`, `--fit-ctx`, `--kv-unified`, `--cache-type-k`/`-v`, dynamic `--parallel`. |
| `curation/colab_server.py` | `extract_vllm_root_cause_diagnostic()`, `_wait_for_vllm_slot_health()`, `_terminate_slot_process_group()`, `_invoke_colab_runtime_unassign()` | Crash fail-fast (FS-029 zero boot timers), PGID cleanup + VRAM reclaim verification, active `runtime.unassign()`. | Preserve intact for fail-fast truthfulness (§3.5). |
| `curation/api_client.py` | `probe_colab_health()`, `_extract_primary_live_telemetry()`, `probe_colab_qwen_endpoint()` | Returns live `{online, models, model_details, health, engine, memory_placement, active_context_length, gpu_tier, vram_total_gib, host_ram_total_gib, vision, ...}`. | Reuse end-to-end live readback pipeline (eliminate `MAX_MODEL_LEN=16384` fallback pollution in `register_colab_qwen_endpoint`). |
| `scripts/provision_colab_serving.py` | `render_checked_in_serve_notebook_bytes()`, `_extract_live_probe_model_metadata()`, `parse_detected_colab_accelerator()`, `parse_fatal_unassign_sentinel()` | Deterministic single-source notebook generator & live metadata extractors. | Must run `render_checked_in_serve_notebook_bytes()` to regenerate `notebooks/serve_sandcastle_vllm.ipynb` after any Cell 1–4 or catalog edit. |
| `platodoom/session.py` | `PlatoSession._ingest_live_telemetry()`, `_extract_probe_model_vision_and_context()` | Updates all live hardware, engine, placement, and `active_context_length` fields atomically. | Reuse across `ensure_endpoint()`, `connect_manual_endpoint()`, `switch_model()`, `configure_stack()`, and `configure_multi_model_agents()`. |

---

## 6. Required Code Edits, Callers, Notebook/Bundle Sync & Test Suite Impact

### 6.1 Required Edits & Genuinely Missing Components
1. **`curation/colab_server.py` (Core Engine Delegation):**
   - **Add** cached `vllm serve` CLI capability detection helper (e.g., `_detect_vllm_serve_capabilities(vllm_bin)`) inspecting supported flags (`--max-model-len` `auto`/`-1`, `--kv-offloading-size`, etc.) before spawning so no binary crashes with `unrecognized arguments`.
   - **Edit `build_vllm_serve_args()`:**
     - Emit native automatic context length (`--max-model-len auto` or `-1` per probed capability) whenever `max_model_len` is not explicitly supplied; forward explicit `max_model_len` verbatim.
     - Emit native `--kv-offloading-size` on High-RAM runtimes when supported and GPU VRAM is constrained (without inventing custom KV-byte math).
     - Remove hardcoded Qwen4 VRAM-threshold concurrency cap (`eff_total_vram < 70.0 / < 88.0`), hardcoded `tight_qwen4_bf16` `< 88.0` threshold, hardcoded `32768` fallback, and `_check_host_ram_for_ple_offload()`'s hand-rolled `+ 4.0 GiB` subtraction gate (let `vLLM` / `--engram-config` handle memory natively).
     - Audit/align ISA-safe KV cache dtype selection (`--kv-cache-dtype`) across `sm_80`, `sm_89`, `sm_90`, `sm_120`.
   - **Edit `_default_spawn_vllm_process_slot()` & remove retry helpers:**
     - Remove `_VLLM_ESTIMATED_MAX_LEN_RE`, `parse_vllm_reported_max_model_len()`, `VLLMStartupError.reported_max_model_len`, and the 2-pass `0.85x` crash-scrape-retry loop (`for attempt in (1, 2)`). Strictly 1 single boot pass; fail fast verbatim on engine error.
   - **Edit `build_llama_server_args()`, `_default_spawn_llama_server_process_slot()`, `_spawn_for_selection()`:**
     - Emit `--fit on`, `--fit-target <mib>`, `--kv-unified`, `--flash-attn on`, `--cache-type-k q8_0`, `--cache-type-v q8_0`, `--jinja`, `--reasoning-format auto`, `--metrics`.
     - When `max_model_len` is NOT explicitly supplied: emit `--ctx-size 0` + context-preserving `--fit-ctx <floor>` (appropriate for large-context coding/chat on High-RAM Colab). When `max_model_len` IS explicitly supplied: forward `--ctx-size <explicit>` verbatim.
     - Align `--parallel` to actual `agent_count` (default `1` for solo interactive sessions, passed from `_spawn_for_selection()`), not hardcoded `2`.
     - Remove `32768` placeholder fallbacks across `EngineProcessSlot`, `_default_spawn_llama_server_process_slot`, `LoadedModelSlot`, `BatchedQwen35ServingEngine.__init__`, `_bind_engine_process_slot`, `load_model_stack`.
   - **Edit `_query_live_engine_metadata()`:**
     - Prefer `/props` (`default_generation_settings.n_ctx` / `n_ctx`) strictly over `/v1/models` `meta.n_ctx_train` (do NOT confuse training ceiling with active fitted `n_ctx`!). Do not fabricate `32768` if unavailable; report truthfully.
   - **Edit `select_colab_engine_and_artifact()`:**
     - Remove static `allowed_gpus` gate, hand-rolled `vram_total - 1.5`, `ple_ram + 4.0`, `vram_total + eff_ram_avail - 6.0`, and `vram_total - 2.0` placement math. Keep factual format/artifact selection (explicit engine honored strictly; `auto` picks `vllm` vs `llama.cpp` GGUF using simple factual artifact availability & physical GPU feasibility, letting the engine profile exact memory/offload/context).
2. **`platodoom/catalog.py` (Declarative SSOT Cleanup):**
   - Remove static `allowed_gpus` allow-lists (especially `qwen4-35b-official@BF16` G4-only lock) and static `supported_hardware_tiers` rejections that block capable neighboring GPUs (`A100`, `A100-80GB`, `H100`, `G4`) before `vLLM` or `llama.cpp` can run. (Verify whether `qwen4-35b-official` also benefits from `MXFP4_ONLINE` or declared GGUF artifact so it adapts on A100-40GB alongside Cyber-Frost and OBLITERATUS!)
   - Remove hand-rolled `- 1.5`, `+ 4.0`, `- 6.0`, `- 2.0` subtraction equations from `_compute_supported_hardware_tiers()`, `_match_gguf_artifact()`, `select_engine_and_artifact()`, `route_gpu_for_model_alias()`, `select_optimal_gpu_tier()`, `_check_hardware_tier_and_precision_eligibility()`, `verify_stack_vram_compatibility()`, and `resolve_multi_model_agent_allocation()`.
   - Remove or update hardcoded `16384`/`32768` `max_model_len` placeholders on text models in `BUILTIN_MODEL_CATALOG` so they don't contradict `native_max_position_embeddings` or leak as guessed context sizes.
   - Verify & align `VLLM_STANDARD_RUNTIME["vllm_spec"]` (`vllm==0.33.0`) and `QWEN4_VLLM_WHEEL_SPEC` (`54d590df`) per §3.3(5) & §7(1) if either lacks native `--max-model-len auto`/`-1` or `--kv-offloading-size`.
3. **`scripts/provision_colab_serving.py` (Cell 2 Deduplication & Registry Hygiene):**
   - **Cell 2 (`_build_cell2_hardware_code`):**
     - Remove `_c2_read_host_ram_gib()`'s fabricated `tot * 0.85` fallback.
     - Remove duplicated static `allowed_gpus` checks, `vram_gb - 1.5`, `ple + 4.0`, `vram_gb + host_ram_avail_gib - 6.0`, and `vram_gb - 2.0` math (keep Cell 2 router 100% aligned with `colab_server.py` and `catalog.py`).
     - Fix the runaway 10-release `llama.cpp` download loop (break after evaluating the latest release with matching CUDA assets, include `cu13` matching, verify `--version` + `--list-devices`, and write `'cuda_verified': True` to `/opt/llama-cpp/.platodoom_llama_cpp_ready.json` so Cell 2 and Cell 4 sentinels match!).
   - **Registry Defaults (`register_colab_qwen_endpoint`, `read_registered_endpoint`):** Stop stamping hardcoded `MAX_MODEL_LEN = 16384` as a fake active context length when live telemetry has not reported one.
4. **`curation/api_client.py`:**
   - Stop stamping hardcoded `MAX_MODEL_LEN = 16384` as default in `register_colab_qwen_endpoint()` (`L1042`) when live engine metadata is absent (preserve module constants only if external callers import them for compatibility — check `scripts/qwen_worktree_agent.py`!).
5. **`platodoom/session.py`:**
   - Ensure `switch_model()` (`L5625`) only sends `"precision"` in `POST /v1/internal/switch-model` when the user explicitly specified `@PRECISION` (so the remote Colab supervisor adapts freely to its leased GPU).
   - Call `self._ingest_live_telemetry(post_probe)` (with `fetch_health=True`) in `configure_stack()` and `configure_multi_model_agents()`.
   - In `connect_manual_endpoint()` (`L3808-3809, L3876`) and `_resolve_effective_max_model_len()`, never report guessed pre-boot `32768` as live `active_context_length`.
6. **Notebook Regeneration & Bundle Manifest Verification:**
   - Regenerate `notebooks/serve_sandcastle_vllm.ipynb` deterministically from `scripts.provision_colab_serving.render_checked_in_serve_notebook_bytes()`.
   - Keep zero new runtime files unless strictly necessary; if any new file is added, update BOTH `platodoom/bundle.py::RUNTIME_BUNDLE_MANIFEST` AND `bin/platodoom.mjs::RUNTIME_BUNDLE_MANIFEST` in lockstep (and update manifest length assertions in `tests/test_fs015_local_control_plane.py:130` and `tests/test_fs032_part1_manual_colab_launch.py:440`).

### 6.2 Upstream Callers & Downstream Consumers Touched
| Edited Symbol | All Verified Callers / Consumers |
|---|---|
| `platodoom.catalog.verify_vram_compatibility` | `platodoom/__init__.py:86`, `platodoom/catalog.py:5538`, `platodoom/cli.py:953,1182,1341`, `platodoom/session.py:54,635`, `platodoom/swarm.py:40,297`, `scripts/provision_colab_serving.py:7075,7150,7155,7540,7554` |
| `platodoom.catalog.validate_model_gpu_compatibility` | `platodoom/__init__.py:87`, `platodoom/catalog.py:5590`, `platodoom/standby.py:30,248,252,287` |
| `platodoom.catalog.select_engine_and_artifact` | `platodoom/__init__.py:83`, `platodoom/catalog.py:5350,5474,5955,6012,6228,6453,7712` |
| `platodoom.catalog.verify_stack_vram_compatibility` | `platodoom/__init__.py:89`, `platodoom/catalog.py:6669,6685,6819`, `scripts/provision_colab_serving.py:7075,7138` |
| `platodoom.catalog.export_colab_catalog_payload` | `curation/colab_server.py:185`, `scripts/provision_colab_serving.py:446`, `notebooks/serve_sandcastle_vllm.ipynb` Cell 1 |
| `curation.api_client.MAX_MODEL_LEN` | `curation/api_client.py:307,1042`, `scripts/provision_colab_serving.py:48,852,1858,8735`, `scripts/qwen_worktree_agent.py:28,158,671,673,675` |
| `curation.colab_server.build_vllm_serve_args` / `build_llama_server_args` | `curation/colab_server.py:3966,4159`, plus test suites below |
| `curation.colab_server._default_spawn_vllm_process_slot` / `_default_spawn_llama_server_process_slot` | `curation/colab_server.py:5619,5620,6506,6507,6882,6883`, plus FS-015 / FS-023 / FS-029 / Qwen4 tests |

### 6.3 Existing Test Suites Pinning Superseded Behavior (Must Update + Extend)
| Test File | Specific Tests Affected by FS-032 Part 2 |
|---|---|
| `tests/test_fs015_colab_dual_engine.py` | `test_zero_forbidden_math_and_shadow_symbols_across_slice_b_files` (extend forbidden symbols list for FS-032 Part 2!); `test_vllm_serve_args_allows_nvfp4_on_sm80_uses_lossless_kv_and_omits_forced_max_len` (currently asserts `assertNotIn("--max-model-len", argv)` and `max-num-seqs <= 32`!); `test_vllm_bounded_retry_on_estimated_max_model_len` & `test_vllm_no_retry_when_estimated_max_len_below_4096` (currently pin the 2-pass `0.85x` retry loop — MUST replace with single-pass native auto-context + capability-probe tests!); `test_llama_server_args_and_multishard_gguf_staging` & `test_llama_server_live_props_n_ctx_readback` (update for `--ctx-size 0`, `--fit-ctx`, `--kv-unified`, `--cache-type-k`/`-v`, solo `--parallel 1`); `test_slice_a_and_slice_b_routers_agree_on_live_ssot_catalog`; `test_checked_in_notebook_ssot_snapshot_matches_live_catalog_and_has_no_secrets`. |
| `tests/test_fs015_local_control_plane.py` | `test_zero_forbidden_serving_math_or_shadow_catalogs_in_slice_a`; `test_bundle_manifest_parity_between_python_and_mjs` (asserts 177 files); `test_dual_engine_router_rules_across_tiers`; `test_status_live_health_telemetry_and_model_slash_flags`. |
| `tests/test_qwen4_catalog_and_colab_serving.py` | `test_01_official_qwen4_catalog_entries_and_zero_default_regression` & `test_02_strict_80gb_plus_hardware_tier_and_precision_gating` (currently assert `allowed_gpus` on Qwen4 variants and `qwen4-35b-official@BF16` G4-only!); `test_06_qwen4_hybrid_kv_gdn_math_and_g4_bf16_1m_no_clamp` (calls `parse_vllm_reported_max_model_len`!); `test_08_qwen4_vllm_serve_args_synthesis_mtp_kv_vision_and_host_ram` (asserts `assertNotIn("--max-model-len", argv)`, `nvfp4` KV on H100, and host-RAM `RuntimeError` at `28.0 GiB`). |
| `tests/test_fs025_multimodal_vision.py` | `test_v10_all_8_vision_models_routing_and_obliteratus_mmproj_truth` (L1246-1340: verifies `build_llama_server_args`, `select_engine_and_artifact`, `select_colab_engine_and_artifact` Vision routing & `missing_mmproj` fail-fast). |
| `tests/test_fs029_native_engine_lifecycle_no_timers.py` | `test_canonical_function_signatures_have_no_wall_clock_kill_defaults` (inspects `_default_spawn_vllm_process_slot` & `_default_spawn_llama_server_process_slot` signatures); `test_checked_in_notebook_matches_single_source_renderer_and_has_zero_secrets`; `test_runtime_bundle_manifest_parity_and_isolated_materialization`. |
| `tests/test_fs032_part1_manual_colab_launch.py` | `test_runtime_bundle_manifest_stays_177_and_in_sync`; `test_checked_in_notebook_byte_identity_preserved`; Part 1 manual launch lifecycle regression guard. |
| `tests/test_qwen4_cli_session_vision.py` & `tests/test_colab_drive_notebook_sync.py` | Regression guards for session 1M context, `omp_qwen_adapter` context propagation, vision flags, and notebook sync. |

### 6.4 Mandatory Pre-Implementation Empirical Checks (FS-032 §7)
Before locking exact CLI flag strings in planning/implementation, downstream agents MUST empirically verify:
1. **Live upstream `vLLM` CLI flag support on BOTH pinned builds (`vllm==0.33.0` and Qwen4 wheel `54d590df`):**
   - Whether `--max-model-len auto` and/or `--max-model-len -1` is accepted natively by `vllm serve` on each build (and if not, identify the exact upstream `vLLM` version/wheel that adds it per §3.3(5)).
   - Exact flag names and units for native CPU KV-cache offloading (`--kv-offloading-size`, `--kv-offloading-backend`) on each build.
   - Safe KV-cache dtype behavior (`auto` vs `fp8` vs `nvfp4`) across Ampere (`sm_80`), Ada (`sm_89`), Hopper (`sm_90`), and Blackwell (`sm_120`).
2. **Live `llama-server` (`>= b5420` / Qwen4 `qwen4exp`) flag & `/props` behavior:**
   - Confirm `--fit on --fit-ctx <floor> --fit-target <mib> --ctx-size 0 --kv-unified --parallel <N> --flash-attn on --cache-type-k q8_0 --cache-type-v q8_0` compatibility (including Qwen4 hybrid GDN/QSA layers).
   - Confirm exact `/props` response schema (`default_generation_settings.n_ctx` vs `n_ctx` vs `total_slots` under `--kv-unified`).

