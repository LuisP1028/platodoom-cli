"""
Comprehensive FS-015 Slice A Contract & Integration Test Suite:
- Zero custom serving math & zero shadow catalog audit across all Slice A files
- Declarative SSOT binary-GiB catalog, schema_version=2 export & dual-engine routing
- Format-filtered download ignore patterns & GGUF shard completeness verification
- Config/CLI pass-through flags (`--engine`, `--gguf-repo`, `--gguf-file`, `--max-model-len`)
- `curation/api_client.py` live `/health` probe, dynamic identifier matching & 60s hybrid timeout
- `PlatoSession` HTTP 409 `switch_in_progress` fail-fast, owner `/v1/internal/shutdown` vs borrower detach,
  and live `/status` telemetry rendering (`A100-40GB High-RAM` vs `A100-80GB High-RAM`)
- `scripts/omp_qwen_adapter.py` `llama.cpp` `exceed_context_size_error` parsing
- `src/index.mjs` static catalog removal, config alignment, and 75-file bundle parity

Owned exclusively by `architecture-implementer`.
"""

from __future__ import annotations

import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from typing import Any, Dict, List
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from curation import api_client
from platodoom import bundle as plato_bundle
from platodoom import cache_model as plato_cache_model
from platodoom import catalog as plato_catalog
from platodoom import cli as plato_cli
from platodoom import config as plato_config
from platodoom import repl as plato_repl
from platodoom import session as plato_session
from platodoom import swarm as plato_swarm
from scripts import omp_qwen_adapter


def _fake_http_response(payload: Any, *, status: int = 200) -> Any:
    raw = payload.encode("utf-8") if isinstance(payload, str) else json.dumps(payload).encode("utf-8")
    bio = io.BytesIO(raw)

    class _Resp:
        def __init__(self) -> None:
            self.status = status
            self.headers = {"Content-Type": "application/json"}

        def read(self, n: int = -1) -> bytes:
            return bio.read(n)

        def __enter__(self) -> "_Resp":
            return self

        def __exit__(self, *_args: Any) -> None:
            return None

    return _Resp()


class TestZeroCustomMathAndZeroShadowCatalogAudit(unittest.TestCase):
    SLICE_A_FILES = (
        "platodoom/catalog.py",
        "platodoom/config.py",
        "platodoom/cache_model.py",
        "platodoom/session.py",
        "platodoom/repl.py",
        "platodoom/cli.py",
        "platodoom/leases.py",
        "platodoom/standby.py",
        "platodoom/swarm.py",
        "platodoom/vision.py",
        "platodoom/bundle.py",
        "platodoom/__init__.py",
        "bin/platodoom.mjs",
        "src/index.mjs",
        "curation/api_client.py",
        "scripts/omp_qwen_adapter.py",
    )

    FORBIDDEN_SYMBOLS = (
        "MIN_KV_CACHE_HEADROOM_GB",
        "_build_precision_variants",
        "inspect_local_checkpoint_footprint_gib",
        "estimate_model_kv_and_state_footprint",
        "compute_dynamic_max_num_seqs",
        "_compute_dynamic_max_num_seqs",
        "_estimate_model_kv_and_state_footprint",
        "compute_serving_concurrency_config",
        "_estimate_bf16_weights_gb_from_config",
        "select_qwen35_precision_tier",
        "FALLBACK_MODEL_CATALOG",
        "_FALLBACK_CATALOG_REPOS",
        "MODEL_ROW_SPECS",
        "_VISION_CAPABLE_ALIASES",
        "_TEXT_ONLY_ALIASES",
        "_MODEL_MIN_GPU_TIER",
        "_GPU_TIER_RANK",
        "free_kv_gb",
        "min_kv_headroom_gb",
        "max_stack_weights_gb",
        "bnb_8bit",
        "nf4_4bit",
        "sandcastle_models",
        "HARDWARE_TIER_SPECS",
        "DEFAULT_PLATO_CATALOG",
        "DEFAULT_MODEL_CATALOG",
    )

    def test_zero_forbidden_serving_math_or_shadow_catalogs_in_slice_a(self) -> None:
        pattern = re.compile(r"\b(" + "|".join(re.escape(s) for s in self.FORBIDDEN_SYMBOLS) + r")\b")
        hits: List[str] = []
        for rel in self.SLICE_A_FILES:
            fp = REPO_ROOT / rel
            text = fp.read_text(encoding="utf-8")
            for idx, line in enumerate(text.splitlines(), start=1):
                if pattern.search(line):
                    hits.append(f"{rel}:{idx}: {line.strip()}")
        self.assertEqual(hits, [], f"Forbidden custom math / shadow catalog symbols remain:\n" + "\n".join(hits))

    def test_bundle_manifest_parity_between_python_and_mjs(self) -> None:
        py_manifest = list(plato_bundle.RUNTIME_BUNDLE_MANIFEST)
        self.assertEqual(len(py_manifest), 177)
        mjs_text = (REPO_ROOT / "bin/platodoom.mjs").read_text(encoding="utf-8")
        m = re.search(r"const RUNTIME_BUNDLE_MANIFEST = \[(.*?)\];", mjs_text, re.DOTALL)
        self.assertIsNotNone(m)
        mjs_manifest = re.findall(r'"([^"]+)"', m.group(1))
        self.assertEqual(mjs_manifest, py_manifest)


