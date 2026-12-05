# System Architecture, Dataflow & Execution DAG — `functional_specification_004.md`

**Run ID:** `20261204T232705-789-ylm1`  
**Authoring Agent:** `architecture-planner`  
**Peer Alignment:** Synchronized with `storage-planner` (`seq=#1`, `wayfinder/20261204T232705-789-ylm1/storage-architecture.md`)  
**Domain Vocabulary:** Aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`)

---

## 1. System Architecture, Dataflow & Project Logic

### 1.1 Architectural Overview & Strict Direct-Run Isolation
The batch rendering architecture extends `platodoom-cli` into a dual-path GPU orchestration system backed by `{GCS Single Source of Truth}` (`gs://<bucket>/`, GCP project `986841091516`) while keeping direct operator workflows 100% isolated from batch queues:

1. **Direct Studio Path (Zero Queueing Delay — Untouched):**
   - Operator clicks **Open in Colab ↗** or **Auto-Run ▶** in `platodoom films`.
   - `platodoom/films_colab.py` (`launch_episode_on_colab`, `launch_swap_on_colab`) stamps and launches one of the three `{Direct Studio Notebook}`s (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `MiniMax_H3_Character_Swap.ipynb`) directly against `channels/<cid>/episodes/<ep_id>/episode.json` or `channels/<cid>/jobs/<job_id>/swap_job.json`.
   - Direct notebooks never read from or mutate `queue/episodes/` or `queue/swap/`.
2. **Automated Warm FIFO Batch Path (Studio Opt-In + Website Submissions):**
   - **Dual Independent Queues:** `gs://<bucket>/queue/episodes/` (drained exclusively by `MiniMax_H3_Episode_Batch.ipynb`) and `gs://<bucket>/queue/swap/` (drained exclusively by `MiniMax_H3_Character_Swap_Batch.ipynb`). Separating Ref2VA from SAM 3.1 + H3 Relay 2.0 eliminates cross-architecture ComfyUI/LoRA reloading (`~3–8 min` saved per consecutive job).
   - **Off-GPU Prompt Compilation (SSH Server Mac):** Website submissions land in `PENDING_COMPILE` and are compiled on the SSH Server Mac via the `google-genai` SDK (`gemini` compiler backend) reusing the single configured Gemini API key (`PLATODOOM_GEMINI_API_KEY` / `GEMINI_API_KEY` / `films.gemini_api_key`) with zero `agy` CLI installation and zero `craft-lookup` probing. Studio-queued jobs from `platodoom films` arrive already compiled via local headless `agy` or Verbatim and enter `QUEUED` directly.
   - **Smart Conditional Launch & Zero-Idle Shutdown:** Both manual triggers (`platodoom films` **"Run Batch"**) and scheduled cron ticks (`platodoom batch run` on the SSH Server Mac) execute a `<= 3 s` covering-index inspection over `queue/episodes/` and `queue/swap/` before touching Selenium/Colab. Only queues with eligible (`QUEUED` or stale-lease reclaimable) jobs boot their corresponding `{FIFO Batch Notebook}`, and each batch notebook invokes `runtime.unassign()` within `<= 30 s` of draining its queue (or reaching its graceful wall-clock soft ceiling between jobs).

```mermaid
flowchart TD
    subgraph Sources["Job Producers"]
        UI["platodoom films Studio UI"]
        WEB["Public TikTok-Style Website (Spec 005)"]
    end

    subgraph DirectPath["Direct Studio Path (Zero Wait)"]
        DLAUNCH["films_colab.launch_episode_on_colab / launch_swap_on_colab"]
        DNB["Direct Studio Notebooks (Episode_Engine / Turbo8 / Character_Swap)"]
    end

    subgraph SSHMac["SSH Server Mac (Off-GPU Control Plane)"]
        GCOMP["platodoom/gemini_compiler.py (Gemini API, zero agy, zero craft-lookup)"]
        ORCH["platodoom/batch_orchestrator.py (fcntl.flock + Conditional Pre-Check + Selenium Monitor)"]
    end

    subgraph GCS["GCS Single Source of Truth (gs://bucket/)"]
        QE["queue/episodes/<batch_job_id>.json + inline bj_* metadata"]
        QS["queue/swap/<batch_job_id>.json + inline bj_* metadata"]
        CH["channels/<cid>/{episodes,jobs}/ manifests + clip_XX.mp4 checkpoints"]
        CAT["feeds/catalog.json + video_meta.json + web_*.mp4 + poster_*.jpg"]
    end

    subgraph ColabPro["Google Colab Pro+ Warm GPU Workers"]
        EBNB["MiniMax_H3_Episode_Batch.ipynb (1x Warm ComfyUI + Ref2VA)"]
        SBNB["MiniMax_H3_Character_Swap_Batch.ipynb (1x Warm ComfyUI + SAM 3.1 + H3 Relay 2.0)"]
    end

    UI -->|"Open in Colab / Auto-Run"| DLAUNCH --> DNB --> CH
    DNB --> CAT

    UI -->|"Add to Batch Queue (Already Compiled)"| QE
    UI -->|"Add to Batch Queue (Already Compiled)"| QS
    UI -->|"Manual Run Batch"| ORCH

    WEB -->|"Submit Raw Job (PENDING_COMPILE)"| QE
    WEB -->|"Submit Raw Swap (PENDING_COMPILE)"| QS

    GCOMP -->|"Sweep PENDING_COMPILE -> Validate -> QUEUED"| QE
    GCOMP -->|"Sweep PENDING_COMPILE -> Validate -> QUEUED"| QS
    ORCH -->|"Step 1: Trigger Compile Sweep"| GCOMP
    ORCH -->|"Step 2: <=3s 2-GET Metadata Pre-Check"| QE
    ORCH -->|"Step 2: <=3s 2-GET Metadata Pre-Check"| QS
    ORCH -->|"Step 3a: Boot ONLY if Episode Queue > 0"| EBNB
    ORCH -->|"Step 3b: Boot ONLY if Swap Queue > 0"| SBNB

    EBNB <-->|"OCC Claim + 60s Heartbeat + Clip Checkpoints"| QE
    EBNB <--> CH
    EBNB -->|"Web Delivery Packaging + CAS Publish + runtime.unassign()"| CAT

    SBNB <-->|"OCC Claim + 60s Heartbeat + SAM Gate"| QS
    SBNB <--> CH
    SBNB -->|"Web Delivery Packaging + CAS Publish + runtime.unassign()"| CAT
```

---

### 1.2 First-Principles Physical & Latency Modeling
Every architectural decision is anchored in empirical physical constraints (`RULE[user_global]`) to guarantee Spec 004 §6 budgets hold at scale:

| Subsystem / Operation | Physical Model & Big-O Bound | Spec Budget | Architectural Design Guarantee |
|---|---|---|---|
| **Conditional Queue Pre-Check** | `2` parallel HTTP `GET` calls (`list_objects("queue/episodes/", delimiter="/")` + `list_objects("queue/swap/", delimiter="/")`). Each call returns up to `1,000` active/recent objects (~`40–120 KiB` JSON) in `100–280 ms` over TLS, plus `O(1)` inline `bj_*` custom metadata inspection (**`0` per-object `get_json` roundtrips**). Terminal jobs older than the active UI window move to `queue/<kind>/archive/<YYYY-MM>/`, excluded by `delimiter="/"`. | `<= 3.0 s`, `0` GPU units when empty | **`~0.25–0.60 s` worst-case** even after `10,000+` historical batch jobs; strictly `O(active_hot_jobs)`. |
| **Atomic FIFO Job Claim** | `1` `get_json` (`~80–150 ms`) + `1` `put_json(..., if_generation_match=gen)` (`~100–200 ms`) on the oldest eligible `<batch_job_id>.json`. On HTTP `412` race loss, advances immediately to next sorted candidate without backoff. | `<= 500 ms` per claim; `0` duplicate claims | **`~180–350 ms`** single-object strong linearizability via GCS generation preconditions + UUID `lease_token` fencing. |
| **SSH Server Mac Gemini Compile** | `1` GCS read of submission/channel manifest (`~150 ms`) + `1` structured JSON call to Gemini text model (`gemini-2.5-flash` default, configurable via `films.gemini_compiler_model`) (~`2.5–8.0 s` for ~`1.5k` input / `600` output tokens) + deterministic schema/asset validation + `2` GCS JSON writes (`manifest` + `QUEUED` transition, `~300 ms`). | Target `<= 15 s`, hard cap `<= 45 s` | **`~3.5–9.5 s` p50/p95**; enforced `http_options.timeout` + wall-clock deadline `<= 45.0 s`; `401`/`402`/`403` aborts immediately via `_classify_gemini_fatal_error` (`0` retries). |
| **Lease Heartbeat & Stale Recovery** | Background daemon thread inside Colab worker renews `heartbeat_at` + `lease_expires_at = now + 900s` every `60 s` via `ifGenerationMatch` + `lease_token` check (`~120 ms` off-GPU-thread I/O). Single 30-step clip takes `~480–540 s` (`8–9 min`); `15 min` (`900 s`) lease spans a full clip even if `1–14` heartbeats jitter, while recovering dead sessions within `<= 15 min`. | Heartbeat `<= 60 s`; stale reclaim `<= 15 min` | Zero false lease steals during heavy GPU diffusion; deterministic head-of-line FIFO recovery on Colab preemption. |
| **Per-Clip Checkpoint Upload** | Each 5.17s `768×1344` / `1344×768` MP4 clip is `~4–10 MiB`. Colab VM runs inside GCP; upload to GCS over Google internal network achieves `50–200 MiB/s` (`~0.15–0.60 s` per clip). | `<= 5.0 s` per clip | Checkpointed synchronously right after FFprobe verification of each clip before starting Clip `k + 1`. |
| **Colab Local NVMe Disk Hygiene** | Colab Pro+ provides `~160–225 GiB` disk; OS + CUDA + ComfyUI + MiniMax-H3 base weights (`~26 GiB`) + LoRAs/SAM (`~6 GiB`) + shared `gcs_cache` (`<= 5 GiB` LRU-bounded) consume `~55–65 GiB`, leaving `> 100 GiB` free. Each job's scratch dir `/content/work/<batch_job_id>/` (`~0.3–2.5 GiB`) is deleted in `try/finally` after GCS verification, plus pre-claim free-space check (`shutil.disk_usage("/content").free >= 15 GiB`, purging oldest `gcs_cache` entries if needed). | `>= 15 GiB` free NVMe across `20+` job batches | Zero `ENOSPC` disk-full crashes across unbounded multi-hour batch drains. |
| **Selenium `runtime.unassign()` Monitor Trap (Root-Cause Fix)** | When a Colab notebook calls `google.colab.runtime.unassign()`, Colab's frontend transitions `kernelState` to `"disconnected"` and renders a `"Runtime disconnected"` status/dialog. Existing `COLAB_DOM_INSPECT_JS` matches `/runtime disconnected/i` inside `dialogErrors`. | `runtime.unassign()` within `<= 30 s` with `0` false failure alerts | Batch notebooks emit `PLATODOOM_BATCH_RECEIPT_JSON:<json>` to stdout immediately before calling `runtime.unassign()`. The batch Selenium monitor checks `combinedOutput` for `PLATODOOM_BATCH_RECEIPT_JSON:` **before** evaluating `dialogErrors`, treating post-receipt `"runtime disconnected"` as verified zero-idle completion (`state="completed"`). |
| **Studio Cold Boot Budget** | `platodoom/films.py` + `platodoom/cli.py` import budget `<= 500 ms`. | `<= 500 ms` cold boot | `platodoom/batch_queue.py` uses 100% Python stdlib; `google.genai` and `selenium` are lazily imported exclusively inside active compile/launch call paths. |

