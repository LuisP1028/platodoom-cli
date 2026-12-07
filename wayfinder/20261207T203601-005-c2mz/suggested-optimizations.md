# Cross-Domain Performance & Efficiency Optimizations — Functional Specification 006

**Run ID:** `20261207T203601-005-c2mz`  
**Author:** `optimization-planner`  
**Scope:** Qwen4 35B-A3B MoE (`qwen4-35b-official`, `qwen4-cyberfrost-35b`, `qwen4-obliteratus-35b`), Isolated Colab Runtime (`/opt/vllm-qwen4-venv`), Hybrid QSA+GDN Memory Accounting, and Universal `Vision? [y/N]:` Flow  
**Note:** Pragmatic, bottleneck-driven baseline recommendations grounded in live codebase inspection; not a rigid SSOT.

---

## 1. Bottleneck & Optimization Overview Matrix

| ID | Optimization | Domain | Target Files / Symbols | Primary Bottleneck Addressed | Tradeoff / Guardrail |
|---|---|---|---|---|---|
| **O1** | Single-pass safetensors header + index scan for PLE & `mtp.*` | Algorithmic & Memory | `platodoom/catalog.py` (`inspect_local_checkpoint_footprint_gib`), `curation/colab_server.py` (`build_vllm_serve_args`, L964) | Eliminates redundant `config.json` reads, full-glob shard rescans, and separate `mtp.*` scans (stays `<= 15 ms` vs `50 ms` cap) | Relies on `model.safetensors.index.json` `weight_map` when present; falls back to single shard-header pass |
| **O2** | First-principles `qwen4_moe` QSA + GDN + `nvfp4` KV memory model | Algorithmic & Memory | `platodoom/catalog.py` (`estimate_model_kv_and_state_footprint`), `curation/colab_server.py` (`compute_physical_vllm_memory_budget`) | Prevents 4× `nvfp4` KV overestimate & `qwen3_5` `aligned_block_gib` inflation (`~24.8 GiB` vs true `~6.06 GiB/1M seq`) that would clamp `1M` context on `G4` BF16 | Separate `qwen4_moe` branch keeps `qwen3_5` `mamba_cache_mode='align'` math untouched |
| **O3** | O(1) `/proc/meminfo` `MemAvailable` host-RAM gate for PLE offload | Algorithmic & Memory | `curation/colab_server.py` (`_default_spawn_vllm_process_slot`, `build_vllm_serve_args`) | Prevents Linux OOM-killer crash mid-load on `20.5–41.0 GB` host-RAM PLE tables | Must use `MemAvailable` (includes reclaimable page cache after 60–114 GB download), never `MemFree` |
| **O4** | Precision-aware LRU disk pruning & evict-before-stage fallback | Data Throughput & Storage | `curation/colab_server.py` (`switch_model` L6281–6350, `_prune_model_cache_lru`) | Fixes hardcoded `weights_q4_gb` (`6.0 GB`) disk check and `60 GB + 112 GB` `ENOSPC` collision on `200–235 GB` Colab disk | Evicting active slot before downloading `BF16` trades hot-swap rollback safety for disk feasibility |
| **O5** | Fix cross-venv `fastsafetensors` detection & raise download concurrency | Data Throughput & I/O | `curation/colab_server.py` (`build_vllm_serve_args` L3669, `stage_checkpoint_to_disk` L2918) | System Python `find_spec("fastsafetensors")` falsely returns `None` even when installed in `/opt/vllm*-venv` | Gate `fastsafetensors` on target venv compatibility with Qwen4 PLE offload; use `max_workers=12..16` + `HF_XET_HIGH_PERFORMANCE=1` |
| **O6** | Automatic checkpoint-aware MTP speculative decoding (`k=3`) | Serving Throughput | `curation/colab_server.py` (`build_vllm_serve_args` L3599, L3881) | `enable_speculative` currently defaults `False` and is never passed by spawner, leaving ~1.8–2.5× decode speedup off | Enable only when `mtp.*` tensors exist (`qwen4-35b-official`, `qwen4-cyberfrost-35b`), `agent_count <= 8`, and KV headroom permits |
| **O7** | `nvfp4` pre-quant recognition + tier-native `nvfp4`/`fp8` KV cache | Fidelity & Scaling | `curation/colab_server.py` (`build_vllm_serve_args` L3683, L3725), `platodoom/catalog.py` | Prevents `nvfp4` from falling into `bitsandbytes`/`fp8` re-quant path; yields ~3.6× KV savings on `H100`/`G4` | Automatically falls back to `kv_cache_dtype="auto"` (`bfloat16`) on `A100-80GB` (`sm_80`) |
| **O8** | Unclamped `1M` context & `max_output_tokens` propagation | Fidelity & Scaling | `platodoom/session.py` (`classify_model_family`), `scripts/omp_qwen_adapter.py`, `curation/colab_server.py` | Prevents fallback to `16K`/`32K` client windows on `qwen4_moe` | Honors live `/v1/models` `max_model_len` cleanly |
| **O9** | Conditional single-venv Cell 1 + sentinel stamp + fail-fast import check | Work Elimination | `scripts/provision_colab_serving.py` (`_build_cell1_setup_code` L2141) | Saves `60–120 s` & `~12 GB` disk on Qwen4 initial boot; `0 s` impact on non-Qwen4; catches broken wheels before 114 GB download | Defers `/opt/vllm-venv` install on Qwen4-only boots until a cross-generation `/model` swap requires it |
| **O10** | Unified `gguf/*` & non-serving artifact ignore patterns | Work Elimination | `platodoom/catalog.py` (`resolve_download_ignore_patterns`), `scripts/provision_colab_serving.py` (L2082), `curation/colab_server.py` (L1076) | Eliminates `94.6 GB` redundant GGUF download on `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED` | Must strictly preserve `*.py`, `tiktoken.model`, `chat_template.jinja`, `tokenizer-compat/`, configs, and safetensors |
| **O11** | O(1) in-memory `Vision? [y/N]:` gate & zero-extra-RTT warm attach | Work Elimination | `platodoom/cli.py`, `platodoom/repl.py`, `platodoom/session.py` | Guarantees `<= 50 ms` interactive render and `0 ms` skip in non-TTY / text-only / warm-attach flows | Reads `vision` / `input_modalities` directly from existing `/v1/models` probe (`scripts/provision_colab_serving.py:733`) |
| **O12** | `--disable-flashinfer-autotune` & cross-generation hot-swap lifecycle | Serving Topology | `curation/colab_server.py` (`build_vllm_serve_args`, `switch_model`) | Avoids `60–180 s` FlashInfer JIT autotune stalls on `H100`/`G4` cold boot and ensures clean `0.33.0 <-> Qwen4` switching | Terminates old `vllm serve` process group before launching target venv binary |

