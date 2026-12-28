# Codebase & Dataflow Map — FS-044 Part 4 of 6: Live Endpoint Vision Truthfulness & Zero-Fallback Text-Only GUI Completion

**Run ID:** `20261228T030721-219-g5db`  
**Branch:** `agent/codebase-mapper-20261228T030721-219-g5db`  
**Authoritative Spec Slice:** `functional_specification_044.md` — `§1` (`[ERR-06]`), `§1.3` (`[P-06]`), `§5` (`§5.1 #1–#3`), `§8` row 7, `§9` row 8, `§10 #6` **ONLY**.  
**Domain Vocabulary & Invariants:** Strictly aligned with `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and `RULE[user_global]`.

---

## 1. Strict Part 4 Scope & Hard Part 1–3 / Part 5–6 Boundaries

### In Scope (FS-044 Part 4 ONLY)
1. **Authoritative Live Capability Resolution (`§5.1 #1`):** Live endpoint metadata (`vision` boolean and `input_modalities` from `/v1/models` and `/health` / live session records) ALWAYS overrides static model-family catalog assumptions (`platodoom/catalog.py`, where `qwen4-obliteratus-35b` and all Qwen4 aliases default to `vision_capable: True`).
2. **Zero-Fallback Text-Only GUI Completion (`§5.1 #2`, `[P-06]`):** When a live Colab endpoint reports `vision: false` / `input_modalities: ["text"]` on a `gui` repo:
   - **Zero cross-provider fallbacks:** NEVER route, fall back, or escalate to `agy` or any external provider because the live Colab model lacks vision — across **all** `provider_mode`s (`platodoom-colab`, `hybrid`) and **all** `failover_policy` values (`queue`, `fail-fast`, `fallback-agy`).
   - **Text-compatible inner-loop roles:** Omit image-dependent `visual-implementer` and `visual-tester` roles in orchestration and `sandcastle_engine`; use coding implementers (e.g., `architecture-implementer`) paired with text-compatible `e2e-validator` (`requires_vision=False`, `0` image attachments).
   - **Full Stage B structured live evidence preserved:** Keep pure-Python Playwright capture intact (holdout execution `PASS`/`FAIL`, desktop & mobile `ariaSnapshot` DOM trees, `interactive_controls`, bounded console/pageerror/HTTP 4xx–5xx telemetry, `ffmpeg` blank/solid/frozen detection, broken `<img>` counts, `mobile_overflow_px`, plus screenshots preserved on disk for human inspection).
   - **Text-only Stage C Satisfaction Judge & Exploratory QA:** Execute directly on the active text-only Colab model with `requires_vision=False`, `enable_vision=False`, and `image_paths=[]` (`0` images transmitted), evaluating strictly from Stage A + Stage B structured live telemetry and git diff.
   - **Defense-in-depth image dispatch guard:** Direct low-level callers attempting to transmit raw image bytes (`image_paths` / `images`) to a live `vision: false` endpoint MUST still fail fast locally (`COLAB_VISION_MISMATCH`) **before** serializing/sending image bytes over HTTP or `omp`.
3. **Transparent Review Disclosure & Native Vision Preservation (`§5.1 #3`):**
   - Persist deterministic, Python-verified metadata (`vision_mode: "text_only_live_evidence"`, `pixel_inspection_performed: false`, `live_model`, `live_gpu`) into `judge-verdict.json`, AFK turn state (`afk-state.json` `shipped_judge_turns_by_repo` + `turn_result` / `satisfaction_summary`), PR description (`_build_pr_body`), and Telegram ship notice.
   - When the live Colab endpoint reports `vision: true` / `input_modalities: ["text", "image"]`, preserve full native Colab multimodal screenshot & 3x2 keyframe-strip inspection cleanly (still with `0` external fallbacks).

### Explicitly Out of Scope — DO NOT EDIT (Parts 1–3 Merged / Parts 5–6 Deferred)
- `curation/colab_server.py`, `scripts/provision_colab_serving.py`, `notebooks/` (Part 1)
- `platodoom/rsi/fs_utils.py`, `platodoom/rsi/state.py`, `platodoom/afk/blackboard.py` (Part 2 & 3)
- `platodoom/afk/appliance.py`, `platodoom/afk/outer_loop_hook.py`, `platodoom/afk/telegram.py`, `platodoom/afk/telegram_commands.py` (Part 3)
- `platodoom/films*.py`, `web/`, `server/`, `/Users/diesel/desktop/mycastle` (Parts 5–6 / external)
- `curation/api_client.py` and `scripts/omp_qwen_adapter.py` already return and parse live `vision` / `input_modalities` accurately; read-only contracts only (no edits needed).

---

## 2. Current Project Shape & Entry Points

### Active Entry Points
- **AFK CLI & Daemon Orchestration:** `platodoom/afk/cli.py` → `platodoom/afk/coordinator.py` (`run_afk_cycle`, `execute_turn_for_signal`, `run_single_spec_turn`, `drain_afk_queue`, `collect_afk_status_snapshot`, `run_afk_preflight`).
- **Inner-Loop Orchestration & Pipeline:**
  - `platodoom/afk/control_plane.py` (`run_orchestrator_stage`, `run_orchestrator_recovery_stage`, `run_sandcastle_engine_turn`, `run_exploratory_qa_turn`)
  - `platodoom/afk/sandcastle_engine.py` (`run_configured_pipeline`, `_execute_stage_roles`, `_VISION_ROLES`)
- **Multi-Round Evaluation & Polish Loop:**
  - `platodoom/afk/polish_loop.py` (`run_satisfaction_polish_loop`, `build_satisfaction_summary`)
  - `platodoom/afk/evaluation_cascade.py` (`run_stage_a_fast_gate`, `run_stage_b_live_capture`)
  - `platodoom/afk/visual_evidence.py` (`capture_multi_viewport_evidence`, `capture_playwright_evidence`)
  - `platodoom/afk/satisfaction_judge.py` (`run_stage_c_satisfaction_judge`, `derive_deterministic_judge_summary`, `build_insufficient_evidence_verdict`)