---

### 1.3 End-to-End Lifecycle & State Machine

#### Canonical GCS Queue Layout (Aligned with `storage-planner`)
- **Hot Queue Prefixes (scanned with `delimiter="/"`):**
  - `queue/episodes/<batch_job_id>.json`
  - `queue/swap/<batch_job_id>.json`
- **Cold Archive Prefixes (excluded from hot `delimiter="/"` scans):**
  - `queue/episodes/archive/<YYYY-MM>/<batch_job_id>.json`
  - `queue/swap/archive/<YYYY-MM>/<batch_job_id>.json`
- **Inline GCS Object `metadata` Covering Index (`bj_*` keys written on every `put_json` / `cas_update_json`):**
  - `bj_id`: `<batch_job_id>`
  - `bj_queue`: `"episodes"` | `"swap"`
  - `bj_state`: `"PENDING_COMPILE"` | `"QUEUED"` | `"CLAIMED"` | `"RENDERING"` | `"POST_PROCESSING"` | `"COMPLETED"` | `"FAILED"` | `"CANCELLED"`
  - `bj_queued_at`: ISO-8601 UTC with millisecond/microsecond precision (`YYYY-MM-DDTHH:MM:SS.ffffffZ`, monotonic FIFO sort key; empty string while `PENDING_COMPILE`)
  - `bj_created_at`: ISO-8601 UTC creation timestamp
  - `bj_lease_exp`: Epoch seconds string (`"0"` when unleased)
  - `bj_attempt`: Integer string (`"0"`, `"1"`, `"2"`, `"3"`)
  - `bj_max_attempts`: Integer string (default `"3"`, i.e., initial run + up to `2` transient retries)
  - `bj_channel`: `<channel_id>`
  - `bj_source`: `"studio"` | `"website"`
  - `bj_aspect`: `"9:16"` | `"16:9"`
  - `bj_profile`: `"realism_30step"` | `"turbo_8step"` | `"swap_hero_30step"` | `"swap_turbo_8step"`
  - `bj_exec_mode`: `"full_swap"` | `"mask_preview_only"` | `"episode"`
  - `bj_progress`: Short human-readable stage (`"queued"`, `"clip 2/6"`, `"SAM 3.1 masking"`, `"completed"`, etc.)
  - `bj_error_code`: Machine-readable error code when `FAILED` (`""` otherwise)

#### State Transition Rules
```mermaid
stateDiagram-v2
    [*] --> PENDING_COMPILE: Website submission uploaded (Spec 005)
    [*] --> QUEUED: Studio "Add to Batch Queue" (pre-compiled & GCS-verified)
    PENDING_COMPILE --> QUEUED: SSH Server Mac Gemini API compile + manifest/asset validation
    PENDING_COMPILE --> FAILED: Structural input error or fatal Gemini 401/402/403
    PENDING_COMPILE --> CANCELLED: Operator Cancel
    QUEUED --> CLAIMED: Colab worker atomic OCC claim (oldest queued_at first)
    QUEUED --> CANCELLED: Operator Cancel
    CLAIMED --> RENDERING: Manifest & refs verified on Colab NVMe
    CLAIMED --> QUEUED: Stale lease expired (<=2 transient retries, preserves original queued_at)
    CLAIMED --> FAILED: Structural validation error or attempts >= 3
    CLAIMED --> CANCELLED: Operator Cancel detected at claim/checkpoint boundary
    RENDERING --> POST_PROCESSING: All clips / H3 Relay windows rendered & verified
    RENDERING --> QUEUED: Transient error or stale lease expired (attempt < 3, preserves queued_at; keeps clip_01..clip_k checkpoints)
    RENDERING --> FAILED: SAM_TARGET_NOT_FOUND, structural error, or attempt >= 3
    RENDERING --> CANCELLED: Operator Cancel (skips catalog publish)
    POST_PROCESSING --> COMPLETED: Master + optional CRT watermark + web_*.mp4 + poster_*.jpg + video_meta.json + feeds/catalog.json CAS verified
    POST_PROCESSING --> QUEUED: Transient GCS/FFmpeg I/O failure (attempt < 3, preserves queued_at)
    POST_PROCESSING --> FAILED: Unrecoverable post-processing error or attempt >= 3
    FAILED --> QUEUED: Operator clicks "Retry" in Studio (resets attempt=0, assigns fresh queued_at)
    FAILED --> PENDING_COMPILE: Operator clicks "Retry" on uncompiled website submission
```

#### Critical Ordering & Fencing Invariants
1. **Strict FIFO Preservation Across Auto-Reclaim:** When a Colab session disconnects mid-episode and its `900 s` lease expires, the reclaiming worker increments `attempt_count` (`1 -> 2`, max `3`) while **preserving the original `queued_at` timestamp** so the interrupted job remains at the head of the FIFO queue and resumes immediately from `clip_{k+1}.mp4`. Conversely, an explicit operator **Retry** on a terminal `FAILED` job resets `attempt_count = 0` and stamps a new `queued_at = now_utc` (tail of FIFO).
2. **Zombie-Worker Lease Token Fencing:** Every claim generates a fresh `lease_token = uuid4().hex` stored inside the job JSON. Heartbeat renewals, progress updates, and state transitions verify **both** GCS `ifGenerationMatch` AND `doc["lease"]["lease_token"] == worker_lease_token`. If a paused/network-partitioned Colab VM wakes up after another worker reclaimed its expired lease, its next heartbeat/checkpoint immediately sees a generation/token mismatch, aborts local rendering of that job cleanly, purges scratch files, and never overwrites the new worker's state or double-publishes to `feeds/catalog.json`.
3. **Mid-Batch Cancellation Gate:** Right before `POST_PROCESSING` / `package_rendered_video_for_web` (and inside every `60 s` heartbeat response), the worker inspects `doc["state"]` / `doc.get("cancel_requested")`. If `state == "CANCELLED"` or `cancel_requested == True`, the worker immediately halts work on that job, skips `feeds/catalog.json` publication, finalizes `state = "CANCELLED"`, cleans NVMe scratch, and advances to the next FIFO job.

---

## 2. Discrete Modules & Function Responsibilities

### 2.1 Modified Core Configuration & Storage Modules

