# Implementation Blueprint (Auto-Bridged Stage 2 for FS-044 Part 4 Run `20261228T030721-219-g5db`)

## FS-044 PART 4 OF 6 Governance, Live Vision Truthfulness & Zero-Fallback Text-Only GUI Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`). Never fall back to AGY or any other external provider when a live Colab model is text-only; never transmit image payloads to a live `vision: false` server; never falsely claim pixel inspection occurred when judged in text-only mode.
- **STRICT PART 4 SCOPE ONLY (`platodoom/rsi/omp_runner.py`, `platodoom/afk/{provider_status,llm_runner,sandcastle_engine,control_plane,satisfaction_judge,git_stacking,coordinator}.py` & Part 4 pytest suites):**
  - **IN SCOPE (§5.1 #1–#3, §8 row 7, §9 row 8, §10 #6):**
    1. **Authoritative Live Capability Resolution (`platodoom/rsi/omp_runner.py`, `platodoom/afk/provider_status.py`):**
       - Extract authoritative `live_vision_capable: Optional[bool]` and `live_input_modalities: List[str]` from the live connected endpoint's already-probed `/v1/models` and `/health` metadata (`<= 2.0 s`, `0` extra network roundtrips when cached on `EndpointContext` or live session metadata).
       - When live metadata explicitly reports `vision: false` or `input_modalities` excluding `"image"` (e.g., `["text"]`), treat the live endpoint strictly as **text-only** (`live_vision_capable = False`) even if the static model-family catalog marks the alias (e.g., `qwen4-obliteratus-35b`) as vision-capable.
    2. **Zero-Fallback Text-Only GUI Inner Loop, Stage C & Exploratory QA (`platodoom/afk/sandcastle_engine.py`, `platodoom/afk/control_plane.py`, `platodoom/afk/satisfaction_judge.py`, `platodoom/afk/llm_runner.py`):**
       - **Strictly Zero Cross-Provider Fallbacks:** Remove/disable automatic AGY or external fallback routing triggered by text-only Colab vision capability—regardless of whether `provider_mode` is `platodoom-colab` or `hybrid` and regardless of `failover_policy` (`0` AGY/external fallback calls).
       - **Text-Compatible Inner-Loop Roles (`sandcastle_engine.py`, `control_plane.py`):** When targeting a live text-only Colab endpoint (`live_vision_capable == False`) on a `gui` repository, prevent `visual-implementer` / `visual-tester` from demanding vision (`requires_vision=False` / adapt or substitute coding implementer + text-compatible `e2e-validator`) so live Playwright E2E executes cleanly on the text-only Colab model with `0` crashes and `0` image attachments.
       - **Full Stage B Structured Live Evidence Preserved:** Keep full Stage B Python Playwright capture intact (holdout `PASS`/`FAIL` steps, desktop & mobile `ariaSnapshot` DOM trees, interactive controls, console/pageerror/network 4xx–5xx telemetry, `ffmpeg` blank/frozen screen report, broken `<img>` counts, `mobile_overflow_px`, plus screenshots saved on disk for human review).
       - **Text-Only Stage C Satisfaction Judge & Exploratory QA (`satisfaction_judge.py`, `control_plane.py`):** On a live `vision: false` Colab endpoint, execute Stage C Satisfaction Judge and Exploratory QA directly on the active text-only Colab model with `requires_vision=False`, `enable_vision=False`, and `image_paths=[]` (`0` image bytes sent, `0` `COLAB_VISION_MISMATCH` halts, `0` external fallbacks), instructing the judge clearly to evaluate all quality dimensions and holdouts from Stage A + Stage B's structured live evidence and git diff so passing builds promote, stack, and ship PRs cleanly.
       - **Defense-in-Depth Image Dispatch Guard (`llm_runner.py`):** Retain a local fail-fast guard at the low-level transport boundary so if any direct caller explicitly passes non-empty `image_paths` with `enable_vision=True` against a live `vision: false` endpoint, it fails fast locally with typed `COLAB_VISION_MISMATCH` BEFORE transmitting any image bytes over the wire (`0` corrupted/broken multimodal HTTP payloads sent).
    3. **Transparent Non-Pixel Disclosure & Native Vision Preservation (`platodoom/afk/satisfaction_judge.py`, `platodoom/afk/git_stacking.py`, `platodoom/afk/coordinator.py`):**
       - Persist explicit structured metadata (`vision_mode: "text_only_live_evidence"`, `pixel_inspection_performed: False`, `live_model`, `live_gpu`) into `judge-verdict.json`, `satisfaction_summary`, AFK turn state, and the stacked PR description / Telegram ship notice whenever Stage C runs in Text-Only Live-Evidence Mode.
       - Whenever the live Colab endpoint reports `vision: true` (and `"image"` in `input_modalities`), preserve full native Colab multimodal screenshot & 3x2 keyframe-strip inspection cleanly (`vision_mode: "native_multimodal"`, `pixel_inspection_performed: True`, still `0` external fallbacks).
  - **STRICTLY OUT OF SCOPE FOR PART 4 (DO NOT TOUCH):** Do NOT re-implement or regress Parts 1, 2, or 3, and do NOT touch Parts 5–6 (§7 FILMS Cross-Channel Batch Backlog & Clip Dialogue UI Declutter). Do NOT edit `curation/colab_server.py`, `scripts/provision_colab_serving.py`, `scripts/batch_cron_orchestrator.py`, `notebooks/`, `platodoom/rsi/fs_utils.py`, `platodoom/rsi/state.py`, `platodoom/afk/blackboard.py`, `platodoom/afk/appliance.py`, `platodoom/afk/outer_loop_hook.py`, `platodoom/afk/telegram*.py`, `platodoom/afk/cli.py`, `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`, `platodoom/films*.py`, `web/`, `server/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..043*.mts`, `.sandcastle/scan-plan-implement-fs044-part{1,2,3,5,6}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all Part 4 edits and pytest suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs044_part4_live_vision_text_only_gui.py` against a real local loopback OpenAI-compatible HTTP server serving a catalog-vision-capable alias (`qwen4-obliteratus-35b`) with `"vision": false` and `"input_modalities": ["text"]` verifying: (1) full GUI inner-loop + Stage B + Stage C Satisfaction Judge + Exploratory QA + PR body generation completes cleanly with `0` crashes, `0` `COLAB_VISION_MISMATCH` halts, strictly `0` image payloads received by the server, and strictly `0` AGY/external fallback calls in BOTH `platodoom-colab` and `hybrid` modes; (2) `judge-verdict.json` and the generated PR body explicitly record `vision_mode='text_only_live_evidence'` and `pixel_inspection_performed=False`; (3) flipping the same loopback server to `"vision": true, "input_modalities": ["text", "image"]` preserves native Colab multimodal screenshot inspection cleanly; (4) low-level direct image dispatch against a live `vision: false` endpoint still fails fast locally with `0` image bytes sent — plus keep `tests/test_fs025_multimodal_vision.py`, `tests/test_fs026_part1_afk_foundation.py`, and `tests/test_fs026_part2_afk_factory_e2e.py` (updating any legacy tests that asserted old AGY vision fallback to match FS-044 §5 zero-fallback contract where applicable) 100% green.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_044.md`
- Refined Specification & Codebase Map: `wayfinder/20261228T030721-219-g5db/refined-specification.md`, `wayfinder/20261228T030721-219-g5db/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261228T030721-219-g5db/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture & Execution DAG — FS-044 Part 4 of 6: Live Endpoint Vision Truthfulness & Zero-Fallback Text-Only GUI Completion

**Run ID:** `20261228T030721-219-g5db`  
**Planner Role:** `architecture-planner` (sole Stage 2 planner; single-owner Stage 3 handoff to `architecture-implementer`)  
**Target Branch:** `agent/plan-20261228T030721-219-g5db`  
**Authoritative Spec Slice:** `functional_specification_044.md` — `§1` (`[ERR-06]`), `§1.3` (`[P-06]`), `§5` (`§5.1 #1–#3`), `§8` row 7, `§9` row 8, `§10 #6` **ONLY**.  
**Domain Vocabulary & Core Invariants:** Strictly aligned with [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and `RULE[user_global]` (first-principles modeling, root-cause architectural ownership, fail-fast transport boundaries, zero silent fallbacks, live runtime verification).

---

## 1. Strict Part 4 Scope, Hard Boundaries & Binding Vocabulary

### 1.1 Exact In-Scope File Manifest (Single-Owner Stage 3: `architecture-implementer`)

| Module ID | File Path | Architectural Layer | Change Summary |
| :--- | :--- | :--- | :--- |
| **M1** | `platodoom/rsi/omp_runner.py` | Foundation / SSOT Live Capability | Add zero-dependency `extract_live_endpoint_vision()`, `ColabVisionMismatchError`, defaulted trailing fields + live resolution methods on `EndpointContext`, single-probe live vision/GPU hydration in `ColabEndpointManager`, and local guard in `run_omp_rsi_turn()`. |
| **M2** | `platodoom/afk/provider_status.py` | Provider & Session Status | Extend `is_model_vision_capable()` to honor live metadata over static catalog; fix `collect_live_colab_status_summary()` to report persisted live `vision` / `input_modalities` truthfully; expose live `vision` / `input_modalities` in `probe_warm_colab_recovery()`. |
| **M3** | `platodoom/afk/llm_runner.py` | Unified LLM Dispatch & Transport | Add cached `resolve_live_colab_capabilities()`; enforce zero-fallback text-only dispatch in `resolve_role_dispatch_target()` (`platodoom-colab` & `hybrid`); enforce defense-in-depth local image guard in `run_colab_turn()` & `_run_colab_via_http()`; remove `err.is_vision_mismatch` from `can_fallback` in `run_structured_control_plane_turn()` & `run_agentic_stage_turn()`. |
| **M4** | `platodoom/afk/sandcastle_engine.py` | Inner-Loop Role Engine (Stages 1–4) | Add `adapt_run_config_for_live_vision()` stripping `visual-implementer` / `visual-tester` and substituting `architecture-implementer` / `e2e-validator` within `max_agents_cap` on live text-only Colab; gate `_execute_stage_roles` `requires_vision` on live capability. |
| **M5** | `platodoom/afk/control_plane.py` | Orchestrator & Exploratory QA | Filter `visual-implementer` / `visual-tester` out of prompt + JSON schema in `run_orchestrator_stage()` & `run_orchestrator_recovery_stage()` on live text-only Colab; run `run_exploratory_qa_turn()` in Text-Only Live-Evidence Mode (`0` images sent, Stage B Playwright capture preserved). |
| **M6** | `platodoom/afk/satisfaction_judge.py` | Stage C Satisfaction Judge | Run `run_stage_c_satisfaction_judge()` in Text-Only Live-Evidence Mode (`requires_vision=False`, `image_paths=[]`, raster/video paths filtered from prompt list, explicit prompt guidance) on live text-only Colab; preserve full native multimodal inspection on live `vision: true`; deterministically persist `vision_mode`, `pixel_inspection_performed`, `live_model`, `live_gpu` in `judge-verdict.json`. |
| **M7** | `platodoom/afk/polish_loop.py` | Multi-Round Polish Summary | Propagate `vision_mode`, `pixel_inspection_performed`, `live_model`, `live_gpu` in `build_satisfaction_summary()`. |
| **M8** | `platodoom/afk/git_stacking.py` | PR Stacking & Body Rendering | Render explicit `### Visual Verification Mode` disclosure in `_build_pr_body()`; compute and return `pr_body` unconditionally in `stack_verified_turn_and_update_pr()` (both remote and local-only). |
| **M9** | `platodoom/afk/state.py` | Persistent AFK Turn State | Persist optional `vision_mode`, `pixel_inspection_performed`, `live_model`, `live_gpu` in `record_shipped_judge_turn()` (`afk-state.json`, `0o600`). |
| **M10** | `platodoom/afk/coordinator.py` | Turn Lifecycle & Telemetry | Exclude `is_vision_mismatch` from provider outage cooldowns in `_extract_provider_outage_metadata()`; propagate `vision_mode`, `pixel_inspection_performed`, `live_model`, `live_gpu` into `turn_result`, `record_shipped_judge_turn()` (fixing `total_rounds_run` key bug), Telegram ship notice, and QA results. |
| **T1** | `tests/test_fs026_part2_afk_factory_e2e.py` | Legacy Contract Alignment | Update superseded Group 6 lines `L1207–L1223` (which asserted old FS-026 AGY vision routing / dispatch-time `COLAB_VISION_MISMATCH`) to assert FS-044 `§5.1` zero-fallback text-only dispatch + transport-boundary `COLAB_VISION_MISMATCH`. |
| **T2** | `tests/test_fs044_part4_live_vision_text_only_gui.py` | Live Runtime Part 4 Verification | New end-to-end suite against a real loopback OpenAI-compatible HTTP server serving catalog-vision-capable `qwen4-obliteratus-35b` with live `vision: false` and `vision: true`. |

### 1.2 Explicitly Out of Scope — DO NOT EDIT
- **Parts 1–3 (already merged):** `curation/colab_server.py`, `scripts/provision_colab_serving.py`, `scripts/batch_cron_orchestrator.py`, `notebooks/`, `platodoom/rsi/fs_utils.py`, `platodoom/rsi/state.py`, `platodoom/afk/blackboard.py`, `platodoom/afk/appliance.py`, `platodoom/afk/outer_loop_hook.py`, `platodoom/afk/telegram.py`, `platodoom/afk/telegram_commands.py`, `platodoom/afk/cli.py`.
- **Parts 5–6 (deferred):** `platodoom/batch_queue.py`, `platodoom/batch_orchestrator.py`, `platodoom/films*.py`, `web/`, `server/`.
- **Read-Only Upstream Contracts (already compliant — zero edits required):**
  - `curation/api_client.py` (`probe_colab_qwen_endpoint`, `probe_colab_health`),
  - `scripts/omp_qwen_adapter.py` (already checks `live_model_record["vision"]` & `input_modalities`),
  - `platodoom/catalog.py` (static model-family catalog remains intact as fallback ONLY when no live endpoint metadata exists),
  - `platodoom/session.py` (already writes live `vision` & `input_modalities` into session files and `warm_vision_enabled` / `input_modalities` in memory),
  - `platodoom/afk/visual_evidence.py` & `platodoom/afk/evaluation_cascade.py` (Stage B pure-Python Playwright capture already collects full structured non-image telemetry and keeps PNGs on disk),
  - `platodoom/afk/config_schema.py` (keep strict LLM JSON verdict schema intact; deterministic metadata is appended post-validation),
  - Bundled `.md` prompt files under `platodoom/afk/prompts/` and stock `.sandcastle/*.md` (inject Text-Only Live-Evidence Mode overrides dynamically at runtime in `control_plane.py` & `satisfaction_judge.py`).

### 1.3 Binding Vocabulary Disambiguation (`vision_mode` Enum)
> **CRITICAL IMPLEMENTATION ALIGNMENT:** `refined-specification.md` (Stage 1 Governance, L23) mandates the exact canonical literal strings below. Do **NOT** use `"native_vision"` (which appeared as informal shorthand in `codebase-map.md`):
- `"text_only_live_evidence"` — GUI evaluation executed on a text-only Colab endpoint (`pixel_inspection_performed = False`, `0` images transmitted, judged from Stage A + Stage B structured live evidence).
- `"native_multimodal"` — GUI evaluation where captured screenshots / 3x2 keyframe strips are actually transmitted to a vision-capable model (live Colab `vision: true` with `"image"` in `input_modalities`, or AGY multimodal) (`pixel_inspection_performed = True`).
- `"not_applicable"` — Non-GUI (`interface_type != "gui"`) turn or zero image evidence captured (`pixel_inspection_performed = False`).

---

## 2. First-Principles Latency, Roundtrip & Wire-Safety Model (`§8` Row 7)

All budgets below are derived from physical localhost/tunnel HTTP roundtrip costs and strict zero-image-leak invariants:

| Resolution Path / Operation | Network Roundtrips | Wall-Clock Latency | Image Bytes Sent | AGY Fallback Calls |
| :--- | :---: | :---: | :---: | :---: |
| Pure `"agy"` configuration (`is_pure_agy_configuration() == True`) | `0` | `0.0 ms` (hard short-circuit) | N/A (AGY native) | `0` (primary provider) |
| Cached `EndpointContext` hit in `_SHARED_ENDPOINT_MANAGERS` (all roles after initial `acquire()`) | `0` | `< 0.1 ms` (in-memory dict scan) | `0` on `vision: false` | `0` |
| In-session `active_session` with populated `warm_vision_enabled` / `input_modalities` | `0` | `< 0.1 ms` | `0` on `vision: false` | `0` |
| Warm disk session summary (`collect_live_colab_status_summary`) with `vision_source == "live"` | `0` | `~1–3 ms` (local JSON read) | `0` on `vision: false` | `0` |
| Uncached live endpoint `/v1/models` probe (carries `"vision"` or `"input_modalities"`) | `1` | `~3 ms` loopback / `~150–400 ms` Colab tunnel (hard cap `1.5 s`) | `0` | `0` |
| Uncached live endpoint `/v1/models` omitting vision fields → bounded `/health` fallback | `<= 2` (`1` `/models` + `1` `/health`) | `<= 1.8 s` shared deadline (`<= 2.0 s` hard budget) | `0` | `0` |
| Direct low-level image dispatch (`run_colab_turn` / `_run_colab_via_http` / `run_omp_rsi_turn`) against live `vision: false` | `0` `/chat/completions` POSTs | `< 1 ms` after cached acquire | **`0` bytes** (fails before `_prepare_normalized_images`) | **`0`** (even under `fallback-agy`) |

**Key Structural Consequence (Zero Circular Imports):**
- `platodoom/afk/*` imports from `platodoom/rsi/*`, **never** the reverse.
- Placing the pure stdlib SSOT parser `extract_live_endpoint_vision()` in `platodoom/rsi/omp_runner.py` allows `platodoom/rsi/omp_runner.py`, `platodoom/afk/provider_status.py`, and `platodoom/afk/llm_runner.py` to share **one single implementation** with `0` circular imports and `0` duplicated parsing logic.

---

## 3. End-to-End System Architecture & Dataflow

```
Live Colab Server
  GET /v1/models -> {"id": "qwen4-obliteratus-35b", "vision": false|true, "input_modalities": ["text"]|["text","image"], "gpu_tier": "L4"}
  GET /health    -> {"vision": false|true, "input_modalities": [...], "gpu_tier": "L4"}  (probed ONLY if /v1/models omits vision & modalities)
        │
        ▼
[M1] platodoom/rsi/omp_runner.py  (SSOT Live Capability Parsing & EndpointContext Cache)
  • extract_live_endpoint_vision(live_model_record, health=..., session_meta=...)
      Precedence: (1) live /v1/models -> (2) live /health -> (3) live session warm_vision_enabled/vision/input_modalities -> (4) None
      NOTE: NEVER trusts client-requested `enable_vision` as server truth!
  • EndpointContext stores: vision_capable, input_modalities, health_metadata, truthful gpu_tier
  • run_omp_rsi_turn(): defense-in-depth ColabVisionMismatchError BEFORE HTTP/omp if (images or vision) and live_vision is False
        │
        ├──────────────────────────────────────────────────────────┐
        ▼                                                          ▼
[M2] platodoom/afk/provider_status.py                       [M3] platodoom/afk/llm_runner.py
  • is_model_vision_capable(..., live_model_record,          • resolve_live_colab_capabilities() [0 extra roundtrips when cached]
    health, live_metadata): live bool ALWAYS overrides       • resolve_role_dispatch_target():
    static platodoom.catalog!                                    - pure "agy" -> agy (0 ms, 0 Colab probes)
  • collect_live_colab_status_summary(): reads persisted         - hybrid explicit AGY role override -> agy (user-pinned)
    live vision/input_modalities -> truthful `vision=no`         - platodoom-colab OR hybrid Colab role:
    automatically propagated to Telegram `/status` & CLI!          * live_vision==False + requires_vision==True:
  • probe_warm_colab_recovery(): adds live vision/modalities         STAY ON platodoom-colab! (0 AGY calls, 0 MISMATCH halts)
                                                                     enable_vision=False, vision_mode="text_only_live_evidence",
                                                                     pixel_inspection_performed=False
                                                                   * live_vision==True + requires_vision==True:
                                                                     enable_vision=True, vision_mode="native_multimodal",
                                                                     pixel_inspection_performed=True
                                                             • run_structured_control_plane_turn() & run_agentic_stage_turn():
                                                                 - pass enable_vision=bool(dispatch["enable_vision"] and image_paths)
                                                                 - pass image_paths=() when dispatch["enable_vision"] is False
                                                                 - REMOVE `err.is_vision_mismatch` from `can_fallback`! (0 AGY fallback)
                                                             • run_colab_turn() & _run_colab_via_http():
                                                                 - defense-in-depth _assert_live_endpoint_supports_images() BEFORE
                                                                   _prepare_normalized_images / HTTP POST / run_omp_rsi_turn
        │                                                          │
        └──────────────────────────────┬───────────────────────────┘
                                       ▼
┌─────────────────────────────────────────────────────────────────────────────────────────────────┐
│                      GUI TURN LIFECYCLE ON TEXT-ONLY vs. NATIVE-VISION COLAB                    │
├─────────────────────────────────────────────────────────────────────────────────────────────────┤
│ 1. [M5] control_plane.py: run_orchestrator_stage() & run_orchestrator_recovery_stage()          │
│    • If Colab target & live_vision is False:                                                    │
│      - Strip {"visual-implementer", "visual-tester"} from ALLOWED_ROLES prompt + JSON schema    │
│      - Append concise Text-Only Colab roster guidance                                           │
│      - Defensively sanitize returned run_config if needed                                       │
│                                                                                                 │
│ 2. [M4] sandcastle_engine.py: run_configured_pipeline() -> adapt_run_config_for_live_vision()   │
│    • Defense-in-depth: even if a RunConfig was produced pre-acquire or passed directly:         │
│      - On live text-only Colab: drop visual-implementer (substitute architecture-implementer    │
│        if Stage 3 becomes empty) & drop visual-tester (substitute e2e-validator if Stage 4      │
│        lacks e2e-validator), honoring max_agents_cap and preserving ownership notes             │
│    • _execute_stage_roles(): requires_vision = (role in _VISION_ROLES and gui and live_vision)  │
│                                                                                                 │
│ 3. [RO] evaluation_cascade.py + visual_evidence.py (Stage A + Stage B — UNCHANGED!)             │
│    • Pure Python Playwright runs live desktop (1280x720) & mobile (390x844):                    │
│      - Saves screenshots on disk for human review (desktop-before/after, mobile-before/after)   │
│      - Writes structured JSON: stage-b.json, console-network-telemetry.json,                    │
│        blank-frozen-report.json (ffmpeg), desktop-aria-snapshot.json, mobile-aria-snapshot.json │
│      - Records holdout_execution_results, interactive_controls, mobile_overflow_px,             │
│        broken_images                                                                            │
│                                                                                                 │
│ 4. [M6] satisfaction_judge.py: run_stage_c_satisfaction_judge()                                 │
│    & [M5] control_plane.py: run_exploratory_qa_turn()                                           │
│    • Path A (GUI + Colab + effective_vision==False):                                            │
│      - requires_vision=False, image_paths=[] (0 image bytes sent, 0 AGY calls)                  │
│      - Filter .png/.jpg/.jpeg/.webp/.gif/.webm out of EVIDENCE_FILES_LIST in prompt             │
│      - Append explicit Text-Only Live-Evidence Mode evaluation instructions                     │
│      - Attach vision_mode="text_only_live_evidence", pixel_inspection_performed=False,          │
│        live_model, live_gpu deterministically to judge-verdict.json                             │
│    • Path B (GUI + effective_vision==True + images present):                                    │
│      - requires_vision=True, image_paths=collected_images (full screenshots + 3x2 strips!)      │
│      - Attach vision_mode="native_multimodal", pixel_inspection_performed=True,                 │
│        live_model, live_gpu to judge-verdict.json                                               │
│    • Path C (CLI or 0 images):                                                                  │
│      - vision_mode="not_applicable", pixel_inspection_performed=False                           │
│                                                                                                 │
│ 5. [M7] polish_loop.py -> [M8] git_stacking.py -> [M9] state.py -> [M10] coordinator.py         │
│    • build_satisfaction_summary(): copies vision_mode, pixel_inspection_performed,              │
│      live_model, live_gpu from winning judge_verdict                                            │
│    • _build_pr_body(): adds `### Visual Verification Mode` with explicit non-pixel disclosure   │
│    • stack_verified_turn_and_update_pr(): returns `pr_body` unconditionally (remote & local)    │
│    • record_shipped_judge_turn(): persists vision_mode, pixel_inspection_performed,             │
│      live_model, live_gpu into ~/.platodoom/afk/state/afk-state.json (0o600)                    │
│    • coordinator.py: propagates fields to turn_result, fixes total_rounds_run key bug,          │
│      appends text-only disclosure to Telegram ship notice, excludes is_vision_mismatch from     │
│      provider outage cooldowns                                                                  │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 4. Discrete Modules, Exact Function Specifications & Data Contracts

### M1: `platodoom/rsi/omp_runner.py`

#### 4.1.1 New Exception: `ColabVisionMismatchError(RuntimeError)`
- **Purpose:** Typed fail-fast error raised at the low-level `omp_runner` boundary if a direct caller attempts to transmit `images` or `vision=True` against an `EndpointContext` whose live server reports `vision: false`.
- **Attributes:**
  - `code: str = "COLAB_VISION_MISMATCH"`
  - `requested_model: str`
  - `endpoint_url: str`
  - `input_modalities: List[str]`

#### 4.1.2 Pure SSOT Helper: `extract_live_endpoint_vision(...)`
```python
def extract_live_endpoint_vision(
    live_model_record: Optional[Mapping[str, Any]] = None,
    *,
    health: Optional[Mapping[str, Any]] = None,
    session_meta: Optional[Any] = None,
) -> Tuple[Optional[bool], Optional[List[str]]]:
```
- **Inputs:**
  - `live_model_record`: single model dict from `/v1/models` `data[i]` (or `None`).
  - `health`: JSON dict from `/health` (or `None`).
  - `session_meta`: persisted session dict OR live `PlatodoomSession` instance (or `None`).
- **Deterministic Precedence & Normalization Rules:**
  1. Helper `_normalize_input_modalities(raw: Any) -> Optional[List[str]]`: if `raw` is a `list`/`tuple` containing at least one non-empty string, return deduplicated lowercase list (e.g. `["text"]` or `["text", "image"]`); else `None`.
  2. Helper `_parse_record(rec: Mapping[str, Any], *, vision_keys: Sequence[str] = ("vision",)) -> Tuple[Optional[bool], Optional[List[str]]]`:
     - Extract `mods = _normalize_input_modalities(rec.get("input_modalities") or rec.get("input"))`.
     - Check each `vk` in `vision_keys`: if `isinstance(rec.get(vk), bool)`:
       - If `rec[vk] is False`: return `(False, mods or ["text"])`.
       - If `rec[vk] is True`:
         - If `mods is not None` and `"image"` not in `mods`: return `(False, mods)` (strictly fail-safe when `input_modalities` excludes `"image"`).
         - Else: return `(True, mods or ["text", "image"])`.
     - If `mods is not None`: return `("image" in mods, mods)`.
     - If `str(rec.get("modality") or "").strip().lower() in ("multimodal", "vision", "vlm")`: return `(True, ["text", "image"])`.
     - Return `(None, None)`.
  3. Evaluate in strict priority order:
     - **Step 1:** If `isinstance(live_model_record, Mapping)`: run `_parse_record(live_model_record, vision_keys=("vision",))`. If `vis is not None`: return `(vis, mods)`.
     - **Step 2:** If `isinstance(health, Mapping)`: run `_parse_record(health, vision_keys=("vision",))`. If `vis is not None`: return `(vis, mods)`.
     - **Step 3:** If `session_meta is not None`:
       - If `isinstance(session_meta, Mapping)`:
         - First inspect nested `session_meta.get("live_model_record")` and `session_meta.get("health")` if mappings.
         - Next run `_parse_record(session_meta, vision_keys=("vision", "warm_vision_enabled"))`. **NEVER inspect `enable_vision`** (which is a client request flag, not live server capability!).
         - If `vis is not None`: return `(vis, mods)`.
       - Else (object such as `PlatodoomSession`):
         - Build a lightweight dict reading ONLY `getattr(session_meta, k, None)` for `k in ("warm_vision_enabled", "vision", "input_modalities", "live_model_record", "health")` — **NEVER `enable_vision`**.
         - Apply the same mapping check above.
     - **Step 4:** Return `(None, None)` when zero authoritative live metadata exists.

#### 4.1.3 Dataclass Extension: `EndpointContext` (`L195`)
- **Backward Compatibility Mandate:** Existing tests construct `EndpointContext(...)` directly. All new fields **MUST** be appended at the end with defaults:
  ```python
  @dataclass
  class EndpointContext:
      endpoint_url: str
      api_key: str
      model_id: str
      served_model_id: str
      gpu_tier: str
      context_window: int
      live_model_record: Optional[Dict[str, Any]]
      session: Any
      reused_warm: bool
      lease_acquired: bool
      agent_dir: Optional[Path] = None
      borrowed_external_session: bool = False
      borrower_lease_slug: Optional[str] = None
      vision_capable: Optional[bool] = None
      input_modalities: Optional[List[str]] = None
      health_metadata: Optional[Dict[str, Any]] = None
  ```
- **Methods on `EndpointContext`:**
  - `resolve_live_vision_capable(self) -> Optional[bool]`:
    - If `isinstance(self.vision_capable, bool)`: return `self.vision_capable`.
    - Else compute `vis, _ = extract_live_endpoint_vision(self.live_model_record, health=self.health_metadata, session_meta=self.session)` and return `vis`.
  - `resolve_live_input_modalities(self) -> Optional[List[str]]`:
    - If `isinstance(self.input_modalities, list)` and `self.input_modalities`: return `list(self.input_modalities)`.
    - Else compute `_, mods = extract_live_endpoint_vision(self.live_model_record, health=self.health_metadata, session_meta=self.session)` and return `mods`.

#### 4.1.4 Live Hydration Helper in `ColabEndpointManager`: `_hydrate_live_vision_and_gpu(...)`
- **Invoked by:** `_acquire_borrowed_external_locked()` (`L480`) AND `acquire()` Path 3 (`L855`).
- **Behavior:**
  1. Accepts `(norm_url, api_key, live_model_record, probe, raw_gpu_tier, session_meta=None)`.
  2. Extracts `health_meta = dict(probe["health"]) if isinstance(probe.get("health"), Mapping) else None`.
  3. Calls `vis, mods = extract_live_endpoint_vision(live_model_record, health=health_meta, session_meta=session_meta)`.
  4. **Zero-extra-roundtrip optimization:** If `vis is None` and `health_meta is None`: perform at most **1** bounded `probe_colab_health(norm_url, api_key=..., bearer_token=..., timeout_sec=1.5)` call (swallowing non-fatal health-route 404/network exceptions cleanly), store `health_meta` if `ok`, and re-run `extract_live_endpoint_vision(live_model_record, health=health_meta, session_meta=session_meta)`.
  5. **Truthful `gpu_tier` upgrade:** If `raw_gpu_tier` is empty or in `("auto", "unknown")`: inspect `live_model_record.get("gpu_tier")`, `probe.get("gpu_tier")`, `(health_meta or {}).get("gpu_tier")` / `"gpu_type"` / `"gpu"` and use the first concrete non-`"auto"`/`"unknown"` value.
  6. Returns `(vis, mods, health_meta, resolved_gpu_tier)` and stores them on `EndpointContext`.
  7. In `_acquire_borrowed_external_locked`, also pass `session_meta=source_session or self.attached_endpoint` (and from Path 3 warm borrow, pass `warm_meta=warm_cand` via optional `session_meta` kwarg) so warm registry metadata is preserved without extra probes.

#### 4.1.5 Defense-in-Depth Guard in `run_omp_rsi_turn()` (`L977`)
- Immediately after `cancel_event` check and **strictly BEFORE** `use_http_fallback` or `run_omp_turn(...)`:
  ```python
  if (bool(images) or bool(vision)) and endpoint.resolve_live_vision_capable() is False:
      raise ColabVisionMismatchError(
          f"Live Colab endpoint {endpoint.endpoint_url} serving '{endpoint.served_model_id or endpoint.model_id}' "
          f"reports vision=false (input_modalities={endpoint.resolve_live_input_modalities() or ['text']}); "
          "refusing to transmit image/vision payload (0 image bytes sent).",
          requested_model=endpoint.served_model_id or endpoint.model_id,
          endpoint_url=endpoint.endpoint_url,
          input_modalities=endpoint.resolve_live_input_modalities() or ["text"],
      )
  ```
- **Invariant:** Works identically whether `PLATODOOM_AFK_COLAB_TRANSPORT` is `"omp"` or `"http"`.

---

### M2: `platodoom/afk/provider_status.py`

#### 4.2.1 `is_model_vision_capable(...)` (`L156`)
```python
def is_model_vision_capable(
    model_alias: str,
    *,
    config: Optional[Dict[str, Any]] = None,
    live_model_record: Optional[Mapping[str, Any]] = None,
    health: Optional[Mapping[str, Any]] = None,
    live_metadata: Optional[Any] = None,
) -> bool:
```
- **Contract:**
  1. If any of `live_model_record`, `health`, or `live_metadata` is supplied, call `live_vis, _ = extract_live_endpoint_vision(live_model_record, health=health, session_meta=live_metadata)` (imported from `platodoom.rsi.omp_runner`).
  2. If `isinstance(live_vis, bool)`: return `live_vis` **immediately** — strictly overriding `platodoom.catalog.is_vision_capable_model`.
  3. Only when `live_vis is None`: fall back to existing static catalog check (`extract_platodoom_alias(model_alias)` → `False` for empty/`"active"`, else `bool(is_vision_capable_model(cleaned, config=config))`).
- **Backwards Compatibility:** Existing single-arg callers `is_model_vision_capable(alias)` behave identically.

#### 4.2.2 `collect_live_colab_status_summary(...)` (`L252`)
- Preserve pure-`"agy"` short-circuit (`L263` → returns `None`, `0 ms`, `0` swarm/lease calls).
- When building each alive session `item` (`L364–L374`):
  - Call `live_vis, live_mods = extract_live_endpoint_vision(sess.get("live_model_record") if isinstance(sess.get("live_model_record"), Mapping) else None, health=sess.get("health") if isinstance(sess.get("health"), Mapping) else None, session_meta=sess)`.
  - Compute:
    - `eff_vision = live_vis if isinstance(live_vis, bool) else (is_model_vision_capable(model_alias) if model_alias else False)`
    - `eff_mods = live_mods if live_mods is not None else (["text", "image"] if eff_vision else ["text"])`
    - `vision_source = "live" if isinstance(live_vis, bool) else "catalog"`
  - Include on `item`:
    - `"vision_capable": eff_vision` (preserves exact key read by `telegram_commands.py:381`, `cli.py`, `coordinator.py`, `human_questions.py` — Telegram `/status` now truthfully reports `vision=no` with zero Part-3 edits!)
    - `"input_modalities": eff_mods`
    - `"vision_source": vision_source`
    - `"endpoint_url": endpoint_url or None` (additive convenience for zero-probe capability resolution)

#### 4.2.3 `probe_warm_colab_recovery(...)` (`L421`)
- In all three success returns (`active_session`, `configured_endpoint`, `warm_registry`), add additive keys without breaking any existing key:
  - Extract `(live_vis, live_mods)` from the probe's matched `model_details` record + `probe.get("health")` + candidate/session metadata.
  - Include `"vision": live_vis`, `"input_modalities": live_mods`, `"live_model_record": matched_record`.
- In failure/pure-AGY returns, include `"vision": None`, `"input_modalities": None`.

---

### M3: `platodoom/afk/llm_runner.py`

#### 4.3.1 Authoritative Cached Capability Resolver: `resolve_live_colab_capabilities(...)`
```python
def resolve_live_colab_capabilities(
    *,
    settings: Optional[Mapping[str, Any]],
    repo: Optional[Mapping[str, Any]] = None,
    active_session: Any = None,
    model_alias: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
    allow_network_probe: bool = True,
) -> Dict[str, Any]:
```
- **Output Schema (strictly typed dict):**
  ```python
  {
      "has_live_endpoint": bool,
      "endpoint_url": Optional[str],
      "live_model": Optional[str],
      "live_gpu": Optional[str],
      "live_vision_capable": Optional[bool],     # Authoritative live bool, or None if no live server metadata
      "effective_vision_capable": bool,          # Live bool if known, else catalog fallback (False for unresolved 'active')
      "input_modalities": List[str],             # e.g. ["text"] or ["text", "image"]
      "live_model_record": Optional[Dict[str, Any]],
      "source": str,  # "pure_agy" | "cached_endpoint" | "active_session" | "live_models" | "live_health" | "warm_registry" | "catalog"
  }
  ```
- **Exact Priority Cascade (Strictly Bounded `<= 2.0 s`, `0` Extra Roundtrips When Cached):**
  1. **Pure `"agy"` Short-Circuit (`0 ms`, `0` calls):** If `resolve_effective_provider_config(settings, repo)["provider_mode"] == "agy"`: return `has_live_endpoint=False, live_vision_capable=None, effective_vision_capable=True, input_modalities=["text", "image"], source="pure_agy"`.
  2. **Priority 1 — Cached `EndpointContext` in `_SHARED_ENDPOINT_MANAGERS` (`0` roundtrips, `< 0.1 ms`):**
     - Compute `eff_env`, `env_home = str(resolve_afk_paths(env=eff_env).afk_home)`, `endpoint_override` (from `settings.providers.colab_endpoint_url` or `PLATODOOM_AFK_COLAB_ENDPOINT_URL`), `sess_id = str(id(active_session)) if active_session is not None else ""`, `target_alias = extract_platodoom_alias(model_alias or eff["platodoom_model"])`.
     - Under `_SHARED_MGR_LOCK`, scan `_SHARED_ENDPOINT_MANAGERS.items()` where `key_ep_sess == f"{endpoint_override}|{sess_id}"` AND `key_env_home == env_home` (intentionally **ignoring `bool(enable_vision)`** so a cached text-only endpoint acquired by `orchestrator` is reused in `0 ms` by `sandcastle_engine`, `satisfaction_judge`, and `exploratory_qa`!).
     - Match when `mgr.current_endpoint is not None` AND (`target_alias.lower() in ("", "active", "selected")` OR `key_alias == target_alias.lower()` OR `(ep.served_model_id or "").lower() == target_alias.lower()`).
     - Extract `live_vis = ep.resolve_live_vision_capable()`, `live_mods = ep.resolve_live_input_modalities()`.
     - If `isinstance(live_vis, bool)`: return immediately with `has_live_endpoint=True`, `live_vision_capable=live_vis`, `effective_vision_capable=live_vis`, `live_model=ep.served_model_id or ep.model_id`, `live_gpu=_clean_gpu(ep.gpu_tier)`, `source="cached_endpoint"`.
  3. **Priority 2 — In-Memory `active_session` (`0` roundtrips when populated; `<= 1.5 s` bounded probe otherwise):**
     - Check `extract_live_endpoint_vision(session_meta=active_session)`.
     - If `isinstance(live_vis, bool)`: return immediately (`source="active_session"`, `0` HTTP calls).
     - Else if `active_session` has `endpoint_url` and `allow_network_probe`: execute one bounded live probe (`_probe_endpoint_live_capabilities(sess_url, bearer, target_alias, deadline)`).
  4. **Priority 3 — Explicit `colab_endpoint_url` / `PLATODOOM_AFK_COLAB_ENDPOINT_URL` (`<= 1.8 s` total deadline):**
     - If configured and `allow_network_probe`: execute `_probe_endpoint_live_capabilities(endpoint_override, bearer, target_alias, deadline)`:
       - Calls `probe_colab_qwen_endpoint(norm_url, ..., timeout_sec=min(1.5, remaining), verify_inference=False, fetch_health=False)`.
       - Selects the matching model record in `probe["model_details"]` (matching `target_alias` or first served model).
       - Calls `extract_live_endpoint_vision(rec, health=probe.get("health"))`.
       - **ONLY** if `live_vis is None` and `remaining >= 0.2`: calls `probe_colab_health(norm_url, ..., timeout_sec=min(0.6, remaining))` once (`source="live_health"`).
       - If `/v1/models` succeeded, return `has_live_endpoint=True` with live fields (`source="live_models"` or `"live_health"`).
  5. **Priority 4 — Local Warm Registry (`collect_live_colab_status_summary`, `0` network calls if disk has `vision_source == "live"`):**
     - Call `collect_live_colab_status_summary(settings, [repo] if repo else (), env=eff_env)`.
     - Select matching alive session (matching `target_alias` or first alive session when `"active"`).
     - If `sess.get("vision_source") == "live"`: return immediately (`0` network calls, `source="warm_registry"`).
     - Else if `sess.get("endpoint_url")` and `allow_network_probe`: run bounded `_probe_endpoint_live_capabilities(...)` within remaining budget.
  6. **Priority 5 — Catalog Fallback (ONLY when NO live endpoint exists):**
     - `cat_vis = is_model_vision_capable(target_alias)` (returns `False` for `"active"`).
     - Return `has_live_endpoint=False, live_vision_capable=None, effective_vision_capable=cat_vis, input_modalities=(["text", "image"] if cat_vis else ["text"]), source="catalog"`.

- Keep `_probe_live_model_for_active(...)` as a thin backwards-compatible wrapper returning `resolve_live_colab_capabilities(...)["live_model"]`.

#### 4.3.2 `resolve_role_dispatch_target(...)` (`L311–L421`)
- **Contract Changes (FS-044 `§5.1 #1–#2`):**
  1. Pure `"agy"` short-circuit (`L352–L361`): unchanged (`0 ms`, `0` Colab probes), returns additive keys:
     - `"live_vision_capable": True`, `"vision_mode": ("native_multimodal" if requires_vision else "not_applicable")`, `"pixel_inspection_performed": bool(requires_vision)`, `"live_model": agy_fallback_model`, `"live_gpu": None`.
  2. `hybrid` explicit user AGY override (`L364–L374`, when `role_override` is explicitly set in `settings.providers.control_plane_models` to a `VALID_AGY_MODELS` entry without `platodoom:` prefix): unchanged (explicit user config, NOT a fallback!), returns same additive metadata keys.
  3. All roles resolving to `platodoom-colab` (in **BOTH** `platodoom-colab` AND `hybrid` modes):
     - Always resolve `cap = resolve_live_colab_capabilities(settings=settings, repo=repo, active_session=active_session, model_alias=chosen_colab_model, env=env)` when `requires_vision` is True (and cheaply with `allow_network_probe=False` when `requires_vision` is False to capture cached `live_model`/`live_gpu`/`live_vision_capable` at `0 ms`).
     - Let `vision_ok = bool(cap["effective_vision_capable"])`.
     - **ZERO-FALLBACK INVARIANT (`§5.1 #2`, `[P-06]`):**
       - When `requires_vision` is True and `not vision_ok`:
         - **NEVER** return `provider="agy"` (neither in `hybrid` nor under `failover_policy == "fallback-agy"`!).
         - **NEVER** raise `PlatodoomRunnerError(code="COLAB_VISION_MISMATCH")`!
         - Return:
           ```python
           {
               "provider": "platodoom-colab",
               "model": chosen_colab_model,
               "target_id": f"platodoom:{chosen_colab_model}" if chosen_colab_model != "active" else "active",
               "enable_vision": False,
               "live_vision_capable": False,
               "vision_mode": "text_only_live_evidence",
               "pixel_inspection_performed": False,
               "live_model": cap.get("live_model") or (None if chosen_colab_model == "active" else chosen_colab_model),
               "live_gpu": cap.get("live_gpu"),
               "input_modalities": list(cap.get("input_modalities") or ["text"]),
               "vision_source": cap.get("source"),
               "routed_from": None,
               "route_reason": "text_only_live_evidence",
               "effective_provider": eff,
           }
           ```
       - When `requires_vision` is True and `vision_ok`:
         - Return `provider="platodoom-colab"`, `enable_vision=True`, `live_vision_capable=True`, `vision_mode="native_multimodal"`, `pixel_inspection_performed=True`, `live_model`, `live_gpu`, `routed_from=None`, `route_reason=None`.
       - When `requires_vision` is False:
         - Return `provider="platodoom-colab"`, `enable_vision=False`, `live_vision_capable=cap.get("live_vision_capable")`, `vision_mode="not_applicable"`, `pixel_inspection_performed=False`, `live_model`, `live_gpu`, `routed_from=None`, `route_reason=None`.

#### 4.3.3 Defense-in-Depth Image Dispatch Guard: `_assert_live_endpoint_supports_images(...)`
- **Helper Signature:**
  ```python
  def _assert_live_endpoint_supports_images(
      endpoint: EndpointContext,
      *,
      session_slug: Optional[str] = None,
      session_dir: Optional[Path | str] = None,
  ) -> None:
  ```
- **Logic:**
  - `live_vis = endpoint.resolve_live_vision_capable()`
  - `live_model = endpoint.served_model_id or endpoint.model_id`
  - If `live_vis is False` (authoritative live server reports text-only — even if `platodoom.catalog` says vision-capable!):
    - Raise `PlatodoomRunnerError(..., code="COLAB_VISION_MISMATCH", is_vision_mismatch=True, requested_model=live_model, served_models=[live_model], session_slug=session_slug, session_dir=str(session_dir) if session_dir else None)`.
  - Else if `live_vis is None` (no live metadata at all) and `not is_model_vision_capable(live_model)` and `not is_model_vision_capable(endpoint.model_id)`:
    - Raise the same `PlatodoomRunnerError(code="COLAB_VISION_MISMATCH", is_vision_mismatch=True, ...)`.
- **Enforcement Call Sites (BOTH before any disk read/encoding/HTTP POST):**
  1. `run_colab_turn()` (`L1117`): when `enable_vision and image_paths` (and also catch `ColabVisionMismatchError` from `run_omp_rsi_turn()` and re-raise as `PlatodoomRunnerError(code="COLAB_VISION_MISMATCH", is_vision_mismatch=True)`).
  2. `_run_colab_via_http()` (`L843`): right at function entry, `if enable_vision and image_paths: _assert_live_endpoint_supports_images(endpoint, session_slug=session_slug, session_dir=session_dir)` — strictly BEFORE `_prepare_normalized_images(image_paths)`.
- **Additional Return Metadata:** Both `_run_colab_via_http()` and `run_colab_turn()` include additive keys:
  - `"live_model": endpoint.served_model_id or endpoint.model_id`
  - `"live_gpu": _clean_gpu_tier(endpoint.gpu_tier)`
  - `"live_vision_capable": endpoint.resolve_live_vision_capable()`

#### 4.3.4 `run_structured_control_plane_turn()` (`L1354`) & `run_agentic_stage_turn()` (`L1541`)
1. **Honor Downgraded `dispatch["enable_vision"]`:**
   - In `run_structured_control_plane_turn._invoke`:
     ```python
     eff_enable_vision = bool(dispatch.get("enable_vision") and image_paths)
     eff_image_paths = image_paths if (eff_enable_vision and resume_id is None) else ()
     ```
     Pass `enable_vision=eff_enable_vision` and `image_paths=eff_image_paths` to `run_colab_turn()`.
   - In `run_agentic_stage_turn._run_provider`:
     Pass `enable_vision=bool(dispatch.get("enable_vision"))` to `run_colab_turn()`.
2. **Strictly Zero AGY Fallback on Vision Mismatch (`L1477` & `L1661`):**
   - Change `can_fallback` in **BOTH** functions from:
     ```python
     and (err.is_colab_unavailable or err.is_quota_exhausted or err.is_vision_mismatch)
     ```
     to:
     ```python
     and not err.is_vision_mismatch
     and (err.is_colab_unavailable or err.is_quota_exhausted)
     ```
   - Guarantees strictly `0` AGY/external fallback calls even when `failover_policy == "fallback-agy"`!
3. **Propagate Live Telemetry Metadata in Return Dicts:**
   - Both functions include additive keys:
     - `"vision_mode": dispatch.get("vision_mode")`
     - `"pixel_inspection_performed": bool(dispatch.get("pixel_inspection_performed"))`
     - `"live_model": first.get("live_model") or dispatch.get("live_model") or model_used`
     - `"live_gpu": first.get("live_gpu") or dispatch.get("live_gpu")`
     - `"live_vision_capable": first.get("live_vision_capable") if first.get("live_vision_capable") is not None else dispatch.get("live_vision_capable")`

---

### M4: `platodoom/afk/sandcastle_engine.py`

#### 4.4.1 Role Adaptation Helper: `adapt_run_config_for_live_vision(...)`
```python
def adapt_run_config_for_live_vision(
    validated_config: Mapping[str, Any],
    *,
    settings: Mapping[str, Any],
    repo: Mapping[str, Any],
    max_agents_cap: int = AFK_MAX_AGENTS_LIMIT,
    active_session: Any = None,
    env: Optional[Mapping[str, str]] = None,
    logger: Any = None,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
```
- **Inputs:** Already schema-validated `OrchestratorRunConfig` + provider settings/repo/session.
- **Outputs:** `(adapted_config, vision_context)` where `vision_context = {"live_vision_capable": Optional[bool], "effective_vision_capable": bool, "adapted_vision_roles": List[str], "substituted_roles": Dict[str, str], "vision_source": str}`.
- **Exact Deterministic Algorithm:**
  1. Resolve `eff = resolve_effective_provider_config(settings, repo)`.
  2. If `eff["provider_mode"] == "agy"`: return `(dict(validated_config), {"live_vision_capable": True, "effective_vision_capable": True, "adapted_vision_roles": [], "substituted_roles": {}, "vision_source": "pure_agy"})` (`0 ms`, `0` probes).
  3. Call `cap = resolve_live_colab_capabilities(settings=settings, repo=repo, active_session=active_session, env=env)`.
  4. If `cap["effective_vision_capable"]` is `True`: return `(dict(validated_config), {"live_vision_capable": cap["live_vision_capable"], "effective_vision_capable": True, "adapted_vision_roles": [], "substituted_roles": {}, "vision_source": cap["source"]})`.
  5. Otherwise (live Colab endpoint is text-only):
     - Clone `enabled = list(validated_config["enabled_agents"])`, `stage_models = dict(validated_config["stage_models"])`, `stage_mcps = {k: list(v) for k, v in (validated_config.get("stage_mcp_allowlist") or {}).items()}`, `notes = dict(validated_config.get("disjoint_file_ownership_notes") or {})`.
     - Helper `_targets_explicit_agy(role_name)`: in `hybrid` mode ONLY, if `stage_models.get(role_name)` is in `VALID_AGY_MODELS` (explicit AGY model assigned by user/hybrid config), check whether `settings.providers.control_plane_models` or non-Colab model applies; **HOWEVER**, per FS-044 `§5.1 #2` (`0` AGY calls on text-only Colab across both `platodoom-colab` and `hybrid`), any vision role targeting Colab (`active`, `platodoom:*`, or default Colab model) — and in fact ALL `_VISION_ROLES` when `live_vision_capable is False` on Colab/hybrid unless explicitly pure-AGY — is stripped!
     - Let `removed_roles: List[str] = []`, `substituted: Dict[str, str] = {}`.
     - **Handle `"visual-implementer"`:**
       - If `"visual-implementer"` in `enabled`:
         - Record `vi_model = stage_models.pop("visual-implementer", None)`, `stage_mcps.pop("visual-implementer", None)`, `vi_note = notes.pop("visual-implementer", "")`.
         - Remove `"visual-implementer"` from `enabled`; append `"visual-implementer"` to `removed_roles`.
         - Check if any remaining role in `enabled` is in `AFK_STAGE_ROLES[3]`.
         - If NO Stage 3 role remains and `len(enabled) < max_agents_cap`:
           - Insert `"architecture-implementer"` into `enabled`.
           - Set `stage_models["architecture-implementer"] = vi_model or default_stage_model`.
           - Set `stage_mcps["architecture-implementer"] = []` (coding implementer does not inherit visual/browser MCPs).
           - If `vi_note`: set `notes["architecture-implementer"] = vi_note`.
           - Record `substituted["visual-implementer"] = "architecture-implementer"`.
         - Else if `"architecture-implementer"` already in `enabled` and `vi_note`:
           - Append `vi_note` onto `notes["architecture-implementer"]` so zero scope is dropped.
     - **Handle `"visual-tester"`:**
       - If `"visual-tester"` in `enabled`:
         - Record `vt_model = stage_models.pop("visual-tester", None)`, `vt_mcps = stage_mcps.pop("visual-tester", [])`, `vt_note = notes.pop("visual-tester", "")`.
         - Remove `"visual-tester"` from `enabled`; append `"visual-tester"` to `removed_roles`.
         - If `"e2e-validator"` not in `enabled`:
           - Insert `"e2e-validator"` into `enabled` (always fits because removing `"visual-tester"` freed 1 slot, guaranteeing `len(enabled) <= max_agents_cap` even when `max_agents_cap == 1`!).
           - Set `stage_models["e2e-validator"] = vt_model or default_stage_model`.
           - Set `stage_mcps["e2e-validator"] = list(vt_mcps)[:2]`.
           - If `vt_note`: set `notes["e2e-validator"] = vt_note`.
           - Record `substituted["visual-tester"] = "e2e-validator"`.
         - Else if `vt_note`:
           - Append `vt_note` onto `notes["e2e-validator"]`.
     - Re-build `adapted_config` preserving all keys (`seed_path`, `enabled_agents`, `stage_models`, `stage_mcp_allowlist`, `disjoint_file_ownership_notes`, `max_pipeline_iterations`, `verification_profile`, `rationale`).
     - Log a concise info message if `removed_roles` is non-empty and `logger` is provided.
     - Return `(adapted_config, vision_context)`.

#### 4.4.2 Integration in `run_configured_pipeline()` (`L569`) & `_execute_stage_roles()` (`L395`)
- In `run_configured_pipeline()`:
  1. Immediately after `validated = validate_run_config(...)`, call:
     ```python
     validated, vision_ctx = adapt_run_config_for_live_vision(
         validated,
         settings=settings,
         repo=repo,
         max_agents_cap=max_agents_cap,
         active_session=active_session,
         env=env,
         logger=logger,
     )
     ```
  2. Build `stage_buckets` from the **adapted** `validated["enabled_agents"]`.
  3. Pass `live_vision_capable=bool(vision_ctx["effective_vision_capable"])` into `_execute_stage_roles()`.
  4. In `_execute_stage_roles()` (`L455`):
     ```python
     requires_vision = bool(
         role in _VISION_ROLES
         and run_config.get("verification_profile") == "gui"
         and live_vision_capable
     )
     ```
     (Default kwarg `live_vision_capable: bool = True` preserves backwards compatibility for any direct caller.)
  5. Include additive return keys in `run_configured_pipeline()` result:
     - `"live_vision_capable": vision_ctx["live_vision_capable"]`
     - `"effective_vision_capable": vision_ctx["effective_vision_capable"]`
     - `"adapted_vision_roles": vision_ctx["adapted_vision_roles"]`
     - `"substituted_vision_roles": vision_ctx["substituted_roles"]`

---

### M5: `platodoom/afk/control_plane.py`

#### 4.5.1 Shared Helper: `_resolve_orchestrator_allowed_roles(...)`
```python
def _resolve_orchestrator_allowed_roles(
    *,
    settings: Mapping[str, Any],
    repo: Mapping[str, Any],
    active_session: Any = None,
    env: Optional[Mapping[str, str]] = None,
) -> Tuple[Tuple[str, ...], Optional[str], Dict[str, Any]]:
```
- Checks `eff = resolve_effective_provider_config(settings, repo)`.
- If `eff["provider_mode"] == "agy"`: returns `(AFK_ALLOWED_ROLES, None, {"effective_vision_capable": True, "source": "pure_agy"})` (`0 ms`).
- Calls `cap = resolve_live_colab_capabilities(settings=settings, repo=repo, active_session=active_session, env=env)`.
- If `not cap["effective_vision_capable"]`:
  - `filtered = tuple(r for r in AFK_ALLOWED_ROLES if r not in ("visual-implementer", "visual-tester"))`
  - Returns `(filtered, text_only_note, cap)` where `text_only_note` explicitly states:
    > `## Live Colab Vision Constraint (Text-Only Mode)`  
    > The active live Colab endpoint (`<live_model>`, `vision: false`, `input_modalities: ["text"]`) is strictly text-only. `visual-implementer` and `visual-tester` have been excluded from `ALLOWED_ROLES`. Select coding implementers (e.g., `architecture-implementer`) paired with text-compatible `e2e-validator` for Stage 4 Playwright E2E verification. Never request cross-provider fallbacks.
- Else: returns `(AFK_ALLOWED_ROLES, None, cap)`.

#### 4.5.2 `run_orchestrator_stage()` (`L560`) & `run_orchestrator_recovery_stage()` (`L657`)
- Call `eff_allowed_roles, vision_note, cap = _resolve_orchestrator_allowed_roles(...)`.
- Pass `eff_allowed_roles` into:
  1. `ALLOWED_ROLES` prompt placeholder,
  2. `build_orchestrator_json_schema(allowed_roles=eff_allowed_roles, ...)` / `build_orchestrator_recovery_json_schema(allowed_roles=eff_allowed_roles, ...)`,
  3. Append `vision_note` to `prompt` when present.
- Defensively sanitize the validated `run_config` (or `decision["run_config"]` on `"retry"`) via `adapt_run_config_for_live_vision(...)` if `not cap["effective_vision_capable"]` so `visual-implementer` / `visual-tester` can never leak out even if a model or repair turn ignores schema enums.

#### 4.5.3 `run_exploratory_qa_turn()` (`L757`)
- Keep `capture_playwright_evidence(...)` running **unchanged** for `iface == "gui"` (captures screenshots on disk + writes `console-network-telemetry.json`, `blank-frozen-report.json`, `desktop-aria-snapshot.json`, `mobile-aria-snapshot.json`, `interactive_controls`, `mobile_overflow_px`, `broken_images`).
- Before calling `run_structured_control_plane_turn(...)`:
  1. Inspect dispatch vision plan via `resolve_role_dispatch_target(role="exploratory-qa", settings=settings, repo=repo, default_agy_model="gemini-4-neon-high", requires_vision=(iface == "gui" and len(image_paths) > 0), cancel_event=cancel_event, env=env, active_session=active_session)`.
  2. Determine exact mode:
     - If `iface == "gui"` and `dispatch["provider"] == "platodoom-colab"` and `not dispatch["enable_vision"]`:
       - `qa_requires_vision = False`
       - `qa_image_paths = []` (`0` image bytes sent!)
       - `vision_mode = "text_only_live_evidence"`
       - `pixel_inspection_performed = False`
       - Append explicit **Text-Only Live-Evidence Mode** guidance to `prompt` instructing Exploratory QA to inspect the structured JSON artifacts in `EVIDENCE_DIR` (`console-network-telemetry.json`, `blank-frozen-report.json`, `desktop-aria-snapshot.json`, `mobile-aria-snapshot.json`) without attempting to read PNG/image files, and without reporting missing raw pixels as a product bug.
     - Else if `iface == "gui"` and `len(image_paths) > 0`:
       - `qa_requires_vision = True`
       - `qa_image_paths = image_paths`
       - `vision_mode = "native_multimodal"`
       - `pixel_inspection_performed = True`
     - Else (`cli` or no captured images):
       - `qa_requires_vision = False`
       - `qa_image_paths = []`
       - `vision_mode = "not_applicable"`
       - `pixel_inspection_performed = False`
  3. Call `run_structured_control_plane_turn(..., requires_vision=qa_requires_vision, image_paths=qa_image_paths, ...)`.
  4. Include additive return keys:
     - `"vision_mode": vision_mode`
     - `"pixel_inspection_performed": pixel_inspection_performed`
     - `"live_model": res.get("live_model") or dispatch.get("live_model") or res.get("model_used")`
     - `"live_gpu": res.get("live_gpu") or dispatch.get("live_gpu")`

---

### M6: `platodoom/afk/satisfaction_judge.py`

#### 4.6.1 Media Filter & Text-Only Prompt Addendum Helpers
- `_MEDIA_FILE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".webm", ".mp4"})`
- `_build_text_only_judge_addendum(*, live_model: Optional[str], live_gpu: Optional[str], stage_b_result: Mapping[str, Any]) -> str`:
  - Explicitly discloses:
    - `vision_mode = "text_only_live_evidence"`, `pixel_inspection_performed = false`
    - Active live Colab endpoint (`live_model`, `live_gpu`) reports `vision: false` / `input_modalities: ["text"]`.
  - Explicitly directs Judge:
    1. **Do NOT read `.png`/`.jpg`/`.webp`/`.webm` files** (screenshots remain saved on disk for human review only; `0` image attachments are provided).
    2. **Do NOT emit `INSUFFICIENT_EVIDENCE` or `BLOCK` solely because pixel-level screenshot inspection was skipped.**
    3. Inspect the exact structured live runtime artifacts produced by Stage A and Stage B:
       - `stage-a.json` & Stage A git diff (`diff_patch_path`),
       - `stage-b.json` (Playwright `holdout_execution_results` `PASS`/`FAIL`, `visual_bundle.interactive_controls`, `visual_bundle.mobile_overflow_px`, `visual_bundle.broken_images`),
       - `console-network-telemetry.json` (console errors, uncaught `pageerror`, failed requests, HTTP 4xx–5xx),
       - `blank-frozen-report.json` (deterministic `ffmpeg` desktop/mobile blank/solid screen checks, video frozen-frame check, overflow, broken `<img>` list),
       - `desktop-aria-snapshot.json` and `mobile-aria-snapshot.json` (live accessibility DOM trees).
    4. Still strictly `BLOCK` any real failure evidenced in those live artifacts (failing holdout steps, console/pageerror/HTTP 4xx–5xx, blank/solid/frozen render reported by `ffmpeg`, `broken_images`, `mobile_overflow_px > 0`, stubbed controls, missing tests, or `QUALITY.md` edits).
    5. Explicitly state in `rationale_before_verdict` that evaluation ran in Text-Only Live-Evidence Mode (`pixel_inspection_performed: false`).

#### 4.6.2 `run_stage_c_satisfaction_judge(...)` (`L221–L357`)
- **Pre-Dispatch Mode Resolution:**
  1. `iface = str(repo.get("interface_type") or "cli").lower()`
  2. Resolve role dispatch plan via `resolve_role_dispatch_target(role="satisfaction-judge", settings=settings, repo=repo, default_agy_model="gemini-4-neon-xhigh", requires_vision=(iface == "gui"), cancel_event=cancel_event, env=env, active_session=active_session)`.
  3. **Incomplete Stage B Capture Early Return (`L259–L277`):**
     - Still attach deterministic metadata onto `insuff` before writing `judge-verdict.json`:
       - `insuff["vision_mode"] = ("text_only_live_evidence" if (iface == "gui" and dispatch["provider"] == "platodoom-colab" and not dispatch["enable_vision"]) else ("not_applicable" if iface != "gui" else "native_multimodal"))`
       - `insuff["pixel_inspection_performed"] = False` (capture was incomplete, so no pixels were inspected)
       - `insuff["live_model"] = dispatch.get("live_model")`
       - `insuff["live_gpu"] = dispatch.get("live_gpu")`
     - Return those 4 additive keys on the early-return dict as well.
  4. **Normal Stage C Execution:**
     - `image_paths = _collect_gui_image_evidence(stage_b_result)`
     - `text_only_gui = bool(iface == "gui" and dispatch["provider"] == "platodoom-colab" and not dispatch["enable_vision"])`
     - Branching:
       - **If `text_only_gui`:**
         - `requires_vision = False`
         - `dispatch_image_paths = []` (`0` image bytes sent; PNGs remain untouched on disk!)
         - `prompt_ev_files = [f for f in ev_files if Path(f).suffix.lower() not in _MEDIA_FILE_SUFFIXES]`
         - `vision_mode = "text_only_live_evidence"`
         - `pixel_inspection_performed = False`
       - **Else if `iface == "gui"` and `len(image_paths) > 0`:**
         - `requires_vision = True`
         - `dispatch_image_paths = image_paths` (full screenshots + 3x2 keyframe strips preserved natively!)
         - `prompt_ev_files = ev_files`
         - `vision_mode = "native_multimodal"`
         - `pixel_inspection_performed = True`
       - **Else (`cli` or 0 images):**
         - `requires_vision = False`
         - `dispatch_image_paths = []`
         - `prompt_ev_files = ev_files`
         - `vision_mode = "not_applicable"`
         - `pixel_inspection_performed = False`
     - Render `satisfaction-judge` prompt using `prompt_ev_files` for `EVIDENCE_FILES_LIST`; if `text_only_gui`, append `_build_text_only_judge_addendum(...)`.
     - Run `run_structured_control_plane_turn(..., requires_vision=requires_vision, image_paths=dispatch_image_paths, ...)` inside existing 3-layer read-only + `snapshot_worktree_integrity` / `assert_worktree_unchanged` guard.
     - Validate raw LLM JSON via untouched `validate_satisfaction_judge_verdict(...)`.
     - Post-validation deterministic enrichment on `derived = derive_deterministic_judge_summary(...)`:
       ```python
       live_model = res.get("live_model") or dispatch.get("live_model") or res.get("model_used")
       live_gpu = res.get("live_gpu") or dispatch.get("live_gpu")
       derived["vision_mode"] = vision_mode
       derived["pixel_inspection_performed"] = pixel_inspection_performed
       derived["live_model"] = live_model
       derived["live_gpu"] = live_gpu
       ```
     - Write `judge-verdict.json` (`0o600`).
     - Include `"vision_mode"`, `"pixel_inspection_performed"`, `"live_model"`, `"live_gpu"` in the return dict.

---

### M7: `platodoom/afk/polish_loop.py`

#### 4.7.1 `build_satisfaction_summary(...)` (`L309–L336`)
- When `best_checkpoint is None`: include default keys `"vision_mode": None`, `"pixel_inspection_performed": None`, `"live_model": None`, `"live_gpu": None`.
- When `best_checkpoint is not None`: extract from `verdict = best_checkpoint.get("judge_verdict") or {}`:
  - `"vision_mode": verdict.get("vision_mode")`
  - `"pixel_inspection_performed": verdict.get("pixel_inspection_performed") if isinstance(verdict.get("pixel_inspection_performed"), bool) else None`
  - `"live_model": verdict.get("live_model")`
  - `"live_gpu": verdict.get("live_gpu")`
- Zero behavior changes to Best-of-N promotion, round resets, or Part 2 harness shims.

---

### M8: `platodoom/afk/git_stacking.py`

#### 4.8.1 `_build_pr_body(...)` (`L741–L774`)
- Inspect `vision_mode = sat.get("vision_mode")`, `pixel_inspected = sat.get("pixel_inspection_performed")`, `live_model = sat.get("live_model")`, `live_gpu = sat.get("live_gpu")`.
- **When `vision_mode == "text_only_live_evidence"` (or `pixel_inspected is False` and `vision_mode not in (None, "not_applicable")`):**
  - Append a dedicated transparent Markdown section before redaction/secret-canary check:
    ```markdown
    ### Visual Verification Mode
    - **Vision Mode:** `text_only_live_evidence`
    - **Pixel Inspection Performed:** `false` (`pixel_inspection_performed: false`)
    - **Live Model / GPU:** `<live_model>` (`<live_gpu>`)  # rendered when present
    - **Disclosure:** Live Playwright E2E holdouts, desktop/mobile ARIA DOM snapshots, console/pageerror/HTTP 4xx–5xx telemetry, deterministic `ffmpeg` blank/frozen frame checks, broken-image checks, and mobile overflow checks were evaluated; pixel-level aesthetic screenshot inspection was skipped because the live Colab endpoint is text-only (`vision: false`). Captured screenshots remain archived in the run directory for human review.
    ```
- **When `vision_mode == "native_multimodal"` and `pixel_inspected is True`:**
  - Append concise disclosure:
    ```markdown
    ### Visual Verification Mode
    - **Vision Mode:** `native_multimodal` (`pixel_inspection_performed: true`)
    - **Live Model / GPU:** `<live_model>` (`<live_gpu>`)  # rendered when present
    ```
- Preserve strict `redact_secrets_strict()` + `assert_no_unredacted_secrets()` gate.

#### 4.8.2 `stack_verified_turn_and_update_pr(...)` (`L777–L944`)
- Compute `pr_body = _build_pr_body(...)` unconditionally right after `git update-ref refs/heads/<afk_branch> <stacked_sha>` (pure string formatting + redaction, `< 0.5 ms`, `0` network calls).
- Reuse `pr_body` in `create_or_update_cumulative_pr(..., body=pr_body)` when `has_remote and github_slug`.
- Include `"pr_body": pr_body` in the returned dict so local-only runs and E2E verification can directly assert the exact PR disclosure body.

---

### M9: `platodoom/afk/state.py`

#### 4.9.1 `record_shipped_judge_turn(...)` (`L872–L950`)
- Add 4 optional normalized fields onto `normalized` persisted into `afk-state.json` (`0o600`):
  - `"vision_mode"`: `str(record["vision_mode"]).strip()` if non-empty str else `None`
  - `"pixel_inspection_performed"`: `bool(record["pixel_inspection_performed"])` if `isinstance(record.get("pixel_inspection_performed"), bool)` else `None`
  - `"live_model"`: `str(record["live_model"]).strip()` if non-empty str else `None`
  - `"live_gpu"`: `str(record["live_gpu"]).strip()` if non-empty str else `None`
- Backwards-compatible with all existing callers and persisted `afk-state.json` records.

---

### M10: `platodoom/afk/coordinator.py`

#### 4.10.1 `_extract_provider_outage_metadata(...)` (`L312–L373`)
- At `L342`, change:
  ```python
  if cur.is_colab_unavailable or cur.is_quota_exhausted or cur.is_vision_mismatch or cur.is_model_mismatch:
      is_outage = True
  ```
  to:
  ```python
  if cur.is_colab_unavailable or cur.is_quota_exhausted or cur.is_model_mismatch:
      is_outage = True
  ```
- **Root-Cause Rationale:** A direct transport-level `COLAB_VISION_MISMATCH` means a caller tried to send raw image bytes to a healthy text-only server — it is a local capability guard breach, **NOT** a dead Colab server outage! Treating it as an outage would falsely trip `platodoom-colab` cooldown and pause all enrolled repos.

#### 4.10.2 `execute_turn_for_signal(...)` (`L400–L1060`)
1. **Top-level convenience fields on `turn_result` (`L948`):**
   - Extract `sat_sum = polish_res["satisfaction_summary"] or {}`.
   - Set:
     - `turn_result["vision_mode"] = sat_sum.get("vision_mode")`
     - `turn_result["pixel_inspection_performed"] = sat_sum.get("pixel_inspection_performed")`
     - `turn_result["live_model"] = sat_sum.get("live_model")`
     - `turn_result["live_gpu"] = sat_sum.get("live_gpu")`
2. **`record_shipped_judge_turn(...)` call (`L1003–L1019`):**
   - Fix existing bug at `L1016`: `"total_rounds": sat_sum.get("total_rounds_run") or sat_sum.get("rounds_executed")`.
   - Pass `"vision_mode"`, `"pixel_inspection_performed"`, `"live_model"`, `"live_gpu"` from `sat_sum`.
3. **Telegram ship notice (`L1021–L1028`):**
   - Build concise disclosure suffix when `sat_sum.get("vision_mode") == "text_only_live_evidence"`:
     ```python
     vision_note = ""
     if sat_sum.get("vision_mode") == "text_only_live_evidence":
         model_part = f" | model={sat_sum['live_model']}" if sat_sum.get("live_model") else ""
         gpu_part = f" ({sat_sum['live_gpu']})" if sat_sum.get("live_gpu") else ""
         vision_note = f"\nVision: text_only_live_evidence (pixel_inspection_performed=false{model_part}{gpu_part})"
     ```
   - Append `vision_note` to the shipped Telegram message.
4. **Exploratory QA branch (`L626–L654`):**
   - Propagate `vision_mode`, `pixel_inspection_performed`, `live_model`, `live_gpu` from `qa_res` onto `turn_result` (in addition to existing `turn_result["qa_result"]`).

---

### T1 & T2: Verification & Test Architecture

#### 4.11.1 `tests/test_fs026_part2_afk_factory_e2e.py` (`L1207–L1223`)
- **Why this update is mandatory:** Lines `1215–1222` currently test the superseded FS-026 policy (`resolve_role_dispatch_target(..., requires_vision=True)` raising `COLAB_VISION_MISMATCH` in strict mode and routing to `provider="agy"` in `hybrid` mode). FS-044 `§5.1 #2` and `§10 #6` explicitly supersede both behaviors in favor of zero-fallback text-only live-evidence dispatch + transport-boundary `COLAB_VISION_MISMATCH`.
- **Updated assertions in `test_group6_outage_mismatch_vision_secret_canary_and_pure_agy_switchback`:**
  1. `resolve_role_dispatch_target(role="satisfaction-judge", settings=strict_settings, requires_vision=True)` returns `provider="platodoom-colab"`, `enable_vision=False`, `vision_mode="text_only_live_evidence"`, `pixel_inspection_performed=False`, `routed_from=None` (`0` AGY calls, `0` halts).
  2. `resolve_role_dispatch_target(role="satisfaction-judge", settings=hybrid_settings, requires_vision=True)` ALSO returns `provider="platodoom-colab"`, `enable_vision=False`, `vision_mode="text_only_live_evidence"`, `pixel_inspection_performed=False`, `routed_from=None` (`0` AGY calls!).
  3. Direct low-level image dispatch via `run_colab_turn(..., enable_vision=True, image_paths=[sample_png])` against a live text-only loopback server raises `PlatodoomRunnerError(code="COLAB_VISION_MISMATCH", is_vision_mismatch=True)` with `0` `/chat/completions` POST requests received by the server.

#### 4.11.2 New Live-Runtime Test Suite: `tests/test_fs044_part4_live_vision_text_only_gui.py`
Uses a real local loopback OpenAI-compatible HTTP server (`ThreadingHTTPServer`) serving catalog-vision-capable alias **`qwen4-obliteratus-35b`** with toggleable live `/v1/models` and `/health` flags (`vision: false, input_modalities: ["text"], gpu_tier: "L4"` vs `vision: true, input_modalities: ["text", "image"], gpu_tier: "A100-80GB"`), recording every HTTP request (path, headers, JSON body, count of `image_url` parts) and wrapping `run_agy_stream_json` with a hard spy asserting strictly `0` AGY calls:

| Test Case | Verified `{correct required outputs}` |
| :--- | :--- |
| **Test 1 — Live Telemetry Overrides Static Catalog & Zero-Extra-Roundtrip Caching** | Static `platodoom.catalog.is_vision_capable_model("qwen4-obliteratus-35b")` is `True`; live loopback server reports `vision: false, input_modalities: ["text"], gpu_tier: "L4"`. Verify: (a) `is_model_vision_capable("qwen4-obliteratus-35b", live_model_record=...)` returns `False`; (b) `collect_live_colab_status_summary` reads persisted session `vision: false` and reports `vision_capable=False`, `vision_source="live"`; (c) after initial `ColabEndpointManager.acquire()`, `EndpointContext.vision_capable is False`, `EndpointContext.gpu_tier == "L4"`, and subsequent `resolve_live_colab_capabilities()` calls incur **`0` extra `/v1/models` and `0` `/health` HTTP requests** (`< 2.0 s`, actually `< 5 ms`); (d) `/health` fallback runs ONCE only when `/v1/models` omits both `vision` and `input_modalities`. |
| **Test 2 — Zero-Fallback Text-Only GUI End-to-End (`platodoom-colab` with `queue`, `fail-fast`, `fallback-agy`, AND `hybrid`)** | Real local git GUI repo + real Stage B artifacts (screenshots on disk + `console-network-telemetry.json`, `blank-frozen-report.json`, `desktop-aria-snapshot.json`, `mobile-aria-snapshot.json`, holdout `PASS` results) + loopback `qwen4-obliteratus-35b` (`vision: false`): verify full chain (`run_orchestrator_stage` → `run_configured_pipeline` → Stage B → `run_stage_c_satisfaction_judge` → `run_exploratory_qa_turn` → `stack_verified_turn_and_update_pr` → `execute_turn_for_signal`) completes and ships cleanly with: (a) `0` crashes & `0` `COLAB_VISION_MISMATCH` halts; (b) `visual-implementer` & `visual-tester` excluded from orchestrator schema/prompt AND adapted by `sandcastle_engine` to `architecture-implementer` + `e2e-validator` (even when `max_agents_cap=1` or `2`); (c) strictly **`0`** `image_url` parts received by loopback server across ALL requests; (d) strictly **`0`** AGY calls across `platodoom-colab` (`queue`, `fail-fast`, `fallback-agy`) AND `hybrid`; (e) screenshots retained on disk; (f) `judge-verdict.json`, `satisfaction_summary`, `afk-state.json` (`shipped_judge_turns_by_repo`), `pr_body`, and Telegram ship notice ALL explicitly contain `vision_mode == "text_only_live_evidence"`, `pixel_inspection_performed is False`, `live_model == "qwen4-obliteratus-35b"`, `live_gpu == "L4"`. |
| **Test 3 — Native Colab Multimodal Vision Preserved (`vision: true, input_modalities: ["text", "image"]`)** | Release cached managers, flip loopback server to `vision: true, input_modalities: ["text", "image"], gpu_tier: "A100-80GB"`, run GUI Stage C Satisfaction Judge + Exploratory QA + PR body: verify (a) loopback server receives real base64 `image_url` multimodal payloads for captured screenshots; (b) `judge-verdict.json` & `pr_body` record `vision_mode == "native_multimodal"`, `pixel_inspection_performed is True`, `live_gpu == "A100-80GB"`; (c) strictly **`0`** AGY calls. |
| **Test 4 — Defense-in-Depth Direct Low-Level Image Guard (HTTP & `omp` & `fallback-agy` Isolation)** | Against live `qwen4-obliteratus-35b` (`vision: false`), invoke directly: (a) `run_colab_turn(..., enable_vision=True, image_paths=[real_png])`; (b) `_run_colab_via_http(..., enable_vision=True, image_paths=[real_png])`; (c) `run_omp_rsi_turn(..., vision=True, images=[{"type":"image",...}])`. Verify ALL three fail fast locally (`COLAB_VISION_MISMATCH` / `ColabVisionMismatchError`) with strictly **`0`** `/chat/completions` POST requests received (`0` image bytes over the wire), **`0`** AGY fallbacks even when `failover_policy="fallback-agy"`, and `_extract_provider_outage_metadata` does **NOT** classify `COLAB_VISION_MISMATCH` as a provider outage. |
| **Test 5 — Pure `"agy"` Mode Non-Regression** | With `providers.default = "agy"`, verify `collect_live_colab_status_summary()` returns `None`, `resolve_live_colab_capabilities()` returns `source="pure_agy"`, `resolve_role_dispatch_target()` returns `provider="agy"` with **`0`** HTTP probes (`0 ms`). |

---

## 5. Dependency Graph & Execution DAG

### 5.1 Module Dependency Graph & Wave Structure

```mermaid
flowchart TD
    M1["Wave 1: M1 platodoom/rsi/omp_runner.py<br/>(SSOT extract_live_endpoint_vision, EndpointContext, guard)"]
    M2["Wave 2: M2 platodoom/afk/provider_status.py<br/>(live is_model_vision_capable, status summary, recovery probe)"]
    M3["Wave 3: M3 platodoom/afk/llm_runner.py<br/>(resolve_live_colab_capabilities, zero-fallback dispatch, transport guard)"]

    M4["Wave 4A: M4 platodoom/afk/sandcastle_engine.py<br/>(adapt_run_config_for_live_vision, role gating)"]
    M5["Wave 4B: M5 platodoom/afk/control_plane.py<br/>(orchestrator role filter, text-only Exploratory QA)"]
    M6["Wave 4C: M6 platodoom/afk/satisfaction_judge.py<br/>(text-only Stage C Judge, verdict metadata)"]
    M8["Wave 4D: M8 platodoom/afk/git_stacking.py<br/>(_build_pr_body disclosure, unconditional pr_body)"]
    M9["Wave 4E: M9 platodoom/afk/state.py<br/>(record_shipped_judge_turn metadata)"]

    M7["Wave 5A: M7 platodoom/afk/polish_loop.py<br/>(build_satisfaction_summary propagation)"]
    M10["Wave 5B: M10 platodoom/afk/coordinator.py<br/>(turn_result, state, Telegram notice, outage filter)"]

    T1["Wave 6A: T1 tests/test_fs026_part2_afk_factory_e2e.py<br/>(align Group 6 with FS-044 zero-fallback)"]
    T2["Wave 6B: T2 tests/test_fs044_part4_live_vision_text_only_gui.py<br/>(live loopback server E2E verification)"]
    GATE["Wave 7: Live Pytest Verification Gate<br/>(Part 4 + FS-025 + FS-026 + FS-023 + Part 3 suites)"]

    M1 --> M2
    M1 --> M3
    M2 --> M3
    M3 --> M4
    M3 --> M5
    M4 --> M5
    M3 --> M6
    M6 --> M7
    M7 --> M10
    M8 --> M10
    M9 --> M10
    M4 --> T2
    M5 --> T2
    M6 --> T2
    M10 --> T1
    M10 --> T2
    T1 --> GATE
    T2 --> GATE
```

### 5.2 Execution DAG (Sequential Phases vs. Parallelizable Edit Batches)

Because Stage 3 runs with a **single implementer (`architecture-implementer`)**, independent modules within the same wave can be authored/edited cleanly in parallel tool batches without merge collisions while strictly respecting upstream symbol dependencies:

| Wave | Execution Mode | Targets | Hard Upstream Prerequisite | Exit Criterion Before Next Wave |
| :---: | :---: | :--- | :--- | :--- |
| **Wave 1** | Sequential | **M1** (`platodoom/rsi/omp_runner.py`) | None | `extract_live_endpoint_vision`, `ColabVisionMismatchError`, `EndpointContext` trailing defaults + methods, `_hydrate_live_vision_and_gpu`, and `run_omp_rsi_turn` guard cleanly importable. |
| **Wave 2** | Sequential | **M2** (`platodoom/afk/provider_status.py`) | **M1** | `is_model_vision_capable`, `collect_live_colab_status_summary`, and `probe_warm_colab_recovery` import and use `extract_live_endpoint_vision` with zero circular imports. |
| **Wave 3** | Sequential | **M3** (`platodoom/afk/llm_runner.py`) | **M1**, **M2** | `resolve_live_colab_capabilities`, zero-fallback `resolve_role_dispatch_target`, `_assert_live_endpoint_supports_images`, `run_colab_turn`, `_run_colab_via_http`, and `can_fallback` updates complete. |
| **Wave 4** | **Parallelizable Batch** | **M4** (`sandcastle_engine.py`), **M6** (`satisfaction_judge.py`), **M8** (`git_stacking.py`), **M9** (`state.py`) — followed by **M5** (`control_plane.py`, which calls M4's `adapt_run_config_for_live_vision`) | **M3** (and **M4** before **M5**) | Inner-loop role adaptation, Stage C text-only/native mode, Orchestrator + Exploratory QA text-only mode, PR body disclosure, and state persistence contracts complete. |
| **Wave 5** | **Parallelizable Batch** | **M7** (`polish_loop.py`), **M10** (`coordinator.py`) | **M5**, **M6**, **M8**, **M9** | End-to-end metadata propagation from `judge-verdict.json` → `satisfaction_summary` → `pr_body` / `afk-state.json` / `turn_result` / Telegram ship notice wired; `is_vision_mismatch` excluded from outage cooldowns. |
| **Wave 6** | **Parallelizable Batch** | **T1** (`tests/test_fs026_part2_afk_factory_e2e.py`), **T2** (`tests/test_fs044_part4_live_vision_text_only_gui.py`) | **M1–M10** | Superseded FS-026 Group 6 assertions updated; full 5-scenario live-loopback Part 4 suite authored. |
| **Wave 7** | Sequential Live Gate | Execute full pytest verification suite | **T1**, **T2** | **100% green** across all target + regression suites (`0` failures, `0` skipped Part 4 tests, `0` out-of-scope file edits in `git diff --stat`). |

### 5.3 Mandatory Wave 7 Verification Commands
Run all commands against the live local Python environment (`0` mocks masking loopback HTTP transport):
```bash
pytest -q \
  tests/test_fs044_part4_live_vision_text_only_gui.py \
  tests/test_fs025_multimodal_vision.py \
  tests/test_fs026_part1_afk_foundation.py \
  tests/test_fs026_part2_afk_factory_e2e.py \
  tests/test_fs023_standalone_afk_rsi_filter_warm_borrow.py \
  tests/test_rsi_pipeline_and_cli.py \
  tests/test_afk_auth_warm_and_github_enroll.py \
  tests/test_fs044_part3_outage_cooldown_telegram_rsi.py
```
Plus verify scope hygiene before final commit:
```bash
git diff --stat
```
Confirm **ONLY** files in the §1.1 In-Scope manifest were modified or added, and **ZERO** files from §1.2 Out-of-Scope were touched.

---

## 6. Edge-Case & Invariant Verification Matrix (`{sufficient}` Audit)

| Edge Case / Failure Mode | Architectural Defense | Owning Module(s) |
| :--- | :--- | :--- |
| Live server serves catalog-vision-capable `qwen4-obliteratus-35b` with `vision: false, input_modalities: ["text"]` | `extract_live_endpoint_vision()` checks live `/v1/models` bool/modalities BEFORE catalog; returns `False`. | **M1**, **M2**, **M3** |
| Live server reports `vision: true` BUT `input_modalities: ["text"]` (contradictory/incomplete metadata) | Conservative fail-safe in `extract_live_endpoint_vision()` treats missing `"image"` in explicit `input_modalities` as `False`. | **M1** |
| Live `/v1/models` omits both `vision` and `input_modalities`, while `/health` includes them | Bounded single `/health` fallback (`<= 1.5 s` within `<= 2.0 s` deadline) hydrates `health_metadata` & `vision_capable`. | **M1**, **M3** |
| `PlatodoomSession` has client-requested `enable_vision=True` while server probed `warm_vision_enabled=False` | `extract_live_endpoint_vision()` inspects ONLY `vision` / `warm_vision_enabled` / `input_modalities`, NEVER client `enable_vision`. | **M1** |
| `orchestrator` acquires cached `EndpointContext` with `enable_vision=False`, then Stage C Judge resolves live capability | `resolve_live_colab_capabilities()` scans `_SHARED_ENDPOINT_MANAGERS` ignoring `bool(enable_vision)`, hitting cached `EndpointContext` in `< 0.1 ms` & `0` extra roundtrips. | **M3** |
| `max_agents_cap == 1` and RunConfig contains `["visual-tester"]` on live text-only Colab | `adapt_run_config_for_live_vision()` removes `visual-tester` and inserts `e2e-validator` in the freed slot (`len == 1 <= cap`), keeping mandatory Stage 4 invariant valid. | **M4** |
| `hybrid` mode with `failover_policy="fallback-agy"` on a live text-only Colab GUI turn | `resolve_role_dispatch_target()` stays on `platodoom-colab` in `text_only_live_evidence` mode; `can_fallback` excludes `err.is_vision_mismatch` → strictly **`0` AGY calls**. | **M3** |
| `hybrid` mode where operator explicitly pinned `providers.control_plane_models.satisfaction_judge = "gemini-4-neon-xhigh"` | Explicit AGY control-plane override still honors user's pinned AGY model (`native_multimodal`, NOT triggered by Colab vision status). | **M3**, **M5**, **M6** |
| Direct low-level caller invokes `run_colab_turn` / `_run_colab_via_http` / `run_omp_rsi_turn` with `image_paths` against live `vision: false` | Transport guard fails fast locally with `COLAB_VISION_MISMATCH` BEFORE `_prepare_normalized_images`, HTTP POST, or `omp` spawn (`0` image bytes sent, `0` outage cooldowns tripped). | **M1**, **M3**, **M10** |
| Stage B Playwright capture fails (`capture_complete=False`) on a text-only GUI turn | `run_stage_c_satisfaction_judge()` still fails closed with `INSUFFICIENT_EVIDENCE` AND persists `vision_mode="text_only_live_evidence"`, `pixel_inspection_performed=False`, `live_model`, `live_gpu`. | **M6** |
| Local-only git repository (no GitHub remote) ships a text-only GUI turn | `stack_verified_turn_and_update_pr()` computes and returns `pr_body` unconditionally; `afk-state.json` and Telegram ship notice persist/emit exact disclosure. | **M8**, **M9**, **M10** |
| Existing RSI/AFK tests constructing `EndpointContext(...)` with old positional/keyword args | All 3 new `EndpointContext` fields are appended at the end with `= None` defaults (100% backwards-compatible). | **M1** |