---

## 2. Algorithmic & Memory Efficiency

### O1. Single-Pass Safetensors Header + Index Inspection (`<= 15 ms`) & Combined PLE/MTP Detection
- **Observed Bottleneck:**
  - In `curation/colab_server.py:3614-3617`, `build_vllm_serve_args` globs `ckpt_path.glob("*.safetensors")` and parses `config.json`, then calls `inspect_local_checkpoint_footprint_gib(ckpt_path, ...)` (`platodoom/catalog.py:5136`, mirrored at `curation/colab_server.py:964`), which re-reads `config.json` (`L5162`), parses `model.safetensors.index.json` (`L5178`), and reads every shard's JSON header (`_read_safetensors_header_tensor_bytes`, `L5104`).
  - Furthermore, the standalone fallback in `curation/colab_server.py:997` skips `model.safetensors.index.json` completely and does an unindexed `cp.glob("*.safetensors")`, and neither implementation yet isolates `*ple_embedding.ngram_embedding*` tensors or detects `mtp.*` tensors. Adding a separate scan for `mtp.*` tensors (mandatory for `qwen4-obliteratus-35b`, which declares `mtp_num_hidden_layers: 1` in `config.json` while shipping `0` `mtp.*` weights) would double I/O over 16–32 shard headers.
- **Optimization:**
  1. **Unified Single-Pass Header Tuple:** Extend `_read_safetensors_header_tensor_bytes` to return `(total_bytes, non_lm_bytes, ple_bytes, has_mtp_tensor)` in one dictionary pass per shard header (`for t_name, meta in hdr_obj.items()`). Normalize `t_low = t_name.lower()` once per tensor key.
  2. **Index `weight_map` Fast-Path for MTP:** When `model.safetensors.index.json` is present, check `has_mtp_weights = any(k.lower().startswith(("mtp.", "model.mtp.")) for k in weight_map)` in O(N_tensors) memory (~1–2 ms) during the exact same `json.loads(index_file)` already performed by `inspect_local_checkpoint_footprint_gib`.
  3. **Pass Pre-Parsed `config.json` & Reuse Footprint Dict:** Allow `inspect_local_checkpoint_footprint_gib(..., parsed_config=meta)` so `build_vllm_serve_args` does not parse `config.json` twice, and read `has_mtp_weights` + `offloaded_ple_host_ram_gib` directly from the returned `local_fp` dict.
