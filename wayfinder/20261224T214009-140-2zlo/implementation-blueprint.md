# Implementation Blueprint — FS-032 Part 1 of 2 (Auto-Bridged Stage 2 for Run `20261224T214009-140-2zlo`)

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

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification (Part 1 ONLY): `functional_specification_032.md`
- Refined Specification & Codebase Map: `wayfinder/20261224T214009-140-2zlo/refined-specification.md`, `wayfinder/20261224T214009-140-2zlo/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261224T214009-140-2zlo/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Dataflow & Execution DAG — FS-032 Part 1 of 2 (Manual vs. Background Colab Launch Selection)

**Run ID:** `20261224T214009-140-2zlo`  
**Owner:** `architecture-planner` (Sole Stage 2 Planner; unified plan for sole Stage 3 Implementer `architecture-implementer`)  
**Governing Specification:** `wayfinder/20261224T214009-140-2zlo/refined-specification.md` — **FS-032 Part 1 ONLY** (`§2`, `§6.1`, and Part 1 rows of `§4`–`§5` of `functional_specification_032.md`)  
**Codebase Grounding:** `wayfinder/20261224T214009-140-2zlo/codebase-map.md` + direct source verification across all 12 affected modules and 4 regression suites  
**Authoritative Vocabulary:** [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-architecture-planner-20261224T214009-140-2zlo/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) & `RULE[user_global]`

---

## 1. Scope Governance, Non-Negotiable Invariants & Zero-Churn Constraints

### 1.1 Strictly In Scope (FS-032 Part 1)
1. **Interactive Startup Colab Launch Mode Selection & Warning (`§2.1`–`§2.2`):** Deterministic startup gate prompting **Manual launch (Recommended)** vs. **Background launch (Headless Selenium)** with prominent warning that **Google Colab prefers manual launches**, `Enter` selecting Manual, `Ctrl+C`/`Esc` aborting cleanly with `0` browsers/daemons spawned, rendered in `<= 100 ms`.
2. **5-Level Config, CLI Flag & Non-Interactive Parity (`§2.3`):** `--colab-launch {ask,manual,background}`, `--manual-colab`, `--background-colab`, `PLATODOOM_COLAB_LAUNCH_MODE` / `PLATODOOM_COLAB_LAUNCH`, `.platodoom.json`, and `colab.launch_mode` in `config.json` (default `"ask"`). Non-interactive runs (`-p`, `--non-interactive`, `--json`, piped stdin) NEVER block on TTY input.
3. **Ready-to-Run Local `0o600` `.ipynb` Handoff + Bounded Drive Fallback (`§2.4 State 1`):** Atomic `0o600` `.ipynb` synthesis (`<= 2.0 s`) stamped with model, engine preference, vision setting, optional `max_model_len`, session-scoped bearer token, and (when configured) GCS bucket/project. Bounded (`<= 10.0 s`) Drive OAuth sync with zero crash on missing/expired/`invalid_grant` credentials.
4. **Dual Connection Handoff & Live Endpoint Verification (`§2.4 States 2–3`):** Direct HTTPS tunnel URL paste (plus `/connect [<url>] [--token <tok>]` in-session parity) paired automatically with the session bearer token + optional non-blocking GCS auto-discovery via background poller + POSIX wakeup pipe, zero hardcoded wall-clock wait cutoff (FS-029), HTTP `401` **and** `403` fail-fast auth classification, full live `/health` + `/v1/models` telemetry ingestion, and explicit **FR-7.1 daemon-liveness exemption** for manual-owned endpoints while preserving orphaned background tunnel rejection.
5. **Truthful Ownership, Leases, Warm Borrowing, Honest Exit & Background Preservation (`§2.4 State 4`, `§2.5`):** Distinguish **Manual Colab** from **Background Colab (Headless Selenium)** across banners, compact welcome, `/status`, `platodoom sessions`, leases, standby sync, mid-session disconnect diagnostics, `/exit` (`Ctrl+C`/`Ctrl+D`), and `/shutdown` (explicit remote `POST /v1/internal/shutdown` unassign without killing nonexistent Selenium daemons). Preserve Background Selenium provisioning and all non-interactive callers with zero regression.

### 1.2 Strictly Out of Scope (DO NOT EDIT)
- **FS-032 Part 2 (`§3` / `§6.2`):** Do NOT edit `curation/colab_server.py`, `platodoom/catalog.py`, or `notebooks/serve_sandcastle_vllm.ipynb`.
- **Unrelated Subsystems:** Do NOT edit `platodoom/films*.py`, `platodoom/channels*.py`, `platodoom/episode_compiler.py`, `platodoom/gemini_compiler.py`, `platodoom/visual_styles.py`, `platodoom/afk/`, `platodoom/rsi/`, `channels/`, `styles/`, `web/`, `server/`, `notebooks/MiniMax_H3_*.ipynb`, or `.sandcastle/*`.

### 1.3 Hard Architectural Guardrails (Empirical Traps Verified Directly in Repo)
1. **Zero New Runtime Modules (`RUNTIME_BUNDLE_MANIFEST` stays 177):** `tests/test_fs015_local_control_plane.py:128` asserts `len(RUNTIME_BUNDLE_MANIFEST) == 177` and 6 suites assert exact parity between `platodoom/bundle.py` and `bin/platodoom.mjs`. All Part 1 functionality integrates directly into existing runtime modules; **0 new `.py` runtime files** are added.
2. **Checked-In Notebook Byte-for-Byte Identity:** `tests/test_fs029_native_engine_lifecycle_no_timers.py:169` asserts `notebooks/serve_sandcastle_vllm.ipynb == pcs.render_checked_in_serve_notebook_bytes()`. All additions to `_build_headless_drive_notebook_bytes()` (e.g. `PLATODOOM_GCS_BUCKET` / `PLATODOOM_GCS_PROJECT` stamping) MUST run strictly inside `if include_local_secrets:` so `render_checked_in_serve_notebook_bytes()` (`include_local_secrets=False`) remains byte-for-byte identical.
3. **Zero Hardcoded Boot/Wait Kill Timers (FS-029):** `tests/test_fs029_native_engine_lifecycle_no_timers.py` forbids wall-clock boot/wait cutoffs on provisioning/switch/proxy signatures. Only bounded single HTTP probes (`<= 5.0 s`), bounded tunnel DNS propagation retry windows, and the explicit FS-032 `§4` Drive sync fallback budget (`<= 10.0 s`) are permitted; awaiting user execution in Manual Colab has **zero wall-clock timeout**.
4. **Zero Fabricated `daemon_pid = os.getpid()` on Manual Small-Tier Endpoints:** Both `platodoom/session.py:_sync_standby_if_small` (L3067) and `platodoom/standby.py:sync_standby_from_live_small_endpoint` (L365) currently fabricate `daemon_pid = os.getpid()` when `daemon_pid` is `None`. When `launch_mode == "manual"`, both MUST persist `daemon_pid = None`, `launch_mode = "manual"`, `ownership_mode = "manual_colab"` so exiting the CLI never leaves a dead-PID false positive in `standby/endpoint.json`.
5. **Existing CLI TTY Vision Test Alignment:** `tests/test_qwen4_cli_session_vision.py` (L284–455) calls `plato_cli.main(...)` with `sys.stdin.isatty` mocked to `True` and `run_interactive_repl` mocked, without mocking a second startup prompt. Its Vision-only test cases MUST be updated minimally (patching `platodoom.repl.prompt_colab_launch_mode` to `"background"`) so Vision tests stay isolated while FS-032 Part 1 tests verify the real launch-mode prompt end-to-end.

---

## 2. Canonical Domain State & Data Model

### 2.1 Strict Separation of Preference vs. Live Endpoint Ownership
To eliminate state ambiguity and prevent silent fallbacks (`{correctness}`):

| Concept | Field Name(s) | Allowed Values | Storage Locations | Meaning |
|---|---|---|---|---|
| **Launch Mode Preference** | `colab.launch_mode` (config), `colab_launch_mode` (`PlatoSession`) | `"ask"` (default), `"manual"`, `"background"` | `config.json`, `.platodoom.json`, env `PLATODOOM_COLAB_LAUNCH_MODE` / `PLATODOOM_COLAB_LAUNCH`, CLI flags | Policy when a *new* Colab notebook must be provisioned. Invalid values fail fast with `ValueError`. |
| **Active Endpoint Ownership** | `launch_mode` (registry/lease), `endpoint_launch_mode` (`PlatoSession`), `ownership_mode`, `manual_launch` (bool) | `"manual"` (`"manual_colab"`), `"background"` (`"background_colab"`), `"external"` (`"external"`), `None` | `sessions/<slug>/endpoint.json`, `colab_endpoint.json`, `session.json`, `leases/<key>.json`, `standby/endpoint.json` | Truthful provenance of the currently attached live endpoint. Preserved across `/clear`, `/new`, `/resume`, `/model` in-place switches, warm borrowing, and lease migration. |

### 2.2 Canonical Ownership Display Labels
- `endpoint_launch_mode == "manual"` (or `ownership_mode == "manual_colab"`): **`Manual Colab`**
- `endpoint_launch_mode == "background"` (or `ownership_mode == "background_colab"`): **`Background Colab (Headless Selenium)`**
- `endpoint_launch_mode == "external"` (or `ownership_mode == "external"`): **`External Endpoint`**
- `endpoint_url is None`: **`Detached`**

---

## 3. System Architecture & End-to-End Dataflow

### 3.1 Startup Evaluation & Launch-Mode Decision Flow (`§2.1`–`§2.3`)

```text
[CLI Entry: platodoom/cli.py:main()]
  │
  ├─► Step 1: Parse CLI flags (--colab-launch {ask,manual,background} | --manual-colab | --background-colab)
  │           Resolve 5-level config via resolve_platodoom_config(cli_overrides=...)
  │           -> colab_launch_mode ∈ {"ask", "manual", "background"} (default: "ask")
  │
  ├─► Step 2: Handle --resume picker, first-run onboarding, local Vision/image pre-checks (< 100 ms)
  │
  ├─► Step 3: Instantiate PlatoSession(..., colab_launch_mode=resolved_launch_mode)
  │           ├─ If --endpoint / PLATODOOM_ENDPOINT_URL: endpoint_launch_mode="external" ──► BYPASS PROMPT
  │           ├─ If --no-colab: warm-only mode ──────────────────────────────────────────► BYPASS PROMPT
  │           ├─ If default_backend != "colab": non-Colab backend ───────────────────────► BYPASS PROMPT
  │           └─ If not --new-gpu: try_attach_warm_endpoint() (<2 ms if 0 warm files; <=0.65 s bounded)
  │                └─ If warm endpoint attached (inherits manual/background ownership) ──► BYPASS PROMPT
  │
  ├─► Step 4: New Colab Runtime Required (session.endpoint_url is None, backend=="colab", not --no-colab, not --dry-run)
  │     │
  │     ├─► [A] NON-INTERACTIVE PATH (-p, --non-interactive, --json, or not stdin.isatty()):
  │     │       ├─ NEVER block on stdin / TTY prompt.
  │     │       ├─ If colab_launch_mode == "ask": resolve effective mode -> "background" (non-blocking).
  │     │       ├─ If colab_launch_mode == "manual":
  │     │       │     ├─ If `-p "/<local-slash-cmd>"` (no LLM turn needed): execute local slash command.
  │     │       │     └─ Else: FAIL FAST (exit 1 / JSON error) with actionable diagnostic explaining
  │     │       │        `--endpoint <url>` or `--background-colab`. (0 browsers/daemons spawned.)
  │     │       └─ If colab_launch_mode == "background": proceed to existing automated flow.
  │     │
  │     └─► [B] INTERACTIVE TTY PATH (args.prompt is None, stdin.isatty(), not --non-interactive, not --json):
  │             ├─ (1) Pre-boot Vision? [y/N] prompt (if vision-capable & --vision/--no-vision omitted)
  │             │      (Runs BEFORE notebook synthesis so SANDCASTLE_VLLM_ENABLE_VISION is stamped into .ipynb)
  │             ├─ (2) If colab_launch_mode == "ask":
  │             │      prompt_colab_launch_mode() [<= 100 ms, 0 browsers/daemons spawned]
  │             │      ├─ Prominently warns: "Google Colab prefers manual launches"
  │             │      ├─ [1] Manual launch (Recommended)  [Default on bare Enter]
  │             │      ├─ [2] Background launch (Headless Selenium)
  │             │      └─ Esc / Ctrl+C ──► clean abort (exit 0 / 130), status Offline, 0 processes spawned
  │             ├─ (3) If chosen/configured mode == "manual":
  │             │      run_manual_colab_launch_flow(session) [States 1 -> 2 -> 3]
  │             │      ├─ Cancelled (Esc / Ctrl+C) ──► mark Offline, 0 processes, clean exit (0 / 130)
  │             │      └─ Connected Online ──► run_interactive_repl(session) [State 4]
  │             └─ (4) If chosen/configured mode == "background":
  │                    run_interactive_repl(session) [Existing headless Selenium provisioning preserved]
```

### 3.2 Manual Launch State Machine (`§2.4 States 1–4`)

```text
[State 1: Notebook Preparation & Handoff]  (scripts/provision_colab_serving.py:prepare_manual_colab_notebook)
  1. Ensure session bearer token exists (`sk-plato-<64hex>`); NEVER print raw token to stdout/logs.
  2. Synthesize 7-cell .ipynb bytes in memory via _build_headless_drive_notebook_bytes(include_local_secrets=True)
     with stamped model, GPU tier, engine_preference, gguf_repo/file, max_model_len, vision, bearer_token,
     and (when configured locally) PLATODOOM_GCS_BUCKET + PLATODOOM_GCS_PROJECT.
  3. Atomically write `<session_dir>/serve_platodoom_<slug>.ipynb` via mkstemp + fchmod(0o600) + fsync + os.replace
     [Budget: <= 2.0 s; empirically ~15 ms].
  4. Attempt Drive sync via sync_serve_notebook_to_google_drive(..., raise_on_error=False, timeout_budget_sec=10.0,
     prebuilt_notebook_bytes=nb_bytes) [Budget: <= 10.0 s cumulative across OAuth refresh + search + upload].
     - Success -> emit clickable `https://colab.research.google.com/drive/<id>` + local backup `.ipynb` path.
     - Missing / expired / `invalid_grant` / timeout -> NEVER raise; emit concise non-fatal note + local `.ipynb`
       path + plain 4-step upload/GPU-select/Run-all instructions.
  │
  ▼
[State 2: Live Connection Wait]  (platodoom/repl.py:run_manual_colab_launch_flow)
  - Zero hardcoded wall-clock wait cutoff (FS-029).
  - Interactive prompt accepts pasted HTTPS tunnel URL (bracketed paste supported; accepts bare origin, /v1,
    /v1/chat/completions, optional `--token <tok>`, or full Cell 5 output line) via InteractiveLineEditor(cancel_on_esc=True).
  - If GCS bucket is configured locally: background daemon poller thread polls fetch_gcs_published_endpoint(session_slug)
    every 3.0 s and signals UI `select()` immediately via a POSIX self-pipe (`os.pipe()`) without freezing keystrokes!
  - Esc / Ctrl+C at ANY moment -> stops poller thread cleanly, marks endpoint status `Offline`, spawns 0 processes, returns cancelled.
  │
  ▼
[State 3: Live Endpoint Verification & Registration]  (platodoom/session.py:PlatoSession.connect_manual_endpoint)
  1. parse_manual_endpoint_input(raw_input) -> rejects malformed/non-HTTP(S) URLs immediately (prompts user to re-paste).
  2. Pair automatically with session.bearer_token (unless user explicitly supplied `--token <tok>`).
  3. probe_colab_qwen_endpoint(norm_url, bearer_token=tok, timeout_sec=5.0, dns_retry_window_sec=15.0, fetch_health=True):
     - HTTP 401 OR 403 on /v1/models or /health -> FAIL FAST immediately (`auth_error=True`, `endpoint_state="unauthorized"`),
       display clear token-mismatch diagnostic, allow re-paste (or `--token <tok>`) or clean cancel.
     - Unreachable / 0 models / switching / crashed -> display exact diagnostic, allow re-paste or clean cancel.
     - Healthy HTTP 200 -> extract live engine, GPU tier/name/SM/VRAM, host RAM, memory_placement, active_context_length,
       vision readiness, and resident_models.
  4. Register endpoint via register_colab_qwen_endpoint(..., launch_mode="manual", manual_launch=True,
     ownership_mode="manual_colab", daemon_pid=None, owned_daemon_pid=None).
  5. Acquire owner lease via acquire_lease(..., role="owner", daemon_pid=None, launch_mode="manual").
  6. Persist session state (`save_state()`) + small-tier standby sync (keeping `daemon_pid=None`, `launch_mode="manual"`).
  - FR-7.1 Gate (`is_endpoint_daemon_verified`): explicitly accepts manual-launch endpoints (from record or lease)
    while STILL rejecting unattended/orphaned background tunnels lacking a live Selenium Keep-Alive Daemon PID.
  │
  ▼
[State 4: Active Operation, Status, Borrow Parity & Honest Teardown]
  - Full parity: chat/streaming, `omp` coding agent, multimodal vision, `/model` hot-switching (re-fetches `/health`
    + `/v1/models`), `/connect [<url>] [--token <tok>]`, sibling warm borrowing, active-lease switch protection.
  - Banners, welcome card, `/status`, and `platodoom sessions` truthfully report `Manual Colab` (`liveness_status="manual_colab"`).
  - Mid-session browser tab closure -> `_recover_or_classify_endpoint()` clears stale attachment and marks `Offline`
    with accurate manual-tab-disconnected diagnostic (never a daemon-crash message).
  - `/exit` / `Ctrl+C` / `Ctrl+D` -> releases local lease, saves state, reminds user their Manual Colab browser tab
    remains running under their control (and mentions `/shutdown` for optional remote runtime unassignment).
  - `/shutdown [--force]` (Manual owner) -> enforces borrower lease protection, sends authenticated
    `POST /v1/internal/shutdown {"unassign_runtime": true}`, skips Selenium daemon termination, marks leases/registries
    Offline, and notes the browser tab itself stays open until closed.
```

---

## 4. Discrete Modules, Function Specifications & Data Contracts

All changes integrate into **12 existing runtime modules** (+ 1 existing test alignment + 1 new isolated Part 1 verification test module). **Zero new runtime files** are created.

### 4.1 `platodoom/config.py` (5-Level Launch Mode Config SSOT)
1. **New Constant & Helper:**
   - `VALID_COLAB_LAUNCH_MODES: Tuple[str, ...] = ("ask", "manual", "background")`
   - `normalize_colab_launch_mode(raw: Any, *, default: str = "ask", allow_none: bool = False) -> Optional[str]`
     - Maps `None`/empty -> `None` (if `allow_none`) else `default`.
     - Canonicalizes: `{"ask", "prompt", "interactive"} -> "ask"`, `{"manual", "browser", "manual-colab", "manual_colab"} -> "manual"`, `{"background", "headless", "selenium", "auto", "background-colab", "background_colab"} -> "background"`.
     - Raises `ValueError(f"Invalid colab launch mode {raw!r}. Valid values: ask, manual, background.")` on unknown input (fail-fast).
2. **Schema & Alias Updates:**
   - `DEFAULT_USER_CONFIG_SCHEMA["colab"]["launch_mode"] = "ask"` (L35–40).
   - `_CONFIG_KEY_ALIASES` (L574–593): add `"launch_mode": "colab.launch_mode"`, `"colab_launch_mode": "colab.launch_mode"`, `"colab_launch": "colab.launch_mode"`.
   - `set_user_config_value()` (L596–623): if `canonical_key == "colab.launch_mode"`, validate via `coerced = normalize_colab_launch_mode(coerced)` before writing.
3. **`resolve_platodoom_config()` (L722–1018):**
   - Level 3 (`.platodoom.json`): inspect `proj_cfg.get("colab", {}).get("launch_mode")`, `proj_cfg.get("colab_launch_mode")`, `proj_cfg.get("launch_mode")`; normalize into `resolved["colab"]["launch_mode"]`.
   - Level 2 (env): inspect `eff_env.get("PLATODOOM_COLAB_LAUNCH_MODE") or eff_env.get("PLATODOOM_COLAB_LAUNCH")`; normalize into `resolved["colab"]["launch_mode"]`.
   - Level 1 (`cli_overrides`): handle keys `("colab_launch_mode", "colab_launch", "launch_mode")`; normalize into `resolved["colab"]["launch_mode"]`.
   - Final normalization & top-level convenience alias:
     - `resolved.setdefault("colab", {})["launch_mode"] = normalize_colab_launch_mode(resolved.get("colab", {}).get("launch_mode"), default="ask")`
     - `resolved["colab_launch_mode"] = resolved["colab"]["launch_mode"]`

### 4.2 `bin/platodoom.mjs` & `src/index.mjs` (Node Launcher & SDK Config Parity)
- **`bin/platodoom.mjs` (L294–298):** Add `launch_mode: "ask"` to `defaultCfg.colab`. Leave `RUNTIME_BUNDLE_MANIFEST` at exact 177 entries matching `platodoom/bundle.py`.
- **`src/index.mjs` (L35–134):**
  - Add `normalizeColabLaunchMode(raw)` helper matching `platodoom/config.py`.
  - Add `launch_mode: "ask"` to `base.colab`.
  - Honor `.platodoom.json` (`proj.colab?.launch_mode` / `proj.colab_launch_mode` / `proj.launch_mode`), env (`PLATODOOM_COLAB_LAUNCH_MODE` / `PLATODOOM_COLAB_LAUNCH`), and `cliOverrides` (`colab_launch_mode` / `colab_launch` / `launch_mode`). Set `base.colab_launch_mode = base.colab.launch_mode`.

### 4.3 `curation/api_client.py` (Fail-Fast HTTP 401 & 403 Auth Diagnostics)
- **`probe_colab_health()` (L1418–1481):**
  - On `HTTPError` with `http_err.code in (401, 403)`: set `out["auth_error"] = True`, `out["error_code"] = "COLAB_ENDPOINT_UNAUTHORIZED"`, `out["error"] = f"HTTP {http_err.code} {'Unauthorized' if http_err.code == 401 else 'Forbidden'} (bearer token rejected)"`.
- **`probe_colab_qwen_endpoint()` (L1516–2154):**
  - Classify **both** HTTP `401` and `403` as `auth_error: True`, `endpoint_state: "unauthorized"`, `status_code: int(code)`, `http_status: int(code)`, `error_code: "COLAB_ENDPOINT_UNAUTHORIZED"`, `error: f"HTTP {code} {'Unauthorized' if code == 401 else 'Forbidden'} (bearer token rejected)"` at:
    1. Direct `resp.status in (401, 403)` (L1581).
    2. `/v1/models` `HTTPError` catch `http_err.code in (401, 403)` (L1771).
    3. `/v1/chat/completions` `HTTPError` catch `http_err.code in (401, 403)` (L2115).
    4. Post-`/v1/models` `fetch_health=True` check (L1896+): if `raw_health_res` returns `http_status in (401, 403)` -> fail fast with `online: False, ok: False, auth_error: True, endpoint_state: "unauthorized", error_code: "COLAB_ENDPOINT_UNAUTHORIZED"`.
  - Preserve `strict_timeout <= 5.0 s` per request and zero wall-clock boot/inference kill defaults (FS-029).

### 4.4 `platodoom/leases.py` (Manual vs. Background Ownership in Atomic Lease Registry)
- **`_make_empty_record()` (L143–168):** Add `"launch_mode": None`.
- **`_build_inspection_summary()` (L294–409):** Include `"launch_mode": record.get("launch_mode")` in both empty/corrupt and populated summary dicts.
- **`acquire_lease()` (L412–531):** Add optional keyword parameter `launch_mode: Optional[str] = None`:
  - When `clean_role == "owner"`:
    - If `launch_mode` is provided: validate non-empty lower string (`"manual"`, `"background"`, `"external"`), set `record["launch_mode"] = clean_lm`; if `clean_lm == "manual"`, explicitly set `record["owner_daemon_pid"] = None`.
    - Else if `daemon_pid` is a valid OS PID `> 1`: set `record["launch_mode"] = "background"`.
  - When `clean_role == "borrower"`: preserve existing `record["launch_mode"]` untouched.
- **`migrate_endpoint_leases()` (L983–1085):** Copy `"launch_mode"` alongside `owner_session_slug` / `owner_pid` / `gpu_tier` / `active_model` during tunnel URL rotation.

### 4.5 `scripts/provision_colab_serving.py` (Notebook Prep, Bounded Drive Sync, GCS Stamping & FR-7.1 Exemption)
1. **Ownership Classification Helper:**
   - `is_manual_launch_record(record: Optional[Mapping[str, Any]], lease_info: Optional[Mapping[str, Any]] = None) -> bool`
     - Returns `False` immediately if `record.get("unattended") is True` or `record.get("orphaned") is True`.
     - Returns `True` if `record` declares `launch_mode == "manual"`, `endpoint_launch_mode == "manual"`, `ownership_mode == "manual_colab"`, or `manual_launch is True` (unless `lease_info` shows `status == "offline"`).
     - Else returns `True` if `lease_info` has `launch_mode == "manual"` and `status != "offline"`.
2. **FR-7.1 Exemption in `is_endpoint_daemon_verified()` (L1335–1370):**
   - Signature extended backward-compatibly: `is_endpoint_daemon_verified(record, repo_dir=None, session_slug=None, *, env=None) -> bool`.
   - Step A: Reject immediately if `isinstance(record, dict)` and `(record.get("unattended") is True or record.get("orphaned") is True)`.
   - Step B: Look up `lease_info` when `record` has `endpoint_url` (guarded in `try/except`). If `is_manual_launch_record(record, lease_info)` -> return `True`!
   - Step C: Existing background daemon checks (`is_directory_daemon_alive`, `owned_daemon_pid`, `daemon_pid`, borrower `adopted_daemon_pid` / lease `owner_daemon_pid` / `owner_alive`).
   - Result: Manual-launch endpoints NEVER fail FR-7.1 for lacking a Selenium Keep-Alive Daemon PID; orphaned background endpoints STILL return `False`.
3. **GCS Bucket/Project Stamping in `_build_headless_drive_notebook_bytes()` (L3737–4043):**
   - Inside `if include_local_secrets:` ONLY (preserving byte-for-byte identity of `render_checked_in_serve_notebook_bytes()`!):
     - Call `gcs_bucket, gcs_project = _resolve_configured_gcs_bucket_and_project(project_root)`.
     - If `gcs_bucket`: append `_sc_os.environ['PLATODOOM_GCS_BUCKET'] = ...` (and `PLATODOOM_GCS_PROJECT` if present) to `extra_env_lines` so Cell 5's existing GCS upload block publishes the redacted tunnel URL for State 2 auto-discovery.
4. **Atomic `0o600` Local Notebook Write (`_write_ephemeral_local_notebook`, L5083–5138):**
   - Add optional `prebuilt_notebook_bytes: Optional[bytes] = None`.
   - Replace non-atomic `nb_file.write_bytes(...)` + `chmod` with `tempfile.mkstemp(dir=out_dir, prefix=f".{nb_file.name}.", suffix=".tmp")` -> `os.fchmod(fd, 0o600)` -> write + `os.fsync(fd)` -> `os.close(fd)` -> `os.replace(tmp_path, nb_file)` + cleanup on failure. Zero `umask` exposure window!
5. **Bounded Drive Sync Budget (`_get_valid_drive_access_token` L1991–2056 & `sync_serve_notebook_to_google_drive` L4067–4236):**
   - Add `timeout_sec: float = 10.0` to `_get_valid_drive_access_token()`.
   - Add `timeout_budget_sec: Optional[float] = None` and `prebuilt_notebook_bytes: Optional[bytes] = None` to `sync_serve_notebook_to_google_drive()`.
   - When `timeout_budget_sec` is set (e.g. `10.0`): enforce cumulative wall-clock deadline across OAuth token refresh + Drive search + Drive upload (`PATCH`/`POST`). On budget expiry, missing token, or `invalid_grant`, set `LAST_DRIVE_SYNC_ERROR` and return `None` cleanly (`raise_on_error=False`).
6. **New Orchestrator Function `prepare_manual_colab_notebook(...) -> Dict[str, Any]`:**
   - Parameters: `repo_dir=None, session_slug=None, model_alias=None, bearer_token=None, gpu_override=None, stack_preset=None, stack_models=None, agent_counts=None, model_allocations=None, enable_vision=None, engine_preference=None, gguf_repo_id=None, gguf_file=None, max_model_len=None, attempt_drive_sync=True, drive_timeout_budget_sec=10.0`.
   - Behavior:
     1. Mints `sk-plato-<64hex>` if `bearer_token` is empty/None.
     2. Synthesizes `.ipynb` bytes ONCE via `_build_headless_drive_notebook_bytes(..., include_local_secrets=True)`.
     3. Atomically writes local `0o600` `.ipynb` FIRST via `_write_ephemeral_local_notebook(..., prebuilt_notebook_bytes=nb_bytes)` (`<= 2.0 s` budget).
     4. If `attempt_drive_sync`: calls `sync_serve_notebook_to_google_drive(..., raise_on_error=False, timeout_budget_sec=drive_timeout_budget_sec, prebuilt_notebook_bytes=nb_bytes)` (`<= 10.0 s` bounded). Never raises on Drive failure.
     5. Checks `_resolve_configured_gcs_bucket_and_project(project_root)` to set `gcs_discovery_enabled` and `gcs_bucket`.
     6. Returns structured dict `{ok, session_slug, model_alias, gpu_tier, engine_preference, enable_vision, max_model_len, bearer_token, local_notebook_path, local_write_ms, colab_url, drive_synced, drive_error, drive_sync_ms, gcs_discovery_enabled, gcs_bucket}`.
7. **Warm Discovery & Registry Metadata Preservation:**
   - `discover_warm_colab_endpoints()` (L6695–6905): propagate `launch_mode` / `ownership_mode` / `manual_launch` from `cand` and `lease_info` into `enriched` records for both `exact_model_loaded` and `compatible_warm_switch` results.
   - `ensure_colab_serving_endpoint()` (L7400–8356):
     - Add optional `launch_mode: Optional[str] = None`.
     - Step 1 (L7714–7798): preserve `launch_mode` / `ownership_mode` / `manual_launch` and `daemon_pid=None` when re-registering manual records; do not kill/terminate nonexistent daemon on tier mismatch for manual records.
     - Step 1b (L7875–8055): propagate `launch_mode` / `ownership_mode` from `warm_cand` / `lease_meta` onto adopted borrower records.
     - Step 2 (GCS, L8083–8115): if `launch_mode == "manual"`, pass `launch_mode="manual"` context when verifying and registering GCS-discovered manual endpoints; otherwise enforce strict FR-7.1 check.
     - `_register_owner_lease_for_record()`: pass `launch_mode` to `acquire_lease()`.

### 4.6 `platodoom/terminal_ui.py` (Cancel-on-Esc & Non-Blocking External Wakeup for Manual Wait)
1. **New Exception Class:**
   - `class EscapeCancelError(Exception): pass` (clean, distinct from `KeyboardInterrupt` so `Esc` vs `Ctrl+C` return codes and notices stay deterministic).
2. **`InteractiveLineEditor.readline()` (L598–840):**
   - Add backward-compatible optional keyword arguments:
     - `cancel_on_esc: bool = False`
     - `wakeup_fd: Optional[int] = None` (POSIX read fd of a self-pipe signaled by background GCS poller)
     - `on_wakeup: Optional[Callable[[], Optional[str]]] = None` (invoked when `wakeup_fd` becomes readable; if it returns a non-empty string URL, clears the rendered prompt line cleanly and returns that discovered URL!)
   - Implementation:
     - When `wakeup_fd is not None`: before calling `read_key_event(eff_fd)`, call `r_ready, _, _ = select.select([eff_fd, wakeup_fd], [], [], None)`. If `wakeup_fd in r_ready`, drain pipe bytes (`os.read(wakeup_fd, 64)`) and invoke `on_wakeup()`; if non-empty string returned -> clear rendered block, emit newline, return discovered value immediately.
     - When `kind == "esc"` and `cancel_on_esc`: clear rendered block, reset `_prev_cursor_row = 0`, raise `EscapeCancelError()`.
     - Default (`cancel_on_esc=False`, `wakeup_fd=None`): 100% identical to existing REPL idle behavior (zero regression to FS-024 PTY tests!).
3. **Interactive Launch-Mode Raw Selector Helper (or in `repl.py` reusing `RawTerminalGuard` + `read_key_event`):**
   - Keep `terminal_ui.py` purely primitive (`RawTerminalGuard`, `read_key_event`, `InteractiveLineEditor`, `EscapeCancelError`) and put prompt copy/presentation inside `platodoom/repl.py`.

### 4.7 `platodoom/session.py` (`PlatoSession` Lifecycle, `/connect`, `/status`, `/exit`, `/shutdown`, Disconnect Recovery)
1. **`BUILTIN_SLASH_COMMANDS` (L99–133):** Add `"/connect"`.
2. **`PlatoSession.__init__()` (L1569–2031):**
   - Add optional keyword parameter `colab_launch_mode: Optional[str] = None`.
   - Resolve `self.colab_launch_mode: str = normalize_colab_launch_mode(colab_launch_mode or (self.config.get("colab") or {}).get("launch_mode") or self.config.get("colab_launch_mode"), default="ask")`.
   - Track live ownership fields:
     - `self.endpoint_launch_mode: Optional[str] = "external" if self._explicit_endpoint_requested else (str(kwargs.get("endpoint_launch_mode") or "").strip().lower() or None)`
     - `self.ownership_mode: Optional[str] = _launch_mode_to_ownership_mode(self.endpoint_launch_mode)` (`"manual_colab"` / `"background_colab"` / `"external"` / `None`)
     - `self._prepared_manual_notebook: Optional[Dict[str, Any]] = None`
     - `self._launch_mode_prompt_handler: Optional[Callable[[], Optional[str]]] = None`
     - `self._manual_launch_handler: Optional[Callable[[], Optional[Dict[str, Any]]]] = None`
   - Persist `launch_mode`, `endpoint_launch_mode`, `ownership_mode`, `manual_launch` (bool), and `colab_launch_mode` in `save_state()` (`endpoint.json`, `colab_endpoint.json`, `session.json`).
   - Preserve `endpoint_launch_mode`, `ownership_mode`, `colab_launch_mode` inside `resume_conversation()`'s `live_compute_snapshot` (L2520–2545) and cold `endpoint.json` load (L2690–2715), `start_new_conversation()`, and `clear_conversation()`.
3. **New Pure URL Input Parser (`parse_manual_endpoint_input`):**
   - `parse_manual_endpoint_input(raw_text: str) -> Tuple[Optional[str], Optional[str], Optional[str]]` -> `(normalized_v1_url, token_override, error_message)`:
     - Extracts embedded `endpoint_url` from `SANDCASTLE_COLAB_ENDPOINT_JSON:{...}` or `PLATODOOM ... PUBLIC ENDPOINT ...: https://...` if user pasted the entire Cell 5 output line.
     - Parses optional `--token <tok>` / `token=<tok>` (or positional second token in `/connect <url> <tok>`).
     - Validates via `urllib.parse.urlparse()`: scheme MUST be `http` or `https`, `netloc` MUST be non-empty and contain no whitespace/control chars. Rejects malformed strings immediately with actionable error message.
     - Normalizes via `normalize_colab_endpoint_url()`.
4. **New Method `PlatoSession.connect_manual_endpoint(...) -> Dict[str, Any]`:**
   - Signature: `connect_manual_endpoint(self, raw_url: str, *, bearer_token: Optional[str] = None, probe_timeout_sec: float = 5.0, dns_retry_window_sec: float = 15.0, verify_inference: bool = False, discovery_source: str = "manual_paste") -> Dict[str, Any]`.
   - Steps:
     1. Parse & validate `raw_url` via `parse_manual_endpoint_input()`. On invalid syntax -> return `{ok: False, error_code: "INVALID_ENDPOINT_URL", error: ...}`.
     2. Resolve token: explicit `bearer_token` or parsed `token_override` if provided, else `self.bearer_token`.
     3. Probe live server via `probe_colab_qwen_endpoint(norm_url, api_key=eff_token, bearer_token=eff_token, timeout_sec=min(float(probe_timeout_sec), 5.0), verify_inference=verify_inference, expected_model=None, dns_retry_window_sec=dns_retry_window_sec, dns_retry_interval_sec=1.5, fetch_health=True)`.
     4. Handle failures deterministically (NEVER leave partial/corrupt online state):
        - `probe.get("auth_error")` or `probe.get("http_status") in (401, 403)` -> return `{ok: False, auth_error: True, http_status: ..., error_code: "COLAB_ENDPOINT_UNAUTHORIZED", error: "Authentication failed (HTTP 401/403): the server rejected the session bearer token. Ensure you ran the notebook generated for this session, or supply the matching token via `--token <token>`."}`.
        - Not `probe.get("online")` -> return `{ok: False, endpoint_state: probe.get("endpoint_state"), error_code: ..., error: probe.get("error") or "Endpoint probe failed"}`.
        - If `self.enable_vision is True` and live probe reports `vision=False` -> return `{ok: False, error_code: "VISION_MISMATCH", error: ...}`.
     5. Success transition -> release any prior lease if URL changed, bind manual ownership:
        - `self.endpoint_url = norm_url`, `self.bearer_token = eff_token`
        - `self.endpoint_launch_mode = "manual"`, `self.ownership_mode = "manual_colab"`
        - `self.gpu_role = "owner"`, `self.owner_session_slug = self.session_slug`
        - `self.owned_daemon_pid = None`, `self.adopted_daemon_pid = None`, `self.daemon_pid = None`, `self.daemon_session_slug = None`
        - Ingest live telemetry (`_ingest_live_telemetry(probe)`, `_ingest_live_telemetry(probe.get("health"))`), update `self.resident_models`, reconcile `self.active_model` if server serves a recognized model distinct from initial default, refresh system prompt.
        - Call `register_colab_qwen_endpoint(...)` with `launch_mode="manual"`, `manual_launch=True`, `ownership_mode="manual_colab"`, `daemon_pid=None`, `owned_daemon_pid=None`, `discovery_source=discovery_source`, and all live telemetry fields.
        - Call `acquire_lease(norm_url, session_slug=self.session_slug, role="owner", consumer_type=self._consumer_type, consumer_pid=os.getpid(), model_alias=self.active_model, gpu_tier=self.gpu_tier, daemon_pid=None, daemon_session_slug=None, launch_mode="manual", workspace_dir=self.workspace_dir, env=self.env)`.
        - Call `self.save_state()` and `self._sync_standby_if_small()`.
        - Return structured `{ok: True, status: "Online", endpoint_url, launch_mode: "manual", ownership_mode: "manual_colab", active_model, gpu_tier, vram_total_gb, host_ram_total_gib, active_engine, memory_placement, active_context_length, vision, discovery_source}`.
5. **Warm Adoption Ownership Propagation (`_adopt_warm_endpoint_record`, L3225–3385):**
   - Derive `adopted_lm` from `record.get("launch_mode")` / `record.get("endpoint_launch_mode")` / `lease_info.get("launch_mode")` / `("manual" if record.get("manual_launch") else ("background" if live_owner_dpid else None))`.
   - Set `self.endpoint_launch_mode = adopted_lm` and `self.ownership_mode = _launch_mode_to_ownership_mode(adopted_lm)`.
   - Pass `launch_mode=self.endpoint_launch_mode` to `acquire_lease()` when `eff_role == "owner"`.
6. **Provisioning Gate in `ensure_endpoint()` (L3616–3948) & `switch_model()` (L5270–5370):**
   - In `ensure_endpoint()`: right before spawning headless Selenium (`ensure_colab_serving_endpoint`):
     - If `self.colab_launch_mode == "ask"` and `callable(self._launch_mode_prompt_handler)`: prompt interactively; on `None` raise `KeyboardInterrupt("Colab launch cancelled.")`.
     - If `self.colab_launch_mode == "manual"`:
       - If `callable(self._manual_launch_handler)`: invoke it; if it succeeds and sets `self.endpoint_url`, return live status dict; if cancelled, raise `KeyboardInterrupt("Manual Colab launch cancelled.")`.
       - Else: raise `RuntimeError("Manual Colab launch mode was explicitly requested in a non-interactive environment with no live endpoint URL. Launch your Colab notebook manually and pass --endpoint <https-tunnel-url> (or use --background-colab).")`.
     - Otherwise (background mode): call `ensure_colab_serving_endpoint(...)` and set `self.endpoint_launch_mode = rec.get("launch_mode") or "background"`, `self.ownership_mode = _launch_mode_to_ownership_mode(self.endpoint_launch_mode)`.
   - In `switch_model()`:
     - Add `"fetch_health": True` to `post_kwargs` (L5337) so hot-switching engines/models on Manual (or Background) Colab refreshes live `active_engine`, `memory_placement`, `active_context_length`, `gpu_tier`, and `vision`.
     - When `transition_mode == "isolated_gpu"` and `self.colab_launch_mode == "manual"`: never silently spawn headless Selenium; delegate to `self._manual_launch_handler` if bound, else raise actionable `RuntimeError`.
     - Preserve `self.endpoint_launch_mode` / `self.ownership_mode` across in-place switch.
7. **Mid-Session Disconnect, Daemon Check, Standby Sync & Teardown:**
   - `_is_bound_daemon_alive()` (L3950–3975): if `self.endpoint_launch_mode == "manual"`, return `None` immediately.
   - `_sync_standby_if_small()` (L3045–3078): include `"launch_mode": self.endpoint_launch_mode`, `"ownership_mode": self.ownership_mode`, `"manual_launch": self.endpoint_launch_mode == "manual"`, and set `"daemon_pid": None if self.endpoint_launch_mode == "manual" else (self.owned_daemon_pid or self.adopted_daemon_pid or os.getpid())`.
   - `_recover_or_classify_endpoint()` (L7655–7693):
     - Report real `http_status` (`401` or `403`) on auth failure.
     - On `tunnel_unreachable` when `self.endpoint_launch_mode == "manual"`: clear `endpoint_url`, `endpoint_launch_mode`, `ownership_mode`, release lease, save state (`Offline`), and return manual-specific message (`"Manual Colab endpoint at <url> is offline/unreachable (browser tab closed, runtime disconnected, or tunnel expired). Cleared stale attachment; use /connect <url> to attach a live endpoint or send a message to start a new launch."`).
   - `handle_slash_command()` (L5850–7241):
     - **`/connect [<url>] [--token <tok>]`:** If `arg` provided -> call `self.connect_manual_endpoint(arg)` and return formatted connected summary or actionable error. If no `arg` -> return `{"ok": False, "handled": True, "command": "/connect", "needs_interactive_handoff": True, "output": "Usage: /connect <https-tunnel-url> [--token <bearer-token>]"}` (intercepted by `repl.py` in interactive sessions to launch the full manual handoff flow!).
     - **`/status`:** Add `colab_launch_mode`, `launch_mode`, `ownership_mode`, `ownership_label` to dict and `| Launch: <ownership_label>` to `output`.
     - **`/exit` / `/quit`:** When `had_endpoint` and `self.endpoint_launch_mode == "manual"`: emit honest browser-tab reminder (`"Exiting platodoom REPL. Local session lease released. Reminder: your Manual Colab browser tab is still running under your control — disconnect it in Google Colab when finished (or use /shutdown next time to remotely unassign the runtime)."`).
     - **`/help`:** Document `/connect [<url>] [--token <tok>]`.
   - `shutdown(force=False)` (L5616–5848):
     - Borrower path unchanged (detaches safely; never kills owner's manual runtime).
     - Manual owner path (when `self.endpoint_launch_mode == "manual"`): still enforces active-borrower refusal unless `force=True`; issues authenticated `POST /v1/internal/shutdown {"unassign_runtime": true}`, skips `terminate_directory_daemon` (0 Selenium daemons to kill), calls `mark_endpoint_forced_offline` + `mark_endpoint_offline`, clears `endpoint_launch_mode` / `ownership_mode`, saves state, and returns honest notice that remote unassignment was requested while the user's browser tab itself stays open until closed.

### 4.8 `platodoom/repl.py` (Interactive Prompt, Manual Handoff UI, Banners, `/connect` & Exit Notices)
1. **Launch-Mode Prompt Gate & UI:**
   - `should_prompt_colab_launch_mode(*, launch_mode: str, is_tty: Optional[bool] = None, non_interactive: bool = False, as_json: bool = False, dry_run: bool = False, no_colab: bool = False, has_explicit_endpoint: bool = False, warm_attached: bool = False, backend: str = "colab") -> bool`
     - Returns `True` iff `launch_mode == "ask"`, `backend == "colab"`, `not warm_attached`, `not has_explicit_endpoint`, `not no_colab`, `not dry_run`, `not non_interactive`, `not as_json`, and `tty_ok`.
   - `prompt_colab_launch_mode(*, model_alias: str, gpu_tier: str, engine_preference: str = "auto", input_fn: Optional[Callable[[str], str]] = None, output_fn: Callable[[str], None] = print) -> Optional[str]`
     - Renders in `<= 100 ms` (`0` network/browser calls).
     - Displays boxed/highlighted warning explicitly stating: **`Warning: Google Colab prefers manual launches.`** (explaining Colab's regular browser UI reliably leases the requested GPU tier, whereas headless Selenium background launches are frequently downgraded to smaller GPUs like an L4).
     - Displays:
       - `[1] Manual launch (Recommended)`
       - `[2] Background launch (Headless Selenium)`
     - On interactive POSIX TTY (`input_fn is None and is_interactive_tty()`): uses `RawTerminalGuard` + `read_key_event` supporting bare `Enter` -> `"manual"`, `Up`/`Down` toggle + `Enter`, typing `1`/`2`/`m`/`b` + `Enter` (draining the newline cleanly with zero leaked bytes!), instant `Esc` -> returns `None` (clean cancel), `Ctrl+C` -> raises `KeyboardInterrupt`, `Ctrl+D`/`EOF` -> raises `EOFError`.
     - With injected `input_fn` (tests / non-raw): reads line, maps `""`/`"1"`/`"m"`/`"manual"` -> `"manual"`, `"2"`/`"b"`/`"background"` -> `"background"`, `"\x1b"`/`"q"`/`"cancel"` -> `None`, `"\x03"` -> `KeyboardInterrupt`, `"\x04"` -> `EOFError`; re-prompts on invalid text.
2. **Manual Colab Handoff Flow:**
   - `run_manual_colab_launch_flow(session: PlatoSession, *, input_fn: Optional[Callable[[str], str]] = None, output_fn: Callable[[str], None] = print, line_editor: Optional[Any] = None, gcs_poll_interval_sec: float = 3.0) -> Dict[str, Any]`
     - **State 1:** Calls `prepare_manual_colab_notebook(...)` using `session`'s active model, GPU tier, engine preference, GGUF overrides, `explicit_max_model_len`, `enable_vision`, `session_slug`, and `bearer_token`. Syncs `session.bearer_token = prep["bearer_token"]` and stores `session._prepared_manual_notebook = prep`.
     - Renders clear handoff panel:
       - If `prep["drive_synced"]`: clickable `Open in Google Colab: <colab_url>` + local `0o600` `.ipynb` path.
       - If not `prep["drive_synced"]`: concise non-fatal note (`Google Drive sync unavailable (<short reason>) — using local notebook file instead.`) + exact local `0o600` `.ipynb` path.
       - Plain 4-step instructions (open Colab / upload `.ipynb` -> Runtime -> Change runtime type -> select desired GPU -> Run all -> paste public HTTPS tunnel URL below; bearer token paired automatically).
     - **State 2 + State 3 Loop (Zero Hardcoded Wall-Clock Cutoff):**
       - If `prep["gcs_discovery_enabled"]` and `input_fn is None and is_interactive_tty()`: creates POSIX self-pipe `(wake_r, wake_w)` + daemon poller thread polling `fetch_gcs_published_endpoint(repo_dir=session.workspace_dir, session_slug=session.session_slug)` every `gcs_poll_interval_sec` until `stop_event.is_set()`; passes `wakeup_fd=wake_r` + `on_wakeup` into `InteractiveLineEditor.readline(..., cancel_on_esc=True, save_history=False)`. Always stops thread and closes pipe fds in `finally:`.
       - Accepts pasted URL (or auto-discovered GCS URL). If empty line -> reminds user to paste URL or press `Esc`/`Ctrl+C` to cancel.
       - Calls `res = session.connect_manual_endpoint(raw_url, discovery_source=src)`.
       - If `res["ok"]`: displays concise connected confirmation (`Online (Manual Colab) · <model> · <gpu> · <engine> · <placement> · ctx=<N>`) and returns `{ok: True, connected: True, cancelled: False, ...}`.
       - If not `res["ok"]` (malformed URL, HTTP `401`/`403`, unreachable): displays exact error diagnostic (`red(...)`) and loops cleanly so user can re-paste a corrected URL (or `<url> --token <tok>`) or cancel via `Esc`/`Ctrl+C` without crashing!
       - On `EscapeCancelError` / `EOFError` -> ensures `session.endpoint_url = None`, `session.save_state()` (status `"Offline"`), returns `{ok: False, connected: False, cancelled: True, cancel_reason: "esc"}`.
       - On `KeyboardInterrupt` -> ensures `session.endpoint_url = None`, `session.save_state()` (status `"Offline"`), returns `{ok: False, connected: False, cancelled: True, cancel_reason: "ctrl_c"}`.
3. **Truthful Banners, Exit Notice & REPL Wiring:**
   - `format_ownership_label(session) -> str` and `format_repl_exit_notice(session) -> str`: shared helpers used by `render_session_banner()`, `render_compact_top_left_welcome()`, and all `run_interactive_repl()` exit handlers (`Ctrl+C`, `Ctrl+D`, `/exit`) so Manual Colab sessions ALWAYS display **Manual Colab** and remind the user on exit that their manual browser tab remains running under their control.
   - Inside `run_interactive_repl()`:
     - Bind `session._launch_mode_prompt_handler` and `session._manual_launch_handler` when interactive.
     - Handle `/connect` in the slash command switch: if `cmd_arg` is empty, run `run_manual_colab_launch_flow(session, input_fn=input_fn, output_fn=output_fn, line_editor=line_editor)`; else call `session.handle_slash_command(stripped)`.
     - If `auto_provision_on_start=True` and `session.endpoint_url is None`: honor `session.colab_launch_mode` (prompt if `"ask"`, run manual handoff if `"manual"`, else background Selenium).

### 4.9 `platodoom/cli.py` (CLI Flags, Startup Gate & Non-Interactive Safety)
1. **`build_arg_parser()` (L598–690):**
   - Add mutually exclusive group:
     - `--colab-launch` (`dest="colab_launch_mode"`, `choices=("ask", "manual", "background")`, `default=None`)
     - `--manual-colab` (`dest="colab_launch_mode"`, `action="store_const"`, `const="manual"`)
     - `--background-colab` (`dest="colab_launch_mode"`, `action="store_const"`, `const="background"`)
2. **`main()` (L890–1580):**
   - Forward `args.colab_launch_mode` into `cli_overrides["colab_launch_mode"]` when not `None`.
   - Pass `"colab_launch_mode": cfg.get("colab_launch_mode")` in `session_kwargs`.
   - After warm-attach attempts (L1337) and pre-boot Vision prompt (L1399), when `session.endpoint_url is None` and `not args.endpoint` and `not args.no_colab` and `not args.dry_run` and `str(cfg.get("default_backend", "colab")).lower() == "colab"`:
     - **Interactive TTY path (`args.prompt is None` and not `args.non_interactive` and not `args.json` and `sys.stdin.isatty()`):**
       - If `should_prompt_colab_launch_mode(...)`: call `chosen = prompt_colab_launch_mode(...)`. On `KeyboardInterrupt` -> `emit_terminal_goodbye(force=True); return 130`. On `EOFError` or `chosen is None` -> print `"Colab launch cancelled (0 browser or daemon processes spawned)."` + `emit_terminal_goodbye(force=True); return 0`. Set `session.colab_launch_mode = chosen`.
       - If `session.colab_launch_mode == "manual"`: call `handoff = run_manual_colab_launch_flow(session)`. If `handoff.get("cancelled")`: `emit_terminal_goodbye(force=True); return 130 if handoff.get("cancel_reason") == "ctrl_c" else 0`.
     - **Non-interactive path (`args.prompt is not None` or `args.non_interactive` or `args.json` or `not sys.stdin.isatty()`):**
       - If `session.colab_launch_mode == "ask"`: set `session.colab_launch_mode = "background"` (non-blocking scripted default).
       - If `session.colab_launch_mode == "manual"` and `args.prompt is None`: fail fast with exit code `1` (or JSON error when `--json`) explaining `--endpoint <url>` or `--background-colab`. (When `args.prompt` is provided, non-local prompts fail fast inside `session.ensure_endpoint()`, while local slash commands like `-p "/help"` still succeed cleanly!)
3. **`_cmd_sessions()` (L358–375):** Copy `"launch_mode"` and `"ownership_mode"` from `list_active_sessions()` and lease records into session summary output.

### 4.10 `platodoom/swarm.py` & `platodoom/standby.py` (Session Inspection & Standby Parity)
- **`platodoom/swarm.py:list_active_sessions` -> `_enrich_daemon_liveness()` (L568–615):**
  - Detect manual ownership via `is_manual_launch_record(rec, lease_info)`.
  - Populate `rec["launch_mode"]` and `rec["ownership_mode"]`.
  - When manual and status is not `"offline"`: set `rec["liveness_status"] = "manual_colab"` (never `"unattended"` or `"stale_daemon_dead"`).
- **`platodoom/standby.py:sync_standby_from_live_small_endpoint()` (L311–380):**
  - Preserve `launch_mode` (`"manual"` / `"background"`), `ownership_mode`, and `manual_launch`.
  - When `launch_mode == "manual"`: set `"daemon_pid": None` (never fabricate `os.getpid()`!).

---

## 5. Operational Budgets & Failure-Mode Enforcement Matrix

| Budget / Edge Case (FS-032 `§4`–`§5`) | Architectural Enforcement Mechanism | Verification Target |
|---|---|---|
| **Startup prompt `<= 100 ms`; `0` spawned browsers** | Zero selenium/drive/HTTP imports or calls before `prompt_colab_launch_mode()` returns; warm scan exits in `< 2 ms` when 0 warm files exist. | PTY wall-clock measurement `< 100 ms` + process/spy assertion (`0` `spawn_directory_keepalive_daemon` / Chrome / chromedriver calls). |
| **Local `.ipynb` synthesis `<= 2.0 s`, atomic `0o600`** | Single in-memory synthesis + `mkstemp` + `fchmod(0o600)` + `fsync` + `os.replace` executed BEFORE Drive sync. | Assert `stat.S_IMODE == 0o600`, valid JSON, stamped secrets/config, `local_write_ms < 2000`. |
| **Drive OAuth `invalid_grant` / missing / slow `<= 10.0 s`** | `sync_serve_notebook_to_google_drive(..., raise_on_error=False, timeout_budget_sec=10.0)` caps cumulative OAuth+search+upload; never raises on error. | Live loopback OAuth returning HTTP 400 `invalid_grant`, missing token file, and slow mock verifying bounded fallback `< 10.0 s`. |
| **Probe `<= 5.0 s`, zero wait cutoff, HTTP `401`/`403` fail-fast** | `strict_timeout <= 5.0 s`; `dns_retry_window_sec=15.0` ONLY on transient DNS errors; `401`/`403` exit immediately on attempt 1; State 2 wait loop has no wall-clock timer. | Live loopback HTTP server returning `401`, `403`, `200`, plus malformed URL recovery in same session. |
| **FR-7.1 Manual Exemption vs. Orphaned Background Rejection** | `is_endpoint_daemon_verified()` checks `is_manual_launch_record(record, lease_info)` before daemon-PID checks; `unattended=True` or unmarked background records with missing/dead PID return `False`. | Direct unit + integration tests proving manual passes (`daemon_pid=None`) and orphaned background is rejected. |
| **Clean `Esc` / `Ctrl+C` Cancel** | `EscapeCancelError` + `KeyboardInterrupt` tear down GCS poller/self-pipe, clear `endpoint_url=None`, persist `status="Offline"`, spawn `0` background processes. | Real PTY test sending `\x1b` and `\x03` at both launch prompt and URL wait prompt; inspect `endpoint.json` (`Offline`) and child PIDs (`0`). |
| **Mid-Session Manual Tab Closure** | `_is_bound_daemon_alive()` returns `None` for manual endpoints; `_recover_or_classify_endpoint()` marks `Offline` with manual-tab-disconnected diagnostic. | Shut down loopback HTTP server mid-session; verify clean `Offline` transition and accurate diagnostic without daemon-crash text. |

---

## 6. Dependency Graph & Execution DAG (Single-Implementer Ordered Plan)

Because Stage 3 runs with a single implementer (`architecture-implementer`) in one worktree, the execution DAG orders edits bottom-up from zero-dependency foundational primitives to UI/CLI wiring and ends with comprehensive isolated runtime verification. Nodes inside the same phase have no mutual circular dependencies and may be edited together in batched tool calls.

```mermaid
flowchart TD
    P1A["Phase 1A: platodoom/config.py\n(colab.launch_mode 5-level schema & validator)"]
    P1B["Phase 1B: bin/platodoom.mjs & src/index.mjs\n(mirror colab.launch_mode default & resolver)"]
    P1C["Phase 1C: curation/api_client.py\n(HTTP 401 & 403 fail-fast auth probes)"]
    P1D["Phase 1D: platodoom/leases.py\n(launch_mode in lease schema, acquire & migrate)"]
    P1E["Phase 1E: platodoom/terminal_ui.py\n(EscapeCancelError, cancel_on_esc & wakeup_fd)"]

    P2A["Phase 2A: scripts/provision_colab_serving.py\n(is_manual_launch_record, FR-7.1 exemption,\natomic 0o600 .ipynb, bounded <=10s Drive sync,\nGCS env stamping, prepare_manual_colab_notebook)"]
    P2B["Phase 2B: platodoom/standby.py & platodoom/swarm.py\n(no fabricated daemon_pid; manual_colab liveness)"]

    P3["Phase 3: platodoom/session.py\n(parse_manual_endpoint_input, connect_manual_endpoint,\n/connect, /status, /exit, /shutdown, ensure_endpoint gate,\nfetch_health on switch_model, manual disconnect recovery)"]

    P4["Phase 4: platodoom/repl.py\n(should_prompt_colab_launch_mode, prompt_colab_launch_mode,\nrun_manual_colab_launch_flow w/ self-pipe GCS poller,\ntruthful banners, welcome & exit reminders)"]

    P5["Phase 5: platodoom/cli.py\n(--colab-launch / --manual-colab / --background-colab,\n§2.1 startup gate, non-interactive fail-fast/parity,\n_cmd_sessions launch_mode copy)"]

    P6A["Phase 6A: tests/test_qwen4_cli_session_vision.py\n(minimal mock alignment for startup launch prompt)"]
    P6B["Phase 6B: tests/test_fs032_part1_manual_colab_launch.py\n(real PTY + real loopback HTTP servers covering all §6.1 AC 1-6)"]

    P7["Phase 7: Full Verification Gate\n(pytest Part 1 suite + fs015 + fs029 + qwen4_vision +\nfs024 PTY + bundle parity + 0 stray processes)"]

    P1A --> P1B
    P1A --> P2A
    P1C --> P2A
    P1D --> P2A
    P1D --> P2B
    P2A --> P2B
    P2A --> P3
    P2B --> P3
    P1C --> P3
    P1D --> P3
    P1E --> P4
    P2A --> P4
    P3 --> P4
    P1A --> P5
    P3 --> P5
    P4 --> P5
    P5 --> P6A
    P5 --> P6B
    P6A --> P7
    P6B --> P7
```

### Phase-by-Phase Execution Checklist for `architecture-implementer`
1. **Phase 1 (Parallel-Safe Foundations):** Edit `platodoom/config.py`, `bin/platodoom.mjs`, `src/index.mjs`, `curation/api_client.py`, `platodoom/leases.py`, `platodoom/terminal_ui.py`.
2. **Phase 2 (Provisioning & Registry Core):** Edit `scripts/provision_colab_serving.py`, `platodoom/standby.py`, `platodoom/swarm.py`. Verify immediately that `pcs.render_checked_in_serve_notebook_bytes() == Path("notebooks/serve_sandcastle_vllm.ipynb").read_bytes()`.
3. **Phase 3 (Session State Machine):** Edit `platodoom/session.py` (`PlatoSession` ownership model, `connect_manual_endpoint`, `/connect`, `/status`, `/exit`, `/shutdown`, `ensure_endpoint`, `switch_model`, `_recover_or_classify_endpoint`, `_is_bound_daemon_alive`, `_sync_standby_if_small`).
4. **Phase 4 (Interactive Terminal UX & Manual Handoff):** Edit `platodoom/repl.py` (launch-mode prompt with prominent warning & `Enter` default, manual handoff flow with atomic `.ipynb` + Drive fallback + bracketed-paste URL input + non-blocking GCS self-pipe poller, truthful banners/welcome/exit notices, `/connect` wiring).
5. **Phase 5 (CLI Entrypoint & Non-Interactive Safety):** Edit `platodoom/cli.py` (flags, `§2.1` startup gate order, non-interactive fail-fast/parity, `_cmd_sessions`).
6. **Phase 6 (Test Alignment & Comprehensive Live Runtime Suite):**
   - Minimally align `tests/test_qwen4_cli_session_vision.py` (patch `prompt_colab_launch_mode` in the Vision-specific `cli.main()` tests).
   - Author `tests/test_fs032_part1_manual_colab_launch.py` covering every single `§6.1` acceptance criterion (1–6), every Part 1 `§4` budget, and every Part 1 `§5` edge case using isolated temp homes, real `pty.openpty()` subprocesses, and real loopback `ThreadingHTTPServer` HTTP servers (fake OAuth `invalid_grant` + Drive upload + fake Colab Port-8000 OpenAI supervisor).
7. **Phase 7 (Verification Gate — `{correct required outputs}`):**
   - Run `pytest` on:
     - `tests/test_fs032_part1_manual_colab_launch.py`
     - `tests/test_qwen4_cli_session_vision.py`
     - `tests/test_fs015_local_control_plane.py`
     - `tests/test_fs029_native_engine_lifecycle_no_timers.py`
     - `tests/test_fs024_terminal_ux_and_routing.py` (excluding any pre-existing unrelated assertion if clearly documented, while verifying 100% bundle parity between `platodoom/bundle.py` and `bin/platodoom.mjs`).
   - Run `node` check verifying `src/index.mjs:resolvePlatoConfig()` resolves `colab.launch_mode` across defaults, env, and CLI overrides.
   - Verify `git diff --stat` touches ZERO out-of-scope files (`curation/colab_server.py`, `platodoom/catalog.py`, `notebooks/serve_sandcastle_vllm.ipynb`, films/rsi/afk/etc.) and leaves `0` stray processes or modifications under real `~/.platodoom/sessions/`.