- **Provider Resolution, Endpoint Lifecycle & LLM Dispatch:**
  - `platodoom/afk/provider_status.py` (`is_model_vision_capable`, `collect_live_colab_status_summary`, `resolve_effective_provider_config`, `probe_warm_colab_recovery`)
  - `platodoom/afk/llm_runner.py` (`get_shared_colab_endpoint_manager`, `_probe_live_model_for_active`, `resolve_role_dispatch_target`, `run_colab_turn`, `_run_colab_via_http`, `run_structured_control_plane_turn`, `run_agentic_stage_turn`)
  - `platodoom/rsi/omp_runner.py` (`EndpointContext`, `ColabEndpointManager`, `run_omp_rsi_turn`)
- **Delivery, Persistence & Telemetry:**
  - `platodoom/afk/git_stacking.py` (`stack_verified_turn_and_update_pr`, `_build_pr_body`)
  - `platodoom/afk/state.py` (`record_shipped_judge_turn`, `load_afk_state`, `update_afk_state`)
  - `platodoom/afk/coordinator.py` (turn ship notice via `_notify_telegram_optional`, `turn_result`, `record_shipped_judge_turn` call)

### Upstream Live Serving Contract (Read-Only Verified)
- **`curation/colab_server.py`:**
  - `GET /v1/models` emits per-model records containing `"vision": bool(slot_vision)` and `"input_modalities": ["text", "image"] if slot_vision else ["text"]` (`L7099-L7100`, `L7958-L7959`, `L8062-L8063`).
  - `GET /health` emits `"vision": active_vis` and `"input_modalities": ["text", "image"] if active_vis else ["text"]` (`L7351-L7352`).
- **`curation/api_client.py:probe_colab_qwen_endpoint` (`L1544-L2060`):**
  - Preserves raw `/v1/models` dicts in `probe["model_details"][model_id]` (including `"vision"` and `"input_modalities"`).
  - Extracts `"vision"` into top-level `probe["vision"]` via `_extract_primary_live_telemetry` (`L1540`).
  - Optionally populates `probe["health"]` when `fetch_health=True`.
- **`scripts/provision_colab_serving.py`:**
  - `_extract_live_probe_model_metadata` (`L1029-L1044`) extracts `vision` (bool) and `input_modalities` (`List[str]`) from `/v1/models` and `/health`.
  - `discover_warm_colab_endpoints` (`L7715-L8010`) merges those fields into `warm_res["candidate"]` and returns raw `warm_res["probe"]`.
- **`platodoom/session.py` (`L2335-L2338`, `L3832-L3876`, `L3943-L3944`):**
  - Persists `"vision"` (`self.warm_vision_enabled`) and `"input_modalities"` into session `endpoint.json` / `active_endpoints/*.json` and keeps `active_session.warm_vision_enabled` and `active_session.input_modalities` in memory.
- **`scripts/omp_qwen_adapter.py` (`L1326-L1364`):**
  - Already inspects `live_model_record["vision"]` and `live_model_record["input_modalities"]`, failing fast if `explicit_agent_vision is True` while `server_vision_known is False`.
- **`platodoom/catalog.py` (`L252-L262`, `L2210`, `L4181-L4247`):**
  - Static catalog marks `qwen4-obliteratus-35b` and all Qwen4 models (`is_qwen4_model`) as `vision_capable=True`. This is the static assumption that currently overrides live `vision: false` GGUF serving (`ERR-06`).

---

## 3. End-to-End Runtime Dataflow, Storage & Verified `ERR-06` Failure Points

### Current Broken Dataflow on a GUI Repo with a Text-Only Live Colab Endpoint (`qwen4-obliteratus-35b`, `vision: false`, `input_modalities: ["text"]`)

```
Live Colab Server (/v1/models: {id: "qwen4-obliteratus-35b", vision: false, input_modalities: ["text"]})
  │
  ├─► [1] platodoom/rsi/omp_runner.py (ColabEndpointManager.acquire)
  │       • Stores raw /v1/models dict in EndpointContext.live_model_record
  │       • GAP-1: Does NOT surface parsed live vision_capable / input_modalities on EndpointContext,
  │         nor inspect /health or attached_endpoint/active_session if /v1/models omits vision fields.
  │       • GAP-2: run_omp_rsi_turn() has no local defense-in-depth guard if images are passed against
  │         a live vision=false EndpointContext (relies downstream on omp_qwen_adapter or silently ignores in http fallback).
  │
  ├─► [2] platodoom/afk/provider_status.py
  │       • GAP-3 (L156-L165): is_model_vision_capable(model_alias) ONLY checks static platodoom.catalog!
  │         Returns True for "qwen4-obliteratus-35b" even when live endpoint reports vision=false.
  │       • GAP-4 (L368): collect_live_colab_status_summary() ignores sess["vision"] / sess["input_modalities"]
  │         persisted on disk and overwrites "vision_capable" with static is_model_vision_capable(model_alias).
  │         (Downstream: telegram_commands.py:381 & cli.py report "vision=yes" falsely!)
  │
  ├─► [3] platodoom/afk/control_plane.py (run_orchestrator_stage L560, run_orchestrator_recovery_stage L657)
  │       • GAP-5: Passes full AFK_ALLOWED_ROLES (including "visual-implementer", "visual-tester") to prompt
  │         and JSON schema even when live Colab endpoint is text-only!
  │
  ├─► [4] platodoom/afk/sandcastle_engine.py (run_configured_pipeline L569, _execute_stage_roles L459)
  │       • GAP-6: Dispatches _VISION_ROLES ("visual-implementer", "visual-tester") with requires_vision=True
  │         on gui repos without checking live endpoint vision capability or adapting to coding implementer
  │         ("architecture-implementer") + text-compatible "e2e-validator".
  │
  ├─► [5] platodoom/afk/evaluation_cascade.py + visual_evidence.py (Stage B — ALREADY GOOD!)
  │       • Pure Python Playwright runs cleanly: collects desktop/mobile screenshots on disk,
  │         desktop-aria-snapshot.json, mobile-aria-snapshot.json, interactive_controls,
  │         console-network-telemetry.json, blank-frozen-report.json (ffmpeg), mobile_overflow_px,
  │         broken_images, and holdout_step_results. ZERO LLM image dispatch occurs here.
  │
  ├─► [6] platodoom/afk/satisfaction_judge.py (run_stage_c_satisfaction_judge L221)
  │       & platodoom/afk/control_plane.py (run_exploratory_qa_turn L775)
  │       • GAP-7: Both unconditionally set requires_vision = (iface == "gui" and len(image_paths) > 0)
  │         and pass PNG paths into run_structured_control_plane_turn().
  │       • GAP-8: Satisfaction Judge prompt lists PNG files in EVIDENCE_FILES_LIST and asks Judge to inspect
  │         screenshots; neither Judge nor Exploratory QA enters Text-Only Live-Evidence Mode or persists
  │         vision_mode / pixel_inspection_performed / live_model / live_gpu into judge-verdict.json.
  │
  ├─► [7] platodoom/afk/llm_runner.py
  │       • GAP-9 (_probe_live_model_for_active L261): Only runs when model=="active" AND returns only alias str,
  │         discarding live vision / input_modalities / gpu_tier metadata. Never reuses cached EndpointContext.
  │       • GAP-10 (resolve_role_dispatch_target L381-L411):
  │         - Checks static is_model_vision_capable() -> returns True for text-only qwen4-obliteratus-35b GGUF
  │           (causing image bytes to be dispatched and crashing inference!).
  │         - For catalog text-only models, routes to AGY in hybrid/fallback-agy (violating ZERO-FALLBACK rule!)
  │           or raises COLAB_VISION_MISMATCH in strict mode (halting GUI completion!).
  │       • GAP-11 (run_structured_control_plane_turn L1477, run_agentic_stage_turn L1661):
  │         `can_fallback` includes `or err.is_vision_mismatch`, causing AGY fallback under fallback-agy!
  │       • GAP-12 (run_colab_turn L1116-L1130): Post-acquire image guard checks static is_model_vision_capable()
  │         instead of endpoint's live vision capability! Image bytes leak over HTTP to vision=false servers!
  │         Also `_run_colab_via_http` itself lacks a direct guard if invoked with image_paths on vision=false.
  │
  └─► [8] platodoom/afk/polish_loop.py + git_stacking.py + state.py + coordinator.py
          • GAP-13 (polish_loop.py:309 build_satisfaction_summary): Drops vision_mode,
            pixel_inspection_performed, live_model, live_gpu from satisfaction_summary.
          • GAP-14 (git_stacking.py:741 _build_pr_body): Omits vision_mode / pixel_inspection_performed=false
            transparency section from PR body.
          • GAP-15 (state.py:872 record_shipped_judge_turn & coordinator.py:1003-1028): Drops vision_mode /
            pixel_inspection_performed / live_model / live_gpu when persisting shipped turn to afk-state.json
            and omits non-pixel review disclosure from Telegram ship notice.
```

