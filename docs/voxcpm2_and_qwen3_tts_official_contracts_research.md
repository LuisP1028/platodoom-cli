# Primary-Source Contract Research: Official `VoxCPM2` & `Qwen3-TTS` (VoiceDesign + Base) Setup, Input Schemas & Gotchas

**Date:** 2026-12-26  
**Status:** Primary-source research complete (`DO NOT CODE YET` — zero application or notebook code modified)  
**Evaluation Taxonomy:** Strictly aligned with [LANGUAGE.md](../LANGUAGE.md) (`{errors}`, `{correctness}`, `{functionality}`, `{correct required outputs}`, `{sufficient}`, `{insufficient}`) and `RULE[user_global]`  
**Primary Sources Verified Directly:**
- **VoxCPM2:** `OpenBMB/VoxCPM` (`main` @ `300e4260`, PyPI `2.0.3`), `openbmb/VoxCPM2` (HF @ `7936080b`), ReadTheDocs (`voxcpm.readthedocs.io`), GitHub Issues (`#86`, `#119`, `#123`, `#209`, `#213`, `#231`, `#234`, `#247`, `#272`, `#299`, `#321`, `#335`, `#350`, `#351`, `#357`, `#360`, `#362`, `#372`, `#386`, `#404`, `#419`, `#465`, `#468`, `#472`, `#483`, `#496`).
- **Qwen3-TTS:** `QwenLM/Qwen3-TTS` (`main` @ `022e286b`, PyPI `qwen-tts==0.1.1`), `Qwen/Qwen3-TTS-12Hz-1.7B-{VoiceDesign,Base,CustomVoice}`, `Qwen/Qwen3-TTS-12Hz-0.6B-Base`, `Qwen/Qwen3-TTS-Tokenizer-12Hz`, `Qwen/Qwen3-TTS` HF Space `app.py`, `arXiv:2601.15621v1`, Alibaba Cloud Model Studio Voice Design official docs (updated 2026-12-11), GitHub Issues/PRs (`#16`, `#25`, `#89`, `#156`, `#179`, `#198`, `#237`, `#239`, `#242`, `#294`, `#341`, `#343`, `#365`, `#371`, `#372`, `#378`, `#383`, `#386`, `#389`, `#390`, `#401`, `#406`, `#407`, `#409`, `#410`, `#411`, `#412`, `#413`, `#414`).

---

## 1. Colab GPU Setup & Cross-Model Coexistence Contract (CRITICAL)

**Verdict:** **`VoxCPM2` + `Qwen3-TTS` CAN coexist cleanly inside a single Colab GPU environment**, *strictly* if installed with the pinned recipe below. Plain `pip install voxcpm` will break `qwen-tts` and install an outdated PyPI build missing `seed` and automatic LoRA loading.

### 1.1 Hard Dependency Invariants
| Constraint | Exact Pin / Rule | Root Cause (`{errors}` prevented) |
|---|---|---|
| **Python Version** | `3.10` – `3.12` (Colab Ubuntu 24.04 fits) | `VoxCPM2` requires `>=3.10`, breaks on `3.14+` (`#176`). |
| **PyTorch** | `torch>=2.5.0,<2.16` (CUDA 12.x) | `VoxCPM2` AudioVAE decorates `snake()` with `@torch.jit.script`, which PyTorch `2.16+` removed (`#496` — hard import crash). |
| **Transformers & Accelerate** | **`transformers==4.57.3`**, **`accelerate==1.12.0`**, **`huggingface-hub<1.0,>=0.34.0`** | `qwen-tts==0.1.1` hard-pins `transformers==4.57.3` and crashes on `5.x` (`check_model_inputs` removed, `pad_token_id` AttributeError, `#237`). Audited `src/voxcpm/` only imports `LlamaTokenizerFast`, `PreTrainedTokenizer`, and `get_cosine_schedule_with_warmup` — **100% compatible with `4.57.3`**. |
| **VoxCPM Source** | **GitHub `main` (`@300e4260`) via `--no-deps`** | PyPI `voxcpm==2.0.3` is 46 commits behind `main`: missing `seed` kwarg (`#351`), missing auto-loading of `lora_config.json` (PR `#329`), missing HF repo ID resolution in fine-tune YAML. Installing with `--no-deps` prevents clobbering `transformers==4.57.3` and skips bloated/broken `gradio>=6`, `datasets>=3,<4`, `torchcodec` (`libtorchcodec` errors `#86/#119`), and `wetext`/`kaldifst` (`#386`). |
| **System Binaries** | `apt-get install -y ffmpeg libsndfile1 sox libsox-fmt-all` | `ffmpeg`/`libsndfile1` for audio I/O (`librosa`/`soundfile`); `sox` silences `qwen-tts` eager `pysox` startup warning. |
| **FlashAttention-2** | **NOT required for inference** | `VoxCPM2` uses PyTorch native SDPA (`enable_gqa=True`). `Qwen3-TTS` official HF Space uses `attn_implementation="sdpa"` (zero build time; works on T4/L4/A100). |