class TestCatalogSSOTAndDualEngineRouting(unittest.TestCase):
    def test_gpu_tier_specs_binary_gib_and_display_labels(self) -> None:
        specs = plato_catalog.GPU_TIER_SPECS
        self.assertEqual(len(specs), 8)
        self.assertEqual(specs["A100"]["usable_vram_gib"], 39.5)
        self.assertEqual(specs["A100"]["usable_host_ram_gib"], 77.8)
        self.assertEqual(specs["A100"]["display_label"], "A100-40GB High-RAM")
        self.assertEqual(specs["A100"]["compute_capability"], "sm_80")
        self.assertEqual(specs["A100-80GB"]["usable_vram_gib"], 79.25)
        self.assertEqual(specs["A100-80GB"]["display_label"], "A100-80GB High-RAM")
        self.assertEqual(specs["H100"]["compute_capability"], "sm_90")
        self.assertEqual(specs["G4"]["usable_vram_gib"], 95.0)
        self.assertEqual(specs["G4"]["compute_capability"], "sm_120")

        for tier, meta in specs.items():
            self.assertNotIn("min_kv_headroom_gb", meta, tier)
            self.assertNotIn("max_stack_weights_gb", meta, tier)
            self.assertNotIn("max_num_seqs", meta, tier)

        # Inferring 79.2 GiB with sm_80 -> A100-80GB; with sm_90 -> H100
        self.assertEqual(
            plato_catalog._infer_hardware_tier_from_memory(79.2, compute_capability="sm_80"),
            "A100-80GB",
        )
        self.assertEqual(
            plato_catalog._infer_hardware_tier_from_memory(79.2, compute_capability="sm_90"),
            "H100",
        )

    def test_export_colab_catalog_payload_schema_v2_contract(self) -> None:
        payload = plato_catalog.export_colab_catalog_payload()
        self.assertEqual(payload["schema_version"], 2)
        self.assertEqual(payload["gdrive_models_dir"], "/content/drive/MyDrive/platodoom_models")
        self.assertIn("A100", payload["hardware_tiers"])
        self.assertIn("qwen4-cyberfrost-35b", payload["models"])
        self.assertIn("qwen4-obliteratus-35b", payload["models"])

        # Ensure zero legacy math keys in exported JSON
        serialized = json.dumps(payload)
        for forbidden in ("min_kv_headroom_gb", "max_stack_weights_gb", "free_kv_gb", "bnb_8bit", "nf4_4bit", "bitsandbytes"):
            self.assertNotIn(forbidden, serialized)

        # Verify all catalog cross-stage contracts pass
        contract_res = plato_catalog.verify_all_catalog_cross_stage_contracts()
        self.assertTrue(contract_res["ok"], contract_res)

    def test_dual_engine_router_rules_across_tiers(self) -> None:
        # Cyber-Frost on A100-40GB auto -> vLLM NVFP4 (22.14 GiB GPU-resident)
        r_cf_a100 = plato_catalog.select_engine_and_artifact(
            "qwen4-cyberfrost-35b",
            gpu_tier="A100",
            vram_total_gib=39.5,
            host_ram_avail_gib=77.8,
            disk_free_gib=120.0,
            compute_capability="sm_80",
            engine_preference="auto",
        )
        self.assertTrue(r_cf_a100["compatible"], r_cf_a100)
        self.assertEqual(r_cf_a100["engine"], "vllm")
        self.assertEqual(r_cf_a100["selected_precision"], "NVFP4")
        self.assertEqual(r_cf_a100["memory_placement"], "gpu_with_cpu_ple_offload")

        # Cyber-Frost on A100-40GB with --engine gguf -> llama.cpp GGUF (verified mmproj filename)
        r_cf_gguf = plato_catalog.select_engine_and_artifact(
            "qwen4-cyberfrost-35b",
            gpu_tier="A100",
            vram_total_gib=39.5,
            host_ram_avail_gib=77.8,
            disk_free_gib=120.0,
            engine_preference="gguf",
        )
        self.assertTrue(r_cf_gguf["compatible"], r_cf_gguf)
        self.assertEqual(r_cf_gguf["engine"], "llama.cpp")
        self.assertEqual(r_cf_gguf["selected_repo"], "freakyskittle/Cyber-Frost-35B-GGUF")
        self.assertEqual(r_cf_gguf["gguf_artifact"]["mmproj_filename"], "mmproj-Cyber-Frost-35B-F16.gguf")
        self.assertEqual(r_cf_gguf["memory_placement"], "hybrid_gpu_cpu_offload")

        # OBLITERATUS on A100-40GB auto -> llama.cpp GGUF Q4_K_M (Qwen4 PLE is CPU-offloaded -> hybrid_gpu_cpu_offload)
        r_ob_a100 = plato_catalog.select_engine_and_artifact(
            "qwen4-obliteratus-35b",
            gpu_tier="A100",
            vram_total_gib=39.5,
            host_ram_avail_gib=77.8,
            disk_free_gib=120.0,
            engine_preference="auto",
        )
        self.assertTrue(r_ob_a100["compatible"], r_ob_a100)
        self.assertEqual(r_ob_a100["engine"], "llama.cpp")
        self.assertEqual(r_ob_a100["selected_repo"], "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED-GGUF")
        self.assertEqual(r_ob_a100["memory_placement"], "hybrid_gpu_cpu_offload")

        # Flagship oversized 122B MoE on A100-40GB High-RAM auto -> llama.cpp GGUF Q4_K_M hybrid GPU+RAM
        r_122b_a100 = plato_catalog.select_engine_and_artifact(
            "qwen-122b-moe",
            gpu_tier="A100",
            vram_total_gib=39.5,
            host_ram_avail_gib=77.8,
            disk_free_gib=195.0,
            engine_preference="auto",
        )
        self.assertTrue(r_122b_a100["compatible"], r_122b_a100)
        self.assertEqual(r_122b_a100["engine"], "llama.cpp")
        self.assertEqual(r_122b_a100["selected_repo"], "unsloth/Qwen3.5-122B-A10B-GGUF")
        self.assertEqual(r_122b_a100["memory_placement"], "hybrid_gpu_cpu_offload")

        # OBLITERATUS Q8_0_BUNDLED (55.02 GiB) on A100 (39.5 GiB VRAM + 77.8 GiB RAM) -> hybrid GPU+CPU offload
        r_ob_q8_hybrid = plato_catalog.select_engine_and_artifact(
            "qwen4-obliteratus-35b",
            gpu_tier="A100",
            vram_total_gib=39.5,
            host_ram_avail_gib=77.8,
            disk_free_gib=120.0,
            engine_preference="llama.cpp",
            requested_precision="Q8_0_BUNDLED",
        )
        self.assertTrue(r_ob_q8_hybrid["compatible"], r_ob_q8_hybrid)
        self.assertEqual(r_ob_q8_hybrid["engine"], "llama.cpp")
        self.assertEqual(r_ob_q8_hybrid["memory_placement"], "hybrid_gpu_cpu_offload")

        # OBLITERATUS on A100-40GB with --engine vllm -> vLLM MXFP4_ONLINE
        r_ob_vllm = plato_catalog.select_engine_and_artifact(
            "qwen4-obliteratus-35b",
            gpu_tier="A100",
            vram_total_gib=39.5,
            host_ram_avail_gib=77.8,
            disk_free_gib=140.0,
            engine_preference="vllm",
        )
        self.assertTrue(r_ob_vllm["compatible"], r_ob_vllm)
        self.assertEqual(r_ob_vllm["engine"], "vllm")
        self.assertEqual(r_ob_vllm["selected_precision"], "MXFP4_ONLINE")
        self.assertEqual(r_ob_vllm["variant"]["online_quantization"], "mxfp4")

        # OBLITERATUS on A100-80GB auto -> vLLM BF16 (65.26 GiB GPU + 38.15 GiB PLE)
        r_ob_80 = plato_catalog.select_engine_and_artifact(
            "qwen4-obliteratus-35b",
            gpu_tier="A100-80GB",
            vram_total_gib=79.2,
            host_ram_avail_gib=155.0,
            disk_free_gib=140.0,
            engine_preference="auto",
        )
        self.assertTrue(r_ob_80["compatible"], r_ob_80)
        self.assertEqual(r_ob_80["engine"], "vllm")
        self.assertEqual(r_ob_80["selected_precision"], "BF16")

        # FS-032 Part 2: Official Qwen4 on A100-40GB High-RAM (auto, realistic Colab disk) adapts cleanly via vLLM MXFP4_ONLINE
        r_off_a100 = plato_catalog.select_engine_and_artifact(
            "qwen4-35b-official",
            gpu_tier="A100",
            vram_total_gib=39.5,
            host_ram_avail_gib=77.8,
            disk_free_gib=195.0,
            engine_preference="auto",
        )
        self.assertTrue(r_off_a100["compatible"], r_off_a100)
        self.assertEqual(r_off_a100["engine"], "vllm")
        self.assertEqual(r_off_a100["selected_precision"], "MXFP4_ONLINE")

        # Explicit --engine llama.cpp on qwen4-35b-official (no declared GGUF) still fails fast cleanly
        r_off_lc = plato_catalog.select_engine_and_artifact(
            "qwen4-35b-official",
            gpu_tier="A100",
            vram_total_gib=39.5,
            host_ram_avail_gib=77.8,
            disk_free_gib=195.0,
            engine_preference="llama.cpp",
        )
        self.assertFalse(r_off_lc["compatible"])
        self.assertIn("gguf", r_off_lc["diagnostic"].lower())

        # Undersized T4 / L4 still reject qwen4-35b-official purely from physical weights
        for small_tier in ("T4", "L4"):
            r_off_small = plato_catalog.select_engine_and_artifact(
                "qwen4-35b-official",
                gpu_tier=small_tier,
                disk_free_gib=195.0,
                engine_preference="auto",
            )
            self.assertFalse(r_off_small["compatible"], f"qwen4-35b-official must fail on {small_tier}")

        # Disk headroom gate (< disk_gib + 15.0 GiB) -> fails fast
        r_low_disk = plato_catalog.select_engine_and_artifact(
            "qwen4-cyberfrost-35b",
            gpu_tier="A100",
            vram_total_gib=39.5,
            host_ram_avail_gib=77.8,
            disk_free_gib=20.0,
            engine_preference="auto",
        )
        self.assertFalse(r_low_disk["compatible"])
        self.assertIn("disk", r_low_disk["diagnostic"].lower())

        # Explicit --gguf-repo / --gguf-file override forces llama.cpp
        r_custom_gguf = plato_catalog.select_engine_and_artifact(
            "qwen4-35b-official",
            gpu_tier="A100",
            vram_total_gib=39.5,
            host_ram_avail_gib=77.8,
            disk_free_gib=120.0,
            gguf_repo_id="someone/Custom-Qwen4-GGUF",
            gguf_file="Custom-Q4_K_M.gguf",
        )
        self.assertTrue(r_custom_gguf["compatible"])
        self.assertEqual(r_custom_gguf["engine"], "llama.cpp")
        self.assertEqual(r_custom_gguf["selected_repo"], "someone/Custom-Qwen4-GGUF")
        self.assertEqual(r_custom_gguf["gguf_artifact"]["filename"], "Custom-Q4_K_M.gguf")

    def test_download_ignore_patterns_runtime_packages_and_mtp_detection(self) -> None:
        gguf_ignores = plato_catalog.resolve_download_ignore_patterns(
            "qwen4-obliteratus-35b", engine="llama.cpp"
        )
        self.assertIn("*.safetensors", gguf_ignores)
        self.assertIn("*.safetensors.index.json", gguf_ignores)
        self.assertNotIn("*.gguf", gguf_ignores)

        vllm_ignores = plato_catalog.resolve_download_ignore_patterns(
            "qwen4-obliteratus-35b", engine="vllm"
        )
        self.assertIn("*.gguf", vllm_ignores)
        self.assertIn("gguf/*", vllm_ignores)
        self.assertNotIn("*.safetensors", vllm_ignores)

        pkgs_vllm = plato_catalog.resolve_required_runtime_packages("qwen-9b", engine="vllm")
        self.assertFalse(any("bitsandbytes" in p.lower() for p in pkgs_vllm))
        pkgs_llama = plato_catalog.resolve_required_runtime_packages("qwen4-obliteratus-35b", engine="llama.cpp")
        self.assertFalse(any("vllm" in p.lower() for p in pkgs_llama))
        self.assertFalse(any("bitsandbytes" in p.lower() for p in pkgs_llama))

        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "model.safetensors.index.json").write_text(
                json.dumps({"weight_map": {"model.layers.0.weight": "s1", "mtp.layers.0.weight": "s2"}}),
                encoding="utf-8",
            )
            self.assertTrue(plato_catalog.checkpoint_has_mtp_weights(d))
            (d / "model.safetensors.index.json").write_text(
                json.dumps({"weight_map": {"model.layers.0.weight": "s1"}}),
                encoding="utf-8",
            )
            self.assertFalse(plato_catalog.checkpoint_has_mtp_weights(d))


