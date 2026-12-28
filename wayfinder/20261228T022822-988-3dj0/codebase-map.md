# Codebase & Runtime Dataflow Map — FS-044 Part 3 of 6
**Provider Outage Cooldowns, Terminal Cold-Boot Circuit Breakers, Fast Warm-Reconnect Wakeup, Single-Alert Telegram Discipline & Outer-Loop RSI Outage Hygiene**

**Run ID:** `20261228T022822-988-3dj0`  
**Authoritative Spec & Glossary:** `functional_specification_044.md` (`§1 [ERR-04, ERR-05 quota]`, `§1.3 [P-04, P-05]`, `§4.1`, `§4.2 #1–#2`, `§4.3`, `§6`, `§8 rows 4–5`, `§9 rows 1, 6, 7, 9, 10`, `§10 #4, #5a & #7`) and `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`).

---

## 1. Scope Boundaries & Prerequisite State on `main`

### 1.1 Already Merged Prerequisites (Read-Only Contracts)
- **FS-044 Part 1 (`1726dde`):** Active Colab Cell-6 supervision, headless readiness, and terminal cold-boot classification in `scripts/provision_colab_serving.py`:
  - `COLAB_COLD_BOOT_ERROR_SESSION_LIMIT = "COLAB_SESSION_LIMIT"` (`L392`)
  - `COLAB_COLD_BOOT_ERROR_VLLM_INCOMPATIBLE = "COLAB_VLLM_INCOMPATIBLE"` (`L393`)
  - `COLAB_COLD_BOOT_ERROR_AUTH_EXPIRED = "COLAB_AUTH_EXPIRED"` (`L394`)
  - `TERMINAL_COLD_BOOT_ERROR_CODES = frozenset({COLAB_SESSION_LIMIT, COLAB_VLLM_INCOMPATIBLE, COLAB_AUTH_EXPIRED})` (`L395–L399`)
  - `ColabColdBootError(RuntimeError)` (`L402–L432`) carrying `.error_code`, `.terminal_cold_boot: bool`, `.reason`, `.stage`, `.category`, `.details`, `.to_dict()`
  - `classify_colab_cold_boot_error(reason="", *, dialog_errors=None, session_limit_dialogs=None, fatal_unassign=None, current_url=None, explicit_error_code=None) -> Dict[str, Any]` (`L435–L590`)
  - `platodoom/session.py:ensure_endpoint()` (`L4179–L4550`) calls `ensure_colab_serving_endpoint(**call_kwargs)` (`L4454`) without swallowing `ColabColdBootError`, so `ColabColdBootError` propagates directly into `platodoom/rsi/omp_runner.py`.
- **FS-044 Part 2 (`ce8a892`):** Multi-round worktree/shim integrity & pre-teardown work preservation (`platodoom/afk/git_stacking.py`, `platodoom/afk/blackboard.py`, `platodoom/afk/coordinator.py`, `platodoom/afk/state.py`):
  - `execute_turn_for_signal` preserves verified commits onto `afk-saved/<turn_id>` (`preserved_branch`, `preserved_commit_sha`) before teardown and formats them via `_format_preserved_work_suffix(preserved_branch, preserved_commit_sha)` (`coordinator.py:L202–L208`).
  - Existing regression test `tests/test_fs044_part2_worktree_shim_preservation.py` (`test_t4b_stage_c_colab_drop_preserves_stage_a_verified_commit`, `L951–L1012`) asserts that on a `COLAB_UNAVAILABLE` drop with preserved work, the single Telegram outage message contains `"Queued"`, `preserved_branch`, and `preserved_commit_sha`, and `collect_afk_status_snapshot()["preserved_work_by_repo"]` retains the entry.

### 1.2 Strictly Deferred Out-of-Scope Surfaces (DO NOT MODIFY in Part 3)
- **Part 4 (§5 Live Vision Truthfulness & Zero-Fallback Text-Only GUI Completion):** `platodoom/afk/llm_runner.py` vision routing (and preferably zero edits to `llm_runner.py` altogether — see §5.2 below), `platodoom/afk/satisfaction_judge.py`, `platodoom/afk/sandcastle_engine.py`, `platodoom/afk/control_plane.py`.
- **Parts 1–2 Completed / Unrelated Surfaces:** `platodoom/afk/git_stacking.py`, `curation/colab_server.py`, `scripts/provision_colab_serving.py`, `notebooks/`.
- **Parts 5–6 (§7 FILMS Cross-Channel Batch Backlog & Studio UI):** `platodoom/films*.py`, `web/`, `server/`, `/Users/diesel/desktop/mycastle`.

---

## 2. Current Project Shape, Entry Points & Storage Architecture

### 2.1 Active Entry Points Relevant to Part 3
| Entry Point | File & Symbol | Role in Runtime Graph |
|---|---|---|
| AFK Daemon (detached / foreground) | `platodoom/afk/appliance.py:handle_afk_on_cli` → `run_appliance_foreground` | Always-on concurrency-1 `EventQueue` consumer, Telegram poller thread, periodic `drain_due_quota_queue` + `run_catch_up_sync`, `LocalWatchers`, `ChoreCalendarTicker`, `SleepWakeMonitor` |
| AFK Single Cycle / Drain / Run-Spec | `platodoom/afk/coordinator.py:run_afk_cycle`, `drain_afk_queue`, `run_single_spec_turn`, `execute_turn_for_signal` | Shared Steps 1–6 turn coordinator used by daemon (`appliance.py`) and one-shot CLI subcommands (`run-once`, `drain`, `run-spec`) |
| AFK CLI Router & Status | `platodoom/afk/cli.py:run_afk_cli` (lazy Part-2 override to `coordinator.py:handle_afk_status_cli`, fallback `cli.py:_handle_status`) | `platodoom afk status [--json]`, `provider`, `telegram`, `on`, `off`, `drain`, `run-once`, `run-spec`, `preflight` |
| Telegram Command Router & Status | `platodoom/afk/human_questions.py:poll_and_process_telegram_updates`, `format_telegram_status_reply` + `platodoom/afk/telegram_commands.py:route_authorized_telegram_message` | Owner-only Telegram `/status`, `/pause`, `/resume`, `/provider set|repo|status`, `/rsi`, task queueing; **note:** Telegram `/status` is rendered by `human_questions.py:format_telegram_status_reply` (not a `format_afk_status` function in `coordinator.py`) |
| Outer-Loop Post-Turn RSI Hook | `platodoom/afk/outer_loop_hook.py:run_post_turn_rsi_hook`, `evaluate_and_maybe_run_improve`, `drain_due_quota_queue`, `check_agy_quota_reserve` | Bridges AFK turn completion/failure into `~/.platodoom/rsi/` scoring, self-improvement, and deferred `quota-queue.json` draining |
| Standalone RSI CLI & AFK Loop | `platodoom/rsi/cli.py:run_rsi_cli` → `platodoom/rsi/afk.py:run_afk_loop`, `run_afk_cycle`; `platodoom/rsi/score.py:run_score_stage`; `platodoom/rsi/improve.py:run_improve_stage` | Standalone `platodoom rsi afk|watch|run|status` sharing `~/.platodoom/rsi/state/` and `ColabEndpointManager` |
| Colab Endpoint Lifecycle | `platodoom/rsi/omp_runner.py:ColabEndpointManager.acquire` | Borrows warm sessions (`discover_warm_colab_endpoints`) or cold-boots 1 VM (`PlatodoomSession.ensure_endpoint`) |