### 1.2 Verified Zero-Conflict Colab Install Command
```bash
apt-get -qq update && apt-get -qq install -y ffmpeg libsndfile1 sox libsox-fmt-all

# 1. Install Qwen3-TTS first (establishes transformers==4.57.3, accelerate==1.12.0, librosa, soundfile, einops, sox, onnxruntime)
pip install -q "torch>=2.5.0,<2.16" "qwen-tts==0.1.1"

# 2. Install VoxCPM2 from GitHub main with --no-deps so transformers==4.57.3 stays intact
pip install -q --no-deps "git+https://github.com/OpenBMB/VoxCPM.git@300e4260"
pip install -q "einops>=0.8.1" pydantic safetensors librosa soundfile tqdm

# 3. Optional: add ONLY if running VoxCPM2 LoRA fine-tuning in this session
pip install -q argbind "datasets>=3,<4" tensorboardX pyyaml matplotlib

# 4. Fail-fast verification gate
python3 -c "import torch, transformers, voxcpm, qwen_tts; assert transformers.__version__ == '4.57.3', transformers.__version__"
```

### 1.3 Verified Checkpoint Sizes & Colab VRAM Budgets
| Model | Disk Size (HF) | Precision | Inference Peak VRAM | Fine-Tuning VRAM |
|---|---:|---|---:|---:|
| **`openbmb/VoxCPM2`** | `4.96 GB` (`4.58 GB` bf16 + `0.38 GB` fp32 AudioVAE V2) | `bfloat16` LM + `float32` VAE | **`~6.3–8.0 GB`** | **LoRA: `~20 GB`** (verified on **L4 24 GB**, ~2–5 min for 200–500 steps); Full SFT: `~40 GB` (A100) |
| **`Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign`** | `4.52 GB` (incl. `0.68 GB` 12Hz tokenizer) | `bfloat16` (L4/A100) / `float16` (T4) | **`~5.5–7.0 GB`** | N/A |
| **`Qwen/Qwen3-TTS-12Hz-1.7B-Base`** | `4.54 GB` (incl. `0.68 GB` 12Hz tokenizer) | `bfloat16` (L4/A100) / `float16` (T4) | **`~5.5–7.0 GB`** *(batch-8 decode spikes `~9.5 GB`)* | Full SFT: `~32–40+ GB` (A100) — **upstream script broken, do NOT use unpatched** |

**Memory Discipline:** On L4 (24 GB) or T4 (16 GB), unload inactive models (`del model; gc.collect(); torch.cuda.empty_cache()`) when switching between `VoiceDesign`, `VoxCPM2`, and LoRA training. Use `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`.

---

## 2. Official `VoxCPM2` (`openbmb/VoxCPM2`) Input & API Contract

### 2.1 Loading (`src/voxcpm/core.py`)
```python
from voxcpm import VoxCPM

model = VoxCPM.from_pretrained(
    "openbmb/VoxCPM2",
    load_denoiser=False,   # CRITICAL: default is True -> triggers slow China ModelScope ZipEnhancer download!
    optimize=True,         # torch.compile CUDA Graphs on CUDA (use False if running multithreaded or hitting #209)
    # lora_weights_path="/path/to/lora_dir/latest",  # main auto-reads lora_config.json!
)
```

### 2.2 Exact `generate()` Input Contract & All 3 Modes
**There is NO separate `instruct` or `control` kwarg.** Control descriptions are prepended inline inside `text` wrapped in ASCII parentheses `(...)` (strip any nested `()（）` from inside the description first):
```python
control_clean = re.sub(r"[()（）]", "", control).strip()
final_text = f"({control_clean}){target_text}" if control_clean else target_text
```