#### A. `platodoom/config.py`
- **Responsibility:** Extend `DEFAULT_USER_CONFIG_SCHEMA` with a backward-compatible `"batch"` configuration block (merged cleanly for existing `~/.platodoom/config.json` files) and allow environment overrides on the SSH Server Mac without code changes.
- **Schema Addition (`DEFAULT_USER_CONFIG_SCHEMA["batch"]`):**
  ```python
  "batch": {
      "lease_ttl_sec": 900,                  # 15 min stale-lease reclamation window
      "heartbeat_interval_sec": 60,          # <= 60 s heartbeat renewal
      "max_transient_retries": 2,            # 2 automatic retries = 3 total attempts
      "session_soft_limit_sec": 36000,       # 10h graceful wall-clock stop before Colab ~12h hard kill
      "nvme_min_free_gb": 15.0,              # >= 15 GiB free NVMe invariant
      "compile_timeout_sec": 45.0,           # Hard <= 45 s Gemini compile timeout
      "gemini_compiler_model": "gemini-2.5-flash",
      "archive_completed_after_hours": 48,   # Hot-to-cold archive rotation threshold
      "cron_headless": True,                 # Headless Brave/Chromium mode on SSH Server Mac
      "cron_lock_path": "~/.platodoom/locks/batch_orchestrator.lock",
      "cron_log_dir": "~/.platodoom/logs/batch_runs",
  }
  ```

#### B. `platodoom/gcs_storage.py`
- **Responsibility:** Add optional `custom_metadata` propagation to `FilmsGCSStore.put_json` and `FilmsGCSStore.cas_update_json` (delegating to `put_bytes`, which already supports `custom_metadata`). Zero breaking changes to existing callers.
- **Updated Function Signatures:**
  - `FilmsGCSStore.put_json(self, object_path: str, payload: Mapping[str, Any], *, if_generation_match: Optional[Union[int, str]] = None, custom_metadata: Optional[Mapping[str, str]] = None) -> Dict[str, Any]`
  - `FilmsGCSStore.cas_update_json(self, object_path: str, mutator_fn: Callable[[Optional[Dict[str, Any]]], Dict[str, Any]], *, max_retries: int = MAX_CAS_RETRIES, metadata_fn: Optional[Callable[[Dict[str, Any]], Mapping[str, str]]] = None) -> Tuple[Dict[str, Any], str]`

---

### 2.2 `platodoom/batch_queue.py` *(New Module — Pure Stdlib, `<= 50 ms` Import)*
- **Responsibility:** Authoritative GCS FIFO queue state machine, covering-index pre-check, studio & website job enqueueing, OCC atomic claiming, background lease heartbeating, stale-lease recovery, bounded retry classification, operator cancel/retry, and hot-to-cold archive rotation.
- **Key Data Structures:**
  - `QueueKind = Literal["episodes", "swap"]`
  - `BatchJobState = Literal["PENDING_COMPILE", "QUEUED", "CLAIMED", "RENDERING", "POST_PROCESSING", "COMPLETED", "FAILED", "CANCELLED"]`
  - **`BatchJobRecord` (Canonical JSON stored at `queue/<queue_kind>/<batch_job_id>.json`):**
    ```python
    {
        "schema_version": 1,
        "batch_job_id": str,              # e.g. "bje_20261204T233000_a1b2c3" or "bjs_..."
        "queue_kind": "episodes" | "swap",
        "state": BatchJobState,
        "source": "studio" | "website",   # Source badge in Studio UI & catalog
        "channel_id": str,
        "channel_title": str,
        "aspect_ratio": "9:16" | "16:9",
        "render_profile_id": str,         # "realism_30step" | "turbo_8step" | "swap_hero_30step" | "swap_turbo_8step"
        "execution_mode": str,            # "episode" | "full_swap" | "mask_preview_only"
        "watermark_enabled": bool,
        "created_at": str,                # UTC ISO-8601
        "queued_at": Optional[str],       # Monotonic UTC ISO-8601 (`YYYY-MM-DDTHH:MM:SS.ffffffZ`), None while PENDING_COMPILE
        "updated_at": str,
        "completed_at": Optional[str],
        "target_id": str,                 # episode_id or swap job_id
        "manifest_object_path": Optional[str],  # "channels/<cid>/episodes/<ep_id>/episode.json" or ".../swap_job.json"
        "submission_payload": Optional[Dict[str, Any]],  # Populated for website PENDING_COMPILE jobs
        "checkpoint_prefix": str,         # e.g. "channels/<cid>/episodes/<ep_id>/clips/"
        "completed_clips": List[int],     # Verified checkpointed clip indices [1, 2, ...]
        "clip_count": int,                # 1..24 for episodes; 1 for swap
        "progress": {
            "stage": str,                 # e.g. "rendering", "sam_masking", "post_processing"
            "label": str,                 # e.g. "RENDERING clip 2/6"
            "clip_current": int,
            "clip_total": int,
            "window_current": int,
            "window_total": int,
        },
        "lease": {
            "worker_id": Optional[str],
            "lease_token": Optional[str],
            "claimed_at": Optional[str],
            "heartbeat_at": Optional[str],
            "lease_expires_at": Optional[str],
            "lease_expires_epoch": float,
        },
        "attempts": {
            "attempt_count": int,
            "max_attempts": int,          # 3 (initial + 2 transient retries)
            "history": List[Dict[str, Any]],
        },
        "cancel_requested": bool,
        "error": Optional[{
            "code": str,
            "message": str,
            "stage": str,
            "retryable": bool,
            "failed_at": str,
        }],
        "outputs": Optional[Dict[str, Any]],  # master_object_path, web_video_path, poster_path, video_meta_path, catalog_updated
    }
    ```
- **Functions & Exact Contracts:**
  1. `build_job_custom_metadata(job: Mapping[str, Any]) -> Dict[str, str]`: Projects `BatchJobRecord` into GCS `bj_*` string metadata keys for `O(1)` covering-index reads.
  2. `inspect_queues_demand(gcs: FilmsGCSStore, *, now_epoch: Optional[float] = None) -> Dict[str, Any]`:
     - Executes 2 concurrent `gcs.list_objects("queue/episodes/", delimiter="/")` and `gcs.list_objects("queue/swap/", delimiter="/")` calls (`<= 3 s` total, zero `get_json` calls).
     - Computes per-queue counts (`pending_compile_count`, `queued_count`, `stale_reclaimable_count`, `active_leased_count`, `failed_count`, `eligible_gpu_count = queued_count + stale_reclaimable_count`, and `required_profiles: Set[str]` from `bj_profile` so notebooks know whether any queued studio job needs Turbo LoRA).
     - Returns `{"ok": True, "elapsed_ms": float, "episodes": {...}, "swap": {...}, "any_pending_compile": bool, "any_gpu_demand": bool}`.
  3. `list_batch_queue_jobs(gcs: FilmsGCSStore, *, queue_kind: Optional[str] = None, include_completed: bool = True, limit: int = 200) -> Dict[str, Any]`:
     - Lists both queues sorted in deterministic display order: active/eligible FIFO jobs (`PENDING_COMPILE`, `CLAIMED`/`RENDERING`/`POST_PROCESSING`, `QUEUED` ascending by `queued_at`) followed by recent terminal jobs (`FAILED`, `COMPLETED`, `CANCELLED` descending by `updated_at`), hydrated from covering metadata (plus full JSON on error/detail fetch when needed).
  4. `enqueue_studio_episode_job(store: ChannelGCSStore, channel_id: str, manifest: Mapping[str, Any], *, source: str = "studio") -> Dict[str, Any]`:
     - Calls `store.publish_episode_manifest(channel_id, manifest)` (validating schema, `<Subject 1..K>` bijection, and GCS asset existence + syncing `platodoom_logo.png` when `watermark_enabled`), constructs `BatchJobRecord` in `state="QUEUED"` with monotonic `queued_at`, writes `queue/episodes/<batch_job_id>.json` (`if_generation_match=0`) with `bj_*` metadata, and returns `{"ok": True, "batch_job_id": ..., "job": ...}`.
  5. `enqueue_studio_swap_job(store: ChannelGCSStore, channel_id: str, manifest: Mapping[str, Any], *, source: str = "studio") -> Dict[str, Any]`:
     - Calls `store.publish_swap_job_manifest(channel_id, manifest)` (validating 1 `<Video 1>`, 1 `<Picture 1>`, LoRA safety / no-`r34l1sm`, and GCS assets), writes `queue/swap/<batch_job_id>.json` in `state="QUEUED"` with `bj_*` metadata.
  6. `enqueue_website_submission_job(gcs: FilmsGCSStore, *, queue_kind: str, channel_id: str, submission_payload: Mapping[str, Any], submission_id: Optional[str] = None) -> Dict[str, Any]`:
     - Idempotently creates `queue/<queue_kind>/<batch_job_id>.json` in `state="PENDING_COMPILE"` (`source="website"`) for Spec 005 website submissions (and bridges any raw `submissions/*.json` staging objects if present).
  7. `transition_compiled_job_to_queued(store: ChannelGCSStore, batch_job_id: str, *, queue_kind: str, compiled_manifest: Mapping[str, Any]) -> Dict[str, Any]`:
     - Publishes the validated `episode.json` or `swap_job.json` via `ChannelGCSStore` (verifying all referenced GCS assets), then CAS-transitions `PENDING_COMPILE -> QUEUED` setting `manifest_object_path`, `target_id`, and `queued_at = _monotonic_utc_iso()`.
  8. `claim_next_fifo_job(gcs: FilmsGCSStore, queue_kind: str, *, worker_id: str, lease_ttl_sec: int = 900) -> Optional[Tuple[Dict[str, Any], str]]`:
     - Scans `queue/<queue_kind>/` (`delimiter="/"`), filters candidates where `bj_state == "QUEUED"` OR (`bj_state in ("CLAIMED", "RENDERING", "POST_PROCESSING")` and `float(bj_lease_exp) < now_epoch`), sorts strictly ascending by `(bj_queued_at, bj_id)`.
     - Iterates candidates: reads `(doc, gen) = gcs.get_json(path)`, re-verifies eligibility (and checks `attempt_count < max_attempts` on stale-lease reclaim; if `attempt_count >= max_attempts`, transitions cleanly to `FAILED` with `code="LEASE_EXPIRED_MAX_RETRIES"` and continues to next candidate!).
     - Atomically writes `state="CLAIMED"`, `worker_id`, fresh `lease_token`, `lease_expires_epoch = now + lease_ttl_sec`, and incremented `attempt_count` (on reclaim, **keeping original `queued_at`**) via `put_json(..., if_generation_match=gen, custom_metadata=...)`. On HTTP `412`, retries next candidate cleanly (`<= 500 ms` per claim).
  9. `BatchLeaseHeartbeat` (Context manager / daemon thread class):
     - `start()` spawns a daemon thread waking every `heartbeat_interval_sec` (`60 s`, interruptible via `threading.Event`), renewing `heartbeat_at` and `lease_expires_at` via `if_generation_match` while asserting `lease_token` match and checking `cancel_requested`. Exposes `heartbeat.is_cancelled` and `heartbeat.lease_lost` flags so the render loop can abort promptly if cancelled or fenced out.
  10. `record_job_progress(gcs: FilmsGCSStore, job_path: str, *, lease_token: str, state: str, stage: str, label: str, completed_clips: Optional[Sequence[int]] = None, **counters: int) -> Dict[str, Any]`
  11. `complete_batch_job(gcs: FilmsGCSStore, job_path: str, *, lease_token: str, outputs: Mapping[str, Any]) -> Dict[str, Any]`
  12. `fail_or_requeue_batch_job(gcs: FilmsGCSStore, job_path: str, *, lease_token: Optional[str], error_code: str, message: str, stage: str, retryable: bool) -> Dict[str, Any]`:
      - Enforces the Bounded Retry Policy: if `retryable == True` and `attempt_count < max_attempts` (`3`), transitions back to `QUEUED` (preserving original `queued_at` and `completed_clips` checkpoints) and clears lease; otherwise transitions immediately to terminal `FAILED` (`0` wasted GPU retries on structural/validation/`SAM_TARGET_NOT_FOUND` errors).
  13. `cancel_batch_job(gcs: FilmsGCSStore, batch_job_id: str, *, queue_kind: Optional[str] = None) -> Dict[str, Any]`:
      - If `PENDING_COMPILE` or `QUEUED`, CAS-transitions immediately to `CANCELLED`. If `CLAIMED`/`RENDERING`, sets `cancel_requested = True` and `state = "CANCELLED"` so active workers skip catalog publication and stop at the next boundary.
  14. `retry_batch_job(gcs: FilmsGCSStore, batch_job_id: str, *, queue_kind: Optional[str] = None) -> Dict[str, Any]`:
      - Only valid on `FAILED` (or `CANCELLED`) jobs: resets `attempt_count = 0`, clears `error` & `cancel_requested`, and transitions to `QUEUED` with a fresh `queued_at` (if `manifest_object_path` exists) or `PENDING_COMPILE` (if compilation had failed prior to manifest generation).
  15. `archive_expired_terminal_jobs(gcs: FilmsGCSStore, *, older_than_hours: float = 48.0, max_to_archive: int = 50) -> int`:
      - Moves terminal (`COMPLETED`, `CANCELLED`) job JSONs older than `older_than_hours` from `queue/<kind>/<id>.json` to `queue/<kind>/archive/<YYYY-MM>/<id>.json` so the hot queue directory stays compact forever.

