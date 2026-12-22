# Implementation Blueprint (Auto-Bridged Stage 2 for Run `20261222T214845-003-wz0q`)

## FS-024 Governance, Scope Boundaries & Acceptance Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` evaluation definitions (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`). Fix root causes cleanly; reject band-aids, silent fallbacks, false-positive status messages, or mock-only verification.
- **EXPLICIT ISSUE #6 DEFERRAL:** **Issue #6 (Multimodal Vision)** is **OUT OF SCOPE** for this run because `functional_specification_025.md` supersedes and refines Issue #6 on the very next sequential run. Focus 100% of effort on **Issues #1, #2, #3, #4, #5, #7, #8, and #9**.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all FS-024 fixes strictly inside `/Users/diesel/desktop/platodoom-cli` (`platodoom/repl.py`, `session.py`, `cli.py`, `leases.py`, `catalog.py`, `config.py`, `bundle.py`, `bin/platodoom.mjs`, `scripts/omp_qwen_adapter.py`, `scripts/provision_colab_serving.py`, `curation/colab_server.py`, `.gitignore`, `package.json`, `README.md`, and tests). Every new or modified runtime file MUST remain synced across `RUNTIME_BUNDLE_MANIFEST` (`platodoom/bundle.py` & `bin/platodoom.mjs`) and pass `tests/test_fs015_local_control_plane.py`.
- **Mandatory In-Scope Requirements (Issues #1–#5 & #7–#9):**
  1. **Issue #1 (`Esc` Interrupt Context Continuity):** Pressing `Esc` halts generation promptly (`<= 500 ms`) while preserving conversational continuity on the next turn (including Turn 1 interrupted during CoT, mid-text-stream, mid-tool-call with protocol-valid OpenAI/Jinja tool-call closure, and repeated consecutive `Esc` interrupts) without auto-re-executing aborted tools or corrupting history.
  2. **Issue #2 (Bare-Launch Warm-Model Adoption, Single Notice & Authoritative GPU Tier):** Bare `platodoom` (no `-m`) adopts the active warm GPU's resident model in `< 1.0 s` with `0` evictions; explicit `-m` honors override while respecting active leases; `[platodoom] Warm-attached...` prints **at most once**; welcome banner, warm-attach notice, `/status`, and REPL prompt display the **exact same** VRAM-derived physical GPU tier (`A100-80GB` vs `A100-40GB High-RAM` — never contradictory labels).
  3. **Issue #3 (`Alt/Option+Arrows` Cursor Navigation & ANSI-Aware Line Editing):** `Option/Alt+Left` and `Option/Alt+Right` jump cleanly by word boundary (`< 100 ms`) on macOS terminals with `0` echoed raw escape bytes, accurate ANSI-aware column math, multi-byte UTF-8 safety, bracketed-paste safety, and clean non-TTY fallback.
  4. **Issue #4 (`Ctrl+O` CoT Expand/Collapse Toggle):** `Ctrl+O` toggles reasoning collapsed/expanded (`< 100 ms`) both during streaming and at the prompt without cancelling generation, losing prompt text, breaking `Esc` or `[y/a/n]` approvals, or dropping a single CoT byte from session transcripts/memory; terminal attributes are unconditionally restored on exit/signal.
  5. **Issue #5 (`/clear` Terminal Viewport Reset):** Saves non-empty prior conversation (no empty stubs), wipes terminal viewport and draws a clean fresh-chat header + prompt (`< 200 ms`), keeps warm GPU/model attached (`0` reprovisioning), and emits no raw terminal control sequences in non-TTY / `--json` modes.
  6. **Issue #7 (Single Truthful `vLLM`/`llama.cpp` Eligibility Authority — Zero Legacy VRAM Rejections):** Unify `/model`, session switching, and Colab provisioning on one truthful eligibility authority so single-model `llama.cpp` hybrid GPU+CPU offload paths (`qwen-122b-moe` on `A100-40GB`, `qwen3.8-27b` / `qwen-27b` / `qwen-35b-moe` on `T4`) NEVER hit local `Insufficient GPU 1 memory` rejections; unpinned `/model` switches must not falsely lock to a prior smaller GPU tier; `/model` must never print false-positive `[hot_swap]` success for a doomed configuration (and must immediately reject genuinely incompatible explicitly pinned `--gpu`/`/gpu` pairs).
  7. **Issue #8 (10-Item Arrow-Scrollable `/resume` Picker):** Interactive TTY `/resume` and `platodoom --resume` display strictly `<= 10` rows at a time, scroll smoothly across `100+` sessions with `Up`/`Down` arrows (`< 50 ms`/keypress) with active highlight and position indicator, resume on `Enter`, cancel cleanly on `Esc`/`q`/`Ctrl+C` restoring TTY state, and preserve parameterized (`/resume <slug|title|latest>`) & non-TTY/`--json` paths.
  8. **Issue #9 (Public GitHub Repository Root Cleanup & Hygiene):** Untrack/remove historical `wayfinder/`, `handoff/`, stale `assets/<run_id>/`, and scattered root `functional_specification_*.md` files from git tracking, harden `.gitignore` so `wayfinder/`, `handoff/`, `.sandcastle/`, `logs/`, and scratch files stay untracked, keep `README.md` accurate, and verify `npm pack --dry-run` + all automated tests pass. **IMPORTANT:** Do NOT delete or move `styles/` or `channels/` in a way that collides with uncommitted local film edits on `main` or breaks `platodoom films` — keep `styles/` and `channels/` runtime paths intact and `100%` working.
- **Runtime Verification Hygiene:** Verify interactive TTY behaviors (Issues #1, #3, #4, #5, #8) via real pseudo-terminal (`pty`) tests and Issues #2 & #7 via isolated temp homes + live loopback OpenAI-compatible `/v1` server (never synthetic unit mocks alone). Never mutate live `~/.platodoom/sessions/`, live `~/.rsi/`, or `/Users/diesel/desktop/mycastle`. Leave zero background processes open.
- **Strict Out-of-Scope Protection:** Zero edits to `platodoom/films*.py`, `platodoom/channels.py`, `platodoom/channel_writers.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `channels/`, `styles/`, `web/`, `server/`, `notebooks/MiniMax_H3_*.ipynb`, `/Users/diesel/desktop/mycastle`, `~/.rsi/`, existing `.sandcastle/scan-plan-implement-fs003..023.mts`, or stock `.sandcastle/*.md` files.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_024.md`
- Refined Specification & Codebase Map: `wayfinder/20261222T214845-003-wz0q/refined-specification.md`, `wayfinder/20261222T214845-003-wz0q/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261222T214845-003-wz0q/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Dataflow, Module Specifications & Execution DAG — FS-024

**Run ID:** `20261222T214845-003-wz0q`  
**Owner:** `architecture-planner` (Sole Active Stage 2 Planner)  
**Target Implementer:** `architecture-implementer` (Sole Active Stage 3 Implementer — Single Worktree, Zero Merge Collisions)  
**Authoritative Vocabulary:** [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261222T214845-003-wz0q/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)  
**Governing Standards:** `functional_specification_024.md`, `wayfinder/20261222T214845-003-wz0q/refined-specification.md`, `wayfinder/20261222T214845-003-wz0q/codebase-map.md`, `RULE[user_global]`

---

## 1. Scope Boundaries, Governance & Core Architectural Invariants

### 1.1 Active Scope vs. Explicit Exclusions
- **In Scope (8 Issues):** **Issues #1, #2, #3, #4, #5, #7, #8, and #9** of `functional_specification_024.md`.
- **Explicitly Deferred (OUT OF SCOPE):** **Issue #6 (System-Wide Multimodal Vision)** is superseded by `functional_specification_025.md` on the next sequential run. Do **not** implement Issue #6 vision prompts, image input channels, or `mmproj` download logic in this run.
- **Strictly Protected Out-of-Scope Files (ZERO EDITS):**
  - `platodoom/films*.py`, `platodoom/channels.py`, `platodoom/channel_writers.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`
  - `channels/`, `styles/` (runtime paths MUST remain intact and 100% functional for `platodoom films`, `package.json`, `RUNTIME_BUNDLE_MANIFEST`, and `tests/test_fs010_writers_and_notebooks.py`)
  - `web/`, `server/`, `notebooks/MiniMax_H3_*.ipynb`
  - `/Users/diesel/desktop/mycastle`, `~/.rsi/`, live `~/.platodoom/sessions/`
  - Existing `.sandcastle/scan-plan-implement-fs003..023.mts` and stock `.sandcastle/*.md` files

### 1.2 Non-Negotiable System Invariants (`RULE[user_global]` & `LANGUAGE.md`)
1. **Single Source of Truth (Zero Split-Brain):**
   - **Physical GPU Tier:** One canonical reconciliation function (`platodoom.catalog.reconcile_physical_gpu_tier`) and one canonical display formatter (`platodoom.catalog.format_gpu_tier_label`) drive the welcome banner, warm-attach notice, `/status`, and REPL prompt. Generic Colab `"A100"` never overwrites measured `~79.25 GiB` `"A100-80GB"`.
   - **Dual-Engine Eligibility:** `platodoom.catalog.select_engine_and_artifact` is the sole eligibility authority for all single-model (`x_active == 1`) checks across `/model`, `verify_vram_compatibility`, `verify_stack_vram_compatibility`, `resolve_multi_model_agent_allocation`, `resolve_hardware_stack`, `curation/api_client.py`, and `scripts/provision_colab_serving.py`. Zero custom KV-cache or layer-split math is introduced (`test_fs015_local_control_plane.py` Zero-Math contract preserved).
2. **Hermetic Bundle Parity:** Every new runtime Python file added under `platodoom/` (`platodoom/terminal_ui.py`) MUST be added in exact identical order to BOTH `platodoom/bundle.py::RUNTIME_BUNDLE_MANIFEST` and `bin/platodoom.mjs::RUNTIME_BUNDLE_MANIFEST` (93 -> 94 entries), with `tests/test_fs015_local_control_plane.py:129` updated from `93` to `94`.
3. **Zero New Third-Party Dependencies:** All POSIX terminal UI widgets (`platodoom/terminal_ui.py` — Issues #3, #4, #8) use strictly Python 3.10+ standard library (`os`, `sys`, `re`, `select`, `shutil`, `termios`, `tty`, `threading`, `unicodedata`, `dataclasses`, `typing`) to remain completely immune to macOS Apple `libedit` quirks with zero `requirements.txt` bloat.
4. **Fail-Fast Truthfulness & Unconditional Terminal Cleanup:**
   - Never report `[hot_swap]` when no live endpoint switch occurred; fail fast on incompatible explicitly pinned `--gpu`/`/gpu` pairs.
   - Every POSIX raw/cbreak terminal mode MUST restore exact `orig_termios`, cursor visibility (`\033[?25h`), and bracketed paste disable (`\033[?2004l`) inside `finally` across normal exit, `Esc`, `Ctrl+C`, `EOF`, `SIGTERM`/`SIGHUP`, and unexpected exceptions.
   - All TTY-specific escape sequences and raw key reads MUST stay strictly gated behind interactive TTY detection so piped/scripted/`--json`/injected `input_fn` paths remain 100% clean and deterministic.
5. **Downstream RSI & Harness Contract Preservation:**
   - Collapsing CoT via `Ctrl+O` (Issue #4) is strictly display-layer; 100% verbatim CoT remains persisted in `omp/*.jsonl`, `transcript.jsonl`, and `session.messages` for `platodoom/rsi/extract.py` and `platodoom/rsi/filter.py`.
   - Interrupted turns (Issue #1) write protocol-valid `omp/*.jsonl` entries satisfying `omp`'s verified `hT` (`parentId` tree chain + `model: "<synthetic>"`), `SDe` (guaranteed non-empty `text` block so aborted reasoning turns are never dropped), `Hmt` (survives `stripThinkingHistory`), and `prepareResume` (`stopReason: "stop"` so aborted prompts never auto-re-execute).

---

## 2. System Architecture & End-to-End Runtime Dataflow

### 2.1 High-Level Component Architecture

```mermaid
flowchart TD
    subgraph Entry["CLI & Launch Layer"]
        MJS["bin/platodoom.mjs\n(94-entry RUNTIME_BUNDLE_MANIFEST)"]
        CLI["platodoom/cli.py\n(single warm-attach pass, --resume picker)"]
    end

    subgraph TUI["Interactive Terminal UI Layer"]
        TUI_MOD["platodoom/terminal_ui.py (NEW, pure stdlib)\n• RawTerminalGuard & read_key_event (UTF-8 + Alt/Option + Paste)\n• InteractiveLineEditor (ANSI-aware wrap, word nav, Ctrl+O)\n• CoTDisplayController (stream + idle toggle, verbatim buffer)\n• run_interactive_resume_picker (<=10 rows, arrow scroll)"]
        REPL["platodoom/repl.py\n• _InteractiveEscWatcher (+ Ctrl+O callback)\n• /clear viewport wipe & banner redraw\n• /resume & prompt wiring\n• Unified physical GPU tier labels"]
    end

    subgraph ControlPlane["Session & Hardware SSOT Layer"]
        SESS["platodoom/session.py (PlatoSession)\n• Bare-startup active warm-model adoption\n• Single deduplicated warm-attach notice\n• Unpinned vs pinned /gpu & truthful /model transition_mode\n• Interrupted-turn fallback & transcript reconstruction"]
        CAT["platodoom/catalog.py (SSOT)\n• reconcile_physical_gpu_tier & format_gpu_tier_label\n• select_engine_and_artifact (sole solo authority)\n• Unified resolve_multi_model_agent_allocation / stack checks\n• _compute_supported_hardware_tiers(..., gguf_artifacts)"]
        BUNDLE["platodoom/bundle.py\n(94-entry RUNTIME_BUNDLE_MANIFEST)"]
    end

    subgraph Runtime["Agent Harness & Colab Provisioning Layer"]
        OMP["scripts/omp_qwen_adapter.py\n• Context-preserving _sanitize_omp_session_jsonl_after_cancel\n• parentId chaining + toolCall closure + CoT text excerpt"]
        PROV["scripts/provision_colab_serving.py\n• Reconciled VRAM hardware info\n• Deterministic multi-warm-GPU ranking\n• Unpinned gpu_override & dual-engine routing"]
        API["curation/api_client.py\n• route_gpu_for_model_count (+ engine_preference)\n• model_mismatch telemetry preservation"]
        SRV["curation/colab_server.py\n• BatchedQwen35ServingEngine physical tier reconciliation"]
    end

    MJS --> CLI
    CLI --> SESS
    CLI --> TUI_MOD
    CLI --> REPL
    REPL --> TUI_MOD
    REPL --> SESS
    SESS --> CAT
    SESS --> OMP
    SESS --> PROV
    PROV --> API
    PROV --> CAT
    API --> CAT
    PROV -.HTTP /v1 & /health.-> SRV
    BUNDLE -.parity.-> MJS
```

---

### 2.2 End-to-End Dataflows by Issue

#### Issue #1 — Conversation Context Continuity After `Esc` Interruption

**Empirically Verified `omp` (`@oh-my-pi/pi-coding-agent/dist/cli.js`) Ground Truth:**
Direct inspection of the installed local `omp` runtime reveals four exact mechanical constraints that govern `--continue` session loading:
1. **`hT` Tree Reconstruction (`cli.js @ 4145142`):** `omp` walks backward from the leaf entry following `entry.parentId -> entriesById.get(entry.parentId)`. Any synthesized entry with a broken `parentId` severs all earlier conversation history; any synthetic `assistant` entry omitting `"model": "<synthetic>"` causes `hT` to overwrite `p.default` with `"undefined/undefined"`.
2. **`SDe(e)` Empty-Aborted Drop (`cli.js @ 776780` & `@ 785970`):** `omp` explicitly drops any assistant message where `stopReason in ("length", "error", "aborted")` AND `content` lacks a `text` or `toolCall` block. Thus, an interrupted CoT-only assistant message (containing only `thinking` blocks) is silently discarded!
3. **`Hmt` Thinking-History Stripping (`cli.js @ 3165727`):** OpenAI-compatible completions strip prior-turn `thinking` blocks (`stripThinkingHistory: true` / Qwen Jinja chat templates). Therefore, for Turn `N+1` to know what the model reasoned before `Esc` mid-CoT, the interrupted assistant entry MUST carry a bounded summary/excerpt inside a `{"type": "text", ...}` block **in addition to** preserving the full verbatim `{"type": "thinking", ...}` block for RSI extractors.
4. **`prepareResume` / `Hri` / `E0d` (`cli.js @ 13413883` & `@ 13454663`):** Leaving a trailing unanswered `user` message or a `stopReason: "aborted"` tail with unclosed tool calls triggers retry/aborted-tail handling. Closing the interrupted turn with `stopReason: "stop"` after closing any dangling `toolCall` IDs guarantees Turn `N+1` neither drops Turn `N` nor auto-re-executes aborted tools/prompts.

**Target End-to-End Dataflow:**
```mermaid
sequenceDiagram
    participant User
    participant REPL as platodoom/repl.py
    participant Sess as platodoom/session.py
    participant OmpAdp as scripts/omp_qwen_adapter.py
    participant Disk as <session>/omp/*.jsonl + transcript.jsonl

    User->>REPL: Turn 1 prompt (e.g. Flipper Zero RFID)
    REPL->>Sess: run_turn(prompt, cancel_event)
    Sess->>OmpAdp: OmpRpcSession / run_omp_turn
    Note over OmpAdp: Streams CoT / partial text / toolCall
    User->>REPL: Presses Esc (0x1B)
    REPL->>OmpAdp: cancel_event.set() (cancel_reason="esc")
    OmpAdp->>OmpAdp: 1. Abort RPC + terminate process tree (<= 500 ms)
    OmpAdp->>OmpAdp: 2. Compute partial_text & joined_reasoning BEFORE sanitize
    OmpAdp->>Disk: 3. _sanitize_omp_session_jsonl_after_cancel(prune_aborted_turn=False)
    Note over Disk: Preserves user entry (synthesizes if killed pre-flush),<br/>closes dangling toolCalls with cancelled toolResult,<br/>writes/updates closing assistant entry:<br/>• parentId chained to leaf<br/>• model="<synthetic>", stopReason="stop"<br/>• verbatim thinking block + non-empty text block<br/>  (partial_text OR bounded head+tail reasoning excerpt)
    OmpAdp-->>Sess: {cancelled: True, partial_text, reasoning, reasoning_steps}
    Sess->>Disk: Persist messages.json + transcript.jsonl (turn_cancelled)
    REPL-->>User: [platodoom] Response interrupted (Esc).
    User->>REPL: Turn 2 follow-up ("What if I walk up to the door?")
    Sess->>OmpAdp: --continue loads sanitized .jsonl (or fallback retains interrupted turn)
    OmpAdp-->>User: Contextual answer referencing Flipper Zero / RFID door
```

---

#### Issue #2 — Warm-GPU Active-Model Adoption, Single Notice & Authoritative Physical GPU Tier

**Target End-to-End Dataflow:**
1. **Bare Startup (`platodoom`, no `-m` -> `model_explicit=False`):**
   - `PlatoSession.__init__` calls `self.try_attach_warm_endpoint(target_model=None, allow_inplace_switch=False, probe_timeout_sec=0.65)`.
   - Inside `try_attach_warm_endpoint`, `is_active_alias = (eff_model.lower() in ("active", "selected")) or (not self._model_explicit and target_model is None)` — **no longer restricted to `self._no_colab`**.
   - `discover_warm_colab_endpoints` runs concurrent probes across registries (`bounded_timeout=0.65s`, deterministic ranking by `_priority_key = (source_rank, -heartbeat_epoch, order_idx)` with immediate early-exit only when rank-0 candidate succeeds, otherwise waiting for bounded parallel futures and picking lowest `_priority_key`).
   - On `exact_model_loaded`:
     - Prefer live served model identity from `_extract_live_probe_model_metadata(probe, "active")` / `probe["models"][0]` over stale disk `cand["active_model"]`.
     - Preserve multi-model `self.resident_models` without evicting co-resident models.
     - Reconcile physical GPU tier via `reconcile_physical_gpu_tier(raw_tier, vram_total_gib=..., compute_capability=..., accelerator_name=...)`. If `raw_tier == "A100"` and `vram_total_gib` is absent on disk, perform a single fast `/health` probe (`<= 0.65s`) so `79.25 GiB` is truthfully classified as `"A100-80GB"` before notice emission.
     - Update `self.active_model`, `self.model_profile`, `self.hf_repo_id`, `self.protocol_profile`, refresh system prompt, acquire borrower lease, save state, and emit **exactly one** `[platodoom] Warm-attached as ... (gpu: <format_gpu_tier_label>)` notice.
   - `cli.py:1094` and `repl.py:2017` check `session.endpoint_url is None` AND `not session._startup_warm_probe_exhausted` so bare startup never re-probes or double-emits notices.
2. **Explicit Override (`platodoom -m <alias>` -> `model_explicit=True`):**
   - `is_active_alias = False`: searches strictly for `<alias>`.
   - On `compatible_warm_switch` (unleased GPU or `--force-switch`): `_adopt_warm_endpoint_record(..., emit_notice=False)` runs first; `switch_model` completes and ingests reconciled physical tier telemetry; ONLY THEN is the single `[platodoom] Warm-attached ...` notice emitted with the final settled `(active_model, gpu_display_label)` (zero premature notice, zero notice on rollback).
   - Actively leased GPUs serving another model remain strictly untouched.
3. **Single Deduplicated Notice Delivery & Uniform Physical GPU Label:**
   - `_emit_lifecycle_notice` deduplicates buffered notices, tracks `_emitted_warm_attach_key = (endpoint_url, gpu_role, active_model, gpu_tier)`, and avoids double delivery when `_defer_lifecycle_stderr=False`.
   - Welcome banner (`render_compact_top_left_welcome`), warm-attach notice (`_adopt_warm_endpoint_record`), `/status` (`handle_slash_command("/status")`), and REPL prompt (`format_repl_prompt`) ALL invoke `format_gpu_tier_label(session.gpu_tier, vram_total_gib=session.vram_total_gb, compute_capability=session.compute_capability, accelerator_name=session.accelerator_name)`.

---

#### Issues #3 & #4 — ANSI-Aware Interactive Line Editor (`Alt/Option+Arrows`) & `Ctrl+O` Chain-of-Thought Toggle

**Target End-to-End Dataflow:**
1. **Idle Prompt Editing (Issue #3 + Idle `Ctrl+O`):**
   - When `input_fn is None and is_interactive_tty()`, `run_interactive_repl` uses a single persistent `InteractiveLineEditor` instance (preserving command history across turns) for the main REPL prompt and interactive text sub-prompts (`/model` pick).
   - `RawTerminalGuard(enable_bracketed_paste=True)` enters POSIX non-canonical no-echo mode and activates terminal bracketed paste (`\033[?2004h`), unconditionally restoring `orig_termios` + `\033[?2004l` in `finally`.
   - `read_key_event(fd)` decodes full UTF-8 codepoints (1–4 bytes), bracketed paste bursts (`\x1b[200~...\x1b[201~`), all macOS/Linux `Alt/Option+Left` & `Alt/Option+Right` byte sequences (`\x1bb`, `\x1bf`, `\x1b[1;3D/C`, `\x1b[1;9D/C`, `\x1b[3D/C`, `\x1b[5D/C`, `\x1b[1;5D/C`, `\x1b\x1b[D/C`), `Alt+Backspace`/`Ctrl+W`, `Ctrl+U`/`Ctrl+K`, `Home`/`End`/`Ctrl+A`/`Ctrl+E`, `Delete`, `Up`/`Down` history, and `Ctrl+O` (`0x0F`). Unknown escape sequences are drained cleanly (`kind="noop"`) so zero raw escape bytes ever echo.
   - `_render()` computes exact visual prompt width via `text_display_width(prompt)` (ANSI-stripped, East-Asian/emoji wide-char & combining-mark aware) and tracks `(prev_total_rows, prev_cursor_row)` so wrapped multi-line buffers redraw cleanly without column drift.
   - On `Ctrl+O` at the idle prompt, `InteractiveLineEditor` clears its prompt block cleanly, calls `cot_controller.toggle_at_idle_prompt()`, and immediately redraws the prompt + typed user buffer + exact cursor position intact.
2. **Active Streaming Turn (Issue #4 + `Esc` + `[y/a/n]` Approval Safety):**
   - `CoTDisplayController` owns all reasoning rendering inside `_stream_printer` (replacing scattered `stream_state["in_thinking"]` writes), protected by a reentrant lock `threading.RLock()` shared between the streaming callback thread and `_InteractiveEscWatcher`'s key thread.
   - Default `expanded=True` (preserves full backward compatibility with `test_fs016_esc_warm_reentry_mcp.py` PTY assertions; user's toggled state persists across turns and multi-step tool calls).
   - `_InteractiveEscWatcher` adds `on_ctrl_o: Optional[Callable[[], None]] = None`. On `ch == b"\x0f"`, invokes `on_ctrl_o()` (`cot_controller.toggle_during_stream()`) without setting `cancel_event` and without exiting `_watch_loop`.
   - During `[y/a/n]` approval prompts, `cot_controller.finish_reasoning_step()` closes any open reasoning view before `esc_watcher.pause()` restores canonical mode for `read_approval_line`.
   - **Display-Only Invariant:** `CoTDisplayController` buffers 100% of deltas regardless of `expanded` state, and `PlatoSession.run_turn` continues persisting verbatim `reasoning_content` / `reasoning_steps` from `omp` independently of terminal display state.

---

#### Issue #5 — `/clear` Terminal Viewport Wipe & Clean Fresh-Chat Redraw

**Target End-to-End Dataflow:**
1. User enters `/clear` at the REPL prompt.
2. Explicit `elif cmd_root == "/clear":` handler in `platodoom/repl.py`:
   - Executes `slash_res = session.handle_slash_command("/clear")` -> `session.clear_conversation()` (saves prior session iff `>= 1` user turn, creates fresh slug, rebinds active lease, closes `omp` RPC worker, retains live `endpoint_url`/`active_model`/`gpu_tier` with zero reprovisioning).
   - Calls `cot_controller.reset_conversation()` (clears `last_turn_steps`, keeps user's `expanded` toggle preference).
   - **If interactive TTY (`input_fn is None and is_interactive_tty()`):**
     - Writes `\033[2J\033[3J\033[H` to `sys.stdout` and flushes.
     - Redraws `render_startup_ascii_banner()`, `bold("Welcome!")`, `render_compact_top_left_welcome(session)`, and a concise single-line confirmation (`Saved previous conversation ('<title>') · Started fresh conversation...` or `Started fresh conversation...`).
   - **If non-TTY / scripted (`input_fn is not None` or not a TTY):**
     - Emits zero raw ANSI viewport-clear escapes; prints plain `slash_res["output"]`.

---

#### Issue #7 — Single Truthful `vLLM`/`llama.cpp` Eligibility Authority, Unpinned Tier Routing & Truthful `/model` Status

**Target End-to-End Dataflow:**
1. **Catalog SSOT Unification (`platodoom/catalog.py`):**
   - Pass declared `gguf_artifacts` into `_compute_supported_hardware_tiers(variants, gguf_artifacts)` for all 5 hybrid-GGUF catalog models (`qwen-27b`, `qwen3.8-27b`, `qwen-35b-moe`, `r1-32b`, `qwen-122b-moe`) so `supported_hardware_tiers` truthfully reflects `A100` for `qwen-122b-moe` and `T4` for the 27B–35B GGUF models.
   - Delegate solo (`len(active_list) == 1` / `len(resolved_slots) == 1`) eligibility inside `resolve_multi_model_agent_allocation`, `verify_stack_vram_compatibility`, and `resolve_hardware_stack` directly to `select_engine_and_artifact(...)` (respecting any explicit `@PRECISION` or `engine_preference`). Multi-model co-resident stacks (`2 <= x_active <= 3`) continue enforcing genuine single-GPU VRAM weight limits unchanged.
   - Auto-tier routing (`gpu_tier="auto"`) continues honoring `preferred_gpu` (`pref_floor_rank`), so unpinned `qwen-122b-moe` selects `G4` while pinned/active `A100` succeeds cleanly via `llama.cpp` hybrid offload instead of crashing locally with `Insufficient GPU 1 memory`.
2. **Provisioning Pipeline Propagation (`curation/api_client.py` & `scripts/provision_colab_serving.py`):**
   - Thread `engine_preference` and `enable_vision` from `ensure_colab_serving_endpoint` -> `read_gpu_routing_profile` -> `route_gpu_for_model_count` -> `resolve_multi_model_agent_allocation` / `resolve_hardware_stack`.
   - Fix latent signature mismatch in `scripts/provision_colab_serving.py:6624` (`verify_stack_vram_compatibility(stack_models, cand_tier or cand_vram, config=config)`).
3. **Session Tier Pinning & Truthful `/model` Status (`platodoom/session.py`):**
   - `/gpu <tier>` sets `self._explicit_gpu_requested = True`; `/gpu auto` clears `self._explicit_gpu_requested = False` and restores active model's `preferred_gpu`.
   - `ensure_endpoint` passes `"gpu_override": (self.gpu_tier if self._explicit_gpu_requested else None)` so stale carried-over tiers are never passed as hard Colab overrides when unpinned.
   - `switch_model`:
     - When `switch_target_ep is None` (offline, no live endpoint) and not warm-attached/co-resident:
       - If `self._explicit_gpu_requested is True` and `not vram_check["compatible"]`: **raise `ValueError` immediately** with `vram_check["diagnostic"]` + eligible tiers + `/gpu auto` hint.
       - If `self._explicit_gpu_requested is False`: adopt target model's `preferred_gpu` (`next_gpu_tier = norm_pref_gpu`, `next_vram_gb = pref_vram_gb`) instead of locking to the prior model's smaller tier, re-verify compatibility via `verify_vram_compatibility`, and set `transition_mode = "tier_transition"` (if tier changed) or `"pending_provision"` (if same tier) — **NEVER** `"hot_swap"`!
     - Only assign `transition_mode = "hot_swap"` when an actual live endpoint executed `POST /v1/internal/switch-model`.

---

#### Issue #8 — 10-Item Arrow-Key Scrollable `/resume` Picker (REPL & CLI)

**Target End-to-End Dataflow:**
1. Both `platodoom/repl.py` (bare `/resume`) and `platodoom/cli.py` (bare `platodoom --resume`) load human-filtered sessions via `list_saved_sessions(..., human_only=True, warnings_out=scan_warnings)`.
2. Corrupt session warnings print cleanly before the picker opens; empty list prints `"No saved conversations found."` and returns immediately.
3. **Interactive TTY (`is_interactive_tty()` and `input_fn is None` and not `args.json` / `args.non_interactive`):**
   - Invokes shared `run_interactive_resume_picker(saved, active_slug=..., page_size=10)` in `platodoom/terminal_ui.py`.
   - Viewport height is strictly `min(10, len(saved), max(1, term_rows - 6))` rows (`<= 10` at all times).
   - Every row is strictly single-line truncated via `truncate_to_display_width(..., cols - 1)` so zero rows wrap and corrupt in-place ANSI cursor-up redraw math.
   - Header shows `Showing X–Y of N · selected M/N`; top/bottom indicators show `↑ K more above` / `↓ K more below` when scrolled.
   - `Up`/`Down` (plus `k`/`j`, `PageUp`/`PageDown`, `Home`/`End`) move selection and shift the 10-item window in `< 5 ms`/keypress (`< 50 ms` budget even for 200+ sessions).
   - `Enter` clears the temporary picker frame, restores cursor + `termios`, and returns the selected session dict (resuming on the currently active model & GPU, preserving RC-4 compute-preservation invariant).
   - `Esc` / `q` / `Ctrl+C` / `Ctrl+D` clears the temporary picker frame, restores cursor + `termios`, and returns `None` cleanly.
4. **Parameterized & Non-TTY / `--json` Paths:**
   - `/resume <slug|title|latest>` and `platodoom --resume <slug|title|latest>` bypass the interactive picker completely.
   - Non-TTY / injected `input_fn` paths fall back cleanly to backward-compatible `format_resume_picker(...)` + `read_line(...)` (preserving `test_fs019_skills_sandcastle_rsi_session.py:1066`).
   - `platodoom --resume --json` (no arg) outputs JSON session list / structured message without hanging on `input()`.

---

#### Issue #9 — Public GitHub Repository Root Cleanup, `.gitignore`, `README.md` & Packaging Hygiene

**Target Repository Hygiene State:**
1. **Remove Historical Tracked Clutter (`git rm -r`):**
   - Historical `wayfinder/20261204T185859-592-vnt0` .. `wayfinder/20261211T203158-237-we6y` (6 dirs, 36 files)
   - Historical `handoff/20261204T185859-592-vnt0` .. `handoff/20261211T203158-237-we6y` (6 dirs, 52 files)
   - Single-run historical `assets/20261205T005125-926-f9wu/` (7 files -> removes empty top-level `assets/` directory cleanly; live assets live in `platodoom/assets/` and `web/assets/`)
   - Scattered root `functional_specification_003.md`, `004.md`, `005.md`, `006.md`, `007.md`, `010.md`, `024.md` (7 tracked files)
2. **Harden `.gitignore`:**
   - Append ignore rules for `wayfinder/`, `handoff/`, `.sandcastle/`, `logs/`, `functional_specification_*.md`, and local security-scan/demo scratch patterns (`nmap_*`, `parse_nmap_output.py`, `network_discovery.txt`, `quick_service_scan.txt`, `service_scan.txt`, `tcp_connect_scan.txt`, `phase[1-5]_*`).
3. **Preserve `styles/` and `channels/`:** Untouched at root (`package.json`, `RUNTIME_BUNDLE_MANIFEST`, and `tests/test_fs010_writers_and_notebooks.py` remain 100% intact).
4. **Update `README.md`:** Document current 13-model catalog (including Qwen3.8, Qwen4, Qwen3.5 122B MoE, dual-engine `vLLM` + `llama.cpp` GGUF hybrid), interactive terminal features (warm-GPU active-model adoption, `Esc` context-preserving interrupt, `Alt/Option+Arrows`, `Ctrl+O` CoT toggle, `/clear` viewport reset, 10-item arrow-scrollable `/resume`), and clean root directory overview.
5. **Active-Run Sandcastle Pipeline Sequencing Guard:**
   - Do **NOT** delete `wayfinder/20261222T214845-003-wz0q/` or `handoff/20261222T214845-003-wz0q/` inside Stage 3's worktree while the active run depends on them; stage Stage 3's handoff file explicitly with `git add -f handoff/20261222T214845-003-wz0q/architecture-implementer.txt`, and record the 1-line post-merge cleanup command (`git rm -r --cached wayfinder/20261222T214845-003-wz0q handoff/20261222T214845-003-wz0q`) for final landing on `main`.

---

## 3. Discrete Modules, Function Specifications & Data Structures

### 3.1 New Module: `platodoom/terminal_ui.py` (Issues #3, #4, #8)
Pure Python stdlib POSIX terminal UI engine. Zero external dependencies.

| Symbol | Exact Signature & Data Structures | Responsibility & Invariants |
|---|---|---|
| `KeyEvent` | `@dataclass(frozen=True) class KeyEvent: kind: str; text: str = ""; raw: bytes = b""` | Normalized key event. `kind` in `{"char", "paste", "enter", "backspace", "delete", "left", "right", "up", "down", "word_left", "word_right", "home", "end", "page_up", "page_down", "delete_word_left", "delete_word_right", "kill_to_start", "kill_to_end", "ctrl_o", "ctrl_c", "ctrl_d", "esc", "eof", "noop"}`. |
| `is_interactive_tty` | `(fd: Optional[int] = None, *, check_stdout: bool = True) -> bool` | Returns `True` iff POSIX `termios`/`tty` are available, `fd` (default `sys.stdin.fileno()`) is a TTY, and (when `check_stdout=True`) `sys.stdout.isatty()` is `True`. |
| `char_display_width` | `(ch: str) -> int` | Returns visual terminal cell width (`0` for combining/control chars, `2` for East Asian W/F & wide emoji codepoints, `1` otherwise). |
| `text_display_width` | `(text: str) -> int` | Strips ANSI CSI/SGR codes (`ANSI_ESCAPE_RE`) and returns sum of `char_display_width(ch)`. |
| `truncate_to_display_width` | `(text: str, max_width: int, ellipsis: str = "...") -> str` | Width-accurate UTF-8-safe truncation of plain text so display width never exceeds `max_width` (never splits codepoints or wraps lines). |
| `RawTerminalGuard` | `class RawTerminalGuard(fd: int, *, enable_bracketed_paste: bool = False, hide_cursor: bool = False, stream: Optional[TextIO] = None)` | Context manager saving `termios.tcgetattr(fd)`, disabling `ICANON`, `ECHO`, and `IXON` (preserving `OPOST`), optionally emitting `\033[?2004h` / `\033[?25l`, and unconditionally restoring `orig_termios` (`TCSADRAIN`) + `\033[?2004l` + `\033[?25h` in `__exit__`. |
| `read_key_event` | `(fd: int, *, disambig_sec: float = 0.035) -> KeyEvent` | Reads one complete logical key/UTF-8 character/escape sequence/bracketed paste from `fd`. Handles UTF-8 1–4 byte sequences, all macOS/Linux `Alt/Option+Arrow` encodings (`\x1bb`/`\x1bf`, `\x1b[1;3D/C`, `\x1b[1;9D/C`, `\x1b[3D/C`, `\x1b[5D/C`, `\x1b[1;5D/C`, `\x1b\x1b[D/C`), `Alt+Backspace`/`Alt+d`, CSI/SS3 navigation keys, bracketed paste `\x1b[200~...\x1b[201~`, standalone `Esc` (`35 ms` disambiguation), `Ctrl+O` (`0x0F`), `Ctrl+C` (`0x03`), `Ctrl+D` (`0x04`). Unknown escape sequences are drained cleanly and return `KeyEvent("noop")`. |
| `InteractiveLineEditor` | `class InteractiveLineEditor(fd: Optional[int] = None, stream: Optional[TextIO] = None, max_history: int = 500)`<br>`readline(prompt: str, *, on_ctrl_o: Optional[Callable[[], None]] = None, save_history: bool = True) -> str` | Full ANSI-aware multi-line-wrapping interactive prompt editor. Supports word navigation (`word_left`/`word_right`), char navigation (`left`/`right`), line boundaries (`home`/`end`), deletion (`backspace`, `delete`, `delete_word_left`, `delete_word_right`, `kill_to_start`, `kill_to_end`), command history (`up`/`down` with live draft preservation), bracketed paste (inserting pasted text verbatim without false key triggers), and `on_ctrl_o` callback (erasing prompt, invoking toggle, re-rendering prompt + buffer + cursor intact). Raises `KeyboardInterrupt` on `Ctrl+C`, `EOFError` on `Ctrl+D`/empty EOF. |
| `CoTDisplayController` | `class CoTDisplayController(*, expanded: bool = True, is_tty: bool = True, stream: Optional[TextIO] = None, output_fn: Callable[[str], None] = print)`<br>Methods: `begin_turn()`, `end_turn()`, `reset_conversation()`, `append_reasoning_delta(delta: str)`, `emit_reasoning_block(text: str)`, `finish_reasoning_step()`, `toggle_during_stream() -> bool`, `toggle_at_idle_prompt() -> bool` | Thread-safe (`RLock`) display-layer CoT controller. Always buffers 100% verbatim reasoning in `current_step_buf` / `active_turn_steps` / `last_turn_steps`. When `expanded=True`, streams `╭─ Reasoning (Ctrl+O to collapse) ─...╰───`; when `expanded=False`, renders single-line `\r\033[2K▸ Reasoning (N chars · streaming · Ctrl+O to expand)` (TTY) or compact static summary (non-TTY). `toggle_during_stream()` transitions cleanly in `< 50 ms` without interrupting generation; `toggle_at_idle_prompt()` expands/collapses `last_turn_steps` cleanly (or prints subtle preference status if no reasoning was produced). |
| `run_interactive_resume_picker` | `(sessions: Sequence[Dict[str, Any]], *, active_slug: Optional[str] = None, page_size: int = 10, fd: Optional[int] = None, stream: Optional[TextIO] = None) -> Optional[Dict[str, Any]]` | Interactive arrow-scrollable viewport widget capped strictly at `min(page_size, 10, len(sessions), max(1, term_rows - 6))` visible rows. Single-line ANSI-safe truncated rows, active cursor highlight, `Showing X–Y of N · M/N` header, `↑`/`↓` overflow indicators, in-place redraw (`< 50 ms`), `Enter` -> returns selected session dict, `Esc`/`q`/`Ctrl+C`/`Ctrl+D` -> clears picker frame and returns `None`, unconditionally restores cursor & `termios`. |

---

### 3.2 Modified Module: `scripts/omp_qwen_adapter.py` (Issue #1)

| Symbol | Changes & Exact Contract |
|---|---|
| `_clip_interrupted_reasoning_excerpt` (new private helper) | `(reasoning: str, max_chars: int = 2400) -> str`: Normalizes whitespace; if `len <= max_chars`, returns verbatim; else returns head (`900` chars) + `"\n...\n"` + tail (`max_chars - 905` chars) on clean word/line boundaries so both initial topic framing and latest surfaced conclusions right before `Esc` survive. |
| `_build_interrupted_assistant_content` (new private helper) | `(existing_content: Any, *, partial_text: Optional[str], partial_reasoning: Optional[str], cancel_reason: str, had_closed_tool_calls: bool) -> List[Dict[str, Any]]`: Produces `omp`-compliant block list containing: (1) full verbatim `{"type": "thinking", "thinking": best_reasoning}` if reasoning exists (preserving RSI CoT parity), and (2) guaranteed non-empty `{"type": "text", "text": ...}` carrying either partial streamed text + `[Response interrupted by user (Esc)]`, or bounded reasoning excerpt when interrupted mid-CoT, or tool-cancellation closure note (satisfying `omp` `SDe(e) == False` & surviving `Hmt` thinking stripping). |
| `_sanitize_omp_session_jsonl_after_cancel` (`L3160–L3327`) | Updated signature: `(session_dir: Optional[Path \| str], *, cancelled_prompt: Optional[str] = None, partial_text: Optional[str] = None, partial_reasoning: Optional[str] = None, cancel_reason: str = "esc", prune_aborted_turn: bool = False) -> Optional[Path]`.<br>**Dataflow:** Strips corrupt JSON tails -> preserves interrupted user turn (synthesizing missing `user` entry chained to `last_entry_id` if `omp` died pre-flush) -> closes every orphaned `toolCall` / `tool_calls` ID with synthetic `toolResult` (`isError: True`, chained `parentId`) -> ensures trailing entry is a valid `assistant` message (`parentId` chained, `model: "<synthetic>"`, `provider: "platodoom"`, `api: "openai-completions"`, `stopReason: "stop"`, zero-cost `usage`, non-empty `text` + verbatim `thinking` content) -> atomic `mkstemp` + `fsync` + `0o600` + `os.replace`. Optional `prune_aborted_turn=True` remains supported only if explicitly requested. |
| `OmpRpcSession._run_turn_locked` (`L4685–L4706`) & `_execute_omp_attempt` (`L5938–L5956`) | Compute `partial_text` and `joined_reasoning = reasoning_acc.joined_text()` **before** invoking `_sanitize_omp_session_jsonl_after_cancel(...)`, passing `cancelled_prompt=eff_prompt, partial_text=partial_text, partial_reasoning=joined_reasoning, cancel_reason=eff_reason`. |

---

### 3.3 Modified Module: `platodoom/catalog.py` (Issues #2 & #7)

| Symbol | Changes & Exact Contract |
|---|---|
| `reconcile_physical_gpu_tier` (new public helper, exported in `platodoom/__init__.py`) | `(raw_tier: Optional[str], *, vram_total_gib: Optional[float] = None, compute_capability: Optional[Union[str, Sequence[int]]] = None, accelerator_name: Optional[str] = None) -> Tuple[str, float]`: Returns `(canonical_tier, resolved_vram_gib)`. Reconciles generic Colab `"A100"` against measured `vram_total_gib` (`>= 70.0 GiB` + `sm_80` -> `"A100-80GB"`; `>= 70.0 GiB` + `sm_90`/`H100` -> `"H100"`; `>= 88.0 GiB`/`sm_120` -> `"G4"`; `34..69.9 GiB` -> `"A100"`; `20..33.9 GiB` -> `"L4"`; `< 20 GiB` -> `"T4"`; TPU `>= 24 GiB` -> `"v6e-1"` else `"v5e-1"`). Never permits stale/generic `"A100"` to overwrite measured `~79.25 GiB` `"A100-80GB"`. |
| `format_gpu_tier_label` (new public helper, exported in `platodoom/__init__.py`) | `(gpu_tier: Optional[str], *, vram_total_gib: Optional[float] = None, compute_capability: Optional[Union[str, Sequence[int]]] = None, accelerator_name: Optional[str] = None) -> str`: Reconciles physical tier via `reconcile_physical_gpu_tier(...)` and returns `GPU_TIER_SPECS[canonical_tier]["display_label"]` (e.g., `"A100-80GB High-RAM"`, `"A100-40GB High-RAM"`, `"T4 (16GB VRAM)"`, `"L4 (24GB VRAM · High-RAM)"`, `"H100 (80GB HBM3 · High-RAM)"`, `"G4 Blackwell (96GB VRAM · High-RAM)"`). |
| `BUILTIN_MODEL_CATALOG` (`L1134, L1209, L1275, L1338, L1702`) | Extract/pass each model's declared `gguf_artifacts` into `_compute_supported_hardware_tiers(variants, gguf_artifacts)` for `qwen-27b`, `qwen3.8-27b`, `qwen-35b-moe`, `r1-32b`, and `qwen-122b-moe` (updating `supported_hardware_tiers`, `supported_gpus`, `compatible_gpus`). Leave Qwen4 explicit tier lists untouched. |
| `resolve_multi_model_agent_allocation` (`L5968–L6210`) | Add optional `engine_preference: Optional[str] = "auto"`, `enable_vision: bool = False`. Inside `_evaluate_on_tier(cand_tier)`: when `len(active_list) == 1`, delegate compatibility directly to `select_engine_and_artifact(alias, gpu_tier=cand_tier, engine_preference=engine_preference, requested_precision=explicit_prec, enable_vision=enable_vision, config=eff_cfg)` and attach `engine`, `memory_placement`, `gguf_artifact`, `selected_repo` to the active slot and return dict. Preserve multi-model (`2 <= len(active_list) <= 3`) VRAM weight-sum gate and `auto` `pref_floor_rank` routing. |
| `verify_stack_vram_compatibility` (`L5689–L5860`) & `resolve_hardware_stack` (`L6277–L6375`) | Add optional `engine_preference: Optional[str] = "auto"`, `enable_vision: bool = False`. When evaluating solo (`len(resolved_slots) == 1` or `len(active_slots) == 1`), delegate eligibility to `select_engine_and_artifact(...)` so solo `llama.cpp` hybrid paths (`qwen-122b-moe` on `A100`, `qwen3.8-27b`/`qwen-27b`/`qwen-35b-moe`/`r1-32b` on `T4`) are accepted truthfully instead of rejected by vLLM-only VRAM math. Keep `2 <= x <= 3` co-resident stack checks unchanged. |

---

### 3.4 Modified Module: `platodoom/session.py` (Issues #1, #2, #5, #7)

| Symbol | Changes & Exact Contract |
|---|---|
| `PlatoSession.__init__` (`L1940–L1970`) | Initialize `self._startup_warm_probe_attempted: bool = False`, `self._warm_attach_attempted_with_switch: bool = False`, `self._emitted_warm_attach_key: Optional[Tuple[str, str, str, str]] = None`. On startup warm discovery, pass `target_model=(None if not self._model_explicit else self.active_model)` and mark `self._startup_warm_probe_attempted = True`. |
| `_emit_lifecycle_notice` (`L2805–L2823`) | Deduplicate identical notices already buffered in `self.lifecycle_notices`. When `self._defer_lifecycle_stderr` is `False` (and no callback overrides), print directly to `sys.stderr` **without** also retaining a second copy in `self.lifecycle_notices` (eliminates dual stderr + REPL drain prints). |
| `_ingest_live_telemetry` (`L2963–L3009`) | Extract `vram_total_gib`, `accelerator_name`, and `compute_capability` **before** updating `self.gpu_tier`; then call `reconcile_physical_gpu_tier(raw_tier or self.gpu_tier, vram_total_gib=self.vram_total_gb, compute_capability=self.compute_capability, accelerator_name=self.accelerator_name)` so generic `"A100"` never overwrites `"A100-80GB"`. |
| `_adopt_warm_endpoint_record` (`L3053–L3206`) | Add `emit_notice: bool = True`. Reconcile `self.gpu_tier` & `self.vram_total_gb` via `reconcile_physical_gpu_tier(...)` AFTER ingesting record + probe telemetry. When `emit_notice=True`, compute `attach_key = (self.endpoint_url, self.gpu_role, self.active_model, self.gpu_tier)`; only emit `[platodoom] Warm-attached as ... (gpu: {format_gpu_tier_label(...)})` if `attach_key != self._emitted_warm_attach_key`, then store `self._emitted_warm_attach_key = attach_key`. |
| `try_attach_warm_endpoint` (`L3208–L3420`) | 1. Fix `is_active_alias = eff_model.lower() in ("active", "selected") or (not self._model_explicit and target_model is None)` (remove `self._no_colab` restriction).<br>2. Track `if allow_inplace_switch: self._warm_attach_attempted_with_switch = True`.<br>3. On `exact_model_loaded` with `is_active_alias`: prefer live model from `_extract_live_probe_model_metadata(probe, "active")` / `probe["models"][0]` over stale disk `cand["active_model"]`, preserving co-resident `resident_models` without evicting stacks.<br>4. On `compatible_warm_switch`: call `_adopt_warm_endpoint_record(..., emit_notice=False)` prior to `switch_model`/`configure_stack`, and emit the single deduplicated warm-attach notice ONLY AFTER the switch completes and final physical tier/model are settled. |
| `ensure_endpoint` (`L3455–L3685`) & `_recover_or_classify_endpoint` (`L6630–L6685`) | Replace `self._no_colab and not self._model_explicit` with `not self._model_explicit` for warm discovery wildcard. Pass `"gpu_override": (self.gpu_tier if self._explicit_gpu_requested else None)` to `ensure_colab_serving_endpoint` so unpinned sessions never lock Colab onto a stale prior tier. |
| `switch_model` (`L4135–L4780`) | 1. Initialize `transition_mode = "pending_provision"` when `switch_target_ep is None` (only `"hot_swap"` when an actual live endpoint switch runs).<br>2. When `switch_target_ep is None` and not warm-attached/co-resident:<br>&nbsp;&nbsp;- If `self._explicit_gpu_requested` is `True` and `not vram_check["compatible"]`: raise `ValueError` immediately with factual diagnostic + eligible tiers + `/gpu auto` guidance.<br>&nbsp;&nbsp;- If `self._explicit_gpu_requested` is `False`: route `next_gpu_tier` to target model's `preferred_gpu`, update `next_vram_gb`, re-check compatibility, and set `transition_mode = "tier_transition"` if tier changed else `"pending_provision"`.<br>3. Reconcile physical GPU tier after live switch probe & update `self._emitted_warm_attach_key = None` on endpoint change. |
| `handle_slash_command` (`/model`, `/gpu`, `/status`) | `/model`: format output truthfully using `sw["transition_mode"]` and `format_gpu_tier_label(...)`.<br>`/gpu`: support `/gpu auto` (`self._explicit_gpu_requested = False`, restores model `preferred_gpu`); explicit `/gpu <tier>` sets `self._explicit_gpu_requested = True` and validates compatibility against active model.<br>`/status`: render `gpu_display_label = format_gpu_tier_label(self.gpu_tier, vram_total_gib=self.vram_total_gb, compute_capability=self.compute_capability, accelerator_name=self.accelerator_name)`. |
| `run_turn` (`L7057–L7085`) & `_reconstruct_messages_and_meta_from_transcript` (`L958–L1097`) | 1. In `run_turn` fallback context reconstruction: retain `interrupted=True` turns (keep skipping `error=True` failed turns); for interrupted assistant entries without substantive text, include bounded excerpt of `reasoning_content` so Turn `N+1` always retains Turn `N` context.<br>2. In `_reconstruct_messages_and_meta_from_transcript`: handle `ev_type == "turn_cancelled"` into `{"role": "assistant", "content": ..., "interrupted": True, "reasoning_content": ..., "reasoning_steps": ...}`. |

---

### 3.5 Modified Modules: `scripts/provision_colab_serving.py`, `curation/api_client.py`, `curation/colab_server.py` (Issues #2 & #7)

| Module & Symbol | Changes & Exact Contract |
|---|---|
| `scripts/provision_colab_serving.py::_extract_candidate_hardware_info` (`L6211–L6281`) | ALWAYS reconcile `(norm_tier, vram_val)` via `reconcile_physical_gpu_tier(raw_tier, vram_total_gib=vram_val, compute_capability=cc_str, accelerator_name=accel_name)` rather than skipping reconciliation when `norm_tier is not None`. |
| `scripts/provision_colab_serving.py::discover_warm_colab_endpoints` (`L6342–L6691`) | 1. Deterministic multi-warm-GPU ranking: collect bounded concurrent results (early-exiting immediately ONLY if `ordered_candidates[0]` matches exact); sort `exact_candidates` by `_priority_key` (`source_rank`, `-heartbeat_epoch`, `order_idx`).<br>2. If a matched candidate has `raw_tier == "A100"` without measured `vram_total_gib` (or lacks disk HW), probe `/health` within `bounded_timeout` to obtain physical VRAM (`79.25` vs `39.50 GiB`).<br>3. Extract live probe metadata (`_extract_live_probe_model_metadata`) in `compatible_warm_switch` too.<br>4. Fix latent kwarg bug at `L6624`: `verify_stack_vram_compatibility(stack_models, cand_tier or cand_vram, config=config)`. |
| `scripts/provision_colab_serving.py::read_gpu_routing_profile` (`L1662`) & `ensure_colab_serving_endpoint` (`L6960–L7020`) | Accept and forward `engine_preference: Optional[str] = None` and `enable_vision: Optional[bool] = None` into `route_gpu_for_model_count`, `_resolve_ssot_multi_model_agents`, and `_resolve_ssot_stack`. |
| `curation/api_client.py::route_gpu_for_model_count` (`L377–L540`) | Accept optional `engine_preference: Optional[str] = None`, `enable_vision: bool = False`, forwarding them to `resolve_multi_model_agent_allocation(...)` and `resolve_hardware_stack(...)` and exposing `engine` / `memory_placement` in returned routing profile. |
| `curation/api_client.py::probe_colab_qwen_endpoint` (`L1697–L1728`) | On `model_mismatch`, attach top-level live hardware telemetry (`gpu_tier`, `vram_total_gib`, `accelerator_name`, `compute_capability`) from `model_details` / `h_mm` so downstream warm-switch reconciliation never falls back to stale disk tier strings. |
| `curation/colab_server.py::BatchedQwen35ServingEngine.__init__` (`L5222`) | Reconcile passed `gpu_tier` against `classify_gpu_tier(self.total_vram_gb, compute_capability, self.accelerator_name)` whenever `self.total_vram_gb > 0` and generic `"A100"` conflicts with `>= 70 GiB` VRAM (`A100-80GB`/`H100`/`G4`). |

---

### 3.6 Modified Modules: `platodoom/repl.py` & `platodoom/cli.py` (Issues #2, #3, #4, #5, #8)

| Module & Symbol | Changes & Exact Contract |
|---|---|
| `platodoom/repl.py::format_repl_prompt` (`L1126`) & `render_compact_top_left_welcome` (`L1417`) | Both format GPU display using `format_gpu_tier_label(session.gpu_tier, vram_total_gib=getattr(session, "vram_total_gb", None), compute_capability=getattr(session, "compute_capability", None), accelerator_name=getattr(session, "accelerator_name", None))` — 100% identical across banner, notice, `/status`, and prompt. |
| `platodoom/repl.py::_InteractiveEscWatcher` (`L1562–L1779`) | Add optional `on_ctrl_o: Optional[Callable[[], None]] = None`. In `_watch_loop`, dispatch `ch == b"\x0f"` to `on_ctrl_o()` without setting `cancel_event` and without exiting the watcher loop. |
| `platodoom/repl.py::format_resume_picker` (`L1224–L1262`) | Keep backward-compatible default behavior for non-TTY / existing callers; add optional `offset: int = 0, limit: Optional[int] = None, selected_index: Optional[int] = None` params for reusable bounded rendering. |
| `platodoom/repl.py::run_interactive_repl` (`L1968–L2689`) | 1. Avoid redundant startup warm probe if `session._startup_warm_probe_attempted` already ran bare active discovery or `session._warm_attach_attempted_with_switch` already ran.<br>2. Instantiate `line_editor = InteractiveLineEditor()` (only when `input_fn is None and is_interactive_tty()`) and `cot_controller = CoTDisplayController(expanded=True, is_tty=(input_fn is None and is_interactive_tty()), output_fn=output_fn)`.<br>3. Wire `_stream_printer` reasoning events (`<think>...</think>`, `thinking`, `reasoning`, `reasoning_delta`) through `cot_controller`, closing reasoning steps via `cot_controller.finish_reasoning_step()` before tokens, tool calls, approvals, or turn end.<br>4. Pass `on_ctrl_o=cot_controller.toggle_during_stream` to `_InteractiveEscWatcher` during active turns and `on_ctrl_o=cot_controller.toggle_at_idle_prompt` to `line_editor.readline(prompt_prefix, ...)` at idle prompt.<br>5. Add explicit `elif cmd_root == "/clear":` branch (Issue #5): invokes `session.handle_slash_command("/clear")`, calls `cot_controller.reset_conversation()`, wipes TTY viewport + scrollback (`\033[2J\033[3J\033[H`) and redraws banner + compact welcome + fresh-chat status (no raw clear escapes in non-TTY).<br>6. Wire bare `/resume` in interactive TTY to `run_interactive_resume_picker(saved, active_slug=session.session_slug, page_size=10)`, preserving `format_resume_picker` + `read_line` fallback for non-TTY / injected `input_fn`. |
| `platodoom/cli.py::main` (`L971–L1115`) | 1. Wire `platodoom --resume` (`args.resume == "__PICK__"`) in interactive TTY (`is_interactive_tty() and not args.json and not args.non_interactive`) to shared `run_interactive_resume_picker(saved, page_size=10)`. In `--json` mode with no arg, return JSON session list cleanly without blocking on `input()`.<br>2. Only invoke the `cli.py:1102` `try_attach_warm_endpoint(allow_inplace_switch=True)` fallback when `session.endpoint_url is None and model_explicit` (bare startup without `-m` already attempted active warm discovery in `PlatoSession.__init__`). |

---

### 3.7 Packaging, Bundle Manifest, Repo Hygiene & Docs (Issue #9)

| File | Exact Modification |
|---|---|
| `platodoom/bundle.py` | Insert `"platodoom/terminal_ui.py"` alphabetically into `RUNTIME_BUNDLE_MANIFEST` (between `platodoom/swarm.py` and `platodoom/tools.py`; total 94 entries). |
| `bin/platodoom.mjs` | Insert `"platodoom/terminal_ui.py"` at the **exact same index** in `RUNTIME_BUNDLE_MANIFEST` (100% byte-identical parity). |
| `platodoom/__init__.py` | Add lazy exports for `reconcile_physical_gpu_tier`, `format_gpu_tier_label`, `InteractiveLineEditor`, `CoTDisplayController`, `run_interactive_resume_picker`. |
| `.gitignore` | Add `wayfinder/`, `handoff/`, `.sandcastle/`, `logs/`, `functional_specification_*.md`, and local scratch/scan patterns (`nmap_*`, `parse_nmap_output.py`, `network_discovery.txt`, `quick_service_scan.txt`, `service_scan.txt`, `tcp_connect_scan.txt`, `phase[1-5]_*`). |
| Historical tracked clutter | `git rm -r` historical `wayfinder/20261204*..20261211*`, `handoff/20261204*..20261211*`, `assets/20261205T005125-926-f9wu/`, and root `functional_specification_003.md`..`024.md`. Keep `styles/` and `channels/` intact. |
| `README.md` | Refresh model count/catalog summary (Qwen3.8, Qwen4, Qwen3.5 122B MoE, dual-engine `vLLM` + `llama.cpp`), REPL shortcuts (`Alt/Option+Arrows`, `Ctrl+O`, `Esc`, `/clear`, scrollable `/resume`), warm-GPU adoption, and clean repository layout. |

---

## 4. Dependency Graph & Execution DAG

### 4.1 Module & Work-Stream Dependency DAG

```mermaid
flowchart LR
    W1A["Wave 1A (Catalog SSOT)\nplatodoom/catalog.py\n• reconcile_physical_gpu_tier\n• format_gpu_tier_label\n• _compute_supported_hardware_tiers(gguf)\n• solo dual-engine delegation (Issue #7)"]
    W1B["Wave 1B (OMP Cancel Continuity)\nscripts/omp_qwen_adapter.py\n• _sanitize_omp_session_jsonl_after_cancel\n• parentId + toolCall closure + CoT text excerpt\n• pre-sanitize partial_text/reasoning (Issue #1)"]
    W1C["Wave 1C (Terminal UI Core)\nplatodoom/terminal_ui.py (NEW)\n• RawTerminalGuard & read_key_event\n• InteractiveLineEditor (Issue #3)\n• CoTDisplayController (Issue #4)\n• run_interactive_resume_picker (Issue #8)"]

    W2A["Wave 2A (Server & Provisioning)\ncuration/colab_server.py\ncuration/api_client.py\nscripts/provision_colab_serving.py\n• VRAM tier reconciliation (Issue #2)\n• Deterministic warm ranking (Issue #2)\n• Dual-engine routing + kwarg fix (Issue #7)"]
    W2B["Wave 2B (Bundle & Exports Sync)\nplatodoom/bundle.py\nbin/platodoom.mjs\nplatodoom/__init__.py\n• 94-entry manifest parity"]

    W3["Wave 3 (Session Control Plane)\nplatodoom/session.py\n• Issue #1 fallback + transcript turn_cancelled\n• Issue #2 active adoption + single notice + reconciled tier\n• Issue #7 unpinned tier + /gpu auto + truthful transition_mode"]

    W4["Wave 4 (REPL & CLI Integration)\nplatodoom/repl.py & platodoom/cli.py\n• Issue #2 unified GPU label + single startup probe\n• Issue #3 InteractiveLineEditor wiring\n• Issue #4 Ctrl+O stream + idle wiring\n• Issue #5 /clear TTY viewport wipe\n• Issue #8 10-item scrollable /resume wiring"]

    W5["Wave 5 (Verification & Test Suites)\n• Update test_fs020_cli_omp_remediation.py & test_fs015_local_control_plane.py\n• New tests/test_fs024_terminal_ux_and_routing.py\n  (Real PTY tests #1,#3,#4,#5,#8 + Live loopback /v1 tests #1,#2,#7)\n• Full pytest regression suite"]

    W6["Wave 6 (Repo Cleanup & Final Gate — Issue #9)\n• git rm historical wayfinder/handoff/assets/specs\n• Harden .gitignore & update README.md\n• Re-run full pytest + npm pack --dry-run\n• git add -f handoff/20261222T214845-003-wz0q/architecture-implementer.txt"]

    W1A --> W2A
    W1C --> W2B
    W1A --> W3
    W1B --> W3
    W2A --> W3
    W1A --> W4
    W1C --> W4
    W2B --> W4
    W3 --> W4
    W4 --> W5
    W5 --> W6
```

### 4.2 Sequential vs. Parallelizable Execution Schedule (Single Stage 3 Implementer)
Because `architecture-implementer` owns a single worktree, Waves 1A, 1B, and 1C touch **completely disjoint files** (zero merge/edit interference) and can be authored cleanly before integrating downstream callers:

1. **Stage A — Independent Foundations (Disjoint Files: `catalog.py`, `omp_qwen_adapter.py`, `terminal_ui.py`):**
   - Implement Wave 1A (`platodoom/catalog.py`), Wave 1B (`scripts/omp_qwen_adapter.py`), and Wave 1C (`platodoom/terminal_ui.py`).
   - Run targeted unit checks on `catalog.py` (all 13 priority models × all 8 tiers), `_sanitize_omp_session_jsonl_after_cancel`, and `terminal_ui.py` key decoding / display width / wrapping math.
2. **Stage B — Upstream Serving/Provisioning & Bundle Parity (Disjoint Files: `colab_server.py`, `api_client.py`, `provision_colab_serving.py`, `bundle.py`, `bin/platodoom.mjs`, `__init__.py`):**
   - Implement Wave 2A and Wave 2B.
   - Verify `tests/test_fs015_local_control_plane.py` (with `len(py_manifest) == 94`), `tests/test_fs015_colab_dual_engine.py`, and `tests/test_qwen4_catalog_and_colab_serving.py`.
3. **Stage C — Session Control Plane (`platodoom/session.py` — Sequential Integration Point):**
   - Implement Wave 3 unifying Issues #1, #2, and #7 inside `PlatoSession`.
   - Verify `tests/test_fs020_cli_omp_remediation.py`, `tests/test_fs023_standalone_afk_rsi_filter_warm_borrow.py`, `tests/test_qwen4_cli_session_vision.py`, and `tests/test_fs016_esc_warm_reentry_mcp.py`.
4. **Stage D — REPL & CLI Wiring (`platodoom/repl.py`, `platodoom/cli.py` — Sequential Integration Point):**
   - Implement Wave 4 unifying Issues #2, #3, #4, #5, and #8 across `repl.py` and `cli.py`.
   - Verify `tests/test_fs019_skills_sandcastle_rsi_session.py`, `tests/test_fs016_esc_warm_reentry_mcp.py`, and `tests/test_fs020_cli_omp_remediation.py`.
5. **Stage E — Comprehensive Runtime-Reality Verification (`tests/test_fs024_terminal_ux_and_routing.py` + Full Suite):**
   - Build real pseudo-terminal (`pty.openpty()`) and live loopback HTTP `/v1` + `/health` tests covering every acceptance criterion in §5 below.
   - Run the complete pytest test suite across all `tests/test_*.py` files (`0` failures, `0` skipped regressions).
6. **Stage F — Issue #9 Repository Hygiene LAST (Critical Pipeline Sequencing):**
   - Execute `git rm -r` on historical `wayfinder/20261204*..20261211*`, `handoff/20261204*..20261211*`, `assets/20261205T005125-926-f9wu/`, and root `functional_specification_*.md`.
   - Harden `.gitignore` and update `README.md`.
   - Re-run full pytest suite + `npm pack --dry-run` + `git ls-tree --name-only HEAD` hygiene verification (confirming `styles/` and `channels/` intact, zero historical clutter, zero orphaned background processes).
   - Write and force-stage `handoff/20261222T214845-003-wz0q/architecture-implementer.txt` via `git add -f` before committing!

---

## 5. Runtime-Reality Verification Matrix (`{correct required outputs}` & Operational Budgets)

All verification MUST execute inside isolated temporary `PLATODOOM_HOME` / workspace directories — NEVER mutating `~/.platodoom/sessions/`, `~/.rsi/`, or `/Users/diesel/desktop/mycastle`, and leaving **zero** background processes open.

| Issue # | Runtime Verification Harness (No Synthetic Mock-Only Shortcuts) | Objectively Measurable `{correct required outputs}` | Budget |
|---|---|---|---|
| **1** | **Real `pty` + Live Loopback OpenAI `/v1` Server + Sanitized `omp/*.jsonl` Inspection:**<br>1. Turn 1 interrupted via bare `Esc` (`\x1b`) mid-CoT (before any final text) -> Turn 2 follow-up inspects actual `messages` sent to `/v1/chat/completions` (and `omp/*.jsonl` entries).<br>2. Turn `N` interrupted mid-text-stream.<br>3. Turn `N` interrupted mid-`toolCall` (verifying synthetic cancelled `toolResult` + closing `assistant` entry + `parentId` chain + zero auto-re-execution).<br>4. Repeated consecutive `Esc` interrupts.<br>5. Fallback path (`no omp/*.jsonl`) + `transcript.jsonl` `turn_cancelled` reconstruction. | • `[platodoom] Response interrupted (Esc).` emitted cleanly.<br>• `omp/*.jsonl` retains interrupted user prompt, contiguous `parentId` chain, closed `toolCall`/`toolResult` pairs, `model == "<synthetic>"`, `stopReason == "stop"`, verbatim `thinking` block, and non-empty `text` block with partial text or reasoning excerpt.<br>• Turn 2 request payload contains Turn 1 user prompt + interrupted partial context.<br>• Zero protocol/Jinja errors, zero auto-re-executed tools. | `<= 500 ms` terminal halt feedback |
| **2** | **Isolated Temp Home + Live Loopback `/v1` + `/health` Server:**<br>1. Warm server serving `qwen4-obliteratus-35b` on `79.25 GiB` VRAM (`sm_80`, stale disk/env label `"A100"`): launch bare `PlatoSession` / `cli.main` (no `-m`).<br>2. Explicit `-m qwen3.8-27b` against actively leased warm GPU vs unleased warm GPU.<br>3. Two concurrent live warm GPUs (verify deterministic priority selection).<br>4. No warm GPU live (clean default fallback to `qwen3.8-27b`). | • Bare launch adopts `qwen4-obliteratus-35b` with `0` `POST /v1/internal/switch-model` calls.<br>• `[platodoom] Warm-attached` count `== 1`.<br>• Banner, warm-attach notice, `/status`, and REPL prompt ALL contain exact identical `"A100-80GB High-RAM"` (and `"A100-40GB High-RAM"` on `39.50 GiB` server — `0` contradictions).<br>• Leased GPU untouched on explicit `-m`. | `< 1.0 s` warm attach latency |
| **3** | **Real `pty.openpty()` Subprocess REPL Tests:**<br>Send multi-word ASCII + UTF-8 (`café 🚀 日本語`) text, then send `\x1bb`, `\x1bf`, `\x1b[1;3D`, `\x1b[1;3C`, `\x1b[1;9D`, `\x1b[1;9C`, `\x1b\x7f`, `Home`/`End`, `Up`/`Down` history, bracketed paste `\x1b[200~hello\nworld\x1b[201~`, and long wrapped line edits across an 80-col PTY; verify submitted string and terminal byte stream. | • Zero echoed raw escape bytes (`[1;3D`, `[1;9C`, `^[b`, etc.) in PTY output.<br>• Exact edited UTF-8 string submitted on `Enter`.<br>• Accurate cursor column/wrap redraw with ANSI-colored prompt.<br>• Exact `termios` restored after exit/Ctrl+C.<br>• Non-TTY piped stdin works cleanly with zero raw control reads. | `< 100 ms` per keypress |
| **4** | **Real `pty.openpty()` Streaming + Idle REPL Tests:**<br>1. Stream slow CoT deltas -> send `Ctrl+O` (`\x0f`) mid-stream -> verify collapse indicator -> send `Ctrl+O` again -> verify full buffered CoT re-expanded -> verify generation finishes (NOT cancelled!).<br>2. At idle prompt with typed partial buffer (`"follow up"`), send `Ctrl+O` -> verify CoT toggles AND `"follow up"` buffer remains intact on `Enter`.<br>3. Verify `[y/a/n]` approval prompt and `Esc` interrupt remain unaffected.<br>4. Inspect `session.messages` and `transcript.jsonl`. | • Toggles cleanly between collapsed (`▸ Reasoning ... Ctrl+O to expand`) and expanded (`╭─ Reasoning ... ╰───`) both mid-stream and at prompt.<br>• Active generation NOT cancelled; typed prompt text NOT dropped.<br>• `100%` verbatim CoT preserved in `session.messages` & `transcript.jsonl`.<br>• `termios` unconditionally restored on exit/Ctrl+C. | `< 100 ms` toggle response |
| **5** | **Real `pty.openpty()` + Non-TTY `/clear` Tests:**<br>1. Complete Turn 1 -> run `/clear` in TTY -> capture raw PTY bytes and check disk + warm endpoint.<br>2. Run `/clear` on 0-turn empty chat.<br>3. Run `/clear` in non-TTY / scripted `input_fn`. | • Prior non-empty session saved on disk and listed in `/resume`; 0-turn `/clear` creates `0` empty stubs.<br>• TTY emits `\x1b[2J\x1b[3J\x1b[H` + fresh banner/welcome header.<br>• Non-TTY emits `0` `\x1b[2J` / `\x1b[3J` escapes.<br>• Warm endpoint & model retained (`0` reprovisioning, `0` evictions). | `< 200 ms` total `/clear` time |
| **7** | **Catalog Exhaustive Matrix + Live Loopback Switch/Provisioning Tests:**<br>1. Verify `resolve_multi_model_agent_allocation`, `verify_stack_vram_compatibility`, `resolve_hardware_stack`, `route_gpu_for_model_count`, and `read_gpu_routing_profile` agree 100% with `select_engine_and_artifact` across ALL 13 priority models × ALL 8 hardware tiers (specifically `qwen-122b-moe` on `A100` and `qwen3.8-27b`/`qwen-27b`/`qwen-35b-moe`/`r1-32b` on `T4`).<br>2. Unpinned offline `/model 13` from `qwen3.8-27b` (`A100`) -> switches to `G4`, reports `tier_transition` (NOT `[hot_swap]`), and `ensure_endpoint` passes `gpu_override=None`.<br>3. Explicitly pinned `/gpu A100` + `/model qwen4-35b-official` -> fails fast immediately with eligible tiers + `/gpu auto` hint.<br>4. Multi-model stack (`x = 2..3`) still enforces VRAM limits. | • `0` false `Insufficient GPU 1 memory` errors for any single-model `llama.cpp` hybrid path.<br>• `0` false-positive `[hot_swap]` messages on offline switches.<br>• Immediate `< 1.0 s` local rejection for genuinely incompatible pinned pairs. | `< 1.0 s` pre-flight check |
| **8** | **Real `pty.openpty()` Tests (0, 5, 25, and 120 Saved Sessions) for Both REPL `/resume` & CLI `platodoom --resume`:**<br>1. Open picker with 25 & 120 sessions -> count visible session rows per frame (`<= 10`).<br>2. Send `Down` × 14 -> verify viewport shifted, highlight updated, position indicator `15/25` shown -> press `Enter` -> verify session #15 resumed on active model/GPU.<br>3. Open picker -> press `Esc`, `q`, and `Ctrl+C` -> verify clean cancel + `termios` restored.<br>4. Verify narrow terminal (`60x20`) has zero row wrapping, corrupt session skipped with warning, parameterized `/resume latest` & non-TTY/`--json` unaffected. | • Strictly `<= 10` visible rows per frame.<br>• Smooth scroll across 120 sessions with active highlight & `Showing X–Y of N`.<br>• Exact highlighted session resumed on `Enter`; `Esc`/`q`/`Ctrl+C` cancels cleanly with restored `termios`.<br>• Zero regression in `test_fs019_skills_sandcastle_rsi_session.py`. | `< 50 ms` per keypress redraw |
| **9** | **Git Index, `.gitignore`, Bundle Parity & Packaging Verification:**<br>1. `git ls-tree --name-only HEAD` + `git status --ignored`.<br>2. `pytest -q` (full suite including `test_fs015_local_control_plane.py`, `test_fs010_writers_and_notebooks.py`, `test_batch_architecture_and_ui.py`, `test_omp_harness_rpc_cutover.py`, `test_rsi_pipeline_and_cli.py`).<br>3. `npm pack --dry-run`. | • `0` historical `wayfinder/20261204*..20261211*`, `handoff/20261204*..20261211*`, `assets/20261205*`, or root `functional_specification_*.md` tracked.<br>• `.gitignore` ignores `wayfinder/`, `handoff/`, `.sandcastle/`, `logs/`, scratch files.<br>• `RUNTIME_BUNDLE_MANIFEST` 100% identical (94 entries) across Python & MJS.<br>• `styles/` and `channels/` intact; `npm pack --dry-run` clean; full pytest suite passes 100%. | 100% pass rate |