### 2.2 Authoritative Storage Files & Lock Discipline
All files below use cross-process POSIX `fcntl.flock(LOCK_EX)` + in-process `threading.RLock` + atomic `0o600` writes:
1. **`~/.platodoom/rsi/state/quota-queue.json`** (lock `.quota-queue.lock`, owned by `platodoom/rsi/state.py`):
   - Current schema (`_normalize_quota_queue`, `L695–L714`):
     - `version: 1`, `updated_at: Optional[str]`
     - `pending_items: List[Dict]` — deferred `"score"` / `"improve"` RSI jobs (`id`, `kind`, `run_id`, `turn_id`, `manifest_path`, `reasons`, `not_before_iso`, `enqueued_at`, `attempts`)
     - `provider_cooldowns: Dict[str, Dict]` — keyed by `"platodoom-colab"` / `"agy-gemini"`; currently stores ONLY `{"provider", "reset_at_iso", "reason", "recorded_at"}` (missing `outage_active`, `reason_code`, `reason_detail`, `first_failed_at`, `last_failed_at`, `consecutive_failures`, `next_retry_at`, `telegram_notified_at`, `cold_boot_circuit_open`, `cold_boot_circuit_reason_code`, `cold_boot_circuit_reason`, `cold_boot_circuit_opened_at`)
2. **`~/.platodoom/rsi/state/unreviewed-failures.json`** (lock `.unreviewed-failures.lock`, owned by `platodoom/rsi/state.py`):
   - Current schema (`_normalize_unreviewed_failures`, `L155–L176`):
     - `entries: List[Dict]` — scored `FAIL` entries deduped by `(run_id, session_id, scorer_name)`
     - `turn_failure_events: List[Dict]` — AFK turn failures deduped ONLY by `event_id` (`tfe-<turn_id>`), capped at 500; currently mixes coding defects with pure infrastructure outages (`session_ids: []`)
3. **`~/.platodoom/afk/state/event-queue.json`** (lock `.event-queue.json.lock`, owned by `platodoom/afk/event_queue.py`):
   - Durable priority queue (`items[]`, `MAX_QUEUE_ITEMS = 500`) fed by `run_catch_up_sync`, Telegram commands, `WebhookServer`, `ChoreCalendarTicker`, `suggestions.py`, `project_bootstrap.py`, and `human_questions.py`.
4. **`~/.platodoom/afk/state/afk-state.json`** (`platodoom/afk/state.py`):
   - Stores `factory_paused`, `active_turn`, `task_attempts`, `preserved_work_by_repo` (Part 2), `shipped_judge_turns_by_repo`, etc.
5. **`~/.platodoom/afk/state/daemon-status.json`** (`platodoom/afk/appliance.py`):
   - Live daemon heartbeat (`state`, `pid`, `pgid`, `active_turn`, `rss_mib`).

---

## 3. End-to-End Runtime Dataflow & Verified Root-Cause Failure Traces

### 3.1 ERR-04 Root-Cause Trace (177 Run Folders, 2/min Retry Storm, Duplicate Telegram Alerts, 17 Deferred RSI Attempts)
```
Colab disconnects
  -> appliance.py main loop (L549) pops work_signal from EventQueue (ZERO cooldown check!)
  -> coordinator.py:execute_turn_for_signal (L238) creates ~/.platodoom/afk/runs/<turn_id> BEFORE checking provider cooldown
  -> sync_repo_afk_branch_before_turn + provision_turn_worktree creates a full git worktree
  -> run_triage_stage -> llm_runner.run_colab_turn -> omp_runner.ColabEndpointManager.acquire -> EndpointUnreachableError
  -> llm_runner raises PlatodoomRunnerError(code="COLAB_UNAVAILABLE", is_colab_unavailable=True)
  -> coordinator.py (L865) calls record_provider_cooldown("platodoom-colab", cooldown_sec=300.0) [FLAT 300s, NO backoff]
  -> coordinator.py (L872) calls _notify_telegram_optional("⏸ Queued ...") [ZERO per-outage deduplication]
  -> appliance.py (L618) discards return value (doesn't keep signal gated in EventQueue)
  -> 60s later: appliance.py (L568–L587) runs BOTH drain_due_quota_queue() AND run_catch_up_sync() UNCONDITIONALLY
     - run_catch_up_sync scans repos and re-enqueues the exact same work signals (for ALL enrolled repos!)
     - 1s later: wait_for_next() pops repo 1 AND repo 2 -> spawns 2 new run dirs + 2 worktrees + 2 more Telegram alerts!
  -> Meanwhile, in drain_due_quota_queue (outer_loop_hook.py:L628–L691):
     - get_due_quota_work() (rsi/state.py:L759) ONLY checks item["not_before_iso"] (which is None when paused on endpoint_paused!) and NEVER checks provider_cooldowns!
     - For kind=="improve": calls evaluate_and_maybe_run_improve(trigger_run_id=item["run_id"]) -> check_agy_quota_reserve() sees cooldown -> calls enqueue_quota_work() AGAIN with same id -> rsi/state.py:L748 blindly runs merged["attempts"] += 1 (17+ fake attempts during cooldown, ZERO attempt cap!)
     - For kind=="score": does NOT check provider cooldown at all -> invokes run_score_stage -> hits Colab again every 60s!
```

### 3.2 ERR-05 Root-Cause Trace (14+ Tight-Loop `"Too many sessions"` Cold Boots & Empty-Transcript RSI Improve Runs)
```
No warm Colab session -> omp_runner.ColabEndpointManager.acquire() (L697–L705)
  -> ZERO circuit-breaker check before calling session.ensure_endpoint(auto_provision=True, headless_launch=True)
  -> scripts/provision_colab_serving.py raises ColabColdBootError(error_code="COLAB_SESSION_LIMIT", terminal_cold_boot=True)
  -> platodoom/session.py:ensure_endpoint() (L4454) does NOT swallow it -> propagates to omp_runner.py
  -> BUG 1: omp_runner.py does NOT catch ColabColdBootError, does NOT trip any circuit breaker, and does NOT convert it into an EndpointUnreachableError subclass!
  -> BUG 2: llm_runner.py:run_colab_turn() (L1101–L1116) ONLY catches ColabModelMismatchError and EndpointUnreachableError -> raw ColabColdBootError escapes straight into coordinator.py:L894 (`except Exception as exc:`)!
  -> BUG 3: coordinator.py:L896 checks is_transient_infra_error(exc) -> False for "Too many sessions" -> marks turn status="failed", does NOT set skip_rsi=True, does NOT record provider cooldown or trip circuit breaker!
  -> BUG 4: coordinator.py finally (L965) runs run_post_turn_rsi_hook() -> _classify_turn_failure_event() builds unique event_id=f"tfe-{turn_id}" with session_ids=[] -> appends ANOTHER duplicate entry to unreviewed-failures.json!
  -> BUG 5: evaluate_and_maybe_run_improve() sees unreviewed_turn_failure_count >= 1 -> triggers run_improve_stage() on 19 empty-transcript outage records (wasting GPU/LLM calls)!
```

