# Codebase & Dataflow Map — `functional_specification_003.md`

**Branch:** `agent/codebase-mapper-20261204T185859-592-vnt0`  
**Run ID:** `20261204T185859-592-vnt0`  
**Scope:** Existing `platodoom films` studio, config, prompt compiler, Colab launcher, and tracked MiniMax-H3 notebooks relative to `functional_specification_003.md` and `LANGUAGE.md`.

---

## 1. Current Project Shape & Entry Points

### Directory Layout & Distribution Manifests
- **Node/NPM CLI wrapper:**
  - `bin/platodoom.mjs` — Bootstraps Python venv/runtime and maintains `RUNTIME_BUNDLE_MANIFEST` (lines 16–50), which explicitly lists every distributed Python file, asset, channel file, and notebook.
  - `src/index.mjs`, `package.json` (`files` array, lines 15–28), `requirements.txt` (9 packages: `selenium`, `webdriver-manager`, `PyYAML`, `pydantic`, `httpx`, `google-genai`, `Pillow`, `numpy`, `scipy` — **no `google-cloud-storage` dependency currently listed**).
- **Python CLI & Core Package (`platodoom/`):**
  - `platodoom/cli.py` — `main()` (line 730) dispatches `subcmd == "films"` (line 787) to `platodoom.films.run_films_cli(...)`.
  - `platodoom/session.py` — Interactive REPL `/films [open|status|stop|modes|swap <mode>]` handler (lines 5117–5269).
  - `platodoom/config.py` — 5-level hierarchical configuration store (`DEFAULT_USER_CONFIG_SCHEMA`, lines 23–94; `load_user_config`, `save_user_config`, `set_user_config_value`, `get_user_config_value`, `atomic_write_json`). Already includes `storage.gcs_bucket`, `storage.gcs_project_id`, `storage.gcs_models_prefix`, `storage.gdrive_models_dir` (lines 35–41) and `films` defaults (lines 59–86).
  - `platodoom/films.py` (9,957 lines) — Localhost Studio HTTP server (`FilmsLocalServer`, `ThreadingHTTPServer`), embedded HTML/CSS/JS UI (`_render_studio_html`, line 3055), Google OAuth 2.0 PKCE (`FilmsAuthManager`, line 1236), Google Drive API v3 client (`FilmsDriveClient`, line 1865), thumbnail LRU cache (`ThumbnailLRUCache`, line 1788), ortho preview staging (`OrthoPreviewStagingStore`, line 1019), payload validators (`inspect_image_payload`, `inspect_video_payload`), and swap mode registry (`VALID_SWAP_MODES`, `resolve_films_swap_mode`).
  - `platodoom/channels.py` (4,225 lines) — Channel manifest & Seed Bank management, Ref2VA 6-section prompt formatting/validation (`format_ref2va_prompt`, `validate_ref2va_prompt`, `normalize_clip_picture_tokens`, `validate_picture_tokens`), render profile registry (`RENDER_PROFILE_REGISTRY`), audio payload inspection (`inspect_audio_payload`), episode validation (`validate_episode_manifest`), and Google Drive channel pack store (`ChannelDriveStore`, line 3027).
  - `platodoom/episode_compiler.py` (2,636 lines) — Local headless `agy` + `craft-lookup` MCP preflight (`check_agy_and_craft_lookup_preflight`, line 324), warm `qwen3.8-27b` fallback, Verbatim bypass (`compile_verbatim_episode`, line 1867), multi-clip compilation (`compile_episode_prompts`, line 2175), and single-clip re-roll (`reroll_single_clip`, line 2385).
  - `platodoom/films_colab.py` (1,078 lines) — In-memory `@param` stamping (`build_configured_episode_notebook_dict`, line 165), Drive `.ipynb` staging (`stage_episode_colab_notebook`, line 346), and Selenium Colab Auto-Run (`_run_selenium_colab_episode_worker`, line 617; `launch_episode_on_colab`, line 934).
  - `platodoom/person_ortho.py` (1,297 lines) — Gemini frontal-orthographic portrait normalization (`GeminiImageGovernor`, `synthesize_frontal_person_ortho`).
  - `platodoom/security.py` (968 lines) — Secret path denylist, redaction, and `0o600` credential hygiene.
  - `platodoom/bundle.py` (340 lines) — Runtime bundle file list (lines 41–60 include `platodoom/films.py`, `platodoom/films_colab.py`, and the two Ref2VA notebooks).