| Mode | Exact Call Signature | Control `(...)` Allowed? | When to Use |
|---|---|---|---|
| **1. Voice Design** *(Text → New Voice)* | `model.generate(text="(desc)Target text", normalize=False, seed=42)` | **YES** | Inventing a new character voice from text (Identity + Texture + Delivery formula). |
| **2. Controllable Cloning** *(Ref Audio + Mood/Acting, NO transcript)* | `model.generate(text="(angry, slightly faster)Target text", reference_wav_path="char.wav", normalize=False, seed=42)` | **YES** (delivery/mood only — not gender/identity swap) | Speaking lines in a character's voice while steering emotion, speed, or whispering. |
| **3. Ultimate Cloning** *(Max Voice Likeness — Ref Audio + Exact Transcript)* | `model.generate(text="Target text", reference_wav_path="char.wav", prompt_wav_path="char.wav", prompt_text="Exact transcript of char.wav.", normalize=False, seed=42)` | **STRICTLY FORBIDDEN!** | Highest speaker fidelity & voice consistency (passes the SAME clean WAV to both `reference_wav_path` and `prompt_wav_path`). |

**Mandatory Prompting & Code Rules (Preventing Verified `{errors}`):**
1. **NEVER combine `(control)` with `prompt_wav_path` + `prompt_text`:** Internally `voxcpm2.py` concatenates `prompt_text + target_text`, landing `(control)` mid-string so the model **reads the control instruction aloud verbatim** (`#360`, `#465`). Python API does NOT raise an error—our wrapper MUST enforce this fail-fast.
2. **Keep `normalize=False` whenever using `(control)`, inline tags, or phonemes:** `TextNormalizer` runs on the full string including `(...)`, mangling numbers inside `(control)` (`"30s"` → `"thirty s"`). Normalize `target_text` *before* prepending `(control)` if normalization is ever desired.
3. **Inline Non-Verbal Tags (exact casing, use sparingly):** `[laughing]`, `[sigh]`, `[Uhm]`, `[Shh]`, `[Question-ah]`, `[Question-ei]`, `[Question-en]`, `[Question-oh]`, `[Surprise-wa]`, `[Surprise-yo]`, `[Dissatisfaction-hnn]`.
4. **Phoneme Override (`normalize=False`):** English CMUDict `{HH AH0 L OW1}`, Chinese pinyin `{ni3}{hao3}`.
5. **Multilingual (30 langs):** No language tag needed; write clean target text directly.
6. **Batch Prompt Caching:** For rendering multiple lines for the same character, call `cache = model.tts_model.build_prompt_cache(...)` once and invoke `model.tts_model.generate_with_prompt_cache(target_text=..., prompt_cache=cache, ...)`.
7. **Short Segments Only:** Keep each call to **1–3 sentences** (`#234`, `#372` long-text distortion/screeching) and avoid isolated single words `< 1s` (`#357`).

### 2.3 Audio I/O & Inference Knobs
- **Input Reference Audio:** Any format readable by `librosa`/`soundfile`/`ffmpeg`; auto-resampled internally to **`16,000 Hz` mono**. Recommended: **5–15 seconds** (official range 5–30s), noise-free, single-speaker, trailing silence manually trimmed to **`< 0.5s`** (auto VAD trim is OFF by default since v2.0.1).
- **Output Audio:** 1-D `float32` NumPy array at **`48,000 Hz`** (`model.tts_model.sample_rate == 48000`; `6.25 Hz` LM rate = `160 ms`/patch).
- **Core Knobs:** `cfg_value=2.0` (recommended `1.5–2.0`; lower `1.5–1.6` reduces distortion), `inference_timesteps=10` (10 default; `15–25` for max detail), `retry_badcase=True`, `retry_badcase_max_times=3`, `retry_badcase_ratio_threshold=6.0`, `seed=<int>` (`main` only; winning seed saved in `model.tts_model.last_successful_seed`).

### 2.4 Official VoxCPM2 LoRA Fine-Tuning Contract (Own-Voice High-Accuracy Lock)
- **Dataset Manifest (`train.jsonl` + small `val.jsonl` for early stopping):**
  ```json
  {"audio": "clips/utt_001.wav", "text": "Sentence-cased exact transcript.", "duration": 6.4}
  {"audio": "clips/utt_002.wav", "text": "Another clean sentence.", "ref_audio": "clips/utt_001.wav", "duration": 5.1, "ref_duration": 6.4}
  ```
  - **Data volume:** **5–10 minutes** of clean speech (`5–50` clips of `3–30s` each; trim trailing silence **`< 0.5s`** to prevent runaway loops; sentence-cased exact transcripts, NEVER ALL-CAPS).
  - Include `ref_audio` on **30–50%** of rows to preserve reference-cloning flexibility alongside the trained voice.
