# Storage & Consistency Architecture — `functional_specification_003.md`

**Run ID:** `20261204T185859-592-vnt0`  
**Role:** `storage-planner`  
**Target GCP Project:** `986841091516` (`gs://<bucket>/`)  
**Governing Vocabulary:** [`LANGUAGE.md`](../../LANGUAGE.md) (`{GCS Single Source of Truth}`, `{Web Delivery Packaging}`, `{Custom Clip Builder}`, `{Direct Studio Notebook}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`)

---

## 1. Architectural Shift: Eliminating Google Drive Coupling

The current codebase persists all media and manifests across `FilmsDriveClient` (`platodoom/films.py:1865`) and `ChannelDriveStore` (`platodoom/channels.py:3027`), backed by opaque Google Drive `file_id`s, parent-folder graph queries, a local folder-ID cache (`~/.platodoom/films_drive_folders.json`), and interactive `google.colab.drive.mount("/content/drive")` FUSE mounts in Colab.

This architecture has three structural bottlenecks:
1. **O(N) Metadata Traversal & FUSE Stalls:** Listing episodes or resolving references requires multi-step Drive query trees (`_find_or_create_folder`, `_verify_folder_id`, `_list_folder_files` per episode) plus slow Drive FUSE synchronization inside Colab.
2. **Opaque ID Indirection:** Manifests (`episode.json`, `channel.json`) rely on mutable `drive_file_id` + `drive_rel_path` pairs, creating split-brain drift if files move or if multiple clients share a library.
3. **Interactive OAuth Gate:** Colab cannot run unattended without Selenium auto-clicking Drive mount dialogs (`COLAB_AUTO_CONFIRM_DIALOGS_JS` in `platodoom/films_colab.py:61`).

Replacing Drive with a **single GCS bucket** (`gs://<bucket>/` in project `986841091516`) unifies Studio (`platodoom films`), Direct Colab Notebooks, future Spec 004 FIFO Batch Workers, and future Spec 005 Public Website Readers on **path-addressed immutable objects** with strong global consistency. **Zero live dual-storage mirroring** is permitted after migration.

---

## 2. Storage Engine Physics & Access Patterns

Because `platodoom` spans local CLI control-plane state, high-throughput media blobs, and low-QPS catalog metadata, the persistence layer partitions data into **four distinct storage tiers** matched to their physical read/write access patterns rather than forcing an external RDBMS (PostgreSQL/SQLite) or Drive folder graph.

| Tier | Physical Medium & Data Structure | Access Pattern & Hot Path | Read / Write / Space Amplification |
|---|---|---|---|
| **Tier 1: Immutable Binary Media Blobs** (`refs/`, `studio_assets/`, `sets/`, `music/`, `clip_*.mp4`, `master_*.mp4`, `web_*.mp4`, `poster_*.jpg`, `swap_*.mp4`, `*_watermarked.mp4`) | GCS Distributed Object Store (immutable object versions indexed by lexicographical key prefix) | Write-once (upload/render), read-many via HTTP `Range` (`206 Partial Content`) or Colab batch fetch (`<= 3 s` per clip ref set) | **Write Amp = 1.0×** (single streaming resumable/multipart PUT with `<= 16 MiB` buffer). **Read Amp = 1.0×** (direct key GET / range slice; zero folder-ID resolution). **Space Amp:** `~1.0×` archival + `<= 25%` `web_*.mp4` proxy + `<= 150 KiB` `poster_*.jpg` (~80% viewer egress reduction). |
| **Tier 2: Public Feed Covering Index** (`feeds/catalog.json`) | Single compact JSON document in GCS (`<= 256 KiB` for up to 500 videos; ~500 B/entry), versioned by GCS `generation` | Read-heavy (`<= 1.5 s` warm / `<= 3 s` cold; single GET for all feeds). Low-QPS writes on render completion or Hide/Tag/Delete. | **Read Amp = O(1)** (1 GET replaces `O(channels × episodes)` prefix scans). **Write Amp = O(catalog_size)** (`<= 256 KiB` full-object CAS rewrite). *Scaling boundary:* valid up to ~2,000 entries (`~1 MiB`); beyond that, shard per-channel without changing `video_meta.json`. |
| **Tier 3: Per-Entity Authoritative Manifests** (`channel.json`, `episode.json`, `swap_job.json`, `video_meta.json`, `run_receipt.json`) | Prefix-partitioned JSON documents in GCS, versioned by GCS `generation` | Point GET/PUT by deterministic key (`channels/<cid>/...`). No multi-row joins. | **Read/Write Amp = 1.0×**. Eliminates Drive's N+1 parent queries (`list_episodes` drops from `1 + E` API calls to `1` prefix listing + optional metadata reads). |
| **Tier 4: Local Control Plane & Ephemeral Buffers** (`~/.platodoom/config.json`, `ThumbnailLRUCache`, `OrthoPreviewStagingStore`, `0o600` temp files) | Local POSIX file (`atomic_write_json`), in-memory `OrderedDict` LRU, and `0o700`/`0o600` `tempfile` scratch | Frequent local config reads (`<= 500 ms` server boot), thumbnail cache hits (`64 MiB` / `512` items), bounded `<= 16 MiB` transcode/watermark streaming | **Read Amp = 0 network calls** on warm thumbnail cache hit. Zero disk-backed SQLite/WAL bloat for transient previews. |