- **Expected Impact:** Keeps total local checkpoint inspection at `~5–15 ms` for 32-shard BF16 checkpoints (`> 3×` under the `50 ms` Spec 006 §6 budget) with zero redundant file opens.

### O2. First-Principles `qwen4_moe` Hybrid KV + Linear-State Memory Solver
- **Observed Bottleneck:**
  - `estimate_model_kv_and_state_footprint` (`platodoom/catalog.py:5307`) computes `elem_bytes = 1.0 if (kv_dtype_norm.startswith("fp8") and not is_mla) else 2.0`. Passing `kv_cache_dtype="nvfp4"` falls through to `elem_bytes = 2.0` (`bfloat16`), **overestimating Qwen4 KV cache bytes per token by ~4×** (`~24.5 GiB` per 1M sequence instead of `~6.0 GiB`).
  - Worse, `compute_physical_vllm_memory_budget` (`curation/colab_server.py:3434,3450-3455,3467-3480`) uses `qwen3_5`'s `mamba_cache_mode='align'` uniform block formula (`(n_full + n_linear) * aligned_page_bytes`). Because Qwen4 has 30 GDN layers (`~61.4 MiB/seq` total = `~2.05 MiB/layer`) and 10 QSA layers with `nvfp4` KV + 4×-compressed `fp8` indexer KV (`~640 B/tok/layer`), `unified_aligned_block_bytes` under the naive `qwen3_5` formula becomes `40 * 2.05 MiB ≈ 82 MiB` per `~3,392`-token block. Multiplying `blocks_for_req_len * aligned_block_gib` (`310 * 0.080 GiB = 24.8 GiB`) **over-allocates single-sequence 1M context memory by ~4×**, which would either fail `G4` BF16 (`~15.5–17 GiB` free VRAM) or falsely clamp `max_model_len` down from `1M` to `~512K`!
- **Optimization:**
  1. **Add `nvfp4` KV Element Sizing:** In `estimate_model_kv_and_state_footprint`, recognize `nvfp4` (`0.5` bytes/elem main KV) + `qwen4_moe` QSA indexer KV (`fp8` 4×-compressed: `~0.25` × QSA main KV or explicit head/index term), matching Qwen4's physical `~6.0 GiB` per 1M-token sequence on `H100`/`G4` and `~21–24 GiB` (`bfloat16` `auto`) on `A100-80GB`.
  2. **Separate `qwen4_moe` Block/Sequence Sizing in `compute_physical_vllm_memory_budget`:** For `qwen4_moe`, compute `single_seq_full_gib = kv_gb_per_seq_at_max_len + gdn_gb_per_seq` (`~6.06 GiB` at `1M` in `nvfp4`) rather than inflating all 40 layers by `qwen3_5` aligned Mamba blocks, and cap `profiling_kv_gib` for `qwen4_moe` to realistic startup profiling blocks (`~1.5–2.5 GiB`) so `G4` BF16 (`>= 15.5 GiB` free VRAM) clears `compile_required_headroom_gib` cleanly without unnecessary `--enforce-eager` slowdown.
- **Tradeoff:** Preserves `qwen3_5` alignment math untouched while preventing artificial context clamping and CUDA Graph disabling on Qwen4.