- **Critical YAML Settings (`conf/voxcpm_v2/voxcpm_finetune_lora.yaml`):**
  - `pretrained_path: openbmb/VoxCPM2` (works on `main`), **`sample_rate: 16000`** (**MUST be 16000**, NOT 48000 — encoder rate assertion!), `out_sample_rate: 48000`.
  - `batch_size: 2`, `grad_accum_steps: 8` (fits **Colab L4 24 GB**, `~20 GB` VRAM), `learning_rate: 0.0001`, `lora: {enable_lm: true, enable_dit: true, enable_proj: false, r: 32, alpha: 32, dropout: 0.0}`.
  - **Stop early (1–3 epochs / ~200–500 steps; ~2–5 min on L4 24 GB):** Overtraining makes the model ignore prompt text! Validate every `50–100` steps.
- **Hot-Swapping Character LoRAs at Inference (Zero Base Reload!):**
  ```python
  loaded, skipped = model.load_lora("/content/loras/my_voice/latest")
  assert skipped == []
  model.set_lora_enabled(True)   # speak in custom voice
  model.set_lora_enabled(False)  # instantly revert to base VoxCPM2 for other characters
  ```

---

## 3. Official `Qwen3-TTS` (`VoiceDesign` + `Base`) Input & API Contract

### 3.1 Loading (`qwen_tts`)
```python
import torch
from qwen_tts import Qwen3TTSModel

# IMPORTANT: Set HF_HOME / HF_HUB_CACHE env vars instead of cache_dir=... (broken upstream in #389!)
design_model = Qwen3TTSModel.from_pretrained(
    "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign",
    device_map="cuda:0",
    dtype=torch.bfloat16,         # use torch.float16 on T4
    attn_implementation="sdpa",   # zero flash-attn compile needed; matches official HF Space
)
```

### 3.2 Mode 1 — `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign` (Text → Character Voice)
```python
wavs, sr = design_model.generate_voice_design(
    text="Stand back, mortal—this blade hasn't missed since the third crusade!",
    language="English",           # explicit language recommended; valid: Auto, Chinese, English, French, German, Italian, Japanese, Korean, Portuguese, Russian, Spanish
    instruct="Male, 45 years old, deep gravelly baritone, booming heroic cadence, slight metallic resonance, medium pace, confident without laughing.",
    max_new_tokens=2048,          # cap at 2048 (~163.8s) to prevent runaway loops (checkpoint default is 8192)
)
# Returns (List[np.ndarray float32 1-D], sr=24000)
```
- **Official 5-Part Voice Design Formula (Alibaba Cloud Model Studio & Paper §3.3):**
  1. **Specific:** Concrete acoustic words (`deep`, `crisp`, `raspy`, `relatively fast`), never vague praise (`nice`, `pleasant`).
  2. **Multidimensional:** Combine **Gender + Age + Pitch + Speech Rate + Emotion + Timbre + Role/Use Case**.
  3. **Objective:** Physical vocal qualities, not subjective opinions.
  4. **Original:** Never ask for celebrity/actor names.
  5. **Concise:** ≤ 500 characters, English or Chinese. Use explicit negative phrasing (e.g., `"without laughing"`) to suppress unwanted spontaneous laughter (`#16`).
- **CRITICAL Non-Determinism Rule:** Official docs warn that running `VoiceDesign` twice with the exact same `instruct` generates **different voice identities**. **Never call `VoiceDesign` directly for every line of an episode.** Generate 2–3 preview takes → pick the winner → save that 6–10s clip + exact `ref_text` as the character's locked master reference!