### 2.1 Why Object Prefix Partitioning + Covering Index Beats B+Tree / LSM RDBMS Here
- **No Always-On DB Daemon or Connection Pool:** `platodoom films` is an on-demand localhost CLI server (`<= 500 ms` cold boot) and Colab jobs run on ephemeral GCP VMs. Hosting Cloud SQL / Postgres or syncing a shared SQLite file over GCS introduces connection latency, VPC/auth complexity, or distributed-lock split-brain.
- **Immutability Eliminates Compaction & Page-Split Overhead:** Video files (`5–250 MiB`) are never mutated in place. GCS object generation atomicity replaces B+Tree page latches and LSM SSTable compaction for media blobs.
- **Deterministic Key Partitioning:**
  ```text
  gs://<bucket>/
    studio_assets/platodoom_logo.png
    refs/{people,scenes,assets/{props,weapons,vehicles},videos,voices}/<filename>
    channels/<channel_id>/
      channel.json
      sets/<filename>
      music/<filename>
      episodes/<episode_id>/
        episode.json
        clip_01.mp4 ... clip_NN.mp4         (or draft_clip_01.mp4 ...)
        master_<episode_id>.mp4             (or draft_master_<episode_id>.mp4)
        master_<episode_id>_watermarked.mp4
        web_<episode_id>.mp4
        poster_<episode_id>.jpg
        video_meta.json
      jobs/<job_id>/
        swap_job.json
        sam_mask_preview_<job_id>.mp4
        swap_<job_id>.mp4
        swap_<job_id>_watermarked.mp4
        web_<job_id>.mp4
        poster_<job_id>.jpg
        run_receipt.json
        video_meta.json
    feeds/catalog.json
    queue/{episodes,swap}/                  (reserved Spec 004)
    submissions/                            (reserved Spec 005)
  ```
- **API Identifier Mapping (Backwards-Compatible Studio UI Keys):** Every API item returned to `platodoom films` replaces Drive `id` with the **URL-encoded canonical GCS object path** (e.g., `refs/people/knight_1.png` as `id` / `object_path`, plus `gcs_uri = "gs://<bucket>/refs/people/knight_1.png"` and `generation`). All path inputs MUST be validated against traversal (`..`, leading `/`, null bytes) and restricted to canonical prefixes (`refs/`, `channels/`, `studio_assets/`, `feeds/`).

---

## 3. Canonical Data & Manifest Schemas

### 3.1 Local Config (`~/.platodoom/config.json`)
Already defined in `platodoom/config.py:35-41` (`storage.gcs_bucket`, `storage.gcs_project_id` defaulting `"986841091516"`). Extend `films.channels.<cid>` (and `DEFAULT_USER_CONFIG_SCHEMA["films"]["channels"]["knightcore"]`):
- `aspect_ratio`: `"9:16"` (default) | `"16:9"`
- `episode_mode`: `"multi_scenario_montage"` | `"continuous_narrative"` | `"custom_clip_builder"`
- `default_clip_count`: integer (`1..24`; default `6` for montage, `1+` for custom builder)
- **Security rule (`0o600`):** Credentials/tokens remain strictly in `~/.platodoom/` (`0o600`) or ADC/Colab Secrets—never in project `.platodoom.json` or `.ipynb` templates.

