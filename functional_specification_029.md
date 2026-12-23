# Functional Specification 029: Problem Definition & Behavioral Contract — Elimination of Hardcoded Boot, Warmup, Readiness & Switch Timers in Favor of Native `vLLM` / `llama.cpp` Lifecycle Ownership

**Document ID:** `functional_specification_029`  
**Status:** Pure Defect Description & Behavioral Requirements Specification (`DO NOT CODE YET` — Strictly Descriptive; Zero Implementation or Fix Instructions)  
**Target Repository:** `/Users/diesel/desktop/platodoom-cli`  
**Authoritative Glossary & Evaluation Taxonomy:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and `RULE[user_global]`.  
**Related Specifications:** [functional_specification_015.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_015.md) (Engine-Delegated LLM Serving Stack), [functional_specification_023.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_023.md) (Idle-Timeout Removal), [functional_specification_025.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_025.md) (Multimodal Vision & 8-Model Serving).

---

## 1. Non-Negotiable Mandate to Any Downstream Agent

> **STOP AND READ BEFORE PLANNING OR IMPLEMENTING:**
>
> 1. **Zero Band-Aid Monkey Patches:** Do **NOT** "fix" these `{errors}` by bumping hardcoded timer numbers (e.g., changing `300s` to `600s`, `900s`, or `1800s`), adding per-model or per-vision timeout exceptions, inventing new weight-multiplier timer heuristics, or introducing replacement wrapper timers under new names. Every single one of those approaches is explicitly unacceptable and automatically **`{insufficient}`**.
> 2. **Let `vLLM` and `llama.cpp` Handle Engine Lifecycle Natively:** Prior specifications ([functional_specification_015.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_015.md), [functional_specification_023.md](file:///Users/diesel/desktop/platodoom-cli/functional_specification_023.md)) were explicitly authored to rip out hand-rolled, hard-coded, brittle wrapper logic and rely on native capabilities already built into `vLLM` (`vllm serve`) and `llama.cpp` (`llama-server`). Both engines already handle startup coordination, model loading, kernel compilation, warmup, readiness reporting (`/health`), and immediate non-zero process exit on real crashes.
> 3. **Zero Justification for Hardcoded Boot, Warmup, or Switch Timers:** There is **no legitimate reason** for `platodoom-cli` to impose hardcoded wall-clock boot timers, warmup timers, readiness-chat timers, or model-switch timers on healthy, actively progressing `vLLM` or `llama.cpp` engines.
> 4. **Strictly Descriptive Document (`DO NOT CODE YET`):** This document strictly describes the empirically verified `{errors}`, why they recurred despite earlier cleanups, the mandatory architectural constraints, and the desired observable `{functionality}` and `{correct required outputs}`. It intentionally omits all implementation recipes, code syntax, or step-by-step fix instructions.

---

## 2. Executive Summary — Why These `{errors}` Recurred (Verbatim Findings)

Direct inspection of git history, live Colab session logs, and the active serving stack established the following three root facts (preserved verbatim):

1. **Your vLLM / llama.cpp cleanup (FS-015) didn't remove the wrapper's boot timer.** That cleanup ripped out all the custom memory/VRAM math, but kept our Python wrapper that launches `vllm serve` and `llama-server` and waits for them to come online. Inside that wait loop, the old hardcoded 5-minute boot timer was left in place.
2. **Today's timeout-removal pass (FS-023) only removed half of it.** Four hours ago, an agent went into [curation/colab_server.py](file:///Users/diesel/desktop/platodoom-cli/curation/colab_server.py#L4070-L4089) to kill the boot timeouts. There were **two** timers on back-to-back lines: a log-silence timer and a 5-minute total-boot timer. The agent disabled the silence timer, tested only for that, and left the 5-minute total-boot timer sitting right above it.
3. **Vision pushed boot past 5 minutes.** Turning Vision ON for `qwen3.8-27b` made startup take just over 5 minutes. `vLLM` wasn't frozen — the logs show it literally finished booting at `5:00`, and our leftover timer killed it and shut down the Colab GPU right at the finish line.

---

## 3. Empirically Verified Live Failure Evidence & Historical Lineage

### 3.1 Live Failure Trace — Healthy `vLLM` Killed at the Finish Line (`platodoom-chat-6232c084`)

Audited live session artifacts:
- [.platodoom/sessions/platodoom-chat-6232c084/colab_headless_session.log](file:///Users/diesel/desktop/platodoom-cli/.platodoom/sessions/platodoom-chat-6232c084/colab_headless_session.log)
- [.platodoom/sessions/platodoom-chat-6232c084/keepalive_daemon.log](file:///Users/diesel/desktop/platodoom-cli/.platodoom/sessions/platodoom-chat-6232c084/keepalive_daemon.log)

Observed chronological progression on a live **NVIDIA A100-SXM4-80GB** (`79.25 GiB` VRAM, `sm_80`) booting `qwen3.8-27b` (`Qwen/Qwen3.8-27B`, BF16, Vision ON with `limit_mm_per_prompt={'image': 8, 'video': 0}`):

| UTC Timestamp | Elapsed | Observed `vLLM` Engine Activity |
|---|---:|---|
| `00:27:36` | `0s` | `vllm serve` spawned on `127.0.0.1:8001` (`APIServer pid=4553`). |
| `00:28:11` | `35s` | `EngineCore pid=4758` initialized V1 LLM engine (`v0.33.0`, `max_seq_len=204800`). |
| `00:28:33` | `57s` | `fastsafetensors` loaded 18/18 shards (`16.55s`); model loading completed (`51.01 GiB` VRAM in `21.27s`). |
| `00:28:50`–`00:29:40` | `74s`–`124s` | `[backbone] torch.compile` ran and completed (`49.80s`). |
| `00:29:40`–`00:31:19` | `124s`–`223s` | Multimodal `[backbone] Initial profiling/warmup run` completed (`99.37s`, profiling with image item). |
| `00:31:56`–`00:32:00` | `260s`–`264s` | Graph capture #1 finished (`32s`, `0.74 GiB`); KV cache allocated (`15.11 GiB`, `240,716` tokens); Qwen GDN, Qwen VL vision rotary (`qwen_vl_triton_warmup.py`), and Mamba Triton kernels warmed up. |
| `00:32:36` | **`300s`** | Graph capture #2 finished (`34s`, `0.40 GiB`) and `gpu_worker.py:1066` logged the final startup memory summary (`Current kv cache memory in use is 15.11 GiB`) immediately prior to opening HTTP port `8001`. |
| **`00:32:36`–`00:32:37`** | **`300.0s`** | **Wrapper hit its hardcoded `300.0s` deadline**, raised `TimeoutError("Timed out waiting 300.0s for vllm health on 127.0.0.1:8001")`, terminated the healthy `vllm serve` process group, failed Cell 4, and executed `runtime.unassign()` — destroying a healthy A100-80GB Colab VM at the exact second startup finished. |

### 3.2 Empirical Proof That Native `vLLM` Already Fails Fast on Real Crashes (`platodoom-chat-3334c558`)

In an earlier live session the same day ([.platodoom/sessions/platodoom-chat-3334c558/keepalive_daemon.log](file:///Users/diesel/desktop/platodoom-cli/.platodoom/sessions/platodoom-chat-3334c558/keepalive_daemon.log)), when an actual CUDA runtime failure occurred (`RuntimeError: CUDA error: the provided PTX was compiled with an unsupported toolchain` / `cudaErrorUnsupportedPtxVersion` on a Blackwell `G4` runtime), `vLLM`'s own internal startup coordinator (`launch_core_engines` / `wait_for_engine_startup`) detected the failure natively, sent `SIGTERM` to `EngineCore`, and exited with non-zero code `1` immediately — without any dependency on a wall-clock boot timer.

### 3.3 Historical Lineage of Stacked Band-Aids & Incomplete Removals

| Commit | Date | What Happened | Why the Defect Persisted |
|---|---|---|---|
| `2612099` | `2026-11-22` | Initial `v1.0.0` release introduced `_wait_for_vllm_slot_health` with a hardcoded `300.0s` wall-clock deadline. | Originated as a hand-rolled safety cutoff in the initial wrapper. |
| `d3e3516` | `2026-12-08` | Qwen4 exceeded 5 minutes on cold boot. | Instead of removing the timer, a band-aid bumped Qwen4-only slots to `900.0s` and stacked a second `240.0s` log-silence stall timer on top, leaving every non-Qwen4 model stuck at `300.0s`. |
| `da09e95` | `2026-12-17` | FS-015 merged engine-delegated dual-engine serving (`vLLM` + `llama.cpp`). | Ripped out custom VRAM/KV math, but carried over `_wait_for_vllm_slot_health` verbatim (reusing it for `llama.cpp` as well), retained `300.0s` (standard `vLLM`) and `900.0s` (Qwen4 `vLLM`), and added a third arbitrary constant (`600.0s`) for `llama.cpp`. |
| `7799d42` | `2026-12-22 12:31` | FS-023 merged Sandcastle idle-timeout removal. | Opened the exact `vLLM` and `llama.cpp` spawn functions in [curation/colab_server.py](file:///Users/diesel/desktop/platodoom-cli/curation/colab_server.py), disabled only the log-silence stall timer, wrote a regression test checking only the stall timer, and left the `300.0s` / `900.0s` / `600.0s` total-boot deadline sitting on the immediately adjacent line untouched. |
| `903778a` | `2026-12-22 15:40` | FS-025 merged multimodal Vision across 8 models. | Enabled Vision ON for `qwen3.8-27b` (adding multimodal profiling, vision Triton warmup, and extra CUDA graph capture) and added extra hardcoded warmup/readiness timers without removing the surviving `300.0s` boot cutoff. |

---

## 4. Complete Catalog of Uncovered Timer & Wrapper `{errors}`

Every defect below has been empirically verified in the current repository state. Descriptions are strictly limited to what is broken, where the behavior lives, and why it violates `{correctness}` and `{functionality}`.

### Defect 1 — Hardcoded Wall-Clock Boot-Kill Timers on `vLLM` and `llama.cpp` Engine Startup
- **Taxonomy:** `{errors}` (fatal artificial timeout), `{correctness}`, `{functionality}`.
- **Affected Surfaces:**
  - Colab Cell 4 dual-engine supervisor core: [curation/colab_server.py](file:///Users/diesel/desktop/platodoom-cli/curation/colab_server.py#L3743-L3856), [L3962](file:///Users/diesel/desktop/platodoom-cli/curation/colab_server.py#L3962), [L4070-L4089](file:///Users/diesel/desktop/platodoom-cli/curation/colab_server.py#L4070-L4089), [L4164](file:///Users/diesel/desktop/platodoom-cli/curation/colab_server.py#L4164), [L4245-L4262](file:///Users/diesel/desktop/platodoom-cli/curation/colab_server.py#L4245-L4262).
  - Synchronized Colab notebook artifact: [notebooks/serve_sandcastle_vllm.ipynb](file:///Users/diesel/desktop/platodoom-cli/notebooks/serve_sandcastle_vllm.ipynb#L4728-L5244).
- **Observed Defective Behavior:**
  - The engine health-wait loop enforces an unconditional wall-clock deadline (`300.0s` for non-Qwen4 `vLLM` models, `900.0s` special-cased for Qwen4 `vLLM` models, `600.0s` for `llama.cpp` models).
  - Even when the child engine process is alive, has not exited, and is actively emitting startup milestones (`torch.compile`, multimodal profiling, Triton kernel warmup, CUDA graph capture, GGUF weight loading/offloading), crossing the hardcoded wall-clock threshold unconditionally raises `TimeoutError`, kills the child engine's process group, fails Cell 4, and triggers Colab `runtime.unassign()`.
  - The loop also retains optional hand-rolled log-mtime stall-timer plumbing (`stall_timeout_sec` / `PLATODOOM_BOOT_STALL_TIMEOUT_SEC`) that treats quiet compilation/load phases as hangs.
- **Architectural Violation:** Duplicates and actively conflicts with native `vLLM` and `llama.cpp` engine initialization. Both engines natively own startup progression, expose `/health` once ready, and terminate immediately with non-zero exit codes on actual crashes.

### Defect 2 — Hardcoded Post-Boot Warmup & Multimodal Vision-Probe Kill Timers in Cell 4
- **Taxonomy:** `{errors}`, `{correctness}`, `{functionality}`.
- **Affected Surfaces:**
  - Cell 4 post-boot warmup loop: [curation/colab_server.py](file:///Users/diesel/desktop/platodoom-cli/curation/colab_server.py#L7467-L7529) (and mirrored in [notebooks/serve_sandcastle_vllm.ipynb](file:///Users/diesel/desktop/platodoom-cli/notebooks/serve_sandcastle_vllm.ipynb)).
  - In-supervisor multimodal readiness probe invoked during model loading/switching: [curation/colab_server.py](file:///Users/diesel/desktop/platodoom-cli/curation/colab_server.py#L4649-L4686), [L6249-L6256](file:///Users/diesel/desktop/platodoom-cli/curation/colab_server.py#L6249-L6256).
- **Observed Defective Behavior:**
  - Immediately after the engine boots, Cell 4 executes synthetic text and Vision warmup HTTP requests governed by hardcoded `240.0s` (`vLLM`) and `360.0s` (`llama.cpp`) cutoffs. If a first-request JIT compilation, vision encoder initialization, or slow hybrid GPU+CPU-RAM `llama.cpp` prefill exceeds that arbitrary window, Cell 4 treats the timeout as fatal and invokes `_cell4_fatal_unassign`, destroying the Colab GPU runtime.
  - Inside `switch_model()`, the multimodal PNG readiness probe imposes an even tighter hardcoded `90.0s` cutoff (overridden to `600.0s` only for `llama.cpp` via the proxy layer, while remaining `90.0s` for `vLLM`), risking false startup/switch failures on cold vision-encoder warmup even though the engine is alive and healthy.

### Defect 3 — Hardcoded Cell 6 Readiness-Verification Chat Timers Destroying Healthy GPUs
- **Taxonomy:** `{errors}`, `{correctness}`, `{functionality}`.
- **Affected Surfaces:**
  - Cell 6 generator in [scripts/provision_colab_serving.py](file:///Users/diesel/desktop/platodoom-cli/scripts/provision_colab_serving.py#L2955-L3146) (specifically `chat_timeout = 300` for `llama.cpp`/hybrid vs. `180` for `vLLM` at [L3036](file:///Users/diesel/desktop/platodoom-cli/scripts/provision_colab_serving.py#L3036)) and mirrored in [notebooks/serve_sandcastle_vllm.ipynb](file:///Users/diesel/desktop/platodoom-cli/notebooks/serve_sandcastle_vllm.ipynb#L8839-L8920).
- **Observed Defective Behavior:**
  - After Cell 4 boots the engine and Cell 5 opens the tunnel, Cell 6 runs additional text and multimodal probe requests guarded by hardcoded `180s` (`vLLM`) / `300s` (`llama.cpp` / hybrid) cutoffs.
  - Any legitimate slow response (such as a large oversized GGUF hybrid CPU-RAM model or vision prefill over a newly initialized tunnel) trips this hardcoded timer, triggering `_c6_fail` and `runtime.unassign()`, killing a fully provisioned healthy Colab VM.

### Defect 4 — Hardcoded Client-Side Model-Switch & Stack-Load Timers (Including Hand-Rolled Weight-Multiplier Math)
- **Taxonomy:** `{errors}`, `{correctness}`, `{functionality}`.
- **Affected Surfaces:**
  - Local provisioning switch/stack callers: [scripts/provision_colab_serving.py](file:///Users/diesel/desktop/platodoom-cli/scripts/provision_colab_serving.py#L6885-L7040) (`timeout_sec: float = 360.0` on async `/v1/internal/switch-model` polling; `timeout_sec: float = 300.0` on synchronous `/v1/internal/load-stack`).
  - Interactive session switch/stack callers: [platodoom/session.py](file:///Users/diesel/desktop/platodoom-cli/platodoom/session.py#L3953-L4020), [L4076](file:///Users/diesel/desktop/platodoom-cli/platodoom/session.py#L4076), [L4190](file:///Users/diesel/desktop/platodoom-cli/platodoom/session.py#L4190), [L4606-L4607](file:///Users/diesel/desktop/platodoom-cli/platodoom/session.py#L4606-L4607), [L4845-L4930](file:///Users/diesel/desktop/platodoom-cli/platodoom/session.py#L4845-L4930).
- **Observed Defective Behavior:**
  - Local callers enforce hardcoded `300.0s` / `360.0s` deadlines AND compute a hand-rolled heuristic formula `max(switch_timeout_sec, 120.0 + estimated_weights_gb * 5.0)` to decide when a remote model switch or stack load must finish.
  - Even though the remote server exposes live transition state via `/v1/internal/switch-status` (`in_progress` / `succeeded` / `failed` with stage telemetry), the local client aborts and declares failure once its arbitrary local countdown expires—even when the remote Colab VM is actively downloading a large checkpoint, installing an engine runtime, or booting `vLLM` / `llama.cpp` cleanly.
  - The `120.0 + weights_gb * 5.0` formula directly violates FS-015's ban on hand-rolled serving heuristics and fails on real-world cold downloads, cross-engine switches (`vLLM` <-> `llama.cpp`), and Vision-ON boots.

### Defect 5 — Hardcoded In-Colab Proxy, Tunnel-Probe & Custom-Provision Timers
- **Taxonomy:** `{errors}`, `{correctness}`, `{functionality}`.
- **Affected Surfaces:**
  - In-Colab Port-8000-to-engine HTTP proxy helpers: [curation/colab_server.py](file:///Users/diesel/desktop/platodoom-cli/curation/colab_server.py#L4848-L4865), [L4976-L5001](file:///Users/diesel/desktop/platodoom-cli/curation/colab_server.py#L4976-L5001), [L5251-L5268](file:///Users/diesel/desktop/platodoom-cli/curation/colab_server.py#L5251-L5268) (hardcoded `300.0s` for `vLLM` and `600.0s` for `llama.cpp`).
  - Headless Colab tunnel-discovery inference probe: [scripts/provision_colab_serving.py](file:///Users/diesel/desktop/platodoom-cli/scripts/provision_colab_serving.py#L5613-L5725) (`inference_timeout_sec=15.0`, internally floor-bumped to `60.0s` only for hybrid models in [curation/api_client.py](file:///Users/diesel/desktop/platodoom-cli/curation/api_client.py#L1943-L1950)).
  - Custom provisioning subprocess runner (`SANDCASTLE_COLAB_PROVISION_CMD`): [scripts/provision_colab_serving.py](file:///Users/diesel/desktop/platodoom-cli/scripts/provision_colab_serving.py#L7779) (hardcoded `timeout=300`).
- **Observed Defective Behavior:**
  - The local proxy between Port 8000 and `127.0.0.1:8001` cuts off in-flight inference requests at `300.0s` (`vLLM`) or `600.0s` (`llama.cpp`), contradicting FS-015's throughput realism boundary for oversized hybrid GPU+CPU-RAM `llama.cpp` models and long-context/deep-reasoning turns while the underlying engine is actively processing.
  - Headless tunnel discovery can falsely treat a live tunnel as not online if a first inference probe takes longer than `15.0s` (`60.0s` hybrid), even though the engine is alive and actively responding.
  - Custom provisioning commands fail at a hardcoded `300s` even though the standard daemon follower loop in the same file ([scripts/provision_colab_serving.py](file:///Users/diesel/desktop/platodoom-cli/scripts/provision_colab_serving.py#L4812-L4813)) already operates with **zero** hardcoded wall-clock cutoff.

### Defect 6 — Incomplete Verification Guardrails Allowing Timer Regressions to Pass Silently
- **Taxonomy:** `{correctness}`, `{insufficient}` test coverage.
- **Affected Surfaces:**
  - [tests/test_fs023_standalone_afk_rsi_filter_warm_borrow.py](file:///Users/diesel/desktop/platodoom-cli/tests/test_fs023_standalone_afk_rsi_filter_warm_borrow.py#L510-L516).
  - [tests/test_qwen4_catalog_and_colab_serving.py](file:///Users/diesel/desktop/platodoom-cli/tests/test_qwen4_catalog_and_colab_serving.py#L1065-L1140).
- **Observed Defective Behavior:**
  - Existing regression coverage verified only that the log-silence stall timer defaulted to `None`, while completely missing the hardcoded `300.0s` / `600.0s` / `900.0s` total-boot deadlines, Cell 4 warmup timers, Cell 6 chat timers, and client-side switch/stack deadlines — allowing these `{errors}` to ship undetected into production.

---

## 5. Desired Observable `{functionality}` & Operational Constraints

When these `{errors}` are resolved cleanly at their architectural root cause (without band-aids or monkey patches), the system MUST exhibit the following observable behaviors:

1. **Zero Hardcoded Boot, Warmup, Readiness, or Switch Wall-Clock Kill Timers:**
   - Neither `vLLM` nor `llama.cpp` cold boots, Vision-ON boots, weight downloads, kernel compilations, post-boot readiness checks, nor in-place model/stack switches are ever killed by an arbitrary wall-clock countdown while the underlying engine or transition job is alive and progressing.
   - No per-model special-case timer overrides (such as Qwen4 vs. non-Qwen4), no per-engine boot timer tiers (`300s` vs. `600s` vs. `900s`), and no hand-rolled weight-times-seconds formulas (`120 + weights_gb * 5.0`) exist anywhere in the serving lifecycle.
2. **Native Engine-Driven Readiness & Immediate Crash Fail-Fast:**
   - Startup readiness is determined strictly by the real `vLLM` or `llama.cpp` engine reporting ready via its native `/health` surface (and native model metadata endpoints).
   - Real engine startup failures (OOM, unsupported CUDA/PTX toolchain, missing artifacts, invalid arguments, engine core crash) fail fast immediately upon child process exit, surfacing the engine's verbatim root-cause diagnostic and releasing the Colab runtime promptly (`<= 10 s` from process exit to fatal reporting; `<= 15 s` to Colab runtime unassignment).
3. **Observable Progress & Explicit Operator Cancellation:**
   - During long cold boots, downloads, kernel compilations, or model switches, live progress from the engine / transition status remains visible to the operator.
   - Explicit operator cancellation (`Ctrl-C`, `Esc`, `SIGTERM`, `/shutdown`) still terminates cleanly with zero zombie processes and without disturbing borrowed interactive warm GPU sessions.
4. **Consistency Across Outer and Inner Lifecycle Layers:**
   - The in-Colab engine boot, post-boot verification, in-Colab proxy forwarding, and local `/model` switch / stack-load polling obey the exact same zero-arbitrary-cutoff discipline already established in the outer Mac-side daemon follower loop.
   - Short bounded timeouts remain appropriate **only** for genuinely point-in-time liveness/socket-connect checks (e.g., probing whether a port accepts a TCP connection or checking an already-online `/health` endpoint for warm-GPU discovery in `< 1 s`) — never as total-duration kill clocks on engine startup, warmup, model switching, or active inference generation.

---

## 6. Operational & Performance Budgets

| Budget Dimension | Mandatory Constraint | Rationale |
|---|---|---|
| **Hardcoded Boot / Warmup / Switch Kill Timers** | **`0`** hardcoded wall-clock boot deadlines (`300s`/`600s`/`900s`), **`0`** hardcoded warmup/Cell-6 fatal kill clocks, **`0`** hand-rolled `weights_gb * k` switch-duration formulas. | Eliminates premature kills of healthy engines and removes all stacked band-aids at the source. |
| **Native Engine Crash Fail-Fast Latency** | **`<= 10.0 s`** from `vllm serve` or `llama-server` non-zero process exit to surfacing the verbatim engine root cause and aborting boot/switch. | Preserves strict fail-fast guarantees without relying on blind wall-clock clocks. |
| **Colab Runtime Unassignment on Real Fatal Failure** | **`<= 15.0 s`** after genuine engine crash, unrecoverable hardware/disk shortfall, or explicit owner `/shutdown` (and **`0`** unassign calls triggered by artificial boot/warmup timeouts on healthy progressing engines). | Protects Colab Compute Units on true failures while never destroying a healthy booting A100/H100/G4 VM. |
| **Warm-GPU Discovery Latency** | **`<= 1.0 s`** to discover and attach to an already-online warm endpoint (preserving fast point-in-time `/health` probe responsiveness). | Keeps warm-attach UX instant without confusing discovery probes with engine boot/inference timers. |
| **Long Cold-Boot & Vision-ON Survival** | Any legitimate cold boot (including `qwen3.8-27b` Vision ON exceeding `300s`, Qwen4 PLE/FP8 boots, or oversized hybrid `llama.cpp` GGUF loads) completes cleanly with **`0` synthetic timeout kills** regardless of whether boot takes `4 min`, `6 min`, or `12 min`. | Real startup duration is governed by hardware physics (`torch.compile`, Triton warmup, CUDA graph capture, weight I/O), not arbitrary constants. |
| **Artifact & Runtime Synchronization** | Single-source supervisor module, synchronized Colab serving notebook, and packaged runtime bundle remain `100%` consistent with zero drifted copies. | Prevents stale notebook/bundle copies from re-introducing removed timers. |

---

## 7. Edge Cases & Failure Modes

1. **Legitimate Boot Exceeding Previous `300s` / `600s` / `900s` Thresholds (e.g., Vision ON, Cold Compile Cache, Large GGUF Offload):**
   - Engine remains alive, emits progress milestones, completes startup natively, reports HTTP `200 OK` on `/health`, and becomes ready for traffic with `0` timeout aborts and `0` Colab unassignments.
2. **Real Engine Crash During Startup (e.g., CUDA/PTX Mismatch, OOM, Corrupt Checkpoint, Bad CLI Flag):**
   - Child `vllm serve` or `llama-server` process exits non-zero; supervisor detects process exit immediately (never waiting indefinitely), extracts verbatim engine root-cause diagnostics, fails fast, and executes Colab runtime unassignment cleanly.
3. **Long Quiet Compilation or Weight-Loading Phase With Zero Log Output:**
   - Prolonged silence while the child process is still alive (e.g., CUDA kernel JIT compilation, `torch.compile`, or large shard loading) MUST NOT trigger a false stall-timeout kill.
4. **In-Place Model Switch or Cross-Engine Hot-Swap Taking Longer Than 5–6 Minutes (Download + Venv/Binary Setup + Vision Boot):**
   - Local client observes remote switch-status progression without expiring on an arbitrary local countdown; if the remote switch genuinely fails, the server transitions switch status to `failed` with exact diagnostics and the client surfaces that failure immediately.
5. **Remote Colab VM Disconnects or Process Dies Mid-Switch:**
   - Loss of the remote Colab runtime/tunnel or non-zero failure state from the remote server is detected via observable liveness/error signals (daemon exit, unreachable dead endpoint, or `failed` switch status) rather than hanging forever or relying on an arbitrary boot timer.
6. **Slow Hybrid GPU + CPU-RAM `llama.cpp` Inference or Cold Vision First-Token Warmup:**
   - Active generation and multimodal readiness verification are not cut off mid-flight by arbitrary proxy or Cell 4 / Cell 6 chat timers while the underlying engine is alive and computing; explicit client disconnect (`Esc` / `Ctrl-C`) still aborts generation immediately on the engine.
7. **Explicit Operator Cancellation Mid-Boot or Mid-Switch:**
   - Pressing `Ctrl-C` / terminating the session aborts cleanly, terminates owned child process groups with `0` zombies, and respects warm-GPU borrow lease rules.

---

## 8. Objectively Measurable `{correct required outputs}` & `{sufficient}` Verification Criteria

Under [LANGUAGE.md](file:///Users/diesel/desktop/platodoom-cli/LANGUAGE.md), any future resolution of this specification is **`{sufficient}`** if and only if ALL of the following observable `{correct required outputs}` are empirically verified:

1. **Complete Removal of Arbitrary Boot, Warmup, Readiness & Switch Timers (`{correctness}`):**
   - Static audit across the serving supervisor, synchronized Colab serving notebook, provisioning pipeline, interactive session layer, and runtime bundle confirms `0` hardcoded wall-clock boot cutoffs (`300s` / `600s` / `900s`), `0` per-model boot timer special cases, `0` Cell 4/Cell 6 fatal warmup/chat kill timers on healthy engines, `0` hand-rolled `weights_gb * k` switch-duration formulas, and `0` proxy timers cutting off active engine generation.
2. **Real Long-Boot & Native Crash-Detection Behavioral Verification (`{correctness}` & `{functionality}`):**
   - Against a real spawned subprocess simulating a slow startup exceeding the former cutoff thresholds, waiting on native `/health` completes with `0` timeout `{errors}` and `0` premature process kills.
   - Against a real spawned subprocess that crashes with a non-zero exit code during startup, failure is detected and surfaced with verbatim stderr/log diagnostics within `<= 10.0 s` and triggers clean process-group cleanup.
   - Against a real slow in-place model switch, local polling tracks live server switch state to completion without expiring on a hardcoded local countdown, while a real remote switch failure fails fast immediately with the remote diagnostic.
3. **Live Google Colab GPU End-to-End Verification (`{functionality}`):**
   - Booting `qwen3.8-27b` with **Vision ON** on a live Google Colab GPU (the exact workload that triggered today's `platodoom-chat-6232c084` failure at `300.0s`) completes cold boot, passes readiness verification, and serves a real multimodal image turn cleanly with `0` timeout `{errors}` and `0` premature `runtime.unassign()` calls — even when cold boot exceeds `5` minutes.
   - Booting a `llama.cpp` GGUF model (including hybrid GPU+CPU-RAM offload) completes cleanly with `0` hardcoded boot/warmup/proxy timeout kills.
   - Existing serving, session, warm-attach, and vision test suites pass with zero regressions, plus new regression tests explicitly guarding against re-introduction of hardcoded boot, warmup, readiness, and switch timers.

### Explicit `{insufficient}` Disqualifiers
Any future delivery exhibiting ANY of the following is automatically **`{insufficient}`**:
- Raises or adjusts hardcoded boot/warmup/switch timer constants (e.g., `300s -> 900s` or `1800s`) instead of removing the hardcoded wall-clock kill mechanism and delegating natively to `vLLM` / `llama.cpp`.
- Removes only one timer layer (as occurred in FS-023) while leaving sibling boot, warmup, Cell 6 readiness, proxy, or switch timers armed.
- Introduces a new hand-rolled heuristic timer, weight-multiplier formula, or log-silence watchdog under a different name.
- Relies solely on mocked unit tests without live verification of a >5-minute Vision-ON cold boot and real crash fail-fast behavior.
- Breaks fast fail-fast detection (`<= 10 s`) when `vllm serve` or `llama-server` actually crashes with a non-zero exit code.