### 3.3 Warm-Reconnect Recovery & Status Visibility Gaps
- `platodoom/afk/provider_status.py:collect_live_colab_status_summary()` (`L250–L389`) intentionally calls `list_active_sessions(probe_live=False)` to stay `< 1s` for CLI status — it NEVER performs a live passive HTTP probe. There is currently **zero passive warm-endpoint recovery poller** in `appliance.py`, so recovering from a 30-minute backoff or circuit-broken outage would wait up to 30 minutes (or forever) even after the operator opens a new Colab notebook.
- `platodoom/afk/telegram_commands.py`:
  - `/resume` (`L911–L918`) only clears `factory_paused`, never resets `cold_boot_circuit_open` or provider cooldowns.
  - `/provider set <mode>` (`L1040–L1055`) and `/provider repo <id> <mode>` (`L1094–L1107`) never clear/bypass `platodoom-colab` outage cooldown or wake `EventQueue.notify_wake()`.
  - `appliance.py` (`L290–L308`) never passes `on_resume` to `TelegramRuntimeHooks`.
- `collect_afk_status_snapshot()` (`coordinator.py:L1413`), `handle_afk_status_cli()` (`coordinator.py:L1711`), `_handle_status()` (`cli.py:L197`), `format_telegram_status_reply()` (`human_questions.py:L431`), and `format_telegram_provider_reply()` (`telegram_commands.py:L330`) do NOT surface `provider_cooldowns` / `outage_active` / `reason_code` / `next_retry_at` / `wait_sec` / `cold_boot_circuit_open` (`"waiting for warm Colab session"`).

---

## 4. Existing Modules & Functions to Reuse (Exact Signatures & Contracts)

### 4.1 Read-Only Reuse (External to Part 3 Edits — DO NOT MODIFY)
| Module | Function / Symbol | Signature & Return Contract |
|---|---|---|
| `scripts/provision_colab_serving.py` | `ColabColdBootError`, `TERMINAL_COLD_BOOT_ERROR_CODES`, `COLAB_COLD_BOOT_ERROR_SESSION_LIMIT`, `COLAB_COLD_BOOT_ERROR_VLLM_INCOMPATIBLE`, `COLAB_COLD_BOOT_ERROR_AUTH_EXPIRED` | `ColabColdBootError(message, *, error_code, terminal_cold_boot, reason, stage, category, details)` — canonical Part 1 terminal cold-boot exception & constants (`L392–L432`) |
| `scripts/provision_colab_serving.py` | `classify_colab_cold_boot_error` | `(reason="", *, dialog_errors=None, session_limit_dialogs=None, fatal_unassign=None, current_url=None, explicit_error_code=None) -> {"error_code", "terminal_cold_boot", "category", "matched_signal"}` (`L435–L590`) |
| `scripts/provision_colab_serving.py` | `discover_warm_colab_endpoints` | `(repo_dir=None, target_model=None, *, allow_leased_switch=False, probe_timeout_sec=0.65, env=None, ...) -> {"match_type", "candidate", "probe", "probed_count", "elapsed_ms", ...}` (`L7715+`, bounded `<= 1.2s` concurrent registry probe, `0` cold boots) |
| `curation/api_client.py` | `normalize_colab_endpoint_url`, `probe_colab_qwen_endpoint`, `resolve_serving_bearer_token` | Lightweight HTTP `/v1/models` + `/health` probe (`timeout_sec=1.2`, `verify_inference=False`) returning `{"ok", "online", "served_models", "models", "model_details", "gpu_tier", ...}` |
| `platodoom/afk/llm_runner.py` | `PlatodoomRunnerError`, `get_shared_colab_endpoint_manager`, `release_shared_colab_endpoint_managers` | `run_colab_turn()` (`L1107`) already catches `EndpointUnreachableError` (and any subclass!) and re-raises `PlatodoomRunnerError(..., code="COLAB_UNAVAILABLE", is_colab_unavailable=True) from exc` preserving `err.__cause__` |
| `platodoom/afk/coordinator.py` | `_format_preserved_work_suffix` (`L202`), `_notify_telegram_optional` (`L211`) | Existing Part 2 preserved-branch formatting and redacted Telegram delivery helper |
| `platodoom/afk/provider_status.py` | `resolve_effective_provider_config` (`L165`), `is_pure_agy_configuration` (`L226`), `collect_live_colab_status_summary` (`L250`) | Effective `repo > settings > default` provider resolution & pure-`agy` zero-probe short-circuit |

