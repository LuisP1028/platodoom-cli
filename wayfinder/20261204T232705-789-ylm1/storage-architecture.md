# Storage Engine, Concurrency Control & ACID Consistency Architecture — `functional_specification_004.md`

**Run ID:** `20261204T232705-789-ylm1`  
**Authoring Role:** `storage-planner`  
**Domain Vocabulary:** Aligned with `LANGUAGE.md` (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`)  
**Governing Specs:** `wayfinder/20261204T232705-789-ylm1/refined-specification.md` (Spec 004), `functional_specification_003.md` (Spec 003), `wayfinder/20261204T232705-789-ylm1/codebase-map.md`

---

## 1. Executive Summary & Core Storage Thesis

This architecture defines the persistence layer, concurrency control, isolation boundaries, and crash-recovery mechanics for **PLATODOOM // FILMS** automated FIFO Google Colab batch rendering across three physically disconnected execution environments:
1. **`platodoom films` Operator Workstation** (local Studio HTTP server + UI)
2. **SSH Server Mac** (public website backend, Gemini API prompt compiler, and cron orchestrator)
3. **Google Colab Pro+ Workers** (ephemeral L4/A100/H100 GPU VMs executing `MiniMax_H3_Episode_Batch.ipynb` and `MiniMax_H3_Character_Swap_Batch.ipynb`)

**Core Storage Thesis:**  
Use **Sharded Object-Per-Job State in GCS** (`gs://<bucket>/queue/{episodes,swap}/<batch_job_id>.json`) augmented with **Inline GCS Custom Object Metadata (`metadata`) as a Covering Index**, **Single-Object Optimistic Concurrency Control (`ifGenerationMatch` CAS + Fencing Tokens)**, **Strict Topological Multi-Object Commit Ordering**, **POSIX `fcntl.flock` Mutual Exclusion on the SSH Server Mac**, and **Bounded Per-Job NVMe Scratch Hygiene on Colab**.

**Direct-Run Isolation Invariant:**  
The three `{Direct Studio Notebook}` workflows (`MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `MiniMax_H3_Character_Swap.ipynb`) NEVER read from or write to `queue/`. They share only `{GCS Single Source of Truth}` (`refs/`, `channels/`, `studio_assets/`, and `feeds/catalog.json`), preserving zero-queue-wait direct execution while sharing CAS-safe catalog projection.

---

## 2. Storage Engine Physics, Substrate Selection & Access Patterns

### 2.1 Substrate Evaluation: Why B+Trees, LSM-Trees, and Single-Blob Queues Fail Here

Because the SSH Server Mac, Studio workstations, and ephemeral Colab VMs share **zero common POSIX filesystem or persistent block volume**, the authoritative queue state MUST live in `{GCS Single Source of Truth}` (`gs://<bucket>/`). Evaluating candidate data structures against GCS network physics (`~80–250 ms` per HTTPS RTT from Mac; `~30–80 ms` inside GCP Colab):

| Candidate Engine / Layout | Write Amplification | Read Amplification (Queue Check) | Multi-Writer Contention | Crash Safety | Verdict |
|---|---|---|---|---|---|
| **Embedded B+Tree (SQLite) synced via GCS** | **Severe (`O(DB_bytes)`):** Updating a 200 B heartbeat requires uploading the entire `.db` binary blob. | **Severe:** Cold node must download full `.db` before querying 1 row. | **Catastrophic:** No concurrent multi-writer page locking over HTTP; full-file CAS aborts on any parallel write. | **Unsafe:** Colab preemption mid-upload or WAL mismatch risks split-brain / corrupt pages. | **REJECTED** |
| **Embedded LSM-Tree (RocksDB/LevelDB) synced via GCS** | **High:** SSTable compaction rewrites immutable files across GCS. | **High:** Manifest + SSTable fetches over HTTPS. | **Unsupported:** Single-writer engine; multi-host SSTable numbering collides. | **Unsafe** across disconnected hosts. | **REJECTED** |
| **Single Monolithic GCS Queue JSON (`queue/<kind>/index.json`)** | **High (`O(N)`):** Every 60 s heartbeat, enqueue, claim, or cancel rewrites all `N` jobs. | **Moderate (`O(N)`):** 1 GET, but payload grows unboundedly with history. | **Severe (`O(W)` hot-spot):** Worker heartbeats every `<= 60 s` cause `HTTP 412` aborts on website submissions and Studio UI cancellations. | **Safe** per object, but fails under `MAX_CAS_RETRIES = 5` during bursts. | **REJECTED** |
| **Sharded Object-Per-Job (`queue/<kind>/<batch_job_id>.json`) + Covering GCS Metadata + `archive/` Partition** | **`O(1)` (`~1.5–4 KiB` per job state transition)** | **`O(hot_set)` metadata-only:** `1` `list_objects(..., delimiter="/")` HTTP GET per queue (`~150 ms`), **0 `get_json` reads** to check emptiness/depths/profiles. | **`O(1)` isolated:** Heartbeat on Job A NEVER contends with Enqueue of Job B or Cancel of Job C. Contention exists *only* at the head job during simultaneous worker claim. | **Atomic per job** via GCS linearizable `ifGenerationMatch`. | **SELECTED** |

### 2.2 GCS Key-Prefix Partitioning & Covering Metadata Index Physics

GCS stores object keys in a globally consistent, lexicographically sorted metadata B-tree/Spanner-backed namespace exposed via `GET /storage/v1/b/<bucket>/o`. Calling `FilmsGCSStore.list_objects(prefix, delimiter="/", max_results=1000)` returns up to `1,000` object metadata entries in **a single HTTPS roundtrip**, including each object's `generation` and user-defined `metadata` dictionary (`_format_object_meta`, `platodoom/gcs_storage.py:939-964`).

To satisfy the **`<= 3 s` Conditional Queue Pre-Check budget** even after months of accumulation (`> 1,000` historical jobs), we combine **two physical optimizations**:

1. **Hot/Cold Prefix Partitioning (`delimiter="/"` Boundary):**
   - **Hot Partition:** `queue/episodes/<batch_job_id>.json` and `queue/swap/<batch_job_id>.json`. Contains all active jobs (`PENDING_COMPILE`, `QUEUED`, `CLAIMED`, `RENDERING`, `POST_PROCESSING`), all `FAILED` jobs awaiting retry/inspection, and recent terminal jobs (`COMPLETED`/`CANCELLED`).
   - **Cold Archive Partition:** `queue/episodes/archive/<YYYY-MM>/<batch_job_id>.json` and `queue/swap/archive/<YYYY-MM>/<batch_job_id>.json`.
   - When callers pass `delimiter="/"` to `list_objects("queue/episodes/", delimiter="/")`, GCS stops traversal at the `archive/` virtual directory (`prefixes: ["queue/episodes/archive/"]`) and returns **only** top-level hot objects. Historical volume adds **0 bytes and 0 ms** to the cron pre-check and worker claim scan.
   - **Lazy Compaction Policy:** Periodically (e.g., at the end of a cron orchestrator run or Studio maintenance sweep, never on the hot claim path), terminal `COMPLETED` and `CANCELLED` jobs older than `ARCHIVE_RETENTION_DAYS = 30` (or whenever hot terminal count exceeds `500`) are copied idempotently (`ifGenerationMatch=0`, ignoring `412` if already copied) to `archive/<YYYY-MM>/` and then deleted from the hot prefix. `FAILED` jobs are **never** auto-archived while awaiting operator triage unless explicitly dismissed or older than `90` days.

2. **GCS Custom Object Metadata as a Covering Index (Zero `get_json` Pre-Checks):**
   - If a naive pre-check listed `N = 50` hot jobs and fetched `get_json()` sequentially on each (`50 * ~120 ms = 6.0 s`), it would **violate the `<= 3 s` pre-check budget**.
   - Instead, every write to a queue job atomically embeds a compact (`< 350 B`, well under GCS's `8 KiB` custom metadata cap) `metadata` dictionary inside the multipart upload:
     - `bj_state`, `bj_queued_at`, `bj_lease_exp`, `bj_source`, `bj_channel`, `bj_profile`, `bj_attempt`, `bj_target`, `bj_exec_mode`.
   - **Resulting Physical Cost:**
     - **Cron / Manual Empty-Queue Pre-Check:** `2` `list_objects(..., delimiter="/")` calls (`queue/episodes/` and `queue/swap/`) = **`~200–500 ms` total** (`<= 300 ms` in parallel), **`0` `get_json` reads**, **`0` GPU compute units**.
     - **Warm Worker Profile Pre-Scan:** Before downloading optional LoRAs (`turbo_8step` or `swap_turbo_8step`), the batch notebook inspects `bj_profile` across eligible `QUEUED` jobs directly from `list_objects` metadata—avoiding unnecessary gigabyte weight downloads when only `30step` jobs are queued.
     - **Fallback Rule:** If a manually crafted object lacks `metadata["bj_state"]`, fall back to `get_json()` for that specific object only so correctness never breaks.

### 2.3 Workload & Access Pattern Matrix

| Operation | Frequency | Payload Size | GCS Roundtrips | Contention Profile | Latency Budget |
|---|---|---|---|---|---|
| **Conditional Queue Pre-Check** (Cron & `"Run Batch"`) | Per cron tick / manual click | `~5–200 KiB` list response | `2` (`list_objects` w/ `delimiter="/"`) | Zero (read-only) | `<= 3 s` (actual `~0.2–0.6 s`) |
| **Studio Enqueue** (`platodoom films`) | Interactive (`1..10`/hr) | `~2–4 KiB` job + existing manifest | `1` `head_object` + `1` `put_json(gen=0)` | Zero (unique `batch_job_id`) | `<= 1.5 s` |
| **Website Submit -> `PENDING_COMPILE`** (Spec 005) | Bursty (`0..50`/hr) | `~2–4 KiB` job JSON | `1` `put_json(gen=0)` | Zero (unique `batch_job_id`) | `<= 1.0 s` |
| **Gemini Compile Sweep** (`PENDING_COMPILE -> QUEUED`) | Per submit + cron pre-sweep | `~5–30 KiB` manifest + `~3 KiB` job | `1` manifest `put_json` + `N` asset `head` + `1` job CAS | Low (Mac `flock` + CAS) | `<= 15 s` target (`<= 45 s` cap) |
| **Atomic Worker Claim** | Once per job per worker | `~3 KiB` read + `~3 KiB` CAS write | `1` `list` + `1` `get_json` + `1` `put_json(gen=G)` | Low–Med (parallel workers race head only) | `<= 500 ms` (actual `~140 ms` in GCP) |
| **Lease Heartbeat & Progress** | Every `<= 60 s` while active | `~3 KiB` CAS write | `1` `get_json` + `1` `put_json(gen=G)` | Zero (fenced by `lease_token`) | `<= 300 ms` |
| **Per-Clip Checkpoint** | Once per `~8–9 min` clip | `5–10 MiB` MP4 (GCP-internal) | `1` resumable/multipart MP4 + `1` job CAS | Zero | `<= 5 s` |
| **Catalog Projection (`feeds/catalog.json`)** | Once per completed video | `~10–256 KiB` catalog JSON | `1` `video_meta` CAS + `1` `catalog` CAS | Low (Direct + 2 Batch workers max) | `<= 2 s` |
| **Studio UI Queue Panel Poll (`list_batch_jobs`)** | Every `5–10 s` when panel open | `~5–200 KiB` list response | `2` `list_objects` (`get_json` only on newly changed `generation`s via ETag/gen cache!) | Zero (read-only) | `<= 1.5 s` |

> **Studio UI Caching Note (`list_batch_jobs`):** To prevent Studio UI polling from doing `N` `get_json()` calls every 5 seconds when jobs are unchanged, `platodoom/batch_queue.py` (or `FilmsGCSStore`) should maintain an in-memory `(object_path, generation) -> parsed_doc` LRU cache (`max_entries=1000`). If `item["generation"]` matches the cached generation, zero `get_json()` network roundtrips occur!

---

## 3. Canonical GCS Namespace & Job Record Schema

### 3.1 GCS Path Hierarchy

```text
gs://<bucket>/
  channels/<channel_id>/
    episodes/<episode_id>/
      episode.json                          # Compiled Ref2VA manifest (immutable once QUEUED)
      clip_01.mp4 ... clip_NN.mp4           # Per-clip crash-resume checkpoints (unwatermarked)
      master_<episode_id>.mp4               # Archival assembled master
      master_<episode_id>_watermarked.mp4   # Optional 3.0s CRT watermark sibling
      web_<episode_id>.mp4                  # Faststart web proxy
      poster_<episode_id>.jpg               # Non-black thumbnail
      video_meta.json                       # Canonical video metadata (CAS)
    jobs/<job_id>/
      swap_job.json                         # Compiled Swap manifest (immutable once QUEUED)
      sam_mask_preview_<job_id>.mp4         # SAM 3.1 tracking preview
      swap_<job_id>.mp4                     # Archival swap output
      swap_<job_id>_watermarked.mp4         # Optional 3.0s CRT watermark sibling
      web_<job_id>.mp4                      # Faststart web proxy
      poster_<job_id>.jpg                   # Non-black thumbnail
      run_receipt.json                      # Execution & adapter/SHA-256 telemetry
      video_meta.json                       # Canonical video metadata (CAS)
  feeds/
    catalog.json                            # Public feed catalog index (CAS, <= 5 retries)
  submissions/
    <submission_id>/...                     # Spec 005 raw uploaded inputs prior to compile
  queue/
    episodes/
      <batch_job_id>.json                   # Hot Episode/Custom-Scene FIFO job state
      archive/<YYYY-MM>/<batch_job_id>.json # Cold compacted terminal jobs (> 30d)
    swap/
      <batch_job_id>.json                   # Hot Character-Swap FIFO job state
      archive/<YYYY-MM>/<batch_job_id>.json # Cold compacted terminal jobs (> 30d)
```

### 3.2 `BatchJobRecord` JSON Schema (`schema_version: 1`)

Every object under `queue/{episodes,swap}/<batch_job_id>.json` conforms strictly to:

```json
{
  "schema_version": 1,
  "batch_job_id": "bj_20261204T232705Z_a1b2c3d4",
  "queue_kind": "episodes",
  "source": "website",
  "state": "QUEUED",
  "channel_id": "knightcore",
  "target_id": "ep_20261204_232705_a1b2",
  "manifest_object_path": "channels/knightcore/episodes/ep_20261204_232705_a1b2/episode.json",
  "submission_object_path": "submissions/sub_a1b2c3d4/submission.json",
  "render_profile": "realism_30step",
  "aspect_ratio": "9:16",
  "clip_count": 1,
  "execution_mode": "full_episode",
  "watermark_enabled": true,
  "created_at": "2026-12-04T23:27:05.123456Z",
  "queued_at": "2026-12-04T23:27:14.456789Z",
  "started_at": null,
  "completed_at": null,
  "updated_at": "2026-12-04T23:27:14.456789Z",
  "attempt": 0,
  "max_transient_retries": 2,
  "worker_id": null,
  "lease_token": null,
  "claimed_at": null,
  "heartbeat_at": null,
  "lease_expires_at": null,
  "cancel_requested": false,
  "progress": {
    "stage": "QUEUED",
    "completed_clips": 0,
    "total_clips": 1,
    "current_clip": 0,
    "detail": "Compiled via Gemini API and verified in GCS."
  },
  "compile_input": null,
  "last_error": null,
  "outputs": null
}
```

**Schema Invariants:**
1. **Timestamp Precision & Monotonic FIFO Tie-Breaker:** `queued_at` MUST be formatted as fixed-width UTC ISO-8601 with microsecond precision (`YYYY-MM-DDTHH:MM:SS.ffffffZ`, e.g., `datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")`), ensuring lexicographical string sorting equals chronological UTC ordering. Ties are broken deterministically by `(queued_at ASC, batch_job_id ASC)`.
2. **`batch_job_id` Uniqueness & Slug Safety:** Matches `^[a-z0-9][a-z0-9_-]{3,79}$` (e.g., `bj_<YYYYMMDDTHHMMSSZ>_<8-hex-random>`), safe for GCS object names and local NVMe scratch directories.
3. **Immutable Manifest Pointer Once `QUEUED`:** The full `episode.json` / `swap_job.json` stays at its canonical `channels/<cid>/...` location (preserving Spec 003 asset/manifest layout and direct-notebook compatibility). The queue record stores only lightweight execution hints (`render_profile`, `aspect_ratio`, `clip_count`, `execution_mode`, `watermark_enabled`) and `manifest_object_path`.
4. **`compile_input` Staging:** Populated ONLY while `source == "website"` and `state == "PENDING_COMPILE"` (holds user scenario/preset, selected channel, requested `aspect_ratio`, attached `refs/` paths, or swap `source_video` + `character_image` + `sam_target_description`). Cleared (`null`) or retained purely as an audit summary once compiled into `manifest_object_path`.
5. **`attempt` Semantics:** Integer in `[0, 3]` (`0` = never claimed; `1` = initial execution; `2` = automatic retry #1; `3` = automatic retry #2). Matches Spec 004 Section 2.3: *"up to `2` automatic retries (`3` total attempts) before transitioning to `FAILED`"*.

### 3.3 Covering GCS Custom Object Metadata Contract

Every `put_json` / `cas_update_json` write to `queue/{episodes,swap}/<batch_job_id>.json` MUST atomically attach the following GCS custom `metadata` keys (`all string values`, `<= 350 B` total):

| Metadata Key | Source Field | Purpose in `list_objects` Scans |
|---|---|---|
| `bj_schema` | `"1"` | Identifies valid batch job record |
| `bj_id` | `batch_job_id` | Tie-break sort key |
| `bj_state` | `state` | Filter `QUEUED` / active / terminal without `get_json` |
| `bj_queued_at` | `queued_at` or `""` | Exact FIFO ascending sort key |
| `bj_lease_exp` | `lease_expires_at` or `""` | Detect stale-lease reclamation without `get_json` |
| `bj_source` | `source` | Studio UI badge (`studio` / `website`) |
| `bj_channel` | `channel_id` | UI filtering & summary |
| `bj_profile` | `render_profile` | Warm notebook conditional LoRA preload check |
| `bj_attempt` | `str(attempt)` | Track retry count in list view |
| `bj_target` | `target_id` | Links directly to `episode_id` or `job_id` |

**Required `FilmsGCSStore` Enhancement (`platodoom/gcs_storage.py`):**  
`put_json` and `cas_update_json` currently do not forward `custom_metadata` to `put_bytes` (even though `put_bytes` and `_upload_multipart_bytes` already support `custom_metadata` at `platodoom/gcs_storage.py:1656,1867`). Extending `put_json` and `cas_update_json` with an optional backward-compatible `custom_metadata` parameter (dict or callable `(next_doc) -> Mapping[str, str]`) guarantees that the JSON payload and covering metadata update in **one atomic GCS multipart commit**.

---

## 4. Deterministic Job State Machine & Transitions

### 4.1 Valid State Transitions

| From State | To State | Trigger / Actor | Guards & Side Effects |
|---|---|---|---|
| *(absent)* | `PENDING_COMPILE` | Website submit (Spec 005) | `ifGenerationMatch=0`. `queued_at = null`, `attempt = 0`. |
| *(absent)* | `QUEUED` | Studio enqueue (`platodoom films`) | Pre-validates manifest + `validate_*_assets_on_gcs`. `ifGenerationMatch=0`. Sets `queued_at = now_utc()`, `attempt = 0`. |
| `PENDING_COMPILE` | `QUEUED` | SSH Mac Gemini Compiler | Validates compiled manifest + GCS assets, writes `manifest_object_path`, sets `queued_at = now_utc()`, `last_error = null`. |
| `PENDING_COMPILE` | `FAILED` | SSH Mac Gemini Compiler | **Only** on structural/validation submission errors (corrupt upload, missing ref, >15.0s swap video). Fatal Gemini `401/402/403` leaves `state = PENDING_COMPILE` with `last_error` populated and aborts the compile sweep so `QUEUED` jobs are unblocked. |
| `PENDING_COMPILE` \| `QUEUED` | `CANCELLED` | Operator Cancel (`platodoom films`) | Immediate CAS transition; sets `completed_at = now_utc()`, `cancel_requested = true`. |
| `QUEUED` | `CLAIMED` | Batch Colab Worker | CAS claim at FIFO head. Sets `worker_id`, fresh `lease_token`, `claimed_at = now_utc()`, `heartbeat_at = now_utc()`, `lease_expires_at = now + 900s`, `attempt += 1`. |
| `CLAIMED` \| `RENDERING` \| `POST_PROCESSING` | `CLAIMED` | Batch Colab Worker (Lease Reclaim) | Allowed **only** if `lease_expires_at < now_utc()` AND `attempt < 1 + max_transient_retries` (`< 3`). **Preserves original `queued_at`** so reclaimed job stays at FIFO head! Generates new `lease_token` & `worker_id`, `attempt += 1`. |
| `CLAIMED` \| `RENDERING` \| `POST_PROCESSING` | `FAILED` | Batch Colab Worker (Reclaim Exhausted) | When `lease_expires_at < now_utc()` AND `attempt >= 3`: CAS transitions to `FAILED` (`error_code="LEASE_RETRIES_EXHAUSTED"`), releasing head of queue so subsequent jobs proceed. |
| `CLAIMED` | `RENDERING` | Active Fenced Worker | Requires `lease_token` match. Sets `started_at` (if null), renews `heartbeat_at` + `lease_expires_at`. |
| `RENDERING` | `RENDERING` | Active Fenced Worker | Heartbeat (`<= 60 s`) or clip checkpoint progress update. Requires `lease_token` match. |
| `RENDERING` | `POST_PROCESSING` | Active Fenced Worker | All clips verified / SAM + H3 Relay done. Requires `lease_token` match; renews lease. |
| `POST_PROCESSING` | `COMPLETED` | Active Fenced Worker | Executed **only after** `web_*.mp4`, `poster_*.jpg`, `video_meta.json`, and `feeds/catalog.json` commit succeed. Requires `lease_token` match and `cancel_requested == false`. |
| `CLAIMED` \| `RENDERING` \| `POST_PROCESSING` | `QUEUED` | Active Fenced Worker (Transient Error) | On transient error when `attempt < 3`: **preserves `queued_at`** (retains FIFO priority), clears `worker_id`/`lease_token`/`lease_expires_at`, records `last_error`. |
| `CLAIMED` \| `RENDERING` \| `POST_PROCESSING` | `FAILED` | Active Fenced Worker | On structural/permanent error (Attempt 1) OR transient error when `attempt >= 3`. Clears lease fields, records `last_error`, cleans NVMe scratch, worker advances to next FIFO job. |
| `CLAIMED` \| `RENDERING` \| `POST_PROCESSING` | `CANCELLED` | Operator Cancel (`platodoom films`) | Sets `cancel_requested = true`, `state = CANCELLED`, `completed_at = now_utc()`. Active worker detects on next heartbeat/pre-publish check, aborts before `feeds/catalog.json` write, cleans scratch, advances to next job. |
| `FAILED` | `QUEUED` | Operator Retry (`platodoom films`) | Resets `attempt = 0`, clears `last_error`/`worker_id`/`lease_token`/`lease_expires_at`, sets fresh `queued_at = now_utc()` (re-enqueues cleanly at tail). |

---

## 5. Concurrency Control Protocols

### 5.1 Protocol Selection: Single-Object OCC (`ifGenerationMatch`) + Fencing Tokens + Local `flock`

Pessimistic 2PL (distributed lock service) is rejected because it adds external lock infrastructure (Redis/Spanner/Firestore) outside `{GCS Single Source of Truth}` and fails poorly under Colab disconnects. Instead, we layer three deterministic protocols:

1. **GCS Object-Level Optimistic Concurrency Control (`ifGenerationMatch`):**
   - Creation uses `ifGenerationMatch=0` (strictly fail-if-exists, `412` on collision).
   - Mutation uses `FilmsGCSStore.cas_update_json` (`get_json` -> pure state-machine validation -> `put_json(..., if_generation_match=gen)`).
   - Bounded retry on `412`: `MAX_CAS_RETRIES = 5` (`6` total attempts) with truncated exponential backoff `min(1.6, 0.1 * 2^attempt) + jitter(0, 0.05)` (`platodoom/gcs_storage.py:1985-1988`).

2. **Strict FIFO Claim Algorithm (`<= 500 ms` Budget):**
   - Step 1: Call `list_objects(f"queue/{kind}/", delimiter="/")` (`~40–80 ms` inside GCP Colab).
   - Step 2: Filter items locally using covering metadata (`bj_state`, `bj_lease_exp`, `bj_queued_at`):
     - Eligible if `bj_state == "QUEUED"` OR (`bj_state in {"CLAIMED", "RENDERING", "POST_PROCESSING"}` AND `bj_lease_exp < now_utc()`).
     - (If any item lacks `bj_state`, perform targeted `get_json` on that item.)
   - Step 3: Sort eligible candidates by `(bj_queued_at ASC, bj_id ASC)`.
   - Step 4: Loop through sorted candidates (only reading `get_json` for the head candidate):
     - Read `(doc, gen) = gcs.get_json(obj_path)`.
     - Re-verify eligibility against authoritative `doc` (guards against stale list snapshot): skip if `cancel_requested` or terminal or valid active lease.
     - If stale-lease candidate has `doc["attempt"] >= 1 + doc["max_transient_retries"]` (`>= 3`), perform CAS transition to `FAILED` (`LEASE_RETRIES_EXHAUSTED`) and continue to next candidate.
     - Otherwise construct `CLAIMED` document with `worker_id`, fresh `lease_token = uuid4().hex`, `attempt = int(doc["attempt"]) + 1`, `lease_expires_at = now + 900s`, and call `put_json(obj_path, next_doc, if_generation_match=gen, custom_metadata=...)`.
     - If `put_json` raises `412 PRECONDITION_FAILED` (another worker claimed or operator cancelled concurrently), immediately advance to the next candidate in the sorted list (`0` duplicate claims).
   - **Total Claim Cost:** `1 list + 1 get + 1 put` = **`~140 ms` inside Colab**, well inside `<= 500 ms`.

3. **Fencing Tokens (`lease_token`) Against Zombie Workers:**
   - Every active worker holds an ephemeral `lease_token` generated at `CLAIMED` time and stored in the job record.
   - **Invariant:** Every heartbeat, progress update, failure transition, and pre-publication gate executes a CAS check asserting `current_doc["lease_token"] == my_lease_token` and `not current_doc["cancel_requested"]` and `current_doc["state"] not in {"CANCELLED", "COMPLETED", "FAILED"}`.
   - If a stalled/preempted Worker A wakes up after Worker B reclaimed the job (`lease_token` changed), Worker A fails its local fencing check immediately (`LEASE_LOST_TO_NEWER_WORKER`), aborts local work, cleans scratch, and exits or moves on—**guaranteeing Worker A can never overwrite Worker B's progress or publish a duplicate entry to `feeds/catalog.json`**.

4. **SSH Server Mac Mutual Exclusion (`fcntl.flock`):**
   - **Orchestrator Lock (`~/.platodoom/run/batch_orchestrator.lock`):** Cron ticks acquire `fcntl.flock(fd, LOCK_EX | LOCK_NB)`. If already held (`BlockingIOError`), the overlapping cron tick logs `"ORCHESTRATOR_LOCK_BUSY"` and exits cleanly in `< 50 ms` without launching duplicate Selenium/Brave sessions.
   - **Session Cap Ledger (`~/.platodoom/run/batch_sessions.json`):** Updated atomically (`0o600`, temp file + `fsync` + `os.replace`) while holding `orchestrator.lock`, tracking active PIDs and queue kinds so launches never exceed `colab.max_concurrent_sessions` (default `3`, configurable down to `1`).
   - **Per-Job Compile Lock (`~/.platodoom/run/compile_<batch_job_id>.lock`):** Both immediate website-submission compilation and the cron compile sweep run on the SSH Server Mac. Acquiring `LOCK_EX | LOCK_NB` per `batch_job_id` prevents two local processes from issuing redundant Gemini API calls for the same `PENDING_COMPILE` job, while GCS `ifGenerationMatch` remains the authoritative commit guard.

---

## 6. Isolation Levels & Anomaly Prevention

### 6.1 Isolation Guarantees

- **Single-Object Isolation:** **Strict Linearizability (External Consistency)**. GCS guarantees strong global read-after-write, read-after-metadata-update, read-after-delete, and read-after-list consistency. Combined with `ifGenerationMatch`, every single-object CAS transition is strictly serializable.
- **Multi-Object Isolation (Manifest <-> Queue Job <-> Clips <-> `video_meta.json` <-> `feeds/catalog.json`):**  
  GCS lacks multi-object atomic transactions (`BEGIN/COMMIT` across keys). Rather than simulating expensive distributed 2PC locks, we enforce **Causal Topological Commit Ordering + Idempotent Artifacts**:
  1. **Enqueue Topological Order:** Media Refs (`refs/`, `channels/`) $\rightarrow$ Manifest (`episode.json` / `swap_job.json`) $\rightarrow$ Asset `head_object` verification $\rightarrow$ Queue Job (`QUEUED`, `ifGenerationMatch=0`).
  2. **Clip Checkpoint Order:** Local `ffprobe` validation $\rightarrow$ `clip_XX.mp4` upload $\rightarrow$ Fenced CAS update of `progress.completed_clips`.
  3. **Publication Topological Order:** Archival master + optional watermark + `sam_mask_preview` + `run_receipt.json` $\rightarrow$ **Fenced Cancellation Check** (`lease_token` match & `cancel_requested == false`) $\rightarrow$ `{Web Delivery Packaging}` (`web_*.mp4` $\rightarrow$ `poster_*.jpg` $\rightarrow$ `video_meta.json` CAS $\rightarrow$ `feeds/catalog.json` CAS) $\rightarrow$ Fenced Queue Job CAS (`POST_PROCESSING -> COMPLETED`).

**Justification of Multi-Object Relaxation:**  
Read-only consumers (`{Public TikTok-Style Website}` reading `feeds/catalog.json`, workers reading `QUEUED` jobs) **never** observe dangling pointers or half-written media because every referenced artifact is committed and verified *before* its parent index (`queue/<kind>/<id>.json` or `feeds/catalog.json`) points to it. If a crash occurs between `feeds/catalog.json` projection and marking the queue job `COMPLETED`, lease reclamation re-runs `package_rendered_video_for_web`, which is **idempotent** by `(channel_id, video_id, video_kind)` (preserving `hidden`/`custom_tags` and deduplicating catalog entries via `cas_update_json`).

### 6.2 Anomaly Prevention Matrix

| Classic Anomaly | Concrete Manifestation in Batch System | Exact Prevention Mechanism |
|---|---|---|
| **Dirty Read** | Worker claims a `PENDING_COMPILE` job before Gemini finishes, or website reads `feeds/catalog.json` before `web_*.mp4` / `poster_*.jpg` exist. | State filter (`QUEUED` only) + Enqueue & Publication Topological Commit Order (`package_rendered_video_for_web` uploads media blobs *before* `video_meta.json` and `feeds/catalog.json`). |
| **Lost Update** | (a) Two Colab workers + Direct Studio finish concurrently and overwrite each other in `feeds/catalog.json`.<br>(b) Heartbeat overwrites operator `CANCELLED` flag. | (a) `cas_update_json` with `ifGenerationMatch` (`MAX_CAS_RETRIES = 5`) on `feeds/catalog.json`.<br>(b) Heartbeat uses `cas_update_json` preserving `cancel_requested` / rejecting update if `state == "CANCELLED"`. |
| **Phantom Read** | `list_objects` returns a job as `QUEUED`, but another worker claims it or operator cancels it 50 ms later before `get_json`. | Claim protocol re-reads authoritative `doc, gen` and commits via `ifGenerationMatch=gen`; `412` aborts cleanly and moves to the next candidate. |
| **Write Skew** | (a) Two cron ticks inspect non-empty queues concurrently and each launch Colab, exceeding `colab.max_concurrent_sessions`.<br>(b) Stalled Worker A and Reclaiming Worker B both finish and publish. | (a) SSH Mac `fcntl.flock(LOCK_EX \| LOCK_NB)` serializes orchestrator ticks + `batch_sessions.json` tracks live sessions.<br>(b) Monotonic `lease_token` fencing checked in CAS before every write and pre-publication gate. |

---

## 7. Durability, Crash Recovery, Lease Physics & Local Disk Hygiene

### 7.1 Lease Heartbeat & Stale-Reclamation Physics

- **`HEARTBEAT_INTERVAL_SEC = 60` (`<= 60 s` budget):**  
  - **CRITICAL IMPLEMENTATION CONSTRAINT:** ComfyUI `/history` polling for a single 30-step MiniMax-H3 clip runs **`~480–540 s` (`~8–9 min`)**. A naive synchronous loop that only heartbeats between clips would trigger stale-lease reclamation mid-clip!
  - Therefore, heartbeat renewal MUST run inside a **lightweight background thread (or inside the ComfyUI 5–10 s polling loop)** every `<= 60 s`, renewing `heartbeat_at = now_utc()` and `lease_expires_at = now_utc() + 900 s` via fenced CAS.
- **`STALE_LEASE_SEC = 900` (`15 min`, matching `<= 15 min` budget):**
  - Provides `15x` tolerance over the `60 s` heartbeat interval to absorb transient Colab CPU/network stalls without false preemption, while guaranteeing crashed/preempted Colab sessions are reclaimed within `<= 15 min`.

### 7.2 Per-Clip Checkpointing & Crash-Resume WAL Semantics

For `MiniMax_H3_Episode_Batch.ipynb`, GCS object `channels/<cid>/episodes/<ep_id>/clip_XX.mp4` acts as the **durable write-ahead checkpoint** (identical path layout to `MiniMax_H3_Episode_Engine.ipynb`):
1. Before rendering `clip_i` (`1..clip_count`), worker checks `head_object(f"channels/{cid}/episodes/{ep_id}/clip_{i:02d}.mp4")`.
2. If present in GCS, worker downloads it to local NVMe scratch and runs local `ffprobe` integrity verification (`duration >= 1.5 s`, valid video stream). If valid, **skips rendering `clip_i`**.
3. If absent or corrupt locally, worker renders `clip_i`, validates with `ffprobe`, uploads `clip_{i:02d}.mp4` (`conflict_policy="replace"`—safe because `lease_token` guarantees single active writer), and updates `progress.completed_clips` via fenced CAS.
4. Because `clip_XX.mp4` is uploaded **before** `progress.completed_clips` is updated, a crash between upload and job CAS still resumes cleanly from `clip_{i+1}` (verified via GCS `head_object` + `ffprobe`).

### 7.3 Error Classification & Fail-Fast Boundaries

| Failure Class | Examples | State Transition & Retry Behavior |
|---|---|---|
| **Structural / Validation (Permanent)** | Missing referenced GCS asset (`404`), `SAM_TARGET_NOT_FOUND` (zero-mask across frames), `LORA_SHA256_MISMATCH`, forbidden `r34l1sm` LoRA/token, corrupt source video, invalid manifest schema | **Immediate `FAILED` on Attempt 1** (`retryable=false`). Releases lease, cleans NVMe scratch, advances immediately to next FIFO job (poison job never stalls queue). |
| **Transient Runtime / Infra** | Colab VM disconnect / stale lease expiration, GCS `429`/`5xx`/network timeout, transient ComfyUI socket failure, transient Gemini `429`/`503` | Up to **`2` automatic retries (`attempt < 3`)**. Preserves original `queued_at` (stays at FIFO head for crash-resume). On `attempt >= 3`, transitions to `FAILED`. |
| **Gemini Auth / Billing Fatal (`401`/`402`/`403`)** | Invalid/revoked Gemini API key or billing disabled during SSH Mac compile sweep | **Fail-fast circuit breaker:** Immediately halts remaining Gemini calls in that sweep, writes diagnostic `last_error` (`GEMINI_AUTH_FAILED` / `GEMINI_BILLING_REQUIRED`) onto the affected `PENDING_COMPILE` job(s) (preserving `state="PENDING_COMPILE"` so fixing credentials auto-recovers without manual retry), logs fatal error, and **proceeds to Step 2 Queue Inspection** so existing `QUEUED` jobs still run. |

### 7.4 Local Durability & Hygiene (SSH Server Mac & Colab NVMe)

- **SSH Server Mac (`~/.platodoom/`):**
  - Staged notebooks (`0o600`, verified secret-free via `_assert_notebook_has_no_hardcoded_secrets`), `batch_sessions.json`, and lockfiles write via `tempfile` in same directory $\rightarrow$ `os.chmod(0o600)` $\rightarrow$ `os.fsync(fd)` $\rightarrow$ `os.replace()` $\rightarrow$ parent directory `fsync`.
  - Structured orchestrator logs append to `~/.platodoom/logs/batch_orchestrator.jsonl` with bounded size rotation (`10 MiB`, keep 5 rotations).
- **Google Colab Pro+ Local NVMe:**
  - ComfyUI base weights + LoRAs (`/content/ComfyUI/models/`) and cached watermark logo (`/content/platodoom_cache/platodoom_logo.png`) persist across consecutive jobs within the same warm batch session.
  - Per-job scratch (`/content/batch_scratch/<batch_job_id>/`) is **deleted unconditionally in `try/finally`** after job completion, failure, or cancellation.
  - Before claiming each new job, worker checks `shutil.disk_usage("/content").free >= 15 * 1024**3` (`>= 15 GiB`). If below `15 GiB` even after scratch cleanup, worker refuses to claim new jobs, logs `DISK_LOW_WATERMARK`, prints receipt, and invokes `runtime.unassign()`.
- **Graceful Session Wall-Clock Guard & Zero-Idle Unassign:**
  - Configurable `SESSION_SOFT_LIMIT_SEC = 36000` (`10 hours`) checked **between jobs** before claiming. When exceeded OR when `0` eligible jobs remain, the notebook prints a structured JSON batch receipt and executes `google.colab.runtime.unassign()` within `<= 30 s`.

---

## 8. Implementation Interfaces & Handoff Boundaries

1. **`platodoom/gcs_storage.py`:** Add backward-compatible `custom_metadata` parameter to `put_json` and `cas_update_json` (forwarding to `put_bytes`). No changes to `CANONICAL_GCS_PREFIXES` (`queue/` is already whitelisted at L56).
2. **`platodoom/batch_queue.py` (New Pure-Stdlib Core Module):** Implement `BatchQueueStore` wrapping `FilmsGCSStore` for `enqueue_episode_job`, `enqueue_swap_job`, `enqueue_pending_compile_job`, `list_batch_jobs` (with `generation`-keyed in-memory cache), `has_eligible_jobs` (`<= 3 s` metadata-only check), `claim_next_job`, `heartbeat_job`, `transition_job_state`, `cancel_batch_job`, `retry_batch_job`, and `compact_archived_jobs`. Keep imports pure-stdlib (`<= 500 ms` `platodoom films` cold-boot budget).
3. **`platodoom/config.py`:** Add optional `batch` config block (`heartbeat_interval_sec: 60`, `stale_lease_sec: 900`, `max_transient_retries: 2`, `session_soft_limit_sec: 36000`, `archive_retention_days: 30`) preserving all existing `colab`, `storage`, and `films` keys.
4. **Warm Colab Notebooks (`MiniMax_H3_Episode_Batch.ipynb`, `MiniMax_H3_Character_Swap_Batch.ipynb`):** Embed lightweight self-contained GCS queue client helpers matching the exact `BatchJobRecord` schema, `bj_*` custom metadata keys, `ifGenerationMatch` claim/heartbeat/fencing rules, and `package_rendered_video_for_web` contract (mirroring the self-contained pattern in `MiniMax_H3_Episode_Engine.ipynb`).
