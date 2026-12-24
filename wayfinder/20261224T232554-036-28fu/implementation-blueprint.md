# Implementation Blueprint (Auto-Bridged Stage 2 for Run `20261224T232554-036-28fu`)

## FS-033 (Run 1 of 3) Governance, Contracts & Scope Boundaries (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` evaluation definitions (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and PLATODOOM // FILMS domain vocabulary (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`).
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all FS-033 edits strictly inside `/Users/diesel/desktop/platodoom-cli` (GCS storage/packaging/wipe, `platodoom films` creation & inline metadata editing, all 5 `MiniMax_H3_*.ipynb` catalog/meta writers, Platodoom Social `web/` overlay & baseline `+ Create` metadata inputs, `web_api.py`/`gemini_compiler.py` metadata passthrough, bundle manifest sync if any new module is added, and comprehensive tests).
- **Mandatory FS-033 Functional & Operational Contracts (§2–§5):**
  1. **Safe Wipe Tool + Live GCS Wipe Execution (§2.1):** Implement a deterministic, idempotent reverse-topological wipe command (dry-run by default; requires explicit confirmation flag such as `--confirm-wipe` so automated tests NEVER touch live GCS). It resets `feeds/catalog.json` to `entries: []` FIRST (clearing stale video poster refs and setting channel `video_count: 0`), then deletes all objects under `channels/*/episodes/` and `channels/character-swap/jobs/`, strictly preserving `refs/`, `channels/*/channel.json`, `channels/*/sets/`, `channels/*/music/`, `studio_assets/`, and channel-root `.ipynb` templates. After all tests pass, execute the live wipe against `gs://platodoom-films` as part of Run 1 completion and verify `0` objects remain in `episodes/`/`jobs/`, `feeds/catalog.json` has `entries: []`, and all preserved prefixes have identical pre/post object counts.
  2. **Canonical Optional `creator`, `title`, `description` Metadata (§2.2):** Support optional UTF-8 `creator` (`<= 80` chars), `title` (`<= 140` chars), and `description` (`<= 1000` chars) across `episode.json`, `swap_job.json`, `video_meta.json`, all 5 `MiniMax_H3_*.ipynb` notebooks, `feeds/catalog.json`, watermark re-runs, and fail-fast HTTP 400 validation on length violations. Store empty string `""` when omitted; NEVER auto-populate `title` or `description` with raw prompts, `<Video 1>`/`<Picture 1>`, or `[1] kc-seed-...` lines; stop auto-injecting technical system tags (`scene`, `swap`, `9:16`, `16:9`, `true_replace`, `swap_hero_30step`, `swap_turbo_8step`, etc.).
  3. **`platodoom films` Entry & Retroactive Inline Editing (§2.3):** Expose optional `Title`, `Creator`, and `Description` inputs in Ref2VA Episode Studio (Custom Clip Builder & Montage) and Character Swap Studio, plus inline viewing/editing on published episode and swap curation cards using atomic GCS CAS (`video_meta.json` -> `feeds/catalog.json`, `0` media downloads/re-encodes, HTTP `404` on missing video).
  4. **Clean Platodoom Social Overlay & Bucket Alignment (§2.4):** Remove all technical clutter (`CH: ... // SCENE // 9:16`, `#9:16`/`#scene`/`#swap_hero_30step`, raw prompts/IDs) from both Random Feed and Channel Feed overlays; display strictly clickable channel badge, `Creator` (fallback: `Anonymous`), `Title` (omitted if blank/technical ID), and `Description` (fallback: `No description available`) with strict HTML escaping (zero XSS). Add optional `Creator`, `Title`, and `Description` fields to Platodoom Social `+ Create` (Custom Scene & Character Swap) wired into `/api/web/submit/scene` and `/api/web/submit/swap`. Align `web/index.html`'s default `platodoom-gcs-bucket` meta tag to `platodoom-films`.
- **Runtime Verification Hygiene:** Run unit/API/packaging/CAS/XSS/notebook-metadata tests (`pytest`), `node --check` on all edited `web/` JS modules, AND boot real isolated local `platodoom films` and static `web/` servers to verify clean Social overlay, empty-feed post-wipe state, XSS escaping, and `platodoom films` metadata create/edit flows via scoped `playwright` MCP (`0` console errors). Close the browser and stop any temp servers cleanly before exiting, and NEVER leave `.playwright-mcp/` artifacts committed.
- **Strict Out-of-Scope Protection (Do NOT Leak Into Run 2 or Run 3):** Do NOT perform the FS-034 `platodoom films` UI declutter/collapsible-list work or the FS-035 `platodoomsocial/<date>/<episode>/` / on-demand Colab / full Social `+ Create` parity work in this run. Zero edits to `platodoom/repl.py`, `platodoom/session.py`, `platodoom/afk/`, `platodoom/rsi/`, `scripts/provision_colab_serving.py`, `notebooks/serve_sandcastle_vllm.ipynb`, `/Users/diesel/desktop/mycastle`, existing `.sandcastle/scan-plan-implement-fs003..032*.mts`, or stock `.sandcastle/*.md` files.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_033.md`
- Refined Specification & Codebase Map: `wayfinder/20261224T232554-036-28fu/refined-specification.md`, `wayfinder/20261224T232554-036-28fu/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261224T232554-036-28fu/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture & Execution DAG — Functional Specification 033 (Run 1 of 3)

**Run ID:** `20261224T232554-036-28fu`  
**Owner (Stage 2 Unified Plan):** `architecture-planner` (Sole active Stage 2 planner; covers system architecture, storage/OCC/wipe, API/notebook propagation, performance budgets, UI/HUD visual direction, and Stage 3 verification)  
**Target Stage 3 Owner:** `architecture-implementer` (Sole active Stage 3 implementer — single worktree, zero parallel merge collisions)  
**Authoritative Glossary (`LANGUAGE.md`):** `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`  
**Strict Scope Boundary:** **FS-033 (Run 1) ONLY.** Strictly excludes FS-034 (Run 2: `platodoom films` UI declutter, retiring `Stop Server`/`Batch Queue`/`Colab Render Runner`, collapsible Recent panels, thumbnails, hover-over video previews) and FS-035 (Run 3: full `platodoom films` control parity inside Platodoom Social `+ Create`, `platodoomsocial/<YYYY-MM-DD>/<episode_id>/` GCS namespace & `metadata.json`, Server Mac on-demand Colab runner).

---

## 1. System Architecture, End-to-End Dataflow & Project Logic

### 1.1 Architectural Design Principles & Root-Cause Remediations
FS-033 addresses four empirically verified root defects across `{GCS Single Source of Truth}`, `platodoom films`, `{Web Delivery Packaging}`, all 5 Colab rendering notebooks, Server Mac Web API, and `{Public TikTok-Style Website}`:

1. **Single-Authority Human Video Metadata Schema (`creator`, `title`, `description`):**
   - Introduce one canonical validator/normalizer in existing bundled module `platodoom/gcs_storage.py` (`normalize_video_metadata_field`, `normalize_video_metadata`, `is_technical_or_prompt_title`) so every ingestion surface (`platodoom films`, `episode_compiler.py`, `channels.py`, `character_swap.py`, `web_api.py`, `gemini_compiler.py`, `gcs_storage.py`, `watermark.py`, `scripts/migrate_drive_to_gcs.py`) enforces identical UTF-8 sanitization, control-character stripping, empty-string persistence (`""`), and fail-fast HTTP `400` bounds (`creator <= 80`, `title <= 140`, `description <= 1000`).
   - Persist `""` (empty string) when omitted — NEVER persist display fallbacks (`"Anonymous"`, `"No description available"`) into JSON storage, and NEVER substitute raw internal IDs (`ep_...`, `swap_...`), `<Video 1>`/`<Picture 1>` templates, or `[1] kc-seed-...` seed strings into `title` or `description`.
   - Eliminate all technical auto-tag injection (`scene`, `swap`, `9:16`, `16:9`, `true_replace`, `meld`, `swap_hero_30step`, `swap_turbo_8step`, `turbo8`, channel slug duplicates) across `package_rendered_video_for_web()` and all 5 Colab notebooks (`auto_tags: []`, preserving only explicit operator `custom_tags`).
   - Placing all new helpers inside existing bundled module `platodoom/gcs_storage.py` adds **zero new `.py` files**, avoiding drift in `platodoom/bundle.py` and `bin/platodoom.mjs` `RUNTIME_BUNDLE_MANIFEST`.