- **Channels & Tracked Notebooks:**
  - `channels/knightcore/aesthetics.md` — Visual Bible / aesthetics markdown loaded by `load_channel_aesthetics_markdown` (`platodoom/channels.py:232`).
  - `notebooks/MiniMax_H3_Episode_Engine.ipynb` (7 cells) — 30-Step Realism LoRA production renderer.
  - `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (6 cells) — 8-Step Turbo v1.1 LoRA fast draft renderer.
  - `notebooks/serve_sandcastle_vllm.ipynb` — vLLM serving notebook (unrelated to `films`).

### Critical Baseline Gap Observed (Spec 001 & Spec 002 Artifacts)
- `functional_specification_003.md` references prior Spec 001 (Character Swap UI, `swap_job.json`, `MiniMax_H3_Character_Swap.ipynb`, SAM 3.1 `Mask Preview Only`) and Spec 002 (3.0s Animated CRT Glitch `PLATODOOM` Watermark & Shutdown, `<stem>_watermarked.mp4`, on-demand watermark workflow).
- In the current repository state, **those Spec 001/002 implementations are not present**:
  - `notebooks/MiniMax_H3_Character_Swap.ipynb` does not exist in `notebooks/`.
  - `platodoom/films.py` has `CHARACTER_SWAP_V15_FILENAME` (line 74) and `VALID_SWAP_MODES = ("fast", "final", "sam-fast", "sam-final")` (line 95), which currently map `fast`/`sam-fast` to `MiniMax_H3_Prompt_Lab_Turbo8.ipynb` and `final`/`sam-final` to `MiniMax_H3_Episode_Engine.ipynb`.
  - No `swap_job.json`, `sam_mask_preview`, or `watermark` / CRT glitch implementation exists anywhere in `platodoom/` or `notebooks/`.

---

## 2. End-to-End Dataflow & Storage

### Current Runtime Dataflow (Google Drive-Coupled)
1. **CLI / Server Boot:**
   - `platodoom films` (`platodoom/cli.py:787` → `platodoom/films.py:9809`) starts `FilmsLocalServer` (`ThreadingHTTPServer` on loopback) with lazy imports so cold boot stays fast.
   - Authenticates via `FilmsAuthManager` (Google OAuth 2.0 PKCE + Drive `drive.file` scope) storing tokens in `~/.platodoom/` (`0o600`).
2. **Reference Library (`FilmsDriveClient`):**
   - Stores shared references in Google Drive under `PLATODOOM_FILMS_REFS/` (`people/`, `scenes/`, `assets/{props,weapons,vehicles}/`, `videos/`). Note: `voices/` is **not** currently a category in `VALID_STUDIO_CATEGORIES` (`platodoom/films.py:47`).
   - `people/` uploads optionally route through `OrthoPreviewStagingStore` + `platodoom/person_ortho.py` (`synthesize_frontal_person_ortho`).
   - Thumbnails and media are fetched via Drive API v3 and cached in `ThumbnailLRUCache` (`64 MiB`, `512` items).
3. **Channel & Episode Authoring (`ChannelDriveStore` + `episode_compiler.py`):**
   - Channels live in Google Drive under `PLATODOOM_FILMS/channels/<channel_id>/` (`channel.json`, `sets/`, `music/`, `episodes/<episode_id>/episode.json`).
   - UI (`_render_studio_html`) exposes Seed Bank Montage controls, `compile` (`POST /api/channels/<cid>/compile`), `reroll-clip` (`POST /api/channels/<cid>/reroll-clip`), and `publish` (`POST /api/channels/<cid>/episodes/publish`).
   - `compile_episode_prompts` enforces `MIN_EPISODE_CLIPS = 3` and `MAX_EPISODE_CLIPS = 8`, runs `check_agy_and_craft_lookup_preflight()` (requiring `craft-lookup` MCP enabled in `agy mcp list` and responding to JSON-RPC `tools/list`), then invokes headless `agy` (`_invoke_headless_agy`) to produce 6-section Ref2VA prompts.
   - `validate_episode_manifest` (`platodoom/channels.py:2632`) enforces `3 <= clip_count <= 8`, `1 <= len(references) <= 9` (no voice refs), and defaults `video_spec` to `CLIP_WIDTH = 1344`, `CLIP_HEIGHT = 768` (`16:9`).
4. **Colab Execution (`films_colab.py` + `notebooks/*.ipynb`):**
   - `stage_episode_colab_notebook` stamps `@param` values (`STUDIO_ROOT_NAME`, `REFS_ROOT_NAME`, `CHANNEL_ID`, `EPISODE_ID`, `REROLL_CLIP`, `PRODUCTION_STEPS`, `REALISM_LORA_STRENGTH`) into the in-memory `.ipynb` and uploads it to the episode's Drive folder.
   - `launch_episode_on_colab` opens the Colab tab or runs Selenium Auto-Run (`COLAB_AUTO_CONFIRM_DIALOGS_JS` clicks `"Connect to Google Drive"` / `"Run anyway"` / `"OK"`).
   - Inside Colab, Cell 1 mounts Google Drive (`google.colab.drive.mount("/content/drive")`), Cell 5 reads `episode.json` and `drive_rel_path` assets from `/content/drive/MyDrive/...`, renders `clip_01.mp4 .. clip_NN.mp4` via ComfyUI, and Cell 6 (in `Episode_Engine`) assembles `master_<episode_id>.mp4` via FFmpeg (`xfade` / `acrossfade`, supporting `1..8` clips, already handling `clip_count == 1` at Cell 6 line 109). `Prompt_Lab_Turbo8` stitches `draft_master_<episode_id>.mp4` when `len > 1` or uses `draft_clip_01.mp4` directly when `len == 1`.

---

## 3. Existing Modules & Functions to Reuse

| Module | Symbol / Function | Purpose & Reuse Strategy |
|---|---|---|
| `platodoom/config.py` | `DEFAULT_USER_CONFIG_SCHEMA`, `load_user_config`, `save_user_config`, `atomic_write_json` | Already has `storage.gcs_bucket` & `storage.gcs_project_id` keys; extend `films` channel schema with `aspect_ratio` default (`"9:16"`). |
| `platodoom/films.py` | `sanitize_reference_filename`, `inspect_image_payload`, `inspect_video_payload`, `ThumbnailLRUCache`, `OrthoPreviewStagingStore`, `FilmsLocalServer` | Reuse payload validation, filename sanitization, LRU thumbnail cache, ortho staging, and HTTP server/CSRF/session plumbing; swap Drive storage backend for GCS client. |
| `platodoom/channels.py` | `validate_channel_id`, `format_ref2va_prompt`, `validate_ref2va_prompt`, `normalize_clip_picture_tokens`, `validate_picture_tokens`, `inspect_audio_payload`, `snap_clip_num_frames`, `resolve_render_profile`, `validate_episode_manifest` | Reuse all Ref2VA prompt hydration/bijection validators, audio inspection (for `voices/` duration `<= 15.0s` checks), frame snapping, and render profile resolution. |
| `platodoom/episode_compiler.py` | `_resolve_agy_binary`, `_invoke_headless_agy`, `_extract_json_object_from_text`, `compile_verbatim_episode`, `_remap_episode_slots_to_clip_slots`, `_enforce_realism_trigger_in_prompt`, `_validate_and_hydrate_compiled_clips` | Reuse headless `agy` runner, JSON extraction, Verbatim bypass, slot remapping, and Ref2VA hydration for single-clip Custom Clip Builder compilation. |
| `platodoom/person_ortho.py` | `synthesize_frontal_person_ortho`, `GeminiImageGovernor` | Reuse unchanged for `people/` orthographic normalization. |
| `platodoom/films_colab.py` | `build_configured_episode_notebook_dict`, `_stamp_param_line`, `write_local_configured_episode_notebook`, `_run_selenium_colab_episode_worker`, `launch_episode_on_colab` | Reuse `@param` stamping and Selenium Auto-Run worker; update parameter stamping for GCS bucket/prefix instead of Drive root names, and remove Drive mount dialog clicking. |
| `platodoom/security.py` | `is_denylisted_secret_path`, `redact_env_secrets`, `strip_secrets_for_remote_sync` | Reuse for `0o600` GCS credential hygiene and preventing secret leakage into `.ipynb` or `.platodoom.json`. |

---

## 4. Required Code Edits, Additions & Callers

### A. New Modules & Artifacts Needed
1. **Unified GCS Storage Client** (e.g., `platodoom/gcs_store.py` or inside `platodoom/films.py`/`channels.py`):
   - Lazy-imported GCS operations (`<= 500 ms` server cold boot invariant) for `gs://<bucket>/` hierarchy (`studio_assets/`, `refs/{people,scenes,assets/{props,weapons,vehicles},videos,voices}/`, `channels/<id>/...`, `feeds/catalog.json`).
   - HTTP `206 Partial Content` byte-range streaming for studio video/audio playback, `0o600` temp-file streaming (`<= 16 MiB` buffer), and conditional generation precondition updates (`<= 5` retries) for `feeds/catalog.json`.
   - Note: `google-cloud-storage` (or pure-stdlib/signed-JWT GCS JSON API) must be accounted for in `requirements.txt` if a third-party SDK is added.
2. **One-Time Idempotent Drive → GCS Migrator** (CLI subcommand `platodoom films migrate-gcs` or module `platodoom/drive_migrate.py`):
   - Reads `PLATODOOM_FILMS_REFS/*`, `PLATODOOM_FILMS/.assets/platodoom_logo.png`, and `PLATODOOM_FILMS/channels/*` from `FilmsDriveClient`/`ChannelDriveStore` read-only.
   - Skips matching size/checksum objects, rewrites `drive_rel_path` / Drive IDs in `channel.json`, `episode.json`, and `swap_job.json` to canonical GCS URIs, backfills `web_*.mp4`, `poster_*.jpg`, `video_meta.json`, and `feeds/catalog.json`, and emits machine/human receipt.
3. **Web-Delivery Packaging & Auto-Metadata Helper** (shared by Colab notebooks, migration backfill, and on-demand watermark):
   - Generates `web_<id>.mp4` (H.264 YUV420p + 48kHz stereo AAC + `-movflags +faststart`), non-black `poster_<id>.jpg` (`<= 150 KiB`, sampled before `duration - 3.0s`), `video_meta.json`, and atomic `feeds/catalog.json` update.
4. **Missing Spec 001 / Spec 002 Components** (if in scope for end-to-end verification in Section 7):
   - `notebooks/MiniMax_H3_Character_Swap.ipynb` + `swap_job.json` + SAM 3.1 UI/API in `platodoom/films.py`.
   - 3.0-second Animated CRT Glitch `PLATODOOM` Watermark & Shutdown pass + on-demand GCS watermark endpoint in `platodoom/films.py`.

### B. Existing Files Requiring Modification & Their Callers
- **`platodoom/config.py`**:
  - Add `aspect_ratio: "9:16"` default to `DEFAULT_USER_CONFIG_SCHEMA["films"]["channels"]["knightcore"]` and channel defaults; ensure `storage.gcs_bucket` / `storage.gcs_project_id` (`"986841091516"`) are wired cleanly.
- **`platodoom/channels.py`**:
  - Change default `CLIP_WIDTH`/`CLIP_HEIGHT` from `1344`/`768` to `768`/`1344` (`9:16` default), add `ASPECT_RATIO_PRESETS` (`9:16` -> `768x1344` / `544x960`; `16:9` -> `1344x768` / `960x544`), validate 32px alignment.
  - Lower `MIN_EPISODE_CLIPS` from `3` to `1` and raise `MAX_EPISODE_CLIPS` from `8` to `24` (or mode-aware bounds) in `validate_episode_manifest`.
  - Add `voices` reference support (`0..3` voice refs, `<= 15.0s` combined duration via `inspect_audio_payload`, `<= 12` combined visual+voice, `1..9` visual refs).
  - Add `custom_clip_builder` to `VALID_EPISODE_MODES` and `aspect_ratio` persistence to `get_channel_preferences` / `save_channel_preferences` / `build_default_channel_manifest`.
  - Replace `ChannelDriveStore` Drive calls with GCS store calls (or compose GCS store) while preserving method contracts used by `platodoom/films.py` and `platodoom/films_colab.py`.
- **`platodoom/episode_compiler.py`**:
  - Remove `craft-lookup` MCP preflight (`check_agy_and_craft_lookup_preflight`), `_query_craft_lookup_for_qwen`, and all `craft-lookup` error gates/labels; run plain headless `agy`.
  - Add single-clip independent compilation function (e.g. `compile_single_custom_clip(...)`) supporting `1..9` visual refs, `0..3` voice refs (`<= 15.0s`), frame count, optional camera style, and Verbatim bypass (`<= 200 ms`), with zero cross-clip continuity injection.
  - Lower `MIN_EPISODE_CLIPS` check in `compile_episode_prompts` / `compile_verbatim_episode` from `3` to `1`.
- **`platodoom/films.py`**:
  - Wire `FilmsLocalServer` API routes (`/api/files*`, `/api/channels*`, new feed curation endpoints `hide`/`show`, `tags`, `delete`, GCS config/init endpoint, byte-range media streaming endpoint, single-clip compile endpoint, and on-demand watermark endpoint) to the GCS store instead of `FilmsDriveClient`.
  - Update `_render_studio_html`:
    - Remove `craft-lookup` UI labels (lines 4486, 4494, 7500–7502).
    - Add `9:16 Vertical` | `16:9 Landscape` aspect ratio toggle.
    - Add `Custom Clip Builder` | `Seed Bank Montage` workspace mode switcher (hiding Seed Bank drawer in Custom Clip Builder mode), live `X / 9` visual & `Y / 3` voice counters, `<Subject 1..K>` / `<Voice 1..M>` slot badges, independent clip authoring loop (`1..N` clips), reorder/delete/edit controls.
    - Add `voices` category tab & upload/preview support.
    - Add feed curation controls (Visible/Hidden toggle, quick tag editor, Delete with confirmation) on rendered Episode & Swap cards.
- **`platodoom/films_colab.py`**:
  - Update `build_configured_episode_notebook_dict` and `stage_episode_colab_notebook` to stamp `GCS_BUCKET` / GCS paths (and `ASPECT_RATIO` / `WIDTH` / `HEIGHT`) instead of `STUDIO_ROOT_NAME`/`REFS_ROOT_NAME` Drive folders, stage notebooks locally/GCS without Drive upload, and remove Drive mount dialog auto-clicking from Selenium worker.
- **`notebooks/MiniMax_H3_Episode_Engine.ipynb` & `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`**:
  - Replace Cell 1 `google.colab.drive.mount` with headless GCS credentialed access (Colab secrets / scoped token, zero hardcoded keys).
  - Read `episode.json` and `refs/` from GCS (`<= 3s` fetch), honor `width`/`height` dynamically from `episode.json` (defaulting `9:16` `768x1344` / `544x960`), relax `clip_count` upper check in `Episode_Engine` Cell 6 from `8` to `24`, and emit `web_<id>.mp4`, `poster_<id>.jpg`, `video_meta.json`, and atomic `feeds/catalog.json` update on completion.
- **`bin/platodoom.mjs`, `platodoom/bundle.py`, `package.json`, `requirements.txt`**:
  - Register any newly created Python modules, notebooks, and Python dependencies (`google-cloud-storage` if used) so CLI packaging/bundling remains intact.