class TestConfigCacheModelSwarmAndApiClient(unittest.TestCase):
    def test_config_engine_gguf_and_gdrive_env_overrides(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            env = {
                "PLATODOOM_HOME": td,
                "PLATODOOM_CONFIG_DIR": td,
                "PLATODOOM_ENGINE": "gguf",
                "PLATODOOM_GGUF_REPO": "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED-GGUF",
                "PLATODOOM_GGUF_FILE": "*Q4_K_M*.gguf",
                "PLATODOOM_MAX_MODEL_LEN": "65536",
                "PLATODOOM_GDRIVE_MODELS_DIR": "/content/drive/MyDrive/custom_models",
            }
            cfg = plato_config.resolve_platodoom_config(cwd=td, env=env)
            self.assertEqual(cfg["default_engine"], "llama.cpp")
            self.assertEqual(cfg["gguf_repo_id"], "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED-GGUF")
            self.assertEqual(cfg["gguf_file"], "*Q4_K_M*.gguf")
            self.assertEqual(cfg["max_model_len"], 65536)
            self.assertEqual(cfg["storage"]["gdrive_models_dir"], "/content/drive/MyDrive/custom_models")

    def test_cache_model_gguf_shard_verification(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            for idx in (1, 2, 3):
                (d / f"Qwen4-35B-Q4_K_M-0000{idx}-of-00003.gguf").write_bytes(b"GGUF" + b"\x00" * 16)
            (d / "mmproj-BF16.gguf").write_bytes(b"GGUF" + b"\x00" * 16)
            ok_res = plato_cache_model.verify_local_checkpoint_shards(d)
            self.assertTrue(ok_res["verified"])
            self.assertEqual(ok_res["format"], "gguf")
            self.assertEqual(len(ok_res["gguf_files"]), 3)
            self.assertEqual(ok_res["mmproj_files"], ["mmproj-BF16.gguf"])

            # Removing shard 2 must fail fast
            (d / "Qwen4-35B-Q4_K_M-00002-of-00003.gguf").unlink()
            with self.assertRaises(ValueError):
                plato_cache_model.verify_local_checkpoint_shards(d)

    def test_swarm_and_api_client_routing_and_health_probe(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            sw_res = plato_swarm.allocate_directory_swarm(
                [f"{td}:2:A100:qwen4-cyberfrost-35b"],
                dry_run=True,
            )
            self.assertTrue(sw_res["ok"])
            self.assertEqual(sw_res["allocations"][0]["gpu_tier"], "A100")

        r_gpu = api_client.route_gpu_for_model_count(1, gpu_override="A100")
        self.assertEqual(r_gpu["gpu_type"], "A100")
        self.assertEqual(r_gpu["vram_gb"], 39.5)
        self.assertEqual(r_gpu["system_ram_gb"], 77.8)
        self.assertNotIn("est_peak", r_gpu)
        self.assertNotIn("kv_headroom_gb", r_gpu)

        # Dynamic model identifier resolution covers GGUF repos
        ids_ob = api_client.resolve_expected_model_identifiers("qwen4-obliteratus-35b")
        self.assertIn("qwen4-obliteratus-35b", ids_ob)
        self.assertIn("obliteratus/qwen4-35b-a3b-obliterated-gguf", ids_ob)

        # probe_colab_health + probe_colab_qwen_endpoint telemetry propagation & 60s hybrid timeout
        health_payload = {
            "status": "ok",
            "loaded": True,
            "model": "qwen4-obliteratus-35b",
            "engine": "llama.cpp",
            "checkpoint_id": "/content/models/Qwen4-Q4_K_M-00001-of-00003.gguf",
            "memory_placement": "hybrid_gpu_cpu_offload",
            "accelerator_name": "NVIDIA A100-SXM4-40GB",
            "gpu_tier": "A100",
            "compute_capability": "sm_80",
            "vram_total_gib": 39.5,
            "vram_free_gib": 14.8,
            "host_ram_total_gib": 77.8,
            "host_ram_available_gib": 42.1,
            "active_context_length": 65536,
            "vision": False,
        }
        models_payload = {
            "object": "list",
            "data": [
                {
                    "id": "qwen4-obliteratus-35b",
                    "object": "model",
                    "root": "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED-GGUF",
                    "engine": "llama.cpp",
                    "memory_placement": "hybrid_gpu_cpu_offload",
                    "active_context_length": 65536,
                    "max_model_len": 65536,
                    "vision": False,
                }
            ],
        }
        chat_payload = {"choices": [{"message": {"content": "OK"}}]}
        recorded_timeouts: List[Optional[float]] = []

        def _fake_open(req: Any, timeout: Optional[float] = 5.0) -> Any:
            recorded_timeouts.append(None if timeout is None else float(timeout))
            url = req.full_url
            if url.endswith("/health"):
                return _fake_http_response(health_payload)
            if url.endswith("/v1/models"):
                return _fake_http_response(models_payload)
            if url.endswith("/v1/chat/completions"):
                return _fake_http_response(chat_payload)
            raise AssertionError(f"Unexpected URL: {url}")

        with mock.patch.object(api_client, "_open_http_request", side_effect=_fake_open):
            probe = api_client.probe_colab_qwen_endpoint(
                "https://mock-a100.trycloudflare.com/v1",
                api_key="sk-test",
                timeout_sec=5.0,
                verify_inference=True,
                fetch_health=True,
                expected_model="qwen4-obliteratus-35b",
            )
        self.assertTrue(probe["online"])
        self.assertEqual(probe["engine"], "llama.cpp")
        self.assertEqual(probe["memory_placement"], "hybrid_gpu_cpu_offload")
        self.assertEqual(probe["gpu_tier"], "A100")
        self.assertEqual(probe["active_context_length"], 65536)
        self.assertEqual(probe["vram_total_gib"], 39.5)
        self.assertEqual(probe["host_ram_available_gib"], 42.1)
        # Point-in-time /v1/models and /health discovery probes remain strictly <= 5.0s
        for discovery_t in recorded_timeouts[:-1]:
            self.assertIsNotNone(discovery_t)
            self.assertLessEqual(float(discovery_t), 5.0)
        # FS-029: Final /v1/chat/completions readiness probe uses unbounded read timeout (None) instead of 15s/60s cutoffs
        self.assertIsNone(recorded_timeouts[-1])


class TestSessionSwitchShutdownStatusCliAndOmp(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.plato_home = Path(self.tmp_dir.name) / "plato_home"
        self.ws_dir = Path(self.tmp_dir.name) / "workspace"
        self.ws_dir.mkdir(parents=True, exist_ok=True)
        self.env_patch = mock.patch.dict(
            os.environ,
            {
                "PLATODOOM_HOME": str(self.plato_home),
                "PLATODOOM_CONFIG_DIR": str(self.plato_home),
                "PLATODOOM_RESPONSE_CACHE": "0",
            },
        )
        self.env_patch.start()

    def tearDown(self) -> None:
        self.env_patch.stop()
        self.tmp_dir.cleanup()

    def test_switch_model_409_switch_in_progress_fails_fast_without_tier_upgrade(self) -> None:
        sess = plato_session.PlatoSession(
            model_alias="qwen4-cyberfrost-35b",
            gpu_tier="A100",
            workspace_dir=self.ws_dir,
            endpoint_url="https://mock-a100.trycloudflare.com/v1",
            auto_attach_warm=False,
            no_colab=True,
        )
        upgrade_called = False

        def _cb(*_args: Any) -> Dict[str, Any]:
            nonlocal upgrade_called
            upgrade_called = True
            return {"endpoint_url": "https://upgraded.trycloudflare.com/v1", "gpu_tier": "H100"}

        err_409 = urllib.error.HTTPError(
            url="https://mock-a100.trycloudflare.com/v1/internal/switch-model",
            code=409,
            msg="Conflict",
            hdrs=None,  # type: ignore[arg-type]
            fp=io.BytesIO(json.dumps({"ok": False, "code": "switch_in_progress", "error": "Switch already running"}).encode("utf-8")),
        )
        with (
            mock.patch.object(plato_session, "inspect_endpoint_leases", return_value={"other_active_leases": []}),
            mock.patch.object(plato_session, "_open_session_http_request", side_effect=err_409),
        ):
            with self.assertRaises(RuntimeError) as ctx:
                sess.switch_model("qwen4-obliteratus-35b", provisioner_callback=_cb)

        self.assertFalse(upgrade_called, "HTTP 409 switch_in_progress must NEVER trigger tier upgrade!")
        self.assertIn("switch_in_progress", str(ctx.exception))

        # Conversely, HTTP 507 insufficient_vram MUST invoke provisioner_callback
        err_507 = urllib.error.HTTPError(
            url="https://mock-a100.trycloudflare.com/v1/internal/switch-model",
            code=507,
            msg="Insufficient Storage",
            hdrs=None,  # type: ignore[arg-type]
            fp=io.BytesIO(json.dumps({"ok": False, "code": "insufficient_vram", "diagnostic": "OOM"}).encode("utf-8")),
        )
        with (
            mock.patch.object(plato_session, "inspect_endpoint_leases", return_value={"other_active_leases": []}),
            mock.patch.object(plato_session, "_open_session_http_request", side_effect=err_507),
            mock.patch.object(
                plato_session,
                "probe_colab_qwen_endpoint",
                return_value={"online": True, "models": ["qwen4-35b-official"]},
            ),
            mock.patch.object(plato_session, "release_lease", return_value={"ok": True}),
            mock.patch.object(plato_session, "acquire_lease", return_value={"ok": True}),
        ):
            sw = sess.switch_model("qwen4-35b-official", provisioner_callback=_cb)
        self.assertTrue(upgrade_called)
        self.assertEqual(sw["transition_type"], "tier_upgrade")

    def test_owner_shutdown_calls_remote_internal_shutdown_and_borrower_does_not(self) -> None:
        # Owner path
        owner = plato_session.PlatoSession(
            model_alias="qwen-9b",
            gpu_tier="A100",
            workspace_dir=self.ws_dir,
            endpoint_url="https://mock-owner.trycloudflare.com/v1",
            bearer_token="sk-owner-secret",
            auto_attach_warm=False,
            no_colab=True,
        )
        owner.gpu_role = "owner"
        owner.owner_session_slug = owner.session_slug

        call_order: List[str] = []
        seen_shutdown_reqs: List[Dict[str, Any]] = []

        def _fake_http(req: Any, timeout: float = 6.0) -> Any:
            call_order.append("remote_shutdown")
            seen_shutdown_reqs.append(
                {
                    "url": req.full_url,
                    "auth": req.get_header("Authorization"),
                    "body": json.loads(req.data.decode("utf-8")),
                }
            )
            return _fake_http_response({"ok": True, "engine_stopped": True, "unassign_scheduled": True})

        def _fake_term(*_args: Any, **kwargs: Any) -> Dict[str, Any]:
            call_order.append("terminate_daemon")
            return {"ok": True, "kwargs": kwargs}

        with (
            mock.patch.object(
                plato_session,
                "inspect_endpoint_leases",
                return_value={"owner_session_slug": owner.session_slug, "other_active_leases": []},
            ),
            mock.patch.object(plato_session, "_open_session_http_request", side_effect=_fake_http),
            mock.patch.object(plato_session, "terminate_directory_daemon", side_effect=_fake_term),
            mock.patch.object(plato_session, "mark_endpoint_forced_offline", return_value={}),
            mock.patch.object(plato_session, "mark_endpoint_offline", return_value={}),
        ):
            res = owner.shutdown(force=False)

        self.assertTrue(res["ok"])
        self.assertEqual(call_order, ["remote_shutdown", "terminate_daemon"])
        self.assertEqual(seen_shutdown_reqs[0]["url"], "https://mock-owner.trycloudflare.com/v1/internal/shutdown")
        self.assertEqual(seen_shutdown_reqs[0]["auth"], "Bearer sk-owner-secret")
        self.assertIs(seen_shutdown_reqs[0]["body"]["unassign_runtime"], True)

        # Borrower detach path MUST NOT call /v1/internal/shutdown
        borrower = plato_session.PlatoSession(
            model_alias="qwen-9b",
            gpu_tier="A100",
            workspace_dir=self.ws_dir,
            endpoint_url="https://mock-owner.trycloudflare.com/v1",
            auto_attach_warm=False,
            no_colab=True,
        )
        borrower.gpu_role = "borrower"
        borrower.owner_session_slug = "other-owner-slug"
        borrower_http_called = False

        def _borrower_http(*_args: Any, **_kwargs: Any) -> Any:
            nonlocal borrower_http_called
            borrower_http_called = True
            return _fake_http_response({})

        with (
            mock.patch.object(
                plato_session,
                "inspect_endpoint_leases",
                return_value={"owner_session_slug": "other-owner-slug", "owner_alive": True, "other_active_leases": []},
            ),
            mock.patch.object(plato_session, "_open_session_http_request", side_effect=_borrower_http),
            mock.patch.object(plato_session, "release_lease", return_value={"ok": True}),
        ):
            bres = borrower.shutdown(force=False)
        self.assertTrue(bres["ok"])
        self.assertEqual(bres["action"], "detached")
        self.assertFalse(borrower_http_called, "Borrower detach must NEVER call /v1/internal/shutdown!")

    def test_status_live_health_telemetry_and_model_slash_flags(self) -> None:
        sess = plato_session.PlatoSession(
            model_alias="qwen4-obliteratus-35b",
            gpu_tier="A100",
            workspace_dir=self.ws_dir,
            endpoint_url="https://mock-a100.trycloudflare.com/v1",
            auto_attach_warm=False,
            no_colab=True,
        )
        live_health = {
            "ok": True,
            "status": "ok",
            "loaded": True,
            "engine": "llama.cpp",
            "checkpoint_id": "/content/models/Qwen4-Q4_K_M-00001-of-00003.gguf",
            "memory_placement": "hybrid_gpu_cpu_offload",
            "accelerator_name": "NVIDIA A100-SXM4-40GB",
            "gpu_tier": "A100",
            "compute_capability": "sm_80",
            "vram_total_gib": 39.5,
            "vram_free_gib": 14.8,
            "host_ram_total_gib": 77.8,
            "host_ram_available_gib": 42.1,
            "active_context_length": 65536,
            "vision": False,
        }
        with mock.patch.object(plato_session, "probe_colab_health", return_value=live_health):
            st = sess.handle_slash_command("/status")
        self.assertTrue(st["ok"])
        self.assertEqual(st["engine"], "llama.cpp")
        self.assertEqual(st["active_context_length"], 65536)
        self.assertIn("A100-40GB High-RAM", st["output"])
        self.assertIn("39.5 GiB", st["output"])
        self.assertIn("llama.cpp (hybrid_gpu_cpu_offload)", st["output"])
        self.assertIn("65,536", st["output"])

        # /model slash command parses --engine, --gguf-repo, --gguf-file, --max-model-len
        captured_sw: Dict[str, Any] = {}

        def _fake_sw(target: str, **kwargs: Any) -> Dict[str, Any]:
            captured_sw["target"] = target
            captured_sw.update(kwargs)
            return {
                "ok": True,
                "previous_model": sess.active_model,
                "active_model": target,
                "hf_repo_id": "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED",
                "transition_mode": "hot_swap",
                "gpu_tier": "A100",
                "messages_preserved": len(sess.messages),
            }

        with mock.patch.object(sess, "switch_model", side_effect=_fake_sw):
            m_res = sess.handle_slash_command(
                "/model qwen4-obliteratus-35b --engine llama.cpp --gguf-repo OBLITERATUS/Qwen4-35B-A3B-OBLITERATED-GGUF --gguf-file *Q4_K_M*.gguf --max-model-len 65536"
            )
        self.assertTrue(m_res["ok"])
        self.assertEqual(captured_sw["target"], "qwen4-obliteratus-35b")
        self.assertEqual(captured_sw["engine_preference"], "llama.cpp")
        self.assertEqual(captured_sw["gguf_repo_id"], "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED-GGUF")
        self.assertEqual(captured_sw["gguf_file"], "*Q4_K_M*.gguf")
        self.assertEqual(captured_sw["max_model_len"], 65536)

    def test_cli_flags_omp_llama_cpp_overflow_and_mjs_index_cleanup(self) -> None:
        parser = plato_cli.build_arg_parser()
        parsed = parser.parse_args(
            [
                "-m",
                "qwen4-obliteratus-35b",
                "--engine",
                "gguf",
                "--gguf-repo",
                "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED-GGUF",
                "--gguf-file",
                "*Q4_K_M*.gguf",
                "--max-model-len",
                "32768",
            ]
        )
        self.assertEqual(parsed.engine, "gguf")
        self.assertEqual(parsed.gguf_repo_id, "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED-GGUF")
        self.assertEqual(parsed.gguf_file, "*Q4_K_M*.gguf")
        self.assertEqual(parsed.max_model_len, 32768)

        # llama.cpp exceed_context_size_error parsing in omp_qwen_adapter
        ov1 = omp_qwen_adapter.parse_vllm_context_overflow_error(
            '{"error":{"code":400,"message":"request (18432 tokens) exceeds the available context size (16384 tokens), try increasing it","type":"exceed_context_size_error","n_prompt_tokens":18432,"n_ctx":16384}}'
        )
        self.assertIsNotNone(ov1)
        assert ov1 is not None
        self.assertEqual(ov1["input_tokens"], 18432)
        self.assertEqual(ov1["max_model_len"], 16384)

        # Also test JSON-only n_prompt_tokens / n_ctx form
        ov2 = omp_qwen_adapter.parse_vllm_context_overflow_error(
            '{"error":{"type":"exceed_context_size_error","n_prompt_tokens":22000,"n_ctx":16384}}'
        )
        self.assertIsNotNone(ov2)
        assert ov2 is not None
        self.assertEqual(ov2["input_tokens"], 22000)
        self.assertEqual(ov2["max_model_len"], 16384)

        # Verify src/index.mjs has no static catalog exports and aligned defaults (isolated from host ~/.platodoom)
        isolated_cfg_dir = str(Path(self.tmp_dir.name) / "isolated_js_cfg")
        node_script = (
            "import * as mod from './src/index.mjs';"
            f"const cfg = mod.resolvePlatoConfig({{}}, {json.dumps(str(self.ws_dir))}, "
            f"{{ PLATODOOM_CONFIG_DIR: {json.dumps(isolated_cfg_dir)}, PLATODOOM_ENGINE: 'gguf' }});"
            "console.log(JSON.stringify({"
            "has_hw: 'HARDWARE_TIER_SPECS' in mod,"
            "has_cat: 'BUILTIN_MODEL_CATALOG' in mod,"
            "has_loader: typeof mod.loadModelCatalog === 'function',"
            "default_access: cfg.default_access,"
            "tunnel_provider: cfg.auth.tunnel_provider,"
            "default_engine: cfg.default_engine,"
            "gdrive_models_dir: cfg.storage.gdrive_models_dir"
            "}));"
        )
        proc = subprocess.run(
            ["node", "--input-type=module", "-e", node_script],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        js_out = json.loads(proc.stdout.strip())
        self.assertFalse(js_out["has_hw"])
        self.assertFalse(js_out["has_cat"])
        self.assertTrue(js_out["has_loader"])
        self.assertEqual(js_out["default_access"], "confirm-writes")
        self.assertEqual(js_out["tunnel_provider"], "ngrok")
        self.assertEqual(js_out["default_engine"], "llama.cpp")
        self.assertEqual(js_out["gdrive_models_dir"], "/content/drive/MyDrive/platodoom_models")


if __name__ == "__main__":
    unittest.main()