### 3.3 Mode 2 — Handoff to `VoxCPM2` OR `Qwen3-TTS-12Hz-1.7B-Base`
Once `VoiceDesign` outputs a winning `(wavs[0], 24000)` clip + exact `ref_text`, you can lock and reuse it in **either** engine:
- **Path A (Recommended Unified Speaker — Hand off straight to `VoxCPM2`):** Save `char_voice.wav` (24 kHz → `VoxCPM2` auto-resamples to 16 kHz and synthesizes at **48 kHz**!) + `ref_text`, giving you **both** Controllable Cloning (`(mood)` steering!) AND Ultimate Cloning in one model.
- **Path B (Native `Qwen3-TTS-12Hz-1.7B-Base` Cached Prompt):**
  ```python
  # Always pass 1-D mono float32 (stereo tuple crashes with TypeError — PR #412!)
  prompt_items = base_model.create_voice_clone_prompt(
      ref_audio=(ref_wav_1d_mono, 24000),   # or local path "char_voice.wav"
      ref_text=ref_text,
      x_vector_only_mode=False,             # ICL mode = far higher quality
  )
  # Persist to disk (official demo.py pattern):
  torch.save({"items": [dataclasses.asdict(it) for it in prompt_items]}, "char_prompt.pt")

  # Reuse across unlimited lines (MUST pass List[VoiceClonePromptItem], NEVER raw dict — crashes in ICL mode!):
  wavs, sr = base_model.generate_voice_clone(
      text=["Line one.", "Line two."],
      language=["English", "English"],
      voice_clone_prompt=prompt_items,
      max_new_tokens=2048,
  )
  ```
- **Hard Capability Boundaries Confirmed in Source Code:**
  - **`1.7B-Base` does NOT support `instruct`:** `generate_voice_clone` has no `instruct` parameter and silently ignores it if passed via `**kwargs` (confirmed by maintainer `@wangxiongts` in Issue `#25`).
  - **Do NOT use `Qwen3-TTS` upstream SFT (`finetuning/sft_12hz.py`) unpatched:** As of Dec 2026, `main` ships with triple causal-loss double-shifting (`#371`, `#179` → progressively sped-up gibberish), missing `text_projection` (`#198` → crashes `0.6B` & corrupts `1.7B`), hardcoded `flash_attention_2` (`#372`), and destroys `speaker_encoder` while requiring 32–40+ GB A100 VRAM. **Use `VoxCPM2` LoRA for own-voice fine-tuning instead!**
  - **Input Hygiene:** Always pass 1-D mono `float32` for `(wav, sr)` tuples (PR `#412`), prefix base64 with `data:audio/wav;base64,` (PR `#413`), keep `ref_audio` clean and ending on a sentence boundary to avoid ICL tail-echo (`#341`), and chunk long text to 1–3 sentences (`#239`).

---

## 4. Recommended Locked-In Architecture Summary (Zero Bloat, Zero Dependency Conflicts)

1. **Voice Creation (Text → Character Voice):** Offer **`VoxCPM2` Voice Design** (48 kHz, fast, already loaded) AND **`Qwen3-TTS-12Hz-1.7B-VoiceDesign`** (dedicated `instruct` voice designer for extra cartoon/stylized cast variety) → audition 2–3 short takes → save the winning **6–10s WAV + exact `ref_text`** to GCS `refs/voices/`.
2. **Voice Synthesis & Acting (Per-Clip Dialogue Lines):** Run **`VoxCPM2`** as the primary workhorse (48 kHz studio output, `load_denoiser=False`, `normalize=False`, short 1–3 sentence lines):
   - **Ultimate Cloning** (`reference_wav_path` + `prompt_wav_path` + exact `prompt_text`, zero `(control)` prefix) for maximum voice consistency.
   - **Controllable Cloning** (`reference_wav_path` only + `(mood/pace)` prefix) when explicit acting direction (whispering, yelling, frantic) is needed.
   - *(Optional)* `Qwen3-TTS-12Hz-1.7B-Base` cached `VoiceClonePromptItem` if an operator prefers Qwen3-TTS's exact timbre on a VoiceDesign character.
3. **Own-Voice High-Accuracy Lock:** Clean uploaded 5–10 min recordings (`python-audio-separator` dereverb + `DeepFilterNet` + `FFmpeg` trim `< 0.5s` tail silence, 16 kHz mono WAVs + sentence-cased JSONL) → train a **`VoxCPM2` LoRA** in ~2–5 minutes on Colab L4 (24 GB) → store `lora_weights.safetensors` + `lora_config.json` in GCS `refs/voices/<voice>/lora/` and hot-swap it in memory with `model.load_lora()` / `model.set_lora_enabled()`.
4. **MiniMax H3 Video Integration:** Feed the pre-generated, duration-checked clip dialogue WAV into MiniMax H3 via native fixed-audio guide / audio-lock (`MiniMaxH3AddGuide(audio=..., frame_idx=0)` or `audio_denoise_mask = 0`) + verbatim `<d>[Language] ...</d>` script, then mux pristine 48 kHz dialogue cleanly onto the final MP4.