2. **Reverse-Topological, Idempotent, Operator-Safe Full Generated Video Wipe:**
   - Implement `wipe_all_generated_videos(gcs, *, confirm_wipe=False)` in `platodoom/gcs_storage.py` and wire `platodoom films wipe-videos` in `platodoom/films.py:run_films_cli()`.
   - **Dry-Run by Default (`confirm_wipe=False`):** Enumerates channels, deletable objects, and preserved object counts with **`0` GCS mutations**, preventing accidental production erasure during automated tests.
   - **Reverse-Topological Execution (`confirm_wipe=True`):**
     1. **Step 1 — Discover Active Channels & Audit Preserved Prefixes:** List `channels/` (`delimiter="/"`), inspect each `channels/<cid>/channel.json` (merging with existing `feeds/catalog.json["channels"]`), and record pre-wipe preserved object counts (`refs/`, `studio_assets/`, `channels/*/channel.json`, `channels/*/sets/`, `channels/*/music/`, `channels/*/*.ipynb`).
     2. **Step 2 — Strict Path Allowlist Pre-Flight:** Validate every candidate deletion path against `^channels/[a-z0-9][a-z0-9_-]*/(?:episodes|jobs)/.+$` AND assert none match any protected prefix/file. Fail fast (`WIPE_SAFETY_VIOLATION`, HTTP 500) before any mutation if an unexpected path appears.
     3. **Step 3 — Atomic CAS Reset of `feeds/catalog.json` FIRST:** Reset `feeds/catalog.json` via `cas_update_json()` to `{"schema_version": 1, "updated_at": ..., "channels": <active_channels_at_zero>, "entries": []}`, clearing stale video-specific `poster_path`/`public_poster_url` keys while preserving every active channel at `video_count: 0`, `total_video_count: 0`. Guarantees **`0 ms`** window of dangling catalog pointers for live viewers.
     4. **Step 4 — Bounded Concurrent Idempotent Object Deletion:** Delete all validated objects under `channels/<cid>/episodes/` and `channels/<cid>/jobs/` using `ThreadPoolExecutor(max_workers=8)` + `gcs.delete_object(..., ignore_missing=True)`. Re-running when 0 generated objects remain succeeds deterministically (`deleted_count: 0`, `ok: True`).
     5. **Step 5 — Post-Wipe Verification Counts:** Re-audit preserved prefixes and assert pre-wipe == post-wipe counts and `0` remaining objects in `episodes/`/`jobs/`.

3. **Sub-1.5s Atomic Retroactive Metadata Editing (`<= 3` GCS JSON Roundtrips, `0` Media Downloads):**
   - **Root-Cause Latency Optimization in `FilmsGCSStore.get_json()` (`platodoom/gcs_storage.py:1486`):** Currently `get_json()` delegates to `get_bytes()`, issuing **2 HTTP RTTs** per read (`head_object` + `GET ?alt=media`). On real GCS JSON API v1, `GET /storage/v1/b/{bucket}/o/{object}?alt=media` already returns `x-goog-generation` (and `content-length`) in response headers. Upgrade `get_json()` to attempt direct `GET ?alt=media` first: when `x-goog-generation` is present in response headers (100% of live GCS reads), return `(parsed, gen)` in **1 HTTP RTT**; if `x-goog-generation` is absent (e.g., minimal fake HTTP test servers such as `_FullGCSServerState` in `tests/test_web_api.py`), seamlessly fall back to `head_object()` for generation retrieval while enforcing `MAX_IN_MEMORY_READ_BYTES` (16 MiB).
   - **Linearizable Single-Writer Edit Topology in `curate_catalog_video(..., action="set_metadata")`:**
     1. **Authoritative CAS (JSON Roundtrip 1):** `cas_update_json(channels/<cid>/{episodes|jobs}/<vid>/video_meta.json)` — fails fast with HTTP `404` (`GCS_NOT_FOUND`) if `video_meta.json` does not exist (zero orphan creation). Updates `creator`, `title`, `description`, `updated_at`.
     2. **Parallel Fan-Out via `ThreadPoolExecutor(max_workers=2)`:**
        - **Branch 2a — Mandatory Catalog Projection (JSON Roundtrip 2):** `_project_meta_into_catalog(gcs, winning_meta, meta_path=meta_object_path)` atomically updates `feeds/catalog.json` via CAS (`ifGenerationMatch`, `<= 5` retries).
        - **Branch 2b — Conditional Manifest Sync (JSON Roundtrip 3, skipped if absent):** `cas_update_json(channels/<cid>/{episodes|jobs}/<vid>/{episode|swap_job}.json)` updates `creator`, `title`, `description` ONLY when the manifest already exists (raises an internal `_SkipMissingManifest` sentinel inside the mutator when `prev is None`, performing `0` writes and creating `0` orphans).
   - **Physical Budget Verification:** Total logical GCS JSON updates = **2 to 3** (`<= 3` budget), `0` media downloads, `0` transcoding. Sequential critical path on live GCS = `video_meta CAS (2 RTTs)` + `max(catalog CAS [2 RTTs], manifest CAS [2 RTTs])` = **4 sequential RTTs** (~320–600 ms on 80–150 ms GCS RTT, well under `p95 <= 1.5s`).

4. **Clean Platodoom Social Overlay & Public Bucket Alignment:**
   - Align `web/index.html:9` meta tag from `platodoom-films-media` to `platodoom-films`, matching `web/config.js` and live `gs://platodoom-films` while continuing to honor `?bucket=`, `window.__PLATODOOM_PUBLIC_CONFIG__`, and `.github/workflows/deploy-web.yml` overrides.
   - Strip all technical telemetry (`CH: <CH> // <KIND> // <ASPECT>`, `#tag` suffixes, raw IDs/prompts) from `web/js/player.js` `_buildSlideShell()`, rendering strictly: clean clickable Channel Pill -> Creator (`@<creator>` or `Anonymous`) -> optional clean human Title (omitted if blank or technical/prompt leak) -> Description (or `No description available`), with strict `escapeHtml()` XSS protection.

### 1.2 End-to-End Architecture & Dataflow Diagram

```mermaid
flowchart TD
    subgraph Studio["platodoom films (Local Loopback Server - platodoom/films.py)"]
        S_CC["Custom Clip Builder + Seed Bank Montage\n(Optional Title, Creator, Description)"]
        S_SW["Character Swap Studio\n(Optional Title, Creator, Description)"]
        S_CUR["Published Episode & Swap Curation Cards\n(buildFeedCurationBar + Inline Edit Metadata)"]
        S_WIPE["CLI: platodoom films wipe-videos\n(--dry-run default | --confirm-wipe)"]
    end

    subgraph Social["Platodoom Social (web/ - GitHub Pages SPA)"]
        W_FEED["Random Feed & Channel Feed\n(gcs-feed.js + player.js Clean HUD)\nZero CH://SCENE, Zero #tags, XSS-safe"]
        W_CH["Channels Directory\n(channels-view.js - 0 CLIPS post-wipe)"]
        W_CREATE["+ Create Deck\n(create-deck.js + api-client.js)\nOptional Title, Creator, Description"]
    end

    subgraph ServerMac["SSH Server Mac Web API (platodoom/web_api.py)"]
        API_SUB["POST /api/web/submit/{scene,swap}\n(normalize_video_metadata -> HTTP 400 on overflow)"]
        GEM["platodoom/gemini_compiler.py\n(Propagates creator, title, description)"]
    end

    subgraph Core["Shared Domain & Storage Layer (Bundled Python)"]
        META["gcs_storage.py:\nnormalize_video_metadata()\nvalidate bounds 80/140/1000"]
        VAL_EP["channels.py:\nvalidate_episode_manifest()"]
        VAL_SW["character_swap.py:\nvalidate_swap_job_manifest()"]
        PKG["gcs_storage.py:\npackage_rendered_video_for_web()\n(0 auto_tags, preserves metadata)"]
        CUR_ENG["gcs_storage.py:\ncurate_catalog_video(action='set_metadata')\n(CAS video_meta -> parallel catalog + manifest)"]
        WIPE_ENG["gcs_storage.py:\nwipe_all_generated_videos()\n(1. CAS reset catalog -> 2. delete episodes/ & jobs/)"]
        WM["watermark.py:\napply_watermark_on_gcs_object()\n(preserves creator, title, description)"]
    end

    subgraph Colab["5 Colab Rendering Notebooks (notebooks/MiniMax_H3_*.ipynb)"]
        NB_PUB["Inline package_and_publish_web_delivery()\nReads creator/title/description from manifest\n0 auto_tags, preserves empty channels"]
    end

    subgraph GCS["GCS Single Source of Truth (gs://platodoom-films)"]
        G_CAT["feeds/catalog.json\n(entries: [{creator,title,description,...}],\nchannels: {cid: {video_count}} )"]
        G_EP["channels/*/episodes/<id>/\n{episode.json, video_meta.json, web_*.mp4, poster_*.jpg}"]
        G_JOB["channels/*/jobs/<id>/\n{swap_job.json, video_meta.json, web_*.mp4, poster_*.jpg}"]
        G_KEEP["PRESERVED FOREVER:\nrefs/, studio_assets/, channels/*/channel.json,\nchannels/*/sets/, channels/*/music/, channels/*/*.ipynb"]
    end

    S_CC --> VAL_EP --> G_EP
    S_SW --> VAL_SW --> G_JOB
    W_CREATE --> API_SUB --> GEM --> VAL_EP & VAL_SW
    VAL_EP & VAL_SW -.-> META
    API_SUB -.-> META

    G_EP & G_JOB --> NB_PUB --> G_CAT
    G_EP & G_JOB --> WM --> PKG --> G_CAT
    S_CUR -->|"POST /api/channels/<cid>/videos/<vid>/metadata"| CUR_ENG
    CUR_ENG -->|"1. CAS write"| G_EP & G_JOB
    CUR_ENG -->|"2. CAS project"| G_CAT

    S_WIPE --> WIPE_ENG
    WIPE_ENG -->|"Step 1: CAS entries=[]"| G_CAT
    WIPE_ENG -->|"Step 2: Delete allowed paths only"| G_EP & G_JOB
    WIPE_ENG -.->|"Read-only audit (0 mutations)"| G_KEEP

    G_CAT -->|"Direct Public HTTPS GET (no Server Mac)"| W_FEED & W_CH
```