### 3.2 `channel.json` (`channels/<channel_id>/channel.json`)
Extends `build_default_channel_manifest` (`platodoom/channels.py:2243`):
- `schema_version`: `2` (backward-compatible additive fields)
- `aspect_ratio`: `"9:16"` (new channel default) | `"16:9"`
- `width`, `height`: derived from `aspect_ratio` + active `render_profile` (`768×1344` or `544×960` for `9:16`; `1344×768` or `960×544` for `16:9`; strictly 32px-aligned)
- `min_clips`: `1` (lowered from `3`); `max_clips`: `24` (raised from `8`)
- `episode_mode`: supports `"custom_clip_builder"` alongside existing modes.

### 3.3 `episode.json` (`channels/<channel_id>/episodes/<episode_id>/episode.json`)
Normalized by `validate_episode_manifest` (`platodoom/channels.py:2632`):
- `clip_count`: `1 <= clip_count <= 24`, contiguous `clip_index == 1..N`.
- `video_spec`: `{ "aspect_ratio": "9:16"|"16:9", "width": int, "height": int, "fps": 24, "num_frames": 56|73|90|107|124, "clip_duration_sec": float, "video_crf": 14.0, "export_profile": "mp4_hq" }`.
  - Pre-migration `16:9` manifests (`1344×768`) remain valid without forced mutation.
- **Per-Clip Reference Contract (`clips[i].references`):**
  - Visual refs (`person`, `prop`, `weapon`, `vehicle`, `set`): `1 <= visual_count <= 9` (`<Subject 1..K>` / `<Picture 1..K>` bijection).
  - Voice refs (`voice`, from `refs/voices/`): `0 <= voice_count <= 3` (`<Voice 1..M>`), combined duration `<= 15.0s` (`+0.25s` tolerance, verified via `inspect_audio_payload`).
  - Combined refs: `visual_count + voice_count <= 12`.
  - Each reference object carries `{ "kind", "category", "name", "gcs_uri", "object_path", "generation" }` (migration preserves legacy `drive_rel_path`/`drive_file_id` only if unresolvable in receipt, rewriting valid ones to `gcs_uri` + `object_path`).
- `assets.music`: optional `{ "name", "gcs_uri", "object_path", "mix_config" }`.

### 3.4 `video_meta.json` & `feeds/catalog.json`
- **`video_meta.json` (authoritative per-video record):**
  ```json
  {
    "schema_version": 1,
    "video_id": "<episode_id_or_job_id>",
    "channel_id": "knightcore",
    "channel_title": "knightcore — Candid Late-Night Physical Comedy",
    "video_kind": "scene",
    "source": "studio",
    "aspect_ratio": "9:16",
    "width": 768,
    "height": 1344,
    "duration_sec": 15.0,
    "fps": 24,
    "watermarked": false,
    "title": "<short premise/title snippet>",
    "tags": ["knightcore", "scene", "9:16"],
    "hidden": false,
    "created_at": "2026-12-04T19:00:00Z",
    "updated_at": "2026-12-04T19:00:00Z",
    "master_video_path": "channels/knightcore/episodes/<id>/master_<id>.mp4",
    "watermarked_video_path": null,
    "web_video_path": "channels/knightcore/episodes/<id>/web_<id>.mp4",
    "poster_path": "channels/knightcore/episodes/<id>/poster_<id>.jpg"
  }
  ```
- **`feeds/catalog.json` (lightweight covering index):**
  ```json
  {
    "schema_version": 1,
    "updated_at": "2026-12-04T19:00:00Z",
    "channels": { "<channel_id>": { "channel_id": "...", "display_title": "...", "video_count": 12 } },
    "entries": [
      {
        "video_id": "...",
        "channel_id": "...",
        "channel_title": "...",
        "video_kind": "scene",
        "source": "studio",
        "aspect_ratio": "9:16",
        "width": 768,
        "height": 1344,
        "duration_sec": 15.0,
        "fps": 24,
        "watermarked": false,
        "title": "...",
        "tags": ["..."],
        "hidden": false,
        "created_at": "...",
        "web_video_path": "...",
        "poster_path": "...",
        "master_video_path": "...",
        "meta_path": "channels/.../video_meta.json"
      }
    ]
  }
  ```
  - Entries are sorted `created_at DESC, video_id ASC` deterministically. Note: `hidden` entries can either remain in `entries` with `"hidden": true` (filtered out by public website / visible feed views, immediately toggleable back to `false` by Studio without re-scanning) or be pruned only on `Delete`. Keeping `"hidden": true` in `catalog.json` allows `Show` in Studio to be an `O(1)` CAS flip without querying `video_meta.json`, while keeping payload `<= 256 KiB` for 500 videos.

