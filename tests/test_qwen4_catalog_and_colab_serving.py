"""Contract, Performance, and Regression Test Suite for FS-015 / Spec 006:
Qwen4 Catalog SSOT, O(1) Header Inspection, Zero Custom Serving Math,
Dual-Engine (`vLLM` + `llama.cpp` GGUF) Colab Provisioning, Cross-Engine Hot-Swap & Static Notebook Parity.
"""

from __future__ import annotations

import ast
import fnmatch
import json
import os
import struct
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import platodoom.catalog as catalog
import platodoom.cache_model as cache_model
import curation.colab_server as colab_server
import scripts.provision_colab_serving as pcs


def _write_synthetic_safetensors(path: Path, tensors: dict[str, int]) -> None:
    """Writes a valid safetensors header (8-byte length + JSON metadata, zero body bytes) for fast header testing."""
    offset = 0
    hdr: dict[str, dict] = {}
    for name, nbytes in tensors.items():
        hdr[name] = {
            "dtype": "BF16",
            "shape": [max(1, nbytes // 2)],
            "data_offsets": [offset, offset + nbytes],
        }
        offset += nbytes
    hdr_bytes = json.dumps(hdr).encode("utf-8")
    path.write_bytes(struct.pack("<Q", len(hdr_bytes)) + hdr_bytes)


class TestQwen4CatalogAndTierGating(unittest.TestCase):
    """Verifies Spec 006 §2 (Qwen4 catalog entries, NVFP4, strict hardware gating, vision metadata, zero default changes)."""

    def test_01_official_qwen4_catalog_entries_and_zero_default_regression(self) -> None:
        # Zero disruption to existing defaults and menu order
        self.assertEqual(catalog.PRIORITY_TEXT_MODELS[0], "qwen3.8-27b")
        self.assertEqual(catalog.PRIORITY_TEXT_MODELS[:14], (
            "qwen3.8-27b", "qwen-9b", "r1-14b", "qwen-27b", "qwen-35b-moe",
            "r1-32b", "qwen-30b-moe", "qwen-coder-30b-moe", "qwen-14b",
            "qwen-8b", "qwen-4b", "qwen-122b-moe", "r1-7b", "deepseek-v2-lite",
        ))
        self.assertEqual(catalog.PRIORITY_TEXT_MODELS[-3:], catalog.QWEN4_MODEL_ALIASES)
        self.assertEqual(
            catalog.HARDWARE_STACK_PRESETS["G4"]["default_solo"],
            {"alias": "qwen-35b-moe", "precision": "BF16"},
        )
        self.assertEqual(
            catalog.HARDWARE_STACK_PRESETS["H100"]["default_solo"],
            {"alias": "qwen-35b-moe", "precision": "BF16"},
        )
        self.assertEqual(
            catalog.HARDWARE_STACK_PRESETS["A100-80GB"]["default_solo"],
            {"alias": "qwen-35b-moe", "precision": "BF16"},
        )

        # Solo option placements
        g4_aliases = [x["alias"] for x in catalog.HARDWARE_STACK_PRESETS["G4"]["solo_options"]]
        h100_aliases = [x["alias"] for x in catalog.HARDWARE_STACK_PRESETS["H100"]["solo_options"]]
        a100_80_aliases = [x["alias"] for x in catalog.HARDWARE_STACK_PRESETS["A100-80GB"]["solo_options"]]
        self.assertIn("qwen4-35b-official", g4_aliases)
        self.assertIn("qwen4-cyberfrost-35b", g4_aliases)
        self.assertIn("qwen4-obliteratus-35b", g4_aliases)
        self.assertIn("qwen4-35b-official", h100_aliases)
        self.assertIn("qwen4-cyberfrost-35b", h100_aliases)
        self.assertIn("qwen4-35b-official", a100_80_aliases)
        self.assertIn("qwen4-cyberfrost-35b", a100_80_aliases)

        exported_payload = catalog.export_colab_catalog_payload()
        is_v2_catalog = int(exported_payload.get("schema_version") or 1) >= 2

        # Exact official-author HuggingFace repositories & precision variants
        v_off_fp8 = catalog.resolve_model_precision_variant("qwen4-35b-official", "FP8")
        v_off_bf16 = catalog.resolve_model_precision_variant("qwen4-35b-official", "BF16")
        self.assertEqual(v_off_fp8["hf_repo_id"], "Qwen/Qwen4-35B-A3B-FP8")
        self.assertEqual(v_off_bf16["hf_repo_id"], "Qwen/Qwen4-35B-A3B")

        v_cf_fp8 = catalog.resolve_model_precision_variant("qwen4-cyberfrost-35b", "FP8")
        v_cf_nvfp4 = catalog.resolve_model_precision_variant("qwen4-cyberfrost-35b", "NVFP4")
        v_cf_bf16 = catalog.resolve_model_precision_variant("qwen4-cyberfrost-35b", "BF16")
        self.assertEqual(v_cf_fp8["hf_repo_id"], "Blackfrost-AI/Cyber-Frost-35B-FP8")
        self.assertEqual(v_cf_nvfp4["hf_repo_id"], "Blackfrost-AI/Cyber-Frost-35B-NVFP4")
        self.assertEqual(v_cf_bf16["hf_repo_id"], "Blackfrost-AI/Cyber-Frost-35B")

        v_ob = catalog.resolve_model_precision_variant("qwen4-obliteratus-35b", "BF16")
        self.assertEqual(v_ob["hf_repo_id"], "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED")

        if is_v2_catalog:
            # FS-015 / FS-032 Part 2: binary GiB weights, zero static `allowed_gpus`, adaptive across A100/A100-80GB/H100/G4
            self.assertAlmostEqual(float(v_off_fp8.get("gpu_weights_gib", v_off_fp8["weights_gb"])), 35.27, delta=0.5)
            self.assertAlmostEqual(float(v_off_bf16.get("gpu_weights_gib", v_off_bf16["weights_gb"])), 65.26, delta=0.5)
            self.assertAlmostEqual(float(v_cf_nvfp4.get("gpu_weights_gib", v_cf_nvfp4["weights_gb"])), 22.14, delta=0.5)
            self.assertNotIn("allowed_gpus", v_cf_nvfp4)
            self.assertNotIn("allowed_gpus", v_off_bf16)
            self.assertAlmostEqual(float(v_ob.get("gpu_weights_gib", v_ob["weights_gb"])), 65.26, delta=0.5)
            self.assertNotIn("allowed_gpus", v_ob)
            self.assertTrue(bool((exported_payload.get("models") or {}).get("qwen4-obliteratus-35b", {}).get("gguf_artifacts")))

        # Precision normalization includes NVFP4
        self.assertIn("NVFP4", catalog.PRECISION_TIERS)
        for raw_nv in ("NVFP4", "nvfp4", "fp4", "w4a4", "modelopt"):
            self.assertEqual(catalog.normalize_precision_code(raw_nv), "NVFP4")

        # Strict precision rejection (no synthetic Q4 fallback for Qwen4)
        with self.assertRaises(ValueError):
            catalog.resolve_model_precision_variant("qwen4-obliteratus-35b", "FP8")
        with self.assertRaises(ValueError):
            catalog.resolve_model_precision_variant("qwen4-35b-official", "Q4")

        # Exported SSOT catalog payload includes all 3 Qwen4 aliases
        exp_models = exported_payload.get("models") or {}
        for alias in ("qwen4-35b-official", "qwen4-cyberfrost-35b", "qwen4-obliteratus-35b"):
            self.assertIn(alias, exp_models)

    def test_02_strict_80gb_plus_hardware_tier_and_precision_gating(self) -> None:
        is_v2_catalog = int(catalog.export_colab_catalog_payload().get("schema_version") or 1) >= 2
        for ok_tier in ("G4", "H100", "A100-80GB", "A100"):
            ok, diag = catalog.validate_model_gpu_compatibility("qwen4-35b-official", ok_tier)
            self.assertTrue(ok, f"qwen4-35b-official should pass on {ok_tier}: {diag}")
        for bad_tier in ("T4", "L4", "v5e-1", "v6e-1"):
            ok, diag = catalog.validate_model_gpu_compatibility("qwen4-35b-official", bad_tier)
            self.assertFalse(ok, f"qwen4-35b-official must be rejected on {bad_tier}")
            self.assertTrue(any(t in diag for t in ("G4", "H100", "A100-80GB", "A100")), diag)

        # FS-032 Part 2: qwen4-35b-official@BF16 (65.26 GiB) fits on G4/H100/A100-80GB and fails fast on A100-40GB/T4
        for ok_bf16_tier in ("G4", "H100", "A100-80GB"):
            ok_bf16, diag_bf16 = catalog.validate_model_gpu_compatibility("qwen4-35b-official@BF16", ok_bf16_tier)
            self.assertTrue(ok_bf16, f"qwen4-35b-official@BF16 should pass on {ok_bf16_tier}: {diag_bf16}")
        for bad_bf16_tier in ("A100", "T4"):
            ok_bad, _ = catalog.validate_model_gpu_compatibility("qwen4-35b-official@BF16", bad_bf16_tier)
            self.assertFalse(ok_bad, f"qwen4-35b-official@BF16 must fail on {bad_bf16_tier}")

        if is_v2_catalog:
            # FS-015: Cyber-Frost@NVFP4 unblocked on A100/A100-80GB/H100/G4; OBLITERATUS unblocked on A100-80GB/H100/G4
            for tier_ok in ("G4", "H100", "A100-80GB", "A100"):
                ok_nv, diag_nv = catalog.validate_model_gpu_compatibility("qwen4-cyberfrost-35b@NVFP4", tier_ok)
                self.assertTrue(ok_nv, f"Cyber-Frost@NVFP4 must be eligible on {tier_ok}: {diag_nv}")
            for tier_ok in ("G4", "H100", "A100-80GB"):
                ok_ob, diag_ob = catalog.validate_model_gpu_compatibility("qwen4-obliteratus-35b", tier_ok)
                self.assertTrue(ok_ob, f"OBLITERATUS must be eligible on {tier_ok}: {diag_ob}")
        else:
            ok_nv_g4, _ = catalog.validate_model_gpu_compatibility("qwen4-cyberfrost-35b@NVFP4", "G4")
            self.assertTrue(ok_nv_g4)
            ok_ob_g4, _ = catalog.validate_model_gpu_compatibility("qwen4-obliteratus-35b", "G4")
            self.assertTrue(ok_ob_g4)

        # TPU is always rejected for CUDA-only Qwen4 models
        st_tpu = catalog.verify_stack_vram_compatibility(["qwen4-35b-official"], "v6e-1")
        self.assertFalse(st_tpu["compatible"])

    def test_03_vision_capability_coverage_and_o1_latency(self) -> None:
        expected_vision = (
            "qwen-9b", "qwen-27b", "qwen3.8-27b", "qwen-35b-moe", "qwen-122b-moe",
            "qwen4-35b-official", "qwen4-cyberfrost-35b", "qwen4-obliteratus-35b",
        )
        expected_non_vision = (
            "r1-7b", "r1-14b", "r1-32b", "qwen-4b", "qwen-8b", "qwen-14b",
            "qwen-30b-moe", "qwen-coder-30b-moe", "deepseek-v2-lite",
            "flux-klein-4b", "flux-klein-9b", "z-image-turbo",
        )
        t0 = time.perf_counter()
        for alias in expected_vision:
            self.assertTrue(catalog.is_vision_capable_model(alias), alias)
            self.assertTrue(catalog.BUILTIN_MODEL_CATALOG[alias]["supports_vision"], alias)
            self.assertTrue(catalog.BUILTIN_MODEL_CATALOG[alias]["vision_capable"], alias)
        for alias in expected_non_vision:
            self.assertFalse(catalog.is_vision_capable_model(alias), alias)
            self.assertFalse(catalog.BUILTIN_MODEL_CATALOG[alias]["supports_vision"], alias)
            self.assertFalse(catalog.BUILTIN_MODEL_CATALOG[alias]["vision_capable"], alias)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        self.assertLess(elapsed_ms, 25.0, f"In-memory vision check took {elapsed_ms:.2f}ms")

    def test_04_qwen4_parsers_omp_compat_context_profile_and_download_hygiene(self) -> None:
        for alias in catalog.QWEN4_MODEL_ALIASES:
            ps = catalog.resolve_vllm_model_parser_spec(alias)
            self.assertEqual(ps["family"], "qwen4_moe")
            self.assertEqual(ps["reasoning_parser"], "qwen4")
            self.assertEqual(ps["tool_call_parser"], "qwen4")
            self.assertTrue(ps["enable_auto_tool_choice"])
            self.assertTrue(ps["supports_enable_thinking"])
            self.assertTrue(ps["language_model_only"])

            omp = catalog.resolve_omp_model_compat(alias)
            self.assertTrue(omp["reasoning"])
            self.assertEqual(omp["compat"]["streamMarkupHealingPattern"], "qwen")
            self.assertEqual(omp["compat"]["thinkingFormat"], "qwen-chat-template")

            ctx = catalog.resolve_model_context_profile(alias, context_window=1048576)
            self.assertEqual(ctx["profile_class"], "class_c_large_reasoning")
            self.assertEqual(ctx["context_window"], 1048576)
            self.assertTrue(ctx["feasible"])
            self.assertTrue(ctx["compaction_overlay"]["asyncEnabled"])

        # O10: GGUF exclusion on OBLITERATUS while preserving all Qwen4 remote-code & tokenizer files
        ign = catalog.resolve_download_ignore_patterns("qwen4-obliteratus-35b")
        self.assertIn("*.gguf", ign)
        self.assertIn("gguf/*", ign)
        excluded_files = [
            "Qwen4-35B-A3B-OBLITERATED-Q4_K_M.gguf",
            "gguf/Qwen4-35B-A3B-OBLITERATED-Q8_0.gguf",
            "gguf/subdir-model.gguf",
        ]
        preserved_files = [
            "config.json",
            "preprocessor_config.json",
            "encoding_qwen4.py",
            "tokenization_qwen4.py",
            "processing_qwen4.py",
            "tiktoken.model",
            "chat_template.jinja",
            "tokenizer-compat/tokenizer.json",
            "model.safetensors.index.json",
            "model-00001-of-00032.safetensors",
        ]
        for f in excluded_files:
            self.assertTrue(any(fnmatch.fnmatch(f, pat) for pat in ign), f"Expected '{f}' to be excluded by {ign}")
        for f in preserved_files:
            self.assertFalse(any(fnmatch.fnmatch(f, pat) for pat in ign), f"Expected '{f}' to be preserved against {ign}")


class TestPLEHeaderInspectionAndHybridKVMath(unittest.TestCase):
    """Verifies O1 (<= 50 ms PLE + MTP single-pass header scan) and O2 (first-principles Qwen4 hybrid KV/GDN solver)."""

    def test_05_single_pass_32_shard_ple_and_mtp_header_scan_under_50ms(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ckpt = Path(td) / "qwen4_fp8_32shards"
            ckpt.mkdir()
            (ckpt / "config.json").write_text(json.dumps({
                "architectures": ["Qwen4MoeForConditionalGeneration"],
                "model_type": "qwen4_moe",
                "quantization_config": {"quant_method": "fp8"},
                "text_config": {"mtp_num_hidden_layers": 1},
            }), encoding="utf-8")

            weight_map: dict[str, str] = {}
            # 24 shards of LM weights (~39.6 GiB total)
            per_lm_shard = int((39.6 / 24.0) * (1024 ** 3))
            for i in range(24):
                sh = f"model-{i+1:05d}-of-00032.safetensors"
                tname = f"model.language_model.layers.{i}.mlp.experts.weight"
                weight_map[tname] = sh
                _write_synthetic_safetensors(ckpt / sh, {tname: per_lm_shard})
            # 6 shards of CPU-offloaded PLE N-gram tables (~20.5 GiB total)
            per_ple_shard = int((20.5 / 6.0) * (1024 ** 3))
            for i in range(6):
                sh = f"model-{25+i:05d}-of-00032.safetensors"
                tname = f"model.language_model.layers.1.ple.ple_embedding.ngram_embedding.shard_{i}.weight"
                weight_map[tname] = sh
                _write_synthetic_safetensors(ckpt / sh, {tname: per_ple_shard})
            # 1 shard of visual encoder (~1.0 GiB) + 1 shard of MTP weights (~1.5 GiB)
            weight_map["model.visual.blocks.0.attn.proj.weight"] = "model-00031-of-00032.safetensors"
            _write_synthetic_safetensors(ckpt / "model-00031-of-00032.safetensors", {
                "model.visual.blocks.0.attn.proj.weight": int(1.0 * (1024 ** 3)),
            })
            weight_map["mtp.fc_hidden.weight"] = "model-00032-of-00032.safetensors"
            _write_synthetic_safetensors(ckpt / "model-00032-of-00032.safetensors", {
                "mtp.fc_hidden.weight": int(1.5 * (1024 ** 3)),
            })
            (ckpt / "model.safetensors.index.json").write_text(
                json.dumps({"metadata": {"total_size": 0}, "weight_map": weight_map}),
                encoding="utf-8",
            )

            t0 = time.perf_counter()
            has_ple = colab_server._checkpoint_has_ple_weights(ckpt)
            has_mtp = colab_server._checkpoint_has_mtp_weights(ckpt)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            self.assertLess(elapsed_ms, 50.0, f"32-shard O(1) index scan took {elapsed_ms:.2f}ms (> 50ms budget)")
            self.assertTrue(has_ple)
            self.assertTrue(has_mtp)

    def test_06_qwen4_hybrid_kv_gdn_math_and_g4_bf16_1m_no_clamp(self) -> None:
        # FS-015 / FS-032 Part 2: Custom KV-cache math, log regex scrapers, and 0.85x retry helpers are deleted
        self.assertFalse(hasattr(colab_server, "compute_physical_vllm_memory_budget"))
        self.assertFalse(hasattr(colab_server, "estimate_model_kv_and_state_footprint"))
        self.assertFalse(hasattr(colab_server, "parse_vllm_reported_max_model_len"))
        self.assertFalse(hasattr(colab_server, "_VLLM_ESTIMATED_MAX_LEN_RE"))


class TestColabProvisioningAndSupervisorSynthesis(unittest.TestCase):
    """Verifies FS-015 dual-engine Colab provisioning, native vLLM + llama.cpp synthesis, hot-swap, and static notebook parity."""

    def test_07_cell1_dual_venv_isolation_and_zero_regression(self) -> None:
        # FS-015 Zero-Waste Cell 1 + Cell 2: Cell 1 is lightweight bootstrap (zero bitsandbytes, zero premature heavy engine install);
        # Cell 2 conditionally provisions strictly the chosen engine (/opt/vllm-venv vs /opt/vllm-qwen4-venv vs /opt/llama-cpp).
        for legacy_alias in ("qwen3.8-27b", "qwen-35b-moe", "r1-14b"):
            c1_legacy = "".join(pcs._build_cell1_setup_code("test-slug", legacy_alias, "A100", 39.5, 32))
            self.assertIn("PLATODOOM_CATALOG_PAYLOAD", c1_legacy)
            self.assertIn("_colab_fail_and_unassign", c1_legacy)
            self.assertNotIn("bitsandbytes", c1_legacy.lower())
            self.assertNotIn("uv venv", c1_legacy)
            ast.parse(c1_legacy, filename=f"cell1_{legacy_alias}.py")

        for q4_alias, tier in (
            ("qwen4-35b-official", "H100"),
            ("qwen4-cyberfrost-35b", "G4"),
            ("qwen4-obliteratus-35b", "A100"),
        ):
            c1_q4 = "".join(pcs._build_cell1_setup_code("test-slug", q4_alias, tier, 79.25, 64, enable_vision=True))
            self.assertIn("PLATODOOM_CATALOG_PAYLOAD", c1_q4)
            self.assertIn("SANDCASTLE_VLLM_ENABLE_VISION", c1_q4)
            self.assertIn("PLATODOOM_QWEN4_VENV", c1_q4)
            self.assertIn("PLATODOOM_LLAMA_CPP_DIR", c1_q4)
            self.assertNotIn("bitsandbytes", c1_q4.lower())
            ast.parse(c1_q4, filename=f"cell1_{q4_alias}.py")

        c2_src = pcs._build_cell2_hardware_code("", "A100", 39.5)
        self.assertIn("/opt/vllm-qwen4-venv", c2_src)
        self.assertIn("/opt/vllm-venv", c2_src)
        self.assertIn("llama-server", c2_src)
        self.assertIn("--list-devices", c2_src)
        self.assertNotIn("bitsandbytes", c2_src.lower())
        ast.parse(c2_src, filename="cell2_dual_engine.py")

    def test_08_qwen4_vllm_serve_args_synthesis_mtp_kv_vision_and_host_ram(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            # Official FP8 with MTP weights
            d_off = Path(td) / "official_fp8"
            d_off.mkdir()
            (d_off / "config.json").write_text(json.dumps({
                "architectures": ["Qwen4MoeForConditionalGeneration"],
                "model_type": "qwen4_moe",
                "quantization_config": {"quant_method": "fp8"},
                "text_config": {"max_position_embeddings": 1048576, "mtp_num_hidden_layers": 1},
            }), encoding="utf-8")
            (d_off / "preprocessor_config.json").write_text("{}", encoding="utf-8")
            _write_synthetic_safetensors(d_off / "model-00001-of-00002.safetensors", {
                "model.language_model.layers.0.mlp.experts.weight": int(35.27 * (1024 ** 3)),
                "model.language_model.layers.1.ple.ple_embedding.ngram_embedding.shard_0.weight": int(19.07 * (1024 ** 3)),
            })
            _write_synthetic_safetensors(d_off / "model-00002-of-00002.safetensors", {
                "model.visual.blocks.0.weight": int(0.83 * (1024 ** 3)),
                "mtp.fc_hidden.weight": int(0.85 * (1024 ** 3)),
            })

            # 1) H100 FP8 text-only: NVFP4 KV + FP8 indexer + MTP + --language-model-only + native context (no forced --max-model-len)
            b_h100 = colab_server.build_vllm_serve_args(
                model_alias="qwen4-35b-official",
                checkpoint_target=str(d_off),
                gpu_tier="H100",
                compute_capability=(9, 0),
                free_vram_gb=79.25,
                total_vram_gb=79.25,
                precision="FP8",
                host_ram_gb=155.5,
                host_available_ram_gb=140.0,
            )
            argv = b_h100["argv"]
            self.assertEqual(argv[0], "/opt/vllm-qwen4-venv/bin/vllm")
            self.assertIn("--trust-remote-code", argv)
            self.assertIn("--disable-flashinfer-autotune", argv)
            self.assertEqual(argv[argv.index("--dtype") + 1], "auto")
            self.assertEqual(argv[argv.index("--reasoning-parser") + 1], "qwen4")
            self.assertEqual(argv[argv.index("--tool-call-parser") + 1], "qwen4")
            self.assertIn("--enable-auto-tool-choice", argv)
            self.assertEqual(argv[argv.index("--kv-cache-dtype") + 1], "nvfp4")
            self.assertEqual(argv[argv.index("--attention-config.indexer_kv_dtype") + 1], "fp8")
            self.assertEqual(argv[argv.index("--max-model-len") + 1], "auto")
            self.assertIn("--language-model-only", argv)
            self.assertIn("--speculative-config", argv)
            spec_cfg = json.loads(argv[argv.index("--speculative-config") + 1])
            self.assertEqual(spec_cfg["method"], "mtp")

            # 2) A100-80GB (sm_80): lossless --kv-cache-dtype auto without indexer flag + safe concurrency cap
            b_a100 = colab_server.build_vllm_serve_args(
                model_alias="qwen4-35b-official",
                checkpoint_target=str(d_off),
                gpu_tier="A100-80GB",
                compute_capability=(8, 0),
                free_vram_gb=79.25,
                total_vram_gb=79.25,
                precision="FP8",
                host_ram_gb=155.5,
                host_available_ram_gb=140.0,
            )
            self.assertEqual(b_a100["argv"][b_a100["argv"].index("--kv-cache-dtype") + 1], "auto")
            self.assertNotIn("--attention-config.indexer_kv_dtype", b_a100["argv"])
            self.assertLessEqual(int(b_a100["argv"][b_a100["argv"].index("--max-num-seqs") + 1]), 32)

            # 3) Vision ON omits --language-model-only & adds --limit-mm-per-prompt; fails fast if preprocessor_config missing
            b_vis = colab_server.build_vllm_serve_args(
                model_alias="qwen4-35b-official",
                checkpoint_target=str(d_off),
                gpu_tier="G4",
                compute_capability=(12, 0),
                free_vram_gb=95.0,
                total_vram_gb=95.0,
                precision="FP8",
                enable_vision=True,
                host_ram_gb=180.0,
                host_available_ram_gb=150.0,
            )
            self.assertNotIn("--language-model-only", b_vis["argv"])
            self.assertIn("--limit-mm-per-prompt", b_vis["argv"])
            self.assertTrue(b_vis["resolved_flags"]["vision"])

            (d_off / "preprocessor_config.json").unlink()
            with self.assertRaises(ValueError):
                colab_server.build_vllm_serve_args(
                    model_alias="qwen4-35b-official",
                    checkpoint_target=str(d_off),
                    gpu_tier="G4",
                    compute_capability=(12, 0),
                    free_vram_gb=95.0,
                    total_vram_gb=95.0,
                    precision="FP8",
                    enable_vision=True,
                    host_ram_gb=180.0,
                    host_available_ram_gb=150.0,
                )

            # 4) Checkpoint with 0 mtp.* tensors omits --speculative-config cleanly
            d_ob = Path(td) / "obliteratus_bf16"
            d_ob.mkdir()
            (d_ob / "config.json").write_text(json.dumps({
                "architectures": ["Qwen4MoeForConditionalGeneration"],
                "model_type": "qwen4_moe",
                "text_config": {"max_position_embeddings": 1048576, "mtp_num_hidden_layers": 1},
            }), encoding="utf-8")
            _write_synthetic_safetensors(d_ob / "model-00001-of-00001.safetensors", {
                "model.language_model.layers.0.mlp.experts.weight": int(65.26 * (1024 ** 3)),
                "model.language_model.layers.1.ple.ple_embedding.ngram_embedding.shard_0.weight": int(38.15 * (1024 ** 3)),
                "model.visual.blocks.0.weight": int(0.83 * (1024 ** 3)),
            })
            b_ob = colab_server.build_vllm_serve_args(
                model_alias="qwen4-obliteratus-35b",
                checkpoint_target=str(d_ob),
                gpu_tier="G4",
                compute_capability=(12, 0),
                free_vram_gb=95.0,
                total_vram_gb=95.0,
                precision="BF16",
                host_ram_gb=180.0,
                host_available_ram_gb=150.0,
            )
            self.assertNotIn("--speculative-config", b_ob["argv"])
            self.assertFalse(b_ob["resolved_flags"]["has_mtp_weights"])

            # 5) FS-015: Cyber-Frost NVFP4 launches natively on A100 (sm_80), A100-80GB (sm_80), H100 (sm_90), AND G4 (sm_120) — zero false sm_120 gate!
            for tier_nv, cc_nv, vram_nv in (("A100", (8, 0), 39.5), ("A100-80GB", (8, 0), 79.25), ("H100", (9, 0), 79.25), ("G4", (12, 0), 95.0)):
                b_nv = colab_server.build_vllm_serve_args(
                    model_alias="qwen4-cyberfrost-35b",
                    checkpoint_target="Blackfrost-AI/Cyber-Frost-35B-NVFP4",
                    gpu_tier=tier_nv,
                    compute_capability=cc_nv,
                    free_vram_gb=vram_nv,
                    total_vram_gb=vram_nv,
                    precision="NVFP4",
                    arch_meta={"model_type": "qwen4_moe", "quantization_config": {"quant_method": "modelopt"}},
                    host_ram_gb=77.8,
                    host_available_ram_gb=65.0,
                )
                self.assertNotIn("--quantization", b_nv["argv"])
                self.assertEqual(b_nv["resolved_flags"]["resolved_precision"], "NVFP4")

            # 6) Host-RAM fail-fast pre-flight (O3)
            with self.assertRaises(RuntimeError):
                colab_server.build_vllm_serve_args(
                    model_alias="qwen4-obliteratus-35b",
                    checkpoint_target=str(d_ob),
                    gpu_tier="G4",
                    compute_capability=(12, 0),
                    free_vram_gb=95.0,
                    total_vram_gb=95.0,
                    precision="BF16",
                    host_ram_gb=36.0,
                    host_available_ram_gb=28.0,
                )

    def test_09_precision_aware_disk_budget_and_cross_venv_fastsafetensors(self) -> None:
        # O4: Precision-aware disk budgets (never 6.0 GB fallback for Qwen4)
        self.assertGreaterEqual(colab_server._estimate_required_disk_gb_for_model("qwen4-35b-official", "FP8"), 65.0)
        self.assertGreaterEqual(colab_server._estimate_required_disk_gb_for_model("qwen4-cyberfrost-35b", "NVFP4"), 50.0)
        self.assertGreaterEqual(colab_server._estimate_required_disk_gb_for_model("qwen4-obliteratus-35b", "BF16"), 118.0)

        # O5: Cross-venv fastsafetensors site-packages detection
        with tempfile.TemporaryDirectory() as td:
            fake_venv = Path(td) / "vllm-venv"
            fake_bin = fake_venv / "bin" / "vllm"
            fake_bin.parent.mkdir(parents=True)
            fake_bin.write_text("#!/bin/sh\n", encoding="utf-8")
            sp = fake_venv / "lib" / "python3.12" / "site-packages" / "fastsafetensors"
            sp.mkdir(parents=True)
            colab_server._VENV_FST_CACHE.pop(str(fake_bin), None)
            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("PLATODOOM_ENABLE_FASTSAFETENSORS", None)
                self.assertTrue(colab_server._detect_target_venv_fastsafetensors(str(fake_bin)))

    def test_10_enable_vision_propagation_and_static_notebook_parity(self) -> None:
        # Verify enable_vision + engine_preference flow into synthesized notebook & Cell 1/2/3/4 parity
        with mock.patch.object(pcs, "_resolve_local_hf_token", return_value=""), \
             mock.patch.object(pcs, "_resolve_local_ngrok_authtoken", return_value=""):
            raw_nb = pcs._build_headless_drive_notebook_bytes(
                repo_dir=Path.cwd(),
                session_slug="test-vision",
                model_alias="qwen4-35b-official",
                gpu_override="H100",
                enable_vision=True,
                engine_preference="auto",
            )
        nb = json.loads(raw_nb.decode("utf-8"))
        c1 = "".join(nb["cells"][1]["source"])
        c2 = "".join(nb["cells"][2]["source"])
        c3 = "".join(nb["cells"][3]["source"])
        c4 = "".join(nb["cells"][4]["source"])
        self.assertIn("SANDCASTLE_VLLM_ENABLE_VISION", c1)
        self.assertIn("PLATODOOM_CATALOG_PAYLOAD", c1)
        self.assertIn("_colab_fail_and_unassign", c1)
        self.assertIn("/opt/vllm-qwen4-venv", c2)
        self.assertIn("llama-server", c2)
        self.assertIn("MyDrive/platodoom_models", c3)
        self.assertNotIn("MyDrive/sandcastle_models", c3)
        self.assertIn("*.safetensors", c3)
        self.assertIn("gguf/*", c3)
        self.assertIn("--disable-flashinfer-autotune", c4)
        self.assertIn("build_llama_server_args", c4)

        # Verify static notebooks/serve_sandcastle_vllm.ipynb parses cleanly and embeds FS-015 Cells 1-6
        static_nb = json.loads((Path.cwd() / "notebooks" / "serve_sandcastle_vllm.ipynb").read_text(encoding="utf-8"))
        code_cells = [c for c in static_nb["cells"] if c.get("cell_type") == "code"]
        self.assertEqual(len(code_cells), 6)
        for idx, cell in enumerate(code_cells, 1):
            src = "".join(cell["source"])
            ast.parse(src, filename=f"serve_sandcastle_vllm_cell_{idx}.py")
        static_c1 = "".join(code_cells[0]["source"])
        static_c2 = "".join(code_cells[1]["source"])
        static_c3 = "".join(code_cells[2]["source"])
        static_c4 = "".join(code_cells[3]["source"])
        self.assertIn("PLATODOOM_CATALOG_PAYLOAD", static_c1)
        self.assertIn("vllm==0.35.0", static_c2)
        self.assertIn("llama-server", static_c2)
        self.assertIn("MyDrive/platodoom_models", static_c3)
        self.assertIn("gguf/*", static_c3)
        self.assertIn("_ensure_target_vllm_venv_installed", static_c4)
        self.assertIn("_ensure_llama_cpp_installed", static_c4)

    def test_11_standalone_colab_cell4_fallback_without_platodoom_package(self) -> None:
        """Executes Cell 4 supervisor standalone with `platodoom.catalog` unavailable + Cell 1's `PLATODOOM_CATALOG_PAYLOAD`."""
        import builtins

        static_nb = json.loads((Path.cwd() / "notebooks" / "serve_sandcastle_vllm.ipynb").read_text(encoding="utf-8"))
        code_cells = [c for c in static_nb["cells"] if c.get("cell_type") == "code"]
        c1_src = "".join(code_cells[0]["source"])
        c4_src = "".join(code_cells[3]["source"])
        real_import = builtins.__import__

        def _block_platodoom(name, globals=None, locals=None, fromlist=(), level=0):
            if name == "platodoom" or name.startswith("platodoom."):
                raise ImportError(f"Simulated Colab standalone environment: no {name}")
            return real_import(name, globals, locals, fromlist, level)

        ns: dict = {"__name__": "colab_cell4_standalone_test"}
        with mock.patch.object(builtins, "__import__", side_effect=_block_platodoom):
            exec(compile(c1_src, "cell1_standalone.py", "exec"), ns)
            exec(compile(c4_src, "cell4_standalone.py", "exec"), ns)

        # Zero shadow catalog / zero custom math functions in standalone Cell 4
        self.assertNotIn("_SUPERVISOR_MODEL_SPECS", ns)
        self.assertNotIn("estimate_model_kv_and_state_footprint", ns)
        self.assertNotIn("compute_physical_vllm_memory_budget", ns)

        # Accurate A100-80GB vs H100 classification (no >=74 -> H100 bug!)
        self.assertEqual(ns["classify_gpu_tier"](79.25, (8, 0), "NVIDIA A100-SXM4-80GB"), "A100-80GB")
        self.assertEqual(ns["classify_gpu_tier"](79.25, (9, 0), "NVIDIA H100 80GB HBM3"), "H100")

        # Format-filtered ignore patterns for both vLLM and llama.cpp
        ign_vllm = ns["resolve_download_ignore_patterns"]("OBLITERATUS/Qwen4-35B-A3B-OBLITERATED", engine="vllm")
        self.assertIn("*.gguf", ign_vllm)
        self.assertIn("gguf/*", ign_vllm)
        ign_gguf = ns["resolve_download_ignore_patterns"]("OBLITERATUS/Qwen4-35B-A3B-OBLITERATED-GGUF", engine="llama.cpp")
        self.assertIn("*.safetensors", ign_gguf)

        with tempfile.TemporaryDirectory() as td:
            d_ob = Path(td) / "ob_standalone"
            d_ob.mkdir()
            (d_ob / "config.json").write_text(json.dumps({
                "architectures": ["Qwen4MoeForConditionalGeneration"],
                "model_type": "qwen4_moe",
                "text_config": {"max_position_embeddings": 1048576, "mtp_num_hidden_layers": 1},
            }), encoding="utf-8")
            _write_synthetic_safetensors(d_ob / "model-00001-of-00001.safetensors", {
                "model.language_model.layers.0.mlp.experts.weight": int(65.26 * (1024 ** 3)),
                "model.language_model.layers.1.ple.ple_embedding.ngram_embedding.shard_0.weight": int(38.15 * (1024 ** 3)),
            })
            built = ns["build_vllm_serve_args"](
                model_alias="qwen4-obliteratus-35b",
                checkpoint_target=str(d_ob),
                gpu_tier="A100-80GB",
                compute_capability=(8, 0),
                free_vram_gb=79.25,
                total_vram_gb=79.25,
                precision="BF16",
                host_ram_gb=155.5,
                host_available_ram_gb=140.0,
            )
            self.assertEqual(built["argv"][0], "/opt/vllm-qwen4-venv/bin/vllm")
            self.assertNotIn("--speculative-config", built["argv"])
            self.assertEqual(built["argv"][built["argv"].index("--max-model-len") + 1], "auto")

            fake_gguf = Path(td) / "oblit-Q4_K_M.gguf"
            fake_gguf.write_bytes(b"GGUF-TEST")
            built_lc = ns["build_llama_server_args"](
                model_alias="qwen4-obliteratus-35b",
                checkpoint_target=str(fake_gguf),
                port=8002,
                llama_server_bin="/opt/llama-cpp/bin/llama-server",
            )
            self.assertIn("--fit", built_lc["argv"])
            self.assertIn("--jinja", built_lc["argv"])

    def test_12_cross_generation_hotswap_and_evict_before_stage_fallback(self) -> None:
        """Verifies clean Qwen3.8 (vLLM) <-> Qwen4 (vLLM-Qwen4) <-> Qwen4 GGUF (llama.cpp) cross-engine hot-swapping."""
        from tests.test_fs015_colab_dual_engine import _make_canonical_v2_catalog_payload
        v2_cat = _make_canonical_v2_catalog_payload()
        spawned_calls: list[dict] = []

        def _fake_vllm_spawner(**kwargs):
            built = colab_server.build_vllm_serve_args(
                model_alias=kwargs["model_alias"],
                checkpoint_target=kwargs["checkpoint_target"],
                gpu_tier=kwargs["gpu_tier"],
                compute_capability=kwargs.get("compute_capability"),
                free_vram_gb=kwargs["free_vram_gb"],
                total_vram_gb=kwargs["total_vram_gb"],
                max_model_len=kwargs.get("max_model_len"),
                precision=kwargs.get("precision"),
                enable_vision=kwargs.get("enable_vision"),
                host_ram_gb=180.0,
                host_available_ram_gb=150.0,
                catalog_payload=v2_cat,
            )
            flags = built["resolved_flags"]
            spawned_calls.append({"engine": "vllm", "kwargs": dict(kwargs), "argv": list(built["argv"]), "flags": dict(flags)})
            live_ctx = int(flags["max_model_len"]) if flags.get("max_model_len") else 131072
            return colab_server.EngineProcessSlot(
                alias=flags["model_alias"],
                hf_repo_id=kwargs["hf_repo_id"],
                checkpoint_target=kwargs["checkpoint_target"],
                checkpoint_id=kwargs["checkpoint_target"],
                port=int(kwargs["port"]),
                host="127.0.0.1",
                engine="vllm",
                precision=flags["resolved_precision"],
                weights_gb=float(flags["weights_gb"]),
                role="primary",
                agent_count=1,
                gpu_memory_utilization=float(flags["gpu_memory_utilization"]),
                max_model_len=live_ctx,
                active_context_length=live_ctx,
                max_num_seqs=int(flags["max_num_seqs"] or 32),
                max_num_batched_tokens=int(flags["max_num_batched_tokens"]) if flags.get("max_num_batched_tokens") else None,
                argv=list(built["argv"]),
                resolved_flags=dict(flags),
                healthy=True,
            )

        def _fake_llama_spawner(**kwargs):
            spawned_calls.append({"engine": "llama.cpp", "kwargs": dict(kwargs)})
            return colab_server.EngineProcessSlot(
                alias=kwargs["model_alias"],
                hf_repo_id=kwargs["hf_repo_id"],
                checkpoint_target=kwargs["checkpoint_target"],
                checkpoint_id=kwargs["checkpoint_target"],
                port=int(kwargs["port"]),
                host="127.0.0.1",
                engine="llama.cpp",
                memory_placement="hybrid_gpu_cpu_offload",
                precision=kwargs.get("precision") or "Q4_K_M",
                max_model_len=65536,
                active_context_length=65536,
                healthy=True,
            )

        engine = colab_server.BatchedQwen35ServingEngine(
            model=None,
            tokenizer=None,
            total_vram_gb=95.0,
            free_vram_gb=95.0,
            max_num_seqs=32,
            max_model_len=32768,
            gpu_tier="G4",
            compute_capability=(12, 0),
            host_ram_total_gib=180.0,
            host_ram_available_gib=150.0,
            disk_free_gib=200.0,
            vllm_spawner=_fake_vllm_spawner,
            llama_spawner=_fake_llama_spawner,
            use_vllm_subprocess=True,
            catalog_payload=v2_cat,
        )
        engine._probe_free_vram_gb = lambda: 95.0

        # 1) Load legacy qwen3.8-27b (standard /opt/vllm-venv)
        r1 = engine.switch_model("qwen3.8-27b", precision="BF16")
        self.assertTrue(r1["ok"], r1)
        self.assertEqual(r1["engine"], "vllm")
        self.assertNotIn("/opt/vllm-qwen4-venv", spawned_calls[-1]["argv"][0])

        # 2) Hot-swap to qwen4-35b-official (evicts qwen3.8, routes to /opt/vllm-qwen4-venv, delegates --max-model-len auto)
        r2 = engine.switch_model("qwen4-35b-official", precision="FP8", enable_vision=True)
        self.assertTrue(r2["ok"], r2)
        self.assertEqual(r2["engine"], "vllm")
        self.assertEqual(spawned_calls[-1]["argv"][0], "/opt/vllm-qwen4-venv/bin/vllm")
        self.assertEqual(spawned_calls[-1]["argv"][spawned_calls[-1]["argv"].index("--max-model-len") + 1], "auto")
        self.assertTrue(spawned_calls[-1]["flags"]["vision"])
        self.assertNotIn("--language-model-only", spawned_calls[-1]["argv"])

        # 3) Cross-engine hot-swap to qwen4-obliteratus-35b via explicit llama.cpp GGUF
        r3 = engine.switch_model("qwen4-obliteratus-35b", engine_preference="llama.cpp")
        self.assertTrue(r3["ok"], r3)
        self.assertEqual(r3["engine"], "llama.cpp")
        self.assertEqual(spawned_calls[-1]["engine"], "llama.cpp")

        # 4) Cross-engine hot-swap back to qwen3.8-27b (standard vLLM, zero Qwen4 flags!)
        r4 = engine.switch_model("qwen3.8-27b", precision="BF16", enable_vision=False)
        self.assertTrue(r4["ok"], r4)
        self.assertEqual(r4["engine"], "vllm")
        self.assertNotIn("/opt/vllm-qwen4-venv", spawned_calls[-1]["argv"][0])
        self.assertNotIn("--disable-flashinfer-autotune", spawned_calls[-1]["argv"])

    def test_13_daemon_and_inplace_switch_vision_flag_plumbing(self) -> None:
        """Verifies spawn_directory_keepalive_daemon and _attempt_inplace_endpoint_model_switch propagate enable_vision."""
        captured_popen: dict = {}

        class _FakeProc:
            pid = 424242
            def wait(self):
                return 0

        def _fake_popen(cmd, **kwargs):
            captured_popen["cmd"] = list(cmd)
            captured_popen["env"] = dict(kwargs.get("env") or {})
            return _FakeProc()

        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(pcs.subprocess, "Popen", side_effect=_fake_popen), \
                 mock.patch.object(pcs, "update_registry_status"), \
                 mock.patch.object(pcs, "write_directory_daemon_pid_record"):
                pid = pcs.spawn_directory_keepalive_daemon(
                    repo_dir=Path(td),
                    model_alias="qwen4-35b-official",
                    gpu_override="H100",
                    enable_vision=True,
                )
            self.assertEqual(pid, 424242)
            self.assertIn("--vision", captured_popen["cmd"])
            self.assertEqual(captured_popen["env"].get("SANDCASTLE_VLLM_ENABLE_VISION"), "1")

            captured_popen.clear()
            with mock.patch.object(pcs.subprocess, "Popen", side_effect=_fake_popen), \
                 mock.patch.object(pcs, "update_registry_status"), \
                 mock.patch.object(pcs, "write_directory_daemon_pid_record"):
                pcs.spawn_directory_keepalive_daemon(
                    repo_dir=Path(td),
                    model_alias="qwen4-35b-official",
                    gpu_override="H100",
                    enable_vision=False,
                )
            self.assertIn("--no-vision", captured_popen["cmd"])
            self.assertEqual(captured_popen["env"].get("SANDCASTLE_VLLM_ENABLE_VISION"), "0")

        # Verify _attempt_inplace_endpoint_model_switch sends enable_vision + exact precision repo ID
        captured_req: dict = {}

        class _FakeResp:
            def read(self):
                return b'{"ok": true}'
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False

        def _fake_urlopen(req, timeout=None):
            captured_req["url"] = req.full_url
            captured_req["body"] = json.loads(req.data.decode("utf-8"))
            return _FakeResp()

        with mock.patch.object(pcs.urllib.request, "urlopen", side_effect=_fake_urlopen):
            ok, err = pcs._attempt_inplace_endpoint_model_switch(
                "https://example.ngrok.io/v1",
                "qwen4-cyberfrost-35b@NVFP4",
                enable_vision=True,
            )
        self.assertTrue(ok, err)
        self.assertIs(captured_req["body"].get("enable_vision"), True)
        self.assertEqual(captured_req["body"].get("precision"), "NVFP4")
        self.assertEqual(captured_req["body"].get("hf_repo_id"), "Blackfrost-AI/Cyber-Frost-35B-NVFP4")
        # FS-015: must NOT force catalog max_model_len unless explicitly provided
        self.assertNotIn("max_model_len", captured_req["body"])

        # Explicit engine_preference / gguf / max_model_len pass-through
        captured_req.clear()
        with mock.patch.object(pcs.urllib.request, "urlopen", side_effect=_fake_urlopen):
            ok2, err2 = pcs._attempt_inplace_endpoint_model_switch(
                "https://example.ngrok.io/v1",
                "qwen4-obliteratus-35b",
                engine_preference="llama.cpp",
                gguf_repo_id="OBLITERATUS/Qwen4-35B-A3B-OBLITERATED-GGUF",
                gguf_file="oblit-Q4_K_M.gguf",
                max_model_len=65536,
            )
        self.assertTrue(ok2, err2)
        self.assertEqual(captured_req["body"].get("engine_preference"), "llama.cpp")
        self.assertEqual(captured_req["body"].get("gguf_repo_id"), "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED-GGUF")
        self.assertEqual(captured_req["body"].get("gguf_file"), "oblit-Q4_K_M.gguf")
        self.assertEqual(captured_req["body"].get("max_model_len"), 65536)

    def test_14_headless_colab_upload_supports_material3_shadow_dom(self) -> None:
        from scripts import provision_colab_serving as pcs

        sent_paths = []
        visited_urls = []
        executed_scripts = []

        class _FakeFileInput:
            def send_keys(self, path_str: str) -> None:
                sent_paths.append(path_str)

        class _FakeDriver:
            def __init__(self) -> None:
                self.current_url = "https://colab.research.google.com/"
                self._clicked_upload = False

            def get(self, url: str) -> None:
                visited_urls.append(url)
                self.current_url = url

            def find_elements(self, _by: object, _selector: str):
                return []

            def execute_script(self, script: str):
                executed_scripts.append(script)
                if "MD-OUTLINED-BUTTON" in script:
                    self._clicked_upload = True
                    return "clicked:MD-OUTLINED-BUTTON"
                if "upload-notebook" in script and "INPUT" in script:
                    return _FakeFileInput() if self._clicked_upload else None
                if "getCells" in script:
                    return 6 if sent_paths else 0
                return None

        with tempfile.TemporaryDirectory() as td:
            nb_path = Path(td) / "serve_test.ipynb"
            nb_path.write_text("{}", encoding="utf-8")
            fake_driver = _FakeDriver()
            with mock.patch.object(pcs.time, "sleep", return_value=None):
                ok = pcs._upload_local_notebook_in_colab_browser(fake_driver, nb_path, timeout_sec=5.0)
            self.assertTrue(ok)
            self.assertEqual(visited_urls, ["https://colab.research.google.com/"])
            self.assertEqual(sent_paths, [str(nb_path.resolve())])
            self.assertTrue(any("shadowRoot" in s for s in executed_scripts))

    def test_15_cell2_qwen4_fp8_nvfp4_headroom_and_cell4_local_stage_no_self_evict(self) -> None:
        import sys
        from tests.test_fs015_colab_dual_engine import _make_canonical_v2_catalog_payload
        v2_cat = _make_canonical_v2_catalog_payload()

        # 1. Execute generated Cell 1 + Cell 2 across A100 (40GB), A100-80GB, H100, and G4 to verify dual-engine routing & zero math
        class _FakeProps:
            def __init__(self, gb: float) -> None:
                self.total_memory = int(gb * (1024 ** 3))

        class _FakeCuda:
            def __init__(self, name: str, gb: float, cc: tuple[int, int]) -> None:
                self._name = name
                self._gb = gb
                self._cc = cc
            def is_available(self) -> bool:
                return True
            def get_device_name(self, _idx: int) -> str:
                return self._name
            def get_device_properties(self, _idx: int) -> _FakeProps:
                return _FakeProps(self._gb)
            def mem_get_info(self, _idx: int) -> tuple[int, int]:
                b = int((self._gb - 0.5) * (1024 ** 3))
                return (b, int(self._gb * (1024 ** 3)))
            def get_device_capability(self, _idx: int) -> tuple[int, int]:
                return self._cc

        class _FakeTorch:
            float16 = "torch.float16"
            bfloat16 = "torch.bfloat16"
            def __init__(self, name: str, gb: float, cc: tuple[int, int]) -> None:
                self.cuda = _FakeCuda(name, gb, cc)

        for alias, gpu, dev_name, gb, cc, exp_tier, exp_eng, exp_prec in [
            ("qwen4-35b-official", "H100", "NVIDIA H100 80GB HBM3", 79.25, (9, 0), "H100", "vllm", "FP8"),
            ("qwen4-cyberfrost-35b@NVFP4", "A100", "NVIDIA A100-SXM4-40GB", 39.5, (8, 0), "A100", "vllm", "NVFP4"),
            ("qwen4-obliteratus-35b", "A100", "NVIDIA A100-SXM4-40GB", 39.5, (8, 0), "A100", "llama.cpp", "Q4_K_M"),
            ("qwen4-obliteratus-35b", "A100-80GB", "NVIDIA A100-SXM4-80GB", 79.25, (8, 0), "A100-80GB", "vllm", "BF16"),
        ]:
            with mock.patch.object(pcs, "_resolve_local_hf_token", return_value=""), \
                 mock.patch.object(pcs, "_resolve_local_ngrok_authtoken", return_value=""):
                raw_nb = pcs._build_headless_drive_notebook_bytes(
                    repo_dir=Path.cwd(),
                    session_slug="test-c2",
                    model_alias=alias,
                    gpu_override=gpu,
                    enable_vision=False,
                    catalog_payload=v2_cat,
                )
            nb = json.loads(raw_nb.decode("utf-8"))
            c1_src = "".join(nb["cells"][1]["source"])
            c2_src = "".join(nb["cells"][2]["source"])
            ns: dict = {}
            fake_torch = _FakeTorch(dev_name, gb, cc)
            env_bak = dict(os.environ)
            try:
                os.environ.pop("COLAB_GPU", None)
                os.environ.pop("COLAB_TPU_ADDR", None)
                from types import SimpleNamespace
                with mock.patch.dict(sys.modules, {"torch": fake_torch}), \
                     mock.patch("shutil.disk_usage", return_value=SimpleNamespace(total=200 * 1024**3, used=10 * 1024**3, free=190 * 1024**3)):
                    # Execute Cell 1 then Cell 2 (with realistic Colab disk_free=190 GiB)
                    exec(compile(c1_src, f"cell1_{alias}.py", "exec"), ns)
                    exec(compile(c2_src, f"cell2_{alias}.py", "exec"), ns)
                self.assertEqual(ns["detected_tier"], exp_tier)
                self.assertEqual(ns["ACTIVE_ENGINE"], exp_eng)
                self.assertEqual(ns["SELECTED_MODEL_PRECISION"], exp_prec)
            finally:
                os.environ.clear()
                os.environ.update(env_bak)

        # 2. Verify load_model_stack does NOT call _prune_model_cache_lru when Cell 3 already staged checkpoint locally
        with tempfile.TemporaryDirectory() as td:
            ckpt = Path(td) / "OBLITERATUS--Qwen4-35B-A3B-OBLITERATED"
            ckpt.mkdir(parents=True)
            (ckpt / "config.json").write_text(json.dumps({
                "model_type": "qwen4_moe",
                "architectures": ["Qwen4MoeForConditionalGeneration"],
                "text_config": {"max_position_embeddings": 1048576},
            }))
            (ckpt / "tokenizer_config.json").write_text("{}")
            (ckpt / "model.safetensors").write_bytes(b"x" * 64)

            eng = colab_server.BatchedQwen35ServingEngine(
                model=None,
                tokenizer=None,
                total_vram_gb=95.0,
                free_vram_gb=94.5,
                max_num_seqs=256,
                max_model_len=1048576,
                use_vllm_subprocess=True,
                gpu_tier="G4",
                compute_capability=(12, 0),
                host_ram_total_gib=180.0,
                host_ram_available_gib=150.0,
                disk_free_gib=200.0,
                catalog_payload=v2_cat,
            )
            fake_slot = colab_server.EngineProcessSlot(
                alias="qwen4-obliteratus-35b",
                hf_repo_id=str(ckpt),
                checkpoint_target=str(ckpt),
                checkpoint_id=str(ckpt),
                port=8001,
                host="127.0.0.1",
                engine="vllm",
                precision="BF16",
                weights_gb=65.26,
                max_model_len=1048576,
                active_context_length=1048576,
                max_num_seqs=16,
                max_num_batched_tokens=16384,
                resolved_flags={"vision": False},
                healthy=True,
            )
            with mock.patch.object(colab_server, "_prune_model_cache_lru") as prune_mock, \
                 mock.patch.object(colab_server, "_default_spawn_vllm_process_slot", return_value=fake_slot):
                eng._vllm_spawner = colab_server._default_spawn_vllm_process_slot
                res = eng.load_model_stack(
                    [{"alias": "qwen4-obliteratus-35b", "hf_repo_id": str(ckpt), "precision": "BF16", "agent_count": 1}],
                    hardware_tier="G4",
                    agent_counts={"qwen4-obliteratus-35b": 1},
                    cache_root=td,
                    enable_vision=False,
                )
            self.assertTrue(res.get("ok"), res)
            prune_mock.assert_not_called()

    def test_16_qwen4_flashinfer_kernels_activity_waiter_and_diagnostic_timeline(self) -> None:
        """Verifies precompiled FlashInfer kernel provisioning in Cell 2, sentinel upgrade, false-OOM fix, timeout timeline, and stall detection."""
        import http.server
        import io
        import threading

        # 1. FS-015: Cell 2 conditionally provisions Qwen4 FlashInfer kernels (--mode minimal / install-cubin-wheel) & sentinel
        c2_q4 = pcs._build_cell2_hardware_code("", "G4", 95.0)
        ast.parse(c2_q4, filename="cell2_qwen4_kernels.py")
        self.assertIn("'--seed'", c2_q4)
        self.assertIn("'pip'", c2_q4)
        self.assertIn("download-kernels", c2_q4)
        self.assertIn("--mode", c2_q4)
        self.assertIn("install-cubin-wheel", c2_q4)
        self.assertIn("kernels_verified", c2_q4)
        self.assertIn(".platodoom_qwen4_ready.json", c2_q4)

        # 2. Sentinel requires kernels_verified=True (stale sentinels without kernels_verified fail readiness check)
        with tempfile.TemporaryDirectory() as td:
            vdir = Path(td) / "vllm-qwen4-venv"
            (vdir / "bin").mkdir(parents=True)
            (vdir / "bin" / "vllm").write_text("#!/bin/sh\n", encoding="utf-8")
            (vdir / "bin" / "python").write_text("#!/bin/sh\n", encoding="utf-8")
            sentinel = vdir / ".platodoom_qwen4_ready.json"
            sentinel.write_text(json.dumps({
                "wheel_spec": colab_server.QWEN4_VLLM_WHEEL_SPEC,
                "transformers_spec": "transformers>=5.25.0,<5.26.0",
            }), encoding="utf-8")
            self.assertFalse(colab_server._is_qwen4_venv_sentinel_ready(vdir))

            sentinel.write_text(json.dumps({
                "wheel_spec": colab_server.QWEN4_VLLM_WHEEL_SPEC,
                "transformers_spec": "transformers>=5.25.0,<5.26.0",
                "kernels_verified": True,
            }), encoding="utf-8")
            self.assertTrue(colab_server._is_qwen4_venv_sentinel_ready(vdir))
            with mock.patch.dict(os.environ, {"PLATODOOM_QWEN4_VENV": str(vdir)}, clear=False), \
                 mock.patch.object(colab_server.subprocess, "run") as run_mock:
                resolved = colab_server._ensure_target_vllm_venv_installed(is_qwen4=True)
            self.assertEqual(resolved, str(vdir / "bin" / "vllm"))
            run_mock.assert_not_called()

        # 3. Healthy gpu_worker startup memory summary must NOT trigger false OOM; timeout preserves early milestones + tail
        early_boot_lines = [
            "INFO 12-07 23:12:02 [api_server.py:100] vLLM API server version 0.35.0rc1",
            "WARNING 12-07 23:12:05 [flashinfer.py:151] FlashInfer's precompiled kernels are missing. Run `vllm download-kernels`.",
            "INFO 12-07 23:12:40 [weight_utils.py:220] Loading model weights took 38.4s",
            "INFO 12-07 23:14:10 [core.py:638] flashinfer.jit: Building JIT module fp8_gemm; this can take several minutes.",
        ] + [f"INFO 12-07 23:15:{i:02d} [misc.py:10] noise line {i}" for i in range(40)] + [
            "(EngineCore pid=3508) INFO 12-07 23:21:06 [gpu_worker.py:838] Available KV cache memory: 44.17 GiB",
            "(EngineCore pid=3508) INFO 12-07 23:21:27 [cutedsl_warmup.py:107] Warming up CuTeDSL compile_units=52",
            "(APIServer pid=2956) INFO 12-07 23:22:01 [utils.py:740] [shutdown] Process manager: send sigterm to process EngineCore",
            "(EngineCore pid=3508) INFO 12-07 23:22:05 [model_runner.py:1244] Graph capturing finished in 4 secs, took 0.72 GiB",
            "(EngineCore pid=3508) INFO 12-07 23:22:05 [gpu_worker.py:1209] Free memory on device (93.7/94.97 GiB) on startup. Desired GPU memory utilization is (0.9, 85.47 GiB). Actual usage is 40.28 GiB.",
        ]
        timeout_diag = colab_server.extract_vllm_root_cause_diagnostic("\n".join(early_boot_lines), is_timeout=True)
        self.assertFalse(timeout_diag["is_oom"])
        self.assertEqual(timeout_diag["error_code"], "startup_timeout")
        self.assertEqual(timeout_diag["http_status"], 504)
        self.assertIn("download-kernels", timeout_diag["diagnostic_excerpt"])
        self.assertIn("flashinfer.jit: Building JIT module fp8_gemm", timeout_diag["diagnostic_excerpt"])
        self.assertIn("Graph capturing finished in 4 secs", timeout_diag["diagnostic_excerpt"])

        # True free-memory-less-than-desired OOM is still classified as 507 / cuda_oom
        real_oom_log = (
            "ValueError: Free memory on device (11.2/15.8 GiB) on startup is less than desired GPU memory utilization (0.9, 14.22 GiB).\n"
            "RuntimeError: Engine core initialization failed. See root cause above."
        )
        oom_diag = colab_server.extract_vllm_root_cause_diagnostic(real_oom_log)
        self.assertTrue(oom_diag["is_oom"])
        self.assertEqual(oom_diag["error_code"], "cuda_oom")
        self.assertEqual(oom_diag["http_status"], 507)

        # 4. FS-029 Native _wait_for_vllm_slot_health: survives quiet compilation/load phases with zero stall or boot timers,
        #    emits live milestone telemetry, and returns True once /health responds HTTP 200.
        class _AliveProc:
            returncode = None
            def poll(self):
                return None

        with tempfile.TemporaryDirectory() as td:
            quiet_log = Path(td) / "quiet.log"
            quiet_log.write_text("INFO starting silent torch.compile phase...\n", encoding="utf-8")
            ready_flag = {"ok": False}

            class _HealthHandler(http.server.BaseHTTPRequestHandler):
                def do_GET(self):
                    if ready_flag["ok"]:
                        self.send_response(200)
                        self.end_headers()
                        self.wfile.write(b"ok")
                    else:
                        self.send_response(503)
                        self.end_headers()
                def log_message(self, format, *args):
                    pass

            srv = http.server.HTTPServer(("127.0.0.1", 0), _HealthHandler)
            srv_port = srv.server_address[1]
            srv_thr = threading.Thread(target=srv.serve_forever, daemon=True)
            srv_thr.start()

            def _quiet_then_ready():
                # Zero log writes for > 0.65s must NOT trigger any stall kill timer
                time.sleep(0.65)
                ready_flag["ok"] = True

            q_thr = threading.Thread(target=_quiet_then_ready, daemon=True)
            q_thr.start()
            try:
                ok_quiet = colab_server._wait_for_vllm_slot_health(
                    host="127.0.0.1",
                    port=srv_port,
                    process=_AliveProc(),
                    poll_interval_sec=0.05,
                    log_path=str(quiet_log),
                )
                self.assertTrue(ok_quiet)
            finally:
                q_thr.join(timeout=2.0)

            # Actively growing log emits milestone telemetry and ready banner until /health returns 200
            active_log = Path(td) / "active.log"
            active_log.write_text("INFO phase 0 boot\n", encoding="utf-8")
            ready_flag["ok"] = False

            def _writer():
                for step in range(1, 5):
                    time.sleep(0.12)
                    with active_log.open("a", encoding="utf-8") as fh:
                        fh.write(f"INFO phase {step} compiling kernels...\n")
                ready_flag["ok"] = True

            wr_thr = threading.Thread(target=_writer, daemon=True)
            wr_thr.start()
            stdout_buf = io.StringIO()
            try:
                with mock.patch("sys.stdout", stdout_buf):
                    ok = colab_server._wait_for_vllm_slot_health(
                        host="127.0.0.1",
                        port=srv_port,
                        process=_AliveProc(),
                        poll_interval_sec=0.05,
                        log_path=str(active_log),
                        emit_progress=True,
                        progress_interval_sec=1.0,
                    )
                self.assertTrue(ok)
                self.assertIn(f"[vllm-boot :{srv_port}] ready in", stdout_buf.getvalue())
            finally:
                srv.shutdown()
                srv.server_close()
                wr_thr.join(timeout=2.0)


if __name__ == "__main__":
    unittest.main()