### 4.2 In-Scope Modules & Functions to Extend (Reuse, Zero Shadow Implementations)
| File | Existing Functions & Exact Current Signatures |
|---|---|
| `platodoom/rsi/state.py` | `record_provider_cooldown(provider_key, *, reset_at_iso=None, cooldown_sec=300.0, reason="rate_limited", paths=None) -> Dict` (`L793`); `is_provider_in_cooldown(provider_key, *, now_epoch=None, paths=None) -> Dict` (`L823`); `get_earliest_quota_reset(*, provider_keys=None, now_epoch=None, paths=None) -> Optional[Dict]` (`L847`); `enqueue_quota_work(item, paths=None) -> Dict` (`L723`); `get_due_quota_work(now_epoch=None, paths=None) -> List[Dict]` (`L759`); `dequeue_quota_work(item_ids, paths=None) -> Dict` (`L775`); `record_turn_failure_event(event, paths=None) -> Dict` (`L573`); `get_unreviewed_failure_stats(now_epoch=None, paths=None) -> Dict` (`L647`) |
| `platodoom/rsi/omp_runner.py` | `EndpointUnreachableError`, `ColabModelMismatchError`, `ColabEndpointManager.acquire(cancel_event=None) -> EndpointContext` (`L503`), `ColabEndpointManager.probe_alive(timeout_sec=3.0) -> bool` (`L785`) |
| `platodoom/afk/provider_status.py` | `collect_live_colab_status_summary(settings, repos=(), *, env=None) -> Optional[Dict]` (`L250`), `resolve_effective_provider_config(settings, repo=None) -> Dict` (`L165`), `is_pure_agy_configuration(settings, repos=()) -> bool` (`L226`) |
| `platodoom/afk/event_queue.py` | `EventQueue.pop_next(*, paused=False, repos=(), afk_state=None, target_repo_id=None) -> Optional[Dict]` (`L295`), `EventQueue.wait_for_next(*, stop_event, is_paused=..., get_context=..., poll_fallback_sec=None, timeout_sec=None) -> Optional[Dict]` (`L363`) |
| `platodoom/afk/appliance.py` | `run_catch_up_sync(*, repos, settings, event_queue, ...) -> Dict` (`L88`), `run_appliance_foreground(...) -> int` (`L181`) |
| `platodoom/afk/coordinator.py` | `execute_turn_for_signal(...) -> Dict` (`L227`), `run_afk_cycle(...) -> Dict` (`L1014`), `collect_afk_status_snapshot(*, paths=None, rsi_paths=None, env=None) -> Dict` (`L1413`), `handle_afk_status_cli(...) -> int` (`L1711`) |
| `platodoom/afk/telegram.py` | `resolve_telegram_credentials(...) -> Dict` (`L76`), `send_telegram_message(...) -> Dict` (`L376`) |
| `platodoom/afk/telegram_commands.py` | `TelegramRuntimeHooks` (`L97`), `format_telegram_provider_reply(...) -> str` (`L330`), `route_authorized_telegram_message(...) -> Dict` (`L851`) |
| `platodoom/afk/human_questions.py` | `format_telegram_status_reply(questions_store, afk_state, *, suggestions_store=None, repos=(), settings=None, runtime_hooks=None, env=None) -> str` (`L431`), `poll_and_process_telegram_updates(...) -> Dict` (`L557`) |
| `platodoom/afk/cli.py` | `_handle_status(args, *, paths, env, output_fn) -> int` (`L197`), `_handle_provider(...) -> int` (`L542`), `_handle_telegram(...) -> int` (`L413`) |
| `platodoom/afk/outer_loop_hook.py` | `check_agy_quota_reserve(...) -> Dict` (`L84`), `evaluate_and_maybe_run_improve(...) -> Dict` (`L216`), `_classify_turn_failure_event(turn_result, repo) -> Optional[Dict]` (`L407`), `run_post_turn_rsi_hook(...) -> Dict` (`L427`), `drain_due_quota_queue(settings, ...) -> Dict` (`L615`) |
| `platodoom/rsi/improve.py` | `run_improve_stage(opts, score_index, endpoint_mgr, logger, cancel_event, ...) -> Dict` (`L218`) |
| `platodoom/rsi/score.py` | `run_score_stage(opts, manifest, endpoint_mgr, logger, cancel_event, ...) -> ScoreIndex` (`L1050–L2434`) |
| `platodoom/rsi/afk.py` | `run_afk_cycle(opts, afk_cfg, ...) -> Dict` (`L90`), `_should_trigger_improve(...) -> bool` (`L53`) |

---

## 5. Required Code Edits, Additions & Caller Wiring

### 5.1 `platodoom/rsi/state.py` — Authoritative Outage/Cooldown Store, Circuit Breaker, Deduplicated Outage Failures & Bounded Quota Queue
1. **Provider Outage & Exponential Backoff (`quota-queue.json:provider_cooldowns`):**
   - Constants: `PROVIDER_OUTAGE_BACKOFF_SCHEDULE_SEC = (300.0, 600.0, 1200.0, 1800.0)` (`5m -> 10m -> 20m -> 30m` capped at `1800s`), `MAX_QUOTA_QUEUE_ATTEMPTS = 5`.
   - Extend `record_provider_cooldown(...)` (backward-compatible keyword extensions: `reason_code: Optional[str] = None`, `reason_detail: Optional[str] = None`, `terminal_cold_boot: bool = False`, `now_epoch: Optional[float] = None`):
     - When an active outage already exists for `provider_key`: preserve `first_failed_at` and existing `telegram_notified_at`, increment `consecutive_failures` (`prev + 1`), and compute `next_retry_at` / `reset_at_iso` using `PROVIDER_OUTAGE_BACKOFF_SCHEDULE_SEC[min(consecutive_failures - 1, 3)]` (unless explicit `reset_at_iso` or explicit non-default `cooldown_sec` override is provided).
     - When `terminal_cold_boot=True` (or `reason_code in TERMINAL_COLD_BOOT_ERROR_CODES`): set `cold_boot_circuit_open = True`, `cold_boot_circuit_reason_code`, `cold_boot_circuit_reason`, `cold_boot_circuit_opened_at` (preserving original timestamp if already open).
     - Persist all §4.1 #1 required fields: `outage_active: True`, `reason_code`, `reason` (compat), `reason_detail`, `first_failed_at`, `last_failed_at`, `consecutive_failures`, `next_retry_at`, `reset_at_iso` (synchronized alias), `telegram_notified_at`, plus circuit-breaker fields.
   - Extend `is_provider_in_cooldown(provider_key, *, now_epoch=None, paths=None)`:
     - Return existing keys (`in_cooldown`, `reset_at_iso`, `wait_sec`, `reason`) PLUS `outage_active`, `reason_code`, `reason_detail`, `first_failed_at`, `last_failed_at`, `consecutive_failures`, `next_retry_at`, `telegram_notified_at`, `cold_boot_circuit_open`, `cold_boot_circuit_reason_code`, `cold_boot_circuit_reason`, `cold_boot_circuit_opened_at`.
     - Note semantics: `in_cooldown = (now < next_retry_at)` while `outage_active` remains `True` across expired retry windows until explicitly cleared on recovery; `cold_boot_circuit_open` blocks cold boots indefinitely until warm session reconnects or `/resume`.
   - Add atomic helpers (all under `_state_file_mutex`):
     - `get_all_provider_outages(*, now_epoch=None, paths=None) -> Dict[str, Dict[str, Any]]` (for status snapshot/UI)
     - `is_cold_boot_circuit_open(provider_key="platodoom-colab", *, paths=None) -> Dict[str, Any]`
     - `claim_provider_outage_telegram_alert(provider_key, *, now_epoch=None, paths=None) -> Dict[str, Any]` (atomically checks `telegram_notified_at is None`, stamps `telegram_notified_at = now_iso` if unclaimed, and returns `{"should_notify": bool, "outage": rec}` so concurrent callers can NEVER send 2 alerts!)
     - `clear_provider_cooldown(provider_key, *, clear_circuit_breaker=True, paths=None) -> Dict[str, Any]` (resets `outage_active=False`, `consecutive_failures=0`, clears `next_retry_at`/`reset_at_iso`, clears `cold_boot_circuit_open` when requested, clears `telegram_notified_at`, and returns `{"cleared": bool, "was_outage_active": bool, "was_telegram_notified": bool, "previous": prev_rec}` so recovery sender emits **strictly ONE** recovery notice!)
     - `reset_cold_boot_circuit_breaker(provider_key="platodoom-colab", *, clear_cooldown=True, paths=None) -> Dict[str, Any]` (invoked by `/resume` and `/provider set`).