### Storage & Persistence Artifacts Touched by Part 4
- **Round Verdict Artifact (`<run_dir>/rounds/round-<N>/judge-verdict.json`, mode `0o600`):**
  - Validated LLM output keys remain unchanged (`config_schema.py:validate_satisfaction_judge_verdict`).
  - Deterministic post-validation enrichment (`derive_deterministic_judge_summary` / `run_stage_c_satisfaction_judge`) adds top-level transparency metadata:
    - `vision_mode`: `"text_only_live_evidence"` | `"native_vision"` | `"not_applicable"`
    - `pixel_inspection_performed`: `bool` (`False` for text-only live evidence or CLI; `True` only when images were actually sent to a vision-capable model)
    - `live_model`: `Optional[str]` (served model alias/ID from live endpoint or active model)
    - `live_gpu`: `Optional[str]` (live GPU tier, e.g. `"L4"`, `"A100-80GB"`, or `None`)
- **AFK Factory State (`~/.platodoom/afk/state/afk-state.json`, mode `0o600`):**
  - `shipped_judge_turns_by_repo[repo_id][-1]` normalized by `state.py:record_shipped_judge_turn()` — extend with optional `vision_mode`, `pixel_inspection_performed`, `live_model`, `live_gpu` (and fix `coordinator.py:1016` reading `total_rounds_run` vs non-existent `rounds_executed`).
- **Session Registry / Active Endpoints (Read-Only Consumer):**
  - `~/.platodoom/sessions/*/endpoint.json` and `~/.platodoom/active_endpoints/*.json` already persist `"vision"` and `"input_modalities"` from Part 1 (`platodoom/session.py`, `scripts/provision_colab_serving.py`). `provider_status.py:collect_live_colab_status_summary()` must read them directly instead of overriding them with static catalog values.

---

## 4. Existing Modules & Functions to Reuse (Signatures & Contracts)