---

### 2.3 `platodoom/gemini_compiler.py` & Compiler Backend Extensions (`episode_compiler.py`, `character_swap.py`)
- **Responsibility:** Compile `PENDING_COMPILE` website submissions (and optional `compiler_backend="gemini"` calls) directly via the Google Gemini API (`google-genai` SDK) on the SSH Server Mac using the single existing Gemini API key—with **zero `agy` CLI dependency**, **zero browser OAuth**, and **zero `craft-lookup` MCP probing**.
- **Single-Key Resolution & Fatal Auth Gate:**
  - Reuses `resolve_gemini_api_key` (`PLATODOOM_GEMINI_API_KEY` -> `GEMINI_API_KEY` -> `config.films.gemini_api_key`) and `platodoom.person_ortho._classify_gemini_fatal_error` / `FatalGeminiAuthOrBillingError`.
  - Any missing key or HTTP `401`/`402`/`403` error raises `FatalGeminiAuthOrBillingError` immediately without retrying, halting the compile sweep fast while **allowing already-compiled `QUEUED` jobs to still launch and render on Colab** (Spec 004 §7).
- **Functions in `platodoom/gemini_compiler.py`:**
  1. `invoke_gemini_structured_json(*, system_prompt: str, user_prompt: str, response_schema: Mapping[str, Any], api_key: Optional[str] = None, model_id: Optional[str] = None, timeout_sec: float = 45.0, config: Optional[Mapping[str, Any]] = None, env: Optional[Mapping[str, str]] = None, genai_client_fn: Optional[Callable[..., Any]] = None) -> Tuple[Dict[str, Any], float]`:
     - Lazily imports `from google import genai; from google.genai import types`.
     - Calls `client.models.generate_content` (`vertexai=False`) with `response_mime_type="application/json"`, `response_json_schema=response_schema`, `temperature=0.4`, and `http_options=types.HttpOptions(timeout=int(min(45.0, timeout_sec) * 1000))`.
     - Classifies exceptions through `_classify_gemini_fatal_error`; parses JSON via `_extract_json_object_from_text`.
  2. `select_website_auto_seed_and_costar(store: ChannelGCSStore, channel_id: str, *, attached_visual_refs: Sequence[Mapping[str, Any]], channel_manifest: Mapping[str, Any], rng_seed: Optional[int] = None) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]`:
     - Implements Spec 004 §3.1 Pre-Made Channel Auto-Seed & Co-Star Fill:
       - Draws an enabled scenario from the channel's `seed_bank` via `channels.draw_random_seed`.
       - Inspects whether the drawn seed requires a second person (`<Subject 2>` / `Subject 2` / `min_subjects >= 2`) while the visitor attached only `1` person reference.
       - If so, lists eligible shared `refs/people/` objects via `ChannelGCSStore` (excluding any `excluded_subject_ids` in channel prefs and excluding the already-attached person's `object_path`), deterministically selects 1 co-star while strictly respecting `len(visual_refs) <= 9`, and appends it as `<Subject 2>`.
  3. `compile_website_custom_scene_submission(store: ChannelGCSStore, submission: Mapping[str, Any], *, channel_id: str, timeout_sec: float = 45.0, config: Optional[Mapping[str, Any]] = None, env: Optional[Mapping[str, str]] = None, genai_client_fn: Optional[Callable[..., Any]] = None) -> Dict[str, Any]`:
     - Enforces Spec 004 §3.1 Custom Scene Contract:
       - Strictly `1` clip (`clip_count = 1`), `render_profile = "realism_30step"`, requested `aspect_ratio` (`"9:16"` `768×1344` default or `"16:9"` `1344×768`), channel's saved `watermark_enabled` preference, and `validate_clip_reference_caps` (`1–9` visual refs, `0–3` voice refs `<= 15.0s` total).
       - Uses visitor's custom `scenario` if non-empty; otherwise calls `select_website_auto_seed_and_costar`.
       - Compiles via `compile_single_custom_clip(..., compiler_backend="gemini", render_profile="realism_30step", timeout_sec=min(45.0, timeout_sec))`.
       - Wraps the single compiled clip into a full `episode.json` (`source="website"`) and validates via `channels.validate_episode_manifest(..., strict_profile=True, gcs_bucket=bucket)` + `store.validate_episode_assets_on_gcs(manifest)`.
  4. `compile_website_swap_submission(store: ChannelGCSStore, submission: Mapping[str, Any], *, channel_id: str = "character-swap", timeout_sec: float = 45.0, config: Optional[Mapping[str, Any]] = None, env: Optional[Mapping[str, str]] = None, genai_client_fn: Optional[Callable[..., Any]] = None) -> Dict[str, Any]`:
     - Enforces Spec 004 §3.1 Character Swap Contract:
       - Strictly `render_profile = "swap_hero_30step"`, `execution_mode = "full_swap"`, `1` character reference (`<Picture 1>`), `1` verified `<= 15.0s` source video (`<Video 1>` — rejects `> 15.0s` immediately as structural `SWAP_DURATION_EXCEEDED`), channel's `watermark_enabled` preference.
       - Maps required user `target_description` (plain-English description of which character in the video to replace) into `sam_config.target_description` with single-target tracking and `recover_empty_frames = True` (`normalize_sam_config`).
       - Compiles the 6-section `[video editing + reference generation]` prompt via `compile_character_swap_prompt(..., compiler_backend="gemini", timeout_sec=min(45.0, timeout_sec))`, strictly rejecting `r34l1sm` and forbidden LoRAs.
       - Validates via `character_swap.validate_swap_job_manifest` + `store.validate_swap_job_assets_on_gcs`.
  5. `sweep_pending_compile_jobs(store: ChannelGCSStore, *, lock_dir: Optional[Path] = None, timeout_per_job_sec: float = 45.0, config: Optional[Mapping[str, Any]] = None, env: Optional[Mapping[str, str]] = None, genai_client_fn: Optional[Callable[..., Any]] = None) -> Dict[str, Any]`:
     - Scans `queue/episodes/` and `queue/swap/` for `bj_state == "PENDING_COMPILE"` (ordered oldest `bj_created_at` first).
     - Acquires a non-blocking per-job POSIX lockfile (`<lock_dir>/compile_<batch_job_id>.lock` via `fcntl.flock(LOCK_EX | LOCK_NB)`) so concurrent immediate-on-submit compilation (Spec 005) and cron pre-run sweeps never double-compile the same job.
     - Compiles, validates, publishes manifest to GCS, and transitions `PENDING_COMPILE -> QUEUED`.
     - On structural validation failure: marks that job `FAILED` (`retryable=False`) and continues sweeping remaining jobs.
     - On `FatalGeminiAuthOrBillingError` (`401`/`402`/`403`): records structured diagnostic status and **aborts remaining Gemini calls immediately** (`fail-fast`), returning `{"ok": False, "fatal_gemini_error": {...}, "compiled_count": ..., "failed_count": ...}` so the caller (`batch_orchestrator`) logs the auth error and still proceeds to inspect/launch any already-`QUEUED` GPU jobs.
- **Minimal Edits to Existing Compiler Modules:**
  - `platodoom/episode_compiler.py`: Add `"gemini"` to `COMPILER_BACKENDS = ("agy-local", "qwen3.8-27b", "gemini")` and dispatch `backend == "gemini"` inside `compile_single_custom_clip` (and `compile_episode_prompts` / `reroll_single_clip`) to `gemini_compiler.invoke_gemini_structured_json` with zero `agy` binary probing and zero `craft-lookup`.
  - `platodoom/character_swap.py`: Accept `compiler_backend == "gemini"` inside `compile_character_swap_prompt`, dispatching to `gemini_compiler.invoke_gemini_structured_json` and enforcing `validate_character_swap_prompt` (no `r34l1sm`).

---

### 2.4 `platodoom/films_colab.py` *(Batch Staging & Selenium Monitor Extension)*
- **Responsibility:** Add staging and Selenium execution helpers for the two new `{FIFO Batch Notebook}`s while leaving `stage_episode_colab_notebook`, `stage_swap_colab_notebook`, `launch_episode_on_colab`, and `launch_swap_on_colab` 100% untouched (preserving Direct-Run Isolation).
- **New Constants & Functions:**
  - `EPISODE_BATCH_NOTEBOOK_NAME = "MiniMax_H3_Episode_Batch.ipynb"`
  - `EPISODE_BATCH_BACKING_NOTEBOOK = "notebooks/MiniMax_H3_Episode_Batch.ipynb"`
  - `CHARACTER_SWAP_BATCH_NOTEBOOK_NAME = "MiniMax_H3_Character_Swap_Batch.ipynb"`
  - `CHARACTER_SWAP_BATCH_BACKING_NOTEBOOK = "notebooks/MiniMax_H3_Character_Swap_Batch.ipynb"`
  - `BATCH_RECEIPT_SENTINEL_RE = re.compile(r"PLATODOOM_BATCH_RECEIPT_JSON:(\{[^\n]+\})")`
  1. `build_configured_batch_notebook_dict(*, queue_kind: str, gcs_bucket: str, gcs_project_id: str = DEFAULT_GCS_PROJECT_ID, worker_id: str, preload_turbo_lora: bool = False, lease_ttl_sec: int = 900, heartbeat_interval_sec: int = 60, session_soft_limit_sec: int = 36000, nvme_min_free_gb: float = 15.0, precision: str = "bf16", repo_dir: Optional[Path | str] = None, env: Optional[Mapping[str, str]] = None) -> Tuple[Dict[str, Any], str, str]`:
     - Loads `MiniMax_H3_Episode_Batch.ipynb` (`queue_kind == "episodes"`) or `MiniMax_H3_Character_Swap_Batch.ipynb` (`queue_kind == "swap"`), stamps `@param` fields (`GCS_BUCKET`, `GCS_PROJECT_ID`, `WORKER_ID`, `PRELOAD_TURBO_LORA`, `LEASE_TTL_SEC`, `HEARTBEAT_INTERVAL_SEC`, `SESSION_SOFT_LIMIT_SEC`, `NVME_MIN_FREE_GB`, `PRECISION`), and runs `_assert_notebook_has_no_hardcoded_secrets` (guaranteeing zero embedded tokens/keys).
  2. `stage_batch_colab_notebook(store: ChannelGCSStore, queue_kind: str, *, preload_turbo_lora: bool = False, worker_id: Optional[str] = None, repo_dir: Optional[Path | str] = None, env: Optional[Mapping[str, str]] = None) -> Dict[str, Any]`:
     - Syncs `studio_assets/platodoom_logo.png` idempotently, writes a `0o600` local staged `.ipynb` under `<platodoom_home>/staged_notebooks/batch_<queue_kind>_<worker_id>.ipynb` + optional non-secret GCS backup copy, and returns `colab_url`, `download_url`, `local_notebook_path`, `worker_id`, and `notebook_name`.
  3. `run_selenium_colab_batch_worker(run_id: str, cancel_event: threading.Event, staged: Mapping[str, Any], *, headless: bool = True, repo_dir: Optional[Path | str] = None, max_runtime_sec: float = 39600.0, keepalive_interval_sec: float = 20.0, state_callback: Optional[Callable[[Dict[str, Any]], None]] = None) -> Dict[str, Any]`:
     - Uses isolated per-queue browser profile (`session_slug = f"films_batch_{queue_kind}"` so concurrent Episode Batch + Swap Batch WebDrivers NEVER collide on Chrome `SingletonLock`!).
     - Uploads the `0o600` stamped `.ipynb` into Colab, triggers `Run All`, auto-confirms only Colab trust dialogs (`Run anyway`), and sends `COLAB_KEEPALIVE_PING_JS` every `keepalive_interval_sec`.
     - **Receipt-First Unassign Detection:** On every poll tick (`2.5 s`), parses `BATCH_RECEIPT_SENTINEL_RE` from `dom["combinedOutput"]`. The moment a valid `PLATODOOM_BATCH_RECEIPT_JSON` receipt is observed (or all code cells complete cleanly with `unassign_invoked: True`), any subsequent `"runtime disconnected"` dialog or `kernelState == "disconnected"` is recognized as **clean `runtime.unassign()` completion**, returning `{"ok": True, "state": "completed", "receipt": receipt_dict}` and quitting `driver` cleanly in `finally:`.
     - Detects auth expiry (`accounts.google.com`), Colab session limits (`sessionLimitDialogs`), GPU outages (`outageBanners`), and genuine pre-receipt crashes (`cellErrors` / unexpected `dialogErrors`), returning structured actionable diagnostics while guaranteeing `driver.quit()`.
  4. `launch_conditional_batch_on_colab(store: ChannelGCSStore, *, mode: str = "autorun", queue_filter: Optional[str] = None, headless: bool = False, repo_dir: Optional[Path | str] = None, env: Optional[Mapping[str, str]] = None) -> Dict[str, Any]`:
     - Invoked by Studio UI (**Open Batch in Colab ↗** = `mode="open_tab"`, **Auto-Run Batch ▶** = `mode="autorun"`).
     - Calls `batch_queue.inspect_queues_demand(gcs)` first (`<= 3 s`):
       - **Both queues have `0` eligible GPU jobs:** Returns `{"ok": True, "launched": [], "noop": True, "message": "Both batch queues are empty — no Colab GPU launched"}` immediately (`0` browser/GPU launches).
       - **Only 1 queue has eligible jobs (or `queue_filter` set):** Stages/launches ONLY that specific `{FIFO Batch Notebook}` (setting `preload_turbo_lora=True` iff `required_profiles` contains `"turbo_8step"` / `"swap_turbo_8step"`).
       - **Both queues have eligible jobs:** Stages/launches both notebooks, honoring `colab.max_concurrent_sessions` (concurrent background threads if `max_concurrent_sessions >= 2`, sequential handoff if `1`).

---

### 2.5 `platodoom/batch_orchestrator.py`, `scripts/batch_cron_orchestrator.py` & `platodoom/cli.py`
- **Responsibility:** Provide the standalone SSH Server Mac cron orchestrator and CLI interface (`platodoom batch ...`) implementing overlap locking, Gemini `PENDING_COMPILE` sweeps, conditional `<= 3 s` queue pre-checks, concurrency-bounded headless Colab execution, structured run logging, and clean WebDriver teardown.
- **Functions in `platodoom/batch_orchestrator.py`:**
  1. `acquire_orchestrator_lock(lock_path: Path) -> Optional[int]`:
     - Opens `lock_path` (`0o600`, creating parent `0o700` dir) and calls `fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)`, writing `{"pid": os.getpid(), "started_at": _utc_now_iso()}` into the lockfile. Returns file descriptor `fd` if acquired, or `None` if another cron tick is already active.
  2. `run_batch_orchestrator_tick(*, queue_filter: Optional[str] = None, compile_only: bool = False, dry_run: bool = False, headless: Optional[bool] = None, config: Optional[Mapping[str, Any]] = None, env: Optional[Mapping[str, str]] = None, repo_dir: Optional[Path | str] = None) -> Dict[str, Any]`:
     - **Step 1 — Overlap Guard:** Acquires exclusive `fcntl.flock` at `batch.cron_lock_path`. If locked by an active tick, logs `"SKIPPED_OVERLAP"` (`exit_code=0`, `0` Colab launches) and returns immediately.
     - **Step 2 — Compile Sweep:** Calls `gemini_compiler.sweep_pending_compile_jobs(store, ...)`. If Gemini API key is missing or `401`/`402`/`403` occurs, records `compile_error` in the run log and **continues to Step 3** so already-`QUEUED` jobs are never blocked (Spec 004 §7). If `compile_only=True`, writes log and exits.
     - **Step 3 — Smart Conditional Queue Pre-Check (`<= 3 s`):** Calls `batch_queue.inspect_queues_demand(gcs)`.
       - If `episodes.eligible_gpu_count == 0` and `swap.eligible_gpu_count == 0`: runs opportunistic `archive_expired_terminal_jobs(gcs)`, writes a structured `"NOOP_EMPTY_QUEUES"` log entry, releases lock, and exits in `< 3 s` with **`0` browser/Colab sessions launched**.
     - **Step 4 — Conditional Notebook Execution within `colab.max_concurrent_sessions`:**
       - Determines target queues (`["episodes"]`, `["swap"]`, or `["episodes", "swap"]`).
       - Reads `max_sessions = max(1, int(resolved_cfg["colab"]["max_concurrent_sessions"]))`.
       - If `len(targets) == 2` and `max_sessions >= 2`: runs `run_selenium_colab_batch_worker` for `episodes` and `swap` in parallel `ThreadPoolExecutor(max_workers=2)` (with separate browser profile dirs `films_batch_episodes` and `films_batch_swap`).
       - If `len(targets) == 2` and `max_sessions == 1`: drains `episodes` first, then `swap` sequentially.
       - Writes structured JSON run receipt to `<cron_log_dir>/batch_run_<timestamp>.json` + appends summary line to `<cron_log_dir>/batch_runs.jsonl`, guaranteeing WebDriver `quit()` and lock release in `finally:`.
- **CLI Integration (`platodoom/cli.py` & `scripts/batch_cron_orchestrator.py`):**
  - Add `platodoom batch` subcommand to `build_arg_parser()` and `main()` in `platodoom/cli.py` (with lazy import of `platodoom.batch_orchestrator` inside `_cmd_batch` so CLI cold boot stays `<= 500 ms`):
    - `platodoom batch run [--queue episodes|swap] [--headless|--headed] [--dry-run] [--json]`
    - `platodoom batch compile [--json]` (triggers immediate `PENDING_COMPILE` Gemini sweep — callable on-demand by the Spec 005 SSH Server Mac backend right upon website submission, as well as by cron)
    - `platodoom batch status [--json]` (prints live `<= 3 s` queue depths, job states, and last orchestrator run receipt)
  - `scripts/batch_cron_orchestrator.py`: Thin executable wrapper calling `platodoom.batch_orchestrator.run_batch_orchestrator_tick` for direct `crontab` invocation on the SSH Server Mac (configurable schedule via env/crontab without touching code).

---

### 2.6 Dedicated Warm `{FIFO Batch Notebook}`s

Both batch notebooks are lightweight tracked JSON `.ipynb` templates (`0` binary output blobs, `0` embedded secrets, registered in `platodoom/bundle.py` and `package.json`) sharing a deterministic 5-cell architecture:

#### A. `notebooks/MiniMax_H3_Episode_Batch.ipynb`
- **`@param` Contract (Cell 1):** `GCS_BUCKET`, `GCS_PROJECT_ID`, `WORKER_ID`, `PRELOAD_TURBO_LORA` (`False` default; stamped `True` when any queued job uses `turbo_8step`), `LEASE_TTL_SEC` (`900`), `HEARTBEAT_INTERVAL_SEC` (`60`), `SESSION_SOFT_LIMIT_SEC` (`36000`), `NVME_MIN_FREE_GB` (`15.0`), `PRECISION` (`"bf16"`).
- **Cell 1 — Headless GCS Backbone, GPU VRAM Gate (`>= 21.0 GiB`) & Queue/Lease Helpers:** Connects headlessly to GCS (reusing existing Colab secret / runtime credential token minting, zero Drive mount popups), verifies L4/A100/H100 VRAM `>= 21.0 GiB`, and defines OCC `claim_next_fifo_job`, `BatchLeaseHeartbeat`, and NVMe hygiene helpers.
- **Cell 2 — Install ComfyUI, Fast HF Transfer & FFmpeg (`1x` per session):** Identical battle-tested setup to `MiniMax_H3_Episode_Engine.ipynb`.
- **Cell 3 — Warm Base Model + Realism LoRA (+ Conditional On-Demand Turbo LoRA) Download to NVMe (`1x` per session):** Downloads MiniMax-H3 base weights + `h3-realism-people-t2v-i2v-r2v.safetensors` once to `/content/ComfyUI/models/`. Downloads Ref2VA `turbo_8step` LoRA if `PRELOAD_TURBO_LORA` is `True` (or lazily if a newly enqueued studio `turbo_8step` job arrives mid-session, refreshing ComfyUI `/object_info` without restarting the server).
- **Cell 4 — Launch Persistent ComfyUI Server (`1x` per session):** Boots ComfyUI in background keeping weights warm in GPU memory across all consecutive jobs.
- **Cell 5 — Strict FIFO Drain Loop, Per-Clip Checkpointing, Web-Delivery Packaging & Mandatory `runtime.unassign()`:**
  1. Checks session wall-clock elapsed `< SESSION_SOFT_LIMIT_SEC` (`10 h`) and free NVMe `>= NVME_MIN_FREE_GB` (`15 GiB`, pruning `/content/gcs_cache` LRU if needed).
  2. Atomically claims oldest eligible job from `queue/episodes/` (`<= 500 ms`). **If `None` (queue empty) or soft wall-clock limit reached:** breaks out of loop immediately.
  3. Starts `BatchLeaseHeartbeat` (`60 s` interval) and creates isolated job scratch `/content/work/<batch_job_id>/`.
  4. Downloads `episode.json`, referenced `refs/*` / `channels/*` visual/voice/music assets (caching shared refs + `platodoom_logo.png` on NVMe across jobs), and validates dynamic per-job `aspect_ratio` (`768×1344` `9:16` or `1344×768` `16:9`), `clip_count` (`1..N`), `render_profile` (`realism_30step` or `turbo_8step`), and `watermark_enabled`.
  5. **Crash-Resume Checkpoint Scan:** Inspects `channels/<cid>/episodes/<ep_id>/clips/clip_01.mp4..clip_NN.mp4` in GCS; downloads and FFprobe-verifies existing checkpoints, skipping already-rendered clips and resuming strictly at the first missing clip `k + 1`.
  6. Renders each missing clip via the warm ComfyUI HTTP API (`0` server restarts), probes output MP4 (`duration > 0`, valid video stream), uploads `clip_XX.mp4` to GCS (`<= 5 s`), and updates `completed_clips` + `RENDERING clip X/N` progress. Checks `heartbeat.is_cancelled` / `heartbeat.lease_lost` between clips.
  7. **Post-Processing (`POST_PROCESSING`):** Concatenates `1..N` clips cleanly via FFmpeg, mixes optional external music bed, applies optional `3.0 s` PLATODOOM CRT watermark & shutdown, generates faststart `web_<ep_id>.mp4` + non-black `poster_<ep_id>.jpg`, writes `video_meta.json` via CAS, updates `feeds/catalog.json` via CAS (`source` preserved as `"website"` or `"studio"`), and marks job `COMPLETED`.
  8. **Per-Job Isolation & NVMe Purge:** Any per-job exception classifies `retryable` (`True` for transient GCS/HTTP/ComfyUI timeout; `False` for missing GCS asset, corrupt media, or invalid manifest), invokes `fail_or_requeue_batch_job`, deletes `/content/work/<batch_job_id>/` in `finally:`, and **continues looping to claim the next FIFO job**.
  9. **Mandatory Zero-Idle Shutdown (`<= 30 s`):** Prints `PLATODOOM_BATCH_RECEIPT_JSON:<json>` (recording `jobs_completed`, `jobs_failed`, `clips_rendered`, `elapsed_sec`, `stop_reason`, `unassign_invoked: True`), flushes stdout, and calls `from google.colab import runtime; runtime.unassign()`.

#### B. `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`
- **`@param` Contract (Cell 1):** Same operational parameters (`GCS_BUCKET`, `GCS_PROJECT_ID`, `WORKER_ID`, `PRELOAD_TURBO_LORA`, `LEASE_TTL_SEC`, `HEARTBEAT_INTERVAL_SEC`, `SESSION_SOFT_LIMIT_SEC`, `NVME_MIN_FREE_GB`, `PRECISION`).
- **Cells 1–4 — Single Warm Setup:** Verifies GPU VRAM `>= 21.0 GiB`, installs ComfyUI + H3 Relay 2.0 (`akatz-ai/h3-relay`), downloads SAM 3.1 (`sam3.1_multiplex_fp16.safetensors`) + Character Swap V1.5 LoRA (`h3_character_swap_v1.5.safetensors` with **mandatory SHA-256 verification** `8f2c3c3eba161df8d0c6099598b4730f641f5ce01e04cd16d2427cff8a35218f` and strict Spec 001 no-`r34l1sm` / `_FORBIDDEN_SWAP_LORA_MARKERS` enforcement; downloads `minimax_h3_fl2v_turbo_8step_v1.0_768p_comfyui_bf16.safetensors` ONLY if `PRELOAD_TURBO_LORA` is `True` or requested by a studio job), and boots persistent ComfyUI server.
- **Cell 5 — Strict FIFO Swap Drain Loop, `SAM_TARGET_NOT_FOUND` Gate & Mandatory `runtime.unassign()`:**
  1. Claims oldest eligible job from `queue/swap/`, starts `60 s` `BatchLeaseHeartbeat`, downloads `swap_job.json`, `<Video 1>`, `<Picture 1>`, and cached `platodoom_logo.png` into `/content/work/<batch_job_id>/`.
  2. Enforces safety gates (rejecting any `r34l1sm` prompt token or forbidden LoRA).
  3. Runs SAM 3.1 detection & single-target tracking with `sam_config.target_description` and `recover_empty_frames`.
  4. **Deterministic Zero-Mask Gate (`SAM_TARGET_NOT_FOUND`):** Inspects the generated SAM mask tensor/video frame coverage. If `non_empty_mask_frames == 0` across all frames, **fails fast immediately** (`retryable=False`, `error_code="SAM_TARGET_NOT_FOUND"`, diagnostic naming `sam_config.target_description`) without running H3 Relay diffusion and without publishing broken unmasked output to `feeds/catalog.json` (Spec 004 §7).
  5. Uploads `sam_mask_preview_<job_id>.mp4` to `channels/<cid>/jobs/<job_id>/`.
  6. If `execution_mode == "mask_preview_only"` (studio preview jobs): writes `run_receipt.json`, marks job `COMPLETED` (skipping `feeds/catalog.json`), cleans scratch, and loops.
  7. If `execution_mode == "full_swap"` (`swap_hero_30step` for all website jobs; job's selected profile for studio jobs): executes H3 Relay 2.0 `124f`/`18f` windowed Character Swap (updating `RENDERING window w/W` progress + heartbeat), applies optional `3.0 s` CRT watermark & shutdown, produces `web_<job_id>.mp4` + non-black `poster_<job_id>.jpg`, validates via FFprobe, uploads master + `run_receipt.json` + `video_meta.json`, updates `feeds/catalog.json` via CAS, marks job `COMPLETED`, purges `/content/work/<batch_job_id>/`, and loops.
  8. Upon empty queue (or `SESSION_SOFT_LIMIT_SEC` between jobs), prints `PLATODOOM_BATCH_RECEIPT_JSON:<json>` and invokes `runtime.unassign()` within `<= 30 s`.

---

### 2.7 Studio Server & UI (`platodoom/films.py`) + Packaging Manifests (`bundle.py`, `package.json`)

#### A. `platodoom/films.py` HTTP Endpoints & UI Controls
- **Lazy Import Rule:** Import `platodoom.batch_queue` / `platodoom.films_colab` batch functions lazily inside route handlers so `platodoom/films.py` cold boot stays well below `<= 500 ms`.
- **New REST Endpoints:**
  - `GET /api/batch/queue`: Calls `batch_queue.list_batch_queue_jobs` + active batch autorun worker status (`films_colab.get_batch_colab_autorun_status`), returning queue depth badges, ordered job lists for `episodes` and `swap`, and live Colab runner telemetry.
  - `POST /api/channels/<cid>/batch/enqueue`: Enqueues a compiled Ref2VA episode draft/published manifest (`enqueue_studio_episode_job` -> `queue/episodes/`) or Character Swap manifest (`enqueue_studio_swap_job` -> `queue/swap/`) depending on channel kind, returning `200 OK` with `batch_job_id` and updated queue depth.
  - `POST /api/batch/jobs/<batch_job_id>/cancel`: Calls `batch_queue.cancel_batch_job` (`queue_kind` optional query/body hint).
  - `POST /api/batch/jobs/<batch_job_id>/retry`: Calls `batch_queue.retry_batch_job`.
  - `POST /api/batch/launch`: Accepts `{"mode": "open_tab" | "autorun", "queue_kind": "all" | "episodes" | "swap"}`, calling `films_colab.launch_conditional_batch_on_colab` (enforcing the `<= 3 s` pre-check and returning `"Both batch queues are empty — no Colab GPU launched"` when empty).
  - `POST /api/batch/stop`: Gracefully signals active local Selenium batch monitor thread(s) to stop.
- **Studio UI Additions (`platodoom/films.py` HTML/JS):**
  - **Ref2VA Episode Studio (both Seed Bank & `{Custom Clip Builder}`) & Character Swap Studio:** Add **"Add to Batch Queue"** button right beside **Publish to GCS** / **Open in Colab ↗** / **Auto-Run ▶** (leaving direct buttons untouched).
  - **Live Batch Queue Panel:** Dedicated panel/drawer with header badge showing total queued count (`Batch Queue (E: <n> | S: <m>)`), displaying two side-by-side / tabbed FIFO tables (`Episodes Queue` and `Character Swaps Queue`) with:
    - Exact FIFO position (`#1`, `#2`, ...), `Source` badge (`Studio` vs `Website`), `Channel`, `Aspect Ratio` (`9:16` / `16:9`), `Profile`, live `State` (`PENDING_COMPILE`, `QUEUED`, `CLAIMED`, `RENDERING clip k/N`, `POST_PROCESSING`, `COMPLETED`, `FAILED`, `CANCELLED`), and inline diagnostic error code/message on `FAILED` rows.
    - Per-row **Cancel** button (shown for `PENDING_COMPILE`, `QUEUED`, `CLAIMED`, `RENDERING`) and **Retry** button (shown for `FAILED`).
    - Top bar manual **Open Batch in Colab ↗** and **Auto-Run Batch ▶** buttons wired to `POST /api/batch/launch` (surfacing a clear toast/banner `"Both batch queues are empty — no Colab GPU launched"` when `noop: true`).

#### B. `platodoom/bundle.py` & `package.json`
- Append to `RUNTIME_BUNDLE_MANIFEST` in `platodoom/bundle.py`:
  - `"platodoom/batch_queue.py"`
  - `"platodoom/gemini_compiler.py"`
  - `"platodoom/batch_orchestrator.py"`
  - `"notebooks/MiniMax_H3_Episode_Batch.ipynb"`
  - `"notebooks/MiniMax_H3_Character_Swap_Batch.ipynb"`
  - `"scripts/batch_cron_orchestrator.py"`
- Append to `"files"` in `package.json`:
  - `"notebooks/MiniMax_H3_Episode_Batch.ipynb"`
  - `"notebooks/MiniMax_H3_Character_Swap_Batch.ipynb"`
  *(Note: `"platodoom/"` and `"scripts/"` directories are already included in `package.json` `"files"`).*

---

## 3. Dependency Graph & Execution DAG

### 3.1 Module Dependency Graph (Acyclic & `<= 500 ms` Cold-Boot Safe)

```mermaid
graph TD
    CFG["platodoom/config.py (stdlib)"]
    GCS["platodoom/gcs_storage.py (stdlib)"]
    WM["platodoom/watermark.py (stdlib + ffmpeg)"]
    ORTHO["platodoom/person_ortho.py (lazy google-genai)"]
    CH["platodoom/channels.py"]
    SWAP["platodoom/character_swap.py"]
    ECOMP["platodoom/episode_compiler.py"]
    BQ["platodoom/batch_queue.py (NEW — pure stdlib)"]
    GCOMP["platodoom/gemini_compiler.py (NEW — lazy google-genai)"]
    FCOLAB["platodoom/films_colab.py (lazy selenium)"]
    ORCH["platodoom/batch_orchestrator.py (NEW — fcntl + lazy selenium)"]
    FILMS["platodoom/films.py (Studio HTTP + UI)"]
    CLI["platodoom/cli.py (CLI entrypoint)"]
    CRON["scripts/batch_cron_orchestrator.py (NEW — cron wrapper)"]
    EBNB["notebooks/MiniMax_H3_Episode_Batch.ipynb (NEW)"]
    SBNB["notebooks/MiniMax_H3_Character_Swap_Batch.ipynb (NEW)"]
    BUNDLE["platodoom/bundle.py + package.json"]

    GCS --> CFG
    BQ --> GCS
    BQ --> CH
    GCOMP --> ORTHO
    GCOMP --> ECOMP
    GCOMP --> SWAP
    GCOMP --> BQ
    ECOMP -.->|"lazy backend=='gemini'"| GCOMP
    SWAP -.->|"lazy backend=='gemini'"| GCOMP
    FCOLAB --> BQ
    FCOLAB -.->|"stages templates"| EBNB
    FCOLAB -.->|"stages templates"| SBNB
    ORCH --> BQ
    ORCH --> GCOMP
    ORCH --> FCOLAB
    CRON --> ORCH
    CLI -.->|"lazy 'platodoom batch'"| ORCH
    FILMS -.->|"lazy /api/batch/*"| BQ
    FILMS -.->|"lazy /api/batch/launch"| FCOLAB
    BUNDLE -.->|"tracks all runtime files"| ORCH
    BUNDLE -.-> EBNB
    BUNDLE -.-> SBNB
```

**Import-Cycle & Cold-Boot Proof:**
- `platodoom/batch_queue.py` imports only Python stdlib + `platodoom.gcs_storage` + `platodoom.config` (and takes `ChannelGCSStore` instances as parameters or imports `platodoom.channels` inside studio-enqueue methods), adding `< 15 ms` when imported and `0 ms` at `platodoom films` startup via lazy route imports.
- `episode_compiler.py` and `character_swap.py` lazily import `invoke_gemini_structured_json` from `platodoom.gemini_compiler` only when `compiler_backend == "gemini"`, eliminating circular top-level imports.

---

### 3.2 Multi-Stage Implementation & Runtime Execution DAG

The implementation DAG is partitioned into **4 deterministic waves** with disjoint file ownership within parallel waves so multi-agent worktrees never suffer merge conflicts:

```mermaid
flowchart LR
    subgraph W1["Wave 1: Core Storage & Queue Foundation (Sequential Prerequisite)"]
        T1A["T1.1: config.py + gcs_storage.py (batch config defaults + put_json/cas_update_json custom_metadata)"]
        T1B["T1.2: platodoom/batch_queue.py (Dual GCS FIFO queues, bj_* covering index, OCC claim, 60s heartbeat, 900s stale reclaim, <=2 retries, cancel/retry, archive)"]
        T1A --> T1B
    end

    subgraph W2["Wave 2: Parallel Disjoint Feature Tracks (3 Concurrent Tracks)"]
        T2A["Track A (Off-GPU Compiler): platodoom/gemini_compiler.py + episode_compiler.py + character_swap.py ('gemini' backend, auto-seed/co-star fill, swap target_description, 401/402/403 fail-fast)"]
        T2B["Track B (Warm Colab Batch Notebooks): notebooks/MiniMax_H3_Episode_Batch.ipynb + notebooks/MiniMax_H3_Character_Swap_Batch.ipynb (1x warm ComfyUI, clip checkpointing, SAM_TARGET_NOT_FOUND, NVMe hygiene, PLATODOOM_BATCH_RECEIPT_JSON + runtime.unassign())"]
        T2C["Track C (Colab Batch Stager & Monitor): platodoom/films_colab.py (stage_batch_colab_notebook, receipt-first Selenium monitor, launch_conditional_batch_on_colab)"]
    end

    subgraph W3["Wave 3: Control Planes & Packaging Integration (2 Concurrent Disjoint Tracks)"]
        T3A["Track D (SSH Server Mac Cron & CLI): platodoom/batch_orchestrator.py + scripts/batch_cron_orchestrator.py + platodoom/cli.py (fcntl.flock, sweep -> <=3s pre-check -> conditional launch)"]
        T3B["Track E (Studio HTTP & Live Batch Queue UI): platodoom/films.py (/api/batch/* routes, 'Add to Batch Queue' buttons, Live Batch Queue Panel)"]
    end

    subgraph W4["Wave 4: Bundle Manifests & End-to-End Runtime Verification (Sequential Gate)"]
        T4A["T4.1: platodoom/bundle.py + package.json (Register new modules & *_Batch.ipynb, verify bundle digest & zero secrets)"]
        T4B["T4.2: Live Runtime Verification (GCS OCC races, <=3s empty no-op, Gemini compile, Colab Pro+ FIFO drain, crash-resume, SAM zero-mask fail-fast, runtime.unassign())"]
        T4A --> T4B
    end

    T1B --> T2A
    T1B --> T2B
    T1B --> T2C
    T2A --> T3A
    T2B --> T3A
    T2C --> T3A
    T2C --> T3B
    T3A --> T4A
    T3B --> T4A
```

#### Explicit Sequential vs. Parallel Breakdown

1. **Wave 1 — Sequential Foundation (`T1.1 -> T1.2`):**
   - **Why Sequential:** Every downstream compiler, Colab notebook, orchestrator, and UI panel depends on the canonical `BatchJobRecord` schema, `bj_*` inline metadata covering index, and `FilmsGCSStore.put_json(..., custom_metadata=...)` contract.
   - **Owned Files:** `platodoom/config.py`, `platodoom/gcs_storage.py`, `platodoom/batch_queue.py`.

2. **Wave 2 — Three 100% Parallel, Disjoint File Tracks (`Track A || Track B || Track C`):**
   - **Track A (Gemini API Prompt Compiler):** Owns `platodoom/gemini_compiler.py`, `platodoom/episode_compiler.py`, `platodoom/character_swap.py`. Zero file overlap with Tracks B or C.
   - **Track B (Dedicated Warm `{FIFO Batch Notebook}`s):** Owns `notebooks/MiniMax_H3_Episode_Batch.ipynb` and `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`. Zero file overlap with Tracks A or C.
   - **Track C (Colab Batch Stager & Receipt-First Selenium Runner):** Owns `platodoom/films_colab.py` (appending batch functions without touching direct-run functions). Zero file overlap with Tracks A or B.

3. **Wave 3 — Two Parallel Control-Plane Tracks (`Track D || Track E`):**
   - **Track D (SSH Server Mac Cron Orchestrator & CLI):** Depends on Wave 2 (`Track A` + `Track B` + `Track C`). Owns `platodoom/batch_orchestrator.py`, `scripts/batch_cron_orchestrator.py`, and `platodoom/cli.py`.
   - **Track E (`platodoom films` Studio API & Live Batch Queue UI):** Depends on `T1.2` + `Track C`. Owns `platodoom/films.py`. Zero file overlap with Track D.

4. **Wave 4 — Hermetic Bundle Registration & Live End-to-End Verification (`T4.1 -> T4.2`):**
   - **T4.1:** Updates `platodoom/bundle.py` (`RUNTIME_BUNDLE_MANIFEST`) and `package.json` (`"files"`), verifying `compute_bundle_digest()`, `<= 500 ms` `films.py`/`cli.py` cold boot, and `_assert_notebook_has_no_hardcoded_secrets` across all 6 tracked `.ipynb` files.
   - **T4.2:** Executes full live runtime verification against real GCS, real Gemini API compilation (zero `agy` / zero `craft-lookup`), real cron lock/noop/conditional launch, and live Google Colab Pro+ GPU sessions verifying all 5 acceptance gates in Spec 004 §8 (`{errors}` = zero).

---

### 3.3 Runtime Execution DAG (Per Cron / Manual Batch Run)

At runtime, a batch execution follows a strict hybrid sequential/parallel DAG:

1. **Stage R1 (Sequential — `< 5 ms`):** Acquire exclusive `fcntl.flock` on SSH Server Mac (`batch_orchestrator.py`). Exit cleanly if already active.
2. **Stage R2 (Sequential across `PENDING_COMPILE` jobs — `<= 15 s` target / `<= 45 s` cap per job):** Sweep `PENDING_COMPILE` website submissions through Gemini API (`gemini_compiler.py`), validating manifests & GCS assets and transitioning valid jobs to `QUEUED`. Fail-fast on `401`/`402`/`403` without aborting Stage R3.
3. **Stage R3 (Parallel 2-GET Pre-Check — `<= 3 s`):** Concurrently list `queue/episodes/` and `queue/swap/` covering metadata (`inspect_queues_demand`). If both have `0` eligible jobs, log clean no-op and terminate (`0` GPU compute units).
4. **Stage R4 (Conditionally Parallel across Queue Kinds, Strictly Sequential FIFO within Each Queue):**
   - Launch `MiniMax_H3_Episode_Batch.ipynb` (iff `episodes.eligible_gpu_count > 0`) and/or `MiniMax_H3_Character_Swap_Batch.ipynb` (iff `swap.eligible_gpu_count > 0`), running **in parallel** when `colab.max_concurrent_sessions >= 2` (using isolated browser profiles `films_batch_episodes` and `films_batch_swap`) or **sequentially** when `colab.max_concurrent_sessions == 1`.
   - Inside each warm Colab session:
     - **Warm Setup (1x Sequential):** GPU VRAM check -> ComfyUI + model download -> persistent ComfyUI server boot.
     - **Per-Job Loop (Sequential FIFO by `queued_at`):** Atomic OCC claim (`||` background `60 s` lease heartbeat thread) -> parallel GCS asset download -> sequential clip/window GPU rendering with immediate per-clip GCS checkpointing -> FFmpeg assembly + optional 3.0s CRT watermark + `{Web Delivery Packaging}` + atomic `feeds/catalog.json` CAS update -> job `COMPLETED` + local NVMe scratch purge.
     - **Teardown (Sequential — `<= 30 s`):** Emit `PLATODOOM_BATCH_RECEIPT_JSON` -> `runtime.unassign()` -> Selenium verifies receipt, records structured run log, and quits WebDriver.