### 1.3 Strict Preservation & Channel Retention Logic
- **`_recompute_catalog_channels(entries, existing_channels=None, *, preserve_empty_channels=False)`:**
  - When building per-channel summary dicts from `existing_channels`, strictly emit ONLY `{"channel_id", "display_title", "video_count", "total_video_count"}` (never carrying over stale video-specific `poster_path` or `public_poster_url` when `video_count == 0`).
  - When `preserve_empty_channels=True` (used by `wipe_all_generated_videos()`, `_project_meta_into_catalog()`, and notebook `_mutate_catalog()`), channels with `total_video_count == 0` remain present in `catalog["channels"]` at `video_count: 0`.
  - Why this matters:
    1. Immediately after the Run 1 live wipe, `gs://platodoom-films/feeds/catalog.json` retains `knightcore`, `character-swap`, and `ice` at `video_count: 0` with zero stale poster links, so Platodoom Social's Channels view renders active channel cartridges cleanly (`0 CLIPS`, `NO CLIPS YET // TAP TO INSPECT`, zero 404 image errors) even when the Server Mac API is offline.
    2. When the operator later renders the very first Knightcore clip on Colab, `_mutate_catalog` in the notebook preserves `character-swap` and `ice` in `catalog["channels"]` instead of silently dropping them.
  - Note: Existing `curate_catalog_video(..., action="delete")` can also pass `preserve_empty_channels=True` (verified via grep that zero existing tests fail when empty channels stay at `video_count: 0`).

### 1.4 Strict Out-of-Scope Protection (Zero Leakage Into Run 2 or Run 3)
The Stage 3 implementer MUST NOT touch any of the following:
- `platodoom/repl.py`, `platodoom/session.py`, `platodoom/afk/`, `platodoom/rsi/`
- `scripts/provision_colab_serving.py`, `notebooks/serve_sandcastle_vllm.ipynb`
- `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..032*.mts`, stock `.sandcastle/*.md`
- **No FS-034 work:** Do NOT remove `Stop Server`, `Batch Queue`, or `Colab Render Runner` from `platodoom films`, and do NOT build collapsible Recent panels, thumbnails, or hover-over video previews.
- **No FS-035 work:** Do NOT add `platodoomsocial/<date>/<episode>/` namespaces, on-demand Server Mac Colab execution, or FS-035 stylization/retention/profile controls in Platodoom Social `+ Create`.

---

## 2. Discrete Modules, Function Responsibilities & Data Contracts

### Module 1: `platodoom/gcs_storage.py` (Canonical Metadata Contract, Wipe Engine, Packaging & CAS Curation)

#### 1A. Constants & Canonical Metadata Normalization
- **Constants:**
  - `MAX_VIDEO_CREATOR_LEN: int = 80`
  - `MAX_VIDEO_TITLE_LEN: int = 140`
  - `MAX_VIDEO_DESCRIPTION_LEN: int = 1000`
  - `DEFAULT_DISPLAY_CREATOR: str = "Anonymous"`
  - `DEFAULT_DISPLAY_DESCRIPTION: str = "No description available"`
  - `_SINGLE_LINE_WS_CTRL_RE = re.compile(r"[\r\n\t]+")`
  - `_CTRL_CHARS_SINGLE_LINE_RE = re.compile(r"[\x00-\x1f\x7f]+")`
  - `_CTRL_CHARS_MULTILINE_RE = re.compile(r"[\x00-\x09\x0b-\x1f\x7f]+")` (strictly preserves `\n` = `\x0a`)
  - `_TECHNICAL_VIDEO_ID_RE = re.compile(r"^(?:ep|swap|job|clip)_[0-9a-z_-]+$", re.IGNORECASE)`
  - `_PROMPT_TEMPLATE_TOKEN_RE = re.compile(r"<(?:Video|Picture|Subject|Audio)\s+\d+>", re.IGNORECASE)`
  - `_SEED_BANK_PREFIX_RE = re.compile(r"(?:^\[\d+\]\s+[a-z0-9_-]+:|\bkc-seed-\d+)", re.IGNORECASE)`
  - `_DEFAULT_SWAP_PROMPT_RE = re.compile(r"^replace\s+the\s+selected\s+person\s+in\b", re.IGNORECASE)`
  - `_WIPE_DELETABLE_PATH_RE = re.compile(r"^channels/[a-z0-9][a-z0-9_-]*/(?:episodes|jobs)/.+$")`

- **`normalize_video_metadata_field(field_name: str, raw_value: Any, *, max_len: int, allow_newlines: bool = False, strict: bool = True) -> str`**
  - **Input:** `field_name` (`"creator" | "title" | "description"`), `raw_value` (`None | str`), `max_len`, `allow_newlines`, `strict`.
  - **Logic:**
    1. If `raw_value is None`: return `""`.
    2. If `not isinstance(raw_value, str)`: if `strict`, raise `GCSStorageError("INVALID_VIDEO_METADATA", f"Field '{field_name}' must be a string.", status_code=400, details={"field": field_name})`; else convert `str(raw_value)`.
    3. If `allow_newlines`: normalize `raw_value.replace("\r\n", "\n").replace("\r", "\n")`, strip `_CTRL_CHARS_MULTILINE_RE`, then `.strip()`.
    4. Else (single-line `creator`/`title`): replace `_SINGLE_LINE_WS_CTRL_RE` with `" "`, strip `_CTRL_CHARS_SINGLE_LINE_RE`, then `.strip()`.
    5. If `len(cleaned) > max_len`:
       - When `strict=True`: raise `GCSStorageError("INVALID_VIDEO_METADATA", f"Field '{field_name}' exceeds maximum length of {max_len} characters (got {len(cleaned)}).", status_code=400, details={"field": field_name, "max_length": max_len, "actual_length": len(cleaned)})`.
       - When `strict=False`: return `cleaned[:max_len].strip()`.
    6. Return `cleaned` (`""` when empty/whitespace-only).

- **`normalize_video_metadata(payload: Optional[Mapping[str, Any]] = None, *, creator: Any = _MISSING_SENTINEL, title: Any = _MISSING_SENTINEL, description: Any = _MISSING_SENTINEL, strict: bool = True) -> Dict[str, str]`**
  - **Output:** `{"creator": str, "title": str, "description": str}` (every value normalized; omitted/blank -> `""`).
  - Resolves explicit keyword arguments over `payload` mapping keys.

- **`is_technical_or_prompt_title(title: Any, *, video_id: str = "") -> bool`**
  - **Output:** `True` if `title` is empty/whitespace, case-insensitively equals `video_id`, matches `_TECHNICAL_VIDEO_ID_RE`, `_PROMPT_TEMPLATE_TOKEN_RE`, `_SEED_BANK_PREFIX_RE`, or `_DEFAULT_SWAP_PROMPT_RE`; otherwise `False`.

#### 1B. `FilmsGCSStore.get_json()` Single-RTT Optimization (`L1486`)
- **Behavior:**
  - Directly issue `GET {api_base}/b/{bucket}/o/{encoded}?alt=media` with `Cache-Control: no-cache, no-store`, `expect_json=False`, `allow_404=True`.
  - If `status == 404`: return `(copy.deepcopy(default), "0")` if `default is not _MISSING_SENTINEL`, else raise `GCS_NOT_FOUND` (404).
  - Enforce `len(raw_bytes) <= MAX_IN_MEMORY_READ_BYTES` (raise `413 OBJECT_TOO_LARGE_FOR_MEMORY` if exceeded).
  - Read `generation = str(resp_headers.get("x-goog-generation") or "").strip()`.
  - If `not generation`: fall back to `meta = self.head_object(valid_path)` and extract `str(meta["generation"])` (ensures 100% compatibility with existing fake HTTP servers in `tests/test_web_api.py` that do not emit `x-goog-generation` on `?alt=media`).
  - Parse UTF-8 JSON object and return `(parsed, generation)`.

#### 1C. Catalog Projection & Packaging Updates (`L2636`, `L2662`, `L2705`, `L2765`)
- **`_build_catalog_entry_from_meta(meta: Mapping[str, Any], *, meta_path: str) -> Dict[str, Any]`**
  - Add `"creator": normalize_video_metadata_field("creator", meta.get("creator"), max_len=MAX_VIDEO_CREATOR_LEN, strict=False)`, `"title": normalize_video_metadata_field("title", meta.get("title"), max_len=MAX_VIDEO_TITLE_LEN, strict=False)`, `"description": normalize_video_metadata_field("description", meta.get("description"), max_len=MAX_VIDEO_DESCRIPTION_LEN, allow_newlines=True, strict=False)`.
  - Preserve all existing keys (`video_id`, `channel_id`, `channel_title`, `video_kind`, `source`, `aspect_ratio`, `width`, `height`, `duration_sec`, `fps`, `watermarked`, `tags`, `hidden`, `created_at`, `updated_at`, `web_video_path`, `poster_path`, `master_video_path`, `watermarked_video_path`, `meta_path`).

