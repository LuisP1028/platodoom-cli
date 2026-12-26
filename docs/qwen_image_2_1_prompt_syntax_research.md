# Research Report: Qwen-Image-2.1 Prompt Syntax, Template Contracts & Native ComfyUI Integration

**Date:** 2026-12-26  
**Status:** Primary-source research complete (`DO NOT CODE YET` — zero application code modified)  
**Scope:** Exact prompt templates, tagging syntax, rewriting rules, and native ComfyUI node/cache behavior for `Qwen/Qwen-Image-2.1` (Option B).

## Primary Sources Verified

1. `QwenLM/Qwen-Image-2.1` (GitHub):
   - `README.md` — Official usage, RGBA wrapper, multi-ref editing, Prompt Rewriting, ComfyUI links.
   - `prompt_rewrite/prompts/system_prompt_t2i.txt` — Official T2I prompt specification (192 lines).
   - `prompt_rewrite/prompts/system_prompt_edit.txt` — Official Single- & Multi-Image Edit prompt specification (205 lines).
   - `prompt_rewrite/pe_core.py` — Official message construction, `<think>` parsing, JSON answer contract (`rewritten_prompt`, `wh_ratio`, `ratio_follow`).
   - `prompt_rewrite/data/t2i_example.jsonl` & `edit_example.jsonl` — Official example inputs.
2. `Qwen/Qwen-Image-2.1`, `Qwen/Qwen-Image-2.1-PE-T2I`, `Qwen/Qwen-Image-2.1-PE-I2I` (Hugging Face):
   - Official model cards and prompt enhancer usage docs.
3. `Comfy-Org/ComfyUI` (GitHub `master`):
   - `comfy/text_encoders/qwen_image21.py` — Exact `QwenImage21Tokenizer` chat template & `<imageN>` injection.
   - `comfy_extras/nodes_qwen.py` — Exact `TextEncodeQwenImage21` and `QwenImage21Cache` node implementations.
4. `Comfy-Org/workflow_templates` (GitHub `main`):
   - `templates/image_qwen_image_2_1_t2i.json` — Official ComfyUI T2I workflow + embedded Prompt Enhancer subgraph.
   - `templates/image_qwen_image_2_1_image_edit.json` — Official ComfyUI Image Edit workflow + embedded Prompt Enhancer subgraph.
5. `Comfy-Org/Qwen-Image-2.1` (Hugging Face):
   - Complete repackaged ComfyUI weight catalog (`diffusion_models/`, `text_encoders/`, `vae/`, `loras/`).
6. `huggingface/diffusers` (`main`):
   - `src/diffusers/pipelines/qwenimage21/pipeline_qwenimage21.py` — Verified template parity with ComfyUI.

---

## 1. Under-the-Hood Chat Template (Injected Automatically by ComfyUI & Diffusers)

Both ComfyUI's `QwenImage21Tokenizer` (`comfy/text_encoders/qwen_image21.py:8-25`) and `diffusers`'s `QwenImage21Pipeline` (`pipeline_qwenimage21.py:212-289`) inject the exact same Qwen3-VL wrapper around the user prompt:

### Text-to-Image (0 reference images)
```text
<|im_start|>system
Comprehend and analyze the provided prompt.<|im_end|>
<|im_start|>user
{prompt}<|im_end|>
<|im_start|>assistant
```

### Image-Conditioned / Editing (1..N reference images)
```text
<|im_start|>system
Comprehend and analyze the provided prompt.<|im_end|>
<|im_start|>user
<image1><|vision_start|><|image_pad|><|vision_end|> <image2><|vision_start|><|image_pad|><|vision_end|> ...{prompt}<|im_end|>
<|im_start|>assistant
```

- **Critical distinction from Qwen-Image 1.0:** ComfyUI's *older* `TextEncodeQwenImageEditPlus` node (`comfy_extras/nodes_qwen.py:98`) injected `Picture 1: <|vision_start|>...` for Qwen2.5-VL. **Qwen-Image 2.1 MUST use `TextEncodeQwenImage21`** (`comfy_extras/nodes_qwen.py:114-184`), which uses Qwen3-VL (`qwen3vl_8b`) and injects `<image1>`, `<image2>`, ... with **zero spaces** inside each tag.
- **RGBA dual-path handling inside `TextEncodeQwenImage21` (`nodes_qwen.py:169-174`):** Alpha is automatically composited over white for the Qwen3-VL vision encoder while the 4-channel RGBA tensor is preserved intact for `vae.encode(s)`.

---

## 2. Exact Prompt Syntax & Style Rules by Mode

Qwen-Image-2.1 treats **Text-to-Image** and **Image Editing** with **opposite prompt voices** (documented in `system_prompt_t2i.txt` and `system_prompt_edit.txt`).

### Mode A: Text-to-Image (`0` reference images) — `system_prompt_t2i.txt`
- **Voice:** Present-tense, third-person **declarative observer** reporting what is in the finished frame.
  - **NEVER** write commands (`"create"`, `"make sure"`, `"you"`).
  - **NEVER** write quality buzzwords (`"masterpiece"`, `"8K"`, `"highly detailed"`, `"award-winning"`, `"no noise"`).
  - **NEVER** put aspect ratios, resolutions, or pixel counts (`"16:9"`, `"2K"`, `"2048x2048"`) inside the prompt text — size lives exclusively in the canvas/latent dimensions.
