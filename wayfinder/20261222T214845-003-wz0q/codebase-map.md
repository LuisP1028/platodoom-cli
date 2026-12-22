# Codebase & Runtime Dataflow Map — `functional_specification_024.md`

**Run ID:** `20261222T214845-003-wz0q`  
**Branch:** `agent/codebase-mapper-20261222T214845-003-wz0q`  
**Authoritative Vocabulary:** [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261222T214845-003-wz0q/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)  
**Active Scope (per Blackboard seq `#1` Override):** **Issues #1–#5 & #7–#9 ONLY**.  
- **Explicitly Deferred:** **Issue #6 (Vision)** is superseded by `functional_specification_025.md` on the next run and is omitted from edit targets here.  
- **Out-of-Scope Modules Skipped:** `films*`, `channels*`, `styles/` internals, `web/`, `server/`, `notebooks/MiniMax_H3_*.ipynb`, and `/Users/diesel/desktop/mycastle` (except recording Issue #9 packaging/manifest coupling constraints for `styles/` and `channels/`).

---

## 1. Current Project Shape, Runtime Environment & Entry Points

### 1.1 Active Entry Points & Bootstrap Flow
1. **Node.js Global CLI Launcher (`bin/platodoom.mjs`, 441 lines):**
   - Resolves `pkgRoot` (`..` from `bin/platodoom.mjs`), computes a 16-char SHA-256 `RUNTIME_BUNDLE_MANIFEST` digest (`computeSourceDigest`, L114–L130), and syncs strictly the manifest files into `<cwd>/.platodoom/runtime/` (`bootstrapLocalPlatodoomRuntime`, L132–L278).
   - Auto-creates `<cwd>/.platodoom/{sessions,leases,cache/responses,standby}` (`0o700`), `<cwd>/.platodoom/config.json` (`0o600`), and appends `.platodoom/` to `<cwd>/.git/info/exclude`.
   - Selects managed Python at `~/.platodoom/venv/bin/python3` (falling back to `/opt/anaconda3/bin/python`, `python3`, `python`, verifying `import yaml, pydantic`) and spawns `python3 -m platodoom.cli <argv>` with `PLATODOOM_HOME`, `PLATODOOM_USER_HOME`, `PLATODOOM_HOME_IS_WORKSPACE`, `PLATODOOM_WORKSPACE_HOME`, `PLATODOOM_RUNTIME_ROOT`, and `PYTHONPATH`.
2. **Programmatic Node Export (`src/index.mjs`, 180 lines):**
   - Wraps `bin/platodoom.mjs` via `runPlatoCli`, `loadModelCatalog`, `resolvePlatoConfig`, `savePlatoConfig`.
3. **Python CLI Dispatcher (`platodoom/cli.py`, 1400 lines):**
   - `main(argv)` (L695–L1364) dispatches subcommands (`skills`, `sandcastle`, `rsi`, `standby`, `films`, `web-api`, `batch`, `watchdog`, `auth`, `models`, `sessions`/`history`, `config`, `init`, `swarm`, `cache-model`), handles `--resume` picker (`L971–L1021`), constructs `PlatoSession(**session_kwargs)` (`L1055–L1085`), runs fallback `session.try_attach_warm_endpoint(...)` (`L1094–L1108`), executes one-shot `-p/--prompt` (`L1123–L1362`), or enters `run_interactive_repl(session)` (`L1364`).
   - Terminates via `fast_non_hanging_exit(code)` (`L27–L55`) using `os._exit` after ephemeral artifact cleanup and goodbye output.
4. **Interactive Terminal REPL (`platodoom/repl.py`, 2689 lines):**
   - Renders startup UTF-8 truecolor/256-color banner (`render_startup_ascii_banner`, L333–L419), compact welcome header (`render_compact_top_left_welcome`, L1417–L1488), dynamic prompt (`format_repl_prompt`, L1164–L1173), `/model` table, `/resume` picker (`format_resume_picker`, L1224–L1262), `_InteractiveEscWatcher` (`L1562–L1779`), `read_approval_line` (`L1782–L1879`), and `run_interactive_repl` (`L1968–L2689`).
5. **Session & Control-Plane Engine (`platodoom/session.py`, 7665 lines):**
   - `PlatoSession` manages conversation state, persistence, warm-GPU discovery/adoption, model switching, slash commands, lease heartbeats, pre-turn endpoint recovery, and `omp` turn orchestration.
6. **Agent Harness Adapter (`scripts/omp_qwen_adapter.py`, 6438 lines):**
   - Runs persistent `OmpRpcSession` (`L3493–L4808`) and one-shot `run_omp_turn` (`L4811–L6265`) over `omp --mode rpc-ui` / `omp`, manages `<session_dir>/omp/*.jsonl` session persistence, and runs `_sanitize_omp_session_jsonl_after_cancel` (`L3160–L3327`).
7. **Catalog SSOT (`platodoom/catalog.py`, 8419 lines):**
   - Holds `GPU_TIER_SPECS` (`L323–L458`), `BUILTIN_MODEL_CATALOG`, `select_engine_and_artifact` (`L4627–L5124`), `verify_vram_compatibility` (`L5259–L5350`), `verify_stack_vram_compatibility` (`L5689–L5860`), `resolve_multi_model_agent_allocation` (`L5968–L6274`), and `resolve_hardware_stack` (`L6277–L6375`).
8. **Colab Provisioning & Live Server (`scripts/provision_colab_serving.py`, 8173 lines; `curation/api_client.py`, 3503 lines; `curation/colab_server.py`, 7266 lines):**
   - `curation/api_client.py`: `route_gpu_for_model_count` (`L377–L640`), `route_gpu_for_multi_model_agents` (`L643–L794`), `probe_colab_health` (`L1394–L1458`), `probe_colab_qwen_endpoint` (`L1492–L1980`).
   - `scripts/provision_colab_serving.py`: `read_gpu_routing_profile` (`L1662–L1785`), `discover_warm_colab_endpoints` (`L6342–L6691`), `_extract_candidate_hardware_info` (`L6211–L6281`), `_extract_live_probe_model_metadata` (`L688–L804`), `ensure_colab_serving_endpoint` (`L6878–L7820`).
   - `curation/colab_server.py`: `classify_gpu_tier` (`L487–L511`), `BatchedQwen35ServingEngine` (`L5180+`), `/v1/models` (`L6624–L6674`), `/health` (`L6680–L6750`), `/v1/internal/switch-model` (`L5750–L6135`, `L6869+`).
9. **Multi-GPU Lease Registry (`platodoom/leases.py`, 1159 lines):**
   - Atomic `flock(LOCK_EX)` per-endpoint JSON lease records under `<platodoom_home>/leases/<sha24>.json`.
10. **Hermetic Bundle Parity (`platodoom/bundle.py`, 448 lines & `bin/platodoom.mjs`):**
    - `RUNTIME_BUNDLE_MANIFEST` must stay 100% byte-identical in order and membership between `platodoom/bundle.py:29–118` and `bin/platodoom.mjs:15–104` (enforced by 3 separate test suites).

### 1.2 Empirically Verified Local Python & Terminal Runtime Facts
- Both system Python (`/opt/homebrew/opt/python@3.14/bin/python3.14`) and managed venv (`/Users/diesel/.platodoom/venv/bin/python3`) run **Python 3.14.7** whose stdlib `readline` links against **Apple `libedit`** (`Importing this module enables command line editing using libedit readline.`).
- Neither `readline` nor `prompt_toolkit` is currently imported anywhere in `platodoom/`. `requirements.txt` contains only 10 packages (`selenium`, `webdriver-manager`, `PyYAML`, `pydantic`, `httpx`, `google-genai`, `Pillow`, `numpy`, `scipy`, `google-cloud-storage`).

### 1.3 Tracked Root Clutter Audit (Issue #9)
`git ls-tree --name-only HEAD` currently exposes **27 top-level entries**, including:
- `wayfinder/`: **36 tracked files** across 6 historical run dirs (`20261204T185859-592-vnt0`, `20261204T232705-789-ylm1`, `20261205T005125-926-f9wu`, `20261207T203601-005-c2mz`, `20261208T004811-059-ljfh`, `20261211T203158-237-we6y`). Not in `package.json` `"files"`, not in `RUNTIME_BUNDLE_MANIFEST`.
- `handoff/`: **52 tracked files** across the same 6 historical run dirs. Not in `package.json`, not in `RUNTIME_BUNDLE_MANIFEST`.
- `assets/`: **7 tracked files** inside a single historical run dir (`assets/20261205T005125-926-f9wu/*`). Not in `package.json`, not in `RUNTIME_BUNDLE_MANIFEST` (note: live web assets live under `web/assets/`, and CLI logo/ANSI assets live under `platodoom/assets/`).
- Root `functional_specification_*.md`: **7 tracked files** (`003`, `004`, `005`, `006`, `007`, `010`, `024`). Not in `package.json`, not in `RUNTIME_BUNDLE_MANIFEST`.
- `.gitignore` (18 lines): currently lacks `wayfinder/`, `handoff/`, `.sandcastle/`, `logs/`, and `functional_specification_*.md` (or scratch patterns).
- `styles/` (3 files) and `channels/` (1 file): **actively coupled** at runtime, listed in `package.json` `"files"`, listed in `RUNTIME_BUNDLE_MANIFEST` (both `platodoom/bundle.py` and `bin/platodoom.mjs`), and explicitly asserted by `tests/test_fs010_writers_and_notebooks.py:955–969`. Per Blackboard seq `#1`, do **not** relocate `styles/` or `channels/`.
- `README.md` (71 lines): still states `"List all 14 open-source Qwen & DeepSeek models"` (L44) and documents legacy `/model` examples without reflecting Qwen4/current CLI features or cleaned root structure.

---

## 2. End-to-End Runtime Dataflow, Persistence & Defect Root Causes

### 2.1 Local Storage & State Layout
| Store Path | Permissions | Written By | Read By |
|---|---|---|---|
| `<platodoom_home>/config.json` | `0o600` | `platodoom/config.py`, `bin/platodoom.mjs`, `platodoom/bundle.py` | `resolve_platodoom_config` (`config.py`), `cli.py`, `session.py` |
| `<platodoom_home>/sessions/<slug>/session.json` | `0o600` | `PlatoSession.save_state()` (`session.py:2012`) | `list_saved_sessions()`, `load_saved_session_payload()` |
| `<platodoom_home>/sessions/<slug>/messages.json` | `0o600` | `PlatoSession.save_state()` | `load_saved_session_payload()`, `resume_conversation()` |
| `<platodoom_home>/sessions/<slug>/transcript.jsonl` | `0o600` | `PlatoSession.append_transcript_event()` (`session.py:2132`) | `_reconstruct_messages_and_meta_from_transcript()`, `platodoom/rsi/extract.py`, `platodoom/rsi/filter.py` |
| `<platodoom_home>/sessions/<slug>/omp/*.jsonl` | `0o600` | `omp --mode rpc-ui`, `_sanitize_omp_session_jsonl_after_cancel()` | `omp --continue`, `platodoom/rsi/extract.py` (preferred source) |
| `<platodoom_home>/sessions/<slug>/endpoint.json` | `0o600` | `register_colab_qwen_endpoint()`, `PlatoSession.save_state()` | `discover_warm_colab_endpoints()`, `resume_conversation()` |
| `<platodoom_home>/leases/<sha24>.json` | `0o600` | `platodoom/leases.py` (`acquire_lease`, `try_claim_idle_gpu_for_switch`, `heartbeat_lease`, `rebind_session_lease`, `release_lease`, `migrate_endpoint_leases`) | `discover_warm_colab_endpoints()`, `PlatoSession`, `cli.py` |
| `<platodoom_home>/standby/endpoint.json` | `0o600` | `platodoom/standby.py` | `discover_warm_colab_endpoints()` |
| `<project_root>/.sandcastle/colab_qwen_endpoint.json` | `0o600`/`0o644` | `scripts/provision_colab_serving.py` | `discover_warm_colab_endpoints()`, `PlatoSession._workspace_has_active_endpoint_record()` |

---

### 2.2 Issue #1 — Conversation Context Loss After `Esc` Interrupt

#### Current Execution Dataflow on `Esc`
1. During a turn in `platodoom/repl.py:2540–2616`, `_InteractiveEscWatcher` (`L1562–L1779`) runs in POSIX cbreak mode. On standalone `0x1B` (`Esc`, disambiguated over `35 ms`), `_trigger_esc_cancel()` sets `cancel_event` with `cancel_reason="esc"`.
2. In `scripts/omp_qwen_adapter.py`:
   - **Persistent RPC path (`OmpRpcSession._run_turn_locked`, L4685–L4695):** sends `{"type": "abort"}`, terminates the worker via `self._close_locked(grace_sec=0.3)`, and calls:
     ```python
     _sanitize_omp_session_jsonl_after_cancel(session_dir, cancelled_prompt=eff_prompt)
     ```
   - **One-shot/fallback path (`run_omp_turn` -> `_execute_omp_attempt`, L5941–L5942):** terminates process tree + PGID orphans and calls the exact same `_sanitize_omp_session_jsonl_after_cancel(session_dir, cancelled_prompt=eff_prompt)`.
3. **Root Cause 1 — Destructive Rollback in `_sanitize_omp_session_jsonl_after_cancel` (`scripts/omp_qwen_adapter.py:3160–3240`):**
   - Defaults to `prune_aborted_turn: bool = True`.
   - Finds `last_user_idx` in the newest `<session_dir>/omp/*.jsonl`, checks `has_completed_reply` (`stopReason == "stop"` with non-empty text and no tool calls) and `prompt_matches`.
   - Because `if (not has_completed_reply) or prompt_matches:` is **always True** on mid-turn `Esc` cancellation, lines `3237–3240` execute:
     ```python
     parsed_entries = parsed_entries[:last_user_idx]
     valid_raw_lines = valid_raw_lines[:last_user_idx]
     ```
   - **Result:** The interrupted user prompt AND any partial reasoning (`thinking` blocks) or partial streamed text are **permanently deleted** from `omp/*.jsonl`. On Turn 1 interruption, `omp/*.jsonl` is truncated down to ONLY the `{"type": "session"}` header (0 messages!). Yet because the `.jsonl` file still exists on disk, `has_prior_omp_session` in `platodoom/session.py:7032` evaluates to `True`, causing Turn 2 to launch `omp --continue` against an **empty** session with zero prior context!
   - Furthermore, when `omp` is SIGKILLed mid-CoT before writing an assistant entry to `.jsonl`, even without pruning, the `.jsonl` may end with a bare `user` entry (no closing `assistant` message), or an assistant entry containing an unclosed `toolCall` (note: lines `3242–3304` *already* synthesize cancelled `toolResult` frames for orphaned `toolCall` IDs, which is the right protocol-safety mechanism to preserve!).
4. **Root Cause 2 — Parallel Skipping in Fallback Context Reconstruction (`platodoom/session.py:7057–7085`):**
   - In `PlatoSession.run_turn`, when `not has_prior_omp_session and not rpc_worker_alive and len(self.messages) > 1`:
     - Lines `7066–7077` explicitly skip every `(user, assistant)` pair where `nxt.get("interrupted") is True`, and skip any message with `pm.get("interrupted") is True`.
     - Even if not skipped, line `7078` reads only `pm.get("content")` and ignores `pm.get("reasoning_content")`, which is where all surfaced CoT lives when `Esc` is pressed before final answer tokens!
5. **Secondary Gap in Transcript Recovery (`platodoom/session.py:958–1097`):**
   - `run_turn` (`L7252–L7277`) appends `{"role": "assistant", "content": interrupted_content, "interrupted": True, "reasoning_content": reas_txt, "reasoning_steps": reas_steps}` to `self.messages` and writes `{"event": "turn_cancelled", ...}` to `transcript.jsonl`.
   - `_reconstruct_messages_and_meta_from_transcript` (`L1026–L1060`) handles `user_message`, `assistant_message`, and `tool_result`, but ignores `event == "turn_cancelled"`, dropping interrupted partial assistant content/reasoning if `messages.json` is ever rebuilt from `transcript.jsonl`.
6. **Existing Conflicting Test Contract:**
   - `tests/test_fs020_cli_omp_remediation.py:347–378` (`test_err20_04_esc_jsonl_rollback_and_aborted_wakeup_suppression`) explicitly asserts that `_sanitize_omp_session_jsonl_after_cancel` deletes `u2` and `a2` (`assert [e["id"] for e in repaired] == ["sess1", "u1", "a1"]`). That test implements the exact `ERR-20-04` rollback behavior that caused FS-024 Issue #1 and must be updated alongside the fix to verify **context preservation + protocol closure** (closing dangling `toolCall` IDs, recording interrupted assistant partial text/reasoning summary so the interrupted turn neither vanishes nor auto-re-executes).

---

### 2.3 Issue #2 — Warm-GPU Default-Model Reversion, Duplicate Notice & Contradictory GPU Labels

#### Sub-Defect 2A: Bare Startup Reverts to Default Model Instead of Adopting Warm GPU's Active Model
- **Trace:**
  1. `platodoom/cli.py:1036–1039`: On bare `platodoom` (no `-m`), `selected_model = "qwen3.8-27b"` and `model_explicit = False`. Passed to `PlatoSession(model_alias=selected_model, model_explicit=False, no_colab=False, ...)`.
  2. `platodoom/session.py:1959` (`PlatoSession.__init__`) calls:
     ```python
     self.try_attach_warm_endpoint(self.active_model, allow_inplace_switch=False, probe_timeout_sec=0.65)
     ```
     (Similarly on `--resume` at `L1948`.)
  3. `platodoom/session.py:3227–3231` (`try_attach_warm_endpoint`):
     ```python
     eff_model = str(target_model or self.active_model).strip()
     is_active_alias = eff_model.lower() in ("active", "selected") or (
         self._no_colab and not self._model_explicit and target_model is None
     )
     ```
     **Bug:** `is_active_alias` requires `self._no_colab` AND `target_model is None`! When bare `platodoom` runs (`_model_explicit=False`, `_no_colab=False`), `__init__` passes `target_model=self.active_model` (`"qwen3.8-27b"`), so `is_active_alias` is **`False`**.
  4. `discover_warm_colab_endpoints` therefore searches strictly for `target_model="qwen3.8-27b"` instead of `"active"`.
     - If the warm GPU is serving `qwen4-obliteratus-35b` (or any non-default model): `__init__` (`allow_inplace_switch=False`) returns `None`; then `cli.py:1102` calls `try_attach_warm_endpoint(allow_inplace_switch=True)` which **again** has `is_active_alias=False`, gets `match_type="compatible_warm_switch"`, and evicts the warm GPU's active model back to `qwen3.8-27b` (or skips it if actively leased)!
  5. Same `_no_colab`-only gate repeats at `session.py:3474` (`ensure_endpoint`), `session.py:3599` (`ensure_endpoint` fallback), and `session.py:6654` (`_recover_or_classify_endpoint`).
  6. Note in `scripts/provision_colab_serving.py:6445–6522` (`discover_warm_colab_endpoints`): wildcard `"active"` (`is_active_model_wildcard`) ALREADY works properly — sets `expected_probe_target = None`, probes `/v1/models`, extracts the live served model via `_extract_live_probe_model_metadata(pr, target_model)`, and returns `match_type="exact_model_loaded"` in `< 1.0 s`!
     - **Important nuance in `discover_warm_colab_endpoints` (`L6468–L6523`):** currently uses `as_completed(future_map)` and returns immediately on whichever future finishes first, which is non-deterministic when multiple warm GPUs are live concurrently. Deterministic priority selection (workspace/session affinity or freshest heartbeat among healthy endpoints) should be honored when multiple warm GPUs exist.
     - **Important nuance in `session.py:3301`:** when adopting an active warm model (including multi-model stacks or HF IDs), prefer the live served model from `probe["models"]` / `_extract_live_probe_model_metadata` over any stale disk `cand["active_model"]`, and preserve `self.resident_models` without evicting co-resident stack models.

#### Sub-Defect 2B: Duplicate `[platodoom] Warm-attached as borrower...` Notice
- **Trace:**
  1. `PlatoSession._adopt_warm_endpoint_record` (`session.py:3191`) is the sole emitter of `[platodoom] Warm-attached as ...`, appending to `self.lifecycle_notices` via `_emit_lifecycle_notice` (`session.py:2805–2823`).
  2. `_emit_lifecycle_notice` performs **zero deduplication** (`self.lifecycle_notices.append(cleaned)`), and startup invokes `try_attach_warm_endpoint` across **three sequential phases**:
     - Phase 1: `PlatoSession.__init__` (`session.py:1948` / `1959`, `allow_inplace_switch=False`)
     - Phase 2: `platodoom/cli.py:1102` (`if session.endpoint_url is None: session.try_attach_warm_endpoint(allow_inplace_switch=True)`)
     - Phase 3: `platodoom/repl.py:2023` (`if not session.endpoint_url: session.try_attach_warm_endpoint(allow_inplace_switch=True)`)
  3. In `try_attach_warm_endpoint` (`session.py:3371–3419`), during `compatible_warm_switch`, `_adopt_warm_endpoint_record(...)` is called **before** `self.switch_model(...)` runs — unconditionally pushing Notice #1 (`Warm-attached...`) into `self.lifecycle_notices`. If `switch_model` fails/retries or `repl.py:2023` re-runs `try_attach_warm_endpoint`, `_adopt_warm_endpoint_record` pushes an identical Notice #2; then `repl.py:2031–2032` drains and prints **both** identical lines back-to-back!
  4. Additionally, if any caller constructs `PlatoSession` with `consumer_type != "cli"` (so `_defer_lifecycle_stderr=False`) and later enters `run_interactive_repl`, `_emit_lifecycle_notice` both prints to `stderr` immediately AND appends to `self.lifecycle_notices`, causing `repl.py:2032` to print it a second time.

#### Sub-Defect 2C: Contradictory GPU Hardware Labels (`A100-40GB High-RAM`, `A100-80GB`, `A100`) on the Same Live Endpoint
- **Trace (Three Compounding Bugs):**
  1. **Stale Disk Tier vs. Live Probe Tier Split in `compatible_warm_switch` (`provision_colab_serving.py:6640–6655` & `session.py:3371–3377`):**
     - On `model_mismatch`, `curation/api_client.py:1697–1725` returns early **without** top-level `live_fields` (`gpu_tier`, `vram_total_gib`).
     - `discover_warm_colab_endpoints` (`L6561–L6574`) skips `/health` whenever `has_disk_hw` is `True` and does NOT call `_extract_live_probe_model_metadata` in the `compatible_warm_switch` branch, so `cand["gpu_tier"]` keeps the stale disk value (e.g., `"A100-80GB"`).
     - `session.py:3371` emits `[platodoom] Warm-attached ... gpu: A100-80GB` **before** `switch_model` probes `/v1/models`; then `switch_model` (`L4676`) ingests `post_probe_payload` (`gpu_tier: "A100"`), mutating `self.gpu_tier` to `"A100"` *after* the notice was already buffered with `"A100-80GB"`.
  2. **Generic Colab `"A100"` Overwriting Physical VRAM-Derived `"A100-80GB"` (`session.py:2980–2995` & `provision_colab_serving.py:6211–6281`):**
     - `GPU_TIER_SPECS["A100-80GB"]["colab_gpu_type"]` is `"A100"` (`catalog.py:415`), because Colab notebook metadata uses `"A100"` for both 40GB and 80GB.
     - `_ingest_live_telemetry` (`session.py:2980–2995`) blindly trusts `payload.get("gpu_tier") or payload.get("gpu_type") or payload.get("colab_gpu_type")` **without** reconciling against measured `vram_total_gib` (`~79.25 GiB` -> `A100-80GB` vs `~39.50 GiB` -> `A100`) and `compute_capability`/`accelerator_name`!
     - Similarly, `_extract_candidate_hardware_info` (`provision_colab_serving.py:6211–6281`) ONLY classifies from `vram_val` when `norm_tier is None` (`L6259`). If `record` has `"colab_gpu_type": "A100"` (or stale `"gpu_tier": "A100"`) alongside `"vram_total_gib": 79.25`, it returns `("A100", 79.25)` instead of `("A100-80GB", 79.25)`!
     - And `curation/colab_server.py:7093` sets `_hw_tier = str(_g.get("detected_tier") or os.environ.get("PLATODOOM_GPU") or "T4")`, while `BatchedQwen35ServingEngine.__init__` (`L5222`) accepts `gpu_tier` verbatim without verifying consistency with `total_vram_gb`.
  3. **Inconsistent Label Formatting Across UI Surfaces (`platodoom/repl.py` & `platodoom/session.py`):**
     - Welcome banner (`repl.py:1423`) renders `GPU_TIER_SPECS[norm_gpu]["display_label"]` -> `"A100-40GB High-RAM"` for `gpu_tier="A100"`.
     - Warm-attach notice (`session.py:3192`) renders raw `self.gpu_tier` -> `"A100"` (or stale `"A100-80GB"`).
     - REPL prompt (`repl.py:1170`) renders raw `session.gpu_tier` -> `"A100"`.
     - `/status` (`session.py:5678`) renders `GPU_TIER_SPECS[self.gpu_tier]["display_label"]` -> `"A100-40GB High-RAM"`.
     - Even on a genuine 40GB A100, the banner says `A100-40GB High-RAM` while the prompt says `A100`!

---

### 2.4 Issue #3 — `Alt+Arrows` (`Option+Left` / `Option+Right`) Cursor Navigation Corruption

- **Current Input Path:**
  - `platodoom/repl.py:1975` sets `read_line = input_fn or input`, and the REPL main loop (`L2182`) calls `line = read_line(prompt_prefix)` directly with `prompt_prefix = format_repl_prompt(session)` (`L1164–L1173`).
  - `format_repl_prompt` embeds raw ANSI SGR color escapes (`\033[1;38;2;...m` / `\033[38;5;...m` / `\033[0m`) directly in the prompt string **without** readline non-printing escape delimiters (`\001`...`\002`) or custom ANSI-width cursor accounting.
  - Because `readline` is never imported/configured and macOS Python links against Apple `libedit` (which does not map xterm/iTerm2/Ghostty/Warp/Kitty/Alacritty/VS Code CSI sequences `\x1b[1;3D`, `\x1b[1;3C`, `\x1b[1;9D`, `\x1b[1;9C`, `\x1bb`, `\x1bf`, `\x1b[3~`, bracketed paste `\x1b[200~...\x1b[201~` consistently), pressing `Option+Left`/`Option+Right` echoes raw escape bytes, triggers Option dead-key/character artifacts, or drifts cursor columns when editing/wrapping.
- **Secondary Text Prompts Affected:**
  - `/model` choice prompt (`repl.py:2249`), startup model/access prompts (`repl.py:865`, `L905`), `read_approval_line` (`repl.py:1782`, which intentionally ignores arrow keys during `[y/a/n]`).
- **Critical Compatibility Requirement:**
  - Must remain 100% transparent to non-TTY / piped stdin and injected `input_fn` callbacks used by unit tests (e.g., `run_interactive_repl(session, input_fn=...)`).
  - Must handle multi-byte UTF-8 characters (codepoint/grapheme boundaries, display widths via `unicodedata.east_asian_width` / combining marks), bracketed paste (`\x1b[200~...\x1b[201~`), line wrapping across terminal width (`get_raw_terminal_size()`), history (`Up`/`Down`), `Left`/`Right`, `Home`/`End`/`Ctrl+A`/`Ctrl+E`, `Backspace`/`Delete`/`Alt+Backspace`/`Ctrl+W`/`Ctrl+U`/`Ctrl+K`, and **`Ctrl+O` (`0x0F`)** for Issue #4!

---

### 2.5 Issue #4 — Missing `Ctrl+O` Shortcut to Expand/Collapse Agent Chain of Thought (CoT)

- **Current Streaming & Key-Handling Path:**
  - During active turn execution (`platodoom/repl.py:2536–2616`):
    - `_InteractiveEscWatcher._watch_loop` (`L1741–L1779`) reads bytes in POSIX cbreak mode and **only** acts on `ch == b"\x1b"`. Pressing `Ctrl+O` (`b"\x0f"`) is silently discarded.
    - `_stream_printer` (`L2044–L2177`) prints `reasoning_delta` (`L2105–L2114`), `thinking`/`reasoning` (`L2096–L2103`), and inline `<think>...</think>` (`L2053–L2075`) unconditionally to `sys.stdout` / `output_fn`.
    - `stream_state["thinking_buffer"]` (`L2041`) is initialized and cleared but never populated for `reasoning_delta` / `thinking` / `reasoning` events.
  - Between turns (`platodoom/repl.py:2180–2184`):
    - `read_line(prompt_prefix)` has no `Ctrl+O` keybinding and the REPL keeps no record of the latest turn's reasoning block(s) to re-render on expand/collapse.
- **Downstream CoT Preservation Invariant (Verified in `platodoom/session.py` & `platodoom/rsi/`):**
  - `PlatoSession.run_turn` (`session.py:7234–7277`) persists `reasoning_content` and `reasoning_steps` from `omp_res` (and `omp` writes full `thinking` blocks into `<session_dir>/omp/*.jsonl`) independently of REPL stdout rendering.
  - `platodoom/rsi/extract.py:476, 916` and `platodoom/rsi/filter.py:408, 1449, 1665` depend on `100%` verbatim CoT remaining intact in `omp/*.jsonl` and `transcript.jsonl`. Because CoT collapse/expand is strictly a REPL display-layer state in `platodoom/repl.py`, persisting full CoT requires zero weakening of session/transcript logging.
- **Interaction Safety:**
  - `Ctrl+O` MUST NOT trigger `cancel_event`, MUST NOT interrupt generation, MUST pause cleanly during `[y/a/n]` approval prompts (`esc_watcher.pause()`/`resume()`), MUST remain inactive in non-TTY / `--json` / one-shot modes, and MUST always restore `termios` attributes on exit/Ctrl+C/exception.

---

### 2.6 Issue #5 — `/clear` Resets Conversation Without Wiping the Terminal Screen

- **Current Dataflow:**
  1. User types `/clear` in `run_interactive_repl` (`platodoom/repl.py:2204–2532`).
  2. There is **no** `elif cmd_root == "/clear":` branch in `platodoom/repl.py`, so `/clear` falls through to `else:` (`L2513`) -> `session.handle_slash_command("/clear")` (`platodoom/session.py:5904–5922`) -> `session.clear_conversation()` (`session.py:2713–2764`).
  3. `clear_conversation()` already implements the exact state contract cleanly:
     - If `self._has_user_turns()`: ensures clean human-readable title, calls `self.start_new_conversation()` (which saves prior session, creates new slug, rebinds active lease via `rebind_session_lease`, closes `omp` RPC worker, keeps `endpoint_url`/`active_model`/`gpu_tier` untouched with 0 reprovisioning).
     - If `0` prior turns: resets `self.messages`, `turn_count`, `title`, and `omp` RPC worker in place without writing an empty junk directory.
  4. `repl.py:2520–2521` simply prints `slash_res["output"]` inline below the prior chat — **never** wiping the terminal viewport and **never** redrawing the fresh-chat header!
- **Existing Reusable Components:**
  - `render_startup_ascii_banner()` (`repl.py:333`) and `render_compact_top_left_welcome(session)` (`repl.py:1417`).
  - TTY guard: emit ANSI viewport+scrollback clear (`\033[2J\033[3J\033[H`) + fresh header ONLY when running in an interactive TTY (`input_fn is None and sys.stdout.isatty()`), keeping non-TTY / piped / `--json` / scripted tests free of stray escape codes.
  - Also reset REPL-local CoT display state (e.g., last turn's reasoning buffer for Issue #4) when `/clear` runs.

---

### 2.7 Issue #7 — Legacy Client-Side VRAM Gate Rejecting `llama.cpp` Hybrid Offload, Stale Tier Carryover & False-Positive `[hot_swap]`

#### Empirically Verified End-to-End Failure Trace
1. **Split-Brain Validation Across Three Catalog Functions:**
   - **Authoritative Dual-Engine Selector (`platodoom/catalog.py:4627`, `select_engine_and_artifact`):** Checks vLLM variants first (Step 3.1), then `llama.cpp` GGUF hybrid offload (`est_tot <= vram + host_ram - 6.0`, Step 3.2), then online-quantized vLLM (Step 3.3). Used by `verify_vram_compatibility` (`catalog.py:5259`), which `PlatoSession.switch_model` (`session.py:4193`) calls.
   - **Legacy VRAM-Only Gate #1 (`platodoom/catalog.py:5968`, `resolve_multi_model_agent_allocation`):** Called by `curation/api_client.py:476` (`route_gpu_for_model_count`) -> `scripts/provision_colab_serving.py:1716` (`read_gpu_routing_profile`) -> `scripts/provision_colab_serving.py:6963` (`ensure_colab_serving_endpoint`) -> `platodoom/session.py:3656` (`PlatoSession.ensure_endpoint`)!
     - Looks up ONLY `resolve_model_precision_variant(...)` (vLLM safetensors weights) and enforces `total_w <= (avail_mem - 1.5)` (`catalog.py:6056`), **never** consulting `select_engine_and_artifact` or `llama.cpp` hybrid offload even for solo (`x_active == 1`) allocations!
   - **Legacy VRAM-Only Gate #2 (`platodoom/catalog.py:5689`, `verify_stack_vram_compatibility` & `L6277`, `resolve_hardware_stack`):** Called by `curation/api_client.py:497` and `scripts/provision_colab_serving.py:7010` for solo/stack resolution. Likewise enforces `total_weights_gb <= (avail_mem - 1.5)` (`L5753`) using vLLM weights only, rejecting solo (`x = 1`) `llama.cpp` hybrid models!
   - **Catalog Tier List Omission (`platodoom/catalog.py:654` vs `L1006–L1816`):** `_compute_supported_hardware_tiers(variants, gguf_artifacts=None)` already supports GGUF hybrid tiers, yet **zero** catalog entries in `BUILTIN_MODEL_CATALOG` pass `gguf_artifacts` to it (e.g., `qwen-122b-moe` at `L1702` omits `gguf_artifacts`, excluding `A100` from `supported_hardware_tiers`).
2. **Empirically Probed Discrepancy Matrix (All `PRIORITY_TEXT_MODELS` × All GPU Tiers):**
   Running `select_engine_and_artifact` vs. `resolve_multi_model_agent_allocation` & `resolve_hardware_stack(..., stack_preset='solo')` against live `platodoom/catalog.py` yields **5 failing `(tier, model)` pairs** (all 4 cited in FS-024 + `r1-32b` on `T4`):
   | Tier | Model Alias | `select_engine_and_artifact` | `resolve_multi_model_agent_allocation` & `resolve_hardware_stack` |
   |---|---|---|---|
   | `A100` (39.5 GiB) | `qwen-122b-moe` | **OK:** `llama.cpp` (`hybrid_gpu_cpu_offload`) | **FAILS:** `Insufficient GPU 1 memory on A100 ... require 67.65 GiB weights` |
   | `T4` (15.0 GiB) | `qwen3.8-27b` | **OK:** `llama.cpp` (`hybrid_gpu_cpu_offload`) | **FAILS:** `Insufficient GPU 1 memory on T4 ... require 17.90 GiB weights` |
   | `T4` (15.0 GiB) | `qwen-27b` | **OK:** `llama.cpp` (`hybrid_gpu_cpu_offload`) | **FAILS:** `Insufficient GPU 1 memory on T4 ... require 17.50 GiB weights` |
   | `T4` (15.0 GiB) | `qwen-35b-moe` | **OK:** `llama.cpp` (`hybrid_gpu_cpu_offload`) | **FAILS:** `Insufficient GPU 1 memory on T4 ... require 17.70 GiB weights` |
   | `T4` (15.0 GiB) | `r1-32b` | **OK:** `llama.cpp` (`hybrid_gpu_cpu_offload`) | **FAILS:** `Insufficient GPU 1 memory on T4 ... require 16.80 GiB weights` |
3. **Stale GPU Tier Carryover on Unpinned `/model` Switches:**
   - In `PlatoSession.switch_model` (`session.py:4205–4576`), when `self.endpoint_url is None` (no live GPU yet) and `self._explicit_gpu_requested is False`:
     - Because `vram_check["compatible"]` is `True` for `qwen-122b-moe` on `A100`, `next_gpu_tier` remains the carried-over `self.gpu_tier` (`"A100"` from `qwen3.8-27b`) instead of adopting the new model's `preferred_gpu` (`"G4"`).
   - Then `PlatoSession.ensure_endpoint` (`session.py:3625`) unconditionally passes `"gpu_override": self.gpu_tier` (instead of `self.gpu_tier if self._explicit_gpu_requested else None` or the new model's preferred tier), causing `read_gpu_routing_profile` (`provision_colab_serving.py:1697`) to treat the stale carried-over `"A100"` as a hard `explicit_override`!
   - Also in `handle_slash_command("/gpu <tier>")` (`session.py:5817–5852`): explicitly setting `/gpu <tier>` does **not** set `self._explicit_gpu_requested = True`, and `/gpu auto` is rejected as an invalid tier (so users cannot unpin a tier cleanly either).
   - Also when `self._explicit_gpu_requested is True` and the user switches to a model genuinely incompatible with the pinned tier (e.g., `qwen4-35b-official` on pinned `A100-40GB`), `switch_model` (`L4544–L4556`) currently silently rewrites `next_gpu_tier = preferred_gpu` instead of rejecting immediately when a tier was explicitly pinned (or clarifying the required tier transition truthfully).
4. **False-Positive `[hot_swap]` Confirmation (`session.py:4205–4206, 5294`):**
   - `switch_model` initializes `transition_mode = "hot_swap"` unconditionally (`L4205`) even when `switch_target_ep` is `None` (no live endpoint connected, so zero hot-swap happened!).
   - `handle_slash_command("/model ...")` (`L5294`) then prints `Switched model: ... [hot_swap, gpu=A100, messages_preserved=1]` even though no live switch occurred (should report e.g. `pending_provision` / `deferred` / `tier_transition` truthfully when `self.endpoint_url is None`, and only `hot_swap` when a live endpoint actually executed `/v1/internal/switch-model`).
5. **Minor Latent Bug Noted in `scripts/provision_colab_serving.py:6624`:**
   - `discover_warm_colab_endpoints` calls `verify_stack_vram_compatibility(stack_models, available_vram_gb=cand_vram, active_gpu_tier=cand_tier, config=config)`, whereas `verify_stack_vram_compatibility`'s actual signature (`catalog.py:5689`) is `(models, gpu_tier_or_vram, *, agent_counts=None, custom_models=None, config=None)`.

---

### 2.8 Issue #8 — Unbounded Index-Based `/resume` Picker Instead of 10-Item Arrow-Key Scrollable Picker

- **Current Dataflow (3 Call Sites):**
  1. `platodoom/repl.py:1224–1262` (`format_resume_picker`): statically renders every item in `sessions` (no 10-item viewport cap, no scroll window, no active cursor highlight, no `M of N` position / `↑`/`↓` more-items indicator).
  2. `platodoom/repl.py:2426–2474` (REPL `/resume` with empty `cmd_arg`): loads `saved = list_saved_sessions(..., human_only=True, ...)`, prints full `format_resume_picker(saved, ...)`, and blocks on `read_line("Resume conversation [1-N, title, 'latest', or Enter/q to cancel]: ")`.
  3. `platodoom/cli.py:971–1021` (CLI `platodoom --resume` with `args.resume == "__PICK__"`): loads `saved = list_saved_sessions(..., human_only=True, ...)`, prints full `format_resume_picker(saved)`, and blocks on `input("\nResume conversation [1-N, title, 'latest', or Enter/q to cancel]: ")`.
  4. `platodoom/session.py:5405–5433` (`handle_slash_command("/resume")` with empty `arg`): returns dict with `needs_interactive_picker: True`, `sessions: saved`, and `output: format_resume_picker(saved)` for non-interactive/programmatic callers.
- **Preserved Contracts:**
  - Direct parameterized invocations (`/resume <#|slug|title|latest>` and `platodoom --resume <#|slug|title|latest>`) must keep working directly without entering interactive TUI mode.
  - Non-TTY / injected `input_fn` (used in `tests/test_fs019_skills_sandcastle_rsi_session.py:1066`, which passes `input_fn` sending `"/resume", "", "/resume", "2", "/exit"`) and `--json` must fall back cleanly without raw `termios` reads or hanging!
  - `platodoom/__init__.py:35` exports `format_resume_picker`, so its signature must remain backward-compatible while adding optional window/highlight parameters or a companion interactive `run_interactive_resume_picker(...)` widget shared by both `repl.py` and `cli.py`.
  - Compute-preservation invariant (RC-4 in `session.py:2385–2640` `resume_conversation`) is already intact and must remain untouched.

---

## 3. Existing Modules & Functions to Reuse / Extend

| Module | Symbol & Line Range | Signature / Contract | Reuse / Extension Role |
|---|---|---|---|
| `scripts/omp_qwen_adapter.py` | `_sanitize_omp_session_jsonl_after_cancel` (`L3160–L3327`) | `(session_dir, *, cancelled_prompt=None, prune_aborted_turn=True) -> Optional[Path]` | **Extend (Issue #1):** Keep malformed-tail stripping and orphaned `toolCall` -> synthetic `toolResult` closure (`L3242–L3304`), but preserve the interrupted user turn + record partial text/reasoning summary as an interrupted assistant entry instead of rolling back `[:last_user_idx]`. |
| `scripts/omp_qwen_adapter.py` | `OmpRpcSession._run_turn_locked` (`L4685–L4740`) & `_execute_omp_attempt` (`L5941–L5985`) | Captures `partial_text`, `joined_reasoning`, `reasoning_steps` before/after cancel | **Extend (Issue #1):** Pass captured `partial_text` and `joined_reasoning` into `_sanitize_omp_session_jsonl_after_cancel` so `.jsonl` records what the user already saw before `Esc` even if `omp` died mid-CoT before flushing assistant JSONL. |
| `platodoom/session.py` | `PlatoSession.run_turn` (`L7057–L7085`, `L7252–L7277`) | Fallback prior-context builder & cancelled turn persistence | **Extend (Issue #1):** Include interrupted turns (with user prompt, partial text, and concise interrupted reasoning excerpt) in fallback history instead of skipping `interrupted=True` pairs; also handle `event == "turn_cancelled"` in `_reconstruct_messages_and_meta_from_transcript` (`L958–L1097`). |
| `platodoom/session.py` | `PlatoSession.try_attach_warm_endpoint` (`L3208–L3420`) | `(target_model=None, *, allow_inplace_switch=True, probe_timeout_sec=0.65, force_switch=None)` | **Extend (Issue #2):** When `not self._model_explicit` and `target_model is None` (or bare startup), adopt the warm GPU's active model (`"active"` wildcard) regardless of `_no_colab`; avoid double-running or emitting premature `Warm-attached` before switch succeeds. |
| `platodoom/session.py` | `PlatoSession._adopt_warm_endpoint_record` (`L3053–L3206`) & `_ingest_live_telemetry` (`L2963–L3009`) | Ingests hardware telemetry & emits `Warm-attached` notice | **Extend (Issue #2):** Reconcile physical GPU tier from measured `vram_total_gib` + `compute_capability` / `accelerator_name` (via shared helper matching `classify_gpu_tier`) so generic `"A100"` never overwrites `"A100-80GB"` (`79.25 GiB`); defer notice emission until final tier/model is settled and dedupe in `_emit_lifecycle_notice` (`L2805–L2823`). |
| `scripts/provision_colab_serving.py` | `_extract_candidate_hardware_info` (`L6211–L6281`) & `discover_warm_colab_endpoints` (`L6342–L6691`) | Multi-registry concurrent warm probe & hardware extraction | **Extend (Issue #2):** Always reconcile `norm_tier` against measured `vram_val` (preventing `"A100"` with `79.25 GiB` from returning `"A100"`); propagate live `/v1/models` metadata cleanly (including on `model_mismatch` / `compatible_warm_switch`); make multi-warm-GPU candidate selection deterministic by priority/heartbeat rather than race-order `as_completed`. |
| `curation/colab_server.py` | `classify_gpu_tier` (`L487–L511`) & `BatchedQwen35ServingEngine.__init__` (`L5222`) | `(vram_total_gib, compute_capability=None, gpu_name="", *, is_tpu=False) -> str` | **Reuse / Align (Issue #2):** Reconcile `self.gpu_tier` against `classify_gpu_tier(self.total_vram_gb, ...)` when generic `"A100"` conflicts with `>= 70 GiB` VRAM. |
| `platodoom/repl.py` | `_drain_ansi_escape_sequence` (`L1491–L1559`), `_InteractiveEscWatcher` (`L1562–L1779`), `read_approval_line` (`L1782–L1879`) | POSIX `termios` cbreak TTY input, ANSI escape parsing, pause/resume | **Reuse & Extend (Issues #3, #4, #8):** Reuse cbreak/termios save-restore discipline and CSI/SS3 escape parsing to power: (a) an ANSI-aware POSIX interactive line editor (`Alt/Option+Arrows`, UTF-8, wrapping, bracketed paste, history, `Ctrl+O`), (b) `Ctrl+O` (`0x0F`) callback inside `_InteractiveEscWatcher` during active streaming, and (c) the 10-item arrow-key scrollable `/resume` widget. |
| `platodoom/repl.py` | `render_startup_ascii_banner` (`L333`), `render_compact_top_left_welcome` (`L1417`), `format_repl_prompt` (`L1164`), `_visible_len` (`L517`) | Banner, header, prompt, ANSI width calculation | **Reuse & Extend (Issues #2, #3, #5):** Unify GPU tier display label across welcome banner, prompt, notice, and `/status`; reuse banner + compact welcome redraw for `/clear` viewport wipe (`Issue #5`); use ANSI-stripped visual width in line editor (`Issue #3`). |
| `platodoom/repl.py` | `format_resume_picker` (`L1224–L1262`), `_clean_display_title_for_picker` (`L1212`), `format_relative_time` (`L1179`), `format_last_turn_preview` (`L1308`) | Resume item formatting & last-turn preview | **Reuse & Extend (Issue #8):** Keep existing formatting helpers; add bounded 10-row viewport renderer + interactive `Up`/`Down`/`Enter`/`Esc`/`q`/`Ctrl+C` loop shared by `repl.py` (`/resume`) and `cli.py` (`--resume`). |
| `platodoom/session.py` | `PlatoSession.clear_conversation` (`L2713–L2764`) & `start_new_conversation` (`L2642–L2711`) | Saves non-empty session, rebinds lease, preserves warm GPU | **Reuse directly (Issue #5):** Intercept `/clear` in `repl.py`, invoke `session.handle_slash_command("/clear")`, then clear TTY viewport & redraw clean fresh-chat header. |
| `platodoom/catalog.py` | `select_engine_and_artifact` (`L4627–L5124`), `verify_vram_compatibility` (`L5259–L5350`), `_compute_supported_hardware_tiers` (`L654–L687`) | Authoritative dual-engine (`vLLM` + `llama.cpp` hybrid) eligibility engine | **Reuse as Single Eligibility Authority (Issue #7):** Make `resolve_multi_model_agent_allocation` (`L5968`), `verify_stack_vram_compatibility` (`L5689`), and `resolve_hardware_stack` (`L6277`) delegate single-model (`x_active == 1`) fit checks to `select_engine_and_artifact(...)` so `llama.cpp` hybrid offload is never rejected by legacy vLLM-only VRAM math; pass `gguf_artifacts` to `_compute_supported_hardware_tiers` where appropriate. |
| `platodoom/session.py` | `PlatoSession.switch_model` (`L4136–L4780`) & `ensure_endpoint` (`L3422–L3754`) & `/gpu` (`L5817–L5852`) | Model switch, tier pinning, Colab endpoint provisioning | **Extend (Issue #7):** Distinguish explicit user tier pin (`_explicit_gpu_requested`) vs unpinned default tier (`gpu_override=None` when unpinned, updating `gpu_tier` to target model's `preferred_gpu` on unpinned offline switch); never report `transition_mode="hot_swap"` when no live endpoint was switched; reject pinned incompatible tiers immediately at switch time. |
| `platodoom/bundle.py` & `bin/platodoom.mjs` | `RUNTIME_BUNDLE_MANIFEST`, `compute_bundle_digest` / `computeSourceDigest` | Hermetic runtime bundle & digest parity | **Maintain 100% Parity (Issue #9):** Any new Python module added under `platodoom/` MUST be added identically to both `platodoom/bundle.py:RUNTIME_BUNDLE_MANIFEST` and `bin/platodoom.mjs:RUNTIME_BUNDLE_MANIFEST` (and covered by `package.json` `"files"`). |

---

## 4. Required Code Edits, New Components, Callers & Test Impacts

### 4.1 Issue-by-Issue Edit & New Component Map

1. **Issue #1 (Esc Interrupt Context Continuity):**
   - **Edits:**
     - `scripts/omp_qwen_adapter.py`: Update `_sanitize_omp_session_jsonl_after_cancel` (`L3160–L3327`) + its two call sites (`L4693` in `OmpRpcSession._run_turn_locked` and `L5942` in `_execute_omp_attempt`) to preserve the interrupted user turn, close any dangling `toolCall` IDs with synthetic cancelled `toolResult` frames, and append/preserve a protocol-valid interrupted assistant entry capturing partial streamed text and/or surfaced reasoning summary (with `stopReason: "aborted"` or `"stop"` safe for `--continue` and OpenAI/Jinja chat templates so the aborted prompt never auto-re-executes and Turn `N+1` sees Turn `N`).
     - `platodoom/session.py`: Update `run_turn` fallback context reconstruction (`L7057–L7085`) to retain interrupted `(user, assistant)` turns (including concise interrupted reasoning excerpt when `partial_text` is empty) instead of skipping `interrupted=True`; update `_reconstruct_messages_and_meta_from_transcript` (`L1026–L1060`) to reconstruct `event == "turn_cancelled"` into the interrupted assistant entry.
   - **Callers / Tests to Verify & Update:**
     - `tests/test_fs020_cli_omp_remediation.py:347` (`test_err20_04_esc_jsonl_rollback_and_aborted_wakeup_suppression` — asserts old destructive rollback!).
     - `tests/test_fs016_esc_warm_reentry_mcp.py:385, 500, 613`.
     - `platodoom/rsi/extract.py` & `platodoom/rsi/filter.py` (ensure synthetic interrupted assistant entries in `omp/*.jsonl` parse cleanly as valid messages).

2. **Issue #2 (Warm-GPU Model Adoption, Single Notice & Unified GPU Tier Label):**
   - **Edits:**
     - `platodoom/cli.py`: Remove redundant second `try_attach_warm_endpoint` call (`L1094–L1108`) or consolidate single startup warm-attachment pass cleanly with `PlatoSession.__init__` and `repl.py`.
     - `platodoom/session.py`:
       - In `PlatoSession.__init__` (`L1948`, `L1959`), `try_attach_warm_endpoint` (`L3227–L3231`), `ensure_endpoint` (`L3474`, `L3599`), and `_recover_or_classify_endpoint` (`L6654`): when `not self._model_explicit` (bare `platodoom` without `-m`), resolve warm discovery against `"active"` (adopt whatever model is already active on the warm GPU with zero eviction and `< 1.0 s` latency) — do not restrict `"active"` to `self._no_colab`!
       - In `try_attach_warm_endpoint` (`L3371–L3390`): do NOT emit `Warm-attached` before an in-place switch finishes or on rollback; emit exactly one notice with final settled `active_model` and physical `gpu_tier`.
       - In `_emit_lifecycle_notice` (`L2805–L2823`): deduplicate repeated identical notices and avoid emitting to both stderr and `lifecycle_notices` for the same event.
       - In `_adopt_warm_endpoint_record` (`L3053–L3206`) & `_ingest_live_telemetry` (`L2963–L3009`): reconcile physical GPU tier from measured `vram_total_gib` + `compute_capability`/`accelerator_name` so generic `"A100"` never overwrites `"A100-80GB"` (`~79.25 GiB`).
     - `scripts/provision_colab_serving.py`:
       - In `_extract_candidate_hardware_info` (`L6211–L6281`): reconcile `norm_tier` against measured `vram_val` (upgrade `"A100"` + `>= 70 GiB` -> `"A100-80GB"`).
       - In `discover_warm_colab_endpoints` (`L6445–L6660`): deterministic tie-breaking across multiple live warm GPUs (don't race on `as_completed` arbitrarily); also extract live probe metadata in `compatible_warm_switch` when available.
     - `curation/colab_server.py`: In `BatchedQwen35ServingEngine.__init__` (`L5222`), reconcile passed generic `"A100"` against `classify_gpu_tier(self.total_vram_gb, compute_capability, self.accelerator_name)`.
     - `platodoom/repl.py`: Ensure welcome banner (`L1423`), warm-attach notice (`session.py:3192`), `/status` (`session.py:5678`), and REPL prompt (`repl.py:1170`) all format the same authoritative physical GPU tier consistently (no `A100-40GB High-RAM` vs `A100-80GB` vs `A100` mismatch).
   - **Callers / Tests to Verify:**
     - `platodoom/rsi/omp_runner.py:565–570` (calls `session.try_attach_warm_endpoint`).
     - `tests/test_fs023_standalone_afk_rsi_filter_warm_borrow.py`, `tests/test_fs020_cli_omp_remediation.py:564`, `tests/test_fs016_esc_warm_reentry_mcp.py`.

3. **Issue #3 (`Alt+Arrows` / ANSI-Aware Interactive Line Editor):**
   - **New Component (e.g., inside `platodoom/repl.py` or a new `platodoom/terminal_ui.py` added to both `RUNTIME_BUNDLE_MANIFEST`s):**
     - Pure-stdlib POSIX `termios` ANSI-aware interactive line editor (zero new pip dependencies required, immune to Apple `libedit` quirks) supporting:
       - `Alt/Option+Left` & `Alt/Option+Right` across all macOS/Linux terminal encodings (`\x1bb`/`\x1bf`, `\x1b[1;3D`/`\x1b[1;3C`, `\x1b[1;9D`/`\x1b[1;9C`, `\x1b[5D`/`\x1b[5C`, `\x1b\x1b[D`/`\x1b\x1b[C`, plus macOS Option-chord handling if needed).
       - Full character/word editing (`Left`/`Right`, `Up`/`Down` history, `Home`/`End`, `Ctrl+A`/`Ctrl+E`, `Backspace`/`Delete`, `Alt+Backspace`/`Ctrl+W`, `Ctrl+U`/`Ctrl+K`), multi-byte UTF-8 grapheme/width awareness, ANSI-stripped prompt width calculation, multi-line wrapping redraw, bracketed paste (`\x1b[200~...\x1b[201~`), and `Ctrl+O` (`0x0F`) callback hook (for Issue #4).
       - Clean bypass to injected `input_fn` / stdlib `input()` when non-TTY or `input_fn is not None`.
       - Guaranteed `termios` restoration in `finally` on return, `Ctrl+C`, `Ctrl+D`/EOF, signals, and exceptions.
   - **Edits:**
     - `platodoom/repl.py`: Wire interactive prompt loop (`L2182`) (and interactive text prompts when TTY) to the new line editor; if a new file under `platodoom/` is created, add it to BOTH `platodoom/bundle.py` and `bin/platodoom.mjs` `RUNTIME_BUNDLE_MANIFEST`.

4. **Issue #4 (`Ctrl+O` Chain-of-Thought Expand/Collapse Toggle):**
   - **New Component & Edits in `platodoom/repl.py`:**
     - Add a thread-safe `CoTDisplayController` (or stateful CoT renderer inside `repl.py` / `terminal_ui.py`) tracking:
       - `cot_expanded: bool` (session-level preference across turns and multi-step tool calls)
       - Current & latest turn's reasoning steps/buffers (`thinking_buffer` populated on `reasoning_delta`, `thinking`, `reasoning`, and `<think>...</think>`).
       - Compact single-line collapsed indicator (e.g., `▸ Reasoning (N chars / streaming... · Ctrl+O to expand)`) vs. full expanded `╭─ Reasoning ─...╰───` display, with live redraw (`< 100 ms`) both during active streaming and at the idle REPL prompt without cancelling generation or losing typed prompt text.
     - Extend `_InteractiveEscWatcher` (`repl.py:1562–L1779`) with an optional `on_ctrl_o: Optional[Callable[[], None]] = None` handler triggered on `ch == b"\x0f"` (never setting `cancel_event`, paused cleanly during `[y/a/n]` approval prompts).
     - Wire `Ctrl+O` (`0x0F`) in the interactive line editor (Issue #3) so pressing `Ctrl+O` at the idle prompt toggles the latest reasoning block(s) cleanly and redraws the prompt + current input buffer intact.
     - Keep `100%` of CoT in `session.messages`, `transcript.jsonl`, and `omp/*.jsonl` untouched.

5. **Issue #5 (`/clear` Terminal Viewport Wipe + Clean Header Redraw):**
   - **Edits in `platodoom/repl.py`:**
     - Add explicit `elif cmd_root == "/clear":` branch inside `run_interactive_repl` (`repl.py:2204–2532`).
     - Call `session.handle_slash_command("/clear")` (reusing `session.clear_conversation()`).
     - Reset REPL-local CoT display state (latest reasoning buffer).
     - When interactive TTY (`input_fn is None and sys.stdout.isatty()`), wipe terminal viewport + scrollback (`\033[2J\033[3J\033[H`), redraw `render_startup_ascii_banner()` + `render_compact_top_left_welcome(session)` + concise fresh-chat status line.
     - When non-TTY / scripted (`input_fn is not None` or not a TTY), emit plain confirmation text with zero raw ANSI screen-clear sequences.
   - **Callers / Tests to Verify:**
     - `tests/test_fs019_skills_sandcastle_rsi_session.py:1016–1050` (tests `session.handle_slash_command("/clear")` and warm-GPU preservation).

6. **Issue #7 (Single Dual-Engine Eligibility Authority, Unpinned Tier Routing & Truthful `/model` Confirmation):**
   - **Edits:**
     - `platodoom/catalog.py`:
       - In `resolve_multi_model_agent_allocation` (`L5968–L6210`): for solo (`len(active_list) == 1`) allocations, delegate eligibility to `select_engine_and_artifact(...)` so `llama.cpp` hybrid GPU+CPU offload is accepted on `A100` (`qwen-122b-moe`) and `T4` (`qwen3.8-27b`, `qwen-27b`, `qwen-35b-moe`, `r1-32b`), while preserving genuine multi-model (`2 <= len(active_list) <= 3`) VRAM limits and explicit vLLM-precision checks.
       - In `verify_stack_vram_compatibility` (`L5689–L5800`) and `resolve_hardware_stack` (`L6277–L6375`): apply the same single-model (`len(resolved_slots) == 1`) dual-engine delegation so solo stack checks never contradict `select_engine_and_artifact`.
       - Check `_compute_supported_hardware_tiers` calls in `BUILTIN_MODEL_CATALOG` (`L1006–L1816`, especially `qwen-122b-moe` at `L1702`): evaluate passing `gguf_artifacts` (verifying no existing catalog tests break on exact `supported_hardware_tiers` list assertions!).
     - `curation/api_client.py`: Ensure `route_gpu_for_model_count` (`L377–L640`) propagates `engine_preference` / dual-engine selection metadata cleanly when routing solo models.
     - `scripts/provision_colab_serving.py`:
       - Ensure `read_gpu_routing_profile` (`L1662`) and `ensure_colab_serving_endpoint` (`L6878`) pass `engine_preference` and respect `explicit_gpu_requested` (never pinning a stale carried-over tier as a hard override when `explicit_gpu_requested=False`).
       - Fix latent kwarg mismatch in `discover_warm_colab_endpoints` (`L6624`: `verify_stack_vram_compatibility` signature).
     - `platodoom/session.py`:
       - In `switch_model` (`L4136–L4780`):
         - When `self.endpoint_url is None` and `not self._explicit_gpu_requested`: route `next_gpu_tier` to the new model's optimal/preferred tier (not stale prior tier) and set truthful `transition_mode = "pending_provision"` (or `"deferred_switch"`), NEVER `"hot_swap"`!
         - When `self._explicit_gpu_requested` is `True` and `not vram_check["compatible"]`: fail fast immediately at `/model` switch time with actionable eligible tiers rather than falsely confirming and crashing on the next turn.
       - In `ensure_endpoint` (`L3625`): pass `"gpu_override": (self.gpu_tier if self._explicit_gpu_requested else None)`.
       - In `handle_slash_command("/gpu ...")` (`L5817–L5852`): set `self._explicit_gpu_requested = True` on explicit `/gpu <tier>`, and support `/gpu auto` to clear `self._explicit_gpu_requested = False`.
   - **Callers / Tests to Verify:**
     - `tests/test_fs015_local_control_plane.py`, `tests/test_qwen4_catalog_and_colab_serving.py`, `tests/test_fs015_colab_dual_engine.py`.

7. **Issue #8 (10-Item Arrow-Key Scrollable `/resume` Picker for REPL & CLI):**
   - **New Component & Edits:**
     - `platodoom/repl.py` (or shared `platodoom/terminal_ui.py`):
       - Implement `run_interactive_resume_picker(sessions, *, active_slug=None, page_size=10, ...)` rendering a strict `<= 10`-row viewport with active highlight, scroll/position indicator (`Showing X–Y of N` / `↑ N more` / `↓ N more`), terminal-width truncation (no line-wrapping height corruption), in-place ANSI redraw (`< 50 ms` per keypress), `Up`/`Down` (and `PageUp`/`PageDown`/`Home`/`End`/`j`/`k`) navigation, `Enter` to select, and `Esc`/`q`/`Ctrl+C` to cancel with guaranteed `termios` restoration.
       - Keep `format_resume_picker(...)` backward-compatible for non-TTY fallback and existing unit tests (`tests/test_fs019_skills_sandcastle_rsi_session.py:1058`, `platodoom/__init__.py:35`), optionally supporting viewport slicing params (`offset`, `limit`, `selected_index`).
     - `platodoom/repl.py:2426–2474`: Wire bare `/resume` in interactive TTY (`input_fn is None and sys.stdin.isatty() and sys.stdout.isatty()`) to `run_interactive_resume_picker(...)`, falling back cleanly to `format_resume_picker` + `read_line` when non-TTY or `input_fn` is injected.
     - `platodoom/cli.py:971–1021`: Wire `platodoom --resume` (`args.resume == "__PICK__"`) in interactive TTY (`sys.stdin.isatty() and sys.stdout.isatty() and not args.json and not args.non_interactive`) to the exact same `run_interactive_resume_picker(...)`, preserving `--json` and non-TTY fallbacks.

8. **Issue #9 (Public GitHub Root Cleanup, `.gitignore`, `README.md` & Bundle Manifest Parity):**
   - **Edits & Removals:**
     - Remove historical git-tracked clutter directories/files from git index/tree:
       - Historical `wayfinder/20261204*`..`20261211*` (36 tracked files)
       - Historical `handoff/20261204*`..`20261211*` (52 tracked files)
       - Single-run historical `assets/20261205T005125-926-f9wu/` (7 tracked files)
       - Historical root `functional_specification_003.md`..`010.md` (and archive or ignore root `functional_specification_*.md`; **note:** keep `functional_specification_024.md` readable during this run or relocate cleanly at final stage so active Sandcastle stages don't lose their input pointer!).
     - **CRITICAL PIPELINE SEQUENCING WARNING:** Do **NOT** delete the active run's `wayfinder/20261222T214845-003-wz0q/` or `handoff/20261222T214845-003-wz0q/` during intermediate Sandcastle stages! If `.gitignore` adds `wayfinder/`, `handoff/`, `.sandcastle/`, `logs/`, downstream agents committing run artifacts into `wayfinder/20261222T214845-003-wz0q/` and `handoff/20261222T214845-003-wz0q/` will need `git add -f` unless `.gitignore` entries are applied at the final cleanup/merger stage or explicitly documented for all implementers.
     - Update `.gitignore` to ignore `wayfinder/`, `handoff/`, `.sandcastle/`, `logs/`, and local scratch artifacts (e.g., `nmap_*`, `phase[1-5]_*`).
     - Update `README.md` to accurately reflect the cleaned root layout, current model catalog (including Qwen4/Qwen3.8/dual-engine vLLM + llama.cpp), and interactive shortcuts (`Esc`, `Ctrl+O`, `/clear`, arrow-scrollable `/resume`).
     - Keep `styles/` and `channels/` intact at their current paths (per scope override & `package.json` / `RUNTIME_BUNDLE_MANIFEST` / `test_fs010_*` contracts).
     - Verify 100% exact tuple parity between `platodoom/bundle.py::RUNTIME_BUNDLE_MANIFEST` and `bin/platodoom.mjs::RUNTIME_BUNDLE_MANIFEST`, and verify `npm pack --dry-run` + full pytest suite pass with zero missing-file errors.

---

## 5. Summary of Cross-Cutting Upstream/Downstream Contracts to Preserve
- **`platodoom/__init__.py` lazy exports (`L14–L160`):** Preserve all exported symbol names and signatures (`format_resume_picker`, `run_interactive_repl`, `PlatoSession`, `select_engine_and_artifact`, `verify_vram_compatibility`, `resolve_multi_model_agent_allocation`, `resolve_hardware_stack`, `RUNTIME_BUNDLE_MANIFEST`, etc.).
- **Bundle parity tests (`tests/test_fs015_local_control_plane.py:127`, `tests/test_fs010_writers_and_notebooks.py:950`, `tests/test_batch_architecture_and_ui.py:1340`, `tests/test_omp_harness_rpc_cutover.py:841`):** Every new runtime Python file under `platodoom/` MUST be mirrored in `platodoom/bundle.py` AND `bin/platodoom.mjs`.
- **RSI CoT & Session Discovery (`platodoom/rsi/extract.py`, `platodoom/rsi/filter.py`, `platodoom/rsi/omp_runner.py`):** CoT display collapsing (Issue #4) must never truncate `omp/*.jsonl` or `transcript.jsonl`; warm-attach changes (Issue #2) must preserve `omp_runner.py`'s `try_attach_warm_endpoint` borrower semantics and lease isolation.
- **Zero-Math / Single-Authority Invariant (`tests/test_fs015_local_control_plane.py:116`):** Do not re-introduce custom KV-cache or layer-split math in `platodoom/catalog.py`, `curation/api_client.py`, or `scripts/provision_colab_serving.py`; delegate single-model fit checks to `select_engine_and_artifact`.