| File | Symbol & Signature | Current Return / Behavior | Reuse & Backwards-Compatibility Notes |
|---|---|---|---|
| `curation/api_client.py` (RO) | `probe_colab_qwen_endpoint(endpoint_url, *, api_key=None, bearer_token=None, timeout_sec=5.0, verify_inference=False, expected_model=None, fetch_health=False)` | Returns `{ok, online, models, served_models, model_details: {id: dict}, health, vision, gpu_tier, ...}` | Already preserves raw `/v1/models` `vision` & `input_modalities` in `model_details`; pass `fetch_health=True` ONLY if `/v1/models` omits vision fields (`0` extra roundtrips otherwise). |
| `curation/api_client.py` (RO) | `probe_colab_health(endpoint_url, *, bearer_token=None, api_key=None, timeout_sec=5.0)` | Returns `/health` JSON dict with `vision`, `input_modalities`, `gpu_tier`, `active_model` | Use only as bounded fallback when `/v1/models` lacks explicit vision keys. |
| `platodoom/catalog.py` (RO) | `is_vision_capable_model(model_alias, config=None) -> bool` | Static catalog check (`True` for `qwen4-obliteratus-35b` & all Qwen4 models) | **Fallback ONLY** when zero live endpoint metadata exists; never allowed to override live `vision` / `input_modalities`. |
| `platodoom/rsi/omp_runner.py` | `EndpointContext` dataclass (`L195-L210`) | Holds `endpoint_url, api_key, model_id, served_model_id, gpu_tier, context_window, live_model_record, session, reused_warm, lease_acquired, agent_dir=None, borrowed_external_session=False, borrower_lease_slug=None` | **CRITICAL COMPAT:** Existing tests (`test_fs023_standalone_afk_rsi_filter_warm_borrow.py`, `test_rsi_pipeline_and_cli.py`) construct `EndpointContext(...)` directly. Any new fields (`vision_capable: Optional[bool] = None`, `input_modalities: Optional[List[str]] = None`, `health_metadata: Optional[Dict[str, Any]] = None`) **MUST** have defaults and appear at the end! |
| `platodoom/rsi/omp_runner.py` | `ColabEndpointManager.acquire(cancel_event=None) -> EndpointContext` (`L585`) & `.current_endpoint` (`L404`) | Probes `/v1/models` once on acquire and caches `self._endpoint` | Reuse `mgr.current_endpoint` in `llm_runner` for `0`-roundtrip live capability lookups (`§8` row 7). |
| `platodoom/afk/provider_status.py` | `is_model_vision_capable(model_alias, *, config=None)` (`L156`) & `collect_live_colab_status_summary(settings, repos=(), *, env=None)` (`L252`) | Currently static-only; `collect_live_colab_status_summary` returns `None` in pure `"agy"` (`0 ms`) | Preserve pure-`"agy"` `None` short-circuit and `"vision_capable"` key consumed by `telegram_commands.py:381`, `cli.py`, `coordinator.py`, `human_questions.py`. |
| `platodoom/afk/llm_runner.py` | `get_shared_colab_endpoint_manager(...)`, `resolve_role_dispatch_target(...)`, `run_colab_turn(...)`, `run_structured_control_plane_turn(...)`, `run_agentic_stage_turn(...)` | Manages shared process-wide `ColabEndpointManager` cache (`_SHARED_ENDPOINT_MANAGERS`) and routes Colab vs AGY turns | Reuse `_SHARED_ENDPOINT_MANAGERS` cache for `0`-roundtrip live capability lookup; keep `PlatodoomRunnerError(code="COLAB_VISION_MISMATCH", is_vision_mismatch=True)` for the low-level transport image guard. |
| `platodoom/afk/sandcastle_engine.py` | `run_configured_pipeline(...)` (`L569`), `_execute_stage_roles(...)` (`L395`), `_VISION_ROLES` (`L52`) | Validates config against `AFK_ALLOWED_ROLES` and executes Stages 1–4 worktrees | `e2e-validator.md` already operates standalone without `visual-tester` (`L19`); `validate_orchestrator_run_config` already accepts `e2e-validator` as sole Stage 4 agent (`config_schema.py:2333`). |
| `platodoom/afk/visual_evidence.py` | `capture_multi_viewport_evidence(...)` (`L290`) & `capture_playwright_evidence(...)` (`L507`) | Captures screenshots + ARIA snapshots + interactive controls + console/network telemetry + `ffmpeg` blank/frozen report + `mobile_overflow_px` + `broken_images` | Reuse unchanged! Screenshots remain on disk for optional human inspection; text-only Judge & QA consume the structured JSON outputs. |
| `platodoom/afk/satisfaction_judge.py` | `derive_deterministic_judge_summary(verdict, holdout_checklist=None)` (`L92`), `run_stage_c_satisfaction_judge(...)` (`L221`) | Runs 3-layer read-only Judge, validates raw JSON via `validate_satisfaction_judge_verdict`, enriches `derived`, writes `judge-verdict.json` | Keep strict `validate_satisfaction_judge_verdict` untouched on LLM output; attach deterministic `vision_mode`, `pixel_inspection_performed`, `live_model`, `live_gpu` post-validation before writing `judge-verdict.json`. |
| `platodoom/afk/polish_loop.py` | `build_satisfaction_summary(...)` (`L309`) | Builds summary dict passed to `coordinator.py` and `git_stacking.py:_build_pr_body` | Propagate `vision_mode`, `pixel_inspection_performed`, `live_model`, `live_gpu` from `best_checkpoint["judge_verdict"]`. |
| `platodoom/afk/git_stacking.py` | `_build_pr_body(...)` (`L741`) & `stack_verified_turn_and_update_pr(...)` (`L777`) | Builds redacted PR Markdown body and stacks onto `afk_branch` | Extend `_build_pr_body` with explicit `vision_mode` / `pixel_inspection_performed: false` transparency disclosure. |
| `platodoom/afk/state.py` | `record_shipped_judge_turn(repo_id, record, *, state_path=None)` (`L872`) | Normalizes and persists shipped turn records into `afk-state.json` | Add optional `vision_mode`, `pixel_inspection_performed`, `live_model`, `live_gpu` fields cleanly with `None` defaults for backwards compatibility. |

---

## 5. Required Code Edits, Additions & Upstream/Downstream Callers

### 5.1 Canonical Live Vision Resolution Helper (Shared SSOT)
- **Where:** `platodoom/afk/provider_status.py` (and lightweight mirror / import in `platodoom/rsi/omp_runner.py` to avoid circular imports between `rsi` and `afk` — note `platodoom/afk/*` imports from `platodoom/rsi/*`, NOT vice-versa!).
  - **CRITICAL ARCHITECTURE NOTE ON IMPORT DIRECTION:** `platodoom/afk/llm_runner.py` and `platodoom/afk/provider_status.py` import from `platodoom/rsi/*`. Therefore, put the pure stdlib helper `resolve_live_vision_from_metadata(live_model_record=None, *, health=None, session_meta=None) -> Tuple[Optional[bool], Optional[List[str]]]` in `platodoom/rsi/omp_runner.py` (or a zero-dependency helper imported by both), so `platodoom/afk/provider_status.py` can import it with **zero circular imports**!
  - **Exact Precedence Rules (Fail-Safe & Truthful):**
    1. **Live `/v1/models` record (`live_model_record`):**
       - Extract `input_modalities` from `rec.get("input_modalities") or rec.get("input")` if it is a non-empty list/tuple of strings.
       - If `isinstance(rec.get("vision"), bool)`:
         - If `rec["vision"] is False` → **`False`** (strictly overrides catalog AND any stale hint!).
         - If `rec["vision"] is True`: if `input_modalities` is explicitly present and does NOT contain `"image"`, treat conservatively as `False`; else **`True`**.
       - Else if `input_modalities` is present → **`"image" in [m.lower() for m in input_modalities]`**.
       - Else if `str(rec.get("modality") or "").strip().lower() in ("multimodal", "vision", "vlm")` → **`True`**.
    2. **Live `/health` payload (`health`):** Same exact `vision` bool → `input_modalities` precedence when `/v1/models` did not declare either.
    3. **Persisted/in-memory live session metadata (`session_meta` / `active_session`):** Check explicit bool keys (`vision`, `warm_vision_enabled`), then `input_modalities` / `input` list.
    4. **Return `(None, None)` when ZERO live metadata is present** — ONLY THEN may callers fall back to static `platodoom.catalog.is_vision_capable_model(alias)`.

