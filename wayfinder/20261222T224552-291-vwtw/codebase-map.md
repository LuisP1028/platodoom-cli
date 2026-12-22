# Codebase & Runtime Dataflow Map — Functional Specification 025 (AGY-Style Multimodal Vision)

**Run ID:** `20261222T224552-291-vwtw`  
**Branch:** `agent/codebase-mapper-20261222T224552-291-vwtw`  
**Target Spec:** `functional_specification_025.md` (End-to-End AGY-Style Multimodal Vision Context, Attachment UX & Serving Contract Across All 8 Vision Models)  
**Authoritative Vocabulary:** `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`)

---

## 1. Current Project Shape, Entry Points & Storage Architecture

### 1.1 In-Scope Repository Structure & Active Entry Points
*(Out-of-scope domains `films*`, `channels*`, `styles/`, `web/`, `server/`, `notebooks/MiniMax_H3_*.ipynb`, and `/Users/diesel/desktop/mycastle` intentionally skipped per FS-025 Discovery Scope Override.)*

| Layer | File | Lines | Role & Active Entry Point |
| :--- | :--- | ---: | :--- |
| **Node Launcher & Runtime Bundler** | `bin/platodoom.mjs` | 442 | Global `platodoom` CLI binary (`package.json` `"bin"`). Bootstraps `<workspace>/.platodoom/runtime/` from `RUNTIME_BUNDLE_MANIFEST` (94 files), selects Python (`~/.platodoom/venv/bin/python3`), sets `PLATODOOM_HOME` / `PLATODOOM_USER_HOME` / `PYTHONPATH`, and spawns `python3 -m platodoom.cli`. |
| **Postinstall Hook** | `scripts/postinstall.mjs` | 84 | Creates `~/.platodoom/venv` and runs `pip install -r requirements.txt` ONLY when `hasCoreDeps` fails (currently checks `import selenium, yaml, pydantic, httpx` — **does NOT check `PIL`**). |
| **Python Dependencies** | `requirements.txt` | 10 | Declares `Pillow>=10.0.0`, `httpx==0.28.1`, `pydantic==2.14.1`, `PyYAML==6.0.1`, `selenium==4.41.0`, etc. |
| **Bundle SSOT** | `platodoom/bundle.py` | 449 | Authoritative `RUNTIME_BUNDLE_MANIFEST` (94 entries), `compute_bundle_digest()`, `bootstrap_directory_platodoom_runtime()`, `sync_global_platodoom_template()`. Must stay byte-for-byte identical with `bin/platodoom.mjs` and `tests/test_fs015_local_control_plane.py:129`. |
| **CLI Dispatcher** | `platodoom/cli.py` | 1,415 | `build_arg_parser()` (`L634-L725`), `main()` (`L737-L1386`), `is_interactive_approval_tty()`, `fast_non_hanging_exit()`. Instantiates `PlatoSession`, handles `-p/--prompt` one-shot and interactive `run_interactive_repl(session)`. |
| **Interactive REPL** | `platodoom/repl.py` | 2,800 | `should_prompt_preboot_vision()` (`L782-L805`), `prompt_preboot_vision_choice()` (`L806-L830`), `render_session_banner()` (`L989-L1079`), `format_repl_prompt()` (`L1126-L1147`), `render_compact_top_left_welcome()` (`L1447-L1513`), `_InteractiveEscWatcher` (`L1575-L1777`), `run_interactive_repl()` (`L1991-L2800`). |
| **POSIX Terminal UI Widgets** | `platodoom/terminal_ui.py` | 1,142 | Zero-dependency POSIX TTY primitives: `RawTerminalGuard` (`L129-L220`), `read_key_event()` (`L255-L407`), `InteractiveLineEditor` (`L446-L702`), `CoTDisplayController` (`L705-L953`), `run_interactive_resume_picker()` (`L992-L1142`). |
| **Config & Storage SSOT** | `platodoom/config.py` | 976 | 5-level config hierarchy (`DEFAULT_USER_CONFIG_SCHEMA`, `resolve_platodoom_config()`), atomic `0600`/`0700` JSON persistence (`atomic_write_json()`), path resolvers (`resolve_platodoom_home()`, `resolve_sessions_root_dir()`, `resolve_session_state_dir()`, `resolve_response_cache_dir()`). |
| **Session & Slash Engine** | `platodoom/session.py` | 7,868 | `PlatoSession`, `WarmVisionMismatchError` (`L389`), `BUILTIN_SLASH_COMMANDS` (`L98-L127`), `save_state()` (`L2036-L2155`), `resume_conversation()` (`L2409-L2665`), `clear_conversation()` (`L2737-L2789`), `_adopt_warm_endpoint_record()` (`L3132-L3293`), `try_attach_warm_endpoint()` (`L3294-L3522`), `ensure_endpoint()` (`L3523-L3856`), `will_model_switch_require_boot_or_reload()` (`L4207-L4235`), `switch_model()` (`L4237-L4935`), `handle_slash_command()` (`L5273-L6522`), `run_turn()` (`L7025-L7568`), `invoke_subagent()` (`L7589-L7818`). |
| **Agent Harness Adapter** | `scripts/omp_qwen_adapter.py` | 6,728 | Bridges `PlatoSession.run_turn()` to native `omp` (`v18.22.1` at `/opt/homebrew/bin/omp`): `OMP_MODEL_YML_ALLOWED_KEYS` (`L842-L866`), `resolve_omp_model_registration()` (`L1181-L1402`), `sync_omp_models_yml()` (`L1405-L1486`), `OmpRpcSession` (`L3769-L5092`), `run_omp_turn()` (`L5094-L6100`). |
| **Model & Hardware Catalog SSOT** | `platodoom/catalog.py` | 8,827 | Single source of truth for all 8 Colab hardware tiers (`GPU_TIER_SPECS`), all models (`BUILTIN_MODEL_CATALOG`, `VISION_CAPABLE_MODEL_ALIASES`), `is_vision_capable_model()` (`L4153`), `_match_gguf_artifact()` (`L4700`), `select_engine_and_artifact()` (`L4749-L5300`), `verify_vram_compatibility()` (`L5381-L5495`), `verify_stack_vram_compatibility()` (`L5891-L6290`), `export_colab_catalog_payload()` (`L7530-L7637`). |
| **HTTP Probe & GPU Router** | `curation/api_client.py` | 3,534 | `route_gpu_for_model_count()` (`L378-L654`), `route_gpu_for_multi_model_agents()` (`L655-L810`), `probe_colab_qwen_endpoint()` (`L1508-L2199`), `probe_colab_health()`. |
| **Colab Dual-Engine Supervisor** | `curation/colab_server.py` | 7,277 | Single-sourced into Colab Cell 4 (`BEGIN/END_COLAB_SUPERVISOR_CORE`). Contains `select_colab_engine_and_artifact()` (`L734-L1121`), `_resolve_gguf_entry_file()` (`L1358-L1447`), `_verify_checkpoint_files_fast()` (`L1448-L1535`), `stage_checkpoint_to_disk()` (`L1733-L1912`), `build_vllm_serve_args()` (`L2723-L3053`), `build_llama_server_args()` (`L3054-L3163`), `_default_spawn_vllm_process_slot()` (`L3847-L4050`), `_default_spawn_llama_server_process_slot()` (`L4051-L4210`), `_normalize_chat_messages_roles_and_content()` (`L4346-L4482`), `_normalize_openai_chat_request_for_vllm()` (`L4483-L4546`), proxy helpers (`L4641-L5095`), `BatchedQwen35ServingEngine` (`L5171-L6450`), HTTP `_Handler` (`L6580-L6990`), and `_CELL4_RUNTIME_BOOTSTRAP_TEMPLATE` (`L7042-L7260`). |
| **Colab Provisioner & Notebook Synthesizer** | `scripts/provision_colab_serving.py` | 8,249 | Generates Colab Cells 1–6 in memory (`_build_cell1_setup_code`, `_build_cell2_hardware_code` `L3079-L3544`, `_build_cell3_dual_source_code` `L2057-L2428`, `_build_cell4_unified_server_code` `L2906`, `_build_cell5_tunnel_code`, `_build_cell6_verification_code` `L2914-L3078`), `_build_headless_drive_notebook_bytes()` (`L3610-L3903`), `_attempt_inplace_endpoint_model_switch()` (`L6792-L6899`), `_attempt_inplace_endpoint_stack_load()` (`L6900-L6944`), `ensure_colab_serving_endpoint()` (`L6945-L7898`), `main()` (`L7899-L8249`). |
| **Checked-In Colab Notebook** | `notebooks/serve_sandcastle_vllm.ipynb` | 8,631 | Static 7-cell (1 markdown + 6 code) Colab notebook mirroring Cells 1–6 from `provision_colab_serving.py` and `colab_server.py`. Verified by `tests/test_fs015_colab_dual_engine.py` and `tests/test_qwen4_catalog_and_colab_serving.py`. |
| **Cloud Cache Utility** | `platodoom/cache_model.py` | 395 | `verify_local_checkpoint_shards()` (`L106-L195`) already validates GGUF multi-shard continuity and reports `mmproj_files`; `cache_model_to_cloud()` (`L220-L390`). |
| **Legacy Tool Module (Not in Active Turn Path)** | `platodoom/tools.py` | 1,299 | `LocalToolExecutor` / `tool_read_file()` are **NOT called during live turns** (`PlatoSession.run_turn` executes unconditionally via `omp`, which uses `omp`'s native `read` tool). |

### 1.2 Local Persistence & Storage Schemas
All session and runtime state lives under `PLATODOOM_HOME` (workspace-local `<ws>/.platodoom/` when launched via `bin/platodoom.mjs`, or `~/.platodoom/`):
- `<home>/config.json` (`0600`): User config (`DEFAULT_USER_CONFIG_SCHEMA`). **Currently has NO `vision` config section** (`default_detail_tier`, `active_image_budget`, `max_images_per_turn`, etc.).
- `<home>/sessions/<session_slug>/` (`0700`):
  - `session.json` (`0600`): Redacted session metadata including `active_model`, `gpu_tier`, `active_engine`, `enable_vision`, `warm_vision_enabled`, `turn_count`, `switch_history`.
  - `messages.json` (`0600`): Redacted conversation message array (`[{"role": "system"|"user"|"assistant", "content": ..., "reasoning_content"?: ..., "interrupted"?: bool}]`).
  - `endpoint.json` & `colab_endpoint.json` (`0600`): Unredacted live endpoint + `bearer_token` + `enable_vision` + `warm_vision_enabled`.
  - `transcript.jsonl` (`0600`): Append-only redacted event stream (`user_message`, `tool_event`, `assistant_message`, `turn_cancelled`, `turn_error`).
  - `omp/` (`0700`): Native `omp` JSONL session directory (`--session-dir`).
  - `omp_agent/` (`0700`): Isolated `PI_CODING_AGENT_DIR` containing generated `models.yml` and `mcp.json`.
  - *(Missing)* Session-scoped temporary vision/clipboard attachment cache (e.g., `<home>/sessions/<session_slug>/attachments/` or `<home>/cache/vision/<session_slug>/`) with pruning on `/clear` and TTL expiry.
- `<home>/cache/responses/` (`0700`): Local response cache.
- `<home>/leases/` & `<home>/standby/` (`0700`): Endpoint ownership/borrower lease records and warm-standby registry.
- `<home>/last_cli_selection.json` (`0600`): Last interactive CLI endpoint selection.

---

## 2. End-to-End Runtime Dataflow & Concrete Gap Analysis

### 2.1 Area 1 — CLI Launch, REPL Vision Lifecycle, TTY Input & Attachment UX

#### Current Runtime Flow
1. `bin/platodoom.mjs` syncs `<ws>/.platodoom/runtime/`, selects `~/.platodoom/venv/bin/python3` if `import yaml, pydantic` passes (`L365`), and launches `python3 -m platodoom.cli <argv>`.
2. `platodoom/cli.py:build_arg_parser()` parses `--vision` / `--no-vision` (`enable_vision: Optional[bool]`, `L688-L702`), `-m/--model`, `-g/--gpu`, `--engine`, `-p/--prompt`, `--json`, `--new-gpu`, `--no-colab`, `--attach` (warm session slug), and `positional` (`nargs="*"`).
3. `platodoom/cli.py:main()` creates `PlatoSession(**session_kwargs)` (`L1107`), probes warm endpoints (`try_attach_warm_endpoint`, `L1125`), fails fast with exit code `1` if `--vision` was requested against a text-only warm endpoint (`L1143-L1153`), and enters either `-p` one-shot (`L1156-L1384`) or `run_interactive_repl(session)` (`L1386`).
4. Inside `platodoom/repl.py:run_interactive_repl()`:
   - Renders `render_compact_top_left_welcome(session)` (`L1447-L1513`, shows `Vision: ON` or `Vision: OFF (text-only)`).
   - Reads lines via `InteractiveLineEditor.readline()` (`platodoom/terminal_ui.py:513-702`) with `RawTerminalGuard(enable_bracketed_paste=True)`.
   - Handles `/model` (`L2300-L2435`), calling `should_prompt_preboot_vision()` (`L782`) + `prompt_preboot_vision_choice()` (`L806`).
   - Runs turns via `session.run_turn(...)` under `_InteractiveEscWatcher` (cbreak `Esc` cancel + `Ctrl+O` CoT toggle).

#### Discovered `{errors}` & Gaps Against FS-025 §3.1, §3.2, §3.5
1. **No startup `Vision? [y/N]:` prompt on fresh Colab boot (`platodoom/cli.py` & `platodoom/repl.py`):**
   - `cli.py:main()` NEVER invokes `should_prompt_preboot_vision()` / `prompt_preboot_vision_choice()` when launching interactively against a vision-capable model with no warm GPU attached and neither `--vision` nor `--no-vision` supplied.
   - **Existing test conflict to update:** `tests/test_qwen4_cli_session_vision.py:282` (`test_cli_main_does_not_prompt_vision_on_bootup_and_respects_explicit_flags`) explicitly asserts the old no-prompt-on-bootup behavior and must be reconciled with FS-025 §3.1.1 / Acceptance `V-1`.
2. **Active-model `/model` re-selection suppresses `Vision? [y/N]:` (`platodoom/repl.py:2324,2388` & `platodoom/session.py:4207`):**
   - Pressing Enter at `/model` picker exits early (`L2324-L2326`).
   - Running `/model <current_active_model>` calls `session.will_model_switch_require_boot_or_reload(target_tok)` (`session.py:4207-4235`), which returns `False` when `resolved_target == self.active_model and resolved_target in resident`, causing `warm_attached=True` in `should_prompt_preboot_vision()`, suppressing the `Vision? [y/N]:` prompt and preventing a Vision toggle via `/model`.
3. **Missing `/vision`, `/attach`, `/detach` slash commands (`platodoom/session.py` & `platodoom/repl.py`):**
   - `BUILTIN_SLASH_COMMANDS` (`session.py:98-127`), `handle_slash_command()` (`session.py:5273-6522`), `/help` (`session.py:6380`), and `repl.py` have NO `/vision [on|off|detail <low|medium|high>]`, `/attach <path> [low|medium|high]`, or `/detach [index|all]`.
   - `render_session_banner()` (`repl.py:989-1079`) omits Vision status completely (only `render_compact_top_left_welcome` and `/status` print it).
4. **Missing CLI image attachment flags & `@image` positional references (`platodoom/cli.py`):**
   - `build_arg_parser()` has NO `--image` / `-i` repeatable flag (`action="append"`).
   - Non-subcommand positional tokens (e.g., `platodoom @screenshot.png -p "describe"` or `platodoom -p "..." @img.png`) are silently ignored in `cli.py:main()`.
   - CLI has no pre-boot `< 1.0 s` local validation rejecting `--vision` on text-only models or incompatible `(model, tier, engine)` before booting/entering REPL (FS-025 §3.5).
   - Interactive `--vision` against a text-only warm GPU currently only prints an error and returns exit code `1` (`cli.py:1143-1153`); in interactive TTY it can also surface reload / `--new-gpu` remediation cleanly.
5. **Missing TTY clipboard paste, drag-and-drop unescaping, `@` path completion, & attachment badges (`platodoom/terminal_ui.py` & `platodoom/repl.py`):**
   - `read_key_event()` (`terminal_ui.py:255-407`) maps `0x16` (`Ctrl+V`) and `0x09` (`Tab`) to `KeyEvent("noop")` (`L377-L378`).
   - `InteractiveLineEditor.readline()` (`terminal_ui.py:513-702`) inserts bracketed paste text verbatim without checking for:
     - Empty/image clipboard paste (`Ctrl+V` `0x16` or empty bracketed paste `\x1b[200~\x1b[201~` when macOS `Cmd+V` is pressed with an image on the clipboard),
     - Drag-and-drop shell-escaped local image paths (`My\ Screenshot.png`, `'...'`, `"..."`, `file:///...%20...`),
     - `@` path autocompletion (`Tab` / prefix lookup) while ignoring emails (`alice@example.com`), handles (`@poteto`), and decorators (`@dataclass`),
     - Pending attachment badges (`[Image #1: name.png · 1120×700 · medium]`) rendered cleanly above/alongside the prompt.
6. **Missing Vision-Mode Guardrails (`platodoom/repl.py` & `platodoom/session.py`):**
   - No local `< 100 ms` interception when attaching/pasting/mentioning an image while `Vision: OFF` on a vision-capable model (interactive 3-way prompt: enable Vision ON + reload + send / cancel / send text-only; non-TTY/one-shot `< 1.0 s` fail-fast with non-zero exit code) or on a text-only model (fail-fast naming the 8 vision-capable catalog models).
7. **Python imaging runtime dependency gap (`scripts/postinstall.mjs:47` & `bin/platodoom.mjs:365`):**
   - `requirements.txt` declares `Pillow>=10.0.0`, but `postinstall.mjs:hasCoreDeps()` only checks `selenium, yaml, pydantic, httpx` and `bin/platodoom.mjs:pythonHasCoreDeps()` only checks `yaml, pydantic`. Existing `~/.platodoom/venv` installs miss `Pillow`; therefore local image normalization MUST support Pillow when present AND verified macOS native `sips` + `osascript` fallback (empirically `~86-152 ms`, meeting FS-025 §4 budgets) with clear fail-fast remediation if neither backend exists.

---

### 2.2 Area 2 — Multimodal Transport, Image Normalization, Eviction & `omp` Harness Integration

#### Current Runtime Flow (Verified Against Live `omp` v18.22.1 Source)
1. `PlatoSession.run_turn()` (`platodoom/session.py:7025-7568`) prepares `omp_call_kwargs` (`L7356-L7392`) and invokes `scripts/omp_qwen_adapter.py:run_omp_turn()` (delegating to persistent `OmpRpcSession._run_turn_locked()` when `persistent_rpc=True` in Build mode, or one-shot `omp --mode rpc` / `omp -p --mode json` in Plan/non-RPC mode).
2. `resolve_omp_model_registration()` (`scripts/omp_qwen_adapter.py:1181-1402`) derives `models.yml` entry:
   - Inspects `live_model_record` (`vision` / `input_modalities`) and optional `vision_override` (`L1325-L1363`) to set `"input": ["text", "image"]` vs `["text"]`.
   - `OMP_MODEL_YML_ALLOWED_KEYS` (`L842-L866`) ALREADY allows `"input"`, `"imageInputDecoder"`, and `"imageCountBudget"`.
3. **Empirically verified native `omp` (`@oh-my-pi/pi-coding-agent` v18.22.1) multimodal contracts:**
   - **RPC `prompt` command (`rpc-types.d.ts`, `src/modes/rpc/rpc-mode.ts` `dispatchOrderedUserInput`):** Natively accepts:
     ```json
     {"id": "prompt-...", "type": "prompt", "message": "...", "images": [{"type": "image", "data": "<b64>", "mimeType": "image/jpeg", "detail": "medium"}]}
     ```
     *(Note: `ImageContent.detail` accepts `"auto" | "low" | "high" | "original"` in `rpc-wire.generated.d.ts`; `openai-completions.ts` forwards `detail` on `image_url` when not `"original"`.)*
   - **Built-in `read` tool (`src/tools/read.ts`):** Already reads raster images (PNG, JPEG, WebP, GIF, HEIF via `loadImageInput`/`loadHeifImageInput`), resizes via `resizeImage()` (`src/utils/image-resize.ts`, 500 KiB default cap), and returns `[{type: "text", text}, {type: "image", data, mimeType}]` natively!
   - **Wire serialization (`pi-ai/src/providers/openai-completions.ts`):**
     - Checks `isOpenAICompletionsVisionSupported(model)` (`model.input.includes("image")`). If `False`, drops images to `NON_VISION_IMAGE_PLACEHOLDER`.
     - For `role: "user"`, converts `image` blocks into `{"type": "image_url", "image_url": {"url": "data:<mime>;base64,<data>"}}`.
     - For `role: "toolResult"` containing `ImageContent`, emits a `role: "tool"` text message followed immediately by a synthetic `role: "user"` message: `[{"type": "text", "text": "Attached image(s) from tool result:"}, ...imageBlocks]` — **placing multiple `image_url` blocks consecutively with NO text separator between them!**
   - **Provider image budget clamping (`src/session/provider-image-budget.ts` & `pi-catalog/src/compat/request-size.ts`):**
     - `clampProviderContextImages(context, model)` natively honors `model.imageCountBudget` from `models.yml` (`resolveImageCountBudget()`), evicting oldest input images to `[image omitted: provider image limit]` while excluding assistant outputs!

#### Discovered `{errors}` & Gaps Against FS-025 §3.3, §3.4, §4, §6
1. **Session Vision state NEVER propagated to `omp` (`platodoom/session.py:7356-7392`):**
   - `omp_call_kwargs` in `PlatoSession.run_turn()` omits `"vision"` completely! It relies purely on opportunistic `verified_live_rec` metadata, violating FS-025 §3.1.3 (*"Session Vision state MUST be propagated explicitly into the agent harness on every turn"*).
   - `invoke_subagent()` (`session.py:7668-7698`) also omits `enable_vision` / `warm_vision_enabled` propagation to child sessions.
2. **No image normalization, magic-byte validation, or 3-tier detail pipeline (`low=672px/<=100KiB`, `medium=1120px/<=250KiB`, `high=1568px/<=500KiB`):**
   - No local pre-send image validator/normalizer exists anywhere in `platodoom/`. Missing: 50 MiB file ceiling check, magic-byte header verification (rejecting corrupt/0-byte/spoofed-extension/unsupported PDF/SVG/video binaries locally in `< 100 ms`), EXIF orientation auto-transpose, sRGB conversion, neutral-background alpha compositing for JPEG, Frame-0 extraction for animated GIFs, HEIC/HEIF transcoding, never-upscale invariant, and adaptive quality/PNG sizing within tier base64 budgets.
3. **No `images` payload support in `OmpRpcSession` or `run_omp_turn` (`scripts/omp_qwen_adapter.py:4656,5746`):**
   - Both `OmpRpcSession._run_turn_locked()` (`L4656`) and non-persistent `run_omp_turn()` (`L5746`) hardcode `{"id": rpc_prompt_req_id, "type": "prompt", "message": eff_prompt}` without `"images"`.
   - When `attempt_use_rpc` is `False` (e.g., Plan mode / `disable_mcp=True` / one-shot `-p` without approval handler), `run_omp_turn` uses `omp -p --mode json` (`L5605`), which cannot accept RPC `images` frames unless `images` forces `--mode rpc --no-ui` (preferred, uniform across all modes!).
4. **`imageCountBudget` missing from `models.yml` & RPC worker fingerprint (`scripts/omp_qwen_adapter.py:1380-1396,4280-4306`):**
   - `resolve_omp_model_registration()` never sets `"imageCountBudget": 4` (configurable active pixel budget) even though `OMP_MODEL_YML_ALLOWED_KEYS` explicitly allows it!
   - `OmpRpcSession.compute_fingerprint()` (`L4280-L4306`) omits `"vision"`, `"input"`, and `"imageCountBudget"`, risking stale worker reuse across Vision toggles.
5. **No multi-turn eviction stubs with filename/dimensions/path metadata + 2.0 MiB request cap (`platodoom/session.py`, `scripts/omp_qwen_adapter.py`, `curation/colab_server.py`):**
   - `omp`'s built-in `IMAGE_OMISSION` emits generic `[image omitted: provider image limit]` without original filename, dimensions, detail tier, or canonical path, and `session.py` does not track attachment metadata or enforce single-turn cap `<= 6` / active pixel budget `<= 4` / outbound request image b64 cap `<= 2.0 MiB` (`session.messages` stores raw prompt strings only).
   - **Critical `llama.cpp` multi-image separator gap:** Neither `omp` (`openai-completions.ts`), `omp_qwen_adapter.py`, nor `curation/colab_server.py:_normalize_chat_messages_roles_and_content` (`L4346-L4482`) inserts `Image 1 (filename.png):`, `Image 2 (filename.png):` text blocks between consecutive `image_url` parts when `>= 2` images appear in a single user or synthetic tool-result message!
   - **Critical `role: "tool"` multimodal destruction bug (`curation/colab_server.py:4404-4409`):** `_normalize_chat_messages_roles_and_content()` unconditionally calls `json.dumps(m_copy["content"])` if a `role: "tool"` message has non-string `content`, which would corrupt native multimodal tool content blocks into raw JSON/base64 text!
6. **Interaction with `Esc`, `/clear`, and `/resume` (`platodoom/session.py` & `scripts/omp_qwen_adapter.py`):**
   - `clear_conversation()` (`session.py:2737`) does not clear pending unsent attachments, reset active image tracking, or prune temporary session clipboard image files.
   - `resume_conversation()` (`session.py:2409`), `save_state()` (`session.py:2048`), and `run_turn()` fallback history builder (`session.py:7279`) call `str(m.get("content") or "")` assuming string `content`; resuming a session with persisted image attachment metadata/stubs must handle structured metadata cleanly even if temporary clipboard files no longer exist on disk.
   - `_sanitize_omp_session_jsonl_after_cancel()` (`omp_qwen_adapter.py`) must preserve valid turn structure when interrupting a multimodal turn via `Esc` without leaving corrupted image/tool blocks.
   - `session._build_omp_capability_addendum()` (`session.py:6558`) does not inform the agent of the active Vision detail tier or how to inspect workspace images cleanly (`read` tool / re-reading evicted image paths).

---

### 2.3 Area 3 — Serving-Layer Vision Artifact Selection, Cache Validation, Stack Forwarding & Readiness Across All 8 Vision Models

#### Verified Authoritative Matrix of All 8 Vision-Capable Catalog Models (`platodoom/catalog.py`)
Verified live via `get_merged_model_catalog()` + `is_vision_capable_model()` + `verify_vram_compatibility()`:

| # | Model Alias | `hf_repo_id` | vLLM Vision-Capable Variants (`gpu_weights_gib` / `ple_ram` / `allowed`) | GGUF Artifacts & `mmproj_filename` Truth | Current `auto` + `enable_vision=True` Bug? |
|---:|---|---|---|---|---|
| 1 | `qwen-9b` | `Qwen/Qwen3.5-9B` | `BF16` (16.8), `Q4` (4.7) | *(none)* | OK (`vllm` on T4..G4; `llama.cpp` rejected) |
| 2 | `qwen-27b` | `Qwen/Qwen3.5-27B` | `BF16` (50.3), `FP8` (25.6), `Q4` (17.5) | `Q4_K_M` (`unsloth/Qwen3.5-27B-GGUF`, **`mmproj-F16.gguf`**) | OK on T4 (`llama.cpp` hybrid), L4..G4 (`vllm`) |
| 3 | `qwen3.8-27b` | `Qwen/Qwen3.8-27B` | `BF16` (50.3), `FP8` (25.6), `Q4` (17.9) | `Q4_K_M`, `Q8_0` (`unsloth/Qwen3.8-27B-GGUF`, **`mmproj-F16.gguf`**) | OK on T4 (`llama.cpp` hybrid), L4..G4 (`vllm`) |
| 4 | `qwen-35b-moe` | `Qwen/Qwen3.5-35B-A3B` | `BF16` (65.2), `FP8` (33.1), `Q4` (17.7) | `Q4_K_M` (`unsloth/Qwen3.5-35B-A3B-GGUF`, **`mmproj-F16.gguf`**) | OK on T4 (`llama.cpp` hybrid), L4..G4 (`vllm`) |
| 5 | `qwen-122b-moe` | `Qwen/Qwen3.5-122B-A10B` | `BF16` (227.2), `FP8` (115.5), `Q4` (67.65) | `Q4_K_M`, `Q8_0` (`unsloth/Qwen3.5-122B-A10B-GGUF`, **`mmproj-F16.gguf`**) | OK on A100-40GB (`llama.cpp` hybrid), A100-80GB..G4 (`vllm`) |
| 6 | `qwen4-35b-official` | `Qwen/Qwen4-35B-A3B-FP8` | `FP8` (35.27 / 19.07 PLE / A100-80GB..G4), `BF16` (65.26 / 38.15 PLE / G4) | *(none)* | OK (`vllm` on A100-80GB..G4; T4/L4/A100 rejected) |
| 7 | `qwen4-cyberfrost-35b` | `Blackfrost-AI/Cyber-Frost-35B-FP8` | `NVFP4` (22.14 / 19.07 / A100..G4), `FP8` (35.27 / 19.07 / A100-80GB..G4), `BF16` (65.26 / 38.15 / A100-80GB..G4) | `Q4_K_M`, `Q8_0` (`freakyskittle/Cyber-Frost-35B-GGUF`, **`mmproj-Cyber-Frost-35B-F16.gguf`**) | OK (`vllm` NVFP4/FP8; `llama.cpp` has verified `mmproj`) |
| 8 | `qwen4-obliteratus-35b` | `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED` | `BF16` (65.26 / 38.15 / A100-80GB..G4), `MXFP4_ONLINE` (21.2 / 38.15 / **A100..G4**) | `Q4_K_M`, `Q4_K_M_BUNDLED`, `Q8_0_BUNDLED` — **ALL THREE HAVE `mmproj_filename=None`!** | **BUG!** On A100-40GB, `auto+vis` & `llama.cpp+vis` select projector-less `Q4_K_M` GGUF and crash in Cell 4! Must skip projector-less GGUF -> route `auto+vis` to `vllm MXFP4_ONLINE` on A100 (or `BF16` on 80GB+) and reject `--engine llama.cpp --vision` locally in `< 1.0 s`! |

*(Spec 024 Issue #7 verification: `verify_stack_vram_compatibility` at `platodoom/catalog.py:5945,6165` already delegates solo `x=1` to `select_engine_and_artifact`, so `qwen3.8-27b`/`qwen-27b`/`qwen-35b-moe` on `T4` and `qwen-122b-moe` on `A100-40GB` pass via `llama.cpp` hybrid with `mmproj-F16.gguf`. This invariant MUST be preserved.)*

#### Discovered Serving-Layer `{errors}` & Gaps Against FS-025 §3.6
1. **Vision-blind engine & artifact selection in ALL THREE routers:**
   - `platodoom/catalog.py:select_engine_and_artifact()` (`L4749-L5300`) & `_match_gguf_artifact()` (`L4700-L4747`):
     - Does NOT reject `enable_vision=True` for text-only models (empirically confirmed: `verify_vram_compatibility("qwen-14b", 15.0, active_gpu_tier="T4", enable_vision=True)` returns `compatible=True`!).
     - Does NOT filter out GGUF artifacts where `mmproj_filename` is `None`/empty when `enable_vision=True` (empirically confirmed: `qwen4-obliteratus-35b` on `A100` returns `engine="llama.cpp"`, `selected_precision="Q4_K_M"` with `mmproj_filename=None`!).
     - Buggy no-op ternary at `L4963`: `"mmproj_filename": (matched_decl or {}).get("mmproj_filename") if enable_vision else (matched_decl or {}).get("mmproj_filename")`.
   - `curation/colab_server.py:select_colab_engine_and_artifact()` (`L734-L1121`) & `_eval_gguf_artifact()` (`L970-L987`):
     - Accepts `enable_vision: bool = False`, then NEVER checks `enable_vision` anywhere in the function body! Neither rejects text-only models nor skips projector-less GGUFs (`not (mmproj_file or ga.get("mmproj_filename"))`)!
   - `scripts/provision_colab_serving.py:_build_cell2_hardware_code()` (`L3079-L3544`):
     - Cell 2 router (`_c2_gguf_fits`, `_select_gguf`, `_select_vllm`) NEVER reads `SANDCASTLE_VLLM_ENABLE_VISION`, NEVER rejects text-only models under Vision, and NEVER skips `mmproj_filename=None` GGUFs when Vision is enabled!
2. **Cache validation parity bugs (Text-only cache followed by Vision-ON launch crashes in Cell 4):**
   - `scripts/provision_colab_serving.py:_build_cell3_dual_source_code()` (`L2168-L2185`):
     - `_verify_colab_checkpoint_fast()` ignores `mmproj` (`entry, _ = _c3_resolve_gguf_entry(...)`) and NEVER checks `preprocessor_config.json` for `vLLM` when `want_vis=True`! Thus a cached text-only GGUF (without `mmproj*.gguf`) or text-only vLLM checkpoint (without `preprocessor_config.json`) on Google Drive or `/content/models` is falsely declared valid, skipping download of the missing multimodal file and crashing in Cell 4!
     - Also at `L2264`: when `want_vis=True` and `mmproj_file` is empty/wildcard, `allow_pats` does not include `*mmproj*.gguf` as fallback.
     - Also when Google Drive holds the text-only GGUF without `mmproj*.gguf`, Cell 3 should stage/fetch the missing `mmproj` cleanly without silently returning the incomplete cache.
   - `curation/colab_server.py:_verify_checkpoint_files_fast()` (`L1448-L1535`) & `stage_checkpoint_to_disk()` (`L1733-L1912`):
     - `_verify_checkpoint_files_fast()` checks `require_mmproj` for `llama.cpp`, but has NO `require_preprocessor_config: bool = False` check for `vLLM` when `enable_vision=True` (so `build_vllm_serve_args` L2860 crashes later on missing `preprocessor_config.json`).
     - `stage_checkpoint_to_disk()` L1810 (GCS path) omits `require_mmproj` / `require_preprocessor_config`; L1850 (exact `gguf_file` path) skips downloading `mmproj` if `enable_vision=True` and `mmproj_file` is `None`.
3. **Multi-model stack Vision & `mmproj` forwarding drops:**
   - `scripts/provision_colab_serving.py` Cell 3 stack loop (`L2346-L2375`) calls `download_model_for_colab_cell3()` WITHOUT `gguf_file`, `gguf_pattern`, `mmproj_file`, or per-slot `enable_vision`, and writes `STAGED_STACK_MODELS` dicts WITHOUT `mmproj_file` or `enable_vision`.
   - `curation/colab_server.py:load_model_stack()` (`L6225-L6375`) applies a single global `eff_vision` instead of respecting per-slot `item_d.get("enable_vision")` / `item_d.get("vision")`, and `_spawn_for_selection()` (`L5683-L5751`) does NOT forward `mmproj_path` from `selection.get("mmproj_filename")` to `_llama_spawner`!
4. **Dropped `enable_vision` arguments across routing & switching call sites:**
   - `scripts/provision_colab_serving.py:3654-3708` (`_build_headless_drive_notebook_bytes` -> `read_gpu_routing_profile`, `_resolve_ssot_multi_model_agents`, `_resolve_ssot_stack`).
   - `scripts/provision_colab_serving.py:6833` (`_attempt_inplace_endpoint_model_switch` -> `verify_vram_compatibility`).
   - `scripts/provision_colab_serving.py:7975` (`main()` -> `read_gpu_routing_profile`).
   - `curation/api_client.py:604` (`route_gpu_for_model_count` -> `resolve_multi_model_agent_allocation`).
   - `platodoom/session.py:4402,4453` (`switch_model` warm-attach / compatible-switch -> `_verify_vram_compatibility`).
5. **Live multimodal readiness probe missing on hot-reload / `/vision on` / Cell 4 warmup:**
   - Cell 6 (`provision_colab_serving.py:2950-3040`) already implements `_make_probe_png_data_url()` and verifies a live `image_url` request when `active_vision=True`.
   - **Gaps:** Cell 4 warmup (`colab_server.py:7215-7236`), `BatchedQwen35ServingEngine.switch_model()` (`colab_server.py:6040-6125`), and `curation/api_client.py:probe_colab_qwen_endpoint()` (`L1960-L2060`, `verify_inference=True`) ONLY send text prompts (`"ping"` / `"Reply with OK."`). When toggling `/vision on` or `/model <alias> --vision` on a warm GPU, no multimodal image probe is executed to prove the live vision encoder/projector actually processes pixels!
   - Furthermore, `curation/colab_server.py` `handle_chat_completion()` (`L6402`) and `_handle_sse_streaming_chat_completion()` (`L6520`) do NOT fail fast (HTTP 400) if incoming messages contain `image_url` blocks while `slot.vision is False`.
6. **Checked-in notebook parity (`notebooks/serve_sandcastle_vllm.ipynb`):**
   - Verified via live inspection: Cell 2 lacks `SANDCASTLE_VLLM_ENABLE_VISION` filtering, Cell 3 lacks `mmproj` and `preprocessor_config.json` cache validation parity, and Cell 4 embeds the pre-FS-025 `colab_server.py` supervisor. Must be resynced whenever `provision_colab_serving.py` / `colab_server.py` change.

---

### 2.4 Area 4 — `RUNTIME_BUNDLE_MANIFEST` & Test Parity
- `platodoom/bundle.py:27-122` (`RUNTIME_BUNDLE_MANIFEST`) and `bin/platodoom.mjs:16-111` (`RUNTIME_BUNDLE_MANIFEST`) currently contain **94 identical entries**.
- `tests/test_fs015_local_control_plane.py:127-134` (`test_bundle_manifest_parity_between_python_and_mjs`) strictly asserts:
  1. `len(py_manifest) == 94` (hardcoded count!), and
  2. `mjs_manifest == py_manifest` (exact order & contents!).
- `tests/test_fs015_local_control_plane.py:68-125` (`TestZeroCustomMathAndZeroShadowCatalogAudit`) scans `SLICE_A_FILES` for `FORBIDDEN_SYMBOLS` (e.g., `_VISION_CAPABLE_ALIASES`, `_TEXT_ONLY_ALIASES`, `FALLBACK_MODEL_CATALOG`, custom KV math symbols — never introduce any of these!).
- **Mandatory Lockstep Rule:** Any new Python module added under `platodoom/` (such as `platodoom/vision.py`) MUST be added in identical sorted position to:
  1. `platodoom/bundle.py` (`RUNTIME_BUNDLE_MANIFEST`),
  2. `bin/platodoom.mjs` (`RUNTIME_BUNDLE_MANIFEST`),
  3. `tests/test_fs015_local_control_plane.py:129` (updated exact length assertion + `SLICE_A_FILES` if appropriate).

---

## 3. Existing Modules & Functions to Reuse and Extend

Downstream planners and implementers MUST reuse and extend these existing symbols rather than writing shadow helpers:

| Module | Existing Symbol / Signature | Current Behavior to Reuse / Extend |
| :--- | :--- | :--- |
| `platodoom/catalog.py` | `is_vision_capable_model(model_alias: Any, *, config=None) -> bool` (`L4153`) & `VISION_CAPABLE_MODEL_ALIASES` | O(1) zero-I/O SSOT predicate covering all 8 vision-capable models. Reuse everywhere (CLI pre-boot check, REPL guardrails, catalog router). Do NOT create shadow alias sets (blocked by `test_fs015_local_control_plane.py`). |
| `platodoom/catalog.py` | `select_engine_and_artifact(model_alias_or_repo, *, gpu_tier, vram_total_gib, host_ram_avail_gib, disk_free_gib, engine_preference, requested_precision, gguf_repo_id, gguf_file, enable_vision=False, config=None)` (`L4749`) & `_match_gguf_artifact(...)` (`L4700`) | Extend `enable_vision=True` filtering directly here (reject text-only models; filter GGUFs requiring non-null `mmproj_filename`; preserve `T4`/`A100` hybrid `llama.cpp` Vision for models with `mmproj`). |
| `platodoom/catalog.py` | `verify_vram_compatibility(...)` (`L5381`) & `verify_stack_vram_compatibility(...)` (`L5891`) | Already delegate to `select_engine_and_artifact(..., enable_vision=enable_vision)`; fixing `select_engine_and_artifact` automatically fixes both. |
| `platodoom/repl.py` | `should_prompt_preboot_vision(...)` (`L782`) & `prompt_preboot_vision_choice(...)` (`L806`) | Reuse directly for interactive startup pre-boot prompt (and `/model` active-model re-selection). |
| `platodoom/terminal_ui.py` | `RawTerminalGuard` (`L129`), `read_key_event(fd, disambig_sec=0.035)` (`L255`), `InteractiveLineEditor.readline(prompt, *, on_ctrl_o=None, save_history=True)` (`L513`) | Extend `read_key_event` with `ctrl_v` (`0x16`) and `tab` (`0x09`); extend `InteractiveLineEditor.readline` with `on_ctrl_v`, `on_paste`, `on_tab`, and optional status/attachment badge header callback. |
| `platodoom/session.py` | `WarmVisionMismatchError` (`L389`), `_extract_probe_model_vision_and_context()` (`L592`), `switch_model(..., enable_vision=...)` (`L4237`), `handle_slash_command()` (`L5273`), `clear_conversation()` (`L2737`), `resume_conversation()` (`L2409`) | Extend `PlatoSession` with `vision_detail_tier`, `active_image_budget`, `pending_attachments`, `set_vision_mode()`, `/vision`, `/attach`, `/detach`, and explicit `vision=` + `images=` + `image_count_budget=` passing to `run_omp_turn`. |
| `scripts/omp_qwen_adapter.py` | `OMP_MODEL_YML_ALLOWED_KEYS` (`L842`), `resolve_omp_model_registration(..., vision_override=...)` (`L1181`), `OmpRpcSession._run_turn_locked()` (`L4026`), `run_omp_turn()` (`L5094`) | Reuse `OMP_MODEL_YML_ALLOWED_KEYS` (`imageCountBudget` already whitelisted!); emit `imageCountBudget` in `resolve_omp_model_registration`; accept `images: Optional[Sequence[Mapping[str, Any]]]` and `image_count_budget: Optional[int]` in both `OmpRpcSession` and `run_omp_turn`; forward `"images"` on RPC `prompt` frames. |
| `curation/colab_server.py` | `select_colab_engine_and_artifact()` (`L734`), `_verify_checkpoint_files_fast()` (`L1448`), `stage_checkpoint_to_disk()` (`L1733`), `build_vllm_serve_args()` (`L2723`), `build_llama_server_args()` (`L3054`), `_normalize_chat_messages_roles_and_content()` (`L4346`), `BatchedQwen35ServingEngine.switch_model()` (`L5761`) & `load_model_stack()` (`L6131`) | Extend with `enable_vision` artifact filtering, `require_preprocessor_config`, per-slot stack vision + `mmproj` forwarding, `llama.cpp` ordinal+filename multi-image separators, preserving multimodal `role: "tool"` arrays, fail-fast on image payloads when `not slot.vision`, and live multimodal warmup/readiness probe. |
| `scripts/provision_colab_serving.py` | `_make_probe_png_data_url()` (`L2949`), `_build_cell2_hardware_code()` (`L3079`), `_build_cell3_dual_source_code()` (`L2057`), `_build_cell6_verification_code()` (`L2914`), `_attempt_inplace_endpoint_model_switch()` (`L6792`) | Reuse `_make_probe_png_data_url()` pattern across `colab_server.py` and `curation/api_client.py`; fix Cell 2 vision GGUF filtering, Cell 3 `mmproj` + `preprocessor_config.json` cache validation and stack forwarding, and dropped `enable_vision` kwargs. |
| `curation/api_client.py` | `probe_colab_qwen_endpoint(..., verify_inference=False)` (`L1508`) | Extend with optional `verify_vision_inference: bool = False` (or auto-run tiny PNG probe when `verify_inference=True` and live endpoint reports `vision=True`). |

---

## 4. Required Code Edits, New Components, Callers & Verification Impact

### 4.1 Genuinely Missing New Component
- **`platodoom/vision.py`** *(new pure-local multimodal media & attachment module — add to `RUNTIME_BUNDLE_MANIFEST` in both `platodoom/bundle.py` and `bin/platodoom.mjs`)*:
  - **Detail tiers & budgets:** `VISION_DETAIL_TIERS = {"low": (672, 100*1024), "medium": (1120, 250*1024), "high": (1568, 500*1024)}`, `DEFAULT_VISION_DETAIL = "medium"`, `DEFAULT_ACTIVE_IMAGE_BUDGET = 4`, `MAX_IMAGES_PER_TURN = 6`, `MAX_INPUT_FILE_BYTES = 50 * 1024 * 1024`, `MAX_REQUEST_IMAGE_B64_BYTES = 2 * 1024 * 1024`.
  - **Magic-byte format detection & fail-fast validation (`< 100 ms`):** Inspects file headers for PNG, JPEG, WebP, GIF, BMP, TIFF, HEIC/HEIF (`ftypheic`/`ftypheix`/`ftypmif1`/`ftypmsf1`); rejects nonexistent, empty (0 B), > 50 MiB, corrupt/spoofed-extension, and unsupported binary containers (PDF, SVG, video) with actionable diagnostics naming supported raster formats.
  - **Pre-send image normalization (`<= 300 ms`):** Applies EXIF orientation, normalizes to sRGB, extracts Frame 0 on animated GIFs (with animated notice), composites alpha cleanly over neutral background when encoding JPEG (or retains PNG if within tier byte budget), never upscales native images `<= max_edge`, enforces base64 payload budget (`<= 100 / 250 / 500 KiB`). Primary backend: `Pillow`; deterministic macOS fallback: native `sips` (handles HEIC/TIFF/PNG/JPEG/BMP/GIF); fail-fast with concrete install remediation if neither backend is available.
  - **macOS clipboard image capture (`<= 500 ms`):** Probes clipboard type via `osascript` (never hijacking text paste!); writes PNG/TIFF image payload to session-scoped attachment cache directory; returns non-fatal hint when clipboard is empty or headless/SSH without GUI clipboard.
  - **Drag-and-drop & `@file` path parser:** Unescapes shell-escaped paths (`My\ Screenshot.png`), single/double quotes, Unicode, and `file://` percent-encoded URIs; extracts `@path` mentions while strictly ignoring emails (`user@example.com`), handles (`@poteto`), and decorators (`@dataclass`); distinguishes image files from text files (non-image `@file` stays a lightweight pointer).
  - **Multi-image `llama.cpp` ordinal+filename text separator & eviction stub builders:**
    - Separator: `Image {i} ({filename}):` before every image when `>= 2` images appear in a turn.
    - Eviction stub: `[Image previously inspected and evicted from active pixel buffer: {filename} ({orig_w}×{orig_h} -> {norm_w}×{norm_h}, {detail}) — path: {abs_path}]`.
  - **Session attachment cache management:** Session-scoped temp dir under `<platodoom_home>/cache/vision/<session_slug>/` (`0700`) with deterministic cleanup on `/clear` and TTL pruning.

### 4.2 Exact File-by-File Edit Map & Caller Graph

| File | Required Modifications | Upstream Callers / Downstream Consumers |
| :--- | :--- | :--- |
| **`platodoom/vision.py`** *(new)* | Implement validation, normalization (`low`/`medium`/`high`), Pillow + `sips` fallback, macOS `osascript` clipboard capture, drag-and-drop unescaping, `@file` mention resolver, badge formatting, `llama.cpp` separator & eviction helpers, session temp dir cleanup. | Called by `platodoom/cli.py`, `platodoom/repl.py`, `platodoom/terminal_ui.py`, `platodoom/session.py`, `scripts/omp_qwen_adapter.py`. |
| **`platodoom/config.py`** | Add `"vision"` block to `DEFAULT_USER_CONFIG_SCHEMA` (`default_detail_tier: "medium"`, `active_image_budget: 4`, `max_images_per_turn: 6`, `attachment_cache_ttl_sec: 86400`), add `resolve_vision_cache_dir(session_slug, env)` (`0700`), and mirror default schema in `bin/platodoom.mjs`. | Consumed by `platodoom/session.py`, `platodoom/vision.py`, `platodoom/cli.py`, `platodoom/bundle.py`. |
| **`platodoom/catalog.py`** | Fix `select_engine_and_artifact()` (`L4749`) & `_match_gguf_artifact()` (`L4700`): (1) reject `enable_vision=True` when `not is_vision_capable_model(profile)` with exact vision-capable model list (`code="vision_unsupported_model"`); (2) when `enable_vision=True`, require non-null `mmproj_filename` on GGUF candidates (skipping projector-less GGUFs like `qwen4-obliteratus-35b` so `auto` routes `A100` to `vLLM MXFP4_ONLINE` and explicit `--engine llama.cpp --vision` fails fast `< 1.0 s` with `code="missing_mmproj"`); (3) preserve `T4`/`A100` hybrid `llama.cpp` Vision for models with verified `mmproj` (`qwen3.8-27b`, `qwen-27b`, `qwen-35b-moe`, `qwen-122b-moe`, `qwen4-cyberfrost-35b`). | Called by `platodoom/session.py`, `platodoom/cli.py`, `curation/api_client.py`, `scripts/provision_colab_serving.py`, `tests/test_fs015_local_control_plane.py`, `tests/test_qwen4_catalog_and_colab_serving.py`. |
| **`platodoom/cli.py`** | (1) Add repeatable `-i` / `--image` CLI flag (`action="append"`) and parse `@<path>` positional image args for one-shot and startup invocations; (2) Pre-boot `< 1.0 s` local Vision compatibility validation via `verify_vram_compatibility(..., enable_vision=True)` whenever `--vision` or images are passed; (3) In interactive TTY when no warm GPU is attached and `enable_vision is None` and model is vision-capable, prompt `Vision? [y/N]:` before booting (respecting `--vision`/`--no-vision`/`--non-interactive`/`--json`/warm adoption); (4) Fail fast `< 1.0 s` in non-interactive (`-p`/`--json`/non-TTY) mode if images are supplied while `Vision: OFF` or on text-only model; (5) Pass initial `images` to `session.run_turn()` (one-shot) or pre-queue on `session` (interactive). | Invoked by `bin/platodoom.mjs` and tests (`test_qwen4_cli_session_vision.py`, `test_fs015_local_control_plane.py`). |
| **`platodoom/terminal_ui.py`** | (1) Decode `0x16` -> `KeyEvent("ctrl_v")` and `0x09` -> `KeyEvent("tab")` in `read_key_event()`; (2) Extend `InteractiveLineEditor.readline()` with optional hooks `on_ctrl_v`, `on_paste`, `on_tab`, and `get_status_lines` (for compact pending attachment badges `[Image #1: ...]`), ensuring plain text paste continues untouched and `@` completion only triggers on path-like tokens. | Consumed by `platodoom/repl.py` and PTY tests (`tests/test_fs024_terminal_ux_and_routing.py`). |
| **`platodoom/repl.py`** | (1) Wire `on_ctrl_v` (clipboard image capture -> attach or fall back to text), `on_paste` (detect drag-and-drop image paths vs plain text, or empty bracketed paste image capture), `on_tab` (`@` workspace path completion), and attachment badge rendering into `_read_repl_line`; (2) Add `/vision`, `/attach`, `/detach` REPL dispatch & Vision-OFF interactive 3-option guardrail (`[1] Enable Vision ON & send / [2] Cancel / [3] Send text-only`); (3) Fix `/model` re-selection on currently active vision-capable model so `Vision? [y/N]:` is NOT suppressed when re-selecting the active model; (4) Add truthful `Vision:` field to `render_session_banner()` (`L989`) matching `render_compact_top_left_welcome()` and `/status`; (5) Prompt `Vision? [y/N]:` before first cold boot in interactive REPL if not yet decided. | Consumed by `platodoom/cli.py` and REPL tests (`test_qwen4_cli_session_vision.py`, `test_fs024_terminal_ux_and_routing.py`). |
| **`platodoom/session.py`** | (1) Add `vision_detail_tier`, `active_image_budget`, `pending_attachments`, and persisted `image_history_index` state on `PlatoSession`; (2) Add `/vision`, `/attach`, `/detach` to `BUILTIN_SLASH_COMMANDS`, `/help`, and `handle_slash_command()`; implement `set_vision_mode(enabled: bool)` calling `switch_model(self.active_model, enable_vision=enabled)` (verifying multimodal probe & updating `warm_vision_enabled` / closing stale `OmpRpcSession`); (3) Pass `vision=effective_vision`, `images=turn_images`, `image_count_budget=self.active_image_budget`, and `vision_detail_tier=self.vision_detail_tier` explicitly in `run_turn()` -> `eff_run_omp_turn(...)` and propagate vision state in `invoke_subagent()`; (4) Enforce single-turn cap `<= 6`, active pixel budget `<= 4` eviction stubs, and total request b64 cap `<= 2.0 MiB`; (5) Pass `enable_vision` into `_verify_vram_compatibility` at `L4402, L4453` and update `will_model_switch_require_boot_or_reload()` to allow vision-state change checks; (6) Update `clear_conversation()` (discard pending attachments + reset pixel window + prune session temp cache) and `resume_conversation()` / `save_state()` / fallback prompt builder (`L2048, L2515, L7279`) so historical image metadata/stubs load cleanly without crashing if temp files were deleted; (7) Add Vision detail-tier / visual inspection guidance to `_build_omp_capability_addendum()`. | Called by `platodoom/cli.py`, `platodoom/repl.py`, `platodoom/swarm.py`, and tests. |
| **`scripts/omp_qwen_adapter.py`** | (1) Add `image_count_budget` to `resolve_omp_model_registration()` (`models.yml` `"imageCountBudget": 4` when `live_vision=True`); (2) Include `"vision"` and `"image_count_budget"` in `OmpRpcSession.compute_fingerprint()` (`L4280`); (3) Accept `images: Optional[Sequence[Mapping[str, Any]]]` and `image_count_budget: Optional[int]` in `OmpRpcSession._run_turn_locked()` and `run_omp_turn()`; send `"images"` on RPC `{"type": "prompt", "message": ..., "images": [...]}` frames and force RPC mode (`--mode rpc --no-ui`) whenever `images` is non-empty even in Plan/one-shot mode; (4) Verify `_sanitize_omp_session_jsonl_after_cancel()` keeps multimodal JSONL history valid after `Esc` interrupts. | Called by `platodoom/session.py`, `scripts/qwen_worktree_agent.py`, `platodoom/rsi/omp_runner.py`, and OMP tests. |
| **`curation/colab_server.py`** | (1) Enforce `enable_vision` in `select_colab_engine_and_artifact()` (`L734`) & `_eval_gguf_artifact()` (`L970`) — reject text-only models and skip `mmproj_filename=None` GGUFs when `enable_vision=True`; (2) Add `require_preprocessor_config` check to `_verify_checkpoint_files_fast()` (`L1448`) and pass it from `stage_checkpoint_to_disk()` (`L1733`, including GCS path `L1810` + wildcard `*mmproj*.gguf` fallback at `L1850`); (3) Forward `mmproj_path` in `_spawn_for_selection()` (`L5700`) and support per-slot `enable_vision` + `mmproj_file` in `load_model_stack()` (`L6225`); (4) Fix `_normalize_chat_messages_roles_and_content()` (`L4346`): preserve list-typed multimodal `role: "tool"` content instead of `json.dumps()` (`L4408`), insert explicit ordinal+filename text separators (`Image N (...):`) whenever `engine == "llama.cpp"` and `>= 2` images exist in a message, honor `max_images_per_prompt` eviction with informative stubs; (5) Fail fast with HTTP 400 (`vision_disabled`) in `handle_chat_completion()` & `_handle_sse_streaming_chat_completion()` if image blocks arrive on a `slot.vision == False` slot; (6) Run tiny PNG multimodal probe during `switch_model()` / Cell 4 warmup whenever `slot.vision is True`. | Single-sourced into Colab Cell 4 via `get_cell4_supervisor_source()`; tested by `test_fs015_colab_dual_engine.py` & `test_qwen4_catalog_and_colab_serving.py`. |
| **`scripts/provision_colab_serving.py`** | (1) Fix Cell 2 (`_build_cell2_hardware_code` `L3079`): read `SANDCASTLE_VLLM_ENABLE_VISION`, reject text-only models, skip `mmproj_filename=None` GGUFs under Vision; (2) Fix Cell 3 (`_build_cell3_dual_source_code` `L2057`): validate `mmproj*.gguf` (for `llama.cpp`) AND `preprocessor_config.json` (for `vLLM`) inside `_verify_colab_checkpoint_fast()` when Vision is enabled (fetching missing multimodal file cleanly instead of declaring text-only cache valid!), add `*mmproj*.gguf` fallback when `want_vis=True`, and forward `gguf_file`/`gguf_pattern`/`mmproj_file`/`enable_vision` in the multi-model stack loop (`L2346-L2375`); (3) Forward `enable_vision` and `engine_preference` in `_build_headless_drive_notebook_bytes()` (`L3654-L3708`), `_attempt_inplace_endpoint_model_switch()` (`L6833`), and `main()` (`L7975`). | Invoked by `platodoom/session.py`, `platodoom/standby.py`, `platodoom/swarm.py`, and serving tests. |
| **`curation/api_client.py`** | (1) Forward `engine_preference` and `enable_vision` at `L604` (`route_gpu_for_model_count`); (2) Add optional `verify_vision_inference: bool = False` (or auto multimodal tiny-PNG probe when `verify_inference=True` and live `/v1/models` reports `vision=True`) in `probe_colab_qwen_endpoint()` (`L1960`). | Called by `platodoom/session.py`, `scripts/provision_colab_serving.py`, `scripts/omp_qwen_adapter.py`. |
| **`notebooks/serve_sandcastle_vllm.ipynb`** | Regenerate / sync static notebook cells (Cell 1–6) from updated `provision_colab_serving.py` and `colab_server.py` (with zero embedded secrets). | Verified by `tests/test_fs015_colab_dual_engine.py:583,1529` & `tests/test_qwen4_catalog_and_colab_serving.py:501`. |
| **`platodoom/bundle.py`**, **`bin/platodoom.mjs`**, **`scripts/postinstall.mjs`** | Add any new module (`platodoom/vision.py`) identically to `RUNTIME_BUNDLE_MANIFEST` in both `bundle.py` and `bin/platodoom.mjs`; mirror `"vision"` defaults in `bin/platodoom.mjs` `defaultCfg`; optionally verify `PIL` in `postinstall.mjs` while keeping native `sips` fallback unconditional. | Verified by `tests/test_fs015_local_control_plane.py:127-134`. |

### 4.3 Existing Test Assertions Affected by FS-025 (Must Coordinate During Implementation)
1. **`tests/test_fs015_local_control_plane.py:129`** — Hardcodes `self.assertEqual(len(py_manifest), 94)`. Update count to match new `RUNTIME_BUNDLE_MANIFEST` length (e.g., `95` if adding `platodoom/vision.py`) and ensure zero `FORBIDDEN_SYMBOLS`.
2. **`tests/test_qwen4_cli_session_vision.py:282`** — `test_cli_main_does_not_prompt_vision_on_bootup_and_respects_explicit_flags` asserts the legacy behavior of skipping `Vision? [y/N]:` at CLI startup. Update to align with FS-025 §3.1.1 / Acceptance `V-1` (prompts `Vision? [y/N]:` on fresh interactive TTY boot for vision-capable models when no warm GPU is adopted and neither `--vision` nor `--no-vision` was passed).
3. **`tests/test_fs015_colab_dual_engine.py:583,1529` & `tests/test_qwen4_catalog_and_colab_serving.py:501`** — Enforce static `notebooks/serve_sandcastle_vllm.ipynb` parity with live `catalog.py`, `colab_server.py`, and `provision_colab_serving.py`. Keep `test_a100_40gb_auto_routes_obliteratus_to_llama_cpp_gguf` (`L636`) passing for text-only (`enable_vision=False`), while adding Vision-ON (`enable_vision=True`) tests verifying `vLLM MXFP4_ONLINE` routing on `A100` and `< 1.0 s` fail-fast on `--engine llama.cpp --vision`.