- **`_recompute_catalog_channels(entries, existing_channels=None, *, preserve_empty_channels: bool = False) -> Dict[str, Dict[str, Any]]`**
  - Reset `video_count: 0`, `total_video_count: 0` on seeded `existing_channels`, stripping any stale `poster_path` / `public_poster_url`.
  - Count visible and total entries.
  - Return all channels when `preserve_empty_channels=True`, else only channels with `total_video_count > 0`.

- **`_project_meta_into_catalog(gcs, meta_snapshot, *, meta_path) -> Tuple[Dict[str, Any], str]`**
  - Pass `preserve_empty_channels=True` to `_recompute_catalog_channels(...)` so existing 0-video channels from the post-wipe catalog are never dropped when publishing a new clip.

- **`package_rendered_video_for_web(...)` (`L2765`)**
  - **Signature Extension (Backward Compatible):**
    - Add `creator: Optional[str] = None`, `description: Optional[str] = None`, change `title: Optional[str] = None` (default `None`). Keep `auto_tags: Sequence[str] = ()` in signature for caller compatibility, but DO NOT inject technical tags.
  - **Validation:** Pre-validate any non-`None` `creator`, `title`, `description` via `normalize_video_metadata(..., strict=True)` BEFORE media upload/CAS so length violations fail fast with HTTP `400`.
  - **Zero Auto-Tag Injection:** Set `base_auto_tags: List[str] = []`. Compute `merged_custom = _normalize_tags([*prev_custom, *explicit_custom])`. Set `"auto_tags": []`, `"custom_tags": merged_custom`, `"tags": merged_custom`.
  - **Metadata Resolution Inside `_mutate_meta(prev)`:**
    - For each field `f` in `("creator", "title", "description")`:
      - Let `prev_val = normalize_video_metadata_field(f, prev_dict.get(f), ..., strict=False)`.
      - For `title`: if `is_technical_or_prompt_title(prev_val, video_id=str(video_id))`, treat `prev_val = ""`.
      - If caller passed `None`: use `prev_val`.
      - Else if caller passed a non-empty normalized string: use caller's value.
      - Else (caller passed `""`): preserve `prev_val` if non-empty (prevents watermark/re-package re-runs from wiping operator-edited metadata!), otherwise `""`.
    - **NEVER** fall back `eff_title` to `video_id`.
    - Write `"creator"`, `"title"`, `"description"` into `video_meta.json`.

#### 1D. Retroactive Metadata Editing in `curate_catalog_video()` (`L2915`)
- **Signature Extension:**
  ```python
  def curate_catalog_video(
      gcs: FilmsGCSStore,
      *,
      channel_id: str,
      video_id: str,
      video_kind: str,
      action: str,
      hidden: Optional[bool] = None,
      tags: Optional[Sequence[str]] = None,
      creator: Any = _MISSING_SENTINEL,
      title: Any = _MISSING_SENTINEL,
      description: Any = _MISSING_SENTINEL,
  ) -> Dict[str, Any]:
  ```
- **Allowed `action` Values:** `("set_visibility", "set_tags", "set_metadata", "delete")`.
- **`action == "set_metadata"` Contract:**
  1. Require at least one of `creator`, `title`, `description` to be provided (not `_MISSING_SENTINEL`), else raise `GCSStorageError("MISSING_METADATA_FIELDS", ..., status_code=400)`.
  2. Validate provided fields strictly via `normalize_video_metadata_field(..., strict=True)` -> fails fast with HTTP `400` (`INVALID_VIDEO_METADATA`) before any GCS call.
  3. **Step 1 (Authoritative CAS on `video_meta.json`):** Inside `_mutate_existing_meta(prev)`:
     - If `not isinstance(prev, dict)`: raise `GCSStorageError("GCS_NOT_FOUND", f"Video metadata '{meta_object_path}' does not exist.", status_code=404, details={...})` (never creates orphan `video_meta.json`).
     - Update only provided fields (`creator`, `title`, `description`, supporting explicit clearing to `""`) and refresh `updated_at`.
  4. **Step 2 (Parallel Fan-Out via `ThreadPoolExecutor(max_workers=2)`):**
     - **Task A (Mandatory):** `_project_meta_into_catalog(gcs, winning_meta, meta_path=meta_object_path)` -> updates `feeds/catalog.json` via CAS.
     - **Task B (Conditional Manifest Sync):** Target `f"{prefix}/swap_job.json"` if `kind_norm == "swap"` else `f"{prefix}/episode.json"`. Inside `cas_update_json`, if `prev is None`, raise internal `_SkipMissingManifest` (caught cleanly -> `manifest_synced = False`, `0` writes); otherwise update `creator`, `title`, `description` (`updated_at` for swap) and return updated manifest (`manifest_synced = True`).
  5. **Return Payload:**
     ```python
     {
         "ok": True,
         "action": "set_metadata",
         "channel_id": cid,
         "video_id": vid,
         "video_kind": kind_norm,
         "creator": winning_meta["creator"],
         "title": winning_meta["title"],
         "description": winning_meta["description"],
         "hidden": bool(winning_meta.get("hidden", False)),
         "tags": list(winning_meta.get("tags") or []),
         "manifest_synced": bool(manifest_synced),
         "video_meta": winning_meta,
         "catalog_entry": projected_entry,
         "catalog_generation": cat_gen,
         "deleted_objects": [],
     }
     ```
- **`action == "delete"` Update:** Pass `preserve_empty_channels=True` to `_recompute_catalog_channels(...)`.

#### 1E. Operator-Safe Wipe Engine `wipe_all_generated_videos()` (New Function in `platodoom/gcs_storage.py`)
- **Signature:**
  ```python
  def wipe_all_generated_videos(
      gcs: FilmsGCSStore,
      *,
      confirm_wipe: bool = False,
      max_delete_workers: int = 8,
  ) -> Dict[str, Any]:
  ```
- **Step-by-Step Deterministic Execution:**
  1. `t0 = time.perf_counter()`, `bucket = gcs.require_bucket()`.
  2. **Discover Channels:**
     - Call `gcs.list_objects("channels/", delimiter="/", max_results=1000)` -> extract every `<cid>` from `prefixes` matching `channels/<cid>/`.
     - Read current `feeds/catalog.json` (`default={}`). Merge channel IDs from `catalog["channels"]` and `channels/<cid>/`.
     - For each discovered `<cid>`, attempt `gcs.get_json(f"channels/{cid}/channel.json", default=None)` to resolve authoritative `display_title` (falling back to existing `catalog["channels"][cid]["display_title"]` or `cid`).
     - Construct `reset_channels`:
       ```python
       {
           cid: {
               "channel_id": cid,
               "display_title": display_title,
               "video_count": 0,
               "total_video_count": 0,
           }
           for cid in sorted(discovered_channels)
       }
       ```
       (Zero stale `poster_path` / `public_poster_url` keys.)
  3. **Enumerate Deletable Targets (Paginated) & Preserved Counts:**
     - Helper `_is_safe_wipe_target(obj_path: str) -> bool`: returns `True` iff `_WIPE_DELETABLE_PATH_RE.fullmatch(obj_path)` is truthy AND NOT starting with `refs/`, `studio_assets/`, `feeds/`, `queue/`, `submissions/`.
     - For each `<cid>` in `sorted(discovered_channels)`:
       - List `f"channels/{cid}/episodes/"` (`max_results=100000`) -> collect every `object_path`.
       - List `f"channels/{cid}/jobs/"` (`max_results=100000`) -> collect every `object_path`.
     - Verify EVERY candidate path passes `_is_safe_wipe_target(path)` — fail fast with `GCSStorageError("WIPE_SAFETY_VIOLATION", ..., status_code=500)` if any object fails.
     - Helper `_audit_preserved_counts(gcs, channel_ids) -> Dict[str, int]`: counts objects in `refs/`, `studio_assets/`, and per-channel preserved files (`channel.json`, `sets/`, `music/`, root `*.ipynb` directly under `channels/<cid>/` with no `/` in relative name).
     - Record `preserved_before = _audit_preserved_counts(gcs, discovered_channels)`.
  4. **Dry-Run Gate (`confirm_wipe=False`):**
     - Perform **`0` GCS writes or deletes**. Return audit preview:
       ```python
       {
           "ok": True,
           "dry_run": True,
           "bucket": bucket,
           "channels_discovered": sorted(discovered_channels),
           "catalog_reset": False,
           "catalog_generation": current_cat_gen,
           "catalog_entries_before": len(current_entries),
           "catalog_entries_after": len(current_entries),
           "would_delete_count": len(deletable_paths),
           "deleted_count": 0,
           "deleted_by_prefix": counts_by_prefix,
           "preserved_counts_before": preserved_before,
           "preserved_counts_after": preserved_before,
           "elapsed_sec": round(time.perf_counter() - t0, 3),
       }
       ```
  5. **Reverse-Topological Live Execution (`confirm_wipe=True`):**
     - **Phase A (Catalog Reset FIRST via Atomic CAS):**
       ```python
       _, cat_gen = gcs.cas_update_json(
           CATALOG_OBJECT_PATH,
           lambda _prev: {
               "schema_version": 1,
               "updated_at": _utc_now_iso(),
               "channels": copy.deepcopy(reset_channels),
               "entries": [],
           },
       )
       ```
     - **Phase B (Idempotent Concurrent Deletion of Validated Targets):**
       - Delete all `deletable_paths` via `ThreadPoolExecutor(max_workers=min(max(1, int(max_delete_workers)), 16))` calling `gcs.delete_object(p, ignore_missing=True)`.
       - Count strictly confirmed deletions (`deleted_count`, `deleted_by_prefix`). Collect any errors; fail fast with structured error receipt if any delete fails.
     - **Phase C (Post-Wipe Preservation Verification):**
       - Compute `preserved_after = _audit_preserved_counts(gcs, discovered_channels)`.
       - Return deterministic receipt (`ok: True`, `dry_run: False`, `catalog_reset: True`, `catalog_generation: cat_gen`, `catalog_entries_after: 0`, `deleted_count`, `deleted_by_prefix`, `preserved_counts_before`, `preserved_counts_after`, `preserved_intact: (preserved_before == preserved_after)`, `elapsed_sec`).