### 5.2 Exact Module-by-Module Edit Plan

1. **`platodoom/rsi/omp_runner.py`**
   - Add pure helper `extract_live_endpoint_vision(live_model_record=None, *, health=None, session_meta=None) -> Tuple[Optional[bool], Optional[List[str]]]` (strictly checking `isinstance(..., bool)` so `False` is never dropped).
   - Extend `EndpointContext` dataclass (`L195`) with defaulted trailing fields:
     - `vision_capable: Optional[bool] = None`
     - `input_modalities: Optional[List[str]] = None`
     - `health_metadata: Optional[Dict[str, Any]] = None`
     - Add helper method/property `resolve_live_vision_capable(self) -> Optional[bool]` that checks `self.vision_capable`, `self.live_model_record`, `self.health_metadata`, `self.input_modalities`, and `self.session` (`warm_vision_enabled` / `vision` / `input_modalities`).
   - Update `_acquire_borrowed_external_locked` (`L480-L580`) and `acquire` Path 3 (`L855-L930`):
     - Populate `vision_capable`, `input_modalities`, and `health_metadata` from `live_model_record`, `probe`, `source_session`, `attached_endpoint`, or `warm_cand`.
     - If `/v1/models` already returned `vision` or `input_modalities`: **0 extra network calls**. ONLY if both are absent AND session/attached metadata lacked them, call `probe_colab_health(...)` once (bounded `timeout_sec=1.5`) to populate `health_metadata` / `vision_capable` / `input_modalities`.
   - Update `run_omp_rsi_turn` (`L977`):
     - Defense-in-depth guard: if `images` is non-empty (or `vision=True` with `images`) and `endpoint.resolve_live_vision_capable() is False`, fail fast locally (`ValueError` / `RuntimeError` or typed exception caught by `llm_runner`) BEFORE invoking `omp` or HTTP!
   - **Callers verified:** `platodoom/rsi/score.py:1083`, `platodoom/afk/llm_runner.py`, `tests/test_fs023_standalone_afk_rsi_filter_warm_borrow.py`, `tests/test_rsi_pipeline_and_cli.py`. All stay 100% compatible because new `EndpointContext` fields are optional with defaults.

2. **`platodoom/afk/provider_status.py`**
   - Update `is_model_vision_capable(model_alias, *, config=None, live_model_record=None, health=None, live_metadata=None) -> bool` (`L156`):
     - First call `extract_live_endpoint_vision(live_model_record, health=health, session_meta=live_metadata)`.
     - If live capability is a `bool` (`True` or `False`), return it immediately — **overriding** static `platodoom.catalog.is_vision_capable_model`.
     - Fall back to static `is_vision_capable_model(cleaned, config=config)` ONLY when live capability is `None`.
   - Update `collect_live_colab_status_summary` (`L364-L374`):
     - Extract live `(live_vis, live_mods)` from `sess` (`vision`, `warm_vision_enabled`, `input_modalities`, `live_model_record`).
     - Set `"vision_capable": live_vis if isinstance(live_vis, bool) else (is_model_vision_capable(model_alias) if model_alias else False)` and include `"input_modalities": live_mods` (default `["text", "image"]` if vision else `["text"]`) and `"vision_source": "live"` vs `"catalog"`.
     - Pure-`"agy"` short-circuit (`L263`) remains untouched (`0 ms`, returns `None`).
   - Update `probe_warm_colab_recovery` (`L421-L579`):
     - Include extracted `"vision"` / `"input_modalities"` in returned dict from `probe` / `cand` (non-breaking additive keys).
   - **Callers verified:** `platodoom/afk/telegram_commands.py:381,1081,1119` (Part 3 boundary — automatically displays truthful `vision=no` without editing!), `platodoom/afk/cli.py:210,350,581`, `platodoom/afk/coordinator.py:1798,1956`, `platodoom/afk/human_questions.py:462`, `platodoom/afk/llm_runner.py:301`, `tests/test_afk_auth_warm_and_github_enroll.py`, `tests/test_fs026_part1_afk_foundation.py`, `tests/test_fs044_part3_outage_cooldown_telegram_rsi.py`.

