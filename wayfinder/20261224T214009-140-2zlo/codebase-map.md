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