---

### Module 2: Manifest Validators, Compilers & Watermark Preservation

#### 2A. `platodoom/channels.py`
- **`validate_episode_manifest(manifest, *, strict_profile=True, gcs_bucket=None)` (`L5006-5670`):**
  - Import `GCSStorageError, normalize_video_metadata` from `platodoom.gcs_storage`.
  - Call `human_meta = normalize_video_metadata(manifest, strict=True)`; catch `GCSStorageError` and raise `FilmsValidationError(exc.code, exc.message, status_code=400, details=exc.details)` so HTTP 400 fails fast on length overflow (`creator > 80`, `title > 140`, `description > 1000`).
  - Include `"creator": human_meta["creator"]`, `"title": human_meta["title"]`, `"description": human_meta["description"]` in `out_ep`.
- **`ChannelGCSStore.list_episodes(channel_id)` (`L8688-8818`):**
  - Add top-level `"creator": str((video_meta or {}).get("creator") or "")`, `"title": str((video_meta or {}).get("title") or "")`, `"description": str((video_meta or {}).get("description") or "")` on every episode dict returned to `platodoom films`.
- **`ChannelGCSStore.list_swap_jobs(channel_id)` (`L8986-9170`):**
  - Resolve `meta_src = video_meta if isinstance(video_meta, Mapping) else (job_manifest if isinstance(job_manifest, Mapping) else {})`.
  - Add top-level `"creator": str(meta_src.get("creator") or "")`, `"title": str(meta_src.get("title") or "")`, `"description": str(meta_src.get("description") or "")` on every swap job dict returned to `platodoom films`. (Using `video_meta` when present ensures operator retroactive edits—including clearing a field to `""`—take precedence immediately.)

#### 2B. `platodoom/character_swap.py`
- **`validate_swap_job_manifest(manifest, *, channel_id=None, refs_root_name=..., gcs_bucket=None)` (`L1641-1906`):**
  - Call `human_meta = normalize_video_metadata(manifest, strict=True)`; map `GCSStorageError` -> `FilmsValidationError(..., status_code=400)`.
  - Include `"creator": human_meta["creator"]`, `"title": human_meta["title"]`, `"description": human_meta["description"]` in `out_manifest`.

#### 2C. `platodoom/episode_compiler.py`
- **`_validate_and_hydrate_compiled_clips(...)` (`L2675-2736`):**
  - Add optional keyword arguments `creator: Optional[str] = None`, `title: Optional[str] = None`, `description: Optional[str] = None`.
  - Attach `"creator"`, `"title"`, `"description"` onto `manifest` before passing to `validate_episode_manifest(manifest, strict_profile=True)`.
- **`compile_verbatim_episode(request, ...)` (`L2740-2925`) & `compile_episode_prompts(request, ...)` (`L3044-3295`):**
  - Forward `creator=request.get("creator")`, `title=request.get("title")`, `description=request.get("description")` into `_validate_and_hydrate_compiled_clips(...)`.

#### 2D. `platodoom/watermark.py`
- **`apply_watermark_on_gcs_object(...)` (`L1230-1269`):**
  - When calling `package_rendered_video_for_web(...)`, pass `creator=None, title=None, description=None` whenever `existing_video_meta` exists so `_mutate_meta(prev)` atomically preserves live `video_meta.json` metadata inside the CAS loop (zero TOCTOU race if edited during FFmpeg transcode!).
  - If `existing_video_meta is None` (rare first-time packaging via watermark), optionally attempt a single `get_json` on `episode.json` / `swap_job.json` (`default=None`) and pass `creator=m.get("creator")`, `title=m.get("title")`, `description=m.get("description")` so authored manifest metadata still carries through cleanly.

#### 2E. `scripts/migrate_drive_to_gcs.py`
- **`run_drive_to_gcs_migration(...)` (`L943-975`):**
  - Replace `title_str = str(m_doc.get("premise") or m_doc.get("raw_instruction") or m_doc.get("prompt") or vid)...` with `creator=m_doc.get("creator")`, `title=m_doc.get("title")`, `description=m_doc.get("description")` passed to `package_rendered_video_for_web(...)` so migration backfills never leak prompts/IDs into titles.

---

### Module 3: Server Mac Web API & Gemini Compiler (`platodoom/web_api.py`, `platodoom/gemini_compiler.py`)

#### 3A. `platodoom/web_api.py`
- **`_normalize_scene_submission_payload(payload)` (`L1501-1584`):**
  - Call `human_meta = normalize_video_metadata(payload, strict=True)` (wrapping `GCSStorageError` -> `WebApiValidationError(exc.code, exc.message, status_code=400, details=exc.details)`).
  - Include `"creator": human_meta["creator"]`, `"title": human_meta["title"]`, `"description": human_meta["description"]` in `normalized`.
- **`_normalize_swap_submission_payload(payload)` (`L1651-1725`):**
  - Call `human_meta = normalize_video_metadata(payload, strict=True)` (wrapping `GCSStorageError` -> `WebApiValidationError(..., status_code=400)`).
  - Include `"creator": human_meta["creator"]`, `"title": human_meta["title"]`, `"description": human_meta["description"]` in `normalized`.

#### 3B. `platodoom/gemini_compiler.py`
- **`compile_website_custom_scene_submission(store, submission, ...)` (`L530-750`):**
  - Add `"creator": submission.get("creator")`, `"title": submission.get("title")`, `"description": submission.get("description")` to `raw_manifest` before calling `validate_episode_manifest(raw_manifest, strict_profile=True, gcs_bucket=bucket)`.
- **`compile_website_swap_submission(store, submission, ...)` (`L753-928`):**
  - Add `"creator": submission.get("creator")`, `"title": submission.get("title")`, `"description": submission.get("description")` to `raw_manifest` before calling `validate_swap_job_manifest(raw_manifest, channel_id=cid, gcs_bucket=bucket)`.

---

### Module 4: `platodoom films` Local Studio Server, Embedded UI & CLI (`platodoom/films.py`)

#### 4A. REST API Route (`FilmsLocalServer._build_handler_class()`, `L19158-19220`)
- Add sibling route right after `videos/([^/]+)/tags`:
  - **`POST /api/channels/<cid>/videos/<vid>/metadata`**
  - Request JSON: `{"video_kind": "scene" | "swap", "creator": str, "title": str, "description": str}` (any subset or all three; at least one required).
  - Calls `curate_catalog_video(owner._get_gcs_store(), channel_id=cid, video_id=vid, video_kind=vkind, action="set_metadata", creator=..., title=..., description=...)`.
  - Responses:
    - `200 OK`: `{"ok": true, "action": "set_metadata", "channel_id": ..., "video_id": ..., "video_kind": ..., "creator": ..., "title": ..., "description": ..., "manifest_synced": ..., "video_meta": ..., "catalog_entry": ..., "catalog_generation": ...}`
    - `400 Bad Request`: field-specific `INVALID_VIDEO_METADATA` (e.g., `creator > 80`, `title > 140`, `description > 1000`)
    - `404 Not Found`: `GCS_NOT_FOUND` when `video_meta.json` does not exist
    - `409 Conflict`: `CATALOG_CONCURRENCY_CONFLICT` if bounded OCC retries exhausted

#### 4B. CLI Subcommand (`run_films_cli()`, `L20500-20795`)
- Add `"wipe-videos"` to dispatched actions (`open`, `status`, `stop`, `init-gcs`, `migrate-gcs`, `wipe-videos`).
- Flags:
  - `--confirm-wipe` (required to mutate GCS; defaults to `False` = dry-run preview)
  - `--dry-run` (explicitly forces `confirm_wipe=False`, overrides `--confirm-wipe` if both passed for safety)
  - `--bucket <name>` / `--bucket=<name>`
  - `--project <id>` / `--project-id <id>`
  - `--credentials <path>`
  - `--json`