3. **`platodoom/afk/llm_runner.py`**
   - Add authoritative live capability probe/cache helper `resolve_live_colab_capabilities(*, settings, repo=None, active_session=None, model_alias=None, env=None, allow_network_probe=True) -> Dict[str, Any]` (superseding/extending `_probe_live_model_for_active`, keeping `_probe_live_model_for_active` as a thin backwards-compatible wrapper if anything calls it):
     - Pure `"agy"` short-circuit → returns immediately (`0 ms`, `0` probes).
     - **Priority 1 (`0` network roundtrips, `0 ms`):** Scan `_SHARED_ENDPOINT_MANAGERS` for an already-acquired `mgr.current_endpoint` matching `(endpoint_override, active_session, env_home)` (and matching `model_alias` or `"active"`). Reuse its `served_model_id`, `gpu_tier`, `live_model_record`, `vision_capable`, `input_modalities`.
     - **Priority 2 (`0` network roundtrips when populated):** Check `active_session` (`warm_vision_enabled` / `vision`, `input_modalities`, `live_model_record`, `active_model`, `gpu_tier`, `endpoint_url`). If `active_session` has `endpoint_url` but no live vision metadata yet and `allow_network_probe`, run one bounded `probe_colab_qwen_endpoint(..., timeout_sec=1.5, verify_inference=False)`.
     - **Priority 3 (bounded `<= 1.5s`):** If explicit `colab_endpoint_url` / `PLATODOOM_AFK_COLAB_ENDPOINT_URL` is configured and `allow_network_probe`, run one bounded `probe_colab_qwen_endpoint(..., timeout_sec=1.5, verify_inference=False)` (fetching `/health` ONLY if `/v1/models` omitted `vision` & `input_modalities`), selecting the matching model's `model_details` record.
     - **Priority 4 (`0` extra probes if disk has live metadata, else bounded `<= 1.2s`):** Check `collect_live_colab_status_summary(settings, [repo] if repo else (), env=env)` (or `discover_warm_colab_endpoints` if needed) for a warm session's `vision_capable` / `input_modalities` / `model_alias` / `gpu_tier`.
     - **Priority 5 (Fallback ONLY when NO live endpoint exists):** Return `has_live_endpoint=False`, `live_vision_capable=is_model_vision_capable(chosen_alias)` (or `False` for unknown/`"active"`), `source="catalog"`.
     - Returns: `{has_live_endpoint, endpoint_url, live_model, live_gpu, live_vision_capable, input_modalities, live_model_record, source}`.
   - Update `resolve_role_dispatch_target(...)` (`L311-L421`):
     - Keep pure `"agy"` short-circuit (`L352-L361`) and explicit `hybrid` user AGY override (`L364-L374`) untouched.
     - When target resolves to `platodoom-colab` (in BOTH `platodoom-colab` AND `hybrid` modes):
       - Resolve live capabilities via `resolve_live_colab_capabilities(...)` (regardless of whether `chosen_colab_model == "active"` OR an explicit alias like `"qwen4-obliteratus-35b"`!).
       - **ZERO-FALLBACK RULE (`§5.1 #2`):** NEVER route to `agy` and NEVER raise `COLAB_VISION_MISMATCH` when `requires_vision=True` and `live_vision_capable` is `False`!
       - Instead return `provider="platodoom-colab"`, `enable_vision=bool(requires_vision and live_vision_capable)`, `live_vision_capable=bool(live_vision_capable)`, `vision_mode=("native_vision" if (requires_vision and live_vision_capable) else ("text_only_live_evidence" if requires_vision else "not_applicable"))`, `pixel_inspection_performed=bool(requires_vision and live_vision_capable)`, `live_model`, `live_gpu`, `routed_from=None`, `route_reason=("text_only_live_evidence" if (requires_vision and not live_vision_capable) else None)`.
   - Update `run_colab_turn(...)` (`L1116-L1130`) & `_run_colab_via_http(...)` (`L840`):
     - **Defense-in-Depth Image Dispatch Guard (`§5.1 #2`, `§10 #6`):** Whenever `image_paths` is non-empty (and `enable_vision=True` — or even if a direct caller passes raw `image_paths` into `run_colab_turn` with `enable_vision=True` or directly into `_run_colab_via_http`), check **live** vision capability from `endpoint.resolve_live_vision_capable()` (falling back to static catalog ONLY if `endpoint.resolve_live_vision_capable() is None`).
     - If `live_vision is False`: raise `PlatodoomRunnerError(..., code="COLAB_VISION_MISMATCH", is_vision_mismatch=True)` **strictly BEFORE** `_prepare_normalized_images`, `_post_openai_chat_completion`, or `run_omp_rsi_turn` (`0` image bytes read/encoded/sent over the wire!).
     - Also return `"live_model": endpoint.served_model_id or endpoint.model_id`, `"live_gpu": endpoint.gpu_tier`, `"live_vision_capable": endpoint_live_vision` in `run_colab_turn` / `_run_colab_via_http` results!
   - Update `run_structured_control_plane_turn(...)` (`L1379-L1538`) & `run_agentic_stage_turn(...)` (`L1541-L1687`):
     - Pass `enable_vision=bool(dispatch["enable_vision"] and image_paths)` and `image_paths=(image_paths if (dispatch["enable_vision"] and resume_id is None) else ())` to `run_colab_turn` so text-only dispatch sends `0` images.
     - **CRITICAL (`L1477` & `L1661`):** Remove `or err.is_vision_mismatch` from `can_fallback` so `COLAB_VISION_MISMATCH` NEVER triggers AGY fallback even under `failover_policy == "fallback-agy"`!
     - Propagate `vision_mode`, `pixel_inspection_performed`, `live_model`, `live_gpu`, `live_vision_capable` into returned metadata dicts.
   - **Callers verified:** `control_plane.py`, `satisfaction_judge.py`, `sandcastle_engine.py`, `evaluation_cascade.py`, `coordinator.py`, `holdout_checklist.py`, `tests/test_fs026_part2_afk_factory_e2e.py`.

4. **`platodoom/afk/sandcastle_engine.py`**
   - Add deterministic role-adaptation helper (e.g., `adapt_run_config_for_live_vision(validated_config, *, settings, repo, active_session=None, env=None, logger=None)`) invoked in `run_configured_pipeline` (`L569-L610`) right after `validate_run_config`:
     - Only applies when `validated["verification_profile"] == "gui"` (or any `_VISION_ROLES` present) AND effective provider mode != `"agy"` AND `resolve_live_colab_capabilities(...)["live_vision_capable"] is False`.
     - Strips `visual-implementer` and `visual-tester` from `enabled_agents`:
       - If `visual-implementer` was removed and NO other Stage 3 implementer (`AFK_STAGE_ROLES[3]`) remains, adds `architecture-implementer` (inheriting `stage_models`, `stage_mcp_allowlist=[]`, and `disjoint_file_ownership_notes`).
       - If `visual-tester` was removed and `e2e-validator` is not already in `enabled_agents`, adds `e2e-validator` (inheriting `stage_models`, `stage_mcp_allowlist`, and notes) so mandatory Stage 4 Playwright E2E verification always runs!
       - Respects `max_agents_cap` and removes dropped vision roles from `stage_models`, `stage_mcp_allowlist`, `disjoint_file_ownership_notes`.
     - In `_execute_stage_roles` (`L459`): compute `requires_vision = role in _VISION_ROLES and run_config.get("verification_profile") == "gui" and live_vision_capable` so text-only runs always dispatch with `requires_vision=False`.
     - Include `live_vision_capable` and `adapted_vision_roles` in `run_configured_pipeline` return dict.
   - **Callers verified:** `platodoom/afk/control_plane.py:run_sandcastle_engine_turn` (`L910`), `platodoom/afk/polish_loop.py:482`.