### O3. O(1) `/proc/meminfo` `MemAvailable` Host-RAM Pre-Flight for PLE Offload
- **Observed Bottleneck:** Neither `curation/colab_server.py` nor `platodoom/catalog.py` currently reads `/proc/meminfo` (confirmed via repo-wide search). Because Qwen4 offloads `~20.5 GB` (`FP8`/`NVFP4`) or `~41.0 GB` (`BF16`) of PLE N-gram tensors to host RAM, an undersized VM would suffer a silent Linux OOM-killer crash minutes into weight loading.
- **Optimization:** Add an O(1) `< 1 ms` `/proc/meminfo` parser in `curation/colab_server.py` before spawning `vllm serve` (and in preflight):
  - Validate **`MemTotal`** against the VM floor (`>= 28 GiB` for `FP8`/`NVFP4`; `>= 48 GiB` for `BF16`).
  - Validate **`MemAvailable`** (NOT `MemFree`, because downloading 60–114 GB of safetensors immediately fills clean, reclaimable Linux page cache!) against `offloaded_ple_host_ram_gib + 6.0 GiB` runtime headroom.
  - Fail fast with an actionable diagnostic naming exact `MemTotal` / `MemAvailable` vs required PLE offload GiB.

---

## 3. Data-Intensive Throughput & Concurrency

### O4. Precision-Aware LRU Disk Pruning & Evict-Before-Download Fallback on Hot-Swap
- **Observed Bottleneck:**
  - `curation/colab_server.py:6281` computes required disk space using `weights_q4_gb` (falling back to `6.0 GB` if absent!).
  - `switch_model` (`L6285`, `L6311`, `L6350`) protects the active model directory from LRU pruning and stages the new checkpoint **before** evicting the running model. On a `200–235 GB` Colab `/content` disk (`~12 GB` `/opt/vllm-qwen4-venv` + `~12 GB` `/opt/vllm-venv` + `~60 GB` active `FP8` model + `~112 GB` incoming `qwen4-obliteratus-35b` `BF16` = `~196 GB` + OS), `6.0 GB` triggers zero LRU pruning, causing `ENOSPC` mid-download!
- **Optimization:**
  1. Resolve `req_gb` in `switch_model` from the **target precision's on-disk safetensors footprint** (`~63 GB` FP8, `~49 GB` NVFP4, `~116 GB` BF16) plus `8.0 GB` download/extraction headroom.
  2. Prune stale `.cache/huggingface/download` temp artifacts inside `cache_root` prior to `disk_usage` checks.
  3. **Evict-Before-Download Fallback when Disk Is Tight:** If `_prune_model_cache_lru(..., protected_dirs=active_dirs)` still reports insufficient free space AND evicting the active non-protected checkpoint would satisfy `req_gb`, evict the active `vllm serve` process group (`_evict_loaded_model()`), delete the old inactive checkpoint dir on disk, and then download the new `112–114 GB` checkpoint.
- **Tradeoff:** Preserves "stage-before-evict" zero-downtime safety whenever disk headroom is sufficient, while preventing guaranteed `ENOSPC` crashes on `BF16` hot-swaps inside Colab's `~200–235 GB` volume.

### O5. Fix Cross-Venv `fastsafetensors` Detection & Maximize HF Shard Concurrency
- **Observed Bottleneck:**
  - `build_vllm_serve_args` (`curation/colab_server.py:3669`) runs `importlib.util.find_spec("fastsafetensors")` in the **Colab notebook/system Python**, whereas `fastsafetensors` is installed inside `/opt/vllm-venv` (and `/opt/vllm-qwen4-venv`). Unless `PLATODOOM_ENABLE_FASTSAFETENSORS=1` is explicitly exported, `has_fst` resolves to `False`, forcing slower default shard loading across `60–114 GB` checkpoints.
  - `stage_checkpoint_to_disk` (`curation/colab_server.py:2918`) calls `snapshot_download(...)` without `max_workers` and without setting `HF_XET_HIGH_PERFORMANCE=1`.
- **Optimization:**
  1. Determine `fastsafetensors` availability by probing the **target `vllm_bin` Python** (cached once per `vllm_bin` path) or setting `PLATODOOM_ENABLE_FASTSAFETENSORS=1` in Cell 1; for `qwen4_moe`, verify whether upstream `fastsafetensors` supports PLE CPU-offloaded tensors cleanly (if not, default `--load-format auto` for Qwen4 while keeping `fastsafetensors` for supported models).
  2. In `stage_checkpoint_to_disk` (`curation/colab_server.py:2909-2923`) and Cell 3 (`scripts/provision_colab_serving.py:2089`), ensure `HF_HUB_ENABLE_HF_TRANSFER=1`, `HF_XET_HIGH_PERFORMANCE=1`, and `max_workers=12` (up from `8` / default) to saturate Colab Pro+ network bandwidth across 16–32 shards.