---

## 4. Concurrency Control Protocols

Because writers span disconnected machines (localhost `platodoom films` `ThreadingHTTPServer`, direct Colab notebooks, and future Spec 004/005 workers) with zero shared lock daemon, **Optimistic Concurrency Control (OCC)** using GCS native object generations (`generation` + `ifGenerationMatch`) is the canonical concurrency protocol.

### 4.1 Optimistic CAS Loop for `feeds/catalog.json` and `video_meta.json`
1. **Read + Capture Generation:** Fetch object bytes and its `generation` integer from GCS metadata (`0` if HTTP `404` / object does not yet exist).
2. **Pure In-Memory Transform:** Parse JSON, validate schema, apply deterministic delta (`upsert_video`, `toggle_hidden`, `set_tags`, `remove_video`), recompute `channels` summary counts, and serialize compactly.
3. **Conditional Commit:** Upload with `ifGenerationMatch=<captured_generation>`.
4. **Bounded Retry on `412 Precondition Failed`:**
   - Retry up to **`MAX_CAS_RETRIES = 5`** (`6` total attempts) with truncated exponential backoff + jitter: `delay = min(1.6, 0.1 * (2 ** attempt)) + random.uniform(0, 0.05)`.
   - If attempt 6 fails with `412`, fail fast with `CATALOG_CONCURRENCY_CONFLICT` (`HTTP 409`) and actionable context—never silently overwrite.
5. **Why OCC Beats 2PL / Distributed Leases Here:**
   - **No Zombie Locks:** If a Colab GPU preempts mid-update, no lock stays held.
   - **Low Contention:** Render completions occur on minute timescales and Studio curation is human-paced (`P(collision) < 0.01`), yielding **1 RTT** in the 99%+ uncontended case.

### 4.2 Concurrent Reference Uploads & Filename Collision Resolution
- Studio `ThreadingHTTPServer` preserves `threading.BoundedSemaphore(MAX_CONCURRENT_UPLOADS = 3)` and per-category prefix `RLock`.
- **Atomic `create` vs `replace`:**
  - When `conflict_policy == "ask"`: list prefix; if absent, upload with `ifGenerationMatch=0`. If another thread/client raced and won, GCS returns `412`, which surfaces deterministically as `HTTP 409 DUPLICATE_CONFLICT`.
  - When `conflict_policy == "unique_suffix"`: resolve `<stem>_N.<ext>` and commit with `ifGenerationMatch=0`, advancing `N` if `412` occurs (`<= 5` retries).
  - When `conflict_policy == "replace"`: overwrite directly (or CAS on `generation` when updating metadata) and immediately invalidate `ThumbnailLRUCache` for `object_path`.

### 4.3 Idempotent Drive → GCS Migration Concurrency
- Single-operator CLI command (`platodoom films migrate-gcs`) processes objects sequentially/bounded-parallel (`<= 3` concurrent transfers, `<= 16 MiB` streaming buffer).
- **Content-Identity Skip Rule:** Before downloading from Drive, compare Drive file metadata `(size, md5Checksum)` against GCS blob metadata `(size, md5_hash)` (GCS stores base64 MD5 + CRC32C on every non-composite object; avoid composite multi-part objects that omit `md5Hash`, or compare `crc32c`/re-upload cleanly if `md5Hash` is absent). Exact match skips transfer with zero Drive download egress.

---

## 5. Isolation Levels & Anomaly Prevention

GCS guarantees **strong global read-after-write and read-after-metadata-update consistency** (linearizable single-object reads/writes and strongly consistent prefix listings). On top of single-object linearizability, multi-object state transitions enforce strict **topological commit ordering** and **Snapshot-Isolated CAS** to prevent cross-object anomalies:

| Anomaly | Concrete Failure Scenario | Prevention Mechanism |
|---|---|---|
| **Lost Update** | Colab A finishes `ep_01` and Colab B finishes `ep_02` (or Studio toggles `hidden=true`) simultaneously on `feeds/catalog.json`. | `ifGenerationMatch` CAS loop (`<= 5` retries) forces the losing writer to re-read the winning generation and merge its delta cleanly. |
| **Dirty Read / Corrupt Artifact** | Viewer or Colab reads `master_<id>.mp4`, `web_<id>.mp4`, or `clip_02.mp4` while an upload is mid-stream or failed transcode. | All outputs stage to local `*.part.*` files, pass local `ffprobe` / JSON schema validation first, and upload as a single atomic GCS object replacement (GCS never exposes uncommitted uploads). |
| **Dangling Pointer (Phantom/Broken FK)** | `feeds/catalog.json` lists a new video before `web_<id>.mp4` or `poster_<id>.jpg` exists, or stays listed after `Delete`. | **Create Commit Order:** `1. master/swap` → `2. web_* + poster_*` → `3. video_meta.json` → `4. feeds/catalog.json` CAS. **Delete Order (Reverse):** `1. feeds/catalog.json` CAS removal → `2. video_meta.json` + media objects delete. |
| **Cross-Document Write Skew** | Operator 1 edits `tags` while Operator 2 toggles `hidden` on the same video across `video_meta.json` and `feeds/catalog.json`. | **Single-Writer Authority Projection:** All metadata mutations (`tags`, `hidden`, `watermarked`) commit to `video_meta.json` via `ifGenerationMatch` CAS **first**, then project the *entire* winning `video_meta.json` snapshot into `feeds/catalog.json` via CAS. Neither field can overwrite the other's update. |
| **Stale Cache / Torn Range Read** | User replaces `refs/people/hero.png` (`conflict_policy="replace"`) or seeks an overwritten video via HTTP `206`. | `ThumbnailLRUCache` keys by `(bucket, object_path, str(generation))` (replacing Drive `(email, file_id, mtime)`). HTTP `206` responses emit GCS `ETag`/`generation` and honor `If-Range`, forcing fresh `200`/`206` fetch if object generation changed mid-playback. |

---

## 6. Durability & Crash Recovery Mechanics

### 6.1 Local Configuration & Staging Durability (`platodoom films`)
- **Config & Credential Files:** `atomic_write_json` (`platodoom/config.py:129`) writes to a same-directory `mkstemp` file, applies `os.fchmod(fd, 0o600)` for config/secrets, calls `handle.flush()` + `os.fsync(handle.fileno())`, and commits via `os.replace()`. Power loss or `SIGKILL` never leaves truncated `~/.platodoom/config.json`.
- **Bounded Streaming & Temp Cleanup:** On-demand watermarking and GCS byte-range/media operations stream in chunks (`<= 16 MiB` RAM ceiling, `<= 250 MiB` max video) into `0o700` temp dirs / `0o600` temp files (`mkstemp`), with guaranteed deletion in `try/finally`, cancellation handlers, and `atexit` hooks (`OrthoPreviewStagingStore` pattern).

### 6.2 Colab Per-Clip Checkpointing & Crash Recovery
With `Custom Clip Builder` raising the clip ceiling from `8` to `24` clips (24 × ~60–90s = 24–36 min wall time), Colab preemption recovery is mandatory:
1. **Local Render + Validate:** Each clip renders on Colab NVMe (`/content/work/<ep_id>/clip_NN.mp4.part.mp4`) and must pass local `ffprobe` (`video` stream present, `duration > 0.1s`, expected `width×height`).
2. **Immediate GCS Checkpoint Upload:** Validated `clip_NN.mp4` (or `draft_clip_NN.mp4`) is uploaded immediately to `gs://<bucket>/channels/<cid>/episodes/<ep_id>/clip_NN.mp4` before starting clip `N+1`.
3. **Deterministic Crash-Resume (`REROLL_CLIP == 0`):** On restart, Cell 5 checks GCS for `clip_NN.mp4`; if present and non-empty, downloads to `/content/work/`, verifies `ffprobe` integrity, and skips re-rendering (`[crash-resume]`). If corrupt/missing, re-renders cleanly.
4. **Targeted Re-Roll (`REROLL_CLIP > 0`):** Only `clip_<REROLL_CLIP:02d>.mp4` is re-rendered and overwritten in GCS; all other `clip_XX.mp4` checkpoints remain untouched, followed by full re-assembly (`master_*` → `web_*` → `poster_*` → `video_meta.json` → `feeds/catalog.json`).