- Resolves GCS store from CLI overrides + `~/.platodoom/config.json` + env (matching `init-gcs`), invokes `wipe_all_generated_videos(gcs, confirm_wipe=eff_confirm)`, prints structured JSON (`--json`) or crisp operator summary showing dry-run vs executed status, `catalog_reset`, `deleted_count`, per-prefix breakdown, and pre/post `preserved_counts`, and returns exit code `0` on success / `1` on error.

#### 4C. Embedded Studio UI (`_render_studio_html()` in `platodoom/films.py`)
1. **Creation-Time Optional Metadata Inputs — Ref2VA Episode Studio (Shared Across Custom Clip Builder & Seed Bank Montage):**
   - **Placement:** Compact `.video-meta-strip` card inside the `Episode Composer` panel right below `.workspace-mode-bar` (`L6375`) so it stays visible in **both** `Custom Clip Builder` and `Seed Bank Montage`.
   - **DOM IDs:** `#kcVideoTitleInput` (`maxlength="140"`), `#kcVideoCreatorInput` (`maxlength="80"`), `#kcVideoDescriptionInput` (`maxlength="1000"`, 2-row textarea).
   - **State & Wiring:**
     - Add `videoTitle: ""`, `videoCreator: ""`, `videoDescription: ""` to `kcState`.
     - Add `syncKcDraftMetadata()` that trims & writes `title`, `creator`, `description` from `kcState` onto `kcState.draft`.
     - Call `syncKcDraftMetadata()` inside `compileAndAddCustomClip()` (on draft init & append), pass `creator`, `title`, `description` inside `compileKcEpisode()` request body (and re-sync onto returned `kcState.draft`), and call `syncKcDraftMetadata()` immediately before `kcPublishBtn`, `launchKcColabRun` (`fromDraft=true`), and `enqueueKcEpisodeToBatch` (`fromDraft=true`).
     - In `kcResetDraftBtn` click handler: clear `kcState.videoTitle = ""`, `kcState.videoCreator = ""`, `kcState.videoDescription = ""` and reset the three input elements to `""`.
2. **Creation-Time Optional Metadata Inputs — Character Swap Studio:**
   - **Placement:** Matching compact `.video-meta-strip` card inside Panel 4 (`L6810`, right above `#swapApproveBar`).
   - **DOM IDs:** `#swapVideoTitleInput` (`maxlength="140"`), `#swapVideoCreatorInput` (`maxlength="80"`), `#swapVideoDescriptionInput` (`maxlength="1000"`).
   - **State & Wiring:**
     - Add `videoTitle: ""`, `videoCreator: ""`, `videoDescription: ""` to `swapState`.
     - Include `creator: swapState.videoCreator || ""`, `title: swapState.videoTitle || ""`, `description: swapState.videoDescription || ""` in `buildSwapJobPayload()` (automatically flows to `publishSwapJobOnly()`, `launchSwapColab()`, and `enqueueSwapJobToBatch()`).
     - In `reloadSwapJobIntoComposer(job)`: hydrate `swapState.videoTitle`, `swapState.videoCreator`, `swapState.videoDescription` from `job.title ?? m.title`, `job.creator ?? m.creator`, `job.description ?? m.description`, and sync DOM values in `renderSwapWorkspace()`.
3. **Retroactive Viewing & Inline Metadata Editing (`buildFeedCurationBar(opts)`, `L11909-12024`):**
   - Shared across both `renderKcEpisodes()` (`L12142`) and `renderSwapJobs()` (`L15889`).
   - Pass `creator: ep.creator || ""`, `title: ep.title || ""`, `description: ep.description || ""` (and equivalent `job.*`) into `buildFeedCurationBar(opts)`, and persist returned `patch.creator`, `patch.title`, `patch.description` inside `onMutated`.
   - **DOM Structure (100% `document.createElement` + `.textContent` — ZERO `innerHTML` with user metadata, ZERO XSS):**
     - **Summary Block (`.curation-meta-summary`):**
       - Displays `Title` (raw `curTitle`, or muted `Untitled` when blank), `Creator` (`curCreator || "Anonymous"`), `Description` (`curDescription || "No description available"`).
       - **Edit Metadata** toggle button (`.curation-edit-meta-btn`, `data-action="toggle-edit-meta"`).
     - **Inline Editor Panel (`.curation-meta-editor`, hidden until toggled):**
       - `Title` input (`maxlength="140"`, value=`curTitle` — blank `""` when empty, placeholder=`"Optional title (max 140 chars)"`).
       - `Creator` input (`maxlength="80"`, value=`curCreator` — blank `""` when empty, placeholder=`"Anonymous (max 80 chars)"`).
       - `Description` textarea (`maxlength="1000"`, rows=2, value=`curDescription` — blank `""` when empty, placeholder=`"No description available (max 1000 chars)"`).
       - Actions: **Save Metadata** (`POST /api/channels/<cid>/videos/<vid>/metadata` with `{ video_kind, creator, title, description }`) + **Cancel** (reverts inputs to last saved state and collapses editor).
       - Preserves existing `Visible / Hidden`, `Tags`, and `Delete Video` controls intact.

---

### Module 5: All 5 Colab Rendering Notebooks (`notebooks/MiniMax_H3_*.ipynb`)

Every one of the 5 notebooks receives the **same canonical Cell 1 `package_and_publish_web_delivery()` upgrade** and an updated **Cell 5 / Cell 6 call site**:

| Notebook | Cell 1 Def Upgrade | Call Site Cell & Exact Metadata Arguments |
| :--- | :--- | :--- |
| `MiniMax_H3_Episode_Engine.ipynb` | Add `creator=None, description=None, title=None`; add `_clean_human_meta_field()` (80/140/1000 + control-char strip); remove `raw_tags` auto-tag injection (`auto_tags: []`, `tags: custom_tags`); never fallback `title` to `video_id`; preserve existing `video_meta.json` human fields on re-run; write `creator`/`title`/`description` to `video_meta.json` & `cat_entry`; seed `ch_summary` from `base.get("channels")` preserving 0-video channels without stale posters | **Cell 6:** `creator=ACTIVE_EPISODE.get("creator")`, `title=ACTIVE_EPISODE.get("title")`, `description=ACTIVE_EPISODE.get("description")` (remove `premise`/`ep_id` fallback) |
| `MiniMax_H3_Prompt_Lab_Turbo8.ipynb` | Same Cell 1 upgrade | **Cell 5:** `creator=episode.get("creator")`, `title=episode.get("title")`, `description=episode.get("description")` (remove `premise`/`ep_id` fallback & drop `auto_tags=["turbo8"]`) |
| `MiniMax_H3_Episode_Batch.ipynb` | Same Cell 1 upgrade (retains `source: str = "studio"`) | **Cell 5:** `creator=episode_doc.get("creator")`, `title=episode_doc.get("title")`, `description=episode_doc.get("description")` (remove `premise`/`ep_id` fallback & drop `auto_tags=[rp_id]`) |
| `MiniMax_H3_Character_Swap.ipynb` | Same Cell 1 upgrade | **Cell 5:** `creator=JOB_MANIFEST.get("creator")`, `title=JOB_MANIFEST.get("title")`, `description=JOB_MANIFEST.get("description")` (remove `raw_instruction`/`prompt`/`ACTIVE_JOB_ID` fallback & drop `auto_tags=[SWAP_STYLE, PROFILE_ID]`) |
| `MiniMax_H3_Character_Swap_Batch.ipynb` | Same Cell 1 upgrade (retains `source: str = "studio"`) | **Cell 5:** `creator=swap_manifest.get("creator")`, `title=swap_manifest.get("title")`, `description=swap_manifest.get("description")` (remove `raw_instruction`/`active_swap_job_id` fallback & drop `auto_tags=[swap_style, profile_id]`) |

---

### Module 6: Platodoom Social Static Web App (`web/`)

#### 6A. `web/index.html` (`L9`)
- Change `<meta name="platodoom-gcs-bucket" content="platodoom-films-media" />` -> `<meta name="platodoom-gcs-bucket" content="platodoom-films" />`.
- `.github/workflows/deploy-web.yml` and `web/config.js` precedence (`?bucket=` > `window.__PLATODOOM_PUBLIC_CONFIG__` > `<meta>` > `DEFAULT_GCS_BUCKET`) remain intact.

#### 6B. `web/js/gcs-feed.js` (`normalizeCatalogEntry`, `L41-81`)
- Return clean optional strings WITHOUT defaulting blank `title` to `videoId`:
  - `creator: String(raw.creator ?? '').trim()`
  - `title: String(raw.title ?? '').trim()`
  - `description: String(raw.description ?? '').trim()`
- Keep `buildChannelDirectory()` cleanly handling channels with `video_count === 0` and empty `poster_url` (verified in `web/js/channels-view.js:55-61`).