5. **`platodoom/afk/control_plane.py`**
   - **`run_orchestrator_stage` (`L560-L654`) & `run_orchestrator_recovery_stage` (`L657-L754`):**
     - Check live Colab capability via `resolve_live_colab_capabilities(...)` when effective provider != `"agy"`.
     - When `live_vision_capable is False`: filter `visual-implementer` and `visual-tester` out of `eff_allowed_roles` passed to BOTH `ALLOWED_ROLES` prompt text AND `build_orchestrator_json_schema(allowed_roles=eff_allowed_roles, ...)` AND `build_orchestrator_recovery_json_schema(...)`.
     - Append a clear concise note to the orchestrator prompt explaining that the active live Colab endpoint is text-only (`vision: false`), so use coding implementers (e.g., `architecture-implementer`) + `e2e-validator` (text-compatible Playwright E2E) and omit `visual-implementer`/`visual-tester`.
     - Also defensively sanitize `run_config` if needed so `visual-implementer`/`visual-tester` cannot slip through.
   - **`run_exploratory_qa_turn` (`L757-L866`):**
     - Keep `capture_playwright_evidence(...)` running unchanged on `iface == "gui"` (keeps screenshots on disk and writes ARIA snapshots, interactive controls, console/network telemetry, and `ffmpeg` blank/frozen report).
     - Before calling `run_structured_control_plane_turn`, determine live vision capability:
       - If `iface == "gui"` and effective provider != `"agy"` and `live_vision_capable is False`:
         - Set `qa_requires_vision = False`, `qa_image_paths = []`, `vision_mode = "text_only_live_evidence"`, `pixel_inspection_performed = False`.
         - Append explicit **Text-Only Live-Evidence Mode** guidance to the prompt directing QA to inspect the structured JSON artifacts in `ev_dir` (`console-network-telemetry.json`, `blank-frozen-report.json`, `desktop-aria-snapshot.json`, `mobile-aria-snapshot.json`) without reading PNG images.
       - Else if `iface == "gui"` and `len(image_paths) > 0`:
         - Keep `qa_requires_vision = True`, `qa_image_paths = image_paths`, `vision_mode = "native_vision"`, `pixel_inspection_performed = True`.
       - Else (`cli`): `qa_requires_vision = False`, `qa_image_paths = []`, `vision_mode = "not_applicable"`, `pixel_inspection_performed = False`.
     - Return `vision_mode`, `pixel_inspection_performed`, `live_model`, `live_gpu` in `run_exploratory_qa_turn` output dict.
   - **Callers verified:** `platodoom/afk/coordinator.py:626,901`, `platodoom/afk/polish_loop.py:534,692`.

6. **`platodoom/afk/satisfaction_judge.py`**
   - Update `run_stage_c_satisfaction_judge` (`L221-L357`):
     - Resolve effective provider & live Colab capability (`resolve_live_colab_capabilities(...)`).
     - Determine `text_only_gui = (iface == "gui" and eff_provider != "agy" and live_vision_capable is False)`.
     - **When `text_only_gui` is True:**
       - Set `requires_vision = False` and `dispatch_image_paths = []` (`0` image payloads sent! Captured PNGs stay on disk in `ev_dir` for human inspection).
       - Filter image/video extensions (`.png`, `.jpg`, `.jpeg`, `.webp`, `.gif`, `.webm`) out of `EVIDENCE_FILES_LIST` passed to the prompt so the text-only model reads structured JSON/text files (`stage-a.json`, `stage-b.json`, `console-network-telemetry.json`, `blank-frozen-report.json`, `desktop-aria-snapshot.json`, `mobile-aria-snapshot.json`, `round-diff.patch`).
       - Append explicit **Text-Only Live-Evidence Mode** instructions to the prompt explaining:
         - The live Colab model is text-only (`vision: false`, `pixel_inspection_performed: false`); DO NOT fail or return `INSUFFICIENT_EVIDENCE` solely because raw PNG pixels are not attached.
         - Judge all 6 universal dimensions and every hidden holdout honestly from Stage A + Stage B's structured live evidence (Playwright holdout `PASS`/`FAIL`, desktop & mobile ARIA snapshots, `interactive_controls`, console/pageerror/HTTP 4xx–5xx logs, `ffmpeg` blank/solid/frozen checks, broken `<img>` counts, `mobile_overflow_px`, and `round-diff.patch`).
         - Note transparently in `rationale_before_verdict` that pixel-level visual inspection was skipped (`pixel_inspection_performed: false`).
       - Set `vision_mode = "text_only_live_evidence"`, `pixel_inspection_performed = False`.
     - **When `iface == "gui"` and `not text_only_gui` and `len(image_paths) > 0`:**
       - Preserve full native multimodal inspection: `requires_vision = True`, `dispatch_image_paths = image_paths`, `vision_mode = "native_vision"`, `pixel_inspection_performed = True`.
     - **When `iface != "gui"` (or no images):**
       - `requires_vision = False`, `dispatch_image_paths = []`, `vision_mode = "not_applicable"`, `pixel_inspection_performed = False`.
     - Attach deterministic Python-verified fields onto `derived` verdict dict BEFORE writing `judge-verdict.json` (both normal path and Stage B incomplete-capture early-return path):
       - `derived["vision_mode"] = vision_mode`
       - `derived["pixel_inspection_performed"] = pixel_inspection_performed`
       - `derived["live_model"] = live_model` (from `res.get("live_model") or res.get("model_used") or cap.get("live_model")`)
       - `derived["live_gpu"] = live_gpu` (from `res.get("live_gpu") or cap.get("live_gpu")`)
       - Also mirror in `derived["derived"]` or keep top-level (top-level keys `vision_mode`, `pixel_inspection_performed`, `live_model`, `live_gpu` directly match `§5.1 #3` & `§10 #6`!).
     - Return `vision_mode`, `pixel_inspection_performed`, `live_model`, `live_gpu` in `run_stage_c_satisfaction_judge` return dict.
   - **Callers verified:** `platodoom/afk/polish_loop.py:573`.

7. **`platodoom/afk/polish_loop.py`**
   - Update `build_satisfaction_summary` (`L309-L336`):
     - Propagate `vision_mode`, `pixel_inspection_performed`, `live_model`, `live_gpu` from `verdict` (with sensible `None` defaults when absent on legacy verdicts).
   - **Callers verified:** `platodoom/afk/coordinator.py:948,975,1016-1024`, `platodoom/afk/git_stacking.py:746`.