- **Structure (single continuous English paragraph; ~400–500 words when fully expanded; multi-paragraph ONLY for multi-panel layouts):**
  1. **Opening sentence (~20 words):** Medium noun (never omitted: `photograph`, `poster`, `illustration`, `portrait`, `infographic`, etc.) + style (`realistic`, `minimalist`, `cinematic`, `3D-rendered`, etc.) + subject + background/palette.
  2. **Spatial walk:** Background/surface first, then top → body (left/center/right) → bottom (or subject walk for portraits), using 8–14 explicit positional phrases (`"In the upper-left corner"`, `"Across the lower third"`, `"Behind the left shoulder"`).
  3. **Visible text (only if wanted):** Every legible string in reading order enclosed in **straight double quotes `"..."`**, preserving original script, with font weight, color, case, and size described.
  4. **Explicit lighting sentence:** `"The lighting is ..."` (source, direction, quality, shadows/highlights).
  5. **Single closing composition sentence:** `"The overall composition ..."` covering balance, palette, style, and mood.
- **Concrete detail rules:**
  - Colors with modifiers (`deep navy`, `muted olive`, `warm terracotta`, not bare `blue`).
  - Materials/textures (`brushed metal`, `coarse linen`, `matte plastic`).
  - Enumerate exact counts as words (`three`, `five`, never `"several items"`).
  - People described by observable surface + life stage/decade (`a young adult`, `in her thirties`), not exact age numbers.
  - Objects by class (`a silver laptop`), not brand unless explicitly requested.

### Mode B: Single-Image Edit (`1` reference image) — `system_prompt_edit.txt`
- **Voice:** **Direct imperative editing instruction** — lead with the action verb (`"Change..."`, `"Replace..."`, `"Remove..."`), written from the perspective of someone holding the input image.
- **Reference tag rule:** **Do NOT use `<image1>`** when there is only 1 image. Refer to it naturally (`"the image"`, `"the person in the image"`, `"the sky"`).
- **Attribute Disentanglement (most important quality rule):**
  - Describe **concretely and at full strength** ONLY the attribute(s) being changed.
  - Name untouched elements **abstractly by role/position** in a concise preservation clause (e.g., `"keep the person's facial identity, hair, pose, clothing, and background unchanged"`).
  - **Do NOT verbally re-describe preserved faces, outfits, or backgrounds** — Qwen's official prompt guide warns that concrete descriptions of preserved elements act like generation instructions and cause identity/content drift.
- **Formatting constraints:**
  - Single continuous paragraph (no `\n`).
  - Affirmative preservation phrasing (`"keep the background unchanged"`) rather than negative prohibitions (`"do not change the background"`).
  - Readable text inside `"..."` straight double quotes.
  - **NEVER** include aspect ratio or resolution (`"16:9"`, `"2K"`, `"4K"`) inside the prompt text.
- **Language rule:**
  - Descriptive prose outside quotes: English (or Chinese if user prompt is Chinese).
  - Quoted text painted into the image: follows explicit user text/language → else dominant language of existing text in the image → else user's prompt language (monolingual unless explicitly requested).

### Mode C: Multi-Image Edit / Composition (`2..10` reference images) — `system_prompt_edit.txt` & ComfyUI `comfy_edit.json`
- **Mandatory zero-space tags:** **MUST** refer to each input slot as **`<image1>`**, **`<image2>`**, ..., **`<image10>`** (no spaces inside the tag; **NEVER** `<image 1>`, `"the first image"`, `"image A"`, or `"Picture 1"`).
- **Explicit per-image roles:**
  - Name which image is the **canvas** whose layout/framing/untargeted background survives (in ComfyUI `TextEncodeQwenImage21`, `image_1` sets the default empty latent size).
  - Explicitly state what is transferred from every other `<imageK>` individually (never lump multiple references together without identifying each tag).
  - Anchor human/product identity strictly by tag pointer (`"the person from <image2>"`) rather than verbally re-describing their facial features.
- **No-canvas group / new-scene generation:** When placing subjects from `<image1>`, `<image2>`, ... into a new scene (no canvas image), actively construct the new scene, composition, lighting, and poses while referencing each subject by its `<imageK>` tag.

### Mode D: Transparent Background (RGBA)
- **Official Qwen README wrapper:**
  ```text
  This is an RGBA image with transparency. <description>. The image has alpha channel and the background is transparent.
  ```
- **ComfyUI `image_qwen_image_2_1_t2i.json` note variant (equivalent natural phrasing):**
  ```text
  This is an RGBA format image with transparency. <description>. The image has an alpha channel and a transparent background.
  ```
- Always save output as **lossless PNG** to retain the 4th alpha channel.

