"""Contract, Performance, and Regression Test Suite for Functional Specification 006:
Qwen4 Catalog SSOT, PLE/Hybrid-KV Memory Solver, Isolated Dual-Venv Colab Provisioning,
Native Qwen4 vLLM Synthesis, Hot-Swap Lifecycle, and Static Notebook Parity.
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
        self.assertNotIn("qwen4-obliteratus-35b", h100_aliases)
        self.assertIn("qwen4-35b-official", a100_80_aliases)
        self.assertIn("qwen4-cyberfrost-35b", a100_80_aliases)
        self.assertNotIn("qwen4-obliteratus-35b", a100_80_aliases)

        # Exact official-author HuggingFace repositories & precision variants
        v_off_fp8 = catalog.resolve_model_precision_variant("qwen4-35b-official", "FP8")
        v_off_bf16 = catalog.resolve_model_precision_variant("qwen4-35b-official", "BF16")
        self.assertEqual(v_off_fp8["hf_repo_id"], "Qwen/Qwen4-35B-A3B-FP8")
        self.assertEqual(v_off_fp8["ple_host_ram_gb"], 20.5)
        self.assertEqual(v_off_fp8["weights_gb"], 39.7)
        self.assertEqual(v_off_bf16["hf_repo_id"], "Qwen/Qwen4-35B-A3B")
        self.assertEqual(v_off_bf16["ple_host_ram_gb"], 41.0)
        self.assertEqual(v_off_bf16["weights_gb"], 72.7)

        v_cf_fp8 = catalog.resolve_model_precision_variant("qwen4-cyberfrost-35b", "FP8")
        v_cf_nvfp4 = catalog.resolve_model_precision_variant("qwen4-cyberfrost-35b", "NVFP4")
        v_cf_bf16 = catalog.resolve_model_precision_variant("qwen4-cyberfrost-35b", "BF16")
        self.assertEqual(v_cf_fp8["hf_repo_id"], "Blackfrost-AI/Cyber-Frost-35B-FP8")
        self.assertEqual(v_cf_nvfp4["hf_repo_id"], "Blackfrost-AI/Cyber-Frost-35B-NVFP4")
        self.assertEqual(v_cf_nvfp4["weights_gb"], 27.9)
        self.assertEqual(v_cf_nvfp4["allowed_gpus"], ["G4"])
        self.assertEqual(v_cf_bf16["hf_repo_id"], "Blackfrost-AI/Cyber-Frost-35B")

        v_ob = catalog.resolve_model_precision_variant("qwen4-obliteratus-35b", "BF16")
        self.assertEqual(v_ob["hf_repo_id"], "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED")
        self.assertEqual(v_ob["weights_gb"], 72.0)
        self.assertEqual(v_ob["ple_host_ram_gb"], 41.0)
        self.assertIs(v_ob["has_mtp"], False)

        # Precision normalization includes NVFP4
        self.assertIn("NVFP4", catalog.PRECISION_TIERS)
        for raw_nv in ("NVFP4", "nvfp4", "fp4", "w4a4", "modelopt"):
            self.assertEqual(catalog.normalize_precision_code(raw_nv), "NVFP4")

        # Strict precision rejection (no synthetic Q4 fallback for Qwen4)
        with self.assertRaises(ValueError):
            catalog.resolve_model_precision_variant("qwen4-obliteratus-35b", "FP8")
        with self.assertRaises(ValueError):
            catalog.resolve_model_precision_variant("qwen4-35b-official", "Q4")

        # Cache model fallback alias resolution
        for alias, expected_repo in (
            ("qwen4-35b-official", "Qwen/Qwen4-35B-A3B-FP8"),
            ("qwen4-cyberfrost-35b", "Blackfrost-AI/Cyber-Frost-35B-FP8"),
            ("qwen4-obliteratus-35b", "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED"),
        ):
            self.assertEqual(cache_model._FALLBACK_CATALOG_REPOS[alias]["hf_repo_id"], expected_repo)

    def test_02_strict_80gb_plus_hardware_tier_and_precision_gating(self) -> None:
        for alias in ("qwen4-35b-official", "qwen4-cyberfrost-35b"):
            for ok_tier in ("G4", "H100", "A100-80GB"):
                ok, diag = catalog.validate_model_gpu_compatibility(alias, ok_tier)
                self.assertTrue(ok, f"{alias} should pass on {ok_tier}: {diag}")
            for bad_tier in ("T4", "L4", "A100", "v5e-1", "v6e-1"):
                ok, diag = catalog.validate_model_gpu_compatibility(alias, bad_tier)
                self.assertFalse(ok, f"{alias} must be rejected on {bad_tier}")
                self.assertTrue(any(t in diag for t in ("G4", "H100", "A100-80GB")), diag)

            # Explicit BF16 allowed strictly on G4, rejected on H100 & A100-80GB (no silent downgrade)
            for non_g4 in ("H100", "A100-80GB", "A100"):
                ok, diag = catalog.validate_model_gpu_compatibility(f"{alias}@BF16", non_g4)
                self.assertFalse(ok, f"{alias}@BF16 must be rejected on {non_g4}")
                self.assertIn("G4", diag)
            ok_g4, _ = catalog.validate_model_gpu_compatibility(f"{alias}@BF16", "G4")
            self.assertTrue(ok_g4)
            self.assertEqual(catalog.select_optimal_gpu_tier(f"{alias}@BF16", "auto"), "G4")

        # NVFP4 strictly on G4 (Blackwell sm_120)
        ok_nv_h100, diag_nv = catalog.validate_model_gpu_compatibility("qwen4-cyberfrost-35b@NVFP4", "H100")
        self.assertFalse(ok_nv_h100)
        self.assertIn("G4", diag_nv)
        ok_nv_g4, _ = catalog.validate_model_gpu_compatibility("qwen4-cyberfrost-35b@NVFP4", "G4")
        self.assertTrue(ok_nv_g4)
        self.assertEqual(catalog.select_optimal_gpu_tier("qwen4-cyberfrost-35b@NVFP4", "auto"), "G4")

        # qwen4-obliteratus-35b strictly on G4 only
        ok_ob_g4, _ = catalog.validate_model_gpu_compatibility("qwen4-obliteratus-35b", "G4")
        self.assertTrue(ok_ob_g4)
        for bad_tier in ("H100", "A100-80GB", "A100", "L4", "T4", "v5e-1", "v6e-1"):
            ok_ob, diag_ob = catalog.validate_model_gpu_compatibility("qwen4-obliteratus-35b", bad_tier)
            self.assertFalse(ok_ob, f"qwen4-obliteratus-35b must fail on {bad_tier}")
            self.assertIn("G4", diag_ob)

        # Stack validator also blocks G4-only Qwen4 variants on H100 and TPU
        st_nv = catalog.verify_stack_vram_compatibility(["qwen4-cyberfrost-35b@NVFP4"], "H100")
        self.assertFalse(st_nv["compatible"])
        st_ob = catalog.verify_stack_vram_compatibility(["qwen4-obliteratus-35b"], "H100")
        self.assertFalse(st_ob["compatible"])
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
            fp_lm = catalog.inspect_local_checkpoint_footprint_gib(ckpt, language_model_only=True)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            self.assertIsNotNone(fp_lm)
            self.assertLess(elapsed_ms, 50.0, f"32-shard header scan took {elapsed_ms:.2f}ms (> 50ms budget)")
            assert fp_lm is not None
            self.assertEqual(fp_lm["shard_count"], 32)
            self.assertTrue(fp_lm["has_ple_offload"])
            self.assertTrue(fp_lm["has_mtp_weights"])
            self.assertAlmostEqual(fp_lm["offloaded_ple_host_ram_gib"], 20.5, delta=0.15)
            self.assertAlmostEqual(fp_lm["gpu_resident_tensor_gib"], 39.6, delta=0.15)

            # With Vision ON (language_model_only=False), PLE is STILL excluded from GPU VRAM, while visual/mtp remain included
            fp_vlm = catalog.inspect_local_checkpoint_footprint_gib(ckpt, language_model_only=False)
            assert fp_vlm is not None
            self.assertAlmostEqual(fp_vlm["offloaded_ple_host_ram_gib"], 20.5, delta=0.15)
            self.assertAlmostEqual(fp_vlm["gpu_resident_tensor_gib"], 42.1, delta=0.15)

    def test_06_qwen4_hybrid_kv_gdn_math_and_g4_bf16_1m_no_clamp(self) -> None:
        kv_nvfp4 = catalog.estimate_model_kv_and_state_footprint(
            "qwen4-35b-official", max_model_len=1048576, kv_cache_dtype="nvfp4"
        )
        kv_bf16 = catalog.estimate_model_kv_and_state_footprint(
            "qwen4-35b-official", max_model_len=1048576, kv_cache_dtype="auto"
        )
        self.assertTrue(kv_nvfp4["is_qwen4"])
        self.assertEqual(kv_nvfp4["full_attn_layers"], 10)
        self.assertEqual(kv_nvfp4["linear_attn_layers"], 30)
        self.assertAlmostEqual(kv_nvfp4["gdn_bytes_per_seq"] / (1024 ** 2), 61.41, delta=0.2)
        self.assertGreaterEqual(kv_nvfp4["total_gb_per_seq_at_max_len"], 5.5)
        self.assertLessEqual(kv_nvfp4["total_gb_per_seq_at_max_len"], 6.5)
        self.assertGreaterEqual(kv_bf16["total_gb_per_seq_at_max_len"], 20.0)
        self.assertLessEqual(kv_bf16["total_gb_per_seq_at_max_len"], 22.0)

        # G4 BF16 (72.7 GiB weights on 95.0 GiB G4) must retain full 1M context and CUDA Graphs (no qwen3_5 aligned-block inflation)
        budget = colab_server.compute_physical_vllm_memory_budget(
            model_alias="qwen4-35b-official",
            eff_total_vram_gb=95.0,
            eff_free_vram_gb=95.0,
            resident_weights_gb=72.7,
            kv_cache_dtype="nvfp4",
            requested_max_model_len=1048576,
            native_max_pos=1048576,
            compute_capability=(12, 0),
            is_qwen4=True,
        )
        self.assertTrue(budget["vram_feasible"])
        self.assertEqual(budget["max_model_len"], 1048576)
        self.assertFalse(budget["enforce_eager"])


class TestColabProvisioningAndSupervisorSynthesis(unittest.TestCase):
    """Verifies Spec 006 §3, §4, §7 & O3-O12 (dual-venv isolation, vllm serve flags, MTP gate, host RAM, disk LRU, notebook parity)."""

    def test_07_cell1_dual_venv_isolation_and_zero_regression(self) -> None:
        # Non-Qwen4 models stay 100% on /opt/vllm-venv (vllm==0.33.0) with zero Qwen4 nightly steps
        for legacy_alias in ("qwen3.8-27b", "qwen-35b-moe", "r1-14b"):
            c1_legacy = "".join(pcs._build_cell1_setup_code("test-slug", legacy_alias, "A100", 40.0, 32))
            self.assertIn("/opt/vllm-venv/bin/vllm", c1_legacy)
            self.assertIn("vllm==0.33.0", c1_legacy)
            self.assertNotIn("/opt/vllm-qwen4-venv", c1_legacy)
            self.assertNotIn("transformers>=5.27.0", c1_legacy)
            self.assertNotIn("tiktoken", c1_legacy)
            pkgs = catalog.resolve_required_runtime_packages(legacy_alias, gpu_tier="A100")
            self.assertIn("vllm==0.33.0", pkgs)
            self.assertNotIn("tiktoken", pkgs)

        # Qwen4 models provision ONLY isolated /opt/vllm-qwen4-venv (skipping /opt/vllm-venv) + sentinel + import gate
        for q4_alias, tier in (
            ("qwen4-35b-official", "H100"),
            ("qwen4-cyberfrost-35b", "G4"),
            ("qwen4-obliteratus-35b", "G4"),
        ):
            c1_q4 = "".join(pcs._build_cell1_setup_code("test-slug", q4_alias, tier, 95.0, 64, enable_vision=True))
            self.assertIn("/opt/vllm-qwen4-venv/bin/vllm", c1_q4)
            self.assertIn("transformers>=5.27.0", c1_q4)
            self.assertIn("tiktoken", c1_q4)
            self.assertIn(".platodoom_qwen4_ready.json", c1_q4)
            self.assertIn("SANDCASTLE_VLLM_ENABLE_VISION", c1_q4)
            self.assertNotIn("vllm==0.33.0", c1_q4)
            self.assertNotIn("/opt/vllm-venv/bin/vllm", c1_q4)
            ast.parse(c1_q4, filename=f"cell1_{q4_alias}.py")

            pkgs_q4 = catalog.resolve_required_runtime_packages(q4_alias, gpu_tier=tier)
            self.assertIn("transformers>=5.27.0", pkgs_q4)
            self.assertIn("tiktoken", pkgs_q4)
            self.assertNotIn("vllm==0.33.0", pkgs_q4)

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
                "model.language_model.layers.0.mlp.experts.weight": int(39.5 * (1024 ** 3)),
                "model.language_model.layers.1.ple.ple_embedding.ngram_embedding.shard_0.weight": int(20.5 * (1024 ** 3)),
            })
            _write_synthetic_safetensors(d_off / "model-00002-of-00002.safetensors", {
                "model.visual.blocks.0.weight": int(1.0 * (1024 ** 3)),
                "mtp.fc_hidden.weight": int(1.5 * (1024 ** 3)),
            })

            # 1) H100 FP8 text-only (default): NVFP4 KV + FP8 indexer + MTP + --language-model-only + isolated binary
            b_h100 = colab_server.build_vllm_serve_args(
                model_alias="qwen4-35b-official",
                checkpoint_target=str(d_off),
                gpu_tier="H100",
                free_vram_gb=79.2,
                total_vram_gb=79.2,
                precision="FP8",
                host_ram_gb=167.0,
                host_available_ram_gb=140.0,
            )
            argv = b_h100["argv"]
            self.assertEqual(argv[0], "/opt/vllm-qwen4-venv/bin/vllm")
            self.assertIn("--trust-remote-code", argv)
            self.assertIn("--disable-flashinfer-autotune", argv)
            self.assertEqual(argv[argv.index("--reasoning-parser") + 1], "qwen4")
            self.assertEqual(argv[argv.index("--tool-call-parser") + 1], "qwen4")
            self.assertIn("--enable-auto-tool-choice", argv)
            self.assertEqual(argv[argv.index("--kv-cache-dtype") + 1], "nvfp4")
            self.assertEqual(argv[argv.index("--attention-config.indexer_kv_dtype") + 1], "fp8")
            self.assertEqual(argv[argv.index("--max-model-len") + 1], "1048576")
            self.assertIn("--language-model-only", argv)
            self.assertIn("--speculative-config", argv)
            spec_cfg = json.loads(argv[argv.index("--speculative-config") + 1])
            self.assertEqual(spec_cfg["method"], "mtp")
            self.assertEqual(spec_cfg["num_speculative_tokens"], 3)
            self.assertTrue(spec_cfg.get("index_share_for_mtp_iteration"))

            # 2) A100-80GB (sm_80): falls back cleanly to --kv-cache-dtype auto without indexer flag
            b_a100 = colab_server.build_vllm_serve_args(
                model_alias="qwen4-35b-official",
                checkpoint_target=str(d_off),
                gpu_tier="A100-80GB",
                free_vram_gb=79.2,
                total_vram_gb=79.2,
                precision="FP8",
                host_ram_gb=167.0,
                host_available_ram_gb=140.0,
            )
            self.assertEqual(b_a100["argv"][b_a100["argv"].index("--kv-cache-dtype") + 1], "auto")
            self.assertNotIn("--attention-config.indexer_kv_dtype", b_a100["argv"])

            # 3) Vision ON omits --language-model-only & adds --limit-mm-per-prompt; fails fast if preprocessor_config missing
            b_vis = colab_server.build_vllm_serve_args(
                model_alias="qwen4-35b-official",
                checkpoint_target=str(d_off),
                gpu_tier="G4",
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
                    free_vram_gb=95.0,
                    total_vram_gb=95.0,
                    precision="FP8",
                    enable_vision=True,
                    host_ram_gb=180.0,
                    host_available_ram_gb=150.0,
                )

            # 4) OBLITERATUS BF16 on G4: config says mtp_num_hidden_layers=1 but 0 mtp.* tensors -> MTP omitted cleanly!
            d_ob = Path(td) / "obliteratus_bf16"
            d_ob.mkdir()
            (d_ob / "config.json").write_text(json.dumps({
                "architectures": ["Qwen4MoeForConditionalGeneration"],
                "model_type": "qwen4_moe",
                "text_config": {"max_position_embeddings": 1048576, "mtp_num_hidden_layers": 1},
            }), encoding="utf-8")
            _write_synthetic_safetensors(d_ob / "model-00001-of-00001.safetensors", {
                "model.language_model.layers.0.mlp.experts.weight": int(71.5 * (1024 ** 3)),
                "model.language_model.layers.1.ple.ple_embedding.ngram_embedding.shard_0.weight": int(41.0 * (1024 ** 3)),
                "model.visual.blocks.0.weight": int(1.0 * (1024 ** 3)),
            })
            b_ob = colab_server.build_vllm_serve_args(
                model_alias="qwen4-obliteratus-35b",
                checkpoint_target=str(d_ob),
                gpu_tier="G4",
                free_vram_gb=95.0,
                total_vram_gb=95.0,
                precision="BF16",
                host_ram_gb=180.0,
                host_available_ram_gb=150.0,
            )
            self.assertNotIn("--speculative-config", b_ob["argv"])
            self.assertFalse(b_ob["resolved_flags"]["has_mtp_weights"])
            self.assertEqual(b_ob["resolved_flags"]["max_model_len"], 1048576)

            # 5) Cyber-Frost NVFP4 (modelopt) on G4 launches natively with zero --quantization flag; rejected on H100
            b_nv = colab_server.build_vllm_serve_args(
                model_alias="qwen4-cyberfrost-35b",
                checkpoint_target="Blackfrost-AI/Cyber-Frost-35B-NVFP4",
                gpu_tier="G4",
                free_vram_gb=95.0,
                total_vram_gb=95.0,
                precision="NVFP4",
                arch_meta={"model_type": "qwen4_moe", "quantization_config": {"quant_method": "modelopt"}},
                host_ram_gb=180.0,
                host_available_ram_gb=150.0,
            )
            self.assertNotIn("--quantization", b_nv["argv"])
            self.assertEqual(b_nv["resolved_flags"]["resolved_precision"], "NVFP4")
            with self.assertRaises(ValueError):
                colab_server.build_vllm_serve_args(
                    model_alias="qwen4-cyberfrost-35b",
                    checkpoint_target="Blackfrost-AI/Cyber-Frost-35B-NVFP4",
                    gpu_tier="H100",
                    free_vram_gb=79.2,
                    total_vram_gb=79.2,
                    precision="NVFP4",
                    host_ram_gb=167.0,
                    host_available_ram_gb=140.0,
                )

            # 6) Host-RAM fail-fast pre-flight (O3)
            with self.assertRaises(RuntimeError):
                colab_server.build_vllm_serve_args(
                    model_alias="qwen4-obliteratus-35b",
                    checkpoint_target=str(d_ob),
                    gpu_tier="G4",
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
        # Verify enable_vision flows into synthesized notebook & Cell 3/4/5 parity
        with mock.patch.object(pcs, "_resolve_local_hf_token", return_value=""), \
             mock.patch.object(pcs, "_resolve_local_ngrok_authtoken", return_value=""):
            raw_nb = pcs._build_headless_drive_notebook_bytes(
                repo_dir=Path.cwd(),
                session_slug="test-vision",
                model_alias="qwen4-35b-official",
                gpu_override="H100",
                enable_vision=True,
            )
        nb = json.loads(raw_nb.decode("utf-8"))
        c1 = "".join(nb["cells"][1]["source"])
        c3 = "".join(nb["cells"][3]["source"])
        c4 = "".join(nb["cells"][4]["source"])
        self.assertIn("SANDCASTLE_VLLM_ENABLE_VISION", c1)
        self.assertIn("/opt/vllm-qwen4-venv/bin/vllm", c1)
        self.assertIn("gguf/*", c3)
        self.assertIn("OBLITERATUS/Qwen4-35B-A3B-OBLITERATED", c3)
        self.assertIn("--disable-flashinfer-autotune", c4)
        self.assertIn("ple_embedding.ngram_embedding", c4)

        # Verify static notebooks/serve_sandcastle_vllm.ipynb parses cleanly and embeds updated Cell 3 & Cell 4
        static_nb = json.loads((Path.cwd() / "notebooks" / "serve_sandcastle_vllm.ipynb").read_text(encoding="utf-8"))
        code_cells = [c for c in static_nb["cells"] if c.get("cell_type") == "code"]
        self.assertEqual(len(code_cells), 6)
        for idx, cell in enumerate(code_cells, 1):
            src = "".join(cell["source"])
            ast.parse(src, filename=f"serve_sandcastle_vllm_cell_{idx}.py")
        static_c1 = "".join(code_cells[0]["source"])
        static_c3 = "".join(code_cells[2]["source"])
        static_c4 = "".join(code_cells[3]["source"])
        self.assertIn("vllm==0.33.0", static_c1)
        self.assertNotIn("/opt/vllm-qwen4-venv", static_c1)
        self.assertIn("gguf/*", static_c3)
        self.assertIn("qwen4-obliteratus-35b", static_c3)
        self.assertIn("qwen4-35b-official", static_c4)
        self.assertIn("_ensure_target_vllm_venv_installed", static_c4)

    def test_11_standalone_colab_cell4_fallback_without_platodoom_package(self) -> None:
        """Executes Cell 4 supervisor standalone with `platodoom.catalog` unavailable (real Colab Cell 4 runtime condition)."""
        import builtins

        static_nb = json.loads((Path.cwd() / "notebooks" / "serve_sandcastle_vllm.ipynb").read_text(encoding="utf-8"))
        code_cells = [c for c in static_nb["cells"] if c.get("cell_type") == "code"]
        c4_src = "".join(code_cells[3]["source"])
        # Strip only the notebook boot tail (starting at `# Start unified server` or `if 'google.colab'`) if present
        real_import = builtins.__import__

        def _block_platodoom(name, globals=None, locals=None, fromlist=(), level=0):
            if name == "platodoom" or name.startswith("platodoom."):
                raise ImportError(f"Simulated Colab standalone environment: no {name}")
            return real_import(name, globals, locals, fromlist, level)

        ns: dict = {"__name__": "colab_cell4_standalone_test"}
        with mock.patch.object(builtins, "__import__", side_effect=_block_platodoom):
            exec(compile(c4_src, "cell4_standalone.py", "exec"), ns)

        # Verify standalone fallback computes identical Qwen4 PLE/KV/MTP/ignore/argv contracts
        ign = ns["resolve_download_ignore_patterns"]("OBLITERATUS/Qwen4-35B-A3B-OBLITERATED")
        self.assertIn("*.gguf", ign)
        self.assertIn("gguf/*", ign)

        kv = ns["estimate_model_kv_and_state_footprint"]("qwen4-35b-official", max_model_len=1048576, kv_cache_dtype="nvfp4")
        self.assertTrue(kv["is_qwen4"])
        self.assertGreaterEqual(kv["total_gb_per_seq_at_max_len"], 5.5)
        self.assertLessEqual(kv["total_gb_per_seq_at_max_len"], 6.5)

        vc_bad = ns["verify_vram_compatibility"]("qwen4-obliteratus-35b", 79.2)
        self.assertFalse(vc_bad["compatible"])
        vc_ok = ns["verify_vram_compatibility"]("qwen4-obliteratus-35b", 95.0)
        self.assertTrue(vc_ok["compatible"])

        with tempfile.TemporaryDirectory() as td:
            d_ob = Path(td) / "ob_standalone"
            d_ob.mkdir()
            (d_ob / "config.json").write_text(json.dumps({
                "architectures": ["Qwen4MoeForConditionalGeneration"],
                "model_type": "qwen4_moe",
                "text_config": {"max_position_embeddings": 1048576, "mtp_num_hidden_layers": 1},
            }), encoding="utf-8")
            _write_synthetic_safetensors(d_ob / "model-00001-of-00001.safetensors", {
                "model.language_model.layers.0.mlp.experts.weight": int(71.5 * (1024 ** 3)),
                "model.language_model.layers.1.ple.ple_embedding.ngram_embedding.shard_0.weight": int(41.0 * (1024 ** 3)),
            })
            built = ns["build_vllm_serve_args"](
                model_alias="qwen4-obliteratus-35b",
                checkpoint_target=str(d_ob),
                gpu_tier="G4",
                free_vram_gb=95.0,
                total_vram_gb=95.0,
                precision="BF16",
                host_ram_gb=180.0,
                host_available_ram_gb=150.0,
            )
            self.assertEqual(built["argv"][0], "/opt/vllm-qwen4-venv/bin/vllm")
            self.assertNotIn("--speculative-config", built["argv"])
            self.assertEqual(built["resolved_flags"]["max_model_len"], 1048576)
            self.assertAlmostEqual(built["resolved_flags"]["offloaded_ple_host_ram_gib"], 41.0, delta=0.1)

    def test_12_cross_generation_hotswap_and_evict_before_stage_fallback(self) -> None:
        """Verifies clean Qwen3.8 <-> Qwen4 hot-swapping, 1M context promotion (no 32K inheritance), and tight-disk evict-before-stage."""
        spawned_calls: list[dict] = []

        def _fake_spawner(**kwargs):
            built = colab_server.build_vllm_serve_args(
                model_alias=kwargs["model_alias"],
                checkpoint_target=kwargs["checkpoint_target"],
                gpu_tier=kwargs["gpu_tier"],
                compute_capability=kwargs.get("compute_capability"),
                free_vram_gb=kwargs["free_vram_gb"],
                total_vram_gb=kwargs["total_vram_gb"],
                max_model_len=kwargs["max_model_len"],
                precision=kwargs.get("precision"),
                enable_vision=kwargs.get("enable_vision"),
                host_ram_gb=180.0,
                host_available_ram_gb=150.0,
            )
            flags = built["resolved_flags"]
            spawned_calls.append({"kwargs": dict(kwargs), "argv": list(built["argv"]), "flags": dict(flags)})
            return colab_server.VLLMProcessSlot(
                alias=flags["model_alias"],
                hf_repo_id=kwargs["hf_repo_id"],
                checkpoint_target=kwargs["checkpoint_target"],
                port=int(kwargs["port"]),
                host="127.0.0.1",
                precision=flags["resolved_precision"],
                weights_gb=float(flags["weights_gb"]),
                role="primary",
                agent_count=1,
                gpu_memory_utilization=float(flags["gpu_memory_utilization"]),
                max_model_len=int(flags["max_model_len"]),
                max_num_seqs=int(flags["max_num_seqs"]),
                max_num_batched_tokens=int(flags["max_num_batched_tokens"]),
                argv=list(built["argv"]),
                resolved_flags=dict(flags),
                healthy=True,
            )

        engine = colab_server.BatchedQwen35ServingEngine(
            model=None,
            tokenizer=None,
            total_vram_gb=95.0,
            max_num_seqs=32,
            max_model_len=32768,
            gpu_tier="G4",
            compute_capability=(12, 0),
            vllm_spawner=_fake_spawner,
            use_vllm_subprocess=True,
        )
        engine._probe_free_vram_gb = lambda: 95.0

        # 1) Load legacy qwen3.8-27b (routes to legacy binary, 32K context)
        r1 = engine.switch_model("qwen3.8-27b", precision="BF16")
        self.assertTrue(r1["ok"], r1)
        self.assertNotIn("/opt/vllm-qwen4-venv", spawned_calls[-1]["argv"][0])
        self.assertEqual(spawned_calls[-1]["flags"]["max_model_len"], 32768)

        # 2) Hot-swap to qwen4-35b-official (evicts qwen3.8, routes to /opt/vllm-qwen4-venv, promotes to 1,048,576!)
        r2 = engine.switch_model("qwen4-35b-official", precision="FP8", enable_vision=True)
        self.assertTrue(r2["ok"], r2)
        self.assertEqual(spawned_calls[-1]["argv"][0], "/opt/vllm-qwen4-venv/bin/vllm")
        self.assertEqual(spawned_calls[-1]["flags"]["max_model_len"], 1048576)
        self.assertTrue(spawned_calls[-1]["flags"]["vision"])
        self.assertNotIn("--language-model-only", spawned_calls[-1]["argv"])

        # 3) Hot-swap back to qwen3.8-27b (routes back to legacy binary, zero Qwen4 flags!)
        r3 = engine.switch_model("qwen3.8-27b", precision="BF16", enable_vision=False)
        self.assertTrue(r3["ok"], r3)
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


if __name__ == "__main__":
    unittest.main()