2. **Deduplicated Outage Failure Tracking (`unreviewed-failures.json:turn_failure_events`):**
   - Add canonical outage classifier & fingerprint normalizer (`is_infrastructure_outage_event(...)`, `compute_outage_failure_fingerprint(failure_category, error_code, summary)` stripping volatile turn IDs, timestamps, URLs, worktree paths, PIDs).
   - Extend `record_turn_failure_event(event, paths=None)`:
     - Tag `is_infra_outage: bool` and `outage_fingerprint: Optional[str]` (plus `has_transcripts: bool` derived from non-empty `session_ids` / transcript evidence).
     - When `is_infra_outage` is True, check existing **unreviewed** `turn_failure_events` for the same `outage_fingerprint`: if present, increment `occurrence_count`, update `last_seen_at` and `latest_turn_id`, persist, and return `{"recorded": False, "deduplicated": True, "event_id": existing["event_id"], "doc": doc}` — guaranteeing **`<= 1` deduplicated outage failure record** per outage episode!
   - Extend `get_unreviewed_failure_stats(now_epoch=None, paths=None)`:
     - Partition unreviewed `turn_failure_events` into:
       - Actionable agent-failure events (non-outage OR transcript-bearing): reported in `unreviewed_turn_failure_count` / `unreviewed_turn_failure_events` (so pure zero-transcript infrastructure outages NEVER increment prompt-skill self-improvement thresholds!).
       - Pure zero-transcript infrastructure outage/harness events: reported cleanly in `unreviewed_infra_outage_count` / `unreviewed_infra_outage_events` (visible in telemetry & `platodoom afk status`, never triggering empty-transcript LLM improve runs!).
3. **Bounded `quota-queue.json` Attempt Hygiene (`<= 5` Real Post-Cooldown Attempts):**
   - Extend `enqueue_quota_work(item, *, increment_attempt: bool = False, max_attempts: int = MAX_QUOTA_QUEUE_ATTEMPTS, paths=None)`:
     - Persist `provider` (default `"platodoom-colab"` if omitted or inferred), `status` (`"pending"` | `"deferred_waiting_for_provider"` | `"expired"`), `max_attempts` (`<= 5`), and `attempts` (`0` on initial cooldown deferral when no execution ran, or incremented ONLY when `increment_attempt=True` after a real post-cooldown attempt!).
     - When `attempts >= max_attempts`, transition `status = "expired"` and stamp `expired_at`.
     - Apply bounded exponential backoff (`300s -> 600s -> 1200s -> 1800s`) to `not_before_iso` when `increment_attempt=True` and no explicit `not_before_iso` was passed.
   - Extend `get_due_quota_work(now_epoch=None, *, include_cooled_down=False, paths=None)`:
     - Exclude items where `status == "expired"` or `int(attempts) >= int(max_attempts)`.
     - Unless `include_cooled_down=True`, check item's `provider` against `doc["provider_cooldowns"]`: skip items whose provider is currently in active cooldown (`now < next_retry_at`) OR has `cold_boot_circuit_open == True`!
   - Add `record_quota_work_attempt_failure(item_id, *, reason=None, not_before_iso=None, paths=None)` (or `increment_attempt=True` path in `enqueue_quota_work`) to cleanly track real post-cooldown attempts and expire at `max_attempts`.

### 5.2 `platodoom/rsi/omp_runner.py` — Cold-Boot Circuit-Breaker Gate & `TerminalColdBootError` (Zero `llm_runner.py` Edits Needed!)
- Define `class TerminalColdBootError(EndpointUnreachableError)` carrying `error_code: str`, `code: str`, `terminal_cold_boot: bool = True`, `category: str`, `reason: str`, `circuit_already_open: bool = False`.
- Inside `ColabEndpointManager.acquire(cancel_event=None)` (`L503–L783`):
  1. Warm-endpoint reuse paths (Path 1 `active_session`, Path 2 `attached_endpoint`, Path 3 `discover_warm_colab_endpoints` at `L565` & `L627`) STILL run BEFORE checking the cold-boot circuit breaker. If a healthy warm endpoint IS attached/reused, call `clear_provider_cooldown("platodoom-colab", clear_circuit_breaker=True, paths=resolve_rsi_paths(env=self.env))` so stale circuit-breaker/cooldown state clears automatically on attach!
  2. Immediately before cold-boot provisioning (`PlatodoomSession(...)` / `session.ensure_endpoint(auto_provision=True, headless_launch=True)` at `L668–L705`):
     - Check `cb = is_cold_boot_circuit_open("platodoom-colab", paths=rsi_paths)`: if `cb["open"]`, raise `TerminalColdBootError(..., error_code=cb["reason_code"], circuit_already_open=True)` immediately with **`0` `PlatodoomSession` / Selenium spawns**!
  3. Wrap `session.ensure_endpoint(auto_provision=True, headless_launch=True)` (`L705`) in `try/except`:
     - Catch `ColabColdBootError` (imported from `scripts.provision_colab_serving`) AND inspect `RuntimeError` via `classify_colab_cold_boot_error(str(exc))`:
     - If `terminal_cold_boot` is True (`COLAB_SESSION_LIMIT`, `COLAB_VLLM_INCOMPATIBLE`, `COLAB_AUTH_EXPIRED`):
       - Immediately persist `record_provider_cooldown("platodoom-colab", reason=err_code, reason_code=err_code, reason_detail=str(exc), terminal_cold_boot=True, paths=rsi_paths)`
       - Raise `TerminalColdBootError(str(exc), error_code=err_code, category=category, reason=str(exc)) from exc`
     - If non-terminal provisioning/outage error: raise `EndpointUnreachableError(str(exc)) from exc`.
- **Why this cleanly avoids touching `platodoom/afk/llm_runner.py`:**
  - `llm_runner.py:run_colab_turn()` (`L1107`) already catches `EndpointUnreachableError` (which catches `TerminalColdBootError` automatically!) and wraps it as `PlatodoomRunnerError(..., code="COLAB_UNAVAILABLE", is_colab_unavailable=True) from exc`.
  - Downstream `coordinator.py` inspects `err.__cause__` (extracting `TerminalColdBootError.error_code` / `.terminal_cold_boot`) AND falls back to `classify_colab_cold_boot_error(str(err))`, getting exact terminal cold-boot fidelity with **0 changes to `llm_runner.py`** (preserving strict Part 4 deferral)!

