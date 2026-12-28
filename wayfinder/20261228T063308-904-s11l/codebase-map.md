# Codebase & Dataflow Map — FS-046 Part 3 of 3 (All 3 Colab Episode Notebooks & Colab Staging)

**Run ID:** `20261228T063308-904-s11l`  
**Branch:** `agent/codebase-mapper-20261228T063308-904-s11l`  
**Target Specification:** [functional_specification_046.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261228T063308-904-s11l/functional_specification_046.md) (§1.3 `[F-01..F-08]`, §2.2 #2, §3.2, §3.3, §3.4, §4, §5.3, §6 `[EC-03, EC-04, EC-06, EC-07, EC-09, EC-10, EC-12..16]`, §7.1 #3 ONLY)  
**Primary Research Reference:** [voice_cloning_and_minimax_h3_research.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261228T063308-904-s11l/docs/voice_cloning_and_minimax_h3_research.md)  
**Glossary Alignment:** [LANGUAGE.md](file:///Users/diesel/Desktop/platodoom-cli/.sandcastle/worktrees/agent-codebase-mapper-20261228T063308-904-s11l/LANGUAGE.md) (`{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Custom Clip Builder}`, `{Web Delivery Packaging}`, `{Public TikTok-Style Website}`, `{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`).

---

## 1. Scope Boundaries & Current Project Shape

### 1.1 Strict Part 1 / Part 2 / Part 3 Ownership Boundaries
- **Merged on `main` (READ-ONLY — DO NOT EDIT in Part 3):**
  - **Part 1 (`5187d66`):** `platodoom/channels.py`, `platodoom/dialogue_assembler.py`, `platodoom/episode_compiler.py`, `platodoom/visual_styles.py`, `platodoom/voice_studio.py`
  - **Part 2 (`b1a0c0c`):** `platodoom/films.py`
  - **Disjoint / Out of Scope (DO NOT EDIT):** `platodoom/batch_queue.py`, `notebooks/Voice_Studio_VoxCPM2_Qwen3TTS.ipynb`, `notebooks/Qwen_Image_2_1_Studio.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`, `notebooks/MiniMax_H3_Character_Swap.ipynb`, `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`, `platodoom/afk/`, `platodoom/rsi/`, `web/`, `server/`, `/Users/diesel/desktop/mycastle`.
- **In-Scope Part 3 Writable Surfaces:**
  1. `notebooks/MiniMax_H3_Episode_Engine.ipynb` (`{Direct Studio Notebook}` for `base_20step`, `base_30step`, `realism_30step` — **7 cells**)
  2. `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (`{Direct Studio Notebook}` for `turbo_8step` default — **6 cells**)
  3. `notebooks/MiniMax_H3_Episode_Batch.ipynb` (`{FIFO Batch Notebook}` warm multi-channel drainer for `queue/episodes/` — **6 cells**)
  4. `platodoom/films_colab.py` (Direct Studio & Batch notebook `@param` stamping, manifest profile alignment, staging)
  5. Test suites: new dedicated `tests/test_fs046_part3_*.py` plus targeted evolution of existing Colab notebook contract assertions in `tests/test_fs042_part3_colab_relay_engine.py`, `tests/test_fs043_part4_colab_audio_guided_rendering.py`, and (if needed) `tests/test_fs038_part2_colab_graphs.py`.
- **Bundle & Repo Hygiene Invariants:**
  - `platodoom/bundle.py` (`L194-L196`) and `bin/platodoom.mjs` already include all 3 episode notebooks and `platodoom/films_colab.py` in the exact 183-entry `RUNTIME_BUNDLE_MANIFEST` (verified by `test_fs046_part1_neutral_compiler_and_voice_contracts.py:L1264`). Adding zero new runtime `.py` files keeps bundle parity intact.
  - Zero custom ComfyUI node files may exist in the repository (`tests/test_fs042_part3_colab_relay_engine.py:L321` enforces `list(REPO_ROOT.rglob("*custom_nodes*")) == []`; FS-046 §7.1 #3 forbids custom handrolled audio DSP or DiT sampler code). All ComfyUI custom nodes are installed on Colab from pinned upstream repositories.
  - Cell counts `(engine=7, turbo8=6, batch=6)`, empty `outputs: []` on all code cells, zero secret tokens, and 5-notebook byte-identical `_apply_platodoom_watermark_standalone` are strictly enforced across existing tests.

### 1.2 Active Entry Points & Notebook Cell Architecture

| Entry Point / Artifact | Cells | Role & Active Runtime Flow |
| :--- | :---: | :--- |
| `platodoom/films_colab.py` | — | Stamps tracked `.ipynb` templates in memory (`build_configured_episode_notebook_dict`, `build_configured_batch_notebook_dict`), aligns manifests (`_align_manifest_for_target_profile`), stages to local `0o600` cache + GCS + optional Drive launcher shell (`stage_episode_colab_notebook`, `stage_batch_colab_notebook`), and launches `open_tab` or Selenium `autorun` (`launch_episode_on_colab`, `start_batch_colab_autorun`). |
| `notebooks/MiniMax_H3_Episode_Engine.ipynb` | 7 | **C0** Markdown · **C1** GCS auth + GPU VRAM probe + `resolve_episode_render_flags` + `package_and_publish_web_delivery` · **C2** ComfyUI + Continuation node install + `probe_minimax_quant_kernels` + `resolve_minimax_precision_and_vae` · **C3** HF weights download (+ early `discover_episode_on_gcs` boot-skip for Realism LoRA) · **C4** ComfyUI server launch (`--cache-none`) + startup node probe · **C5** Render loop (single + FS-042 Choice A relay chains + FS-043 dialogue staging/remux) · **C6** Watermark + `stitch_episode_with_music_bed` + web delivery publish. |
| `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` | 6 | **C0** Markdown · **C1** GCS auth + GPU VRAM probe + `package_and_publish_web_delivery` · **C2** ComfyUI + Continuation install + precision matrix · **C3** HF weights + 8-step Turbo v1.1 LoRA download · **C4** ComfyUI server launch (`--cache-none`) + startup node probe · **C5** Render loop (single + Choice A relay chains) + `concat_draft_clips_uniform` + watermark + web delivery publish. |
| `notebooks/MiniMax_H3_Episode_Batch.ipynb` | 6 | **C0** Markdown · **C1** GCS auth + GPU VRAM probe + FIFO lease/fencing/heartbeat + `emit_batch_receipt_and_unassign` + watermark + `package_and_publish_web_delivery` · **C2** ComfyUI + Continuation install + precision matrix · **C3** HF weights + conditional Realism/Turbo LoRA boot preload · **C4** ComfyUI server launch (`--cache-none`) + startup node probe · **C5** Strict FIFO drain loop (`queue/episodes/` + `platodoomsocial/queue/`), per-episode profile switching, Choice A relay checkpointing, `stitch_episode_with_music_bed`, web delivery publish, `runtime.unassign()`. |

---

## 2. End-to-End Dataflow & Storage Contracts (Merged Part 1 & Part 2 -> Colab Part 3)

### 2.1 `{GCS Single Source of Truth}` Object Layout
1. **Episode Manifest:** `channels/<channel_id>/episodes/<episode_id>/episode.json` (or `job_doc["manifest_object_path"]` under `platodoomsocial/` for website submissions).
2. **Voice Studio Master Library (`platodoom/voice_studio.py:L478-L680`):**
   - Master reference WAV: `refs/voices/<voice_id>/master_ref.wav` (or flat `refs/voices/<file>.<ext>`).
   - Metadata: `refs/voices/<voice_id>/voice_meta.json` containing `voice_id`, `display_name`, `language`, `ref_text`, `duration_sec`, `sample_rate`, optional `pitch_shift_semitones` (`float | None` in `[-12.0, +12.0]`), optional `rvc_model_gcs_path` (`str | None`, relative GCS path under `refs/voices/<voice_id>/...` ending in `VALID_RVC_MODEL_EXTENSIONS`, e.g. `.pth` / `.zip`).
3. **Precision-Override Assembled Dialogue Artifacts (`platodoom/dialogue_assembler.py:L970-L1430`):**
   - `channels/<channel_id>/episodes/<episode_id>/dialogue/clip_<tok>_master_48k.wav` (48 kHz 16-bit stereo, exact `T_aud * 1200` samples, `-17 LUFS`, `TP <= -1.5 dBFS`).
   - `channels/<channel_id>/episodes/<episode_id>/dialogue/clip_<tok>_guide_32k.wav` (32 kHz 16-bit stereo, exact `T_aud * 800` samples, `% 800 == 0`).
   - Custom GCS metadata on `guide_32k.wav`: `dialogue_track_hash`, `target_audio_tokens`, `expected_sample_count`, `sample_rate="32000"`, `channels="2"`, `audio_vae_crop_input="false"`, `speech_spans` (compact JSON), `speech_token_spans` (JSON `[[s_tok, e_tok], ...]`), `room_acoustics_preset`, `room_acoustics_resolved`.
4. **Colab Render Checkpoints & Relay Batons (`platodoom/channels.py` / Notebook Cell 5):**
   - Standalone clip: `<ep_gcs_prefix>/(draft_)?clip_<tok>.mp4`
   - Assembled chain: `<ep_gcs_prefix>/(draft_)?chain_<start>_to_<end>.mp4`
   - Per-clip relay checkpoints (`relay_checkpoint_paths`): `<ep_gcs_prefix>/relay/(draft_)?clip_<tok>_{video.mp4, audio.flac, tail_video.latent, tail_audio.latent}`
   - Checkpoint metadata: `<ep_gcs_prefix>/relay/(draft_)?relay_meta.json` (schema v1.0, keyed by natural-width `clip_token`: `"01"`, `"02"`, ..., `"100"`, storing `dialogue_track_hash`, `audio_sample_rate`, `target_audio_tokens`, `segment_kind`, `relay_role`).
5. **FIFO Batch Queue Jobs:** `queue/episodes/<batch_job_id>.json` (`manifest_object_path`, `render_profile_id`, `channel_id`, `target_id`, `gcs_output_prefix`, `watermark_enabled`, `lease`).

### 2.2 Merged Part 1 `episode.json` & Per-Clip Schema Contracts (Read-Only Producers)
Produced and validated by `platodoom/channels.py:validate_episode_manifest` (`L9620-L10050`), `platodoom/channels.py:ChannelGCSStore.validate_episode_assets_on_gcs` (`L13550-L13720`), `platodoom/dialogue_assembler.py`, and `platodoom/visual_styles.py`:

- **Episode-Level Fields:**
  - `ref_image_size`: `"max"` (default for character-bearing episodes on both photorealistic & stylized channels) or `"match"`.
  - `ref_image_max_edge_px`: `1536` (`REF_IMAGE_MAX_EDGE_PX = 1536`, strictly validated `1..1536`).
  - `render_profile`:
    ```json
    {
      "profile_id": "turbo_8step | base_20step | base_30step | realism_30step",
      "workflow_mode": "draft_turbo_8step | final_base_zero_lora | final_30step_realism",
      "backing_notebook": "notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb | notebooks/MiniMax_H3_Episode_Engine.ipynb",
      "notebook_name": "MiniMax_H3_Prompt_Lab_Turbo8.ipynb | MiniMax_H3_Episode_Engine.ipynb",
      "use_realism_lora": false,
      "realism_lora_strength": 0.0,
      "realism_trigger_token": "",
      "steps": 8 | 20 | 30,
      "sampler": "euler | res_multistep",
      "scheduler": "simple | beta",
      "shift_video": 6.0 | 12.0,
      "shift_audio": 3.0,
      "quantization": "int8_convrot",
      "precision_override_turbo_advisory": true
    }
    ```
    Specifically, `RENDER_PROFILE_REGISTRY["base_20step"]` (`platodoom/channels.py:L350-L370`) locks: `steps=20`, `sampler="res_multistep"`, `scheduler="simple"`, `quantization="int8_convrot"`, `shift_video=12.0`, `shift_audio=3.0`, `use_realism_lora=False`, `realism_lora_strength=0.0`, `backing_notebook="notebooks/MiniMax_H3_Episode_Engine.ipynb"`.
- **Per-Clip Fields (`episode["clips"][i]`):**
  - `voice_mode`: one of `("voice_swap", "precision_override", "legacy_timbre", "native")` (`VALID_CLIP_VOICE_MODES`, `channels.py:L204`).
  - `dialogue_mode`: `"dialogue_allowed"` | `"non_verbal_only"`.
  - `voice_swap`: `None` unless `voice_mode == "voice_swap"`, otherwise (`channels.py:L3760-L3772`):
    ```json
    {
      "voice_id": "dev_homo",
      "master_ref_gcs_path": "refs/voices/dev_homo/master_ref.wav",
      "character_ref": "refs/people/tiniman_ortho.jpeg",
      "subject_slot": 1,
      "speaker_tag": "S1",
      "language": "English",
      "ref_text": "...",
      "pitch_shift_semitones": null,
      "rvc_model_gcs_path": null
    }
    ```
  - `room_acoustics_preset`: `"auto" | "subtle_room" | "hallway" | "outdoor" | "dry"` (`VALID_ROOM_ACOUSTICS_PRESETS`, `channels.py:L205`).
  - `room_acoustics_resolved`: resolved DSP contract from `ROOM_ACOUSTICS_PRESET_SPECS` (`channels.py:L206-L241`):
    - `subtle_room`: `wet_mix=0.10`, `highpass_hz=100`, `hf_rolloff_hz=8500`, `decay_sec=0.35`
    - `hallway`: `wet_mix=0.15`, `highpass_hz=110`, `hf_rolloff_hz=7500`, `decay_sec=0.85`
    - `outdoor`: `wet_mix=0.05`, `highpass_hz=90`, `hf_rolloff_hz=9500`, `decay_sec=0.18`
    - `dry`: `wet_mix=0.0`, `highpass_hz=80`, `hf_rolloff_hz=None`, `decay_sec=0.0`
  - `dialogue_track` (when `voice_mode == "precision_override"`):
    - `mode="voice_studio_locked"`, `target_frame_count`, `target_audio_tokens` (`207/405/603` standalone; `170/255/340/425/510` chained), `assembled_guide_32k_gcs_path`, `assembled_master_48k_gcs_path`, `assembled_guide_sample_count`, `assembled_master_sample_count`, `dialogue_track_hash` (64-hex SHA-256), `audio_vae_crop_input=False`, `ambient_bed_enabled=True`, `speech_spans` (`[{line_id, start_sec, end_sec, speaker_id, voice_id, character_ref, subject_slot, start_token, end_token}]`), `speech_token_spans` (`[[s_tok, e_tok], ...]`), `silent_spans` (`[{start_sec, end_sec, start_token, end_token}]`), `room_acoustics_preset`, `room_acoustics_resolved`.

### 2.3 Current Runtime Dataflow (Before Part 3)
1. **Launch (`platodoom/films_colab.py`):**
   - Direct Studio: `launch_episode_on_colab` (`L2324`) -> `stage_episode_colab_notebook` (`L1283`) -> `_align_manifest_for_target_profile` (`L1236`) -> `store.publish_episode_manifest` / `ensure_episode_dialogue_tracks_assembled` + `validate_episode_assets_on_gcs` -> `build_configured_episode_notebook_dict` (`L1010`) -> writes local `0o600` `.ipynb` + GCS backup + Drive launcher (`open_tab`) or Selenium upload (`autorun`).
   - Batch: `start_batch_colab_autorun` (`L5100+`) / `batch_orchestrator.py` (`L955`) -> `_queue_requires_turbo_preload` (`L4255`) -> `stage_batch_colab_notebook` (`L3521`) -> `build_configured_batch_notebook_dict` (`L3311`) -> Selenium supervisor drains `queue/episodes/`.
2. **Colab Boot & Preflight (All 3 Notebooks Cells 1–4):**
   - Cell 1 authenticates GCS via service account secret and probes `VRAM_GB` (`>= 21.0 GiB`).
   - Cell 2 clones `ComfyUI` (`--depth 1`, **no version check**) + `ttulttul/ComfyUI-Minimax-H3-Continuation`, runs `probe_minimax_quant_kernels` + `resolve_minimax_precision_and_vae` (`>= 70 GiB -> bf16`, `>= 35 GiB -> int8_convrot`, `21–34.9 GiB L4 -> w6a8`, fallback `fp8_scaled`).
   - Cell 3 downloads Qwen3-VL, Video VAE, Audio VAE, Diffusion model (+ Realism LoRA on Engine unless Base/all dialogue-locked; + Turbo LoRA on Turbo8; conditional LoRAs on Batch).
   - Cell 4 launches ComfyUI with `--cache-none` and polls `/object_info/<node>` for the 29 nodes in `REQUIRED_EPISODE_NODES`.
3. **Colab Clip Render & Muxing (Cell 5, plus Engine Cell 6):**
   - Stages visual refs via `stage_reference_image_for_comfy` (copies unpinned refs verbatim; center-crops pinned keyframes without resolution cap).
   - For `dialogue_track.mode == "voice_studio_locked"`: downloads hash-scoped `guide_32k.wav` + `master_48k.wav`, verifies exact RIFF sample counts, wires **soft** `MiniMaxH3AddGuide(audio=..., frame_idx=0|39)`, disables Realism LoRA, forces `scheduler="simple"`, renders, and **discards 100% of MiniMax-H3 audio** via `remux_standalone_clip_with_master_audio` (standalone) or `encode_master_wav_to_relay_flac` (chained) with zero room acoustics and zero ambient bed.
   - For non-dialogue-locked clips: ignores `voice_mode`, `voice_swap`, and `room_acoustics_preset`; executes MiniMax-H3 (with `scheduler="beta"` on Engine/Batch even for `base_20step`, and with Realism LoRA active even on talking `voice_swap` clips if `use_realism_lora=True`); exports raw MiniMax-H3 audio untouched.
   - Stitches episode via `stitch_episode_with_music_bed` (Engine Cell 6, Batch Cell 5) or `concat_draft_clips_uniform` (Turbo8 Cell 5), applies watermark, and calls `package_and_publish_web_delivery`.

---

## 3. Existing Modules & Functions to Reuse / Extend

### 3.1 Merged Read-Only Domain Contracts (Reference Parity Anchors)
- `platodoom/channels.py`:
  - `RENDER_PROFILE_REGISTRY["base_20step"]` (`L350-L370`), `DEFAULT_RENDER_PROFILE_ID` (`L299`), `resolve_render_profile` (`L7305-L7505`)
  - `VALID_CLIP_VOICE_MODES` (`L204`), `VALID_ROOM_ACOUSTICS_PRESETS` (`L205`), `ROOM_ACOUSTICS_PRESET_SPECS` (`L206-L241`), `resolve_room_acoustics_preset` (`L3375-L3396`), `resolve_clip_voice_mode` (`L3426-L3477`), `compute_dialogue_speech_spans` (`L3252-L3347`)
  - `ChannelGCSStore.validate_episode_assets_on_gcs` (`L13550-L13720`) — already verifies `voice_swap` `master_ref.wav` (+ optional `rvc_model_gcs_path`) locally at publish/stage time.
- `platodoom/dialogue_assembler.py`:
  - `align_sample_count_800(sample_count: int) -> int` (`L132-L144`)
  - `align_wav_32k_to_800_samples(input_wav_path, output_wav_path) -> Dict[str, Any]` (`L147-L315`) — pure-stdlib RIFF tail-padder (`crop_input=False`, 0 leading samples dropped); mirror this exact logic in notebook Cell 5 helpers for Colab self-containment.
- `platodoom/visual_styles.py`:
  - `REF_IMAGE_MAX_EDGE_PX = 1536`, `compute_capped_ref_dimensions(w, h, max_edge_px=1536)`, `validate_ref_image_max_edge_px(raw, default=1536)`.
- `platodoom/voice_studio.py`:
  - `build_structured_voice_paths(voice_id)` (`L478`), `resolve_voice_master_ref_gcs_path(voice_id_or_path)` (`L539`), `verify_voice_studio_reference_on_gcs(...)` (`L637`).

### 3.2 `platodoom/films_colab.py` (In-Scope Reusable Functions)
- `build_configured_episode_notebook_dict(*, channel_id, episode_id, gcs_bucket, gcs_project_id, aspect_ratio, render_profile, reroll_clip, repo_dir, env, ...)` (`L1010-L1180`) -> returns `(nb, resolved_profile, nb_name, template_path_str)`. Stamps `#@param` lines in-memory via `_stamp_param_line` (`L966-L977`).
- `_align_manifest_for_target_profile(manifest, target_profile)` (`L1236-L1292`) -> aligns `manifest["render_profile"]` and `r34l1sm` trigger state before publish.
- `stage_episode_colab_notebook(store, channel_id, *, episode_id, manifest, render_profile, reroll_clip, publish_first, sync_to_drive, ...)` (`L1283-L1555`) -> publishes/verifies GCS episode, auto-assembles locked dialogue tracks, calls `validate_episode_assets_on_gcs`, configures & caches notebook.
- `build_configured_batch_notebook_dict(*, queue_kind, gcs_bucket, gcs_project_id, worker_id, preload_turbo_lora, lease_ttl_sec, heartbeat_interval_sec, session_soft_limit_sec, nvme_min_free_gb, precision, ...)` (`L3311-L3457`).
- `stage_batch_colab_notebook(...)` (`L3521-L3685`), `_queue_requires_turbo_preload(queue_kind, queue_demand_info)` (`L4255-L4260`), `_queue_requires_realism_preload(queue_kind, queue_demand_info)` (`L4263-L4269`).

### 3.3 Shared Functions Across All 3 Episode Notebooks (Cell 1–6)
All 3 notebooks share a nearly identical set of Cell 2, Cell 4, and Cell 5 primitives (must be evolved in strict parity across Engine, Turbo8, and Batch):
- **Cell 1:** `HeadlessGCSColabClient` (`head_object`, `get_json`, `download_cached`, `download_to_path`, `download_many_parallel`, `upload_file`), `resolve_manifest_asset_gcs_path`, `discover_episode_on_gcs`, Engine's `resolve_episode_render_flags` (`Engine C1:L527-L566`).
- **Cell 2:** `probe_minimax_quant_kernels(comfy_dir)` (`L53-L125`), `resolve_minimax_precision_and_vae(requested_precision, vram_gb, kernel_probe)` (`L128-L223`).
- **Cell 3:** `download_hf_weight(repo_id, remote_name, rel_path, min_bytes)` (used both at boot and lazily inside graph builders).
- **Cell 4:** `REQUIRED_EPISODE_NODES` (29 official Choice A relay nodes) + ComfyUI server subprocess (`--cache-none`) + `/object_info/<node>` startup polling loop.
- **Cell 5:**
  - Relay & dialogue contracts: `format_clip_index_token`, `relay_checkpoint_paths`, `expected_relay_clip_counts`, `is_dialogue_track_locked`, `clip_dialogue_hash`, `resolve_clip_dialogue_spec`, `probe_wav_exact_samples`, `verify_dialogue_wav_pair`, `download_dialogue_wav_pair_hash_scoped`, `load_relay_meta`, `save_relay_meta`, `check_clip_dialogue_hash_match`, `record_clip_relay_meta`.
  - Audio & muxing helpers: `encode_master_wav_to_relay_flac`, `resample_relay_flac_to_48k`, `remux_standalone_clip_with_master_audio`, `resample_standalone_clip_audio_to_48k`, `should_reuse_standalone_clip_checkpoint`, `assemble_relay_chain_segment`, `resolve_relay_chain_execution_plan` (+ Turbo8 `concat_draft_clips_uniform`).
  - Asset staging: `stage_reference_image_for_comfy(src_path, dst_path, *, frame_role, target_width, target_height, ar_tolerance)` (`Engine C5:L1449-L1549`, `Turbo8 C5:L1684-L1784`, `Batch C5:L1464-L1564`), plus per-notebook asset stagers (`_stage_engine_clip_assets` `Engine C5:L3358`, `_stage_turbo8_clip_assets` `Turbo8 C5:L3480`, `_stage_batch_clip_assets` `Batch C5:L4117`).
  - ComfyUI graph builders:
    - Engine: `build_realism_production_graph` (`L1656-L1835`), `build_realism_relay_clip_graph` (`L1838-L2223`)
    - Turbo8: `build_turbo8_clip_graph` (`L1855-L2010`), `build_turbo8_relay_clip_graph` (`L2013-L2370`)
    - Batch: `build_episode_clip_graph` (`L1662-L1848`), `build_episode_relay_clip_graph` (`L1851-L2259`)
  - ComfyUI execution & polling: `submit_comfyui_clip` / `submit_comfyui_relay_pass` (Engine/Turbo8), `submit_comfyui_clip_fenced` / `submit_comfyui_relay_pass_fenced` (Batch), `_clear_comfy_execution_cache` (Batch `L3968-L3971`).
  - Final stitching: `stitch_episode_with_music_bed` (`Engine C6:L528-L1105`, `Batch C5:L3372-L3950`) and byte-identical `_apply_platodoom_watermark_standalone`.

---

## 4. Required Code Edits, Gaps & Upstream/Downstream Callers

### 4.1 Gap-by-Gap Map Across All 3 Episode Notebooks

#### Gap 1 — ComfyUI `>= v0.49.1` Version Floor, Proven Node Pack Installation & `<= 5 s` Pre-Download Preflight (`F-03`, `F-08`, `EC-12`, `§6.1`, `§7.1 #3`)
- **Affected Cells:** Cell 2, Cell 3, and Cell 4 of **all 3 episode notebooks** (`Engine`, `Turbo8`, `Batch`).
- **Root-Cause Gaps:**
  1. Cell 2 clones `ComfyUI` (`--depth 1`) and `ComfyUI-Minimax-H3-Continuation` ONLY — zero ComfyUI version floor verification (`>= v0.49.1`, needed to avoid `v0.48.0` Ref2VA reference-sheet freeze), and zero installation of:
     - `diodiogod/TTS-Audio-Suite` (Mel-Band RoFormer / BS-RoFormer vocal isolation + unified `Seed-VC v2` / `RVC v2` Voice Changer)
     - Proven ComfyUI audio reverb/EQ node pack (for Stage 3 In-Room Acoustic Glue)
     - Proven `T8mars/comfyui-minimax-h3-audio-T8` pack (if selected for Precision Override hard audio latent lock, alongside stock `VAEEncodeAudio` + `SetLatentNoiseMask` + `LTXVConcatAVLatent` + `AudioMerge`).
  2. **Pre-weight-download preflight ordering (`§6.1`, `EC-12`):** Currently, Cell 3 downloads ~30–60 GB of HF weights *before* Cell 4 checks `/object_info/<node>`. To satisfy `§6.1` ("Fail-fast preflight completes in `<= 5 s` **before** downloading model weights or starting clip renders"), Cell 2 (end of Cell 2 / start of Cell 3) MUST run a fast `<= 5 s` version + installed-node-pack gate (verifying ComfyUI `>= v0.49.1` via `comfyui_version.py` / git tag / pyproject and verifying required custom-node pack files/entrypoints exist) BEFORE Cell 3 downloads any HF weights, AND Cell 4 MUST verify live `/system_stats` ComfyUI version `>= v0.49.1` plus live `/object_info/<node>` presence of all stock + `TTS-Audio-Suite` + reverb/EQ + hard-audio-lock nodes before Cell 5 starts any render!
  3. **Existing Test Contract Constraint:** `tests/test_fs038_part2_colab_graphs.py:L507-L508`, `tests/test_fs042_part3_colab_relay_engine.py:L337-L338`, and `tests/test_fs043_part4_colab_audio_guided_rendering.py:L725-L726` assert `len(REQUIRED_EPISODE_NODES) == 29` matching `EXPECTED_29_OFFICIAL_NODES`. **Design recommendation:** Keep `REQUIRED_EPISODE_NODES` as the 29 core relay nodes and introduce separate additive constants in Cell 4 (e.g., `MIN_COMFYUI_VERSION = (0, 49, 1)`, `REQUIRED_VOICE_SWAP_NODES`, `REQUIRED_HARD_AUDIO_LOCK_NODES`) probed in the same Cell 4 preflight loop — preserving 100% compatibility with FS-038/FS-042/FS-043 core 29-node assertions while strictly enforcing every FS-046 node!

#### Gap 2 — L4 `<= 1536 px` Reference Image Resolution Cap (`F-07`, `§2.2 #2`, `EC-13`, `§6.1`)
- **Affected Functions:** `stage_reference_image_for_comfy` in Engine `C5:L1449-L1549`, Turbo8 `C5:L1684-L1784`, Batch `C5:L1464-L1564`, plus callers `_stage_engine_clip_assets` (`Engine C5:L3397`), `_stage_turbo8_clip_assets` (`Turbo8 C5:L3518`), `_stage_batch_clip_assets` (`Batch C5:L4154`), and `resolve_episode_render_flags` (`Engine C1:L555`).
- **Root-Cause Gaps:**
  1. Unpinned `reference` images (`role not in ("start_frame", "middle_frame", "end_frame")`) currently do raw `shutil.copy2` regardless of pixel dimensions (`4096×4096` passes straight into ComfyUI unresized).
  2. Pinned keyframes center-crop for aspect ratio but never downscale if longest edge `> 1536 px`.
  3. None of the 3 notebooks reads `episode.get("ref_image_max_edge_px", 1536)` (must validate `1..1536`, default `1536`, fail fast if invalid/exceeds `1536`).
- **Exact Backward-Compatible Behavior (`test_fs038_part2_colab_graphs.py:L768-L860`):**
  - Add optional keyword `max_edge_px: int = 1536` to `stage_reference_image_for_comfy`.
  - For unpinned `reference` images: inspect dimensions (EXIF-aware); if `max(src_w, src_h) <= max_edge_px` (e.g. FS-038's `1170×1511` fixture), copy verbatim (`shutil.copy2`, `cropped=False`, `resized=False`, `reason="unpinned_reference"`, preserving exact SHA-256!). If `max(src_w, src_h) > max_edge_px` (e.g. `4096×4096` -> `1536×1536`, `3000×2000` -> `1536×1024`), EXIF-transpose and LANCZOS downscale strictly preserving aspect ratio (never upscaling, `resized=True`).
  - For pinned keyframes: EXIF-transpose -> aspect-ratio center-crop if `rel_diff > ar_tolerance` -> if post-crop `max(w, h) > max_edge_px`, LANCZOS downscale to `<= max_edge_px` preserving aspect ratio.

#### Gap 3 — 20-Step Stock Base Parity (`base_20step`) & Talking-Clip Realism LoRA Guard (`F-05`, `§3.2`, `§5.3`, `EC-07`)
- **Affected Locations:**
  - `Engine C1:L527-L566` (`resolve_episode_render_flags`), `Engine C3:L117-L141`, `Engine C5:L1656-L2110` (`build_realism_production_graph`, `build_realism_relay_clip_graph`), `Engine C5:L3314-L3326`.
  - `Batch C5:L1662-L2145` (`build_episode_clip_graph`, `build_episode_relay_clip_graph`), `Batch C5:L4041-L4071`.
- **Root-Cause Gaps:**
  1. **Scheduler bug on `base_20step`:** Engine `C5:L1809` & `L2099` and Batch `C5:L1777` & `L1993` hardcode `scheduler = "simple" if eff_dlg_audio is not None else "beta"`. When rendering `base_20step` (`RENDER_PROFILE_REGISTRY["base_20step"]["scheduler"] == "simple"`, `steps == 20`, `sampler == "res_multistep"`, `shift_video == 12.0`, `shift_audio == 3.0`, `use_realism_lora == False`, `quantization == "int8_convrot"`), non-dialogue-locked and Voice-Swap clips erroneously run with `"beta"` instead of `"simple"`!
     - Fix: pass `scheduler: str | None = None` from `RENDER_FLAGS` / `episode_doc["render_profile"]["scheduler"]` (defaulting to `"simple"` for `base_20step` and talking/precision-override clips, `"beta"` only when legacy `realism_30step`/`base_30step` explicitly specifies `"beta"`).
  2. **Talking-clip Realism LoRA bypass (`§3.2`):** Engine `C3:L118-L136`, Engine `C5:L1737`/`L1939`, and Batch `C5:L1738`/`L1947` currently bypass Realism LoRA ONLY when `eff_dlg_audio is not None` (`precision_override`). They MUST ALSO strictly disable Realism LoRA (`node "17"` absent, `MiniMaxH3SigmaShift` active, `r34l1sm` stripped from prompt) whenever `voice_mode == "voice_swap"` OR `dialogue_mode == "dialogue_allowed"`, AND Engine Cell 3 must skip Realism LoRA boot download whenever all clips are talking/voice-swap/dialogue-locked!
  3. **Quantization / `int8_convrot` awareness (`§5.3 #2`):** `base_20step` specifies `quantization="int8_convrot"`. In Cell 2 `resolve_minimax_precision_and_vae`: A100-40GB already resolves `auto -> int8_convrot`, whereas L4-24GB resolves `auto -> w6a8` (or explicit `PRECISION="int8_convrot"` uses `int8_convrot` if `int8_convrot_ok`). Planner must account for L4-24GB VRAM budget when choosing `PRECISION="auto"` vs `"int8_convrot"` (avoiding L4 OOM if `int8_convrot` + VAEs exceeds 24 GB while honoring `int8_convrot` wherever supported).

#### Gap 4 — Primary Default Voice Pipeline: Zero-Ref Native MiniMax-H3 Acting -> 4-Stage Proven ComfyUI Post-Render Voice Swap & In-Room Acoustics (`F-01..F-06`, `§3.2`, `§3.3`, `§3.4`, `EC-03`, `EC-04`, `EC-06`, `EC-07`, `EC-14`, `EC-15`, `EC-16`, `§6.1`, `§7.1 #3`)
- **Affected Locations:** Cell 5 of **all 3 episode notebooks** (`Engine`, `Turbo8`, `Batch`) + `Engine C6:L583-L588` / `Batch C5:L3427-L3432` (`stitch_episode_with_music_bed`).
- **Root-Cause Gaps (Completely Missing Today):**
  1. **Clip Voice-Mode & Voice-Swap Spec Resolution + EC-06 Preflight:**
     - Add notebook helpers mirroring Part 1's contract: `resolve_clip_voice_mode_nb(clip)`, `resolve_clip_voice_swap_spec(clip)`, `resolve_room_acoustics_nb(clip)`.
     - For `voice_mode == "voice_swap"`:
       - Verify `voice_swap["master_ref_gcs_path"]` (and optional `rvc_model_gcs_path` from `voice_swap` or `refs/voices/<voice_id>/voice_meta.json`) exists & is non-empty on GCS via `head_object`, failing fast with `MISSING_VOICE_STUDIO_REFERENCE` (`EC-06`) before rendering (never falling back to unswapped MiniMax-H3 voice!).
       - Stage `master_ref.wav` (and optional `rvc_model_gcs_path`) hash-/generation-scoped into `comfy_input/`, hydrate `ref_text` & `pitch_shift_semitones` from `voice_swap` / `voice_meta.json` (`EC-16`).
       - Enforce **zero `ref_audios`**, **zero soft `MiniMaxH3AddGuide(audio=...)`**, and **zero Realism LoRA** on MiniMax-H3 graph (`§3.2`).
     - For `voice_mode == "native"` (no dialogue or no swapped voice, `EC-03`): bypass Voice Swap completely (`0 s` added latency, `0` extra GPU memory).
  2. **4-Stage Proven ComfyUI Post-Render Voice-Swap Graph (`§3.3`, zero custom DSP):**
     - Runs as a dedicated sequential ComfyUI graph submitted after MiniMax-H3 completes the clip:
       - **Stage 1:** `LoadAudio` (MiniMax-H3 rendered clip lossless audio) -> `TTS-Audio-Suite` vocal separation (`Mel-Band RoFormer` / `BS-RoFormer` FP16) -> emits **(a) Isolated Vocal Stem** + **(b) Untouched Residual Scene/Foley Stem**.
       - **EC-04 Empty-Vocal-Stem Gate:** Measure isolated vocal stem RMS/energy (via deterministic check on saved isolated vocal stem before or alongside Stage 2); fail fast with `VOICE_SWAP_EMPTY_VOCAL_STEM` if MiniMax-H3 produced near-silent/inaudible speech on that seed rather than exporting silence or unswapped voice.
       - **Stage 2:** `TTS-Audio-Suite` Unified Voice Changer running **`Seed-VC v2`** (zero-shot from staged `master_ref.wav` + optional `ref_text`) OR **`RVC v2`** (when `rvc_model_gcs_path` is bound), applying optional `pitch_shift_semitones` (`EC-16`).
       - **Stage 3:** Proven ComfyUI audio reverb + high-pass/HF-roll-off EQ node(s) parameterized by `room_acoustics_resolved` (`subtle_room` / `hallway` / `outdoor` / `dry`; ~5–15% wet mix, 80–110 Hz high-pass, distance HF roll-off).
       - **Stage 4:** Stock ComfyUI `AudioMerge` mixing Acoustically Seated Converted Vocal Stem + 100% Untouched Residual Scene Stem -> `SaveAudioAdvanced` (FLAC lossless) -> verify true peak `<= -1.0 dBFS` (fail fast `AUDIO_CLIPPING_BREACH`) and exact A/V duration parity `|audio_dur - video_dur| <= 0.10 s` (`AUDIO_VIDEO_PARITY_BREACH`) -> lossless video-copy mux onto clip MP4 (standalone) or exact-sample FLAC checkpoint (chained relay).
  3. **FS-042 Chained Relay (`39f`/`51m`) Integration (`§3.4 #1`, `EC-14`):**
     - In a relay chain, MiniMax-H3's per-clip pass already outputs the visible-window lossless FLAC (`SaveAudioAdvanced`, `32 kHz`, exact `T_aud * 800` samples) separately from `tail_video.latent` / `tail_audio.latent`.
     - For `voice_mode == "voice_swap"` clips inside a chain: feed ONLY that visible-window FLAC into the 4-stage ComfyUI Voice-Swap graph (leaving `tail_video.latent` & `tail_audio.latent` batons untouched for the next continuation pass), verify exact expected sample count (`0.000 ms` drift) + peak `<= -1.0 dBFS`, and persist as the clip's relay `audio` FLAC checkpoint.
     - Extend `relay_meta.json` per-clip metadata with a `voice_swap_hash` (SHA-256 over `voice_mode`, `voice_id`, `master_ref_gcs_path`, master GCS generation, `rvc_model_gcs_path`, `pitch_shift_semitones`, `room_acoustics_resolved`) so editing a character's voice or room preset deterministically invalidates cached standalone/relay checkpoints without silent stale reuse!
  4. **VRAM Offload & `<= 4.5 GB` Peak Swap VRAM Budget (`§3.3`, `§6.1`) — CRITICAL TEST INTERACTION:**
     - On Colab L4 (24 GB), MiniMax-H3 weights (`w6a8` / `int8_convrot` + Qwen3-VL + VAEs) hold ~18–21 GB in VRAM. Voice Swap (`TTS-Audio-Suite` Mel-Band RoFormer + `Seed-VC v2`) must execute sequentially after MiniMax-H3 offloads cleanly so peak swap VRAM stays `<= 4.5 GB` and total L4 VRAM never OOMs.
     - **Important Constraint:** `tests/test_fs042_part3_colab_relay_engine.py:L344-L354` currently scans Cells 4 & 5 for forbidden tokens `"/free"`, `"free_memory"`, `"unload_models"` (added in FS-042 to prevent wasteful `/free` between consecutive MiniMax-H3 relay passes). Planner must decide explicitly whether ComfyUI's automatic VRAM eviction suffices or whether a targeted post-MiniMax-H3/pre-Voice-Swap offload hook is required (and if so, evolve `test_fs042_part3_colab_relay_engine.py:L345-L347` cleanly to distinguish between MiniMax-H3 relay passes vs. cross-model Voice-Swap stage handoff!).
  5. **Episode Stitching Music Ducking (`Engine C6:L583-L588`, `Batch C5:L3427-L3432`):**
     - Currently `has_dialogue_locked_clips` triggers speech-aware `10–14 dB` music ducking ONLY when `dialogue_track.mode == "voice_studio_locked"`. Should also recognize `voice_mode == "voice_swap"` clips (or `dialogue_mode == "dialogue_allowed"`) so talking Voice-Swap episodes duck channel music beds cleanly instead of burying speech.

#### Gap 5 — Secondary Opt-In Mode: Precision Override Hard Audio Latent Lock + Room Acoustics & Ambient Bed (`F-03`, `F-08`, `§4`, `EC-09`, `EC-10`, `§7.1 #3`)
- **Affected Locations:** Cell 5 of **all 3 episode notebooks**:
  - Graph builders: `Engine C5:L1795-L1808, L2057-L2084`; `Turbo8 C5:L1976-L1989, L2208-L2236`; `Batch C5:L1815-L1828, L2097-L2121`.
  - Preflight & post-render audio mux: `resolve_clip_dialogue_spec`, `verify_dialogue_wav_pair`, `remux_standalone_clip_with_master_audio`, `encode_master_wav_to_relay_flac`, and the post-render standalone/relay execution loops.
- **Root-Cause Gaps:**
  1. **Replaces Weak Soft `MiniMaxH3AddGuide(audio=...)` With Proven Hard Audio Latent Lock:**
     - Currently all 3 notebooks wire soft `MiniMaxH3AddGuide(audio=..., audio_vae=["4", 0], frame_idx=0|39)`.
     - FS-046 §4 #2 & §7.1 #3 mandate **proven ComfyUI hard audio latent locking** (`audio_denoise_mask = 0` during `speech_spans`/`speech_token_spans`, `audio_denoise_mask = 1` during `silent_spans` so MiniMax-H3 generates native footsteps/room tone outside speech) via stock ComfyUI `VAEEncodeAudio` + `(H=2, W=T_40)` mask + `SetLatentNoiseMask` + `LTXVConcatAVLatent` **OR** proven `T8mars/comfyui-minimax-h3-audio-T8` (`MiniMaxH3AudioSpansT8` + `MiniMaxH3SpanMasterT8`) — with **zero soft-guide-only fallback**!
     - Note for chained continuations (`chain_interior` / `chain_terminal`): the locked audio mask operates strictly over the extension window `[ov_a_tok, ov_a_tok + target_audio_tokens)` (`ov_a_tok = 65` for `39f` overlap) while preserving `MiniMaxH3LatentTailGuide` on `[0, 65)` and 65-token `tail_audio.latent` baton export!
  2. **Exact 800-Sample 32 kHz Alignment & `crop_input = False` (`F-08`, `EC-10`):**
     - Mirror `align_wav_32k_to_800_samples` in Cell 5 so any unaligned 32 kHz Precision Override input WAV is deterministically tail-padded to `% 800 == 0` samples with zero leading-sample crop (`crop_input = False`) prior to `VAEEncodeAudio` / `MiniMaxH3AudioSpansT8`, eliminating ComfyUI's upstream `12.5 ms` leading-sample drop.
  3. **In-Room Acoustic Glue + Continuous Ambient Room-Tone Bed (`§4 #3`, `EC-09`):**
     - Currently, Precision Override blindly overwrites MiniMax-H3's entire audio with dry `master_48k.wav` (leaving studio-dry speech over digital vacuum silence).
     - Must route locked dry speech through the exact same **Stage 3 Proven ComfyUI In-Room Acoustic Glue** (`room_acoustics_resolved`) AND merge via stock `AudioMerge` with a continuous low-level ambient room-tone bed (extracted from MiniMax-H3's unmasked `audio_denoise_mask = 1` silent spans when present, or a subtle matching ambient bed) — preserving `ambient_bed_enabled` and `<= -1.0 dBFS` true peak + `<= 0.10 s` A/V parity!

#### Gap 6 — Cross-Channel Batch Session Isolation (`§3.4 #2`, `EC-15`)
- **Affected Location:** `notebooks/MiniMax_H3_Episode_Batch.ipynb` Cell 5 (`L3974-L4814`).
- **Root-Cause Gaps:**
  - Must reset per episode (zero cross-episode leakage): `ref_image_max_edge_px`, `scheduler`, `voice_mode`, `voice_swap` (`voice_id`, `master_ref.wav`, `rvc_model_gcs_path`, `pitch_shift_semitones`), `room_acoustics_preset`/`room_acoustics_resolved`, Precision Override `speech_spans`/`speech_token_spans`, LoRAs, and delete all staged voice/RVC/temp WAV files from `comfy_input/` and `job_work_dir/` in `finally`.
  - Default fallback profile on `Batch C5:L4042` when manifest & job omit `profile_id` should align cleanly with `DEFAULT_RENDER_PROFILE_ID` (`"turbo_8step"`) when neither specifies a profile (while strictly honoring explicit `realism_30step`, `base_20step`, `base_30step`, `turbo_8step`).

### 4.2 Required Edits & Callers in `platodoom/films_colab.py`

| Location in `platodoom/films_colab.py` | Current Behavior | Required Part 3 Edit | Upstream Callers / Downstream Consumers |
| :--- | :--- | :--- | :--- |
| Module docstring (`L13-L16`) | Lists only `realism_30step` and `turbo_8step` | Document `base_20step` and `base_30step` -> `MiniMax_H3_Episode_Engine.ipynb` alongside `turbo_8step` (default) -> `MiniMax_H3_Prompt_Lab_Turbo8.ipynb`. | Documentation / maintainers |
| `build_configured_episode_notebook_dict` (`L1010-L1180`) | Stamps `GCS_BUCKET`, `GCS_PROJECT_ID`, `CHANNEL_ID`, `EPISODE_ID`, `USE_REALISM_LORA`, `REROLL_CLIP`, `PRODUCTION_STEPS`, `STEPS`, `REALISM_LORA_STRENGTH`, `DRAFT_RESOLUTION`, `ASPECT_RATIO`. Does **not** stamp `SCHEDULER` (or optional `RENDER_PROFILE_ID` / `REF_IMAGE_MAX_EDGE_PX`) and does not document `base_20step` `simple` scheduler parity. | Keep `base_20step` routing to `MiniMax_H3_Episode_Engine.ipynb` (`USE_REALISM_LORA=False`, `PRODUCTION_STEPS=20`, `REALISM_LORA_STRENGTH=0`) and `turbo_8step` routing to `MiniMax_H3_Prompt_Lab_Turbo8.ipynb` (`STEPS=8`); optionally stamp `SCHEDULER` (if exposed as `@param` in Engine) and verify `resolved_profile` carries `scheduler="simple"` & `quantization="int8_convrot"` cleanly without breaking `PRECISION="auto"` on L4. | Called by `stage_episode_colab_notebook` (`L1442`), `tests/test_fs038_part2_colab_graphs.py:L425`, `tests/test_fs042_part3_colab_relay_engine.py:L367`, `tests/test_batch_architecture_and_ui.py` |
| `_align_manifest_for_target_profile` (`L1236-L1292`) | **BUG:** Only checks `clip_locked = is_dialogue_track_locked(clip.get("dialogue_track"))`. For `voice_mode == "voice_swap"` or `dialogue_mode == "dialogue_allowed"` clips under `realism_30step`, it **injects `r34l1sm`** into `clip["prompt"]`, causing `validate_episode_manifest` to fail with `FORBIDDEN_PROFILE_COMBO`! | Treat talking clips (`clip_voice_mode in ("voice_swap", "precision_override") or clip.get("dialogue_mode") == "dialogue_allowed"`) as `clip_use_realism = False` (strip `r34l1sm`, keep `voice_references = []` for `voice_swap`/`precision_override`, never inject `r34l1sm`, zero regex surgery on `<d>...</d>`). | Called by `stage_episode_colab_notebook` (`L1360`) whenever launching a draft manifest from Studio (`platodoom/films.py`) |
| `stage_episode_colab_notebook` (`L1283-L1555`) | When loading an existing GCS episode, auto-assembles locked dialogue tracks and calls `store.validate_episode_assets_on_gcs(loaded_ep)` (which already enforces EC-06 `MISSING_VOICE_STUDIO_REFERENCE`). | Verify EC-06 + `base_20step`/`turbo_8step` staging paths work cleanly for both `manifest` and `episode_id` launches (never silently switching operator's chosen render profile, `EC-07`). | Called by `launch_episode_on_colab` (`L2362`), which is invoked by Studio HTTP API endpoints in `platodoom/films.py` |
| `_queue_requires_turbo_preload` (`L4255-L4260`) & `stage_batch_colab_notebook` (`L3521-L3685`) | `_queue_requires_turbo_preload` checks `"turbo_8step" in profiles` (missing `"draft_turbo_8step"` alias from `batch_queue.py:L927`); `build_configured_batch_notebook_dict` stamps 9 `@param` fields. | Include `"draft_turbo_8step"` in `_queue_requires_turbo_preload("episodes", ...)` for parity with `platodoom/batch_queue.py:L927`; ensure `base_20step` jobs do NOT trigger Realism LoRA preload (`_queue_requires_realism_preload` already returns `False`). | Called by `_run_single_queue_supervisor` (`L4526`), `start_batch_colab_autorun` (`L5178`), `platodoom/batch_orchestrator.py:L954-L955` |

---

## 5. Existing Notebook Test Contracts to Preserve or Cleanly Evolve

| Test File | Key Existing Assertions Touching Part 3 | Required Part 3 Coordination |
| :--- | :--- | :--- |
| `tests/test_fs038_part2_colab_graphs.py` | Cell 2 `"Pillow"` + `"ContextWindows=OFF (native single-pass <= 362f)"` + no `"or 0.0"`; Cell 4 `len(REQUIRED_EPISODE_NODES) == 29`; Cell 5 `stage_reference_image_for_comfy` with `1170×1511` (`<= 1536`) verbatim copy for unpinned ref + `768×1344` `within_tolerance`; `build_configured_episode_notebook_dict` for `realism_30step`, `base_20step`, `turbo_8step`. | **100% preservable without regression** if: (a) `REQUIRED_EPISODE_NODES` stays the 29 core relay nodes and new FS-046 audio nodes live in companion constants probed alongside it in Cell 4, and (b) `stage_reference_image_for_comfy` copies `<= 1536 px` unpinned refs verbatim while downscaling `> 1536 px`. |
| `tests/test_fs042_part3_colab_relay_engine.py` | Exact cell counts `(7, 6, 6)`; zero `*custom_nodes*` files in repo; `len(REQUIRED_EPISODE_NODES) == 29`; `--cache-none`; zero `amix`; zero `"/free"`, `"free_memory"`, `"unload_models"` in Cells 4 & 5; Choice A 4-role relay graphs & 10/30-clip assembly. | Preserve cell counts `(7, 6, 6)`, zero in-repo `custom_nodes`, `--cache-none`, zero `amix`, and 29-node `REQUIRED_EPISODE_NODES`. **Note:** If sequential MiniMax-H3 -> Voice-Swap VRAM offload on L4 uses an explicit ComfyUI offload call, `L345-L347` must be narrowly updated so zero `/free` between MiniMax-H3 relay passes remains enforced while allowing Voice-Swap stage handoff. |
| `tests/test_fs042_part4_scalable_episode_assembly.py` | Exact cell counts `(7, 6, 6)` across episode notebooks; scalable FFmpeg filter-script assembly. | Preserve exact cell counts `(7, 6, 6)` and filter-script stitchers. |
| `tests/test_fs043_part4_colab_audio_guided_rendering.py` | 5-notebook byte-identical `_apply_platodoom_watermark_standalone`; zero `amix` / `resampler=soxr`; `alimiter=...:level=false`; Engine C3 `all_clips_dialogue_locked` & `DIALOGUE_LOCK_REALISM_LORA_BYPASSED`; **T3 (`L957-L1097`) asserts soft `MiniMaxH3AddGuide(audio=...)`**; T5/T6 test pure `remux_standalone_clip_with_master_audio` + `stitch_episode_with_music_bed`. | Keep watermarker byte-identical, keep pure muxing helpers (`remux_standalone_clip_with_master_audio`) clean (apply ComfyUI Stage 3 reverb + ambient bed before muxing), and **cleanly evolve T3** to assert FS-046's upgraded proven hard audio latent lock (`audio_denoise_mask = 0` / `T8mars`) superseding FS-043's soft audio guide. |
| `tests/test_batch_architecture_and_ui.py` | Stamps `MiniMax_H3_Episode_Batch.ipynb` via `build_configured_batch_notebook_dict` / `stage_batch_colab_notebook` and validates metadata + 9 required `@param` fields. | Preserve all 9 batch `@param` fields and staging return keys. |

---

## 6. Key Technical Questions for Downstream Researcher & Architecture Planner

1. **Exact Upstream Node Class Names & Pinned Commits (`F-03`, `EC-12`):** Confirm exact ComfyUI class names, input parameter schemas, and pinned git revisions for:
   - `diodiogod/TTS-Audio-Suite` (Mel-Band RoFormer vocal isolation node + Unified Voice Changer node supporting both `Seed-VC v2` zero-shot and `RVC v2` `.pth` + pitch shift)
   - Proven ComfyUI Stage 3 reverb + high-pass/HF-roll-off EQ node(s) (zero custom DSP)
   - Stock ComfyUI `AudioMerge` input schema & true-peak headroom behavior
   - Proven hard audio latent lock node(s): stock ComfyUI `VAEEncodeAudio` + `SetLatentNoiseMask` + `LTXVConcatAVLatent` (and exact tensor mask shape `(1, 2, T_40)` / `audio_denoise_mask`) vs. `T8mars/comfyui-minimax-h3-audio-T8` (`MiniMaxH3AudioSpansT8` + `MiniMaxH3SpanMasterT8`), including chained continuation `[ov_a_tok=65, ...]` compatibility.
2. **Colab L4 (24 GB) VRAM Handoff Between MiniMax-H3 & Voice Swap (`§3.3`, `§6.1`):** Verify empirically whether ComfyUI `--cache-none` automatic VRAM eviction keeps peak Voice-Swap VRAM `<= 4.5 GB` without OOM after MiniMax-H3, or whether explicit model offload is needed (and coordinate with `test_fs042_part3_colab_relay_engine.py:L345-L347`).
3. **`base_20step` Precision on L4 (24 GB) vs. A100 (40 GB) (`§5.3 #2`):** Verify whether `minimax_h3_ref2va_pruned_int8_convrot.safetensors` fits inside L4 24 GB VRAM alongside Qwen3-VL NVFP4 + VAEs, or whether `PRECISION="auto"` (`w6a8` on L4, `int8_convrot` on A100-40GB) vs. explicit `int8_convrot` should be used on L4.