### 6.3 On-Demand Watermark Non-Destructive Recovery & Double-Watermark Guard
- Reads `<stem>.mp4` from GCS in `<= 16 MiB` chunks to `0o600` temp file; rejects stems already ending in `_watermarked` or `video_meta.watermarked == true` unless explicitly allowed per Spec 002 double-watermark guard.
- Renders Spec 002 3.0s CRT watermark to `<stem>_watermarked.mp4.part.mp4`, validates via `ffprobe` (resolution, audio/video streams), uploads `<stem>_watermarked.mp4` non-destructively alongside `<stem>.mp4`, updates `web_<id>.mp4`, `poster_<id>.jpg` (sampled before `duration - 3.0s` when `duration > 3.5s` so the final CRT shutdown black frame is never picked), `video_meta.json` (`watermarked: true`, `watermarked_video_path`), and `feeds/catalog.json` via CAS.
- Any error or cancellation leaves the original `<stem>.mp4` untouched and purges local temp files.

### 6.4 Drive → GCS Migration Failure & Receipt Semantics
- Never mutates or deletes Google Drive files.
- If a Drive manifest (`episode.json`, `swap_job.json`, `channel.json`) references a missing/trashed Drive file ID, the migrator **fails to resolve that asset rather than fabricating a broken GCS URI**, records it explicitly in `unresolvable_references` in the migration receipt, and exits non-zero if any transfer or verification failed.
- Manifest rewriting commits `episode.json` / `swap_job.json` / `channel.json` and backfills `web_*`, `poster_*`, `video_meta.json`, and `feeds/catalog.json` **only after** referenced binary objects are verified in GCS.

### 6.5 Justified Relaxations of Strict Serializability
- **No Cross-Object Multi-Key 2PC:** Uploading `master_*.mp4`, `web_*.mp4`, `poster_*.jpg`, `video_meta.json`, and `feeds/catalog.json` spans 5 GCS objects without a distributed transaction coordinator. **Justification:** Objects `1–3` are keyed uniquely per `episode_id`/`job_id`, so concurrent jobs never collide on them, and topological commit ordering ensures `feeds/catalog.json` (the sole shared index) is only updated after steps `1–3` are durable.
- **No Disk-Backed Local Thumbnail DB:** `ThumbnailLRUCache` stays in-process RAM (`64 MiB` / `512` items). **Justification:** Preserves `<= 500 ms` cold boot, avoids local cache invalidation staleness across restarts, and GCS prefix reads + object fetches meet the `<= 1.5 s` warm / `<= 3 s` cold listing budget.

---

## 7. Implementation Contracts & Peer Handoff Notes

1. **Lazy-Loaded GCS Client (`<= 500 ms` Cold Boot Invariant):**
   - `platodoom/films.py` and `platodoom/cli.py` MUST NOT eagerly import `google.cloud.storage` or heavy HTTP/media SDKs at module import time.
   - GCS operations should be encapsulated in a dedicated lazy-imported store module (e.g., `platodoom/gcs_store.py`) supporting:
     - `if_generation_match` conditional reads/writes,
     - `Range` byte-range streaming (`206 Partial Content`, `<= 16 MiB` buffer, `ETag`/`generation` propagation),
     - prefix listing (`delimiter="/"` where needed),
     - `md5_hash` / `crc32c` / `size` inspection for migration idempotency,
     - explicit fail-fast errors (`GCS_NOT_CONFIGURED`, `GCS_AUTH_REQUIRED`, `GCS_UNREACHABLE`, `CATALOG_CONCURRENCY_CONFLICT`) with **zero silent fallback to Google Drive**.
2. **Note for `stack-planner` / `architecture-planner`:**
   - Decide between lazy-imported `google-cloud-storage` (requires adding `google-cloud-storage` to `requirements.txt`; already pre-installed in Google Colab) vs. pure-`httpx`/stdlib GCS JSON API (`storage.googleapis.com/storage/v1` + `/upload/storage/v1`). Either option MUST expose exact `generation` / `ifGenerationMatch`, `Range` byte-range streaming, and `0o600` credential loading without embedding keys in `.ipynb` files.
3. **Note for `optimization-planner`:**
   - Watch list-amplification in `list_channel_assets` / `list_episodes`: use a single prefix list on `channels/<cid>/episodes/` (or read `feeds/catalog.json` for rendered feed cards) and cache thumbnails by `(bucket, object_path, generation)` to keep warm Studio refresh `<= 1.5 s`.