### 5.3 `platodoom/afk/provider_status.py` — Fast `<= 1.5s` Passive Warm-Endpoint Recovery Probe
- Keep `collect_live_colab_status_summary()` fast and disk-only (`probe_live=False`) so `< 1s` `platodoom afk status` and `preflight` never regress.
- Add `probe_warm_colab_recovery(settings, repos=(), *, active_session=None, timeout_sec=1.2, env=None) -> Dict[str, Any]`:
  - Short-circuits immediately with `{"available": False, "skipped_pure_agy": True, "elapsed_ms": 0.0}` when `is_pure_agy_configuration(settings, repos)` is True (`0` network I/O, `0` cold boots).
  - Probes in order within strict `<= 1.5 s` total budget (`verify_inference=False`, `0` worktrees, `0` run folders, `0` cold boots):
    1. `active_session.endpoint_url` (if provided)
    2. Explicit `settings.providers.colab_endpoint_url` or `env["PLATODOOM_AFK_COLAB_ENDPOINT_URL"]` (using `curation.api_client.probe_colab_qwen_endpoint` with `timeout_sec=min(timeout_sec, 1.2)`)
    3. Cross-registry warm discovery via `discover_warm_colab_endpoints(target_model=eff["platodoom_model"], allow_leased_switch=False, probe_timeout_sec=min(timeout_sec, 1.2), env=...)`
  - Returns `{"available": bool, "endpoint_url": Optional[str], "model_alias": Optional[str], "gpu_tier": Optional[str], "elapsed_ms": float}`.
- Add small helper `resolve_repo_cooldown_provider(settings, repo=None) -> Optional[str]` mapping effective provider config to cooldown key (`"platodoom-colab"` vs `"agy-gemini"`, returning `None` for `platodoom-colab` when repo/global mode is `"agy"` or `failover_policy == "fallback-agy"`).

### 5.4 `platodoom/afk/event_queue.py` — Cooldown-Aware Non-Destructive Dispatch Predicate
- Extend `EventQueue.pop_next(..., can_dispatch: Optional[Callable[[Mapping[str, Any]], bool]] = None)` (`L295`) and pass `can_dispatch=ctx.get("can_dispatch")` inside `EventQueue.wait_for_next` (`L376`):
  - When `callable(can_dispatch)` returns `False` for an item, append the item to `keep` (leaving it safely queued in `event-queue.json` without popping or deleting it) and continue scanning for other dispatchable items (e.g. an `agy` repo or `explicit_rsi` item).
  - 100% backward-compatible default (`can_dispatch=None`).

### 5.5 `platodoom/afk/telegram.py` — Consolidated Outage & Recovery Alert Formatters
- Add reusable pure formatting helpers (reusing `redact_text`):
  - `format_provider_outage_alert(*, provider_key, reason_code, reason_detail, waiting_repos, terminal_cold_boot=False, next_retry_at=None, preserved_branch=None, preserved_commit_sha=None) -> str`:
    - **Must include `"Queued"`** (preserves Part 2 test contract `test_t4b_stage_c_colab_drop_preserves_stage_a_verified_commit`!), canonical `reason_code`, human-readable cause, all waiting enrolled repo IDs, optional `Preserved branch: \`<branch>\` (<sha>)`, and explicit operator recovery commands (reconnect a Colab notebook, `/provider set hybrid`, `/provider set agy`, and `/resume` if circuit-broken).
  - `format_provider_recovery_alert(*, provider_key="platodoom-colab", model_alias=None, gpu_tier=None, via="warm_reconnect") -> str`:
    - Concise single recovery message (e.g., `"✓ Colab back online (`<model>` on `<GPU>`) — resuming queued work"`).

### 5.6 `platodoom/afk/coordinator.py` — Zero-Churn Dispatch Gate, Consolidated Outage Handling, Recovery & Status Snapshot
1. **Top-of-`execute_turn_for_signal` Hard Cooldown Gate (`L227–L240`):**
   - **BEFORE** `ensure_dir_cached(run_dir)` (`L239`), `_set_active_turn_state`, or `provision_turn_worktree`:
     - Resolve effective provider for `(settings, repo)`.
     - If provider is `"platodoom-colab"` (and `failover_policy != "fallback-agy"`):
       - Inspect `cd = is_provider_in_cooldown("platodoom-colab", paths=eff_rsi)`.
       - If `cd["in_cooldown"]` or `cd["cold_boot_circuit_open"]`:
         - Run a single bounded passive warm check (`probe_warm_colab_recovery(..., timeout_sec=1.2)`); if warm endpoint IS live, clear cooldown & circuit breaker, emit 1 recovery Telegram notice (if outage was previously notified), and proceed normally!
         - Otherwise immediately return `{"status": "queued", "cooldown_active": True, "circuit_open": bool(cd["cold_boot_circuit_open"]), "error_code": cd.get("reason_code"), "next_retry_at": cd.get("next_retry_at"), "run_dir": None, "preserved_branch": None, "preserved_commit_sha": None}` with **`0` run directories, `0` worktrees, `0` cold boots, `0` Telegram messages**!
2. **Outage / Terminal Cold-Boot Exception Handling (`execute_turn_for_signal`, `L855–L935`):**
   - Extract canonical `reason_code` and `terminal_cold_boot` from `PlatodoomRunnerError` (checking `err.__cause__` for `TerminalColdBootError` / `ColabColdBootError` and `classify_colab_cold_boot_error(str(err))`), AND catch direct `TerminalColdBootError` / `ColabColdBootError` if raised outside `llm_runner`.
   - When provider outage or terminal cold boot occurs (note: for `terminal_cold_boot=True`, trip the circuit breaker unconditionally even if `failover_policy != "queue"`, and when `failover_policy == "queue"` return `status="queued"` with `skip_rsi=True` and record at most 1 deduplicated outage record via `record_turn_failure_event` ONLY if tracked — never spamming `unreviewed-failures.json`!):
     - Preserve verified work first (`_preserve_work_if_needed(reason=str(err), error_code=eff_code)` — Part 2 invariant preserved!).
     - Call `record_provider_cooldown("platodoom-colab", reset_at_iso=err.reset_at_iso, reason=eff_code, reason_code=eff_code, reason_detail=str(err), terminal_cold_boot=is_terminal, paths=eff_rsi)`.
     - Call `claim = claim_provider_outage_telegram_alert("platodoom-colab", paths=eff_rsi)`.
     - **ONLY if `claim["should_notify"]` is True:** build consolidated message via `format_provider_outage_alert(...)` listing ALL waiting enrolled active/maintenance repos targeting `platodoom-colab` (plus `preserved_branch`/`preserved_commit_sha` if saved) and send via `_notify_telegram_optional(...)`! On subsequent failures during the same outage (`claim["should_notify"] == False`), send **`0` duplicate Telegram messages**!
3. **`run_afk_cycle` (`L1014–L1135`):**
   - Enforce cooldown gate BEFORE `drain_due_quota_queue`, BEFORE popping `EventQueue` `work_signal` items, and BEFORE `scan_all_repos` (after checking passive warm recovery if outage active).
   - Also pass `rsi_paths=eff_rsi` into `poll_and_process_telegram_updates(...)` (`L1047`), and fix `chosen_sig = pick.get("candidate") or pick.get("signal")` (`L1122`) so `select_next_work_candidate`'s return key `"candidate"` is properly consumed!