### O6. Automatic Checkpoint-Aware MTP Speculative Decoding (`num_speculative_tokens: 3`)
- **Observed Bottleneck:** `build_vllm_serve_args` (`curation/colab_server.py:3599,3881`) defaults `enable_speculative: bool = False`, and `_default_spawn_vllm_process_slot` (`L4384`) never passes `enable_speculative=True`. Thus Qwen4's native Multi-Token Prediction (`mtp.*`), which delivers ~1.8–2.5× interactive decode speedups on MoE active-3.8B models, would remain dormant.
- **Optimization:**
  - Default Qwen4 speculative decoding **ON** when all four conditions hold: (a) `local_fp["has_mtp_weights"]` is `True` (from O1; automatically `False` for `qwen4-obliteratus-35b` and whenever `mtp.*` is absent), (b) `int(agent_count) <= 8` (speculative verification loses efficiency at high batch concurrency), (c) remaining KV headroom stays above safety floor (`net_kv_pool_gib >= 8.0`), and (d) `enable_vlm` is compatible (or follow vLLM upstream Qwen4 MTP recipe).
  - Emit `--speculative-config '{"method":"mtp","num_speculative_tokens":3}'` (with index sharing per upstream Qwen4 recipe).

---

## 4. Fidelity & Representation Scaling

### O7. Tier-Native `nvfp4` KV Cache + `NVFP4` Pre-Quant Recognition & Vision Encoder Stripping
- **Observed Bottleneck:**
  - `curation/colab_server.py:3683` omits `"nvfp4"` and `"modelopt"` from `is_prequant`. `Blackfrost-AI/Cyber-Frost-35B-NVFP4` would fall into the `else` branch (`L3699`) and risk being launched with `--quantization bitsandbytes` or `--quantization fp8`!
  - `curation/colab_server.py:3725` hardcodes `kv_cache_dtype = "fp8"` for `cc_int >= 89`.
- **Optimization:**
  - Add `"nvfp4"`, `"fp4"`, and `"modelopt"` to `is_prequant` so `Blackfrost-AI/Cyber-Frost-35B-NVFP4` launches natively on `G4` (`sm_120`) with zero extra quantization flags.
  - For `qwen4_moe`: set `--kv-cache-dtype nvfp4` + `--attention-config.indexer_kv_dtype fp8` on `H100` (`sm_90`) and `G4` (`sm_120`) (~3.6× KV savings vs BF16, `~6.0 GiB` per 1M sequence), and fall back cleanly to `--kv-cache-dtype auto` (`bfloat16`) on `A100-80GB` (`sm_80`, since QSA NVFP4 KV requires `sm >= 8.9`).
  - Keep Vision **OFF** (`--language-model-only`) by default (`Vision? [y/N]:` defaults to `N`), saving `~1–2 GiB` of ViT weights + multimodal activation buffers until explicitly requested.

### O8. Full `1M` Context & Output Budget Propagation
- Update `platodoom/session.py:classify_model_family` (`L359+`), `platodoom/catalog.py:resolve_vllm_model_parser_spec` (`L5446+`), `scripts/omp_qwen_adapter.py`, and `curation/colab_server.py:_slot_model_capabilities` (`L7549+`) for `qwen4_moe` (`reasoning_parser="qwen4"`, `tool_call_parser="qwen4"`, `supports_enable_thinking=True`) so live `/v1/models` `1,048,576` context windows flow end-to-end without falling back to `16K`/`32K`.

---

## 5. Work Elimination