### Mode E: Local / Targeted Edits (Annotations or Masks)
- Qwen-Image-2.1 has **no separate mask kwarg**. Local edits work via:
  1. Spatial phrasing on `<image1>` (or the single image),
  2. Drawing colored circles / painted annotations directly onto `<image1>` and instructing the model to edit inside each marked region and remove the markings, or
  3. Passing a separate mask image as `<image2>` and referencing both `<image1>` and `<image2>`.

---

## 3. Official Prompt Rewriting / Compilation Options

Qwen released two official fine-tuned prompt-enhancer models (`Qwen/Qwen-Image-2.1-PE-T2I` and `Qwen/Qwen-Image-2.1-PE-I2I`, Qwen3.5-VL 9B) that emit a strict JSON contract after a `<think>...</think>` reasoning block:

- **T2I JSON:** `{"rewritten_prompt": "<paragraph>", "wh_ratio": "3:2"}`
- **Edit JSON:** `{"rewritten_prompt": "<instruction>", "wh_ratio": "", "ratio_follow": "<image1>"}` (`wh_ratio` and `ratio_follow` are mutually exclusive).

Two ready-to-use architectural options exist for `platodoom films image` (no custom prompt hacks needed):
1. **In-ComfyUI Official Prompt Enhancer (`TextGenerateV2`):** ComfyUI's official `image_qwen_image_2_1_{t2i,image_edit}.json` templates already wire `TextGenerateV2` + `qwen3.5_9b_qwen_image_2.1_pe_{t2i,i2i}.int8_convrot.safetensors` (`8.82 GiB` each on `Comfy-Org/Qwen-Image-2.1`) with the verbatim `system_prompt_t2i.txt` / `system_prompt_edit.txt` embedded in the workflow. *(Trade-off: extra ~8.8–17.6 GiB download on Colab NVMe + extra GPU/CPU load step.)*
2. **Local Prompt Compiler via `agy` (matching MiniMax-H3 `{Custom Clip Builder}`):** Run Qwen's exact official `system_prompt_t2i.txt` / `system_prompt_edit.txt` locally on Mac before dispatching the ComfyUI job to Colab — zero extra 9B weights downloaded on Colab, instant preview/editable compiled prompt in the UI before spending GPU seconds, and automatic enforcement of `<image1>`..`<imageN>` (no spaces) + `wh_ratio`/`ratio_follow` canvas sizing.

---

## 4. Native ComfyUI (Option B) Architecture Findings — Why It Eliminates Custom VRAM Math

Verified directly from `Comfy-Org/ComfyUI` (`comfy_extras/nodes_qwen.py`) and `Comfy-Org/Qwen-Image-2.1`:

1. **Dynamic VRAM Offloading (`comfy.model_management`):** ComfyUI natively streams transformer, Qwen3-VL, and VAE weights across VRAM/RAM based on actual live free GPU memory — zero hand-rolled VRAM formulas needed in `platodoom-cli`.
2. **Native KV Cache Spilling to RAM (`QwenImage21Cache`, `nodes_qwen.py:194-224`):**
   - `device="auto"` (*default*): *"uses spare VRAM, then RAM. cpu (RAM) is prefetched behind compute and costs little speed."*
   - `dtype="default"` (lossless BF16) or `"int8"` (halves KV cache size at ~BF16 accuracy).
   - This eliminates the L4 22 GiB multi-reference KV-cache OOM (`6–20 GiB`) cleanly without turning off KV caching.
3. **Native Reference Sizing Control (`TextEncodeQwenImage21`, `nodes_qwen.py:130-131`):**
   - `resolution=1024`: official default (resizes each reference to ~`1024×1024` pixel area, multiple of 32).
   - `resolution=0`: keeps each reference at its own native size rounded to a multiple of 32 (avoids upscaling small references like `224×368` into `800×1312`).
4. **Repackaged Weights on `Comfy-Org/Qwen-Image-2.1`:**
   - **Full BF16:** `qwen_image_2.1_bf16.safetensors` (`13.25 GiB`) + `qwen3vl_8b_bf16.safetensors` (`16.33 GiB`) + `qwen_image_2.1_vae_bf16.safetensors` (`0.63 GiB`) = `30.21 GiB`.
   - **Official Comfy-Org INT8 (default in ComfyUI's own templates):** `qwen_image_2.1_int8_convrot.safetensors` (`6.76 GiB`) + `qwen3vl_8b_int8_convrot.safetensors` (`8.71 GiB`) + `qwen_image_2.1_vae_bf16.safetensors` (`0.63 GiB`) = `16.10 GiB` (nearly 2× smaller download & RAM footprint, fits comfortably even on L4 22 GiB!).
   - **Official Turbo / Fast LoRAs also available:** `qwen_image_2.1_turbo_bf16.safetensors` / `qwen_image_2.1_turbo_int8_convrot.safetensors` (8 steps, `cfg=1`).
5. **Recommended ComfyUI Sampling Defaults (`image_qwen_image_2_1_{t2i,image_edit}.json`):**
   - Sampler: `euler`, Scheduler: `simple`, CFG: `1.0` (only raise if supplying a non-empty `negative_prompt`), Steps: `40` (official standard checkpoint; ComfyUI templates default to `25` for speed, or `8` with Turbo).
