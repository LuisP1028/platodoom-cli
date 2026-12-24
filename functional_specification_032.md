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