4. **Status Snapshot & CLI (`collect_afk_status_snapshot` `L1413`, `handle_afk_status_cli` `L1711`, plus fallback `cli.py:_handle_status` `L197`):**
   - Populate `"provider_outages": get_all_provider_outages(paths=eff_rsi)` and `"rsi": {..., "unreviewed_infra_outages": rsi_stats["unreviewed_infra_outage_count"]}` in `collect_afk_status_snapshot()`.
   - Render active outage/cooldown state clearly in `handle_afk_status_cli()` and `cli.py:_handle_status()`: show provider name, `reason_code`, remaining cooldown (`next_retry_at` / `wait_sec`), or `"waiting for warm Colab session (circuit breaker open — send /resume or reconnect Colab)"` when `cold_boot_circuit_open=True`.

### 5.7 `platodoom/afk/appliance.py` — Zero-Churn Daemon Loop, Gated Catch-Up Sync & `<= 15s` Warm-Reconnect Poller
1. **Provider Dispatch Gate in `EventQueue.wait_for_next` (`L550–L562`):**
   - Pass `can_dispatch` in `get_context` checking each item's repo effective provider against `is_provider_in_cooldown(provider_key, paths=eff_rsi)` (gating when `in_cooldown` OR `cold_boot_circuit_open`).
   - Result: cooled-down repo work remains safely queued in `event-queue.json` with **`0` pops, `0` run folders, `0` worktrees, `0` cold boots**.
2. **Requeue on First Outage Turn (`L605–L628`):**
   - Capture `turn_res = execute_turn_for_signal(...)`. If `turn_res.get("status") == "queued"`, re-enqueue `item` back into `event_queue` (it immediately rests gated by `can_dispatch` until cooldown expires or warm Colab reconnects — zero lost Telegram tasks, zero retry storm!).
3. **Cooldown-Aware `run_catch_up_sync` (`L88–L178` & `L564–L588`):**
   - Filter out repos whose effective provider is currently in active cooldown or circuit-broken before calling `scan_all_repos` / enqueueing work signals (or skip `work_signal` enqueuing for cooled-down repos), so periodic 60s sync and `LocalWatchers` never churn during outages while non-cooled-down repos (e.g. `agy`) and Telegram polling keep working normally!
   - Guard periodic `drain_due_quota_queue(...)` (`L568`) cleanly (it also enforces cooldown internally).
4. **Fast Passive Warm-Reconnect Wakeup Loop (`<= 15 s` Recovery SLA):**
   - Inside `run_appliance_foreground` main loop (`L545–L590`), track `last_warm_recovery_probe` with interval `warm_probe_interval = float(eff_env.get("PLATODOOM_AFK_WARM_PROBE_INTERVAL_SEC") or 5.0)` (bounded `<= 10s`, default `5s`).
   - Whenever `colab_cd = is_provider_in_cooldown("platodoom-colab", paths=eff_rsi)` has `colab_cd["outage_active"]` (active cooldown OR circuit-open) and not `is_pure_agy_configuration(...)`:
     - Every `warm_probe_interval` seconds: call `probe_warm_colab_recovery(cur_settings, cur_repos, active_session=active_session, timeout_sec=1.2, env=eff_env)` (`<= 1.5s`, `0` worktrees, `0` run dirs, `0` cold boots).
     - On `probe["available"] == True`:
       - Call `cleared = clear_provider_cooldown("platodoom-colab", clear_circuit_breaker=True, paths=eff_rsi)`
       - If `cleared["was_telegram_notified"]` or `cleared["was_outage_active"]`: send **strictly ONE** recovery Telegram message via `format_provider_recovery_alert(...)`!
       - Immediately call `event_queue.notify_wake()`, `drain_due_quota_queue(...)`, and `run_catch_up_sync(...)` so queued work resumes within `<= 15 s` without waiting for a 30-minute backoff timer!
5. **Wire `on_resume` in `TelegramRuntimeHooks` (`L290–L308`):**
   - Reload configs, clear `platodoom-colab` circuit breaker & cooldown, notify `event_queue.notify_wake()`, and trigger a zero-LLM catch-up sync if unpaused.

### 5.8 `platodoom/afk/telegram_commands.py`, `platodoom/afk/human_questions.py` & `platodoom/afk/cli.py`
- **`telegram_commands.py`:**
  - Resolve `eff_rsi = rsi_paths or resolve_rsi_paths(env=env)`.
  - On `/resume` (`L911–L918`): call `reset_cold_boot_circuit_breaker("platodoom-colab", clear_cooldown=True, paths=eff_rsi)` so operators can explicitly resume after fixing `"Too many sessions"` / auth / vLLM; mention cleared outage/circuit breaker in reply and wake `eff_queue.notify_wake()`.
  - On `/provider set <mode>` (`L1040–L1055`) and `/provider repo <id> <mode>` (`L1094–L1107`): when switching to `"agy"` or `"hybrid"` during an active `platodoom-colab` outage, call `clear_provider_cooldown("platodoom-colab", clear_circuit_breaker=True, paths=eff_rsi)` (when switching globally away from strict `platodoom-colab`, or bypass for that repo) and call `eff_queue.notify_wake()`, confirming queued work is resuming cleanly!
  - In `format_telegram_provider_reply()` (`L330`): optionally display active provider outage/cooldown/circuit-breaker summary.
- **`human_questions.py`:**
  - In `format_telegram_status_reply()` (`L431–L495`): load `get_all_provider_outages(paths=resolve_rsi_paths(env=env))` and display active outage/cooldown state, `reason_code`, time until next probe (`wait_sec` / `next_retry_at`), or `"waiting for warm Colab session (circuit breaker open)"` when `cold_boot_circuit_open=True`.
- **`cli.py`:**
  - Mirror outage/cooldown display in fallback `_handle_status()` (`L197`), pass `rsi_paths=resolve_rsi_paths(env=env)` in `_handle_telegram` `poll` (`L495`), and when `platodoom afk provider set agy|hybrid` runs (`L566`), also clear `platodoom-colab` cooldown so CLI provider switches behave identically to Telegram `/provider set`!

