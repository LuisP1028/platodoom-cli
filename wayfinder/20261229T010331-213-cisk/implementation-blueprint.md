# Implementation Blueprint (Auto-Bridged Stage 2 for FS-047 Part 3 Run `20261229T010331-213-cisk`)

## FS-047 PART 3 OF 3 Governance, Authentic Seed-VC v2.0 Speech Mode & Truthful Telemetry Contracts (MANDATORY)
- **Core Invariants (`LANGUAGE.md` & `RULE[user_global]`):** Strictly adopt `LANGUAGE.md` taxonomy (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`). ZERO custom handrolled audio DSP filters or DiT sampler forks; ZERO mislabeling v1.0 models as `seed_vc_v2`; ZERO hardcoded singing-mode `f0_condition=True` on spoken dialogue; ZERO pip dependency downgrades that break Colab PyTorch/ComfyUI/transformers; preserve exact cell counts (`Engine=7, Turbo8=6, Batch=6`), `"outputs": []`, valid AST, zero secrets, and 5-notebook byte-identical `_apply_platodoom_watermark_standalone`.
- **STRICT PART 3 SCOPE ONLY (`notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `notebooks/MiniMax_H3_Episode_Engine.ipynb`, `notebooks/MiniMax_H3_Episode_Batch.ipynb`, `platodoom/films_colab.py` & Part 3 pytest suites):**
  - **IN SCOPE (ERR-01, ERR-02, ERR-04 [Stage 3 reverb], ERR-06 [preflight & truthful telemetry], R-01..R-03, R-06, FM-01, FM-06):**
    1. **Replace Mislabeled `billwuhao/ComfyUI_Seed-VC` (v1.0) With Authentic `Plachtaa/seed-vc` v2.0 Speech Mode (All 3 Episode Notebooks — ERR-01, ERR-02, R-01..R-03, FM-01):**
       - Remove `billwuhao/ComfyUI_Seed-VC` cloning, `SeedVCRun` node wiring, v1.0 checkpoint downloads (`DiT_seed_v2_uvit_whisper_*`), and every hardcoded `"f0_condition": True` from ALL 3 episode notebooks.
       - Install official upstream `Plachtaa/seed-vc` (`https://github.com/Plachtaa/seed-vc.git`) cleanly in Cell 2 alongside minimal non-destructive runtime dependencies (`hydra-core`, `omegaconf`, `munch`, `librosa`, `soundfile`, `einops` — NEVER pinning old `torch==2.4.0` or `transformers==4.46.3` from Seed-VC's raw `requirements.txt`!), plus idempotent PyTorch >= 2.6 `weights_only=False` / `soundfile` compatibility patching where required.
       - Download/verify authentic Seed-VC v2.0 checkpoints (`Plachta/Seed-VC`: `v2/cfm_small.pth`, `v2/ar_base.pth`; `Plachta/ASTRAL-quantization`: `bsq32/bsq32_light.pth`, `bsq2048/bsq2048_light.pth`; `funasr/campplus`: `campplus_cn_common.bin`; plus vocoder/content models required by `configs/v2/vc_wrapper.yaml`).
       - Execute Voice Swap deterministically across ALL 3 notebooks: (Stage 1) ComfyUI `VocalRemovalNode` (Mel-Band RoFormer FP16) -> isolated vocal + 100% untouched residual Foley + EC-04 `assert_vocal_stem_audible` gate -> (Stage 2) for zero-shot voices, run authentic `Plachtaa/seed-vc` v2.0 (`configs/v2/vc_wrapper.yaml`, `f0_condition=False`, `convert_style=True`, `length_adjust=1.0`, `diffusion_steps=30`, `intelligibility_cfg_rate=0.7`, `similarity_cfg_rate=0.7` — immediately unloading & freeing CUDA cache afterward so peak swap VRAM stays `<= 4.5 GB`), OR for trained `RVC v2` voices, run `LoadRVCModelNode -> RVCEngineNode -> UnifiedVoiceChangerNode` -> (Stage 3) ComfyUI `WASAudioReverb` (honoring Part 1's non-hallucinated `room_acoustics_resolved` preset with `tail=0.0`) -> (Stage 4) stock ComfyUI `AudioMerge(add)` onto the 100% untouched residual Foley + `AudioAdjustVolume(-1 dB)` + headroom limiter (`<= -1.0 dBFS`) & A/V parity check (`|audio_dur - video_dur| <= 0.10 s`).
       - Handle optional per-voice `pitch_shift_semitones` cleanly without enabling singing-mode `f0_condition=True`, and guarantee exact duration parity between Stage 1 isolated vocal and Stage 2 converted vocal before Stage 3–4 ComfyUI remix.
       - Preserve opt-in `Precision Override` (hard audio latent lock + Stage 3 reverb + ambient bed), FS-042 `39f`/`51m` chained continuations (`0.000 ms` drift), and FS-045 warm cross-channel batch isolation completely intact.
    2. **Fail-Fast Seed-VC v2.0 Preflight & Truthful Engine/Checkpoint Telemetry (All 3 Notebooks + `platodoom/films_colab.py` — ERR-01, ERR-06, FM-06):**
       - Cell 2 preflight (`verify_comfyui_and_node_packs_preflight`) verifies `Plachtaa/seed-vc` (`configs/v2/vc_wrapper.yaml` and `modules/v2/vc_wrapper.py`) on disk in `<= 5 s` before weight downloads; Cell 4 server preflight verifies required ComfyUI nodes (`VocalRemovalNode`, `UnifiedVoiceChangerNode`, `RVCEngineNode`, `LoadRVCModelNode`, `WASAudioReverb`, `AudioMerge`, `AudioAdjustVolume`) without requiring removed `SeedVCRun`.
       - Persist truthful Stage 2 provenance in `relay_meta.json` and structured logs: `voice_swap_engine` (`'seed_vc_v2_official'` vs. `'rvc_v2'`), `voice_swap_checkpoints` (`['v2/cfm_small.pth', 'v2/ar_base.pth']` or RVC `.pth`), `f0_condition: False`, `convert_style: True`, `room_acoustics_preset`, `voice_ref_duration_sec`, and `voice_ref_cleanup_applied` — failing fast if authentic v2.0 checkpoints are absent rather than falling back to v1.0.
  - **STRICTLY OUT OF SCOPE FOR PART 3 (DO NOT TOUCH):** Do NOT edit `platodoom/films.py`, `platodoom/visual_styles.py`, `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/dialogue_assembler.py`, `platodoom/voice_studio.py`, `platodoom/batch_queue.py`, `notebooks/Voice_Studio_*.ipynb`, `notebooks/Qwen_Image_*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`, `notebooks/MiniMax_H3_Character_Swap*.ipynb`, `platodoom/afk/`, `platodoom/rsi/`, `web/`, `server/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/scan-plan-implement-fs003..046*.mts`, `.sandcastle/scan-plan-implement-fs047-part{1,2}.mts`, or stock `.sandcastle/*.md`.
- **Single-Implementer Ownership (Zero Merge Collisions):** `architecture-implementer` is the sole Stage 3 implementer owning all 3 episode notebooks, `platodoom/films_colab.py`, and Part 3 pytest suites.
- **Runtime Verification Hygiene:** Write and execute `tests/test_fs047_part3_colab_seed_vc_v2_and_telemetry.py` verifying across ALL 3 notebooks (`MiniMax_H3_Prompt_Lab_Turbo8.ipynb`, `MiniMax_H3_Episode_Engine.ipynb`, `MiniMax_H3_Episode_Batch.ipynb`) via valid JSON/AST parsing + executed helper/graph functions: (1) zero references to `billwuhao/ComfyUI_Seed-VC`, `DiT_seed_v2_uvit_whisper_`, `SeedVCRun`, or hardcoded `f0_condition=True` exist in any of the 3 notebooks; (2) authentic `Plachtaa/seed-vc` v2.0 repo, `configs/v2/vc_wrapper.yaml`, `v2/cfm_small.pth`, `v2/ar_base.pth`, `bsq32/bsq32_light.pth`, `bsq2048/bsq2048_light.pth`, `campplus_cn_common.bin`, `f0_condition=False`, and `convert_style=True` are wired cleanly with fail-fast preflight; (3) Stage 1 (`VocalRemovalNode`) -> Stage 2 (Seed-VC v2.0 OR trained RVC v2) -> Stage 3 (`WASAudioReverb`) -> Stage 4 (`AudioMerge` + `AudioAdjustVolume`) executes cleanly with mocked ComfyUI + Seed-VC v2 runner, exact VRAM offload/unload, A/V parity & headroom checks, and truthful `relay_meta.json` provenance fields; (4) exact cell counts `(Engine=7, Turbo8=6, Batch=6)`, `"outputs": []`, valid Python AST, zero secrets, and 5-notebook watermark parity remain intact — plus update `tests/test_fs046_part3_colab_voice_swap_and_hard_lock.py` (evolving legacy `SeedVCRun` assertions to authentic Seed-VC v2.0) and keep `tests/test_fs042_part3_colab_relay_engine.py` and `tests/test_fs043_part4_colab_audio_guided_rendering.py` 100% green.

## Authoritative Reference Artifacts (Inspect On Demand via Progressive Disclosure)
- Seed Specification: `functional_specification_047.md`
- Primary-Source Research: `docs/voice_cloning_and_minimax_h3_research.md`
- Refined Specification & Codebase Map: `wayfinder/20261229T010331-213-cisk/refined-specification.md`, `wayfinder/20261229T010331-213-cisk/codebase-map.md`
- Architecture & Execution DAG: `wayfinder/20261229T010331-213-cisk/architecture-and-dag.md`

## Architecture & Execution DAG (`architecture-and-dag.md`)
# System Architecture, Module Contracts & Execution DAG — FS-047 Part 3 of 3

**Document:** `wayfinder/20261229T010331-213-cisk/architecture-and-dag.md`  
**Run ID:** `20261229T010331-213-cisk`  
**Branch:** `agent/architecture-planner-20261229T010331-213-cisk`  
**Authoritative Vocabulary:** Aligned with `LANGUAGE.md` (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`, `{GCS Single Source of Truth}`, `{Direct Studio Notebook}`, `{FIFO Batch Notebook}`, `{Web Delivery Packaging}`) and `RULE[user_global]`.  
**Specification Coverage (FS-047 Part 3 of 3):** `ERR-01`, `ERR-02`, `ERR-04` (Stage 3 reverb & notebook room-acoustics parity), `ERR-06` (fail-fast preflight & truthful provenance telemetry), `R-01..R-03`, `R-06`, `FM-01`, `FM-06`.

---

## 1. Scope Lock & File Ownership Boundaries

Single-owner Stage 3 (`architecture-implementer`) operates strictly within the 6 in-scope files below. Zero other repository files may be modified, and zero `*custom_nodes*` files may exist anywhere inside the git repository.

| # | In-Scope Target File | Role in FS-047 Part 3 | Exact Invariant |
|---|---|---|---|
| 1 | `notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb` | `{Direct Studio Notebook}` (8-step Turbo default) | **6 cells**, `"outputs": []`, valid AST, zero secrets, byte-identical watermarker in C5 |
| 2 | `notebooks/MiniMax_H3_Episode_Engine.ipynb` | `{Direct Studio Notebook}` (20-step Stock Base / 30-step Realism) | **7 cells**, `"outputs": []`, valid AST, zero secrets, byte-identical watermarker in C6 |
| 3 | `notebooks/MiniMax_H3_Episode_Batch.ipynb` | `{FIFO Batch Notebook}` (warm FIFO drainer) | **6 cells**, `"outputs": []`, valid AST, zero secrets, byte-identical watermarker in C1 |
| 4 | `platodoom/films_colab.py` | Local notebook stager, legacy v1.0 template guard, staging preflight & truthful summary | Zero breaking changes to existing `@param` stamping or return keys |
| 5 | `tests/test_fs046_part3_colab_voice_swap_and_hard_lock.py` | Evolve legacy `ComfyUI_Seed-VC` / `SeedVCRun` / `REQUIRED_VOICE_SWAP_NODES == 8` assertions onto authentic `Plachtaa/seed-vc` v2.0 | Preserve 100% of non-conflicting FS-046 Part 3 invariants (V1..V6) |
| 6 | `tests/test_fs047_part3_colab_seed_vc_v2_and_telemetry.py` | New dedicated FS-047 Part 3 verification suite | Covers every v2.0, `f0_condition=False`, `convert_style=True`, acoustics, telemetry & preflight contract |

**Strictly Out-of-Scope (DO NOT TOUCH):** `platodoom/films.py` (Part 2 merged at `af1b2f3`), `platodoom/channels.py`, `platodoom/episode_compiler.py`, `platodoom/visual_styles.py`, `platodoom/voice_studio.py` (Part 1 merged at `813706c`), `platodoom/dialogue_assembler.py`, `platodoom/batch_queue.py`, `notebooks/Voice_Studio_*.ipynb`, `notebooks/Qwen_Image_*.ipynb`, `notebooks/serve_sandcastle_vllm.ipynb`, `notebooks/MiniMax_H3_Character_Swap.ipynb`, `notebooks/MiniMax_H3_Character_Swap_Batch.ipynb`, `platodoom/afk/`, `platodoom/rsi/`, `web/`, `server/`, `/Users/diesel/desktop/mycastle`, `.sandcastle/*`.

---

## 2. First-Principles Physical Model & Primary-Source Upstream Contracts

Every architectural decision below was directly verified against live upstream `https://github.com/Plachtaa/seed-vc` (`main`) source files (`configs/v2/vc_wrapper.yaml`, `modules/v2/vc_wrapper.py`, `modules/v2/ar.py`, `modules/v2/cfm.py`, `modules/v2/length_regulator.py`, `modules/astral_quantization/default_model.py`, `modules/bigvgan/bigvgan.py`, `modules/commons.py`, `hf_utils.py`, `inference_v2.py`, `requirements.txt`) and `platodoom/channels.py`, `platodoom/voice_studio.py`, and `platodoom/films_colab.py`.

### 2.1 Why Subprocess-Isolated Upstream `Plachtaa/seed-vc` v2.0 Replaces `billwuhao/ComfyUI_Seed-VC`
1. **Model Authenticity (ERR-01, R-01, R-02):** `diodiogod/TTS-Audio-Suite` has no Colab CUDA Seed-VC backend, and `billwuhao/ComfyUI_Seed-VC` loads only **Seed-VC v1.0** checkpoints (`DiT_seed_v2_uvit_whisper_*`, `rmvpe.pt`, 44 kHz BigVGAN) while emitting misleading `"seed_vc_v2"` telemetry. Official `Plachtaa/seed-vc` v2.0 (`configs/v2/vc_wrapper.yaml` -> `modules.v2.vc_wrapper.VoiceConversionWrapper`) uses ASTRAL-Quantization (`bsq32/bsq32_light.pth`, `bsq2048/bsq2048_light.pth`), `facebook/hubert-large-ll60k` (truncated to layer 18), CAM++ (`funasr/campplus`), `v2/cfm_small.pth` (67M DiT), `v2/ar_base.pth` (90M AR style/prosody transformer), and `nvidia/bigvgan_v2_22khz_80band_256x`.
2. **True Speech Mode With Zero Singing Pitch Lock (ERR-02, R-03):** In `configs/v2/vc_wrapper.yaml`, both `cfm_length_regulator.f0_condition` and `ar_length_regulator.f0_condition` are strictly `false`. With `convert_style=True`, the 90M AR model (`v2/ar_base.pth`) converts speaking accent, cadence, and prosody from BSQ-32 tokens into target-styled BSQ-2048 tokens before CFM (`v2/cfm_small.pth`) generates 22.05 kHz speech mels — eliminating the generic MiniMax-H3 actor pitch lock that destroyed distinctive voices like `trump`.
3. **Hard L4 24 GB VRAM Budget (`<= 4.5 GB` peak, `0.00 MB` residual leak):**
   - MiniMax-H3 occupies ~18–21 GB during rendering and is evicted via the sole `POST /free` helper (`offload_minimax_vram_for_voice_swap`) before Voice Swap.
   - Executing official `Plachtaa/seed-vc` v2.0 in a **short-lived isolated Python subprocess** bounds Stage 2 peak CUDA allocation to **~2.5–3.5 GB** (`hubert-large` 18-layer ~0.5 GB + `bsq32`/`bsq2048` ~0.3 GB + `cfm_small` ~0.35 GB + `ar_base` ~0.4 GB + `campplus` ~0.05 GB + `bigvgan_22k` ~0.5 GB + activations ~0.8–1.2 GB), guarantees **0.00 MB** persistent CUDA allocation in the notebook kernel on exit, avoids `sys.path` collisions with ComfyUI's `modules`/`utils` packages, and reports real `torch.cuda.max_memory_allocated()` telemetry.
4. **AR Duration Variance & Stereo Alignment Physics Under `convert_style=True`:**
   - Directly verified in `modules/v2/vc_wrapper.py:595-601` and `modules/v2/ar.py:382-422`: `self.ar.generate(...)` stops autoregressively at `<eos>`, so `chunk_ar_out.size(-1)` can vary slightly from `source_content_indices.size(-1)` (e.g., ±3–15% prosodic cadence shift), whereas FS-046 §6.1 enforces `|audio_dur - video_dur| <= 0.10 s` and chained clips require `0.000 ms` exact sample parity.
   - Furthermore, Seed-VC v2.0 outputs `22050 Hz` **mono** float32 audio, whereas `WASAudioReverb` keeps mono inputs mono (collapsing stereo `width`) and `AudioMerge(add)` trims/pads `audio2` (residual Foley) to `audio1`'s sample length.
   - **Deterministic Solution (`align_converted_vocal_to_source_stem`):** Immediately after Stage 2 emits 22.05 kHz mono WAV, probe `src_dur` (Stage 1 isolated vocal FLAC) and `conv_dur`:
     - Fail fast with `SEED_VC_V2_DURATION_DIVERGENCE` if `conv_dur <= 0` or `conv_dur / src_dur` falls outside `[0.60, 1.67]` (AR collapse or runaway hallucination — never silently export distorted garbage).
     - Otherwise, when `abs(conv_dur - src_dur) > 0.005 s`, apply stock FFmpeg pitch-preserving `atempo={conv_dur / src_dur:.6f}` (strictly within single-stage `[0.5, 2.0]` WSOLA bounds) + `aresample=32000,aformat=channel_layouts=stereo,apad,atrim=end_sample={target_samples}` (ZERO `resampler=soxr`, ZERO `amix`, ZERO custom DSP) so the converted vocal enters Stage 3 (`WASAudioReverb`) as exact-length 32 kHz stereo matching Stage 1's untouched residual Foley sample-for-sample.
5. **Optional Per-Voice `pitch_shift_semitones` Without `f0_condition=True`:**
   - When `pitch_shift_semitones` is configured (`!= 0.0`, validated in `[-12.0, +12.0]`), Stage 2 applies stock `librosa.effects.pitch_shift(y=audio, sr=out_sr, n_steps=float(pitch_shift_semitones))` inside the isolated subprocess (using `librosa`, already imported by `modules/v2/vc_wrapper.py:2`), preserving exact sample length without ever enabling singing-mode pitch lock.
6. **Verified Upstream Bugs in `Plachtaa/seed-vc` Patched Idempotently (`patch_seed_vc_v2_compat`):**
   - **DO NOT run `pip install -r /content/seed-vc/requirements.txt`!** Upstream pins `torch==2.4.0`, `torchaudio==2.4.0`, `torchvision==0.19.0`, `transformers==4.46.3`, `numpy==1.26.4`, `gradio==5.23.0`, `FreeSimpleGUI`, `sounddevice`, `funasr`, `modelscope`, which destroys Colab's CUDA PyTorch / `comfy-kitchen` / `transformers` stack. Instead, pin active Colab `(torch, torchaudio, torchvision, transformers, numpy)` in `_constraints_path` and install ONLY the verified minimal v2 runtime packages: `("hydra-core", "omegaconf", "munch", "einops", "librosa", "soundfile", "scipy", "pyyaml", "tqdm")`.
   - **`modules/v2/vc_wrapper.py` (5 exact runtime fixes):**
     1. `L5`: guard `from pydub import AudioSegment` with `try / except Exception: AudioSegment = None` (Python 3.13 removed stdlib `audioop`; `pydub` is unneeded when `stream_output=False`).
     2. `L271, L278, L289, L298, L305`: add `weights_only=False` to all 5 `torch.load(..., map_location="cpu")` calls (PyTorch >= 2.6 default `weights_only=True` breaks `.pth` loading).
     3. `L601`: fix `ylens=torch.LongTensor([chunkar_out_mel_len]).to(device)` -> `ylens=chunkar_out_mel_len` (upstream passes a 1-element CUDA tensor inside a Python list to `torch.LongTensor(...)`).
     4. `L618 & L654`: fix `self.vocoder(vc_mel).squeeze()[None]` -> `self.vocoder(vc_mel.float()).squeeze()[None]` (prevents CUDA FP16 HalfTensor vs FP32 BigVGAN crash under `convert_style=True`).
     5. `L624-625 & L661-662`: add `elif not stream_output and full_audio is not None: yield None, (self.sr, full_audio)` so `stream_output=False` returns lossless `(22050, float32_ndarray)` instead of exiting with zero yields (`StopIteration`) and avoids `pydub` MP3 re-encoding.
   - **`modules/bigvgan/bigvgan.py` (`L421-481`):** default `proxies: Optional[Dict] = None` and `resume_download: bool = False`; strip `proxies=proxies,` / `resume_download=resume_download,` from `hf_hub_download(...)` (`huggingface_hub >= 1.0` removed those kwargs); add `weights_only=False` to `torch.load(model_file, map_location=map_location)`.
   - **`modules/commons.py` (`L220`) & `modules/astral_quantization/default_model.py` (`L33`):** add `weights_only=False` to `torch.load(..., map_location="cpu")` / `map_location='cpu'`.
   - **`hf_utils.py`:** resolve pre-downloaded local checkpoints from `os.environ.get("SEED_VC_V2_WEIGHTS_DIR")` (`<weights_dir>/<repo_slug>/<model_filename>` or `<weights_dir>/<model_filename>`) BEFORE falling back to `hf_hub_download(..., token=os.environ.get("HF_TOKEN") or None)`, eliminating surprise runtime network pulls and hardcoded `./checkpoints`.

---

## 3. End-to-End System Architecture & Dataflow

```
[Local Studio / platodoom/films_colab.py]
  │  1. build_configured_episode_notebook_dict / build_configured_batch_notebook_dict
  │     - Stamps GCS/episode/batch @param fields; asserts zero hardcoded secrets
  │     - Fails fast (LEGACY_SEED_VC_V1_DETECTED) if tracked episode template contains v1.0 artifacts
  │  2. stage_episode_colab_notebook
  │     - Validates GCS assets (MISSING_VOICE_STUDIO_REFERENCE) + voice_swap non-empty dialogue
  │       (VOICE_SWAP_EMPTY_DIALOGUE when neither prompt nor situation has spoken input)
  │     - Computes summarize_episode_voice_swap_staging(manifest):
  │         voice_modes_summary, stage2_voice_swap_backends (seed_vc_v2_official vs rvc_v2),
  │         room_acoustics_summary (situation-based fallback, NEVER compiled prompt),
  │         voice_ref_advisories, perceptual_verification_required, perceptual_verification_status
  ▼
[{GCS Single Source of Truth}: episode.json + refs/voices/<voice_id>/{master_ref.wav, voice_meta.json, *.pth}]
  │
  ▼  CELL 2 (All 3 Episode Notebooks — Turbo8, Engine, Batch)
  │   - Clone ComfyUI (>= v0.49.1), Continuation, TTS-Audio-Suite, was-node-suite-comfyui
  │   - Clone official Plachtaa/seed-vc -> /content/seed-vc (OUTSIDE ComfyUI/custom_nodes/)
  │   - patch_seed_vc_v2_compat("/content/seed-vc") (idempotent PyTorch>=2.6 / hf_hub>=1.0 / no-pydub / fp32 vocoder)
  │   - Pin active Colab {torch, torchaudio, torchvision, transformers, numpy} in _constraints_path
  │   - Install minimal v2 deps (hydra-core, omegaconf, munch, einops, librosa, soundfile, scipy, pyyaml, tqdm)
  │   - verify_comfyui_and_node_packs_preflight(COMFY_DIR) [<= 5 s fail-fast BEFORE Cell 3 HF downloads]
  │       * Verifies ComfyUI >= 0.49.1 + 5 ComfyUI packs + /content/seed-vc authentic v2.0 YAML (f0_condition: false)
  │
  ▼  CELL 3 (HF Weight Downloads)
  │   - Re-asserts verify_comfyui_and_node_packs_preflight(COMFY_DIR) strictly BEFORE hf_hub_download
  │
  ▼  CELL 4 (ComfyUI Launch --cache-none & Live Preflight)
  │   - verify_comfyui_server_preflight(COMFY_URL, seed_vc_v2_dir=SEED_VC_V2_DIR, verify_seed_vc_v2=True) [<= 5 s]
  │       * 29 REQUIRED_EPISODE_NODES + 7 REQUIRED_VOICE_SWAP_NODES (no SeedVCRun!) + 3 REQUIRED_HARD_AUDIO_LOCK_NODES
  │       * verify_seed_vc_v2_runtime_preflight(SEED_VC_V2_DIR): authentic v2.0 repo, YAML f0_condition=False, minimal imports
  │
  ▼  CELL 5 (Per-Clip Prep -> Render -> Post-Render Voice Swap -> Checkpoint & Truthful Telemetry)
  │   1. Per-Clip Prep:
  │      - resolve_room_acoustics_nb(clip): uses Part 1 room_acoustics_resolved; fallback scans ONLY
  │        situation/scene_description (NEVER compiled prompt) with Part 1 expanded _OUTDOOR_SCENE_ACOUSTICS_RE
  │      - resolve_clip_voice_swap_spec -> verify_and_stage_voice_swap_assets:
  │          * head_object(master_ref.wav) -> fail fast MISSING_VOICE_STUDIO_REFERENCE
  │          * Hydrates voice_meta.json + probes master_ref duration -> voice_ref_duration_sec,
  │            voice_ref_cleanup_applied, voice_ref_origin, voice_ref_advisories (Part 1 exact codes)
  │          * compute_voice_swap_spec_hash includes v2 backend salt ("seed_vc_v2_official_speech_ar_cfm" / "rvc_v2",
  │            f0_condition=False, convert_style) -> auto-invalidates stale broken v1.0 checkpoints!
  │   2. MiniMax-H3 Native Zero-Audio-Ref Acting Render (0 ref_audios, 0 Realism LoRA on talking clips)
  │   3. execute_post_render_voice_swap_clip(...):
  │      [3a] Extract lossless 32 kHz stereo FLAC from rendered MP4 (or copy relay FLAC) -> ComfyUI/input/
  │      [3b] offload_minimax_vram_for_voice_swap(COMFY_URL) -> POST /free (sole permitted /free site!)
  │      [3c] STAGE 1 (ComfyUI): build_voice_swap_stage1_separation_graph -> VocalRemovalNode (MelBandRoformer_fp16)
  │           -> isolated vocal FLAC + 100% untouched residual Foley FLAC
  │      [3d] EC-04 Energy Gate: assert_vocal_stem_audible(vocal_fp) -> fail fast VOICE_SWAP_EMPTY_VOCAL_STEM
  │      [3e] STAGE 2 BRANCH:
  │           ├─ Zero-Shot Default (rvc_model_filename is None):
  │           │    i.   ensure_seed_vc_v2_weights_downloaded(comfy_dir) -> 17 verified v2.0 files (~2.60 GB) under
  │           │         {comfy_dir}/models/TTS/Seed-VC-v2/ (fail fast SEED_VC_V2_WEIGHT_MISSING on missing/empty)
  │           │    ii.  run_seed_vc_v2_conversion(...) in isolated subprocess:
  │           │         official Plachtaa/seed-vc v2.0 (f0_condition=False, convert_style=True, length_adjust=1.0,
  │           │         diffusion_steps=30, intelligebility_cfg_rate=0.7, similarity_cfg_rate=0.7, stream_output=False)
  │           │         + optional librosa.effects.pitch_shift if pitch_shift_semitones != 0
  │           │         -> lossless 22.05 kHz mono float32 WAV + peak_vram_gb telemetry (0 MB kernel leak!)
  │           │    iii. align_converted_vocal_to_source_stem(conv_wav, vocal_fp) -> exact-length 32 kHz stereo FLAC
  │           │         (fail fast SEED_VC_V2_DURATION_DIVERGENCE outside [0.60, 1.67]; stock FFmpeg atempo + apad/atrim)
  │           │    iv.  STAGE 3–4 (ComfyUI): build_voice_swap_stage3_to_4_graph -> WASAudioReverb(tail=0.0)
  │           │         -> AudioMerge(add, converted+reverb, untouched residual Foley) -> AudioAdjustVolume(-1) -> FLAC
  │           └─ Trained RVC v2 (rvc_model_filename set):
  │                i.   STAGE 2–4 (ComfyUI): build_voice_swap_stage2_to_4_graph (RVC-only: LoadRVCModelNode ->
  │                     RVCEngineNode -> UnifiedVoiceChangerNode -> WASAudioReverb -> AudioMerge -> AudioAdjustVolume)
  │      [3f] Host FFmpeg limiter (alimiter=limit=0.851138:level=false) + exact sample trim/pad
  │           + verify_output_audio_quality_and_parity (TP <= -1.0 dBFS, |a - v| <= 0.10 s)
  │   4. Checkpoint Upload & Truthful Provenance Persistence:
  │      - record_clip_relay_meta(..., voice_swap_telemetry=vs_res, precision_override_telemetry=po_res)
  │        -> persists truthful engine, backend_repo, checkpoints, f0_condition=False, convert_style,
  │           room_acoustics_preset/resolved/reverb_inputs, voice_ref_duration_sec, voice_ref_cleanup_applied,
  │           voice_ref_advisories, runtime metrics, and perceptual_verification_status="pending_live_operator_audit"
  │           to relay/relay_meta.json (or draft_relay/relay_meta.json)
```

---

## 4. Discrete Modules & Exact Function Responsibilities

### Module A: Notebook Cell 0 & Cell 2 — Official `Plachtaa/seed-vc` v2.0 Setup, Compatibility Patcher & Pre-Download Preflight
**Targets:** `Turbo8` (C0, C2), `Engine` (C0, C2), `Batch` (C0, C2) — Cell 2 remains identical across all 3 notebooks except the `#@title` line.

#### A.1 Constants (Cell 2)
- `SEED_VC_V2_REPO = "https://github.com/Plachtaa/seed-vc.git"`
- `SEED_VC_V2_DIR = "/content/seed-vc"` (strictly outside `{COMFY_DIR}/custom_nodes/`)
- `SEED_VC_V2_MINIMAL_PIP_PACKAGES = ("hydra-core", "omegaconf", "munch", "einops", "librosa", "soundfile", "scipy", "pyyaml", "tqdm")`
- Remove `SEED_VC_NODE_REPO` and `SEED_VC_NODE_DIR` completely.

#### A.2 `verify_seed_vc_v2_repo_on_disk(seed_vc_v2_dir: str = SEED_VC_V2_DIR) -> dict`
- **Responsibility:** Fast (`< 50 ms`) structural verification that `seed_vc_v2_dir` is an authentic `Plachtaa/seed-vc` v2.0 checkout configured for speech mode (`f0_condition: false`).
- **Inputs:** `seed_vc_v2_dir: str`.
- **Checks (fail-fast):**
  1. Required files exist: `configs/v2/vc_wrapper.yaml`, `modules/v2/vc_wrapper.py`, `modules/bigvgan/bigvgan.py`, `modules/astral_quantization/default_model.py`. Missing -> raise `RuntimeError("SEED_VC_V2_MISSING_REPO: ...")`.
  2. Parse `configs/v2/vc_wrapper.yaml` (via `yaml.safe_load`, with deterministic regex fallback if `yaml` not yet installed before pip):
     - Assert `cfm_length_regulator.f0_condition is False` AND `ar_length_regulator.f0_condition is False`. Otherwise -> raise `RuntimeError("SEED_VC_V2_INVALID_CONFIG: ...")`.
  3. Inspect `modules/v2/vc_wrapper.py`:
     - Assert authentic v2 checkpoint/repo markers exist: `v2/cfm_small.pth`, `v2/ar_base.pth`, `Plachta/ASTRAL-quantization`, `funasr/campplus`. Missing -> raise `RuntimeError("SEED_VC_V2_INVALID_REPO: ...")`.
- **Output:** `{"ok": True, "dir": abs_dir, "repo": SEED_VC_V2_REPO, "config_path": ..., "config_f0_condition": False, "authentic_v2": True}`.

#### A.3 `verify_comfyui_and_node_packs_preflight(comfy_dir: str = COMFY_DIR, *, min_version: tuple[int, int, int] = MIN_COMFYUI_VERSION, seed_vc_v2_dir: str | None = None) -> dict`
- **Responsibility:** `<= 5 s` pre-download gate executed at the end of Cell 2 and re-asserted at the top of Cell 3 strictly before `hf_hub_download`.
- **Default `seed_vc_v2_dir` resolution:** When `seed_vc_v2_dir is None`, resolves to `os.path.join(os.path.dirname(os.path.abspath(comfy_dir)), "seed-vc")` (which equals `"/content/seed-vc"` when `comfy_dir == "/content/ComfyUI"` and cleanly resolves to `<tmp>/seed-vc` in isolated tests!).
- **Checks (fail-fast):**
  1. ComfyUI version `>= (0, 49, 1)` -> `COMFYUI_VERSION_TOO_OLD`.
  2. 5 ComfyUI files/packs (`comfy_extras/nodes_minimax_h3.py`, `comfy_extras/nodes_audio.py`, `custom_nodes/ComfyUI-Minimax-H3-Continuation/continuation_nodes.py`, `custom_nodes/TTS-Audio-Suite/nodes/audio/vocal_removal_node.py`, `custom_nodes/was-node-suite-comfyui`) -> `COMFYUI_MISSING_NODE_PACK`.
  3. Calls `verify_seed_vc_v2_repo_on_disk(eff_seed_dir)` -> appends `"seed-vc-v2"` to `verified_packs` (total 6 verified packs).
- **Output:** `{"comfyui_version": raw_ver, "semver": semver, "verified_packs": verified_packs, "seed_vc_v2": seed_info, "elapsed_sec": elapsed_sec}`.

#### A.4 `patch_seed_vc_v2_compat(seed_vc_dir: str = SEED_VC_V2_DIR) -> dict`
- **Responsibility:** Idempotently patches official `Plachtaa/seed-vc` v2.0 for Colab Python 3.12/3.13, PyTorch >= 2.6, and `huggingface_hub >= 1.0` without mutating model math or sampler logic.
- **Exact Idempotent Patches:**
  1. `modules/v2/vc_wrapper.py`:
     - Replace bare `from pydub import AudioSegment` with `try:\n    from pydub import AudioSegment\nexcept Exception:\n    AudioSegment = None`.
     - Regex-patch `torch.load(<arg>, map_location="cpu")` (only when `weights_only` absent) -> `torch.load(<arg>, map_location="cpu", weights_only=False)` across all 5 `load_checkpoints` call sites.
     - Replace `ylens=torch.LongTensor([chunkar_out_mel_len]).to(device)` -> `ylens=chunkar_out_mel_len`.
     - Replace `vc_wave = self.vocoder(vc_mel).squeeze()[None]` -> `vc_wave = self.vocoder(vc_mel.float()).squeeze()[None]`.
     - At both `if stream_output and mp3_bytes is not None:\n    yield mp3_bytes, full_audio` sites (respecting exact indentation), append `elif not stream_output and full_audio is not None:\n    yield None, (self.sr, full_audio)` if not already present.
  2. `modules/bigvgan/bigvgan.py`:
     - Default `proxies: Optional[Dict] = None,` and `resume_download: bool = False,`.
     - Strip `proxies=proxies,` and `resume_download=resume_download,` lines inside `hf_hub_download(...)`.
     - Patch `torch.load(model_file, map_location=map_location)` -> `torch.load(model_file, map_location=map_location, weights_only=False)`.
  3. `modules/commons.py` & `modules/astral_quantization/default_model.py`:
     - Patch `torch.load(<arg>, map_location="cpu")` / `map_location='cpu'` (when `weights_only` absent) -> add `, weights_only=False`.
  4. `hf_utils.py`:
     - Idempotently wrap `load_custom_model_from_hf(repo_id, model_filename="pytorch_model.bin", config_filename=None)` (guarded by marker `# PLATODOOM_SEED_VC_V2_LOCAL_WEIGHTS_PATCH`) to check `os.environ.get("SEED_VC_V2_WEIGHTS_DIR")`:
       - Candidate local paths: `<weights_dir>/<repo_id.replace("/", "__")>/<model_filename>` and `<weights_dir>/<model_filename>`.
       - If present and `> 0` bytes, return the verified local path immediately (zero network call).
       - Otherwise call `hf_hub_download(repo_id=repo_id, filename=model_filename, cache_dir=cache_dir, token=os.environ.get("HF_TOKEN") or None)`.
- **Output:** `{"patched": list[str], "seed_vc_dir": abs_root, "already_patched": bool(not patched)}`.

#### A.5 Non-Destructive Pip Constraints in Cell 2
- Pin all 5 active Colab runtime packages in `_constraints_path`: `("torch", "torchaudio", "torchvision", "transformers", "numpy")`.
- Clone ONLY ComfyUI packs (`CONTINUATION_NODE_REPO`, `TTS_AUDIO_SUITE_REPO`, `WAS_SUITE_REPO`) into `{COMFY_DIR}/custom_nodes/` and official `SEED_VC_V2_REPO` into `SEED_VC_V2_DIR` (`/content/seed-vc`), then run `patch_seed_vc_v2_compat(SEED_VC_V2_DIR)`.
- Install `requirements.txt` ONLY for `(TTS_AUDIO_SUITE_DIR, WAS_SUITE_DIR)` under `-c _constraints_path` — **NEVER** `SEED_VC_V2_DIR/requirements.txt`.
- Install `SEED_VC_V2_MINIMAL_PIP_PACKAGES` under `-c _constraints_path` with `check=True`.
- Preserve `"Pillow"` install, zero `"or 0.0"`, and exact `[precision-ready]` banner unchanged.

---

### Module B: Notebook Cell 4 — ComfyUI Server Preflight & Seed-VC v2.0 Runtime Gate
**Targets:** `Turbo8` (C4), `Engine` (C4), `Batch` (C4) — identical except `COMFY_LOG` and ready print title.

#### B.1 Constants (Cell 4)
- `REQUIRED_EPISODE_NODES`: **29 nodes (UNCHANGED)**.
- `REQUIRED_HARD_AUDIO_LOCK_NODES`: **3 nodes (UNCHANGED)**.
- `REQUIRED_VOICE_SWAP_NODES`: **7 nodes** (`VocalRemovalNode`, `UnifiedVoiceChangerNode`, `RVCEngineNode`, `LoadRVCModelNode`, `WASAudioReverb`, `AudioMerge`, `AudioAdjustVolume`). Zero v1.0 wrapper node!
- `SEED_VC_V2_DIR = "/content/seed-vc"` and `SEED_VC_V2_REQUIRED_MODULES = ("hydra", "omegaconf", "munch", "einops", "librosa", "soundfile", "scipy", "yaml")`.

#### B.2 `verify_seed_vc_v2_runtime_preflight(seed_vc_v2_dir: str = SEED_VC_V2_DIR, *, check_imports: bool = True) -> dict`
- **Responsibility:** Verifies on-disk authentic `Plachtaa/seed-vc` v2.0 repo (`configs/v2/vc_wrapper.yaml` with `f0_condition: false`, `modules/v2/vc_wrapper.py` with `v2/cfm_small.pth` and `v2/ar_base.pth`) AND (when `check_imports=True`) verifies all `SEED_VC_V2_REQUIRED_MODULES` are importable via `importlib.util.find_spec`.
- **Fail-Fast Codes:** `SEED_VC_V2_MISSING_REPO`, `SEED_VC_V2_INVALID_CONFIG`, `SEED_VC_V2_INVALID_REPO`, `SEED_VC_V2_MISSING_DEPENDENCY`.
- **Output:** `{"ok": True, "seed_vc_v2_dir": abs_dir, "config_f0_condition": False, "verified_modules": list[str]}`.

#### B.3 `verify_comfyui_server_preflight(comfy_url, *, min_version=MIN_COMFYUI_VERSION, required_core_nodes=REQUIRED_EPISODE_NODES, required_voice_swap_nodes=REQUIRED_VOICE_SWAP_NODES, required_hard_lock_nodes=REQUIRED_HARD_AUDIO_LOCK_NODES, seed_vc_v2_dir: str | None = None, verify_seed_vc_v2: bool = False, check_seed_vc_imports: bool = True, timeout_sec: float = 4.0, urlopen_fn=None) -> dict`
- **Responsibility:** Queries `/system_stats` (`>= 0.49.1`), queries `/object_info/<node>` for `29 core + 7 voice_swap + 3 hard_lock` nodes, and when `verify_seed_vc_v2=True` (enabled at live Cell 4 launch call site) runs `verify_seed_vc_v2_runtime_preflight(seed_vc_v2_dir or SEED_VC_V2_DIR, check_imports=check_seed_vc_imports)`.
- **Output:** Adds `"seed_vc_v2_verified": bool` and `"seed_vc_v2": dict | None` while preserving `"ok"`, `"comfyui_version"`, `"semver"`, `"verified_core": 29`, `"verified_voice_swap": 7`, `"verified_hard_lock": 3`, `"elapsed_sec"`.

---

### Module C: Notebook Cell 5 — Authentic Seed-VC v2.0 Weight Verification, Isolated Subprocess Runner, Stage 2->3 Alignment, Acoustics Parity & Truthful Telemetry
**Targets:** `Turbo8` (C5), `Engine` (C5), `Batch` (C5) — all 16 core Voice-Swap / Room-Acoustics / `record_clip_relay_meta` helper functions MUST remain 100% byte-identical across all 3 notebooks.

#### C.1 Stage 3 Room-Acoustics Parity (`_OUTDOOR_SCENE_ACOUSTICS_RE`, `resolve_room_acoustics_nb`)
- Sync `_OUTDOOR_SCENE_ACOUSTICS_RE` verbatim with `platodoom/channels.py:244-248`:
  `r"\b(?:street|alley|park|beach|forest|outdoor|outdoors|outside|rooftop|courtyard|plaza|field|meadow|flowers?|garden|yard|lawn|hill|mountain|valley|desert|trail|open\s+air|sky)\b"`.
- In `resolve_room_acoustics_nb(clip)`:
  - When `cl.get("room_acoustics_resolved")` is valid, preserve `display_label` alongside `requested_preset`, `resolved_preset`, `wet_mix`, `highpass_hz`, `hf_rolloff_hz`, `decay_sec`.
  - When `room_acoustics_resolved` is absent and `req == "auto"`, scan **ONLY** `(cl.get("situation"), cl.get("scene_description"), dt.get("scene_description"))` — **NEVER** `cl.get("prompt")`!

#### C.2 Voice-Swap Spec, Reference Hygiene Hydration & v2 Cache-Key Invalidation
- **`resolve_clip_voice_swap_spec(clip, *, clip_index=None) -> dict | None`:**
  - Preserve `voice_ref_advisories` (normalized list of dicts from `vs.get("voice_ref_advisories")`).
  - Support optional `convert_style` boolean (defaults to `SEED_VC_V2_DEFAULT_CONVERT_STYLE = True`).
  - Reject any explicit truthy `f0_condition` in `vs` with `SEED_VC_V2_SINGING_MODE_FORBIDDEN`.
- **`_evaluate_voice_ref_hygiene_nb(voice_meta, *, voice_id, rvc_model_gcs_path=None) -> list[dict]`:**
  - Mirrors Part 1 `platodoom/voice_studio.py:evaluate_voice_reference_hygiene` exact codes (`VOICE_REF_SHORT_DURATION` for `duration_sec < 6.0`, `VOICE_REF_NOT_CLEANED` for `cleanup_applied is False`, `VOICE_REF_SYNTHETIC_ORIGIN` for `origin in ("designed_voxcpm2", "designed_qwen3")`, severity `"info"` if RVC else `"warning"`). Non-blocking; never raises.
- **`compute_voice_swap_spec_hash(voice_swap_spec, *, master_generation="", master_size=0, rvc_generation="", rvc_size=0) -> str`:**
  - Adds `"stage2_backend_version": "rvc_v2" if rvc_path else "seed_vc_v2_official_speech_ar_cfm"`, `"f0_condition": False`, and `"convert_style": (None if rvc_path else bool(voice_swap_spec.get("convert_style", True)))`.
  - Deterministically invalidates every stale FS-046 v1.0 checkpoint in GCS.
- **`verify_and_stage_voice_swap_assets(...) -> dict`:**
  - Hydrates `ref_text`, `pitch_shift_semitones`, `rvc_model_gcs_path`, `duration_sec`, `cleanup_applied`, `origin` from `voice_meta.json`.
  - If `duration_sec` is absent from `voice_meta.json`, probes the downloaded `master_ref.wav` with `_probe_audio_metrics_ffmpeg` so `voice_ref_duration_sec` is always truthfully populated.
  - Computes/merges `voice_ref_advisories` (deduplicated by `code`) and logs non-blocking `[voice-ref-advisory]` lines if any are active.
  - Adds `"voice_ref_duration_sec"`, `"voice_ref_cleanup_applied"`, `"voice_ref_origin"`, `"voice_ref_advisories"`, `"convert_style"` to the returned `voice_swap_staged` dict.

#### C.3 Authentic Seed-VC v2.0 Weight Manifest & Verifier (`SEED_VC_V2_REQUIRED_WEIGHTS`, `ensure_seed_vc_v2_weights_downloaded`)
- **Tuple schema:** `(repo_id, remote_filename, local_subdir_under_models)` — **17 exact files (~2.60 GB)** stored cleanly under `{comfy_dir}/models/TTS/Seed-VC-v2/`:
  1. `("Plachta/Seed-VC", "v2/cfm_small.pth", "TTS/Seed-VC-v2/Plachta__Seed-VC")`
  2. `("Plachta/Seed-VC", "v2/ar_base.pth", "TTS/Seed-VC-v2/Plachta__Seed-VC")`
  3. `("Plachta/ASTRAL-quantization", "bsq32/bsq32_light.pth", "TTS/Seed-VC-v2/Plachta__ASTRAL-quantization")`
  4. `("Plachta/ASTRAL-quantization", "bsq2048/bsq2048_light.pth", "TTS/Seed-VC-v2/Plachta__ASTRAL-quantization")`
  5. `("funasr/campplus", "campplus_cn_common.bin", "TTS/Seed-VC-v2/funasr__campplus")`
  6. `("nvidia/bigvgan_v2_22khz_80band_256x", "bigvgan_generator.pt", "TTS/Seed-VC-v2/bigvgan_v2_22khz_80band_256x")`
  7. `("nvidia/bigvgan_v2_22khz_80band_256x", "config.json", "TTS/Seed-VC-v2/bigvgan_v2_22khz_80band_256x")`
  8. `("facebook/hubert-large-ll60k", "pytorch_model.bin", "TTS/Seed-VC-v2/hubert-large-ll60k")`
  9. `("facebook/hubert-large-ll60k", "config.json", "TTS/Seed-VC-v2/hubert-large-ll60k")`
  10. `("facebook/hubert-large-ll60k", "preprocessor_config.json", "TTS/Seed-VC-v2/hubert-large-ll60k")`
  11–17. `("openai/whisper-small", fn, "TTS/Seed-VC-v2/whisper-small-tokenizer")` for `fn` in `("tokenizer_config.json", "vocab.json", "merges.txt", "tokenizer.json", "normalizer.json", "special_tokens_map.json", "added_tokens.json")` (**NO `model.safetensors`!**).
- **`ensure_seed_vc_v2_weights_downloaded(comfy_dir: str, *, hf_token: str | None = None, download_fn=None) -> dict`:**
  - Destination path for every entry is `dst = Path(comfy_dir) / "models" / local_subdir / remote_filename`.
  - Passes `local_dir=str(Path(comfy_dir) / "models" / local_subdir)` (NEVER `dst.parent`!) so nested `v2/cfm_small.pth` and `bsq32/bsq32_light.pth` land at exact `dst` without double-nesting (`v2/v2/...`).
  - Retries bounded at 3 attempts; fails fast with `SEED_VC_V2_WEIGHT_MISSING` if any file is absent or `<= 0` bytes.
  - Returns `{"downloaded", "cached", "total": 17, "weights_root", "paths": {"cfm_checkpoint", "ar_checkpoint", "bsq32_checkpoint", "bsq2048_checkpoint", "campplus_checkpoint", "bigvgan_dir", "hubert_dir", "whisper_tokenizer_dir"}, "checkpoints": ["v2/cfm_small.pth", "v2/ar_base.pth"], "supporting_checkpoints": ["bsq32/bsq32_light.pth", "bsq2048/bsq2048_light.pth", "campplus_cn_common.bin"]}`.

#### C.4 Isolated Official Seed-VC v2.0 Subprocess Runner (`run_seed_vc_v2_conversion`)
- **Signature:**
  ```python
  def run_seed_vc_v2_conversion(
      *,
      source_vocal_path: str | Path,
      target_ref_path: str | Path,
      output_wav_path: str | Path,
      weights_info: dict,
      seed_vc_v2_dir: str = SEED_VC_V2_DIR,
      work_dir: str | Path,
      diffusion_steps: int = SEED_VC_V2_DEFAULT_STEPS,
      length_adjust: float = SEED_VC_V2_DEFAULT_LENGTH_ADJUST,
      intelligibility_cfg_rate: float = SEED_VC_V2_DEFAULT_INTELLIGIBILITY_CFG,
      similarity_cfg_rate: float = SEED_VC_V2_DEFAULT_SIMILARITY_CFG,
      convert_style: bool = SEED_VC_V2_DEFAULT_CONVERT_STYLE,
      top_p: float = SEED_VC_V2_DEFAULT_TOP_P,
      temperature: float = SEED_VC_V2_DEFAULT_TEMPERATURE,
      repetition_penalty: float = SEED_VC_V2_DEFAULT_REPETITION_PENALTY,
      pitch_shift_semitones: float | None = None,
      f0_condition: bool = False,
      timeout_sec: float = 180.0,
  ) -> dict:
  ```
- **Contract:**
  1. Hard-assert `f0_condition is False` -> fail fast with `SEED_VC_V2_SINGING_MODE_FORBIDDEN` if truthy.
  2. Validate `weights_info["paths"]` exists on disk (all 5 checkpoint files + 3 model directories) -> fail fast with `SEED_VC_V2_WEIGHT_MISSING` if any are absent.
  3. Writes ephemeral runner script inside `work_dir` (unlinked in `finally`) and runs `[sys.executable, runner_script, config_json_path]` with `SEED_VC_V2_WEIGHTS_DIR` and `HF_TOKEN` in env.
  4. Inside the subprocess:
     - Prepends `seed_vc_v2_dir` to `sys.path`.
     - Loads `configs/v2/vc_wrapper.yaml`, asserts both `cfm_length_regulator.f0_condition is False` and `ar_length_regulator.f0_condition is False`.
     - Rewires Hydra config in memory to local `bigvgan_dir`, `hubert_dir`, `whisper_tokenizer_dir`.
     - Instantiates `VoiceConversionWrapper`, calls `load_checkpoints(cfm_checkpoint_path=..., ar_checkpoint_path=...)`, `.to(device).eval()`, and `setup_ar_caches(max_batch_size=1, max_seq_len=4096, dtype=dtype, device=device)`.
     - Calls `convert_voice_with_streaming(..., intelligebility_cfg_rate=intelligibility_cfg_rate, similarity_cfg_rate=similarity_cfg_rate, diffusion_steps=diffusion_steps, length_adjust=length_adjust, convert_style=convert_style, top_p=top_p, temperature=temperature, repetition_penalty=repetition_penalty, anonymization_only=False, device=device, dtype=dtype, stream_output=False)`.
     - Consumes generator -> asserts finite non-empty 1D float32 audio.
     - Applies `librosa.effects.pitch_shift(y=audio, sr=out_sr, n_steps=float(pitch_shift_semitones))` ONLY when `pitch_shift_semitones` is non-None and `abs(pitch_shift_semitones) > 1e-6`.
     - Writes `output_wav_path` via `soundfile.write(..., subtype="FLOAT")`.
     - Records `peak_vram_gb` via `torch.cuda.max_memory_allocated()`, explicitly deletes wrapper and calls `gc.collect(); torch.cuda.empty_cache()`, prints `SEED_VC_V2_RESULT_JSON:{...}`.
  5. Host parses `SEED_VC_V2_RESULT_JSON`, fails fast (`SEED_VC_V2_INFERENCE_FAILED`) on non-zero exit or missing output WAV, returns:
     ```python
     {
         "output_wav_path": str(out_wav),
         "engine": "seed_vc_v2_official",
         "backend_repo": SEED_VC_V2_REPO,
         "checkpoints": ["v2/cfm_small.pth", "v2/ar_base.pth"],
         "supporting_checkpoints": ["bsq32/bsq32_light.pth", "bsq2048/bsq2048_light.pth", "campplus_cn_common.bin"],
         "f0_condition": False,
         "convert_style": bool(convert_style),
         "diffusion_steps": int(diffusion_steps),
         "length_adjust": float(length_adjust),
         "intelligibility_cfg_rate": float(intelligibility_cfg_rate),
         "similarity_cfg_rate": float(similarity_cfg_rate),
         "pitch_shift_semitones": pitch_shift_semitones,
         "sample_rate": int(res_sr),
         "stage2_elapsed_sec": float(elapsed),
         "peak_vram_gb": float(peak_vram_gb),
     }
     ```

#### C.5 Stage 2 -> Stage 3 Exact Duration & Stereo Alignment (`align_converted_vocal_to_source_stem`)
- **Inputs:** `converted_vocal_path`, `source_vocal_path`, `output_flac_path`, `target_sample_rate: int = 32000`.
- **Logic:**
  - Probes `src_dur` and `conv_dur` via `_probe_audio_metrics_ffmpeg`.
  - Computes `duration_ratio = conv_dur / src_dur`; fails fast with `SEED_VC_V2_DURATION_DIVERGENCE` if `conv_dur <= 0` or `duration_ratio < 0.60` or `duration_ratio > 1.67`.
  - Runs stock FFmpeg (`atempo={duration_ratio:.6f}` only if `abs(conv_dur - src_dur) > 0.005`, then `aresample={target_sample_rate},aformat=channel_layouts=stereo,apad,atrim=end_sample={target_samples}`) -> lossless 32 kHz stereo FLAC.
  - Re-probes and verifies `abs(aligned_dur - src_dur) <= 0.01` (`SEED_VC_V2_DURATION_PARITY_FAILED` otherwise).
- **Output:** `{"aligned_path", "source_duration_sec", "raw_converted_duration_sec", "aligned_duration_sec", "duration_ratio", "time_scaled", "sample_rate": 32000, "channels": 2}`.

#### C.6 Stage 3–4 ComfyUI Graph Builders (`build_voice_swap_stage3_to_4_graph`, `build_voice_swap_stage2_to_4_graph`)
- **`build_voice_swap_stage3_to_4_graph(*, converted_vocal_name, residual_foley_name, output_prefix, room_acoustics_resolved=None) -> tuple[dict, dict]`:**
  - Used after authentic `Plachtaa/seed-vc` v2.0 subprocess conversion.
  - Graph: `1: LoadAudio(converted_vocal_name)`, `2: LoadAudio(residual_foley_name)`, `6: WASAudioReverb(audio=["1", 0], **reverb_inputs)` (`tail=0.0`), `7: AudioMerge(audio1=["6", 0], audio2=["2", 0], merge_method="add")`, `8: AudioAdjustVolume(audio=["7", 0], volume=-1)`, `9: SaveAudioAdvanced(audio=["8", 0], filename_prefix=f"{output_prefix}_swapped_mix", format="flac")`.
  - Returns `(graph, {"audio": "9", "engine": "seed_vc_v2_official", "room_acoustics_preset": resolved_preset, "reverb_inputs": reverb_inputs})`.
- **`build_voice_swap_stage2_to_4_graph(...)` (RVC v2 Only):**
  - Retains exact `LoadRVCModelNode -> RVCEngineNode -> UnifiedVoiceChangerNode -> WASAudioReverb -> AudioMerge -> AudioAdjustVolume -> SaveAudioAdvanced` wiring for trained RVC v2 checkpoints.
  - Removes `SeedVCRun` and `f0_condition` completely; raises fail-fast `MISSING_RVC_MODEL_FILENAME` if invoked with `rvc_model_filename=None` (guiding callers to `run_seed_vc_v2_conversion` + `build_voice_swap_stage3_to_4_graph`).
  - Returns `(graph, {"audio": "9", "engine": "rvc_v2", "checkpoints": [rvc_file], "room_acoustics_preset": resolved_preset, "reverb_inputs": reverb_inputs})`.

#### C.7 Refactored End-to-End Orchestrator (`execute_post_render_voice_swap_clip`)
- **Added Optional Injectable Test Hooks (Default `None`):**
  - `ensure_seed_vc_weights_fn=None` (defaults to `ensure_seed_vc_v2_weights_downloaded`)
  - `seed_vc_v2_runner_fn=None` (defaults to `run_seed_vc_v2_conversion`)
  - `seed_vc_v2_dir: str = SEED_VC_V2_DIR`
- **Strict Sequential Execution Order:**
  1. Extract/stage 32 kHz stereo FLAC source audio -> `ComfyUI/input/`.
  2. `offload_fn(comfy_url, reason=f"voice_swap:{safe_pfx}")` (`POST /free` evicts MiniMax-H3).
  3. Stage 1 ComfyUI (`build_voice_swap_stage1_separation_graph` -> `VocalRemovalNode` Mel-Band RoFormer FP16) -> `vocal_fp` + `residual_fp`.
  4. EC-04 Energy Gate: `assert_vocal_stem_audible(vocal_fp)` -> fail fast `VOICE_SWAP_EMPTY_VOCAL_STEM`.
  5. Branch on `rvc_model_filename`:
     - **If `rvc_model_filename` is set (`rvc_v2`):**
       - Stage `vocal_fp` + `residual_fp` -> `ComfyUI/input/`.
       - Submit `build_voice_swap_stage2_to_4_graph(...)` to ComfyUI -> `mixed_fp`.
     - **Else (Zero-Shot Default — `seed_vc_v2_official`):**
       - Call `_weights_fn(comfy_dir)` (`ensure_seed_vc_v2_weights_downloaded`) -> fail fast if v2.0 weights absent.
       - Call `_runner_fn(...)` (`run_seed_vc_v2_conversion` with `f0_condition=False`, `convert_style=voice_swap_staged.get("convert_style", True)`, `diffusion_steps=30`, `length_adjust=1.0`, `intelligibility_cfg_rate=0.7`, `similarity_cfg_rate=0.7`, `pitch_shift_semitones=...`) -> 22.05 kHz mono float32 WAV + `peak_vram_gb` telemetry.
       - Call `align_converted_vocal_to_source_stem(conv_wav, vocal_fp, aligned_vocal_flac, target_sample_rate=32000)` -> exact-length 32 kHz stereo FLAC.
       - Stage `aligned_vocal_flac` + `residual_fp` -> `ComfyUI/input/`.
       - Submit `build_voice_swap_stage3_to_4_graph(...)` to ComfyUI -> `mixed_fp`.
  6. `apply_headroom_limiter_and_package_clip_audio(mixed_fp, ...)` (`alimiter=limit=0.851138:level=false`, exact sample trim/pad, `verify_output_audio_quality_and_parity`).
  7. Return rich truthful telemetry dict:
     ```python
     {
         "swapped_audio_path": pkg["path"],
         "engine": "seed_vc_v2_official" | "rvc_v2",
         "voice_swap_engine": "seed_vc_v2_official" | "rvc_v2",
         "backend_repo": "https://github.com/Plachtaa/seed-vc.git" | "diodiogod/TTS-Audio-Suite",
         "voice_swap_checkpoints": ["v2/cfm_small.pth", "v2/ar_base.pth"] | [rvc_model_filename],
         "supporting_checkpoints": ["bsq32/bsq32_light.pth", "bsq2048/bsq2048_light.pth", "campplus_cn_common.bin"] | [],
         "f0_condition": False,
         "convert_style": True | False | None,
         "diffusion_steps": 30 | None,
         "length_adjust": 1.0 | None,
         "intelligibility_cfg_rate": 0.7 | None,
         "similarity_cfg_rate": 0.7 | None,
         "pitch_shift_semitones": pitch_shift_semitones,
         "room_acoustics_preset": resolved_preset,
         "room_acoustics_resolved": room_acoustics_resolved,
         "reverb_inputs": reverb_inputs,
         "voice_ref_duration_sec": voice_swap_staged.get("voice_ref_duration_sec"),
         "voice_ref_cleanup_applied": voice_swap_staged.get("voice_ref_cleanup_applied"),
         "voice_ref_origin": voice_swap_staged.get("voice_ref_origin"),
         "voice_ref_advisories": voice_swap_staged.get("voice_ref_advisories") or [],
         "stage2_elapsed_sec": stage2_elapsed_sec,
         "elapsed_sec": elapsed_sec,
         "peak_vram_gb": peak_vram_gb,
         "duration_ratio": duration_ratio,
         "time_scaled": time_scaled,
         "true_peak_dbfs": pkg["true_peak_dbfs"],
         "av_delta_sec": pkg["av_delta_sec"],
         "rms_dbfs": pkg["rms_dbfs"],
         "vocal_rms_dbfs": audible_info["rms_dbfs"],
         "sample_rate": pkg["sample_rate"],
         "perceptual_verification_status": "pending_live_operator_audit",
     }
     ```

#### C.8 Backwards-Compatible Truthful Telemetry Persistence (`record_clip_relay_meta` + All 6 Cell 5 Call Sites)
- Add optional keyword arguments (defaulting to `None`): `voice_swap_telemetry: dict | None = None`, `precision_override_telemetry: dict | None = None`.
- When `voice_swap_telemetry` is provided, record on `relay_meta["clips"][tok]`:
  - `voice_swap_engine`, `voice_swap_backend_repo`, `voice_swap_checkpoints`, `voice_swap_supporting_checkpoints`, `f0_condition` (`False`), `convert_style`, `room_acoustics_preset`, `room_acoustics_resolved`, `reverb_inputs`, `voice_ref_duration_sec`, `voice_ref_cleanup_applied`, `voice_ref_origin`, `voice_ref_advisories`, `voice_swap_metrics` (`elapsed_sec`, `stage2_elapsed_sec`, `peak_vram_gb`, `true_peak_dbfs`, `av_delta_sec`, `vocal_rms_dbfs`, `duration_ratio`, `time_scaled`), and `perceptual_verification_status` (`"pending_live_operator_audit"`).
- When `precision_override_telemetry` is provided, record `room_acoustics_preset`, `room_acoustics_resolved`, `reverb_inputs`, `ambient_source`, `perceptual_verification_status` (`"pending_live_operator_audit"`).
- Update `execute_post_render_precision_override_audio` to also include `room_acoustics_preset`, `room_acoustics_resolved`, `reverb_inputs`, and `perceptual_verification_status: "pending_live_operator_audit"` in its return dict.
- Update ALL 6 standalone & chained call sites across `Turbo8`, `Engine`, and `Batch` (`vs_res = None`, `po_res = None` scoped before `if/elif`, passed into `record_clip_relay_meta(...)`) and emit truthful structured console log lines showing engine, checkpoints, `f0_condition=False`, `convert_style`, `room_acoustics_preset`, `peak_vram_gb`, `TP`, `A/V delta`, and `[perceptual-audit-required]`.

---

### Module D: Local Colab Stager (`platodoom/films_colab.py`)
1. **`_assert_episode_notebook_has_no_legacy_seed_vc_v1(nb_obj, notebook_name)`:**
   - Invoked alongside `_assert_notebook_has_no_hardcoded_secrets` inside `build_configured_episode_notebook_dict` and `build_configured_batch_notebook_dict` (when `queue_kind == "episodes"`).
   - Fails fast with `FilmsError("LEGACY_SEED_VC_V1_DETECTED", ...)` if any tracked episode notebook contains `billwuhao/ComfyUI_Seed-VC`, `DiT_seed_v2_uvit_whisper_`, `SeedVCRun`, or `f0_condition=True` / `"f0_condition": True`.
2. **`summarize_episode_voice_swap_staging(manifest: Mapping[str, Any]) -> Dict[str, Any]`:**
   - Pure helper computing:
     - `voice_modes_summary`: `{"voice_swap", "precision_override", "legacy_timbre", "native"}`
     - `stage2_voice_swap_backends`: per-clip list (`clip_index`, `voice_id`, `engine` [`"seed_vc_v2_official"` vs `"rvc_v2"`], `checkpoints` [`["v2/cfm_small.pth", "v2/ar_base.pth"]` vs `[Path(rvc).name]`], `f0_condition: False`, `convert_style: True | None`)
     - `room_acoustics_summary`: per-clip list (`clip_index`, `voice_mode`, `requested_preset`, `resolved_preset`, `wet_mix`, `decay_sec`) using `room_acoustics_resolved` or fallback `resolve_room_acoustics_preset(c.get("room_acoustics_preset"), scene_text=c.get("situation") or c.get("scene_description") or "")` (NEVER `c.get("prompt")`!)
     - `voice_ref_advisories`: flattened list of Part 1 hygiene advisories from `voice_swap.voice_ref_advisories`
     - `perceptual_verification_required`: `bool(voice_modes_summary["voice_swap"] > 0 or voice_modes_summary["precision_override"] > 0)`
     - `perceptual_verification_status`: `"pending_live_operator_audit"` if required else `"not_required"`
3. **`stage_episode_colab_notebook(...)` Preflight & Enriched Return Payload:**
   - On `publish_first=False`, in addition to `store.validate_episode_assets_on_gcs(loaded_ep)`, fail fast with `FilmsValidationError("VOICE_SWAP_EMPTY_DIALOGUE", ...)` if any `voice_mode == "voice_swap"` clip lacks explicit spoken dialogue in BOTH `clip.get("prompt")` and `clip.get("situation")` (checked via Part 1's `has_explicit_spoken_dialogue_input` from `platodoom.channels`).
   - Merges `summarize_episode_voice_swap_staging(staged_episode_doc)` keys into the returned dict while keeping 100% of existing keys intact.

---

## 5. Dependency Graph & Execution DAG

### 5.1 Module Dependency Graph
```
platodoom/channels.py (Part 1, read-only)
  ├── _OUTDOOR_SCENE_ACOUSTICS_RE / resolve_room_acoustics_preset
  ├── has_explicit_spoken_dialogue_input
  └── voice_swap / voice_ref_advisories schema
        │
        ├──▶ platodoom/films_colab.py (Module D)
        │      ├── _assert_episode_notebook_has_no_legacy_seed_vc_v1
        │      ├── summarize_episode_voice_swap_staging
        │      └── stage_episode_colab_notebook (preflight + enriched summary)
        │
        └──▶ Shared Notebook Voice-Swap Core (Modules A, B, C)
               ├── Cell 0 (Docs) + Cell 2 (Plachtaa/seed-vc v2.0 install + patch_seed_vc_v2_compat + preflight)
               ├── Cell 4 (7 Voice-Swap ComfyUI nodes + verify_seed_vc_v2_runtime_preflight)
               └── Cell 5 (SEED_VC_V2_REQUIRED_WEIGHTS + run_seed_vc_v2_conversion + align_converted_vocal_to_source_stem
                           + build_voice_swap_stage3_to_4_graph + RVC-only build_voice_swap_stage2_to_4_graph
                           + execute_post_render_voice_swap_clip + resolve_room_acoustics_nb + record_clip_relay_meta)
                     │
                     ├──▶ notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb (6 cells)
                     ├──▶ notebooks/MiniMax_H3_Episode_Engine.ipynb    (7 cells)
                     └──▶ notebooks/MiniMax_H3_Episode_Batch.ipynb     (6 cells)
                           │
                           └──▶ Verification Suites (Module E)
                                  ├── tests/test_fs046_part3_colab_voice_swap_and_hard_lock.py (evolved)
                                  └── tests/test_fs047_part3_colab_seed_vc_v2_and_telemetry.py (new)
```

### 5.2 Stage 3 Implementation Execution DAG (Sequential vs. Parallel Phases)

```mermaid
flowchart TD
    S0["S0: Audit Baseline & Verify Clean Worktree"]
    S1["S1: Update Shared Notebook Blueprint (C0/C2/C4/C5 Authentic Seed-VC v2.0 + Acoustics + Telemetry)"]
    P1A["P1A: Apply & Sync MiniMax_H3_Prompt_Lab_Turbo8.ipynb (6 cells)"]
    P1B["P1B: Apply & Sync MiniMax_H3_Episode_Engine.ipynb (7 cells)"]
    P1C["P1C: Apply & Sync MiniMax_H3_Episode_Batch.ipynb (6 cells)"]
    P1D["P1D: Upgrade platodoom/films_colab.py (v1.0 Template Guard, Staging Summary & Preflight)"]
    S2["S2: Byte-Parity & Static Hygiene Audit Across All 5 Tracked Notebooks"]
    P2A["P2A: Evolve tests/test_fs046_part3_colab_voice_swap_and_hard_lock.py"]
    P2B["P2B: Author tests/test_fs047_part3_colab_seed_vc_v2_and_telemetry.py"]
    S3["S3: Run Full Cross-Suite Regression Verification via /opt/anaconda3/bin/python3"]

    S0 --> S1
    S1 --> P1A
    S1 --> P1B
    S1 --> P1C
    S0 --> P1D
    P1A --> S2
    P1B --> S2
    P1C --> S2
    P1D --> S2
    S2 --> P2A
    S2 --> P2B
    P2A --> S3
    P2B --> S3
```

- **Sequential Gates:**
  1. `S0 -> S1`: Finalize the exact shared Cell 2, Cell 4, and Cell 5 Python blocks (single canonical generator/sync script in scratch or memory so all 3 notebooks maintain exact byte-parity across shared helpers and never drift).
  2. `S2`: Run static verification across all 5 tracked MiniMax-H3 notebooks (`Engine=7, Turbo8=6, Batch=6, Swap=6, SwapBatch=6`, `"outputs": []`, `ast.parse`, SHA-256 identical `_apply_platodoom_watermark_standalone`, zero forbidden tokens, zero `*custom_nodes*` in repo) BEFORE updating/running tests.
  3. `S3`: Execute all verification suites with `/opt/anaconda3/bin/python3` (which provides `numpy`, `Pillow`, `yaml`, `pytest`, `ffmpeg`/`ffprobe`).
- **Parallelizable Paths:**
  - `P1A`, `P1B`, `P1C`, and `P1D` touch disjoint files and can be applied in parallel once `S1`'s canonical helper definitions are locked.
  - `P2A` and `P2B` (test updates + new FS-047 Part 3 test suite) are independent once `S2` passes.

### 5.3 Live Colab Per-Clip Runtime Execution DAG (Voice-Swap Clip)
1. **Sequential Gate 1 (Preflight & Prep):** Cell 2 preflight (`<= 5 s`) -> Cell 3 HF weights -> Cell 4 live server + Seed-VC v2.0 preflight (`<= 5 s`) -> Cell 5 `verify_and_stage_voice_swap_assets` (GCS `head_object`, `voice_meta.json` hygiene hydration, v2 hash calculation).
2. **Sequential Gate 2 (MiniMax-H3 Acting Render):** Render native clip with zero `ref_audios` and zero Realism LoRA -> extract lossless 32 kHz stereo FLAC.
3. **Sequential Gate 3 (VRAM Handoff & Stage 1):** `offload_minimax_vram_for_voice_swap` (`POST /free`) -> ComfyUI `VocalRemovalNode` (Mel-Band RoFormer FP16) -> EC-04 `assert_vocal_stem_audible`.
4. **Sequential Gate 4 (Stage 2 -> Stage 3 -> Stage 4):**
   - *Zero-Shot Path (`seed_vc_v2_official`):* `ensure_seed_vc_v2_weights_downloaded` -> isolated subprocess `run_seed_vc_v2_conversion` (`f0_condition=False`, `convert_style=True`, peak VRAM `<= 4.5 GB`, `0 MB` leak on exit) -> `align_converted_vocal_to_source_stem` (32 kHz stereo exact-length FLAC) -> ComfyUI `build_voice_swap_stage3_to_4_graph` (`WASAudioReverb` + `AudioMerge(add)` onto untouched residual Foley + `AudioAdjustVolume(-1)`).
   - *Trained RVC Path (`rvc_v2`):* ComfyUI `build_voice_swap_stage2_to_4_graph` (`LoadRVCModelNode -> RVCEngineNode -> UnifiedVoiceChangerNode -> WASAudioReverb -> AudioMerge(add) -> AudioAdjustVolume(-1)`).
5. **Sequential Gate 5 (Mastering, Parity & Telemetry):** Host FFmpeg limiter (`alimiter=limit=0.851138:level=false`) + exact sample trim/pad -> `verify_output_audio_quality_and_parity` (`TP <= -1.0 dBFS`, `|a - v| <= 0.10 s`) -> lossless video mux (standalone) or relay FLAC verify (`0.000 ms` drift) -> GCS upload -> `record_clip_relay_meta` truthful telemetry persistence.

---

## 6. Hard Cross-Suite Regression Guardrails (Non-Negotiable)

| Guardrail | Enforced By | Exact Constraint |
|---|---|---|
| Zero Legacy Seed-VC v1.0 Tokens in All 3 Episode Notebooks | `test_fs047_part3` | Zero occurrences (code, comments, or markdown) of `billwuhao/ComfyUI_Seed-VC`, `ComfyUI_Seed-VC`, `DiT_seed_v2_uvit_whisper_`, `SeedVCRun`, `rmvpe.pt`, `bigvgan_v2_44khz_128band_512x`, `f0_condition=True`, `"f0_condition": True` |
| Exact Cell Counts & Empty Outputs | `test_fs038_*`, `test_fs042_*`, `test_fs043_*`, `test_fs046_*`, `test_fs047_*` | `Engine=7`, `Turbo8=6`, `Batch=6`, `Swap=6`, `SwapBatch=6`; every code cell has `"outputs": []` and passes `ast.parse` |
| 5-Notebook Watermarker Byte-Parity | `test_fs038_part3`, `test_fs043_part4`, `test_fs046_part3` | `_apply_platodoom_watermark_standalone` SHA-256 identical across `Engine` C6, `Turbo8` C5, `Batch` C1, `Swap` C5, `SwapBatch` C1 |
| Scoped `/free` Isolation | `test_fs042_part3:462-484` | ZERO `"/free"`, `"free_memory"`, `"unload_models"` anywhere in Cell 4 or Cell 5 **outside** the single `def offload_minimax_vram_for_voice_swap` function |
| Forbidden Audio & Cell 2 Tokens | `test_fs038_part2`, `test_fs043_part4` | Zero `amix` (case-insensitive), zero `resampler=soxr`, every `alimiter=` includes `:level=false`, zero `"or 0.0"` in Cell 2, `"Pillow"` and `[precision-ready]` retained in Cell 2 |
| Exact Core Node Counts & `--cache-none` | `test_fs038_part2`, `test_fs042_part3`, `test_fs043_part4`, `test_fs046_part3` | Cell 4 retains `--cache-none`, `len(REQUIRED_EPISODE_NODES) == 29`, `len(REQUIRED_HARD_AUDIO_LOCK_NODES) == 3`, `len(REQUIRED_VOICE_SWAP_NODES) == 7` |
| Backwards-Compatible `record_clip_relay_meta` | `test_fs043_part4:1142,1262`, `test_fs044_part5:1903` | All new telemetry parameters MUST be optional keyword arguments with default `None` |
| Repo Hygiene | `test_fs042_part3:427`, `test_fs046_part3:1283` | `list(REPO_ROOT.rglob("*custom_nodes*")) == []`; zero secret tokens |

---

## 7. `{correct required outputs}` Verification Matrix

`architecture-implementer` MUST verify ALL items below using `/opt/anaconda3/bin/python3 -m unittest` / `pytest` before marking Stage 3 complete:

1. **New Dedicated Suite (`tests/test_fs047_part3_colab_seed_vc_v2_and_telemetry.py`):**
   - **T1 (Zero v1.0 & Hard Hygiene Across All 3 Notebooks):** Asserts zero `billwuhao/ComfyUI_Seed-VC`, `DiT_seed_v2_uvit_whisper_`, `SeedVCRun`, `rmvpe.pt`, `bigvgan_v2_44khz_128band_512x`, or `f0_condition=True` / `"f0_condition": True`; asserts `Plachtaa/seed-vc`, `configs/v2/vc_wrapper.yaml`, `v2/cfm_small.pth`, `v2/ar_base.pth`, `bsq32/bsq32_light.pth`, `bsq2048/bsq2048_light.pth`, `campplus_cn_common.bin`, `nvidia/bigvgan_v2_22khz_80band_256x`, `facebook/hubert-large-ll60k`, `f0_condition=False`, `convert_style=True`, minimal pip packages under 5-package constraints (`torch`, `torchaudio`, `torchvision`, `transformers`, `numpy`), and ZERO `pip install -r` against `seed-vc/requirements.txt`.
   - **T2 (Idempotent `patch_seed_vc_v2_compat` & Preflight Fail-Fast):** Exercises `patch_seed_vc_v2_compat` on realistic synthetic `Plachtaa/seed-vc` tree (`vc_wrapper.py`, `bigvgan.py`, `commons.py`, `default_model.py`, `hf_utils.py`), confirming 1st run patches all 5 files and 2nd run reports `patched == []` (strictly idempotent) and `stream_output=False` yields `(None, (22050, array))` without `pydub` installed. Exercises Cell 2 & Cell 4 preflights rejecting missing v2 repo (`SEED_VC_V2_MISSING_REPO`), tampered YAML with `f0_condition: true` (`SEED_VC_V2_INVALID_CONFIG`), non-v2 wrapper (`SEED_VC_V2_INVALID_REPO`), and missing ComfyUI voice-swap nodes (`len(REQUIRED_VOICE_SWAP_NODES) == 7`).
   - **T3 (Authentic v2.0 Weight Verification & Isolated Runner Contracts):** Verifies `ensure_seed_vc_v2_weights_downloaded` stages nested `v2/cfm_small.pth` and `bsq32/bsq32_light.pth` at exact paths (no `v2/v2/` nesting bug!), fails fast (`SEED_VC_V2_WEIGHT_MISSING`) on missing/empty file, and verifies `run_seed_vc_v2_conversion` rejects `f0_condition=True` (`SEED_VC_V2_SINGING_MODE_FORBIDDEN`).
   - **T4 (Stage 2->3 Real-FFmpeg Duration Parity & Stereo Alignment):** Exercises `align_converted_vocal_to_source_stem` with real `ffmpeg`/`ffprobe`: (a) 22.05 kHz mono slightly drifted (`2.16s` vs `2.00s` source) -> `atempo` scales cleanly to exact `2.000s`, `32000 Hz`, `2 ch` stereo (`time_scaled=True`); (b) extreme collapse (`0.80s` vs `2.00s`) -> fails fast `SEED_VC_V2_DURATION_DIVERGENCE`.
   - **T5 (End-to-End 4-Stage Voice Swap Loopback Execution — Both `seed_vc_v2_official` AND `rvc_v2`):** Runs `execute_post_render_voice_swap_clip` across all 3 notebooks with real loopback ComfyUI HTTP stub + mock Seed-VC v2 runner + real FFmpeg limiter:
     - Zero-shot path executes strict sequence `["POST /free", "STAGE1_ROFORMER", "STAGE2_SEED_VC_V2_OFFICIAL", "STAGE3_4_REVERB_MERGE"]`, uses `WASAudioReverb(tail=0.0)` + `AudioMerge(add)`, clamps hot output to `<= -1.0 dBFS`, passes `|a - v| <= 0.10 s`, and returns truthful `voice_swap_engine == "seed_vc_v2_official"`, `voice_swap_checkpoints == ["v2/cfm_small.pth", "v2/ar_base.pth"]`, `f0_condition is False`, `convert_style is True`, `perceptual_verification_status == "pending_live_operator_audit"`.
     - Trained RVC path executes `["POST /free", "STAGE1_ROFORMER", "STAGE2_4_RVC_V2_CONVERT_GLUE_MERGE"]`, returns `voice_swap_engine == "rvc_v2"`, and `build_voice_swap_stage2_to_4_graph` fails fast if `rvc_model_filename=None`.
   - **T6 (Stage 3 Room-Acoustics Parity & v2 Cache-Key Invalidation — ERR-04, EC-14):** Proves `resolve_room_acoustics_nb` ignores compiled `prompt` containing `"sterile backrooms corridor"` when `situation` describes `"an outdoor flower field under a blue sky"` -> resolves `"outdoor"` (`mix=0.05`, `decay=0.18`), NOT `"hallway"`. Proves `compute_voice_swap_spec_hash` differs from legacy v1.0 hashes and invalidates stale checkpoints.
   - **T7 (Truthful `relay_meta.json` Provenance & `platodoom/films_colab.py` Staging Preflight — ERR-06, FM-06):** Verifies `record_clip_relay_meta` writes exact provenance fields (`voice_swap_engine`, `voice_swap_checkpoints`, `f0_condition`, `convert_style`, `room_acoustics_preset`, `voice_ref_duration_sec`, `voice_ref_cleanup_applied`, `voice_ref_advisories`, `perceptual_verification_status`) while preserving backwards-compatible legacy invocations. Verifies `films_colab.py` (`stage_episode_colab_notebook` + `summarize_episode_voice_swap_staging` + `_assert_episode_notebook_has_no_legacy_seed_vc_v1`) surfaces all staging summaries, rejects empty-dialogue `voice_swap` manifests (`VOICE_SWAP_EMPTY_DIALOGUE`), and rejects legacy v1.0 templates (`LEGACY_SEED_VC_V1_DETECTED`).
2. **Evolved FS-046 Part 3 Suite (`tests/test_fs046_part3_colab_voice_swap_and_hard_lock.py`):** 100% green after updating V1 (`seed-vc-v2` dir + `REQUIRED_VOICE_SWAP_NODES == 7`) and V4 (`seed_vc_v2_official` runner + `STAGE3_4_REVERB_MERGE` + RVC v2 path).
3. **Full Cross-Suite Regression Gate (Zero Failures Allowed):**
   - `/opt/anaconda3/bin/python3 -m unittest tests/test_fs047_part3_colab_seed_vc_v2_and_telemetry.py tests/test_fs046_part3_colab_voice_swap_and_hard_lock.py tests/test_fs043_part4_colab_audio_guided_rendering.py tests/test_fs042_part3_colab_relay_engine.py tests/test_fs038_part2_colab_graphs.py tests/test_fs038_part3_audio_mastering.py`
4. **Live Colab Perceptual Verification Gate (Explicitly Tracked, Not Bypassed — ERR-06):**
   - Automated test suites establish structural `{correctness}` and notebook/graph/FFmpeg/telemetry fidelity ONLY. Final FS-046 §7.2 / FS-047 `ERR-06` end-to-end `{functionality}` sign-off remains explicitly `"pending_live_operator_audit"` until live Colab L4 renders on `tiniman_ortho.jpeg` + `IMG_2609.jpg` + `trump` pass audible and visual inspection.