8. **`platodoom/afk/git_stacking.py`**
   - Update `_build_pr_body` (`L741-L774`):
     - Read `vision_mode`, `pixel_inspection_performed`, `live_model`, `live_gpu` from `satisfaction_summary`.
     - When `vision_mode == "text_only_live_evidence"` or `pixel_inspection_performed is False` (when explicitly set on a GUI/text-only review):
       - Emit a clear `### Visual Verification Mode` section including literal machine- and human-readable transparency:
         - `- **Vision Mode:** \`text_only_live_evidence\``
         - `- **Pixel Inspection Performed:** \`false\`` (`pixel_inspection_performed: false`)
         - `- **Live Model / GPU:** \`<live_model>\` (\`<live_gpu>\`)` (when present)
         - Explicit note that live Playwright E2E holdouts, desktop/mobile ARIA DOM snapshots, console/pageerror/network 4xx–5xx telemetry, `ffmpeg` blank/frozen frame checks, broken-image checks, and mobile layout-overflow checks passed, while pixel-level aesthetic review was skipped because the live Colab model is text-only (`vision: false`).
     - When `vision_mode == "native_vision"` and `pixel_inspection_performed is True`:
       - Emit concise `- **Vision Mode:** \`native_vision\` (\`pixel_inspection_performed: true\`)`.
   - **Callers verified:** `platodoom/afk/git_stacking.py:907` (`stack_verified_turn_and_update_pr`).

9. **`platodoom/afk/state.py`**
   - Update `record_shipped_judge_turn` (`L872-L950`):
     - Preserve optional fields on each shipped turn record in `afk-state.json`:
       - `"vision_mode"`: non-empty str or `None`
       - `"pixel_inspection_performed"`: `bool` if `isinstance(..., bool)` else `None`
       - `"live_model"`: non-empty str or `None`
       - `"live_gpu"`: non-empty str or `None`
   - **Callers verified:** `platodoom/afk/coordinator.py:1003`, `tests/test_fs026_part2_afk_factory_e2e.py:87`.

10. **`platodoom/afk/coordinator.py`**
    - Update `execute_turn_for_signal`:
      - Propagate `vision_mode`, `pixel_inspection_performed`, `live_model`, `live_gpu` from `polish_res["satisfaction_summary"]` into:
        1. `turn_result` (top-level convenience fields alongside `turn_result["satisfaction_summary"]`),
        2. `record_shipped_judge_turn(...)` call (`L1003-L1019`) — also fix `total_rounds` reading `polish_res["satisfaction_summary"].get("total_rounds_run")` (was `.get("rounds_executed")`),
        3. Ship notice sent to `_notify_telegram_optional(...)` (`L1021-L1028`): append transparent text-only disclosure (e.g., `"\nVision: text_only_live_evidence (pixel_inspection_performed=false)"` + model/GPU) when shipped in `text_only_live_evidence` mode!
      - In `_extract_provider_outage_metadata` (`L397`): do NOT treat `cur.is_vision_mismatch` as a provider outage cooldown (a direct low-level image-dispatch guard breach is a capability mismatch, not a Colab server outage/disconnect!).
    - Also in `exploratory-qa` branch (`L626-L654`): propagate `vision_mode` and `pixel_inspection_performed` on `turn_result["qa_result"]`.

11. **Existing & New Test Suites (`tests/`)**
    - **SUPERSEDED CONTRACT ALERT — `tests/test_fs026_part2_afk_factory_e2e.py` (`L1207-L1223`):**
      - Lines 1215–1222 currently assert the **old FS-026 behavior**: `resolve_role_dispatch_target(role="satisfaction-judge", settings=strict_settings, requires_vision=True)` raises `COLAB_VISION_MISMATCH`, and `hybrid_settings` routes to `provider="agy", routed_from="platodoom-colab"`.
      - **FS-044 `§5.1 #2` & `§10 #6` explicitly supersede this:** BOTH `platodoom-colab` AND `hybrid` MUST stay on `platodoom-colab` in text-only live-evidence mode (`enable_vision=False`, `0` AGY calls, `0` `COLAB_VISION_MISMATCH` halts on dispatch), while `COLAB_VISION_MISMATCH` is asserted on **direct low-level image dispatch** (`run_colab_turn(..., enable_vision=True, image_paths=[png])` against a live `vision: false` endpoint).
      - Stage 3 implementer MUST update `tests/test_fs026_part2_afk_factory_e2e.py:1207-1223` to align with FS-044 `§5.1` while keeping all other Group 6 assertions intact!
    - **New Comprehensive Live-Runtime Test Suite:** `tests/test_fs044_part4_live_vision_text_only_gui.py` verifying EVERY item in `§10 #6`, `§8` row 7, and `§9` row 8 against a real loopback HTTP server serving `qwen4-obliteratus-35b` (catalog-vision-capable alias!) with live `"vision": false, "input_modalities": ["text"]` AND toggling to `"vision": true, "input_modalities": ["text", "image"]`:
      1. Live `/v1/models` & `/health` override static catalog (`qwen4-obliteratus-35b` → `live_vision_capable=False`); `collect_live_colab_status_summary` reports `vision_capable=False`; cached `EndpointContext` incurs `0` extra network roundtrips (`<= 2.0s` budget).
      2. Full GUI turn (`run_orchestrator_stage` + `run_configured_pipeline` + Stage B live capture + `run_stage_c_satisfaction_judge` + `run_exploratory_qa_turn` + `stack_verified_turn_and_update_pr` + `execute_turn_for_signal`) on `vision: false` completes and ships cleanly in BOTH `platodoom-colab` (with `queue`/`fail-fast`/`fallback-agy`) AND `hybrid` modes with **`0` image payloads sent**, **`0` AGY calls**, **`0` `COLAB_VISION_MISMATCH` halts**, inner-loop role adaptation (`visual-implementer`/`visual-tester` omitted, `architecture-implementer` + `e2e-validator` run), screenshots retained on disk, and explicit `vision_mode: "text_only_live_evidence"` + `pixel_inspection_performed: false` persisted in `judge-verdict.json`, `afk-state.json`, PR body, and ship notice.
      3. Same live endpoint reporting `"vision": true, "input_modalities": ["text", "image"]` preserves native Colab multimodal screenshot inspection (`image_url` payloads received on Colab, `vision_mode: "native_vision"`, `pixel_inspection_performed: true`, still `0` AGY fallbacks).
      4. Direct low-level image dispatch (`run_colab_turn(..., enable_vision=True, image_paths=[png])` and `_run_colab_via_http`) against a live `vision: false` endpoint fails fast locally with `COLAB_VISION_MISMATCH` and `0` `/chat/completions` POST requests received by the server (`0` image bytes transmitted over the wire).
      5. Pure `"agy"` mode continues to incur `0` Colab probes (`0 ms`) and `collect_live_colab_status_summary` returns `None`.