#### 6C. `web/js/player.js` & `web/css/feed.css` (Clean Social HUD Overlay)
- Add two pure helper functions (exported for direct unit testing if helpful, or module-scoped):
  1. **`formatChannelPillLabel(entry)`:**
     - Takes `String(entry.channel_title || entry.channel_id || 'CHANNEL').trim()`.
     - Strips verbose subtitle suffixes (`/\s+[—–-]{1,2}\s+.+$/`, e.g., `"knightcore — Candid Late-Night Physical Comedy"` -> `"knightcore"`, `"character-swap — Video-to-Video Character Swap (V1.5)"` -> `"character-swap"`, `"Ice-1"` -> `"Ice-1"`).
     - Uppercases result cleanly (`KNIGHTCORE`, `CHARACTER-SWAP`, `ICE-1`). NEVER prepends `CH: ` or appends `// SCENE`, `// SWAP`, `// 9:16`, `// 16:9`.
  2. **`resolveCleanDisplayTitle(rawTitle, videoId)`:**
     - Returns `""` if `rawTitle` is blank, equals `videoId` (case-insensitive), matches `/^(?:ep|swap|job|clip)_[0-9a-z_-]+$/i`, contains `/<(?:Video|Picture|Subject|Audio)\s+\d+>/i`, matches `/^\[\d+\]\s+[a-z0-9_-]+:/i` or `/\bkc-seed-\d+/i`, or matches `/^replace\s+the\s+selected\s+person\s+in\b/i`.
     - Otherwise returns trimmed `rawTitle`.
- Update **`FeedPlayerController._buildSlideShell(entry, idx)` (`L205-263`)**:
  - Compute:
    - `channelLabel = formatChannelPillLabel(entry)`
    - `rawCreator = String(entry.creator || '').trim()`
    - `creatorLabel = rawCreator ? (rawCreator.startsWith('@') ? rawCreator : '@' + rawCreator) : 'Anonymous'`
    - `cleanTitle = resolveCleanDisplayTitle(entry.title, entry.video_id)`
    - `rawDesc = String(entry.description || '').trim()`
    - `descLabel = rawDesc || 'No description available'`
  - Render inside `.lcd-well` (100% escaped with `escapeHtml()`):
    ```html
    <div class="lcd-well">
      <div class="lcd-meta-top">
        <button type="button" class="lcd-channel-jump" data-action="jump-channel" title="Open channel feed">
          ${escapeHtml(channelLabel)}
        </button>
        <span class="lcd-creator-line${rawCreator ? '' : ' is-anonymous'}">${escapeHtml(creatorLabel)}</span>
      </div>
      ${cleanTitle ? `<p class="lcd-title-line">${escapeHtml(cleanTitle)}</p>` : ''}
      <p class="lcd-description-line${rawDesc ? '' : ' is-fallback'}">${escapeHtml(descLabel)}</p>
    </div>
    ```
  - **Zero** `#tag` rendering, **zero** `CH: `, **zero** `// SCENE //`, **zero** `// SWAP //`, **zero** raw prompt/ID fallback.
  - Preserves Mute/Unmute, Share, tap-to-pause/resume, click-channel-pill navigation, vertical snap-scroll, `<= 3` `<video>` decoders, and `16:9` blurred-canvas playback.
- **`web/css/feed.css`:**
  - Style `.lcd-meta-top` (`display: flex; align-items: center; gap: 8px; flex-wrap: wrap;`), compact pill styling on `.lcd-channel-jump` (`width: auto; max-width: 100%;`), crisp high-contrast `.lcd-creator-line`, bold readable `.lcd-title-line`, and multi-line clamped `.lcd-description-line` (`display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; white-space: pre-line; word-break: break-word; font-size: 11px; color: #b8cdd1;`, muted `.is-fallback`).

#### 6D. `web/js/create-deck.js`, `web/js/api-client.js`, `web/css/create.css`
- **`CreateDeckController` (`web/js/create-deck.js`):**
  - Add `creator: ''`, `title: ''`, `description: ''` to `this.sceneDraft` and `this.swapDraft`.
  - Render compact optional metadata inputs block (`.create-meta-box`) inside `.console-plate` directly above `.submit-row` for BOTH `'scene'` and `'swap'` modes:
    - `#create-title-input` (`type="text"`, `maxlength="140"`, placeholder `"Title (optional)"`)
    - `#create-creator-input` (`type="text"`, `maxlength="80"`, placeholder `"Creator (optional — defaults to Anonymous)"`)
    - `#create-description-input` (`rows="2"`, `maxlength="1000"`, placeholder `"Description (optional)"`)
  - Wire `input` listeners updating active draft without re-rendering.
  - Pass `creator`, `title`, `description` to `this.apiClient.submitCustomScene(...)` and `this.apiClient.submitCharacterSwap(...)`.
  - Clear `creator`, `title`, `description` on the active draft in `_resetForAnother()`.
- **`web/js/api-client.js`:**
  - Extend `submitCustomScene({ ..., creator, title, description })` and `submitCharacterSwap({ ..., creator, title, description })` to send `creator: String(creator || '').trim()`, `title: String(title || '').trim()`, `description: String(description || '').trim()` in the JSON request body.
- **`web/css/create.css`:**
  - Add compact dark pewter/LCD styling for `.create-meta-box`, `.create-meta-row`, `.create-meta-input`, `.create-meta-textarea`.

---

## 3. Dependency Graph & Execution DAG

### 3.1 Module Dependency Graph & Stage 3 Execution DAG

```mermaid
flowchart LR
    P1["Phase 1 (Core Storage & Contracts)\nplatodoom/gcs_storage.py\n- normalize_video_metadata*\n- is_technical_or_prompt_title\n- get_json single-RTT optimization\n- package_rendered_video_for_web\n- curate_catalog_video(set_metadata)\n- wipe_all_generated_videos\n- _recompute_catalog_channels"]

    P2A["Phase 2A (Manifest & Watermark)\n- platodoom/channels.py\n- platodoom/character_swap.py\n- platodoom/episode_compiler.py\n- platodoom/watermark.py\n- scripts/migrate_drive_to_gcs.py"]

    P2B["Phase 2B (Web API & Gemini)\n- platodoom/web_api.py\n- platodoom/gemini_compiler.py"]

    P2C["Phase 2C (5 Colab Notebooks)\n- MiniMax_H3_Episode_Engine.ipynb\n- MiniMax_H3_Prompt_Lab_Turbo8.ipynb\n- MiniMax_H3_Episode_Batch.ipynb\n- MiniMax_H3_Character_Swap.ipynb\n- MiniMax_H3_Character_Swap_Batch.ipynb"]

    P2D["Phase 2D (Platodoom Social Web)\n- web/index.html\n- web/js/gcs-feed.js\n- web/js/player.js + web/css/feed.css\n- web/js/create-deck.js + api-client.js + create.css"]

    P3["Phase 3 (Studio Server, UI & CLI)\nplatodoom/films.py\n- POST /videos/<vid>/metadata\n- CLI wipe-videos (--confirm-wipe)\n- Creation inputs (Ref2VA + Swap)\n- buildFeedCurationBar inline edit"]

    P4["Phase 4 (Automated Verification)\n- pytest (new FS-033 suite + full regression)\n- node --check on all edited web/js/*.js\n- Static secret & notebook JSON checks"]

    P5["Phase 5 (Isolated Live Browser Verification)\nPlaywright MCP against local films + web/\n- Clean Social HUD & fallbacks & XSS\n- Films metadata create & inline edit\n- Empty feed & Channels 0-clips state\n- Zero console errors"]

    P6["Phase 6 (Mandatory Live GCS Wipe & Audit)\n1. Dry-run preview on gs://platodoom-films\n2. Record pre-wipe preserved counts\n3. Execute --confirm-wipe\n4. Verify 0 objects in episodes/ & jobs/,\n   catalog entries=[], preserved counts match\n5. Verify idempotent 2nd run (deleted_count=0)\n6. Verify live web/ against platodoom-films"]

    P1 --> P2A
    P1 --> P2B
    P1 --> P2C
    P1 --> P2D
    P2A --> P3
    P2B --> P4
    P2C --> P4
    P2D --> P4
    P3 --> P4
    P4 --> P5
    P5 --> P6
```

### 3.2 Sequential vs. Parallel Work Breakdown

- **Phase 1 (Sequential Foundation — Must Complete First):**
  - `platodoom/gcs_storage.py`: canonical metadata constants/validators, `get_json` single-RTT optimization, `_build_catalog_entry_from_meta`, `_recompute_catalog_channels`, `package_rendered_video_for_web`, `curate_catalog_video(action="set_metadata")`, and `wipe_all_generated_videos`.
- **Phase 2 (4 Independent Parallelizable Workstreams — Zero Inter-Dependencies):**
  - **Stream 2A:** `platodoom/channels.py`, `platodoom/character_swap.py`, `platodoom/episode_compiler.py`, `platodoom/watermark.py`, `scripts/migrate_drive_to_gcs.py`.
  - **Stream 2B:** `platodoom/web_api.py`, `platodoom/gemini_compiler.py`.
  - **Stream 2C:** All 5 `notebooks/MiniMax_H3_*.ipynb` notebooks (validate every edited `.ipynb` parses as valid JSON and passes `ast.parse()` on every code cell!).
  - **Stream 2D:** `web/index.html`, `web/js/gcs-feed.js`, `web/js/player.js`, `web/css/feed.css`, `web/js/create-deck.js`, `web/js/api-client.js`, `web/css/create.css`.
- **Phase 3 (Depends on Phase 1 + Stream 2A):**
  - `platodoom/films.py`: `POST /api/channels/<cid>/videos/<vid>/metadata`, `run_films_cli("wipe-videos")`, creation-time inputs in Ref2VA & Swap Studios, inline metadata viewing/editing in `buildFeedCurationBar()`.
