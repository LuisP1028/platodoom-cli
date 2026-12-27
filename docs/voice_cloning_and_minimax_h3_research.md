# Research Report: Open-Source Voice Cloning (2025–2026) & Official MiniMax H3 Voice Rendering Capabilities

**Date:** 2026-12-26  
**Status:** Primary-source research complete (`DO NOT CODE YET` — zero application or notebook code modified)  
**Evaluation Taxonomy:** Aligned with [LANGUAGE.md](../LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and `RULE[user_global]`  
**Scope:**
1. Diagnose why voice cloning on a user's own voice failed in the current `platodoom-cli` + MiniMax H3 pipeline.
2. Verify from primary source code and controlled benchmarks whether the official **MiniMax H3** model can actually render cloned character voices (single- and multi-speaker).
3. Audit the **100% open-source (free, self-hostable, nothing paid)** 2025–2026 voice cloning, voice design, voice conversion, and audio cleanup ecosystem—including real code-vs-weights license audits.
4. Lay out architecturally sound multi-character voice pipeline options for `platodoom-cli`.

---

## Primary Sources Verified

### Official MiniMax H3, ComfyUI & Diffusers Source Code
1. **`MiniMax-AI/MiniMax-H3` (GitHub) & `MiniMaxAI/MiniMax-H3` (Hugging Face):**
   - `README.md` (system specs, 3-module commercial vs open-weights split, audio/video hard limits, H3-AudioVAE & H3-Encoder architecture)
   - `docs/VIDEO_PROMPT_WRITING_GUIDE_ref_en.md` (mirror: `skills/h3-prompt-writing/references/ref-en.txt`) — §2.4 `<Audio N>`, §3 `audio reuse` vs `audio reference`, §4.2 `fully_copy` / `partially_copy` / `reference` / `weak_reference`, §5.4 verbatim dialogue & speaker IDs
   - `scripts/readme/reproducible-768p-ref2va-request.sh`
   - Controlled issue reproductions: `#17` (multi-speaker voice bleed & same-gender collapse), `#84` / `#85` (reference regression & non-pruned BF16/INT8 instability), `#95` (clipped speech onset), `#100` (controlled ECAPA & CAM++ multi-speaker slot-swap experiment), `#105` (ignored voice refs), `#113` (short-drama dialogue controllability audit)
2. **`Comfy-Org/ComfyUI` (GitHub `master`):**
   - `comfy_extras/nodes_minimax_h3.py` (`MiniMaxH3ReferenceToVideo`, `MiniMaxH3AddGuide`, `MiniMaxH3SigmaShift`, `_encode_ref_audio`)
   - `comfy/text_encoders/minimax.py` (`MiniMaxH3Tokenizer` — confirms audio never enters Qwen3-VL)
   - `comfy/ldm/minimax/model.py` (`PackedLayout`, `SEG_TAG`, `_cond_audio_rows`, `audio_denoise_mask`, `time_shift_sigma`)
   - `comfy/ldm/minimax/audio_vae.py` (`MiniMaxH3AudioVAE` — 32 kHz stereo, 40 Hz latent rate, DAC encoder + BigVGAN decoder)
   - `comfy/model_base.py` (`MiniMaxH3.denoise_mask_conds`, `scale_latent_inpaint` audio latent hard-lock)
   - `comfy/sd.py` (`MiniMaxH3AudioVAE` registration, `pad_channel_value="replicate"`, missing `crop_input=False`)
   - `comfy_api/latest/_io.py` (`Autogrow.TemplatePrefix` 0-indexed key expansion)
   - `tests-unit/comfy_test/test_minimax_h3_model.py` (`audio_denoise_mask` unit tests)
   - Active issues/PRs: `#15454`, `#15972` (audio VAE leading-sample center-crop bug), `#16155` (Ref2VA voice-cloning gibberish vs 5/5 clean without ref audio), `#16289` / `PR #16750` (continuation + standalone audio ref shape mismatch), `#17409`, `#18311` (production short-drama fixed-audio anchoring via `MiniMaxH3AddGuide` + TTS re-mux)
3. **`Comfy-Org/workflow_templates` (`main`) & `Comfy-Org/MiniMax-H3` (HF):**
   - `templates/video_minimax_h3_r2v.json` (official defaults: `BasicGuider`, `res_multistep`, `simple`, 20 steps, `int8_convrot`)
4. **`huggingface/diffusers` (`main`):**
   - `docs/source/en/api/pipelines/minimax_h3.md`, `src/diffusers/modular_pipelines/minimax_h3/{before_denoise.py,encoders.py,denoise.py}`
5. **LoRA & Community Production Sources:**
   - `fal/MiniMax-H3-Realism-People-LoRA` HF Discussions (`#4`, `#6`, `#10`, `#14`, `#15`)
   - `lightx2v/Minimax-h3-Turbo` HF Discussions (`#30`, `#31`, `#48`, `#49`, `#51`)
   - `T8mars/comfyui-minimax-h3-audio-T8` (`02-audio-control`, `36-avatar-voice`)
6. **Local `platodoom-cli` Pipeline Code Inspected:**
   - [notebooks/MiniMax_H3_Episode_Engine.ipynb](../notebooks/MiniMax_H3_Episode_Engine.ipynb)
   - [notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb](../notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb)
   - [platodoom/episode_compiler.py](../platodoom/episode_compiler.py)
   - [platodoom/films.py](../platodoom/films.py), [platodoom/channels.py](../platodoom/channels.py), [platodoom/web_api.py](../platodoom/web_api.py)

### Open-Source Voice Cloning & Audio Stack Primary Sources
- **TTS / Cloning / Design:** `QwenLM/Qwen3-TTS`, `OpenBMB/VoxCPM` (`openbmb/VoxCPM2`), `index-tts/index-tts` (`IndexTeam/IndexTTS-2.5`), `FunAudioLLM/CosyVoice` (`Fun-CosyVoice3-0.5B-2512`), `meituan-longcat/LongCat-AudioDiT`, `OpenMOSS/MOSS-TTS`, `Zyphra/ZONOS3-Mini`, `k2-fsa/OmniVoice`, `RVC-Boss/GPT-SoVITS`, `resemble-ai/chatterbox`, `SWivid/F5-TTS`, `fishaudio/fish-speech` (`s2-pro`, `drama-3`), `nari-labs/dia2`, `canopyai/Orpheus-TTS`, `stepfun-ai/Step-Audio-EditX`, `kyutai-labs/pocket-tts`, `neuphonic/neutts`, `boson-ai/higgs-audio`, `SparkAudio/Spark-TTS`, `microsoft/VibeVoice`, `maya-research/maya1`, `hexgrad/Kokoro-82M`.
- **Voice Conversion & Audio Cleanup:** `Plachtaa/seed-vc` (`EVAL.md`), `IAHispano/Applio` (RVC v2), `myshell-ai/OpenVoice`, `nomadkaraoke/python-audio-separator`, `resemble-ai/resemble-enhance`, `Rikorose/DeepFilterNet`.
- **Local Mac & ComfyUI Ecosystems:** `Blaizzy/mlx-audio`, `diodiogod/TTS-Audio-Suite`, `DarioFT/ComfyUI-Qwen3-TTS`, `billwuhao/ComfyUI_IndexTTS`, `tc-mb/llama.cpp-omni`.

---

## 1. Root-Cause Diagnosis: Why Your Voice Clone Sounded Terrible Last Time

Your poor test result was NOT random bad luck—it is the compound result of **structural limits inside MiniMax H3's native Ref2VA audio conditioning** stacked directly on top of **four concrete pipeline factors in `platodoom-cli`**.

### A. Architectural Limits Inside MiniMax H3 Native Voice Cloning (`ref_audios` + `reference`)
1. **Qwen3-VL Never Hears Your Audio:** Verified in `comfy/text_encoders/minimax.py:11` (`audio -> "<Audio j>: " (audio never enters Qwen)`), `MiniMaxAI/MiniMax-H3/README.md`, and `diffusers/encoders.py`. The text/vision encoder receives only the literal string `"<Audio 1>: "`. Your recording enters the 33B DiT *exclusively* as raw 32 kHz / 40 Hz DAC/BigVGAN stereo waveform-codec latents (`MiniMaxH3AudioVAE`), not as a disentangled speaker identity embedding.
2. **Acoustic & Lexical Bleed + Gibberish (`Comfy-Org/ComfyUI #16155`, `#17409`, `MiniMax-H3 #113`):** Because the DiT attends to raw waveform latents rather than an isolated speaker vector, any room reverb, mic EQ, cadence, singing melody (`#17409`), or **actual words spoken in your reference recording** leak straight into generated speech. In controlled 5-seed ComfyUI tests (`#16155`), Ref2VA **without** an audio ref produced clean, correctly timed dialogue **5/5** times, whereas adding a single audio ref dropped success to **2/5** (3/5 produced gibberish, wrong timing, or literally spoke words from the reference clip).
3. **Multi-Speaker Slot Blindness & Same-Gender Collapse (`MiniMax-AI/MiniMax-H3 #17`, `#100`):**
   - In both `comfy/ldm/minimax/model.py:456-464` and `diffusers/before_denoise.py`, multiple standalone `ref_audios` are concatenated along the RoPE time axis under **one shared modality tag (`audio_tag = 2`) with zero per-slot ID embedding**.
   - Controlled CAM++ speaker-verification experiments (`#100`, Dec 2026) proved that **swapping `<Audio 1>` and `<Audio 2>` NEVER flips which character gets which voice (0/20 seeds across M/M and M/F tests, even with explicit accent prompts)**. The DiT assigns voices by visual/acoustic prior rather than slot index.
   - Controlled ECAPA experiments (`#100`) showed 2-turn `A→B` worked (`3/3`, `2/2`), but alternating 4-turn `A→B→A→B` failed (`0/2`), dropping or swapping identities.
   - Same-gender multi-speaker scenes collapse into one shared voice even on **MiniMax's paid closed-source API** (`#17`), proving this is a fundamental model architecture limitation rather than a ComfyUI wiring bug.
4. **ComfyUI Upstream Audio Bugs Affecting Stock Runs:**
   - **Leading-Sample Center Crop (`Comfy-Org/ComfyUI PR #15972`, open):** `comfy/sd.py:1159-1179` leaves `self.crop_input = True` on `MiniMaxH3AudioVAE` (`downscale_ratio = 800`), silently deleting up to **400 leading PCM samples (~12.5 ms)** from unaligned audio refs and worsening clipped speech onsets (`#95`).
   - **Chained Continuation + Voice Ref Crash (`Comfy-Org/ComfyUI #16289` / `PR #16750`, open):** Combining continuation keyframe audio (`cond_audio`) with standalone `ref_audio` throws `RuntimeError: shape mismatch` in `model.py` (`all_audio_rows[~audio_update] = cond_audio_rows`).
5. **Own-Voice Perceptual Hypersensitivity:** You hear your own voice via bone conduction and recognize your exact micro-cadence. A 5–15s zero-shot latent reference inside a video diffusion model approximates coarse pitch/timbre while dropping personal inflection—triggering immediate "uncanny valley" rejection.

### B. Specific `platodoom-cli` Pipeline Factors Compounding the Failure
Direct inspection of our local codebase revealed four concrete amplifiers:
1. **`fal/MiniMax-H3-Realism-People-LoRA` (`r34l1sm`) Active by Default (`strength=0.75`):** In [MiniMax_H3_Episode_Engine.ipynb](../notebooks/MiniMax_H3_Episode_Engine.ipynb#L1906-L1925), `USE_REALISM_LORA = True` loads `h3-realism-people-t2v-i2v-r2v.safetensors` AND skips `MiniMaxH3SigmaShift`. Primary Hugging Face Discussions on that LoRA (`#4`, `#14`, `#15`) explicitly document that it **causes extra gibberish speech (even when lip-syncing an audio file)**, occasionally **speaks the literal trigger word `r34l1sm` aloud**, and degrades under INT8/NVFP4 quantization.
2. **Scheduler / Turbo / Quantization Drift:** [MiniMax_H3_Episode_Engine.ipynb](../notebooks/MiniMax_H3_Episode_Engine.ipynb#L1962) sets `BasicScheduler(scheduler="beta")` instead of ComfyUI's official `"simple"` (`templates/video_minimax_h3_r2v.json`); L4-24GB runs aggressive `w6a8` quantization; and [MiniMax_H3_Prompt_Lab_Turbo8.ipynb](../notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb) applies an 8-step distilled Turbo LoRA. Community voice-cloning baselines (`T8mars/comfyui-minimax-h3-audio-T8`) explicitly mandate **Stock 20-step Base, zero Turbo LoRA, zero Realism LoRA** for native voice rendering.
3. **Zero Audio Preprocessing on Upload or Staging:** [platodoom/films.py](../platodoom/films.py#L3199-L3215) (`upload_reference_voice`) and [MiniMax_H3_Episode_Engine.ipynb](../notebooks/MiniMax_H3_Episode_Engine.ipynb#L2438) (`shutil.copy2`) pass raw user recordings (`.m4a`/`.mp3`/`.wav` with room reverb, phone-mic EQ, low loudness, dead air, or background noise) untouched straight into `LoadAudio` → `MiniMaxH3AudioVAE`.
4. **`fully_copy` & Audio Latent Lock Explicitly Blocked:** [platodoom/episode_compiler.py](../platodoom/episode_compiler.py#L156) and [platodoom/web_api.py](../platodoom/web_api.py#L2266) hard-lock every `<Audio j>` to `reference` mode (`never fully_copy`), and no notebook currently exposes `audio_denoise_mask = 0` or `MiniMaxH3AddGuide(audio=...)`.

*(Note: `platodoom-cli`'s ComfyUI key naming `ref_audios.ref_audio_0` IS valid—verified against `comfy_api/latest/_io.py:1144` which expands `Autogrow.TemplatePrefix` 0-indexed—and ComfyUI's `comfy/sd.py:1163` auto-replicates mono audio to stereo at 32 kHz.)*

---

## 2. Can the Official MiniMax H3 Model Actually Render Cloned Voices?

**Short Answer:**
- **Native zero-shot voice cloning inside MiniMax H3 (`ref_audios` + `reference`):** **Weak for your own voice; architecturally broken for reliable 2–3 character voice casts.** At best usable for **1 clean, studio-dry voice per clip** under strict Stock 20-step Base Zero-LoRA settings, and still prone to timing/gibberish variance.
- **Rendering lip-synced video to externally cloned voices (generated by a dedicated open-source TTS/cloner):** **YES — natively supported inside official MiniMax H3 & stock ComfyUI core!** This is the exact production workaround adopted by short-drama creators (`Comfy-Org/ComfyUI #18311`), `MiniMax-AI/MiniMax-H3 #100` researchers (*"We now generate the dialogue externally and feed it in as fixed audio"*), and `T8mars/comfyui-minimax-h3-audio-T8`.

### Comparison of the 4 MiniMax H3 Audio Mechanisms (Verified in Source Code)

| Mechanism | ComfyUI / H3 Code Path | Exact Audio Fidelity? | Multi-Character Cast Reliability | Trade-Offs & `{functionality}` Verdict |
|---|---|---|---|---|
| **1. `ref_audios` + `<Audio j>: reference`** *(current `platodoom-cli`)* | `MiniMaxH3ReferenceToVideo` → `ref_audio` packed before target timeline (`audio_tag=2`, no slot ID) | **No** (denoised from noise via attention; 32 kHz BigVGAN) | **Fails (`{insufficient}`)** — 0/20 slot swap in `#100`, same-gender collapse in `#17` | Acceptable only for 1 studio-clean voice per clip (Stock 20 steps, no Realism/Turbo LoRA); unreliable for own voice or multi-speaker banter. |
| **2. `ref_audios` + `<Audio 1>: fully_copy`** *(prompt-only reuse)* | Same `ref_audio` prefix; relies on prompt `[audio reuse]` + `<Audio 1>: fully_copy` | **Lossy** (still denoised from noise + BigVGAN roundtrip) | **Moderate** (single pre-mixed WAV), but diffusion can drift/color/skip syllables | Inferior to Mechanism 3 & 4 because target audio is NOT pinned in the sampler. |
| **3. Audio Latent Hard-Lock (`audio_denoise_mask = 0`, `video_denoise_mask = 1`) + Original WAV Re-Mux** | Native in `comfy/model_base.py:2426-2484` (`denoise_mask_conds` + `scale_latent_inpaint`) & `comfy/ldm/minimax/model.py:739-742,783-799` | **100% Exact** (audio locked at `t=1.0`, velocity zeroed; pristine external 48 kHz WAV re-muxed at export) | **100% Exact** (arbitrary N speakers pre-rendered & timed externally!) | **Gold-standard production path.** Pass verbatim `<d>[Language] ...</d>` script so Qwen3-VL maps lines to the right character's lips. *Caveat:* H3 is a joint AV DiT, not a phoneme-forced lip-sync head, so exact `<d>` script + character attribution remains essential; also suppresses H3's native Foley unless you mix ambient SFX separately. |
| **4. `MiniMaxH3AddGuide(audio=..., frame_idx=0)` + Optional Re-Mux** | Native core node `comfy_extras/nodes_minimax_h3.py:165-227` → `cond_audio` pinned at exact target RoPE `cond_t` (`t=1.0`, `audio_update=False`) | **100% Exact when re-muxing external TTS WAV** (used in `#18311`) | **100% Exact** (pre-mixed multi-character dialogue track) | **Easiest drop-in core node** (works on both `Ref2VA` and `FL2VA`, zero custom DiT patches!). Watch ComfyUI `#16289` (do not mix with standalone `ref_audios` until PR `#16750` merges) and `#18311` (avoid `"no subtitles"` negative text; use positive clean-frame wording). |

### Official Hard Specs Verified (`MiniMaxAI/MiniMax-H3/README.md` & `ComfyUI`)
- **Video:** `4–15s` at `24 fps` (`17k + 5` frame grid: `124f` = 5.17s .. `362f` = 15.08s), `768p` short edge default.
- **Audio:** `32 kHz` stereo, `40` latent frames/s (`800` samples/latent), `minimax_h3_audio_vae_fp32.safetensors` (always FP32).
- **Reference Limits:** `<= 3` audio clips, `2–15s` each, **`<= 15.0s` combined total** across all audio refs, `<= 12` total mixed files.
- **Guider & Shifts:** Strictly CFG-distilled (`BasicGuider`, CFG = `1.0`), `shift_video = 12.0`, `shift_audio = 3.0`, `res_multistep` + `simple`, **20 steps** stock.
- **11 Stable Languages:** Arabic, Chinese, English, French, German, Italian, Japanese, Korean, Portuguese, Russian, Spanish.

---

## 3. How People Are Cloning Voices in 2025–2026 (100% Open-Source, Free, Nothing Paid)

### A. License Audit — Traps to Avoid
Many popular "open-source" TTS repos use permissive code licenses while locking their **pretrained weights** to non-commercial or revenue-capped terms:

| License Tier | Models | Critical Caveat |
|---|---|---|
| **Truly Permissive (Code & Weights: Apache-2.0 / MIT)** | **VoxCPM2**, **Qwen3-TTS**, **Fun-CosyVoice 3.0**, **LongCat-AudioDiT**, **MOSS-TTS Family**, **ZONOS3-Mini**, **GPT-SoVITS**, **Applio (RVC v2)**, **Dia / Dia2**, **Step-Audio-EditX**, **Maya-1** *(design only)*, **Kokoro-82M** *(presets only — NOT a cloner)* | Safe for free self-hosting and unrestricted commercial use. *(Note: **Chatterbox** is MIT, but archived/unmaintained since Aug 2026 and embeds an audible-imperceptible PerTh watermark; **OmniVoice** repo is Apache-2.0 but its HF card omits a license tag and uses the HiggsAudio v2 tokenizer.)* |
| **Copyleft (GPL-3.0)** | **Seed-VC (v1 & v2)** | Free to run locally/privately for film audio generation; GPL-3.0 obligations apply only if distributing modified Seed-VC software. |
| **Community Revenue-Capped** | **IndexTTS-2 / 2.5** (free `<100M MAU` & `<RMB 1B` rev), **Fish Audio Drama 3** (free `<$500K` annual rev, no hosted service), **NeuTTS Mini 1** (free `<$1M` rev), **Higgs Audio v2** (Llama 3-derived), **KaniTTS-2** (`lfm1.0`) | Fine for personal/indie use; watch thresholds if scaling a hosted public service. |
| **Strictly Non-Commercial / Research-Only Weights** | **F5-TTS** (`CC-BY-NC-4.0` weights!), **Fish Audio S2-Pro** (non-commercial research only), **OpenAudio S1-mini / Fish Speech 1.5** (`CC-BY-NC-SA-4.0`), **Spark-TTS** (`CC-BY-NC-SA-4.0`), **Higgs Audio v3**, **Echo-TTS** (`CC-BY-NC-SA-4.0`), **VibeVoice-1.5B** (research-only, impersonation prohibited) | Avoid building a production/public product on these pretrained weights. |

### B. Top Open-Source Voice Cloning & Character Voice Models (Primary-Source Verified)

| Model | Official Repo / Weights | License | Size & VRAM | Apple Silicon Mac / Colab (L4/A100) | Ref Input | Best Role in a Multi-Character Pipeline |
|---|---|---|---|---|---|---|
| **VoxCPM2** *(Apr 2026)* | `OpenBMB/VoxCPM`<br>`hf.co/openbmb/VoxCPM2` | **Apache-2.0** | 2B (~8 GB VRAM) | **Mac:** Native **MLX** (`mlx-community/VoxCPM2-{bf16,8bit,4bit}`) + `llama.cpp-omni` Metal GGUF<br>**Colab:** Fast on L4/A100 (~0.13–0.30 RTF) | 5–15s ref; **Controllable Clone** (no transcript + style prompt) OR **Ultimate Clone** (ref + exact `prompt_text`) | **#1 Studio Workhorse.** Native **48 kHz** output, 30 langs, **Voice Design**, **Controllable Cloning** (e.g., `(angry, faster)` ON TOP of a cloned voice!), AND official **SFT + LoRA fine-tuning**. |
| **Qwen3-TTS** *(Jan 2026)* | `QwenLM/Qwen3-TTS`<br>`Qwen/Qwen3-TTS-12Hz-1.7B-{Base,VoiceDesign}` | **Apache-2.0** | 0.6B / 1.7B (~3–6 GB VRAM) | **Mac:** First-class **MLX** via `Blaizzy/mlx-audio`<br>**Colab:** Effortless on T4/L4/A100 (`vllm-omni`) | 3–10s ref + `ref_text` (`create_voice_clone_prompt` caches speaker state) | **#1 "Voice Design → Clone Lock" Cast Builder.** Invent original fictional voices from text (`VoiceDesign`) → cherry-pick 8–10s take → lock permanently in `1.7B-Base` across every episode. Also supports single-speaker SFT fine-tuning. *(Limitation: Base clone model has no `instruct` knob.)* |
| **IndexTTS-2.5** *(Aug 2026)* | `index-tts/index-tts`<br>`IndexTeam/IndexTTS-2.5` | Community (free `<100M MAU / <RMB 1B`) | 0.8B (~6–8 GB VRAM) | **Mac:** Partial/slow MPS<br>**Colab:** Blazing on L4/A100 (`0.206 RTF` on 4090) | 5–15s ref (**no transcript needed**) | **#1 Acting, Emotion Disentanglement & Exact Clip Timing.** Decouples emotion from voice timbre via separate `emo_audio_prompt`, 8-dim `emo_vector`, or `emo_text`, AND provides **`duration_factor` (`0.5x–2.0x`)** to fit lines cleanly into 5s/10s/15s video clips! |
| **LongCat-AudioDiT** *(Mar 2026)* | `meituan-longcat/LongCat-AudioDiT` | **MIT** | 1B / 3.5B (~6–14 GB VRAM) | **Mac:** 1B in **MLX**<br>**Colab:** L4 / A100 | 3–15s ref + transcript | **#1 Raw Speaker Likeness (SIM)** on Seed-TTS-eval (`78.6%` EN / `81.8%` ZH — beats proprietary Seed-TTS!). Primarily EN/ZH; less explicit emotion steering than VoxCPM2/IndexTTS-2.5. |
| **Fun-CosyVoice 3.0** *(Dec 2025)* | `FunAudioLLM/CosyVoice`<br>`Fun-CosyVoice3-0.5B-2512` | **Apache-2.0** | 0.5B (~5.4 GB VRAM) | **Mac:** PyTorch MPS/CPU<br>**Colab:** Very fast on T4/L4/A100 | 3–15s ref + transcript (or instruct/cross-lingual) | **#1 Hard-Text Pronunciation & Multilingual SIM** (`74.16%` EN / `80.01%` ZH on CV3-Eval; `5.44%` Hard CER with RL checkpoint; CMU English phoneme override). |
| **MOSS-TTS Family** *(2026)* | `OpenMOSS/MOSS-TTS`<br>`MOSS-TTSD-v1.0`, `MOSS-TTS-v1.5` | **Apache-2.0** | 8B / 4B / 1.7B / 100M (GGUF fits 8 GB) | **Mac:** MLX + `llama.cpp` GGUF<br>**Colab:** L4 / A100 | Conditional | **#1 Native Multi-Speaker Dialogue Scene Generator (`MOSS-TTSD`)** — synthesizes 1–5 speakers conversing back-and-forth in one pass with explicit `[pause X.Ys]`, plus `MOSS-VoiceGenerator` & 48 kHz `MOSS-SoundEffect-v2`. |
| **ZONOS3-Mini** *(Nov/Dec 2026)* | `Zyphra/ZONOS3-Mini` | **Apache-2.0** | 100M active MoE (~10.3 GB disk; smaller GGUF/WebGPU) | **Mac:** MLX + **WebGPU browser**<br>**Colab:** 30x RT on CUDA | Short ref (**no transcript**) | 43 languages, 44.1 kHz, granular 6-axis emotion + `speaking_rate` / `loudness` / `fmax` controls. |
| **GPT-SoVITS v2ProPlus / v4** | `RVC-Boss/GPT-SoVITS` | **MIT** | <6 GB infer / ~8–12 GB fine-tune | **Mac:** Runs on M-series (`0.526 RTF` M4 CPU)<br>**Colab:** Official `Colab-WebUI.ipynb` | 5s zero-shot OR **1–10 min clean speech fine-tune** | **Fastest 1-Minute Few-Shot Fine-Tuning for Your Own Voice.** Native **48 kHz** output in v4; solves zero-shot own-voice drift quickly on EN/ZH/JA/KO. |
| **Step-Audio-EditX** *(2026)* | `stepfun-ai/Step-Audio-EditX` | **Apache-2.0** repo | 3B (~7 GB VRAM; INT4 available) | **Colab:** L4 / A100 | Existing audio clip to edit | **Second-Pass Directing Tool:** Take any flat cloned line and iteratively edit into 14 emotions, 32 speaking styles, or inject `chuckle`, `exhale`, `clears throat` without re-cloning. |

### C. Verified Benchmark Snapshot (Primary-Source Official Tables)

#### Seed-TTS-eval (Verbatim from `OpenBMB/VoxCPM`, `QwenLM/Qwen3-TTS`, `FunAudioLLM/CosyVoice`)
*Lower WER ↓ = cleaner words; Higher SIM ↑ = stronger voice likeness.*

| Model | License | `test-EN` WER ↓ | `test-EN` SIM ↑ | `test-ZH` CER ↓ | `test-ZH` SIM ↑ | `test-Hard` CER ↓ |
|---|---|---:|---:|---:|---:|---:|
| *Human Ground Truth* | — | *2.14* | *73.4* | *1.26* | *75.5* | — |
| *Seed-TTS (Proprietary)* | Closed | *2.25* | *76.2* | *1.12* | *79.6* | *7.59* |
| **LongCat-AudioDiT (3.5B)** | **MIT** | 1.50 | **78.6** | 1.09 | **81.8** | 6.04 |
| **VoxCPM2 (2B)** | **Apache-2.0** | 1.84 | **75.3** | 0.97 | **79.5** | 8.13 |
| **MOSS-TTS (8B)** | **Apache-2.0** | 1.85 | 73.4 | 1.20 | 78.8 | — |
| **Qwen3-TTS-1.7B-Base** | **Apache-2.0** | **1.23** | 71.7 | 0.77–1.22 | 77.0 | 6.76 |
| **Fun-CosyVoice3-0.5B (Base / RL)** | **Apache-2.0** | 2.24 / 1.68 | 71.8 / 69.5 | 1.21 / 0.81 | 78.0 / 77.4 | 6.71 / **5.44** |
| **IndexTTS-2 (1.5B)** | Community | 2.23 | 70.6 | 1.03 | 76.5 | 7.12 |
| *F5-TTS (0.3B)* | *Non-Commercial* | *2.00* | *64.7–67.0* | *1.52* | *74.1* | *8.67* |

*(Also notable from `OpenBMB/VoxCPM` MiniMax-MLS-test: **VoxCPM2** achieved **85.4% EN SIM** vs Qwen3-TTS 77.5%, MiniMax 75.6%, ElevenLabs 61.3%; **Qwen3-TTS** achieved the lowest EN WER at **0.934%**.)*

### D. Open-Source Voice-to-Voice Conversion (STS / VC) & Stem Separation
Voice Conversion (VC) maps **any** spoken performance (your own mic acting, another TTS voice, or a MiniMax H3 rendered video's vocal stem) onto a character's locked voice **while preserving 100% frame-accurate timing, breaths, emotion, and lip-sync**:

1. **`Plachtaa/seed-vc` (v1 & v2, GPL-3.0):** Best **zero-shot (1–30s ref)** + **2-minute few-shot fine-tuning** VC (`0.8676` SECS / `11.99%` WER in official `EVAL.md`, beating CosyVoice VC `0.8440` and OpenVoice `0.7547`). `v2` (ASTRAL-Quantization) excels at suppressing source-speaker accent leakage; `v1 SVC` runs at **44.1 kHz**. Runs natively on Apple Silicon Mac (`requirements-mac.txt`) & Colab.
2. **`IAHispano/Applio` (RVC v2, MIT):** Gold standard for **locking a permanent recurring cast (or your own voice)** across an entire series. Train a compact 100–300 MB `.pth` + `.index` model from **10–30 minutes** of clean varied speech (fast on Colab L4 via official `Applio_NoUI.ipynb`; fast inference on Mac MPS). Preserves shouting, whispering, singing, and comedy timing where zero-shot models fail.
3. **`nomadkaraoke/python-audio-separator` (MIT, Apple Silicon CoreML/MPS + CUDA):** Runs UVR **Mel-Band Roformer** vocal separation + **UVR-DeEcho-DeReverb** models to cleanly split video audio into **Dry Vocals** vs **Foley/SFX/Ambience**—both for cleaning raw user voice recordings AND for converting only the vocal stem of an AI-generated video clip without destroying background Foley!

### E. How Practitioners Actually Get Studio-Grade Clones (Especially of Their Own Voice)
Raw laptop/phone recordings fail across **every** open-source cloner for the same physical reasons: room reverb ("sponge effect"), narrowband mic compression/AGC pumping, clipping/plosives, flat monotone reference reading, too-long clips (`>12–15s`), or auto-ASR transcript errors.

**Proven 100% Open-Source Capture & Preprocessing Pipeline:**
1. **Capture:** Close-mic (6–10 in, slightly off-axis) in a damped space (closet/blankets), lossless **48 kHz mono WAV**, natural expressive energy (or record 2–3 emotion refs per character: `neutral`, `intense`, `quiet`).
2. **Dereverb & Isolate:** `python-audio-separator` with **Mel-Band Roformer** + **UVR-DeReverb** (mandatory for untreated rooms).
3. **Denoise / Bandwidth Rescue:** `DeepFilterNet` (MIT/Apache-2.0 — zero timbre drift for steady fan/hiss) OR `resemble-enhance` (MIT — rescues thin/reverberant mics; A/B `--denoise_only` vs full enhance to confirm no timbre shift).
4. **Deterministic FFmpeg Normalize & Trim:** High-pass at `80 Hz`, gentle peak limiting, VAD trim leaving **150–250 ms** clean head/tail margin (no hard cuts, and guards against ComfyUI's 12.5 ms crop), normalize to **`-18 to -16 LUFS`** (true peak `<= -1.5 dBFS`), clip length **6–10 seconds** (sweet spot across all zero-shot models).
5. **Hand-Verified Verbatim Transcript:** Manually verify every contraction, pause, and punctuation mark in `ref_text`.
6. **Upgrade Own Voice / Lead Cast from Zero-Shot → Few-Shot Fine-Tuning:** For *your own voice* or lead recurring characters, 1–5 min fine-tuning in **VoxCPM2 LoRA**, **Qwen3-TTS SFT**, **GPT-SoVITS v4**, or **Seed-VC FT** (or 10–30 min in **Applio RVC v2**) dramatically outperforms any 10s zero-shot clip.
7. **Use "Voice Design → Clone Lock" for Original Fictional Characters:** Generate completely original voices from text prompts with **Qwen3-TTS-1.7B-VoiceDesign** or **VoxCPM2 Voice Design** (both Apache-2.0) → pick the best 8–10s take → freeze it as that character's permanent master voice ref!

### F. Ready-to-Run Local & ComfyUI Ecosystems
- **Local Apple Silicon Mac (Zero Cloud Needed for TTS):** **`Blaizzy/mlx-audio`** (MIT) runs **Qwen3-TTS**, **VoxCPM2**, **ZONOS3-Mini**, **OmniVoice**, **MOSS-TTS**, and **LongCat-AudioDiT-1B** natively on Apple MLX with an OpenAI-compatible `/v1/audio/speech` server.
- **ComfyUI (Colab L4/A100):** **`diodiogod/TTS-Audio-Suite`** (24 engines: Qwen3-TTS, VoxCPM2, IndexTTS-2.5, CosyVoice3, MOSS-TTS, Step-Audio-EditX, plus built-in RVC training/inference and VC) or lean single-engine nodes (`DarioFT/ComfyUI-Qwen3-TTS`, `billwuhao/ComfyUI_IndexTTS`).

---

## 4. Recommended Multi-Character Voice Architectures for `platodoom-cli` (Discussion Options — No Code Yet)

| Option | Pipeline Flow | Voice Likeness (Own Voice) | Multi-Character Cast (2–3+ Voices) | Lip-Sync & Foley | Engineering Lift |
|---|---|---|---|---|---|
| **Option A (Recommended): External Open-Source Cast Voice Track → MiniMax H3 Audio-Locked / Guided Render + Pristine WAV Re-Mux** | 1. Build GCS Character Voice Bible (cleaned 6–10s WAV + verbatim `ref_text`; VoiceDesign for fictional chars; LoRA/GPT-SoVITS/RVC for own voice).<br>2. Synthesize exact per-character dialogue lines on Mac (`mlx-audio` **VoxCPM2** / **Qwen3-TTS**) or Colab (**VoxCPM2** / **IndexTTS-2.5** with `duration_factor`).<br>3. Feed assembled clip dialogue WAV into MiniMax H3 via **`audio_denoise_mask = 0` hard-lock** or **`MiniMaxH3AddGuide(audio=..., frame_idx=0)`** + verbatim `<d>` script.<br>4. Re-mux pristine 48 kHz dialogue WAV onto rendered MP4 (optionally mixing separated H3 Foley/ambience underneath). | **9.5/10** (dedicated TTS/fine-tune, zero BigVGAN voice loss) | **10/10** (unlimited speakers, zero voice swap or same-gender bleed!) | Strong lip-sync (requires verbatim `<d>` script + speaker binding); Foley can be mixed from H3 or added via SFX. | Medium (Voice Bible + TTS step + `AddGuide`/lock wiring in notebooks) |
| **Option B: MiniMax H3 Text-Only Acting First → Stem-Separate Vocals → Seed-VC / Applio RVC Swap → Remix Original Foley** | 1. Render clip in MiniMax H3 with `0` `<Audio>` refs (clean 5/5 dialogue timing + native Foley + expressive lip-sync).<br>2. Separate dry vocals vs Foley via `python-audio-separator` (Mel-Band Roformer).<br>3. Swap each speaker's vocal turn using **Seed-VC v2** (zero-shot / 2-min FT) or trained **Applio RVC v2** `.pth`.<br>4. Remix converted vocals back onto H3's untouched Foley/ambience. | **9.5/10** (with RVC `.pth` or Seed-VC FT; preserves natural acting rhythm) | **8.5/10** (clean for 1 speaker/clip; requires turn-level diarization/slicing when 2+ characters talk in one clip) | **10/10** frame-exact lip-sync + 100% preserved H3 native Foley! | Medium-High (post-render Colab/local audio pipeline + multi-speaker turn slicing) |
| **Option C: Remediate Native MiniMax H3 Ref2VA Only** | Add upload cleanup (dereverb + `-20 LUFS` + 6–10s trim + 100 ms lead pad), disable `r34l1sm` LoRA on voice clips, switch to Stock 20-step Base (`simple` scheduler, `shift_video=12 / shift_audio=3`), cap at 1 cloned voice per clip. | **5/10** (still bound by H3's DAC latent diffusion ceiling) | **2/10** (cannot fix H3's shared `audio_tag=2` slot blindness) | Native H3 lip-sync + Foley, but retains gibberish/leakage risk (`#16155`). | Low (upload cleanup + notebook profile tweak) |

### Verification Gaps Disclosed (Fail-Fast)
- **Hosted `H3-Context-IR` & `H3-Regenerate-2K`:** Closed-source MiniMax APIs; internals cannot be inspected beyond official docs.
- **Controlled Quantitative Lip-Sync Score (`LSE-C` / `LSE-D`) for H3 Audio-Lock vs `MiniMaxH3AddGuide`:** No public quantitative benchmark exists yet; recommendations above are grounded in ComfyUI's verified tensor-level code (`model_base.py`, `model.py`, `nodes_minimax_h3.py`) and real December 2026 production reports (`ComfyUI #18311`, `MiniMax-H3 #100`, `T8mars`).
- **Practical Next Step Before Coding:** Run a fast, zero-code empirical A/B test on **one 5–10s clip** using your cleaned voice in **VoxCPM2** (or **Qwen3-TTS** / **Seed-VC**) locally via `mlx-audio` on your Mac, then test feeding that generated WAV into MiniMax H3 via `MiniMaxH3AddGuide(audio=..., frame_idx=0)` vs `audio_denoise_mask=0` on Colab to hear the exact likeness and verify lip-sync before locking a functional spec.