### 5.9 `platodoom/afk/outer_loop_hook.py` & `platodoom/rsi/{improve,afk,score}.py` — Outer-Loop RSI Outage Hygiene
1. **`platodoom/afk/outer_loop_hook.py`:**
   - `_classify_turn_failure_event(turn_result, repo)` (`L407–L424`):
     - Propagate `error_code = turn_result.get("error_code")`, inspect error text/code with `classify_colab_cold_boot_error` + provider outage markers (`COLAB_UNAVAILABLE`, `COLAB_SESSION_LIMIT`, `COLAB_VLLM_INCOMPATIBLE`, `COLAB_AUTH_EXPIRED`, `COLAB_RATE_LIMIT`, `HARNESS_BOOTSTRAP_ERROR`, `"too many sessions"`, network drops).
     - Set `is_infra_outage: bool` and `infra_kind` (`"provider_outage"` | `"harness_error"` | `None`), and include `agent_conversation_ids` / `session_ids` accurately.
     - For pure `provider_outage` events with `0` transcripts, compute a stable `outage_fingerprint` so `record_turn_failure_event()` deduplicates to **`<= 1` record** per outage episode!
   - `check_agy_quota_reserve(...)` (`L84–L189`):
     - Surface `cold_boot_circuit_open` from `is_provider_in_cooldown("platodoom-colab")`: when `in_cooldown` OR `cold_boot_circuit_open`, return `reserve_reached=True` with `provider="platodoom-colab"`, `next_retry_at`, and `circuit_open=True`.
   - `evaluate_and_maybe_run_improve(...)` (`L216–L368`):
     - Trigger Condition 1 ONLY on **actionable** turn failures (`stats["unreviewed_turn_failure_count"] >= 1`, which strictly excludes pure zero-transcript provider outages & empty-transcript harness errors!).
     - When `quota["reserve_reached"]` is True: enqueue with `provider`, `status="deferred_waiting_for_provider"`, `not_before_iso=quota.get("reset_at_iso")`, and **`increment_attempt=False`** (0 fake attempt increments while cooled down!).
     - When `imp_res.get("endpoint_paused")` occurs: record provider cooldown (`record_provider_cooldown("platodoom-colab", ...)` + `terminal_cold_boot` if terminal) and enqueue/update `quota-queue.json` with `provider="platodoom-colab"`, `not_before_iso=cooldown["next_retry_at"]`, and `increment_attempt=True` ONLY when a real post-cooldown attempt executed!
   - `drain_due_quota_queue(settings, ...)` (`L615–L702`):
     - Call `get_due_quota_work(paths=eff_rsi)` (which ALREADY skips cooled-down/circuit-broken/expired items!).
     - Double-check each item's effective provider cooldown (`is_provider_in_cooldown(item_provider, paths=eff_rsi)`) BEFORE running any `improve` or `score` work: **`0` subprocess spawns, `0` attempts increments while cooled down!**
     - On real post-cooldown execution failure/pause: call `record_quota_work_attempt_failure(item["id"], ...)` (incrementing real attempts up to `max_attempts <= 5`, applying exponential backoff `5m->10m->20m->30m`, transitioning to `"expired"` at ceiling).
     - On `kind == "improve"` where `evaluate_and_maybe_run_improve` returns `triggered=False` and NOT `quota_paused` (i.e. nothing actionable left to improve): cleanly dequeue the obsolete item.
2. **`platodoom/rsi/improve.py`:**
   - Add defense-in-depth empty-transcript / pure-outage filter at `L268–L304`: filter `eff_turn_failures` to exclude `is_infra_outage=True` entries that have `0` associated transcripts (`not session_ids` and no transcript paths). If `failed_entries`, `eff_human_feedback`, and actionable `eff_turn_failures` are all empty, short-circuit with **`0` worktrees, `0` Colab boots, `0` LLM calls** (`skipped_zero_failures=True`, `skipped_outage_only=True`).
   - When `except EndpointUnreachableError as exc:` catches `TerminalColdBootError` (`L467`): include `"error_code": getattr(exc, "error_code", "COLAB_UNAVAILABLE")` and `"terminal_cold_boot": bool(getattr(exc, "terminal_cold_boot", False))` in `endpoint_paused`, and persist `record_provider_cooldown("platodoom-colab", ...)`!
3. **`platodoom/rsi/score.py`:**
   - When `endpoint_mgr.acquire()` (`L1098`) or `_run_omp_lane` (`L1687`, `L1776`) catches `EndpointUnreachableError` (including `TerminalColdBootError`): propagate `exc.error_code` (`COLAB_SESSION_LIMIT` / `COLAB_VLLM_INCOMPATIBLE` / `COLAB_AUTH_EXPIRED` / `COLAB_UNAVAILABLE`) and `terminal_cold_boot` into `endpoint_paused`, and persist `record_provider_cooldown("platodoom-colab", ...)` so standalone scoring and AFK Factory share one cooldown/circuit-breaker truth!
4. **`platodoom/rsi/afk.py`:**
   - In `run_afk_cycle()` (`L90–L295`): before creating a run dir or booting Colab for `fleet="colab"`, check `is_provider_in_cooldown("platodoom-colab", paths=eff_paths)`. If `in_cooldown` or `cold_boot_circuit_open` (and no warm session via `discover_warm_colab_endpoints(..., probe_timeout_sec=1.2)`), return immediately with `action="cooldown_paused"` (`0` run dirs, `0` Colab boots, `0` LLM calls); if warm session IS found, clear cooldown & proceed!

---

## 6. Operational Budgets & Backward-Compatibility Guardrails

| Contract | Target Budget / Invariant | Enforcement Point |
|---|---|---|
| Backoff schedule | `300s -> 600s -> 1200s -> 1800s` (capped `30 min`) | `platodoom/rsi/state.py:record_provider_cooldown` |
| Outage churn | `0` run dirs, `0` worktrees, `0` cold boots, `0` duplicate Telegram alerts during cooldown across `1..N` enrolled repos | `event_queue.py:pop_next` + `appliance.py` + `coordinator.py` top-of-turn gate + `claim_provider_outage_telegram_alert` |
| Passive warm probe & recovery | `<= 1.5 s` passive HTTP probe (`timeout_sec <= 1.2s`), `<= 15 s` automatic cooldown clear + 1 recovery alert + resume | `provider_status.py:probe_warm_colab_recovery` + `appliance.py` `5s` recovery tick |
| Terminal cold-boot circuit breaker | `0` repeated Selenium launches on `COLAB_SESSION_LIMIT` / `COLAB_VLLM_INCOMPATIBLE` / `COLAB_AUTH_EXPIRED` until warm reconnect or `/resume` | `omp_runner.py:ColabEndpointManager.acquire` + `rsi/state.py` + `telegram_commands.py:/resume` |
| Outer-loop RSI hygiene | `<= 1` deduplicated outage record in `unreviewed-failures.json`, `0` empty-transcript LLM improve runs, `<= 5` bounded real post-cooldown `quota-queue.json` attempts | `rsi/state.py` + `outer_loop_hook.py` + `rsi/improve.py` |
| Part 2 Telegram compat | First consolidated outage alert retains `"Queued"` + `Preserved branch: \`<branch>\` (<sha>)` when work was saved | `telegram.py:format_provider_outage_alert` + `coordinator.py` |
| Pure `"agy"` zero-probe compat | `0` calls to `platodoom.swarm`, `platodoom.leases`, or Colab HTTP probes when pure `"agy"` | `provider_status.py:is_pure_agy_configuration` short-circuit |