- **Phase 4 (Depends on Phase 2 + Phase 3 — Automated Test & Syntax Gate):**
  - Add dedicated comprehensive test suite `tests/test_fs033_wipe_and_metadata.py` covering every FS-033 requirement using isolated fake GCS stores (`LinearizableFakeGCSStore` / `_FullGCSServerState` — **ZERO live GCS calls in pytest!**):
    1. **Wipe safety & ordering:** dry-run default (`0` mutations), strict allowlist rejection on unsafe path, reverse-topological ordering assertion (verify `feeds/catalog.json` is written with `entries: []` BEFORE the first `delete_object` executes!), `0` remaining objects in `channels/*/episodes/` and `channels/*/jobs/`, 100% preservation of `refs/`, `studio_assets/`, `channels/*/channel.json`, `channels/*/sets/`, `channels/*/music/`, `channels/*/*.ipynb`, active channels preserved at `video_count: 0` with stale posters cleared, and second-run idempotent no-op (`deleted_count: 0`).
    2. **Canonical metadata validation:** UTF-8 preservation, trimming, control-char stripping (newline preserved only in `description`), blank -> `""`, fail-fast HTTP `400` on `creator > 80`, `title > 140`, `description > 1000` across `validate_episode_manifest`, `validate_swap_job_manifest`, `curate_catalog_video`, `/api/channels/<cid>/videos/<vid>/metadata`, `/api/web/submit/scene`, `/api/web/submit/swap`.
    3. **Packaging & Watermark:** `package_rendered_video_for_web` writes `creator`/`title`/`description` into `video_meta.json` and `feeds/catalog.json`, injects `0` technical `auto_tags`, never falls back `title` to `video_id`, and watermark re-run (`apply_watermark_on_gcs_object`) preserves operator-edited `creator`/`title`/`description` verbatim.
    4. **Retroactive CAS Edit & Roundtrip Budget:** `POST /api/channels/<cid>/videos/<vid>/metadata` updates `video_meta.json`, `feeds/catalog.json`, and `episode.json`/`swap_job.json` atomically; returns HTTP `404` on missing video (zero orphan creation); handles concurrent CAS `412` contention cleanly; executes with `0` media downloads and `<= 3` GCS JSON updates.
    5. **End-to-End Web API & Gemini Compiler:** `/api/web/submit/scene` and `/api/web/submit/swap` with `creator`/`title`/`description` propagate verbatim into compiled `episode.json` and `swap_job.json`.
    6. **All 5 Notebooks Static & Runtime Contract Test:** Parse all 5 `.ipynb` files, execute their Cell 1 `package_and_publish_web_delivery` helper against a fake GCS client (or assert exact AST + behavior), verify `creator`/`title`/`description` propagation, `auto_tags == []`, zero `video_id`/`premise`/`raw_instruction` title fallback, and zero syntax errors.
    7. **Static Web Checks:** `web/index.html` meta tag == `platodoom-films`; `node --check` passes on every edited `web/js/*.js` file.
  - Run full existing pytest regression suite (`pytest`) and confirm 100% pass.
- **Phase 5 (Depends on Phase 4 — Live Browser Verification via Scoped Playwright MCP):**
  - Spin up isolated local `FilmsLocalServer` (backed by fake/isolated store) and isolated static HTTP server for `web/` (pointing via `?catalogUrl=` at a local mock catalog endpoint — NEVER polluting live GCS!).
  - Verify with Playwright (`0` console errors, `0` uncaught page errors):
    1. **Clean Populated Social Overlay:** Video with `creator: "Diesel"`, `title: "Night Patrol"`, `description: "Armor test in the rain"` displays clean channel pill (`KNIGHTCORE`), `@Diesel`, `Night Patrol`, `Armor test in the rain`, with **zero** occurrences of `CH: `, `// SCENE //`, `// SWAP //`, `#9:16`, `#16:9`, `#scene`, `#swap_hero_30step`.
    2. **Blank & Legacy Fallbacks + XSS Escaping:** Video with blank `creator`, blank `description`, and legacy `title: "ep_20261224071934"` or `"<Video 1> Replace..."` displays **`Anonymous`**, **`No description available`**, and suppresses the technical title. Video with `<script>window.__xss=1</script>` in `creator`/`title`/`description` renders strictly as literal inert text (`window.__xss === undefined`).
    3. **Interactive Feed Controls:** Channel pill click switches to channel feed; Mute/Unmute & Share still work; `<= 3` `<video>` elements mounted.
    4. **`platodoom films` Create & Inline Edit Flow:** Enter `Title`, `Creator`, `Description` in Ref2VA & Swap composers; view `Anonymous`/`No description available` fallbacks on published cards; edit metadata inline -> Save -> HTTP 200 -> persists cleanly across reload and reflects in Platodoom Social.
    5. **Post-Wipe Empty-Feed State:** Catalog with `entries: []` and active channels at `video_count: 0` renders `+ CREATE FIRST CLIP` with zero spinner hang and Channels view shows active channels at `0 CLIPS` with zero console errors.
  - Cleanly close Playwright browser, kill all temporary local servers, and verify `.playwright-mcp/` does not remain untracked/committed.
- **Phase 6 (Final Gate — Mandatory Live GCS Wipe on `gs://platodoom-films`):**
  - Execute ONLY AFTER Phases 4 and 5 pass 100%:
    1. Run `platodoom films wipe-videos --bucket platodoom-films --dry-run --json` -> record exact pre-wipe counts (`episodes/`, `jobs/`, `refs/`, `studio_assets/`, `channels/*/channel.json`, `channels/*/sets/`, `channels/*/music/`, `channels/*/*.ipynb`).
    2. Run `platodoom films wipe-videos --bucket platodoom-films --confirm-wipe --json` -> verify completion `<= 30s`, `ok: true`, `catalog_reset: true`, `preserved_intact: true`, and `deleted_count` matches pre-wipe generated object count.
    3. Verify live `gs://platodoom-films` directly:
       - `channels/*/episodes/` has **`0` objects** across every channel.
       - `channels/character-swap/jobs/` (and any other `channels/*/jobs/`) has **`0` objects**.
       - `https://storage.googleapis.com/platodoom-films/feeds/catalog.json` returns `HTTP 200`, valid JSON, `"entries": []`, active channels at `"video_count": 0` with zero stale video poster refs.
       - Preserved prefixes have 100% identical pre-wipe vs post-wipe object counts.
    4. Run `platodoom films wipe-videos --bucket platodoom-films --confirm-wipe --json` a second time -> verify idempotent no-op (`deleted_count: 0`, `ok: true`).
    5. Open local static `web/` in Playwright WITHOUT any `?bucket=` query override -> verify network request hits `https://storage.googleapis.com/platodoom-films/feeds/catalog.json` (`HTTP 200`), empty feed displays `+ CREATE FIRST CLIP`, Channels view displays active channels cleanly at `0 CLIPS`, `0` console errors. Close browser and stop temp server.

---

## 4. Objectively Measurable `{correct required outputs}` Checklist

| Verification Target | Objective Proof Required Before Declaring `{sufficient}` |
| :--- | :--- |
| **Live Wipe (`gs://platodoom-films`)** | `0` objects in `channels/*/episodes/` and `channels/*/jobs/`; `feeds/catalog.json` HTTP 200 with `"entries": []` and active channels at `"video_count": 0`; 100% identical pre/post preserved counts (`refs/`, `studio_assets/`, `channel.json`, `sets/`, `music/`, root `.ipynb`); elapsed `<= 30s`; 2nd run returns `deleted_count: 0`. |
| **Canonical Metadata Bounds** | `creator <= 80`, `title <= 140`, `description <= 1000` enforced with fail-fast HTTP `400` on overflow; blank stores `""`; zero prompt/ID/seed auto-population; zero technical auto-tags injected. |
| **Retroactive Inline Edit** | `POST /api/channels/<cid>/videos/<vid>/metadata` returns HTTP `200` on valid edit, `404` on missing video, `400` on length overflow; `<= 3` GCS JSON updates (`video_meta.json`, `feeds/catalog.json`, optional manifest), `0` media downloads, `p95 <= 1.5s`. |
| **Watermark Preservation** | `apply_watermark_on_gcs_object` preserves `creator`, `title`, and `description` verbatim in `video_meta.json` and `feeds/catalog.json`. |
| **All 5 Colab Notebooks** | Valid JSON + valid Python AST; `package_and_publish_web_delivery` reads `creator`/`title`/`description` from manifest, injects `0` auto-tags, never falls back `title` to `video_id`/`premise`/`raw_instruction`, and preserves 0-video channels. |
| **Platodoom Social Clean HUD & Bucket** | Zero `CH: `, `// SCENE //`, `// SWAP //`, `#9:16`, `#16:9`, `#scene`, `#swap_hero_30step`, or raw `<Video 1>`/`ep_...` in rendered overlay; `Anonymous` / `No description available` fallbacks verified; XSS payload inert; default fetch hits `https://storage.googleapis.com/platodoom-films/feeds/catalog.json` (`HTTP 200`); `0` console `{errors}`. |

