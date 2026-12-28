# Implementation Blueprint (Auto-Bridged Stage 2 for FS-044 Part 6 Run `20261228T042740-957-iwax`)

## FS-044 PART 6 OF 6 Governance, Studio Cross-Channel Backlog UI & Clip Dialogue Declutter Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`). Zero JS syntax errors (`node --check` verified); zero browser console errors in headless Playwright; never swallow API errors or enqueue unvalidated episodes; never weaken existing FS-042/FS-043 Episode Studio or Voice Studio features.
- **STRICT PART 6 SCOPE ONLY (`platodoom/films.py` + Part 6 pytest & Playwright browser verification suites):**
  - **IN SCOPE (§7.1 Studio UX, §7.2, §7.4, §8 Studio budgets, §9 EC-01..EC-04, EC-09..EC-11, EC-13..EC-16, §10 #8 UI/API, #9 UI controls, #10):**
    1. **One-Click Cross-Channel Episode Queueing (`platodoom/films.py` — §7.1, EC-02..EC-04):**
       - Expose primary **Publish & Add to Batch Queue** action on every Ref2VA channel in Episode Studio alongside existing single-episode controls, AND one-click enqueue on published episode history items.
       - Run full structural validation, reference verification, and automatic Voice Studio dialogue-track assembly (48 kHz master + 32 kHz guide) BEFORE writing to `{GCS Single Source of Truth}` or enqueueing — failing fast with actionable errors (`DIALOGUE_EXCEEDS_CLIP_WINDOW`, missing asset, etc.) without mutating GCS or queue.
       - Display immediate non-blocking confirmation with exact queue position (`Queued #N in Batch Backlog — <channel>`) and refresh the persistent global backlog badge without navigating away or launching Colab, so the operator can immediately author Episodes `2..N` across any channel (including mid-run).
       - Surface idempotent duplicate-enqueue feedback cleanly (reporting existing queue position without creating duplicate jobs).
    2. **Persistent Global Indicator & Unified Cross-Channel Batch Backlog Control Surface (`platodoom/films.py` — §7.2, EC-01, EC-08..EC-11, EC-13..EC-14):**
       - Add a persistent top-level **Batch Backlog** nav badge showing live `Queued` and `Running` counts across all channels from any Studio workspace tab.
       - Render the unified **Batch Backlog** view with: Summary Bar (`Queued`, `Running`, `Failed`, `Completed`, live Worker State: `Idle`, `Booting Colab`, `Draining`, `Cooling Down for Next Session`, `Halted — Circuit Breaker`, `Stopping`); Active Render Telemetry (`channel`, `episode`, `Clip k / N`, session elapsed vs 10h, episodes completed, `Session #M`); paginated/responsive (`1..200` items across `1..20+` channels) FIFO backlog list showing `#position`, channel badge, episode ID/title, clip count & duration, render profile, Voice Studio Audio-Guided Dialogue Lock badge, status, error diagnostics or playable output link; per-item **Cancel** (`Queued`) and **Retry** (`Failed`/`Cancelled`); Status (`Active`/`Failed`/`Completed`/`All`) and Channel filters.
       - Provide explicit execution controls wired to Part 5's backend APIs: **Start Backlog Auto-Run** (refuses empty queue cleanly with `0` Colab launches; handles rapid double-clicks idempotently), **Auto-Continue Across Sessions Until Empty** toggle, **Open Batch Notebook in Colab** (Manual Mode), and **Stop Backlog Runner** (disarms Auto-Continue immediately). Ensure Studio restart reflects live GCS `Running`/`Queued` state cleanly.
    3. **Episode Studio Clip Card Voice & Dialogue UI Declutter (`platodoom/films.py` — §7.4, EC-15, EC-16):**
       - Present **`Dialogue Track (Voice Studio)`** as the sole primary visible dialogue attachment panel on every clip card.
       - When a clip has `>= 1` Voice Studio dialogue line attached (`Audio-Guided Dialogue Lock Active`), **completely hide** all legacy `<Audio 1..3>` voice-timbre UI controls (including the `+ Attach Voice` button and the bottom legacy `Attach Voice & Re-Compact` bar — zero competing/disabled voice bars visible).
       - When a clip has **no** Voice Studio dialogue lines attached, collapse legacy `<Audio 1..3>` controls behind a single discreet opt-in disclosure (*"Legacy Timbre Reference (Advanced)"*) so top-level clip card real estate stays uncluttered while maintaining 100% backward compatibility when expanded.
       - Keep the compact per-character `Voice:` dropdown on character chips, provide a clean single-row add toolbar (`Speaker` -> `Pick Existing Take` / `Generate Line Inline`) inside `Dialogue Track (Voice Studio)` without redundant repeating locked-state chips, and preserve **Assemble & Preview Clip Dialogue**, **Visual Timeline Fit Bar**, **1-Click Resize Clip to Fit**, and verbatim prompt sync.
  - **STRICTLY OUT OF SCOPE FOR PART 6 (DO NOT TOUCH):** Do NOT edit `platodoom/batch_queue.py`, `platodoom/films_colab.py`, `platodoom/batch_orchestrator.py`, `scripts/`, `notebooks/`, `curation/`, `platodoom/afk/`, `platodoom/rsi/`, `platodoom/web_api.py`, `web/`, `server/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..043*.mts`, `.sandcastle/scan-plan-implement-fs044-part{1,2,3,4,5}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning `platodoom/films.py` and Part 6 verification suites.
- **Runtime Verification Hygiene (`playwright` MCP + `pytest` + `node --check`):** Extract embedded Studio JS and verify `node --check` passes with `0` syntax errors; write and execute `tests/test_fs044_part6_studio_backlog_and_dialogue_ui.py` spinning up a real local `FilmsLocalServer` with fake GCS and driving a real headless Playwright browser (plus verifying live rendered UI via `playwright` MCP screenshots/snapshots/console check) to assert: (1) authoring & clicking **Publish & Add to Batch Queue** across 2 distinct channels populates the unified **Batch Backlog** view with accurate channel badges, clip counts, durations, dialogue-lock badges, FIFO order, duplicate-enqueue feedback, cancel/retry, status/channel filters, pagination across `200` items, Auto-Continue toggle, empty-queue refusal, circuit-breaker banner, and Stop Runner disarm; (2) on a clip card with Voice Studio dialogue active, legacy `+ Attach Voice` and bottom `Attach Voice & Re-Compact` bar are completely hidden (`is_visible() == False` / absent) while **Dialogue Track (Voice Studio)**, **Assemble & Preview**, **Resize Clip to Fit**, and **Publish & Add to Batch Queue** work with `0` console errors; (3) on a clip card without Voice Studio dialogue, legacy `<Audio 1..3>` controls remain collapsed behind *"Legacy Timbre Reference (Advanced)"* until clicked open — plus keep `tests/test_batch_architecture_and_ui.py`, `tests/test_fs042_part2_custom_clip_builder_ui.py`, and `tests/test_fs043_part3_studio_dialogue_bridge_ui.py` 100% green.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_044.md`
- Refined Specification & Codebase Map: `wayfinder/20261228T042740-957-iwax/refined-specification.md`, `wayfinder/20261228T042740-957-iwax/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261228T042740-957-iwax/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture & Execution DAG — FS-044 Part 6 of 6 (Local `platodoom films` Studio HTTP API, Unified Cross-Channel Batch Backlog Control Surface & Episode Studio Clip Card Voice/Dialogue UI Declutter)

**Run ID:** `20261228T042740-957-iwax`  
**Stage 2 Owner:** `architecture-planner` (sole planner for the 3-agent FS-044 Part 6 roster)  
**Stage 3 Target Implementer:** `architecture-implementer` (sole implementer — single worktree, zero merge collision risk)  
**Authoritative Vocabulary (`LANGUAGE.md`):** `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`.  
**Scope Authority:** `functional_specification_044.md` (`§7.1` Studio Authoring & History Enqueue UX, `§7.2` Unified Cross-Channel Batch Backlog Control Surface, `§7.4` Episode Studio Clip Card Voice & Dialogue UI Declutter, `§8` Studio Latency/Scale/Resilience Budgets, `§9` `EC-01..EC-04`, `EC-09..EC-11`, `EC-13..EC-16`, `§10` `#8`, `#9` UI controls, `#10` Headless Playwright E2E) + `codebase-map.md`.

> **STRICT PART 6 BOUNDARY LOCK (DO NOT VIOLATE):**
> - **IN-SCOPE FILES FOR STAGE 3 EDITS (ONLY):**
>   1. `platodoom/films.py` — Local Studio HTTP API routes, deep-link routing, embedded HTML/CSS/JS Batch Backlog control surface, one-click authoring/history enqueue actions, and Episode Studio clip card voice/dialogue UI declutter.
>   2. `tests/test_fs043_part3_studio_dialogue_bridge_ui.py` — Targeted 1-assertion lockstep update at line `1801` where FS-044 `§7.4` / `EC-15` supersedes FS-043's disabled `+ Attach Voice` button with complete hiding when Audio-Guided Dialogue Lock is active.
>   3. `tests/test_fs044_part6_studio_backlog_and_dialogue_ui.py` — New comprehensive Part 6 API, `node --check`, FFmpeg auto-assembly, and live Playwright Chromium E2E verification suite (matching the Part 6 governance filename).
> - **READ-ONLY DEPENDENCIES (REUSE DIRECTLY, DO NOT EDIT):** `platodoom/batch_queue.py`, `platodoom/films_colab.py`, `platodoom/batch_orchestrator.py`, `platodoom/channels.py`, `platodoom/gcs_storage.py`, `notebooks/*.ipynb`.
> - **STRICTLY OUT OF SCOPE (DO NOT TOUCH):** `scripts/`, `curation/`, `platodoom/afk/`, `platodoom/rsi/`, `platodoom/web_api.py`, `web/`, `server/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/*.mts`, `.sandcastle/*.md`.

---

## 1. System Architecture, Physical Modeling & End-to-End Dataflow

### 1.1 Architectural Thesis
Part 5 already landed the canonical `{GCS Single Source of Truth}` cross-channel episode queue (`platodoom/batch_queue.py`) and continuous multi-session Colab Auto-Continue supervisor (`platodoom/films_colab.py`). Part 6 closes the remaining **local Studio control-plane and UX gap** exclusively inside `platodoom/films.py` without duplicating any queue or supervisor logic:

1. **HTTP API Control Plane (`FilmsLocalServer` in `platodoom/films.py`):** Wire every Part 5 backend contract (`status_filter`, `channel_id`, `on_duplicate`, `auto_continue`, `set_batch_colab_auto_continue`, `get_batch_colab_autorun_status(gcs=gcs)`, `retry_batch_job(..., channel_store=...)`, playable `/api/files/<id>/media` output URLs, and transient GCS degradation) into the existing authenticated loopback API while preserving 100% backward compatibility with `tests/test_batch_architecture_and_ui.py` and `tests/test_fs034_studio_declutter_and_previews.py`.
2. **One-Click Cross-Channel Episode Queueing (`§7.1`):** Expose **Publish & Add to Batch Queue** (`#kcPublishQueueBtn`) in every Ref2VA channel's Episode Studio `.approve-bar` and **Add to Batch Queue** on every published episode history row (`renderKcEpisodes`), delegating atomic dialogue assembly, validation, duplicate protection, and FIFO insertion directly to `enqueue_studio_episode_job`.
3. **Persistent Global Indicator & Unified Batch Backlog Control Surface (`§7.2`):** Add top-level workspace tab `#wsTabBatchBacklog` (`data-ws="batch"`) with live cross-channel counter badge `#wsBatchBacklogBadge` and full workspace view `#batchBacklogView` featuring the Summary Bar, Active Render Telemetry, Execution Controls (Start Auto-Run, Auto-Continue toggle, Open Batch Notebook in Colab, Stop Backlog Runner), Status/Channel filters, and client-paginated FIFO job list (`1..200+` items across `1..20+` channels).
4. **Episode Studio Clip Card Voice & Dialogue UI Declutter (`§7.4`):** Make `Dialogue Track (Voice Studio)` the sole primary visible dialogue attachment surface on every clip card. Completely omit all legacy `<Audio 1..3>` controls (`+ Attach Voice`, legacy voice pills, bottom `Attach Voice & Re-Compact` bar, and legacy disclosure) when `Audio-Guided Dialogue Lock Active` is engaged (`EC-15`), collapse legacy `<Audio 1..3>` controls behind a single discreet opt-in `<details>` disclosure (*"Legacy Timbre Reference (Advanced)"*) when unlocked (`EC-16`), and remove redundant locked-state chips while preserving every FS-042/FS-043 capability.

### 1.2 First-Principles Physical, Latency & Scale Modeling (`§8`)

| Path / Operation | Physical Network & Compute Budget | Architectural Mechanism Ensuring Budget |
|---|---|---|
| **Global Badge Background Poll** (`GET /api/batch/status?queue_kind=episodes`) | Target `<= 3.0 s`; actual `~40–180 ms` (`0` `get_json` reads). | Calls metadata-only `inspect_queues_demand(gcs)` + `get_batch_colab_autorun_status(gcs=gcs)`. Polls only on boot, after mutations, and on a gentle `15 s` interval when `document.visibilityState === "visible"` and Batch Backlog tab is not active. |
| **Unified Backlog View Poll** (`GET /api/batch/queue?queue_kind=episodes&status=...&channel_id=...&limit=200`) | Target `<= 3.0 s`; actual `~60–250 ms` warm (eliminates prior redundant double GCS list scan!). | Calls `list_batch_queue_jobs(...)` **once** (covering `bj_*` metadata + generation-keyed LRU `_JOB_DOC_CACHE` -> `0` `get_json` reads on unchanged jobs) and constructs `demand` directly from `listing["counts"]` instead of running an extra `inspect_queues_demand(gcs)`. Polls at `2.0 s` when draining/cooling down, `3.0 s` when idle and tab visible, paused immediately on tab switch; monotonic `bbState.reqSeq` drops stale out-of-order responses. |
| **200-Item / 20+-Channel Rendering** | Target smooth `60 fps`, `<= 16 ms` render frame, zero horizontal overflow (`scrollWidth <= innerWidth`). | Client-side windowed pagination (`BB_PAGE_SIZE = 25` rows/page; `200` jobs = `8` pages, `<= 400` DOM nodes mounted at once). Server computes true unfiltered global `counts` and 1-indexed `queue_position` across all channels BEFORE filtering/paginating. |
| **Per-Episode Publish & Enqueue** (`POST /api/channels/<cid>/batch/enqueue`) | Target `<= 3.0 s` ready, `<= 5.0 s` with local FFmpeg dirty dialogue assembly. | Server-side `enqueue_studio_episode_job` checks active duplicates BEFORE `publish_episode_manifest` (`0` GCS writes on duplicate), auto-assembles dirty `voice_studio_locked` dialogue tracks locally with FFmpeg, validates assets fail-fast BEFORE writing `episode.json` or `queue/episodes/*.json`, and returns `demand` + `batch_autorun` in the same HTTP response (`0` follow-up badge poll needed). |
| **Live Auto-Continue Disarm in Cooldown** (`POST /api/batch/auto-continue`) | Target `< 50 ms` local wakeup, `0` extra Colab launches. | Calls `set_batch_colab_auto_continue(False, queue_kind="episodes")`, setting `_BATCH_COOLDOWN_WAKE_EVENTS["episodes"]` immediately under `_BATCH_AUTORUN_LOCK`. |
| **Transient GCS Read Failure During Polling** (`§8`) | Zero supervisor state reset; visible diagnostic warning. | `GET /api/batch/queue` & `GET /api/batch/status` catch non-4xx `GCSStorageError` (while re-raising 4xx `BatchQueueError` such as `400 INVALID_STATUS_FILTER`!), returning HTTP `200` with `gcs_degraded: true`, `gcs_warning: { code, message }`, and the untouched live `batch_autorun` snapshot. Client displays `#bbGcsWarningBanner` while preserving `bbState.lastGoodEpisodes` and live supervisor telemetry. |

### 1.3 End-to-End System Dataflow Diagram

```mermaid
flowchart LR
  subgraph StudioUI["Browser — platodoom films Studio (_render_studio_html)"]
    NavBadge["Top Nav: #wsTabBatchBacklog + #wsBatchBacklogBadge"]
    AuthorBar["Episode Studio: #kcPublishQueueBtn & History Add to Batch Queue"]
    ClipCard["Episode Studio Clip Card: Dialogue Track (Voice Studio) + Opt-In Legacy Disclosure"]
    BacklogView["#batchBacklogView: Summary Bar · Telemetry · Controls · Filters · Paginated FIFO List"]
  end

  subgraph HTTPServer["Loopback HTTP Server — FilmsLocalServer (platodoom/films.py)"]
    EpEnqueue["POST /api/channels/<cid>/batch/enqueue & /api/batch/enqueue"]
    QueueGet["GET /api/batch/queue & GET /api/batch/status"]
    JobMut["POST /api/batch/jobs/<id>/(cancel|retry)"]
    ExecMut["POST /api/batch/(launch|auto-continue|stop)"]
    MediaStream["GET /api/files/<enc_id>/media (HTTP 206)"]
  end

  subgraph Part5["Read-Only Part 5 Backend Modules"]
    BQ["platodoom/batch_queue.py\n(enqueue, list, demand, cancel, retry)"]
    FC["platodoom/films_colab.py\n(launch, status+GCS overlay, auto-continue, stop)"]
    CH["platodoom/channels.py\n(publish_episode_manifest + FFmpeg dialogue assembly)"]
  end

  GCS[("{GCS Single Source of Truth}\nchannels/*/episodes/*/episode.json\nqueue/episodes/*.json (25 bj_* metadata)")]

  AuthorBar -- "CSRF POST manifest or episode_id" --> EpEnqueue
  EpEnqueue --> BQ
  BQ -- "1. dup guard\n2. validate+assemble+publish" --> CH
  CH --> GCS
  BQ -- "3. ifGenerationMatch=0" --> GCS
  EpEnqueue -- "queue_position + demand" --> AuthorBar
  AuthorBar -. "instant badge sync" .-> NavBadge

  NavBadge -- "lightweight status poll" --> QueueGet
  BacklogView -- "status & channel filtered poll" --> QueueGet
  QueueGet -- "single-scan list + output URL enrich" --> BQ
  QueueGet -- "live GCS progress overlay" --> FC
  BQ --> GCS
  FC -. "0-GET covering progress" .-> GCS

  BacklogView -- "Cancel / Retry" --> JobMut
  JobMut --> BQ
  BacklogView -- "Start / Auto-Continue / Open Colab / Stop" --> ExecMut
  ExecMut --> FC
  BacklogView -- "Completed MP4 / Poster preview" --> MediaStream
  MediaStream --> GCS
```

---

## 2. Discrete Modules, Exact Interfaces & Function Responsibilities

Because Part 6's production scope is confined to `platodoom/films.py` (with Part 5 modules strictly read-only), changes are decomposed into **six clean, non-overlapping internal modules/sections** inside `platodoom/films.py`, plus **two test modules**.

### Module A: Server-Side Helpers & Deep-Link Plumbing (`platodoom/films.py` Python Core)

| Symbol / Location | Responsibility | Inputs | Outputs / Error Contract |
|---|---|---|---|
| `FilmsLocalServer.__init__` (`~L25849`) | Add optional dependency-injection hook `batch_cooldown_wait_fn: Optional[Callable[..., Any]] = None` (stored as `self._batch_cooldown_wait_fn`), alongside existing `batch_worker_fn` and `drive_sync_fn`. Production always passes `None` (enforcing real `30–60 s` cooldown). | Existing kwargs + `batch_cooldown_wait_fn=None` | Instance attribute `self._batch_cooldown_wait_fn`. |
| `FilmsLocalServer.build_launch_url` (`~L26714`) | Support deep-linking directly into the Batch Backlog workspace (`workspace="batch"` or `"backlog"`). | `workspace: Optional[str]`, `channel_id: Optional[str]` | Normalizes `"backlog"` -> `"batch"`; emits `workspace=batch` param alongside `token` (omitting `channel` param, matching `"image"`/`"voice"`). |
| `_dispatch` `/launch` & `/auth/callback` (`~L26982–27041`) | Preserve `workspace=batch` across bootstrap login cookie minting and OAuth Drive callback redirect. | Query `workspace`/`ws` or OAuth `return_ws` | `302` redirect to `/?workspace=batch` (normalizing `"backlog"` -> `"batch"`). |
| `_enrich_batch_job_outputs_for_ui(job, *, bucket, project_id)` *(NEW helper in `platodoom/films.py`)* | Pure, `0`-network-call enrichment of hydrated display job dict so `COMPLETED` episodes expose directly playable local HTTP 206 media URLs and GCS Console deep links. | `job: Dict[str, Any]`, `bucket: Optional[str]`, `project_id: str` | Returns shallow-copied/mutated display dict. Reads `outputs.web_video_path`, `outputs.master_video_path` or `outputs.master_object_path`, `outputs.poster_path`; sets `outputs.web_video_url`, `outputs.master_video_url`, `outputs.poster_url`, `outputs.playable_url`, `outputs.gcs_console_url`, plus top-level `playable_url`, `poster_url`, `gcs_console_url`. |
| `_parse_optional_numeric(raw, field_name, *, kind)` *(NEW tiny validation helper)* | Fail-fast parser for optional numeric API fields (`cooldown_sec`, `max_zero_progress_sessions`). | `raw: Any`, `field_name: str`, `kind: Literal["float","int"]` | Returns `None` if `raw is None or raw == ""`, parsed `float`/`int` if valid, or raises `FilmsValidationError("INVALID_PARAMETER", ..., status_code=400)`. |

### Module B: Batch Backlog HTTP API Endpoints (`FilmsRequestHandler._dispatch` in `platodoom/films.py`)

| Route & Lines | Responsibility & Exact Behavior | Request Contract | Response & Fail-Fast Error Contract |
|---|---|---|---|
| `GET /api/batch/queue` & `GET /api/batch/status` (`~L29070–29145`) | **Unified Read & Status Endpoint (Single-Scan + Live GCS Overlay + Transient Degradation):**<br>1. If `not gcs_ready`: return existing empty-counts payload plus `gcs_degraded: False`, `gcs_warning: None`, `channels: []`, `filters: { status: "all", channel_id: "all" }`, and `batch_autorun = get_batch_colab_autorun_status()`.<br>2. Parse query params: `queue_kind` (`"episodes"`, `"swap"`, or `None`), `status` / `status_filter` (optional string), `channel_id` / `channel` (optional string), `include_completed` (bool default `True`), `limit` (clamped `[1, 500]`, default `200`), `include_jobs` (bool; default `True` for `/api/batch/queue`, `False` for `/api/batch/status`).<br>3. **Fast path (`/api/batch/status` with `include_jobs=False`):** Call `demand = inspect_queues_demand(gcs)` (`0` `get_json` reads) + `batch_autorun = get_batch_colab_autorun_status(gcs=gcs)`. Return `{ ok: True, gcs_ready: True, gcs_degraded: False, gcs_warning: None, episodes: [], swap: [], counts: { episodes: demand["episodes"], swap: demand["swap"] }, channels: [], filters: { status: "all", channel_id: "all" }, demand, batch_autorun }`.<br>4. **Full path (`/api/batch/queue` or `include_jobs=True`):** Call `listing = list_batch_queue_jobs(gcs, queue_kind=qkind_param, include_completed=inc_completed, limit=limit_int, status_filter=status_param, channel_id=channel_param)` **once**; build `demand` directly from `listing["counts"]`, `listing["any_pending_compile"]`, `listing["any_gpu_demand"]`, `listing["elapsed_ms"]` (zero duplicate GCS list call!). Enrich each job in `episodes` & `swap` with `_enrich_batch_job_outputs_for_ui(...)`. Fetch `batch_autorun = get_batch_colab_autorun_status(gcs=gcs)`. Return `{ ok: True, gcs_ready: True, gcs_degraded: False, gcs_warning: None, episodes, swap, counts, channels, filters, demand, batch_autorun }`.<br>5. **Transient GCS failure catch (`§8`):** Catch `GCSStorageError` *only if* `not isinstance(exc, BatchQueueError)` OR `exc.status_code >= 500` (so 4xx client validation errors like `400 INVALID_STATUS_FILTER` still fail fast!). Never touch `_BATCH_AUTORUN_STATE`; return `200` with `gcs_degraded: True`, `gcs_warning: { code: exc.code, message: exc.message }`, `batch_autorun: get_batch_colab_autorun_status(gcs=None)`, and empty job/count shells. | Query: `?queue_kind=episodes&status=active\|failed\|completed\|all&channel_id=<slug>\|all&limit=200` | `200 OK` JSON (backward-compatible keys `ok`, `gcs_ready`, `episodes`, `swap`, `counts`, `demand`, `batch_autorun` + new `channels`, `filters`, `gcs_degraded`, `gcs_warning`).<br>`400 INVALID_STATUS_FILTER` / `INVALID_QUEUE_KIND` on malformed filters. |
| `POST /api/channels/<cid>/batch/enqueue` (`~L28809–28881`) & `POST /api/batch/enqueue` (`~L29147–29196`) | **Atomic Publish + Enqueue (Draft or Published History):**<br>1. Support `on_duplicate = str(body.get("on_duplicate") or "return").strip().lower()`.<br>2. In `/api/batch/enqueue`, add `episode_id` GCS manifest lookup (`channels/{cid}/episodes/{ep_id}/episode.json`, raising `404 EPISODE_NOT_FOUND` if missing) and swap `job_id` lookup for full parity with `/api/channels/<cid>/batch/enqueue`.<br>3. Apply optional `render_profile` alignment ONLY when `body.get("render_profile") or body.get("profile_id")` is explicitly passed (so history enqueue without profile override preserves the published manifest's exact profile & dialogue lock).<br>4. Call `enqueue_studio_episode_job(store, cid, ep_manifest, source="studio", on_duplicate=on_duplicate)` — which checks active duplicates BEFORE publish, auto-assembles dirty Voice Studio dialogue tracks locally, validates assets fail-fast, publishes `episode.json`, and atomically writes `queue/episodes/<id>.json`.<br>5. Attach `demand = inspect_queues_demand(gcs)` and `batch_autorun = get_batch_colab_autorun_status(gcs=gcs)` to the JSON response. | Body (draft): `{ episode, render_profile?, steps?, on_duplicate? }`<br>Body (history): `{ episode_id, on_duplicate? }` | `200 OK`: `{ ok, already_queued, duplicate, batch_job_id, queue_kind, state, channel_id, episode_id, queue_position, fifo_position, message, job, demand, batch_autorun }`.<br>`400` fail-fast on `DIALOGUE_EXCEEDS_CLIP_WINDOW`, `MISSING_ASSET`, `DIALOGUE_SPEAKER_NOT_IN_CLIP`, etc. (`0` GCS writes).<br>`404 EPISODE_NOT_FOUND`.<br>`409 DUPLICATE_ACTIVE_JOB` (only when `on_duplicate="raise"`). |
| `POST /api/batch/jobs/<id>/cancel` & `/retry` (`~L29197–29220`) | **Per-Item Queue Mutations (`EC-10`, `EC-11`):**<br>- `cancel`: `cancel_batch_job(gcs, bj_id, queue_kind=qkind_hint)` + attach `demand` & `batch_autorun = get_batch_colab_autorun_status(gcs=gcs)`.<br>- `retry`: `retry_batch_job(gcs, bj_id, queue_kind=qkind_hint, reset_checkpoints=bool(body.get("reset_checkpoints", False)), channel_store=owner._get_channel_store(), validate_assets=True)` + attach `demand` & `batch_autorun`. | Body: `{ queue_kind?, reset_checkpoints? }` | `200 OK`: `{ ok, batch_job_id, queue_kind, job, queue_position?, demand, batch_autorun }`.<br>`400 MISSING_ASSET` / `MISSING_JOB_MANIFEST`, `404 BATCH_JOB_NOT_FOUND`, `409 CANNOT_CANCEL_COMPLETED_JOB` / `INVALID_RETRY_STATE` / `DUPLICATE_ACTIVE_JOB`. |
| `POST /api/batch/launch` (`~L29222–29237`) | **Conditional Batch Launcher with Auto-Continue Wiring (`§7.2 #4`, `EC-01`, `EC-14`):**<br>Forward `auto_continue=bool(body.get("auto_continue", False))`, optional `cooldown_sec` (parsed float), optional `max_zero_progress_sessions` (parsed int), and `cooldown_wait_fn=owner._batch_cooldown_wait_fn` into `launch_conditional_batch_on_colab(...)`. | Body: `{ mode: "autorun"\|"open_tab", queue_kind?: "episodes"\|"swap"\|"all", auto_continue?: bool, headless?: bool, cooldown_sec?: number, max_zero_progress_sessions?: int }` | `200 OK`: `{ ok, mode, noop, already_running, remote_active?, auto_continue?, cooldown_sec?, launched, staged, colab_url?, download_url?, demand, message, batch_autorun }`.<br>`400`/`401` `DRIVE_AUTH_REQUIRED` on manual `open_tab` without Drive OAuth. |
| `POST /api/batch/auto-continue` *(NEW route adjacent to `/api/batch/stop` at `~L29247`)* | **Live Auto-Continue Arm/Disarm (`§7.2 #4`):**<br>Calls `set_batch_colab_auto_continue(enabled, queue_kind=qkind)`. When GCS is ready, attempts to overlay live GCS progress (`get_batch_colab_autorun_status(gcs=owner._get_gcs_store())`) inside a narrow `GCSStorageError` guard so disarming always succeeds in `< 50 ms` even if GCS is transiently slow. | Body: `{ auto_continue: bool, queue_kind?: "episodes"\|"swap"\|"all" }` (accepts `enabled` alias) | `200 OK`: `{ ok: True, auto_continue: bool, batch_autorun }`.<br>`400 INVALID_QUEUE_KIND`. |
| `POST /api/batch/stop` (`~L29239–29247`) | **Clean Stop & Auto-Continue Disarm (`EC-09`):**<br>Calls `stop_batch_colab_autorun(queue_kind=qkind_stop, wait_sec=1.0)`. Preserves all GCS checkpoints & queued jobs; guarantees `auto_continue === False`. | Body: `{ queue_kind?: "episodes"\|"swap"\|"all" }` | `200 OK`: `{ ok: True, batch_autorun }`. |

### Module C: Persistent Global Backlog Indicator & Workspace Routing (`_render_studio_html` in `platodoom/films.py`)

> **FS-034 & `test_batch_architecture_and_ui.py` Non-Regression Naming Contract:**
> NEVER use any retired identifier: `batchQueuePanel`, `batchQueueTopBtn`, `batchQueueHeroBtn`, `kcAddToBatchBtn`, `swapAddToBatchBtn`, `batchOpenColabBtn`, `batchAutorunColabBtn`, `batchConnectDriveColabBtn`, `refreshBatchQueue`, `enqueueKcEpisodeToBatch`, `enqueueSwapJobToBatch`. All FS-044 identifiers use the canonical `BatchBacklog` / `bb*` / `kcPublishQueueBtn` namespace below.

| Element / JS Function | Location & Responsibility | State / Event Contract |
|---|---|---|
| `#wsTabBatchBacklog` + `#wsBatchBacklogBadge` (`~L6347`) | Persistent 5th top-level workspace tab in `<div class="ws-tabs" role="tablist">`. Displays `Batch Backlog` and live badge showing waiting (`queued_count`) and actively rendering (`active_leased_count`) episodes across all channels from any Studio tab. | `data-ws="batch"`, `role="tab"`, `aria-selected`. Badge carries `data-queued-count`, `data-running-count`, `data-active-count`, class `.has-queued` / `.is-running`. Text format: when `running > 0` -> `"${running} running · ${queued} queued"` (or `"${running} running"` if `queued === 0`); when `running === 0` -> `"${queued}"`. |
| `setStudioWorkspace(mode)` (`~L11837–11879`) | Recognizes `"batch"` and `"backlog"` -> `kcState.activeWorkspace = "batch"`. Shows `#batchBacklogView` (`display: flex`), hides other 4 workspace views, updates `aria-selected` & `.active` on `#wsTabBatchBacklog`, pauses Image/Voice polling when leaving them, calls `enterBatchBacklogWorkspace()` on entry and `pauseBatchBacklogPolling()` on exit. | Switches cleanly between all 5 tabs (`refs`, `knightcore`, `image`, `voice`, `batch`) without breaking existing tab tests (`test_fs042_part2_custom_clip_builder_ui.py`). |
| Startup URL Param & `loadStatus()` Hook (`~L8740`, `~L25084–25140`) | Recognize `initialWsParam === "batch" \|\| initialWsParam === "backlog"` -> `setStudioWorkspace("batch")` (and preserve `/?workspace=batch` in `cleanUrlAfterNotice`). Immediately after `loadStatus()` confirms `st.gcs_ready`, kick off `pollBatchBacklogBadge()` and start the gentle `15 s` background badge timer (visible tabs only, paused automatically while on the `batch` workspace where active polling runs). | Ensures fresh browser opens and Studio restarts (`EC-13`) immediately show true live GCS `Queued`/`Running` counts on the global badge. |

### Module D: One-Click Cross-Channel Episode Queueing (`§7.1`)

| Element / JS Function | Location & Responsibility | Input / Output / UX Contract |
|---|---|---|
| `#kcPublishQueueBtn` (`~L7190` in `.approve-bar`) | Primary button **"Publish & Add to Batch Queue"** placed right after `#kcPublishBtn` and before `#kcOpenColabTabBtn` / `#kcAutorunColabBtn`. Styled distinctively (e.g., `btn-amber` or `btn-batch-queue`) so it stands out alongside single-episode controls. | Managed in `updateKcApproveBar()`: disabled when `!hasClips \|\| kcState.compiling \|\| kcState.colabLaunching \|\| kcState.batchQueueing`. Text changes to `"Validating & Queueing..."` while in-flight. |
| `publishAndEnqueueEpisode()` *(NEW JS async function)* | 1. Guards `kcState.draft` and sets `kcState.batchQueueing = true; updateKcApproveBar();`.<br>2. Runs canonical preflight sync identical to `#kcPublishBtn`: `syncDraftPromptsForProfile(kcState.profileId)`, `syncKcDraftAssetsAndMusic()`, `syncKcDraftDialogueMode()`, `syncKcDraftMetadata()`, watermark config (`watermark_enabled`, `post_processing.watermark`).<br>3. `POST /api/channels/<cid>/batch/enqueue` with `{ episode: kcState.draft, render_profile: kcState.profileId, steps: (p.isBaseZeroLora ? normalizeBaseStepsJS(kcState.baseSteps) : undefined) }`.<br>4. **Fail-fast error handling (`EC-04`):** On non-2xx error (`DIALOGUE_EXCEEDS_CLIP_WINDOW`, `MISSING_ASSET`, etc.), displays `showAlert(err.message, "error", { persistent: true })` without navigating away, without launching Colab, and without mutating GCS/queue.<br>5. **Success / Idempotent Duplicate (`EC-02`, `EC-03`):** Immediately updates global badge via `applyBatchBacklogDemandSnapshot(res.demand, res.batch_autorun)`. Formats confirmation:<br>   - New enqueue: `Queued #${pos} in Batch Backlog — ${cid}` (`kind: "success"`)<br>   - Duplicate active: `Already in Batch Backlog (#${pos}, ${state}) — ${cid}` (`kind: "info"`)<br>   Displays via `showAlert(msg, kind, { actionLabel: "Open Batch Backlog", onAction: () => { clearAlert(); setStudioWorkspace("batch"); } })` — non-blocking, stays in Episode Studio, launches `0` Colab tabs/runs! Refreshes channel history via `await loadKnightcoreChannel(kcState.channelId)` (preserving current draft so user sees published record or can click Reset Draft / switch channel immediately). | Non-blocking authoring continuity; updates `#wsBatchBacklogBadge` immediately; `0` Colab boots. |
| `enqueuePublishedHistoryEpisode(ep, btnEl)` & button in `renderKcEpisodes()` (`~L15035`) | Adds `<button type="button" class="btn-xs btn-amber" data-action="enqueue-history-episode" data-episode-id="...">Add to Batch Queue</button>` to every episode row in `renderKcEpisodes()`. Posts `{ episode_id: ep.episode_id }` (NO `render_profile` override!) to `POST /api/channels/<cid>/batch/enqueue`. | Disables only `btnEl` while in-flight; updates global badge immediately from `res.demand`; displays same queue-position / duplicate-enqueue confirmation toast with `Open Batch Backlog` action button; fails fast with actionable error on missing GCS assets. |

### Module E: Unified Cross-Channel Batch Backlog Control Surface (`#batchBacklogView`, `§7.2`)

#### E.1 Client State Model (`const bbState`)
```js
const BB_PAGE_SIZE = 25;
const bbState = {
  loaded: false,
  loading: false,
  reqSeq: 0,
  statusFilter: "all",       // "active" | "failed" | "completed" | "all"
  channelFilter: "all",      // "all" | <channel_id>
  page: 1,
  counts: { queued_count: 0, active_leased_count: 0, failed_count: 0, completed_count: 0, cancelled_count: 0, eligible_gpu_count: 0, pending_compile_count: 0 },
  channels: [],              // distinct channel_ids across backlog + known Ref2VA channels
  episodes: [],              // current filtered list from server
  lastGoodEpisodes: [],      // retained on transient GCS read warning
  autorun: null,             // latest batch_autorun snapshot from server
  autoContinue: false,       // UI checkbox state, synced with active supervisor
  gcsWarning: null,          // null | { code, message }
  expandedVideoJobIds: new Set(), // inline <video> preview toggles on COMPLETED rows
  launching: false,
  stopping: false,
  mutatingJobIds: new Set(), // per-row Cancel / Retry lock
  viewPollTimer: null,
  badgePollTimer: null,
};
```

#### E.2 DOM Layout Blueprint (`<section id="batchBacklogView">` before `</main>` at `~L8100`)
1. **Header & Summary Bar (`.bb-summary-bar`):**
   - 4 metric tiles: **Queued** (`#bbCountQueued`), **Running** (`#bbCountRunning`), **Failed** (`#bbCountFailed`), **Completed** (`#bbCountCompleted`) — always displaying unfiltered cross-channel totals (`counts.episodes.queued_count + pending_compile_count`, `active_leased_count`, `failed_count`, `completed_count`).
   - Live **Worker State Pill** (`#bbWorkerStatePill` with `data-worker-state`), mapped deterministically via `resolveBatchWorkerUiState(autorun)`:
     - `LAUNCHING_SESSION` -> `"Booting Colab"`
     - `DRAINING_ACTIVE` -> `"Draining"`
     - `COOLDOWN` -> `"Cooling Down for Next Session"`
     - `HALTED_CIRCUIT_OPEN` or `circuit_open === true` -> `"Halted — Circuit Breaker"`
     - `state === "stopping"` -> `"Stopping"`
     - `STOPPED_BY_USER` -> `"Stopped"`
     - `PAUSED_BACKLOG_REMAINING` -> `"Paused (Backlog Remaining)"`
     - `!active && remote_active_job != null` -> `"Draining"` (with sub-tag `"Remote Colab Worker"`)
     - `IDLE` / `COMPLETED_EMPTY` / default -> `"Idle"`
2. **Transient GCS Warning Banner (`#bbGcsWarningBanner`, hidden unless `bbState.gcsWarning`):**
   - Displays `GCS Sync Warning (<code/>): <message> — local supervisor state remains intact.` without wiping `bbState.autorun` or `bbState.lastGoodEpisodes`.
3. **Execution Controls Bar (`.bb-controls-bar`):**
   - `#batchBacklogStartBtn`: **"Start Backlog Auto-Run ▶"** — calls `startBatchBacklogAutorun()`. Disabled while `bbState.launching` or supervisor actively running (`LAUNCHING_SESSION`/`DRAINING_ACTIVE`/`COOLDOWN`). Note: remains clickable when `0` queued so clicking explicitly exercises `EC-01` empty-queue refusal via server `noop: true` with clear notice and `0` Colab launches!
   - `<label class="bb-autocontinue-toggle"><input id="batchBacklogAutoContinueCheck" type="checkbox"> Auto-Continue Across Sessions Until Empty</label>` — calls `toggleBatchBacklogAutoContinue(checked)`.
   - `#batchBacklogOpenColabBtn`: **"Open Batch Notebook in Colab ↗"** — manual mode (`open_tab`), synchronously pre-opens `about:blank` tab inside click gesture, posts `POST /api/batch/launch { mode: "open_tab", queue_kind: "episodes" }`, handles `noop` cleanly (closes blank tab + shows empty-queue notice), hands off URL via `openColabTabWithFallback()`, and prompts Google Drive connect on `DRIVE_AUTH_REQUIRED` (matching `launchKcColabRun`).
   - `#batchBacklogStopBtn`: **"Stop Backlog Runner"** (`btn-danger`) — calls `stopBatchBacklogRunner()`. Enabled whenever supervisor is active, cooling down, launching, or `auto_continue` is armed.
   - `#batchBacklogRefreshBtn`: **"Refresh"** — triggers immediate `loadBatchBacklog({ manual: true })`.
4. **Active Render Telemetry Card (`#bbTelemetryCard`, visible whenever draining, launching, cooling down, circuit breaker open, stopping, or `remote_active_job` active):**
   - Shows:
     - Session tag (`Session #${session_number}` when `>= 1`; or `Remote Session` when `remote_active_job` without local supervisor)
     - Current channel badge (`active_channel_id`) + episode ID & resolved title (`active_episode_id`)
     - Clip progress (`Clip ${active_clip_index} / ${active_clip_total}`) + thin progress bar
     - Elapsed vs 10-hour soft limit (`${fmtElapsedHM(session_elapsed_sec)} / ${fmtElapsedHM(session_soft_limit_sec || 36000)}`)
     - Cumulative episodes completed (`Episodes completed: ${cumulative_episodes_completed}`) + clips rendered
     - Cooldown countdown when `supervisor_state === "COOLDOWN"` (`Cooling down — next session in ${Math.ceil(cooldown_remaining_sec)}s`)
     - **Circuit Breaker Diagnostic Panel (`#bbCircuitBreakerBox`):** shown when `circuit_open || supervisor_state === "HALTED_CIRCUIT_OPEN"`, displaying `BATCH_AUTOCONTINUE_CIRCUIT_OPEN`, `circuit_reason`, `consecutive_zero_progress / max_zero_progress_sessions`, and a bulleted list of `last_failures` (last 3 causes).
5. **Filter Bar (`.bb-filter-bar`):**
   - Status filter segmented buttons (`#bbStatusFilterGroup`): `All` (`data-bb-status="all"`), `Active` (`data-bb-status="active"`), `Failed` (`data-bb-status="failed"`), `Completed` (`data-bb-status="completed"`).
   - Channel filter dropdown (`#bbChannelFilterSelect`): `All Channels` (`value="all"`) + sorted distinct channels from `bbState.channels`.
   - Count summary (`#bbListCountTag`): e.g. `Showing 1–25 of 200 items`.
6. **Paginated FIFO Backlog List (`#bbJobsList`) & Pagination Controls (`#bbPaginationBar`):**
   - Renders `slice((page - 1) * BB_PAGE_SIZE, page * BB_PAGE_SIZE)` cleanly using `document.createElement` + `textContent` (zero raw HTML interpolation -> zero XSS risk!).
   - Each job row (`.bb-job-row[data-batch-job-id][data-job-state][data-channel-id]`):
     - **Order / Time cell:** `#${job.queue_position}` for active/queued jobs, or formatted terminal timestamp (`fmtDate(job.completed_at || job.updated_at)`) for `COMPLETED`/`FAILED`/`CANCELLED`.
     - **Channel & Identity cell:** Channel badge (`.bb-channel-badge`), Episode ID (`job.episode_id || job.target_id`), Title (`job.title`), truncated summary if distinct.
     - **Spec & Badges cell:** `${clipCount} clip${clipCount === 1 ? "" : "s"} · ${durSec.toFixed(1)}s`, Render Profile pill (`job.render_profile_id`), and explicit violet **`Audio-Guided Dialogue Lock`** badge (`[data-bb-dialogue-lock="true"]`) whenever `Boolean(job.dialogue_lock_active)`.
     - **Lifecycle State & Diagnostics/Output cell:**
       - Human-readable status badge (`Queued`, `Running` + `Clip k / N`, `Completed`, `Failed`, `Cancelled`).
       - If `FAILED`: visible error diagnostic block showing `[${job.error.code}] ${job.error.message}`.
       - If `COMPLETED`: clickable **Preview Video** toggle (mounts `<video controls preload="metadata" src="playable_url" poster="poster_url">` inline cleanly via `/api/files/<id>/media`), direct **Open MP4 ↗** link, and **GCS ↗** link when available.
     - **Row Actions cell:**
       - For `QUEUED` / `PENDING_COMPILE`: **Cancel** button (`data-action="bb-cancel-job"`), calls `cancelBatchBacklogJob(job.batch_job_id)`.
       - For `FAILED` / `CANCELLED`: **Retry** button (`data-action="bb-retry-job"`), calls `retryBatchBacklogJob(job.batch_job_id)`.
   - Pagination bar (`#bbPaginationBar`, visible whenever `totalPages > 1`): **Prev** (`#bbPagePrevBtn`), `Page X / Y` (`#bbPageIndicator`), **Next** (`#bbPageNextBtn`).

### Module F: Episode Studio Clip Card Voice & Dialogue UI Declutter (`§7.4`, `EC-15`, `EC-16`)

| Location in `platodoom/films.py` | Required Change | Invariant / Test Alignment |
|---|---|---|
| `kcState` (`~L11555`) | Add `openLegacyTimbreClipIds: new Set()`. Clear it in `kcResetDraftBtn` (`~L19105`) and `loadKnightcoreChannel(..., { clearDraft: true })` (`~L17553`). | Preserves explicit expand/collapse across `renderKcDraft()` redraws without leaking across drafts/channels. |
| `attachTakeToClipDialogueTrackJS` (`~L11446`) | Whenever a Voice Studio dialogue line is attached to a clip, clear `kcState.attachingVoiceClipIndex = null` and `kcState.openLegacyTimbreClipIds.delete(Number(clip.clip_index))`. | Guarantees any open legacy disclosure closes immediately on entering `Audio-Guided Dialogue Lock Active`. |
| `updateClipGuardChips(guardsEl, clip)` (`~L15620–15636`) | Keep error chips when `g.dialogueLocked && g.dialogueLockErrors.length > 0`. **Remove** the duplicate positive chip `"Audio-Guided Dialogue Lock OK"` so the card shows the canonical `Audio-Guided Dialogue Lock Active` badge once in the Dialogue Track header instead of repeating it. | Satisfies `§7.4 #3` ("without duplicating redundant status chips repeating the same locked state multiple times on the same card"). |
| `renderClipDialogueTrackEditorJS` (`~L16045–16062`) | Keep `<details class="kc-dialogue-track-box" data-clip-dialogue-editor="${clip.clip_index}">` collapsed when `0` lines (unless user toggled open) and open when `dtLocked`. Keep canonical `<span class="kc-dt-lock-badge" data-audio-guided-lock-badge="${clip.clip_index}">Audio-Guided Dialogue Lock Active</span>`. Remove redundant right-side text `"Legacy <Audio> bypassed · 48 kHz master"` when locked (show concise `"Expand to add Voice Studio dialogue"` only when `!dtLocked`). Keep single-row `.kc-dt-add-bar` (`Speaker` -> `Voice` -> `Pick Existing Take` / `Generate Line Inline`), Assemble & Preview, Visual Timeline Fit Bar, and 1-Click Resize Clip to Fit 100% intact. | Preserves `tests/test_fs043_part3_studio_dialogue_bridge_ui.py:1777` (`.locator("summary").click()`) and `:1800` (`[data-audio-guided-lock-badge="1"]`). |
| `renderKcDraft()` clip card toggle (`~L17033`) | Keep `data-clip-dialogue-toggle` auto-locked (`checked = true; disabled = true`) when `isClipDialogueLocked`, using concise text `"Dialogue ON"` (with descriptive tooltip) rather than repeating `"Audio-Guided"` a second time. | Keeps clip header clean while preserving toggle lock invariant. |
| `renderKcDraft()` legacy voice controls (`~L17266–17486`) | **CRITICAL DECLUTTER (`§7.4 #1–2`, `EC-15`, `EC-16`):**<br>1. **Delete** the top-level legacy voice pills loop in `.ref-pills` (`L17266–17297`), the top-level `+ Attach Voice` button (`L17308–17321`), and the separate top-level `if (kcState.attachingVoiceClipIndex === clip.clip_index)` bottom `Attach Voice & Re-Compact` bar (`L17386–17486`).<br>2. **When `isClipDialogueLocked === true` (`>= 1` Voice Studio line attached):** Render **NOTHING** for legacy `<Audio 1..3>` voice-timbre controls (zero `+ Attach Voice` button, zero `Attach Voice & Re-Compact` bar, zero legacy disclosure — completely absent from DOM and invisible!). Clear `kcState.attachingVoiceClipIndex` if set.<br>3. **When `isClipDialogueLocked === false` (`0` Voice Studio lines attached):** Immediately below `renderClipDialogueTrackEditorJS(...)`, render ONE discreet, collapsed-by-default `<details class="kc-legacy-timbre-disclosure" data-legacy-timbre-disclosure="${clip.clip_index}">`:<br>   - `<summary class="kc-legacy-timbre-summary">Legacy Timbre Reference (Advanced)</summary>` (+ subtle `(N attached)` count pill ONLY when `(clip.voice_references || []).length > 0`).<br>   - `open` defaults strictly to `false` (`kcState.openLegacyTimbreClipIds.has(Number(clip.clip_index))`), synced on `toggle` event.<br>   - Inside `<details>` body: render any attached `<Audio 1..3>` voice pills (with `×` detach button) and the compact inline legacy attach row (`voice` `<select>`, `target` `<select>`, `language` `<select>`, and `Attach Voice & Re-Compact` button `data-action="attach-legacy-voice-submit"` — retaining 100% legacy backward compatibility when explicitly opened!). | Zero competing legacy controls when locked (`EC-15`); uncluttered top-level card with collapsed opt-in disclosure when unlocked (`EC-16`); keeps compact per-character `Voice:` dropdown (`createInlineCharVoiceBadgeJS`) on character pills (`L17247–17249`) untouched. |

### Module G: Verification & Compatibility Test Suites

| File | Responsibility | Key Assertions |
|---|---|---|
| `tests/test_fs043_part3_studio_dialogue_bridge_ui.py` (`L1801`) | Update superseded FS-043 assertion in lockstep with FS-044 `§7.4` / `EC-15`. | Change line `1801` from asserting `button[data-action="attach-legacy-voice"].is_disabled()` to asserting `button[data-action="attach-legacy-voice"]`, `[data-legacy-timbre-disclosure="1"]`, and `button[data-action="attach-legacy-voice-submit"]` have `count() == 0` (completely hidden/absent) when `Audio-Guided Dialogue Lock Active` is engaged! |
| `tests/test_fs044_part6_studio_backlog_and_dialogue_ui.py` *(NEW)* | Full live runtime verification suite (real loopback `FilmsLocalServer` + real linearizable HTTP fake GCS server + real FFmpeg dialogue assembly + `node --check` + real headless Playwright Chromium browser) verifying every Part 6 acceptance criterion. | Covers:<br>1. `node --check` (`0` JS syntax errors) + FS-034 banned-symbol audit.<br>2. HTTP API tests: `GET /api/batch/queue` (single-scan, `status` & `channel_id` filters, 400 on invalid status, playable `/api/files/<id>/media` output URLs, transient `GCSStorageError` graceful degradation keeping live `batch_autorun` intact), `GET /api/batch/status`, `POST /api/channels/<id>/batch/enqueue` & `/api/batch/enqueue` (dirty FFmpeg auto-assembly, fail-fast `DIALOGUE_EXCEEDS_CLIP_WINDOW` / `MISSING_ASSET` with `0` GCS writes, idempotent duplicate `already_queued=True`, published history `episode_id` enqueue), `POST /api/batch/jobs/<id>/(cancel\|retry)` (asset re-validation on retry), `POST /api/batch/launch` (`auto_continue`, empty noop `0` launches, duplicate rapid start idempotency), `POST /api/batch/auto-continue` (live disarm waking `COOLDOWN`), `POST /api/batch/stop`, and `workspace=batch` deep link.<br>3. Live Playwright Chromium E2E (`0` console errors, `0` page errors, `0` horizontal overflow):<br>   - Cross-channel authoring & **Publish & Add to Batch Queue** across 2 distinct channels (`red-blue-surrealism` with Voice Studio dialogue + `knightcore` non-verbal) -> non-blocking toast with exact `#1`/`#2` position, immediate global `#wsBatchBacklogBadge` increment, `0` Colab launches, duplicate enqueue feedback, and published episode history **Add to Batch Queue**.<br>   - Unified **Batch Backlog** view: Summary Bar (`Queued`/`Running`/`Failed`/`Completed` + live Worker State pill), Active Render Telemetry (`channel`, `episode`, `Clip k / N`, elapsed vs `10h`, `Session #M`), Status (`Active`/`Failed`/`Completed`/`All`) and Channel filters, **200-item / 20+-channel pagination** (`BB_PAGE_SIZE=25`, smooth page navigation, `scrollWidth <= innerWidth`), per-item **Cancel** & **Retry**, `COMPLETED` playable `<video>` preview + GCS link, **Empty-queue Start refusal** (`0` launches), **Auto-Continue toggle** + simulated `session_soft_limit` handoff + **Stop Backlog Runner** disarm, **Circuit Breaker banner** (`BATCH_AUTOCONTINUE_CIRCUIT_OPEN` + 3 failure causes), **Studio restart mid-drain** (`EC-13` remote worker telemetry without duplicate launch), and transient GCS warning banner keeping supervisor state intact.<br>   - Clip Card Voice & Dialogue UI Declutter (`EC-15` / `EC-16`): unlocked clip shows `Dialogue Track (Voice Studio)` cleanly with legacy `<Audio 1..3>` collapsed behind *"Legacy Timbre Reference (Advanced)"* until clicked open; attaching a Voice Studio take completely hides legacy `+ Attach Voice`, bottom `Attach Voice & Re-Compact` bar, and legacy disclosure (`count() == 0`), removes redundant locked-state chips, preserves per-character `Voice:` dropdown, **Assemble & Preview**, **Visual Timeline Fit Bar**, **1-Click Resize Clip to Fit**, and **Publish & Add to Batch Queue** with `0` console errors. |

---

## 3. Dependency Graph & Execution DAG

### 3.1 Module Dependency Graph

```mermaid
graph TD
  RO1["Read-Only: platodoom/batch_queue.py"]
  RO2["Read-Only: platodoom/films_colab.py"]
  RO3["Read-Only: platodoom/channels.py"]

  M_A["Module A: FilmsLocalServer hooks,\noutput URL enricher & deep-link routing"]
  M_B["Module B: /api/batch/* HTTP API upgrades\n(queue, status, enqueue, cancel, retry, launch, auto-continue, stop)"]
  M_C["Module C: Top-Nav #wsTabBatchBacklog,\n#wsBatchBacklogBadge & workspace routing"]
  M_D["Module D: Episode Authoring #kcPublishQueueBtn\n& History Add to Batch Queue"]
  M_E["Module E: #batchBacklogView HTML/CSS/JS\n(Summary, Telemetry, Controls, Filters, Pagination)"]
  M_F["Module F: Clip Card Voice & Dialogue UI Declutter\n(EC-15 hide locked / EC-16 collapsed Advanced)"]

  T1["Test Alignment: test_fs043_part3_studio_dialogue_bridge_ui.py:L1801"]
  T2["New Suite: test_fs044_part6_studio_backlog_and_dialogue_ui.py"]
  V1["Static Gate: node --check & FS-034 banned-symbol check"]
  V2["Regression Gate: pytest (FS-034, batch, FS-042, FS-043, FS-044 Part 6)"]
  V3["Live Visual Gate: Playwright MCP snapshot/screenshot & 0 console errors"]

  RO1 --> M_A
  RO1 --> M_B
  RO2 --> M_B
  RO3 --> M_B
  M_A --> M_B

  M_B --> M_C
  M_B --> M_D
  M_B --> M_E
  M_C --> M_D
  M_C --> M_E

  M_C --> V1
  M_D --> V1
  M_E --> V1
  M_F --> V1

  M_F --> T1
  M_B --> T2
  M_C --> T2
  M_D --> T2
  M_E --> T2
  M_F --> T2

  V1 --> V2
  T1 --> V2
  T2 --> V2
  V2 --> V3
```

### 3.2 Stage 3 Execution DAG (Sequential Phases vs. Independent Work Units)

Because `platodoom/films.py` is a single file owned exclusively by `architecture-implementer`, edits inside `platodoom/films.py` execute in strict topological phases (API contract before UI callers), while independent UI modules (`Module D`, `Module E`, `Module F`) are decoupled cleanly so each can be implemented and validated without cross-module coupling:

1. **Phase 1 — Backend HTTP API & Deep-Link Plumbing (`Sequential`, `platodoom/films.py` Python section):**
   - Implement **Module A** (`batch_cooldown_wait_fn` hook, `workspace="batch"` in `build_launch_url`/`/launch`/`/auth/callback`, `_enrich_batch_job_outputs_for_ui`, `_parse_optional_numeric`).
   - Implement **Module B** (`GET /api/batch/queue` & `/api/batch/status` single-scan + filters + GCS overlay + transient degradation, `POST /api/channels/<id>/batch/enqueue` & `/api/batch/enqueue` parity + `on_duplicate`, `POST /api/batch/jobs/<id>/retry` `channel_store` wiring, `POST /api/batch/launch` `auto_continue` + `cooldown_wait_fn` forwarding, NEW `POST /api/batch/auto-continue`).
   - *Immediate sanity checkpoint:* run `pytest tests/test_batch_architecture_and_ui.py -q` to verify zero API regressions before editing HTML/CSS/JS.

2. **Phase 2 — Studio HTML/CSS/JS Implementation (`platodoom/films.py` `_render_studio_html`):**
   - **Step 2.1 (Foundation — Module C):** Add `#wsTabBatchBacklog` + `#wsBatchBacklogBadge` markup & CSS, update `setStudioWorkspace("batch")`, wire startup deep-link (`workspace=batch`), and add `pollBatchBacklogBadge()` + `applyBatchBacklogDemandSnapshot()`.
   - **Step 2.2 (Independent UI Slice 1 — Module D):** Add `#kcPublishQueueBtn` in `.approve-bar`, wire `updateKcApproveBar()` & `publishAndEnqueueEpisode()`, and add `Add to Batch Queue` (`enqueuePublishedHistoryEpisode()`) in `renderKcEpisodes()`.
   - **Step 2.3 (Independent UI Slice 2 — Module E):** Add `<section id="batchBacklogView">` HTML, responsive dark-theme Studio CSS matching existing `.panel`/`.meta-chip`/`.btn-*` tokens, and complete `bbState` + polling/rendering/pagination/action/telemetry JS controller.
   - **Step 2.4 (Independent UI Slice 3 — Module F):** Implement clip card voice/dialogue declutter (`openLegacyTimbreClipIds`, complete hiding when `isClipDialogueLocked`, collapsed `<details data-legacy-timbre-disclosure>` when unlocked, redundant chip removal in `updateClipGuardChips` and `renderClipDialogueTrackEditorJS`).
   - *Immediate static checkpoint:* Extract `<script>` from `_render_studio_html("tok", 8765)` and run `node --check` (`0` syntax errors) + verify zero FS-034 banned IDs/symbols leaked!

3. **Phase 3 — Test Alignment & Part 6 Verification Suite (`tests/`):**
   - **Step 3.1 (Independent):** Update `tests/test_fs043_part3_studio_dialogue_bridge_ui.py:1801` to assert legacy `+ Attach Voice` and legacy disclosure are hidden/absent (`count() == 0`) when `Audio-Guided Dialogue Lock Active` is on.
   - **Step 3.2 (Independent):** Author `tests/test_fs044_part6_studio_backlog_and_dialogue_ui.py` covering every API route, FFmpeg dirty-dialogue auto-assembly, fail-fast validation, 200-item/20-channel pagination, Auto-Continue/Cooldown/Circuit-Breaker/Stop/Restart telemetry, and Clip Card Declutter (`EC-15`/`EC-16`) in headless Playwright Chromium.

4. **Phase 4 — End-to-End Runtime & Live Browser Verification (`Sequential Gates`):**
   - **Gate 4.1 (JS Syntax):** `node --check` on extracted Studio JS -> exit code `0`.
   - **Gate 4.2 (Full Regression + Part 6 Pytest Suite):** Run all five suites cleanly:
     - `pytest tests/test_fs044_part6_studio_backlog_and_dialogue_ui.py -v`
     - `pytest tests/test_fs043_part3_studio_dialogue_bridge_ui.py -v`
     - `pytest tests/test_fs042_part2_custom_clip_builder_ui.py -v`
     - `pytest tests/test_batch_architecture_and_ui.py -v`
     - `pytest tests/test_fs034_studio_declutter_and_previews.py -v`
   - **Gate 4.3 (Live Playwright MCP Inspection):** Boot a real local `FilmsLocalServer` (with fake GCS + seeded multi-channel episodes & Voice Studio dialogue clips), navigate via `playwright` MCP (`browser_navigate`, `browser_snapshot`, `browser_console_messages`, `browser_take_screenshot`) to visually inspect:
     1. Episode Studio clip card **unlocked** (collapsed *"Legacy Timbre Reference (Advanced)"* disclosure) and **locked** (zero legacy `+ Attach Voice` or bottom bar visible; clean `Dialogue Track (Voice Studio)` panel),
     2. Clicking **Publish & Add to Batch Queue** across 2 distinct channels and verifying the persistent top-nav `#wsBatchBacklogBadge`,
     3. Switching to **Batch Backlog** (`#batchBacklogView`) and verifying Summary Bar, Active Telemetry / Circuit Breaker rendering, Status/Channel filters, FIFO list badges (`channel`, `clips · duration`, `render profile`, `Audio-Guided Dialogue Lock`), pagination, and **`0` browser console/page errors**.
   - **Gate 4.4 (Boundary Diff Audit):** Confirm `git diff --stat` touches **strictly** `platodoom/films.py`, `tests/test_fs043_part3_studio_dialogue_bridge_ui.py`, and `tests/test_fs044_part6_studio_backlog_and_dialogue_ui.py` (zero modifications to Part 1–5 files).

---

## 4. Objectively Measurable `{correct required outputs}` Checklist for Stage 3 Sign-Off

- [ ] `node --check` passes with `0` errors on `_render_studio_html()` JS.
- [ ] Zero FS-034 retired DOM IDs or JS symbols present (`tests/test_fs034_studio_declutter_and_previews.py` 100% green).
- [ ] `GET /api/batch/queue` performs a single GCS scan (no redundant `inspect_queues_demand` roundtrip), honors `status` & `channel_id` filters, fails fast `400` on invalid status, enriches `COMPLETED` jobs with `/api/files/<id>/media` URLs, overlays live GCS active progress via `get_batch_colab_autorun_status(gcs=gcs)`, and degrades gracefully with `gcs_warning` without resetting supervisor state on transient `GCSStorageError`.
- [ ] `POST /api/batch/launch` forwards `auto_continue`; `POST /api/batch/auto-continue` arms/disarms live (`< 50 ms` wakeup from `COOLDOWN`); `POST /api/batch/jobs/<id>/retry` passes `channel_store=owner._get_channel_store()` for GCS asset re-validation; `POST /api/batch/enqueue` supports `episode_id` history lookup and `on_duplicate`.
- [ ] Authoring & clicking **Publish & Add to Batch Queue** across 2+ channels (and **Add to Batch Queue** on published history) auto-assembles dirty Voice Studio dialogue, fails fast before GCS mutation on overflow/missing asset, shows exact `#N` queue position & duplicate feedback non-blockingly without booting Colab, and updates `#wsBatchBacklogBadge` immediately.
- [ ] Unified **Batch Backlog** view (`#batchBacklogView`) accurately displays Summary Bar, Worker State Pill (`Idle`, `Booting Colab`, `Draining`, `Cooling Down for Next Session`, `Halted — Circuit Breaker`, `Stopping`), Active Render Telemetry (`channel`, `episode`, `Clip k / N`, elapsed vs `10h`, `Session #M`), `BATCH_AUTOCONTINUE_CIRCUIT_OPEN` diagnostics, Status/Channel filters, `200`-item pagination, Cancel/Retry, empty-queue refusal (`0` launches), Auto-Continue toggle, Open Batch Notebook in Colab, Stop Backlog Runner disarm, and Studio-restart remote worker reflection (`EC-13`).
- [ ] Clip card with Voice Studio dialogue active completely hides legacy `+ Attach Voice`, bottom `Attach Voice & Re-Compact` bar, and legacy disclosure (`EC-15`), eliminates redundant locked-state chips, and keeps Assemble & Preview, Timeline Fit Bar, Resize Clip to Fit, and character `Voice:` dropdown working; clip card without Voice Studio dialogue keeps legacy `<Audio 1..3>` collapsed behind *"Legacy Timbre Reference (Advanced)"* until clicked open (`EC-16`).
- [ ] All 5 test suites (`test_fs044_part6_studio_backlog_and_dialogue_ui.py`, `test_fs043_part3_studio_dialogue_bridge_ui.py`, `test_fs042_part2_custom_clip_builder_ui.py`, `test_batch_architecture_and_ui.py`, `test_fs034_studio_declutter_and_previews.py`) pass 100% with `0` browser console or page errors.