### O9. Conditional Single-Venv Cell 1 + Sentinel Stamp + Early Import Gate
- **Observed Bottleneck:** `_build_cell1_setup_code` (`scripts/provision_colab_serving.py:2230-2248`) unconditionally installs `/opt/vllm-venv` (`vllm==0.33.0`) + `vllm download-kernels`. Installing `/opt/vllm-venv` when a user boots Qwen4 wastes `~60–120 s` and `~12 GB` of ephemeral disk!
- **Optimization:**
  1. **Model-Aware Cell 1 Branching:** When `effective_model` is non-Qwen4, run the existing `/opt/vllm-venv` path untouched (`0 s` extra work, `0` Qwen4 downloads). When `effective_model` is Qwen4, **skip `/opt/vllm-venv` completely** and install ONLY `/opt/vllm-qwen4-venv` (pinned Qwen4 vLLM wheel + `transformers>=5.27.0` + `tiktoken` + `ninja`, `pillow`, `hf_transfer`, `fastsafetensors`), deferring `/opt/vllm-venv` to on-demand hot-swap only if the user later runs `/model` to a non-Qwen4 model.
  2. **O(1) Sentinel Stamp (`< 5 ms` Re-Entry):** Write `/opt/vllm-qwen4-venv/.platodoom_qwen4_ready.json` (recording pinned wheel spec & package versions) after verifying `/opt/vllm-qwen4-venv/bin/python -c "import vllm, transformers, tiktoken"` succeeds (`< 1 s`). Subsequent hot-swaps or cell re-runs validate the sentinel in `< 5 ms` instead of repeating `uv pip install`.
  3. **Fail-Fast Before Cell 3:** Verifying `vllm` + `tiktoken` + `transformers >= 5.27.0` inside Cell 1 prevents wasting 2–4 minutes downloading 60–114 GB of weights in Cell 3 if a nightly wheel or ABI breaks.

### O10. Unified Download Ignore Patterns (`94.6 GB` GGUF Elimination)
- Synchronize `resolve_download_ignore_patterns` across `platodoom/catalog.py:5843`, `scripts/provision_colab_serving.py:2082`, and `curation/colab_server.py:1076`:
  - Always exclude `["*.gguf", "gguf/*", "*.bin", "original/*", "*.msgpack", "*.h5", "*.pth", "consolidated*"]` for non-GGUF / Qwen4 checkpoints (eliminating `94.6 GB` of bundled GGUFs on `OBLITERATUS/Qwen4-35B-A3B-OBLITERATED`, keeping disk at `~112 GB`).
  - Strictly preserve `*.py` (`encoding_qwen4.py`, `tokenization_qwen4.py`, `processing_qwen4.py`), `tiktoken.model`, `chat_template.jinja`, `tokenizer-compat/**`, `*.json`, and `*.safetensors`.

### O11. O(1) In-Memory `Vision? [y/N]:` Gate & Zero-Extra-RTT Warm Attach
- Evaluate `is_vision_capable(model_alias)` purely from in-memory `BUILTIN_MODEL_CATALOG` (`< 0.1 ms`, zero disk/network I/O) before prompting `Vision? [y/N]:`.
- Auto-skip immediately (`0 ms` overhead) for text-only/diffusion models, non-TTY / `--non-interactive` / `--json` / `--dry-run` / `--no-colab` / `-p`, explicit `--vision`/`--no-vision`, and warm-GPU re-attachments.
- On warm attach, read `vision` and `input_modalities` directly from the existing `GET /v1/models` probe response (`scripts/provision_colab_serving.py:733`, `curation/colab_server.py:7609`) with **zero extra HTTP roundtrips**.

---

## 6. Serving & Delivery Topologies

### O12. `--disable-flashinfer-autotune` & Clean `0.33.0 <-> Qwen4` Hot-Swap Topology
- **Cold-Boot Stall Elimination:** Always pass `--disable-flashinfer-autotune` in `build_vllm_serve_args` for `qwen4_moe` launches (`H100`, `G4`, `A100-80GB`), avoiding `60–180 s` JIT autotune stalls during Colab cold boot.
- **Cross-Generation Hot-Swap (`curation/colab_server.py:switch_model`):**
  1. Resolve target binary (`/opt/vllm-qwen4-venv/bin/vllm` for `qwen4_moe`, `/opt/vllm-venv/bin/vllm` for non-Qwen4).
  2. Evict old `vllm serve` process group (`_evict_loaded_model()`) and confirm VRAM release before provisioning/spawning the new engine (avoiding dual-process host RAM + VRAM contention).
  3. Provision target venv on demand (checking O9 sentinel first) only if missing on that VM, then launch `vllm serve` from that isolated venv.
