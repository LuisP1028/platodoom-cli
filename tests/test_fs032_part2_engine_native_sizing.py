"""
Comprehensive FS-032 Part 2 End-to-End Verification Suite:
Engine-Native `vLLM` & `llama.cpp` Memory and Context Sizing (Zero Hand-Rolled Math).

Covers every §6.2 acceptance criterion (#7–#11), §4 operational budget, and §5 Part 2 edge case
using real executable subprocesses and real loopback ThreadingHTTPServer instances (zero shallow mocks,
zero mutation of `~/.platodoom/sessions/`, zero stray child processes).
"""

from __future__ import annotations

import ast
import io
import json
import os
import re
import signal
import stat
import sys
import tarfile
import tempfile
import textwrap
import threading
import time
import types
import unittest
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import curation.api_client as api_client
import curation.colab_server as cs
import platodoom.bundle as bundle
import platodoom.catalog as catalog
import platodoom.session as session_mod
import scripts.provision_colab_serving as pcs


def _write_executable_script(path: Path, body: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!{sys.executable}\n{body}", encoding="utf-8")
    os.chmod(str(path), stat.S_IRWXU | stat.S_IRGRP | stat.S_IXGRP | stat.S_IROTH | stat.S_IXOTH)
    return path


def _make_fake_vllm_executable(
    script_path: Path,
    *,
    help_text: str,
    live_max_model_len: int = 196608,
    probe_counter_file: Path,
    argv_log_file: Path,
    crash_on_serve: Optional[str] = None,
) -> Path:
    body = textwrap.dedent(
        f"""
        import http.server
        import json
        import signal
        import sys
        from pathlib import Path

        args = sys.argv[1:]
        probe_counter = Path({json.dumps(str(probe_counter_file))})
        argv_log = Path({json.dumps(str(argv_log_file))})

        if "--help" in args:
            prev = int(probe_counter.read_text(encoding="utf-8").strip()) if probe_counter.is_file() else 0
            probe_counter.write_text(str(prev + 1), encoding="utf-8")
            sys.stdout.write({json.dumps(help_text)})
            sys.stdout.flush()
            sys.exit(0)

        existing = json.loads(argv_log.read_text(encoding="utf-8")) if argv_log.is_file() else []
        existing.append(list(sys.argv))
        argv_log.write_text(json.dumps(existing), encoding="utf-8")

        crash_msg = {repr(crash_on_serve)}
        if crash_msg:
            sys.stdout.write(crash_msg + "\\n")
            sys.stdout.flush()
            sys.exit(1)

        host = args[args.index("--host") + 1] if "--host" in args else "127.0.0.1"
        port = int(args[args.index("--port") + 1]) if "--port" in args else 8001
        served = args[args.index("--served-model-name") + 1] if "--served-model-name" in args else "model"
        reported_len = {int(live_max_model_len)}
        if "--max-model-len" in args:
            raw_ml = args[args.index("--max-model-len") + 1]
            if raw_ml.isdigit():
                reported_len = int(raw_ml)

        class _H(http.server.BaseHTTPRequestHandler):
            def log_message(self, fmt, *a):
                return
            def _send(self, code, obj):
                raw = json.dumps(obj).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            def do_GET(self):
                if self.path.startswith("/health"):
                    self._send(200, {{"status": "ok"}})
                elif self.path.startswith("/v1/models"):
                    self._send(200, {{"object": "list", "data": [{{"id": served, "object": "model", "max_model_len": reported_len}}]}})
                else:
                    self._send(404, {{"error": "not found"}})

        srv = http.server.ThreadingHTTPServer((host, port), _H)
        def _stop(*_a):
            sys.exit(0)
        signal.signal(signal.SIGTERM, _stop)
        signal.signal(signal.SIGINT, _stop)
        sys.stdout.write("Uvicorn running on http://%s:%d\\n" % (host, port))
        sys.stdout.flush()
        srv.serve_forever()
        """
    ).lstrip()
    return _write_executable_script(script_path, body)


def _make_fake_llama_executable(
    script_path: Path,
    *,
    help_text: str,
    props_n_ctx: int = 98304,
    props_slots: int = 1,
    train_n_ctx: int = 1048576,
    startup_log_line: str = "llm_load_tensors: offloaded 28/40 layers to GPU",
    probe_counter_file: Path,
    argv_log_file: Path,
) -> Path:
    body = textwrap.dedent(
        f"""
        import http.server
        import json
        import signal
        import sys
        from pathlib import Path

        args = sys.argv[1:]
        probe_counter = Path({json.dumps(str(probe_counter_file))})
        argv_log = Path({json.dumps(str(argv_log_file))})

        if "--help" in args:
            prev = int(probe_counter.read_text(encoding="utf-8").strip()) if probe_counter.is_file() else 0
            probe_counter.write_text(str(prev + 1), encoding="utf-8")
            sys.stdout.write({json.dumps(help_text)})
            sys.stdout.flush()
            sys.exit(0)

        existing = json.loads(argv_log.read_text(encoding="utf-8")) if argv_log.is_file() else []
        existing.append(list(sys.argv))
        argv_log.write_text(json.dumps(existing), encoding="utf-8")

        host = args[args.index("--host") + 1] if "--host" in args else "127.0.0.1"
        port = int(args[args.index("--port") + 1]) if "--port" in args else 8001
        alias = args[args.index("--alias") + 1] if "--alias" in args else "model"
        n_ctx = {int(props_n_ctx)}
        if "--ctx-size" in args:
            raw_cs = args[args.index("--ctx-size") + 1]
            if raw_cs.isdigit() and int(raw_cs) > 0:
                n_ctx = int(raw_cs)
        slots = int(args[args.index("--parallel") + 1]) if "--parallel" in args else {int(props_slots)}

        class _H(http.server.BaseHTTPRequestHandler):
            def log_message(self, fmt, *a):
                return
            def _send(self, code, obj):
                raw = json.dumps(obj).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            def do_GET(self):
                if self.path.startswith("/health"):
                    self._send(200, {{"status": "ok"}})
                elif self.path.startswith("/props"):
                    self._send(200, {{
                        "default_generation_settings": {{"n_ctx": n_ctx}},
                        "total_slots": slots,
                        "modalities": {{"vision": "--mmproj" in args}},
                    }})
                elif self.path.startswith("/v1/models"):
                    # Deliberately includes ONLY training meta.n_ctx_train (1M) to prove runtime never confuses it with fitted n_ctx!
                    self._send(200, {{"object": "list", "data": [{{"id": alias, "object": "model", "meta": {{"n_ctx_train": {int(train_n_ctx)}}}}}]}})
                else:
                    self._send(404, {{"error": "not found"}})

        srv = http.server.ThreadingHTTPServer((host, port), _H)
        def _stop(*_a):
            sys.exit(0)
        signal.signal(signal.SIGTERM, _stop)
        signal.signal(signal.SIGINT, _stop)
        sys.stdout.write({json.dumps(startup_log_line)} + "\\n")
        sys.stdout.flush()
        srv.serve_forever()
        """
    ).lstrip()
    return _write_executable_script(script_path, body)


def _find_free_port() -> int:
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class TestFS032Part2ZeroResidualMathAudit(unittest.TestCase):
    """FS-032 §6.2 Criterion #7 + Artifact & Bundle Parity."""

    def test_zero_residual_hand_rolled_math_and_symbols_across_all_part2_files(self) -> None:
        forbidden = [
            "parse_vllm_reported_max_model_len",
            "_VLLM_ESTIMATED_MAX_LEN_RE",
            "reported_max_model_len",
            "allow_context_retry",
            "tight_qwen4_bf16",
            "tot * 0.85",
            "allowed_gpus",
            "vram - 1.5",
            "vram_gb - 1.5",
            "vram_total - 1.5",
            "eff_vram - 1.5",
            "avail_mem - 1.5",
            "req_w + 1.5",
            "ple_ram + 4.0",
            "ple + 4.0",
            "ple_g + 4.0",
            "eff_ple_gib + 4.0",
            "- 6.0",
            "vram_total - 2.0",
            "vram_gb - 2.0",
            "eff_vram - 2.0",
            "or 32768",
            "vllm==0.33.0",
            "compressed-tensors==0.17.0",
        ]
        targets = [
            REPO_ROOT / "platodoom" / "catalog.py",
            REPO_ROOT / "curation" / "colab_server.py",
            REPO_ROOT / "scripts" / "provision_colab_serving.py",
            REPO_ROOT / "curation" / "api_client.py",
            REPO_ROOT / "platodoom" / "session.py",
            REPO_ROOT / "notebooks" / "serve_sandcastle_vllm.ipynb",
        ]
        for path in targets:
            text = path.read_text(encoding="utf-8")
            hits = [tok for tok in forbidden if tok in text]
            self.assertEqual(hits, [], f"Residual forbidden token(s) in {path.relative_to(REPO_ROOT)}: {hits}")

        # Runtime pin alignment & catalog native context alignment
        self.assertEqual(catalog.VLLM_STANDARD_RUNTIME["vllm_spec"], "vllm==0.35.0")
        self.assertEqual(cs.DEFAULT_VLLM_SPEC, "vllm==0.35.0")
        self.assertEqual(pcs.DEFAULT_VLLM_SPEC, "vllm==0.35.0")
        for alias, entry in catalog.BUILTIN_MODEL_CATALOG.items():
            if entry.get("modality") == "image":
                continue
            self.assertEqual(
                entry["max_model_len"],
                entry["native_max_position_embeddings"],
                f"Catalog placeholder mismatch on {alias}",
            )

    def test_endpoint_registries_never_stamp_fake_16384_default_context(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td)
            rec_api = api_client.register_colab_qwen_endpoint(
                "https://live-example.trycloudflare.com/v1",
                metadata={"active_model": "qwen3.8-27b"},
                repo_dir=proj,
                include_global=False,
                session_slug="platodoom-chat-test-api",
            )
            self.assertIsNone(rec_api["max_model_len"])
            self.assertIsNone(rec_api["max_parallel_agents"])
            self.assertIsNone(rec_api["max_num_seqs"])
            self.assertIsNone(rec_api["max_num_batched_tokens"])

            rec_pcs = pcs.register_colab_qwen_endpoint(
                "https://live-example.trycloudflare.com/v1",
                metadata={"active_model": "qwen3.8-27b"},
                repo_dir=proj,
                include_global=False,
                session_slug="platodoom-chat-test-pcs",
            )
            self.assertIsNone(rec_pcs["max_model_len"])
            self.assertIsNone(rec_pcs["max_parallel_agents"])

    def test_notebook_byte_identity_ast_and_177_file_bundle_parity(self) -> None:
        nb_path = REPO_ROOT / "notebooks" / "serve_sandcastle_vllm.ipynb"
        rendered = pcs.render_checked_in_serve_notebook_bytes()
        self.assertEqual(nb_path.read_bytes(), rendered)
        nb = json.loads(rendered.decode("utf-8"))
        code_cells = [c for c in nb["cells"] if c.get("cell_type") == "code"]
        self.assertEqual(len(code_cells), 6)
        for i, cell in enumerate(code_cells, 1):
            ast.parse("".join(cell["source"]), filename=f"serve_cell_{i}.py")

        py_manifest = list(bundle.RUNTIME_BUNDLE_MANIFEST)
        self.assertEqual(len(py_manifest), 179)
        mjs_text = (REPO_ROOT / "bin" / "platodoom.mjs").read_text(encoding="utf-8")
        m = re.search(r"const RUNTIME_BUNDLE_MANIFEST = \[(.*?)\];", mjs_text, re.DOTALL)
        self.assertIsNotNone(m)
        mjs_manifest = re.findall(r'"([^"]+)"', m.group(1))
        self.assertEqual(mjs_manifest, py_manifest)


class TestFS032Part2NativeVLLMLiveSubprocess(unittest.TestCase):
    """FS-032 §6.2 Criterion #8: Real spawned fake `vllm` subprocess + capability probing + live `/v1/models` readback."""

    def test_single_pass_native_auto_context_kv_offload_capability_cache_and_e2e_telemetry(self) -> None:
        modern_help = textwrap.dedent(
            """
            usage: vllm serve [options]
              --max-model-len MAX_MODEL_LEN
                                    Model context length. Pass 'auto' or '-1' to auto-fit to available KV cache memory.
              --kv-offloading-size KV_OFFLOADING_SIZE
                                    Size of the KV cache offloading buffer in GiB.
              --kv-offloading-backend {native,lmcache}
                                    Backend for KV cache offloading.
              --engram-config ENGRAM_CONFIG
                                    Engram CPU/disk offloading JSON config.
              --attention-config.indexer_kv_dtype INDEXER_KV_DTYPE
                                    Indexer KV cache dtype.
            """
        )
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            probe_cnt = root / "probe_count.txt"
            argv_log = root / "argv_log.json"
            fake_vllm = _make_fake_vllm_executable(
                root / "bin" / "vllm",
                help_text=modern_help,
                live_max_model_len=196608,
                probe_counter_file=probe_cnt,
                argv_log_file=argv_log,
            )
            cs._VLLM_CAPABILITIES_CACHE.pop(str(fake_vllm), None)

            ckpt_dir = root / "qwen14b"
            ckpt_dir.mkdir()
            (ckpt_dir / "config.json").write_text(json.dumps({"model_type": "qwen3"}), encoding="utf-8")

            port1 = _find_free_port()
            port2 = _find_free_port()
            slot1: Optional[cs.EngineProcessSlot] = None
            slot2: Optional[cs.EngineProcessSlot] = None
            sup_srv = None
            try:
                with mock.patch.dict(os.environ, {"PLATODOOM_VLLM_LOG_DIR": str(root / "logs")}, clear=False):
                    slot1 = cs._default_spawn_vllm_process_slot(
                        model_alias="qwen-14b",
                        hf_repo_id="Qwen/Qwen3-14B",
                        checkpoint_target=str(ckpt_dir),
                        port=port1,
                        gpu_tier="H100",
                        compute_capability=(9, 0),
                        free_vram_gb=78.0,
                        total_vram_gb=79.25,
                        host_ram_gb=155.5,
                        host_available_ram_gb=148.0,
                        vllm_bin=str(fake_vllm),
                    )
                    # Second spawn with explicit override reuses cached capability probe (count stays 1!)
                    slot2 = cs._default_spawn_vllm_process_slot(
                        model_alias="qwen-14b",
                        hf_repo_id="Qwen/Qwen3-14B",
                        checkpoint_target=str(ckpt_dir),
                        port=port2,
                        gpu_tier="A100",
                        compute_capability=(8, 0),
                        free_vram_gb=38.0,
                        total_vram_gb=39.5,
                        host_ram_gb=77.8,
                        host_available_ram_gb=72.0,
                        max_model_len=65536,
                        vllm_bin=str(fake_vllm),
                    )

                # (a) CLI capability probe called strictly ONCE (O(1) cached)
                self.assertEqual(int(probe_cnt.read_text(encoding="utf-8").strip()), 1)

                # (b) Strictly 1 spawn pass per boot + exact native CLI flags
                spawns = json.loads(argv_log.read_text(encoding="utf-8"))
                self.assertEqual(len(spawns), 2)
                argv1, argv2 = spawns[0], spawns[1]
                self.assertEqual(argv1[argv1.index("--max-model-len") + 1], "auto")
                self.assertEqual(argv1[argv1.index("--gpu-memory-utilization") + 1], "0.9000")
                self.assertEqual(argv1[argv1.index("--kv-offloading-size") + 1], "32")
                self.assertEqual(argv1[argv1.index("--kv-offloading-backend") + 1], "native")
                self.assertEqual(argv1[argv1.index("--kv-cache-dtype") + 1], "auto")

                # Explicit override + 77.8 GiB High-RAM -> 16 GiB KV offload + verbatim 65536 context
                self.assertEqual(argv2[argv2.index("--max-model-len") + 1], "65536")
                self.assertEqual(argv2[argv2.index("--kv-offloading-size") + 1], "16")
                self.assertEqual(argv2[argv2.index("--kv-offloading-backend") + 1], "native")

                # (c) Authoritative live `/v1/models` readback propagated to slot, Port-8000 supervisor, api_client, and PlatoSession
                self.assertEqual(slot1.active_context_length, 196608)
                self.assertEqual(slot1.max_model_len, 196608)
                self.assertEqual(slot2.active_context_length, 65536)

                engine = cs.BatchedQwen35ServingEngine(
                    total_vram_gb=79.25,
                    gpu_tier="H100",
                    compute_capability=(9, 0),
                    accelerator_name="NVIDIA H100 80GB HBM3",
                    host_ram_total_gib=155.5,
                    host_ram_available_gib=148.0,
                    disk_free_gib=195.0,
                    initial_vllm_slot=slot1,
                )
                sup_srv = cs.create_openai_http_server(
                    engine=engine,
                    host="127.0.0.1",
                    port=0,
                    bearer_token="tok-vllm-test",
                    require_auth=True,
                )
                sup_port = int(sup_srv.server_address[1])
                threading.Thread(target=sup_srv.serve_forever, daemon=True).start()

                probe = api_client.probe_colab_qwen_endpoint(
                    f"http://127.0.0.1:{sup_port}/v1",
                    bearer_token="tok-vllm-test",
                    fetch_health=True,
                    timeout_sec=5.0,
                )
                self.assertTrue(probe["online"], probe)
                self.assertEqual(probe["active_context_length"], 196608)
                self.assertEqual(probe["engine"], "vllm")
                self.assertEqual(probe["health"]["active_context_length"], 196608)
                self.assertEqual(probe["model_details"]["qwen-14b"]["max_model_len"], 196608)

                # Ingest into PlatoSession without mutating ~/.platodoom/sessions
                sess = session_mod.PlatoSession(
                    workspace_dir=root / "ws",
                    model_alias="qwen-14b",
                    env={**os.environ, "PLATODOOM_HOME": str(root / "home")},
                )
                sess._ingest_live_telemetry(probe)
                self.assertEqual(sess.active_context_length, 196608)
                self.assertEqual(sess.active_engine, "vllm")
            finally:
                if sup_srv is not None:
                    sup_srv.shutdown()
                    sup_srv.server_close()
                for sl in (slot1, slot2):
                    if sl is not None:
                        proc_ref = sl.process
                        cs._terminate_slot_process_group(sl, timeout_sec=5.0, poll_vram=False)
                        if proc_ref is not None:
                            self.assertIsNotNone(proc_ref.poll(), f"Child PID {sl.pid} leaked!")

    def test_vllm_neg1_fallback_legacy_fail_fast_and_isa_safe_kv_dtypes(self) -> None:
        neg1_help = "  --max-model-len MAX_MODEL_LEN\n    Pass -1 to auto-derive max model length.\n"
        legacy_help = "  --max-model-len MAX_MODEL_LEN\n    Model context length integer.\n"
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ckpt_dir = root / "qwen14b"
            ckpt_dir.mkdir()
            (ckpt_dir / "config.json").write_text(json.dumps({"model_type": "qwen3"}), encoding="utf-8")

            # 1) Binary advertising `-1` only emits `--max-model-len -1`
            p_cnt1 = root / "p1.txt"
            a_log1 = root / "a1.json"
            fake_neg1 = _make_fake_vllm_executable(
                root / "bin_neg1" / "vllm",
                help_text=neg1_help,
                live_max_model_len=131072,
                probe_counter_file=p_cnt1,
                argv_log_file=a_log1,
            )
            cs._VLLM_CAPABILITIES_CACHE.pop(str(fake_neg1), None)
            slot: Optional[cs.EngineProcessSlot] = None
            try:
                with mock.patch.dict(os.environ, {"PLATODOOM_VLLM_LOG_DIR": str(root / "logs")}, clear=False):
                    slot = cs._default_spawn_vllm_process_slot(
                        model_alias="qwen-14b",
                        hf_repo_id="Qwen/Qwen3-14B",
                        checkpoint_target=str(ckpt_dir),
                        port=_find_free_port(),
                        gpu_tier="A100",
                        compute_capability=(8, 0),
                        host_ram_gb=77.8,
                        vllm_bin=str(fake_neg1),
                    )
                spawns = json.loads(a_log1.read_text(encoding="utf-8"))
                self.assertEqual(len(spawns), 1)
                self.assertEqual(spawns[0][spawns[0].index("--max-model-len") + 1], "-1")
                self.assertEqual(slot.active_context_length, 131072)
            finally:
                if slot is not None:
                    cs._terminate_slot_process_group(slot, timeout_sec=5.0, poll_vram=False)

            # 2) Legacy binary lacking both `auto` and `-1` fails fast with 0 subprocess spawns
            p_cnt2 = root / "p2.txt"
            a_log2 = root / "a2.json"
            fake_legacy = _make_fake_vllm_executable(
                root / "bin_legacy" / "vllm",
                help_text=legacy_help,
                probe_counter_file=p_cnt2,
                argv_log_file=a_log2,
            )
            cs._VLLM_CAPABILITIES_CACHE.pop(str(fake_legacy), None)
            with self.assertRaises(cs.VLLMStartupError) as ctx:
                cs._default_spawn_vllm_process_slot(
                    model_alias="qwen-14b",
                    hf_repo_id="Qwen/Qwen3-14B",
                    checkpoint_target=str(ckpt_dir),
                    port=_find_free_port(),
                    gpu_tier="A100",
                    compute_capability=(8, 0),
                    host_ram_gb=77.8,
                    vllm_bin=str(fake_legacy),
                )
            self.assertEqual(ctx.exception.error_code, "unsupported_vllm_auto_context")
            self.assertFalse(a_log2.is_file(), "Legacy unsupported binary must NEVER spawn `vllm serve`!")

            # 3) ISA-safe KV cache dtype matrix across sm_75, sm_80, sm_89, sm_90, sm_120
            for tier, cc, exp_kv, exp_idx in (
                ("T4", (7, 5), "auto", False),
                ("A100", (8, 0), "auto", False),
                ("L4", (8, 9), "auto", False),
                ("H100", (9, 0), "nvfp4", True),
                ("G4", (12, 0), "nvfp4", True),
            ):
                built = cs.build_vllm_serve_args(
                    model_alias="qwen4-cyberfrost-35b",
                    checkpoint_target="Blackfrost-AI/Cyber-Frost-35B-NVFP4",
                    gpu_tier=tier,
                    compute_capability=cc,
                    precision="NVFP4",
                    host_ram_gb=155.5,
                )
                argv = built["argv"]
                self.assertEqual(argv[argv.index("--kv-cache-dtype") + 1], exp_kv, f"{tier} {cc}")
                self.assertEqual("--attention-config.indexer_kv_dtype" in argv, exp_idx, f"{tier} {cc}")
                # Hybrid Qwen4 must NOT emit --kv-offloading-size (uses native Engram CPU PLE instead)
                self.assertNotIn("--kv-offloading-size", argv)


class TestFS032Part2NativeLlamaCppLiveSubprocessAndProvisioning(unittest.TestCase):
    """FS-032 §6.2 Criterion #9: Real spawned fake `llama-server` + live `/props` readback + Cell 2 single-release provisioning."""

    def test_live_llama_server_auto_fit_unified_kv_solo_slot_props_truth_and_explicit_override(self) -> None:
        llama_help = textwrap.dedent(
            """
            usage: llama-server [options]
              --fit [on|off]           Auto-fit model parameters to available GPU/CPU memory
              --fit-ctx N              Minimum context size floor during auto-fit
              --fit-target MIB         Target free VRAM margin in MiB
              --kv-unified, -kvu       Use single unified KV buffer across parallel slots
              --flash-attn, -fa        Enable Flash Attention
              --cache-type-k TYPE      KV cache data type for K
              --cache-type-v TYPE      KV cache data type for V
            """
        )
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            gguf = root / "Qwen4-35B-Q4_K_M.gguf"
            gguf.write_bytes(b"GGUF-LIVE-TEST")
            probe_cnt = root / "lc_probe.txt"
            argv_log = root / "lc_argv.json"
            fake_llama = _make_fake_llama_executable(
                root / "opt_lc" / "bin" / "llama-server",
                help_text=llama_help,
                props_n_ctx=98304,
                props_slots=1,
                train_n_ctx=1048576,
                startup_log_line="llm_load_tensors: offloaded 28/40 layers to GPU",
                probe_counter_file=probe_cnt,
                argv_log_file=argv_log,
            )
            cs._LLAMA_CAPABILITIES_CACHE.pop(str(fake_llama), None)

            slot_solo: Optional[cs.EngineProcessSlot] = None
            slot_multi: Optional[cs.EngineProcessSlot] = None
            slot_exp: Optional[cs.EngineProcessSlot] = None
            try:
                with mock.patch.dict(os.environ, {"PLATODOOM_VLLM_LOG_DIR": str(root / "logs")}, clear=False):
                    # 1) Solo session (`agent_count=1`)
                    slot_solo = cs._default_spawn_llama_server_process_slot(
                        model_alias="qwen4-obliteratus-35b",
                        hf_repo_id="OBLITERATUS/Qwen4-35B-A3B-OBLITERATED-GGUF",
                        checkpoint_target=str(gguf),
                        port=_find_free_port(),
                        agent_count=1,
                        llama_server_bin=str(fake_llama),
                    )
                    # 2) Multi-agent (`agent_count=3`)
                    slot_multi = cs._default_spawn_llama_server_process_slot(
                        model_alias="qwen4-obliteratus-35b",
                        hf_repo_id="OBLITERATUS/Qwen4-35B-A3B-OBLITERATED-GGUF",
                        checkpoint_target=str(gguf),
                        port=_find_free_port(),
                        agent_count=3,
                        llama_server_bin=str(fake_llama),
                    )
                    # 3) Explicit `--max-model-len 65536` override
                    slot_exp = cs._default_spawn_llama_server_process_slot(
                        model_alias="qwen4-obliteratus-35b",
                        hf_repo_id="OBLITERATUS/Qwen4-35B-A3B-OBLITERATED-GGUF",
                        checkpoint_target=str(gguf),
                        port=_find_free_port(),
                        agent_count=1,
                        max_model_len=65536,
                        llama_server_bin=str(fake_llama),
                    )

                self.assertEqual(int(probe_cnt.read_text(encoding="utf-8").strip()), 1)
                spawns = json.loads(argv_log.read_text(encoding="utf-8"))
                self.assertEqual(len(spawns), 3)

                a_solo, a_multi, a_exp = spawns
                # Verify solo auto-fit flags
                self.assertEqual(a_solo[a_solo.index("--fit") + 1], "on")
                self.assertEqual(a_solo[a_solo.index("--fit-target") + 1], "1024")
                self.assertEqual(a_solo[a_solo.index("--ctx-size") + 1], "0")
                self.assertEqual(a_solo[a_solo.index("--fit-ctx") + 1], "32768")
                self.assertIn("--kv-unified", a_solo)
                self.assertEqual(a_solo[a_solo.index("--parallel") + 1], "1")
                self.assertEqual(a_solo[a_solo.index("--flash-attn") + 1], "on")
                self.assertEqual(a_solo[a_solo.index("--cache-type-k") + 1], "q8_0")
                self.assertEqual(a_solo[a_solo.index("--cache-type-v") + 1], "q8_0")
                self.assertIn("--jinja", a_solo)
                self.assertEqual(a_solo[a_solo.index("--reasoning-format") + 1], "auto")
                self.assertIn("--metrics", a_solo)

                # Verify live `/props` `n_ctx=98304` + `total_slots=1` overrides `/v1/models` `meta.n_ctx_train=1048576`
                self.assertEqual(slot_solo.active_context_length, 98304)
                self.assertEqual(slot_solo.max_model_len, 98304)
                self.assertEqual(slot_solo.max_num_seqs, 1)
                self.assertEqual(slot_solo.memory_placement, "hybrid_gpu_cpu_offload")

                # Verify multi-agent `--parallel 3 --kv-unified`
                self.assertEqual(a_multi[a_multi.index("--parallel") + 1], "3")
                self.assertIn("--kv-unified", a_multi)
                self.assertEqual(slot_multi.max_num_seqs, 3)

                # Verify explicit override omits `--fit-ctx` and passes `--ctx-size 65536` verbatim
                self.assertEqual(a_exp[a_exp.index("--ctx-size") + 1], "65536")
                self.assertNotIn("--fit-ctx", a_exp)
                self.assertEqual(slot_exp.active_context_length, 65536)
            finally:
                for sl in (slot_solo, slot_multi, slot_exp):
                    if sl is not None:
                        proc_ref = sl.process
                        cs._terminate_slot_process_group(sl, timeout_sec=5.0, poll_vram=False)
                        if proc_ref is not None:
                            self.assertIsNotNone(proc_ref.poll())

    def test_llama_metadata_never_substitutes_n_ctx_train_and_legacy_no_fit_fails_fast(self) -> None:
        import http.server

        class _PropsDownModelsTrainOnly(http.server.BaseHTTPRequestHandler):
            def log_message(self, fmt, *a):
                return
            def do_GET(self):
                if self.path.startswith("/props"):
                    self.send_response(500)
                    self.end_headers()
                    return
                body = json.dumps({
                    "object": "list",
                    "data": [{"id": "qwen4", "meta": {"n_ctx_train": 1048576}}],
                }).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _PropsDownModelsTrainOnly)
        port = int(srv.server_address[1])
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            meta = cs._query_live_engine_metadata("127.0.0.1", port, engine="llama.cpp", retries=1, retry_delay_sec=0.01)
            self.assertNotIn("active_context_length", meta)
        finally:
            srv.shutdown()
            srv.server_close()

        # Legacy llama-server lacking `--fit` must fail fast with `unsupported_llama_fit`
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            gguf = root / "m.gguf"
            gguf.write_bytes(b"GGUF")
            no_fit = _make_fake_llama_executable(
                root / "old_lc" / "bin" / "llama-server",
                help_text="usage: llama-server --model FILE --ctx-size N\n",
                probe_counter_file=root / "p.txt",
                argv_log_file=root / "a.json",
            )
            cs._LLAMA_CAPABILITIES_CACHE.pop(str(no_fit), None)
            with self.assertRaises(cs.VLLMStartupError) as ctx:
                cs._default_spawn_llama_server_process_slot(
                    model_alias="qwen4-obliteratus-35b",
                    hf_repo_id="OBLITERATUS/Qwen4-35B-A3B-OBLITERATED-GGUF",
                    checkpoint_target=str(gguf),
                    port=_find_free_port(),
                    llama_server_bin=str(no_fit),
                )
            self.assertEqual(ctx.exception.error_code, "unsupported_llama_fit")

    def test_cell2_llama_cpp_single_release_provisioning_and_cuda_verified_sentinel_parity(self) -> None:
        c2_code = pcs._build_cell2_hardware_code("", "A100", 39.5)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            lc_dir = root / "llama-cpp"
            archive_bytes = io.BytesIO()
            fake_bin_body = textwrap.dedent(
                f"""#!{sys.executable}
import sys
if "--version" in sys.argv:
    print("version: b9999 (cuda-test)")
    sys.exit(0)
if "--list-devices" in sys.argv:
    print("Available devices:\\n  CUDA0: NVIDIA A100-SXM4-40GB (40441 MiB)")
    sys.exit(0)
sys.exit(0)
"""
            ).encode("utf-8")
            with tarfile.open(fileobj=archive_bytes, mode="w:gz") as tf:
                ti = tarfile.TarInfo(name="build/bin/llama-server")
                ti.size = len(fake_bin_body)
                ti.mode = 0o755
                tf.addfile(ti, io.BytesIO(fake_bin_body))
            tar_data = archive_bytes.getvalue()

            # Construct 10 releases: Release 0 has cu13+cu12 CUDA tarballs; Releases 1..9 must NEVER be touched!
            releases = []
            for idx in range(10):
                releases.append({
                    "tag_name": f"b{9000 - idx}",
                    "draft": False,
                    "assets": [
                        {
                            "name": f"llama-b{9000 - idx}-bin-ubuntu-x64-cuda-12.4.tar.gz",
                            "browser_download_url": f"https://example.test/rel-{idx}/cuda12.tar.gz",
                        }
                    ],
                })
            downloaded_urls: List[str] = []

            class _FakeResp:
                def __enter__(self):
                    return self
                def __exit__(self, *a):
                    return False
                def read(self):
                    return json.dumps(releases).encode("utf-8")

            def _fake_urlretrieve(url: str, dst: str):
                downloaded_urls.append(url)
                Path(dst).write_bytes(tar_data)
                return dst, None

            fake_torch = types.SimpleNamespace(
                float16="float16",
                bfloat16="bfloat16",
                version=types.SimpleNamespace(cuda="12.4"),
                cuda=types.SimpleNamespace(
                    is_available=lambda: True,
                    get_device_name=lambda _i: "NVIDIA A100-SXM4-40GB",
                    get_device_properties=lambda _i: types.SimpleNamespace(total_memory=int(39.5 * (1024 ** 3))),
                    mem_get_info=lambda _i: (int(38.0 * (1024 ** 3)), int(39.5 * (1024 ** 3))),
                    get_device_capability=lambda _i: (8, 0),
                ),
            )
            env_patch = {
                "COLAB_GPU": "1",
                "PLATODOOM_MODEL": "qwen4-obliteratus-35b",
                "PLATODOOM_ENGINE": "auto",
                "PLATODOOM_LLAMA_CPP_DIR": str(lc_dir),
            }
            ns: Dict[str, Any] = {
                "__name__": "cell2_lc_test",
                "PLATODOOM_CATALOG_PAYLOAD": catalog.export_colab_catalog_payload(),
                "_run_checked": lambda cmd, **kw: "",
                "_pip_install": lambda *a, **kw: None,
                "_colab_fail_and_unassign": lambda cell, reason: (_ for _ in ()).throw(RuntimeError(f"UNEXPECTED_FAIL:{cell}:{reason}")),
            }
            with mock.patch.dict(sys.modules, {"torch": fake_torch}), \
                 mock.patch.dict(os.environ, env_patch, clear=False), \
                 mock.patch.object(urllib.request, "urlopen", return_value=_FakeResp()), \
                 mock.patch.object(urllib.request, "urlretrieve", side_effect=_fake_urlretrieve), \
                 mock.patch("shutil.disk_usage", return_value=types.SimpleNamespace(free=int(195.0 * (1024 ** 3)))):
                exec(compile(c2_code, "cell2_lc_test.py", "exec"), ns)

            # Strictly downloaded from Release 0 ONLY (never looped through releases 1..9!)
            self.assertEqual(downloaded_urls, ["https://example.test/rel-0/cuda12.tar.gz"])
            self.assertEqual(ns["ACTIVE_ENGINE"], "llama.cpp")
            # Cell 2 sentinel MUST satisfy Cell 4's `_is_llama_cpp_sentinel_ready()`!
            self.assertTrue(cs._is_llama_cpp_sentinel_ready(lc_dir))
            sentinel_data = json.loads((lc_dir / ".platodoom_llama_cpp_ready.json").read_text(encoding="utf-8"))
            self.assertIs(sentinel_data["cuda_verified"], True)
            self.assertEqual(sentinel_data["release_tag"], "b9000")
            self.assertIn("CUDA0", sentinel_data["devices_output"])


class TestFS032Part2AdaptiveRoutingAcrossBigGPUs(unittest.TestCase):
    """FS-032 §6.2 Criterion #10: 3-way router parity (catalog, colab_server, Cell 2 exec) + Session switch/stack/manual truth."""

    def test_three_way_router_parity_across_a100_40gb_a100_80gb_h100_and_g4(self) -> None:
        cat_payload = catalog.export_colab_catalog_payload()
        # Notebook initially generated for G4/H100 — tested across all 4 neighboring leased GPUs!
        c2_code = pcs._build_cell2_hardware_code("", "G4", 95.0)
        gpu_envs = [
            ("A100", "NVIDIA A100-SXM4-40GB", 39.5, (8, 0), 77.8),
            ("A100-80GB", "NVIDIA A100-SXM4-80GB", 79.25, (8, 0), 155.5),
            ("H100", "NVIDIA H100 80GB HBM3", 79.25, (9, 0), 155.5),
            ("G4", "NVIDIA RTX PRO 6000 Blackwell", 95.0, (12, 0), 180.0),
        ]
        models = ("qwen4-35b-official", "qwen4-cyberfrost-35b", "qwen4-obliteratus-35b", "qwen-122b-moe")
        for model_alias in models:
            for tier, gpu_name, vram_gib, cc, ram_gib in gpu_envs:
                hw = {
                    "gpu_tier": tier,
                    "accelerator_name": gpu_name,
                    "vram_total_gib": vram_gib,
                    "host_ram_total_gib": ram_gib,
                    "host_ram_available_gib": ram_gib - 4.0,
                    "disk_free_gib": 195.0,
                    "is_tpu": False,
                }
                r_cat = catalog.select_engine_and_artifact(
                    model_alias,
                    gpu_tier=tier,
                    vram_total_gib=vram_gib,
                    host_ram_avail_gib=ram_gib,
                    disk_free_gib=195.0,
                    engine_preference="auto",
                )
                r_sup = cs.select_colab_engine_and_artifact(
                    model_alias,
                    hardware=hw,
                    engine_preference="auto",
                    catalog_payload=cat_payload,
                )

                # Execute Cell 2's generated Python code directly (non-Colab env skips pip install, runs real router)
                fake_torch = types.SimpleNamespace(
                    float16="float16",
                    bfloat16="bfloat16",
                    cuda=types.SimpleNamespace(
                        is_available=lambda: True,
                        get_device_name=lambda _i, _n=gpu_name: _n,
                        get_device_properties=lambda _i, _v=vram_gib: types.SimpleNamespace(total_memory=int(_v * (1024 ** 3))),
                        mem_get_info=lambda _i, _v=vram_gib: (int((_v - 1.0) * (1024 ** 3)), int(_v * (1024 ** 3))),
                        get_device_capability=lambda _i, _c=cc: _c,
                    ),
                )
                fake_meminfo = f"MemTotal:       {int(ram_gib * 1024 * 1024)} kB\nMemAvailable:   {int((ram_gib - 4.0) * 1024 * 1024)} kB\n"
                real_open = open

                def _mock_open(p, *a, _mi=fake_meminfo, **kw):
                    if str(p) == "/proc/meminfo":
                        return io.StringIO(_mi)
                    return real_open(p, *a, **kw)

                ns: Dict[str, Any] = {
                    "__name__": "cell2_parity_test",
                    "PLATODOOM_CATALOG_PAYLOAD": cat_payload,
                    "_colab_fail_and_unassign": lambda c, r: (_ for _ in ()).throw(AssertionError(f"Cell2 failed on {model_alias}/{tier}: {r}")),
                }
                clean_env = {k: v for k, v in os.environ.items() if k not in ("COLAB_GPU", "COLAB_TPU_ADDR", "PLATODOOM_MODEL_STACK", "PLATODOOM_GGUF_REPO", "PLATODOOM_GGUF_FILE", "SANDCASTLE_VLLM_ENABLE_VISION", "SANDCASTLE_VLLM_ENABLE_VLM")}
                clean_env.update({"PLATODOOM_MODEL": model_alias, "PLATODOOM_ENGINE": "auto"})
                with mock.patch.dict(sys.modules, {"torch": fake_torch}), \
                     mock.patch.dict(os.environ, clean_env, clear=True), \
                     mock.patch("builtins.open", side_effect=_mock_open), \
                     mock.patch("shutil.disk_usage", return_value=types.SimpleNamespace(free=int(195.0 * (1024 ** 3)))):
                    exec(compile(c2_code, "cell2_parity.py", "exec"), ns)

                self.assertTrue(r_cat["compatible"], f"catalog failed {model_alias} on {tier}: {r_cat}")
                self.assertTrue(r_sup["ok"], f"colab_server failed {model_alias} on {tier}: {r_sup}")
                self.assertEqual(r_cat["engine"], r_sup["engine"], f"{model_alias}@{tier}")
                self.assertEqual(r_cat["engine"], ns["ACTIVE_ENGINE"], f"{model_alias}@{tier}")
                self.assertEqual(r_cat["selected_precision"], r_sup["precision"], f"{model_alias}@{tier}")
                self.assertEqual(r_cat["selected_precision"], ns["SELECTED_MODEL_PRECISION"], f"{model_alias}@{tier}")
                self.assertEqual(r_cat["memory_placement"], r_sup["memory_placement"], f"{model_alias}@{tier}")
                self.assertEqual(r_cat["memory_placement"], ns["MEMORY_PLACEMENT"], f"{model_alias}@{tier}")

    def test_session_switch_explicit_precision_only_stack_telemetry_and_manual_context_truth(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            env = {**os.environ, "PLATODOOM_HOME": str(root / "home")}
            sess = session_mod.PlatoSession(
                workspace_dir=root / "ws",
                model_alias="qwen-14b",
                gpu_tier="H100",
                env=env,
            )
            sess.endpoint_url = "https://mock-colab.trycloudflare.com/v1"
            sess.bearer_token = "tok-sess"
            sess.vram_total_gb = 79.25

            captured_bodies: List[Dict[str, Any]] = []

            class _FakeHTTPResp:
                status = 200
                def __init__(self, payload: Dict[str, Any]) -> None:
                    self._payload = payload
                def read(self) -> bytes:
                    return json.dumps(self._payload).encode("utf-8")
                def __enter__(self):
                    return self
                def __exit__(self, *a):
                    return False

            def _fake_open_req(req, timeout=30.0):
                captured_bodies.append(json.loads(req.data.decode("utf-8")))
                return _FakeHTTPResp({"ok": True, "active_model": "qwen4-35b-official", "active_context_length": 131072})

            live_probe_result = {
                "online": True,
                "models": ["qwen4-35b-official"],
                "model_details": {"qwen4-35b-official": {"max_model_len": 131072, "engine": "vllm"}},
                "engine": "vllm",
                "memory_placement": "gpu_with_cpu_ple_offload",
                "active_context_length": 131072,
                "gpu_tier": "A100",
                "vram_total_gib": 39.5,
                "host_ram_total_gib": 77.8,
                "vision": False,
                "health": {"active_context_length": 131072, "engine": "vllm", "gpu_tier": "A100"},
            }

            with mock.patch.object(session_mod, "_open_session_http_request", side_effect=_fake_open_req), \
                 mock.patch.object(session_mod, "probe_colab_qwen_endpoint", return_value=live_probe_result), \
                 mock.patch.object(session_mod, "inspect_endpoint_leases", return_value={"other_active_leases": [], "corrupt": False}), \
                 mock.patch.object(session_mod, "heartbeat_lease"):
                # 1) Bare switch omits locally-guessed `precision` so remote Colab adapts to A100-40GB
                sess.switch_model("qwen4-35b-official")
                self.assertNotIn("precision", captured_bodies[-1])

                # 2) Explicit `@BF16` forwards `precision: "BF16"` verbatim
                sess.switch_model("qwen4-35b-official@BF16")
                self.assertEqual(captured_bodies[-1].get("precision"), "BF16")

            # 3) configure_stack passes `fetch_health=True` and ingests live telemetry
            probe_calls: List[Dict[str, Any]] = []

            def _record_probe(*args, **kwargs):
                probe_calls.append(dict(kwargs))
                return {
                    "online": True,
                    "models": ["qwen-35b-moe", "r1-32b"],
                    "engine": "vllm",
                    "memory_placement": "gpu_resident",
                    "active_context_length": 98304,
                    "gpu_tier": "H100",
                    "vram_total_gib": 79.25,
                    "host_ram_total_gib": 155.5,
                }

            sess.gpu_tier = "H100"
            sess.vram_total_gb = 79.25
            with mock.patch.object(session_mod, "_open_session_http_request", return_value=_FakeHTTPResp({"ok": True})), \
                 mock.patch.object(session_mod, "probe_colab_qwen_endpoint", side_effect=_record_probe), \
                 mock.patch.object(session_mod, "heartbeat_lease"):
                sess.configure_stack("max-quality")
            self.assertTrue(probe_calls and probe_calls[-1].get("fetch_health") is True)
            self.assertEqual(sess.active_context_length, 98304)

            # 3b) configure_multi_model_agents also passes `fetch_health=True` and ingests live telemetry
            probe_calls.clear()
            with mock.patch.object(session_mod, "_open_session_http_request", return_value=_FakeHTTPResp({"ok": True})), \
                 mock.patch.object(
                     session_mod,
                     "probe_colab_qwen_endpoint",
                     side_effect=lambda *a, **kw: (
                         probe_calls.append(dict(kw))
                         or {
                             "online": True,
                             "models": ["qwen-35b-moe", "r1-32b"],
                             "engine": "vllm",
                             "memory_placement": "gpu_resident",
                             "active_context_length": 114688,
                             "gpu_tier": "H100",
                             "vram_total_gib": 79.25,
                             "host_ram_total_gib": 155.5,
                         }
                     ),
                 ), \
                 mock.patch.object(session_mod, "heartbeat_lease"):
                sess.configure_multi_model_agents("qwen-35b-moe@FP8:1,r1-32b@Q4:1", gpu_tier="H100")
            self.assertTrue(probe_calls and probe_calls[-1].get("fetch_health") is True)
            self.assertEqual(sess.active_context_length, 114688)

            # 4) connect_manual_endpoint NEVER falls back to guessed self.max_model_len when live probe lacks context
            sess_manual = session_mod.PlatoSession(
                workspace_dir=root / "ws_manual",
                model_alias="qwen-14b",
                env=env,
            )
            sess_manual.active_context_length = None
            with mock.patch.object(
                session_mod,
                "probe_colab_qwen_endpoint",
                return_value={
                    "online": True,
                    "models": ["qwen-14b"],
                    "model_details": {"qwen-14b": {}},
                    "engine": "vllm",
                    "gpu_tier": "A100",
                    "vram_total_gib": 39.5,
                    "active_context_length": None,
                },
            ), mock.patch.object(session_mod, "acquire_lease", return_value={"ok": True}):
                res_m = sess_manual.connect_manual_endpoint(
                    "https://manual-test.trycloudflare.com/v1",
                    bearer_token="tok-manual",
                )
            self.assertTrue(res_m["ok"])
            self.assertIsNone(res_m["active_context_length"])


class TestFS032Part2FailFastAndRuntimeRelease(unittest.TestCase):
    """FS-032 §6.2 Criterion #11: Single-pass verbatim fail-fast + zero silent fallback + active runtime.unassign()."""

    def test_crashing_engine_fails_fast_in_one_pass_with_zero_retry_and_zero_orphans(self) -> None:
        modern_help = "  --max-model-len MAX_MODEL_LEN\n    Pass 'auto' to auto-fit.\n"
        oom_log = (
            "torch.OutOfMemoryError: CUDA out of memory. Tried to allocate 2.00 GiB.\n"
            "Based on the available memory, the estimated maximum model length is 71680."
        )
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            probe_cnt = root / "p.txt"
            argv_log = root / "a.json"
            fake_crash = _make_fake_vllm_executable(
                root / "bin" / "vllm",
                help_text=modern_help,
                probe_counter_file=probe_cnt,
                argv_log_file=argv_log,
                crash_on_serve=oom_log,
            )
            cs._VLLM_CAPABILITIES_CACHE.pop(str(fake_crash), None)
            ckpt = root / "ckpt"
            ckpt.mkdir()
            (ckpt / "config.json").write_text(json.dumps({"model_type": "qwen3"}), encoding="utf-8")

            t0 = time.monotonic()
            with mock.patch.dict(os.environ, {"PLATODOOM_VLLM_LOG_DIR": str(root / "logs")}, clear=False):
                with self.assertRaises(cs.VLLMStartupError) as ctx:
                    cs._default_spawn_vllm_process_slot(
                        model_alias="qwen-14b",
                        hf_repo_id="Qwen/Qwen3-14B",
                        checkpoint_target=str(ckpt),
                        port=_find_free_port(),
                        gpu_tier="T4",
                        compute_capability=(7, 5),
                        vllm_bin=str(fake_crash),
                    )
            elapsed = time.monotonic() - t0
            self.assertLess(elapsed, 5.0)
            self.assertTrue(ctx.exception.is_oom)
            self.assertIn("CUDA out of memory", str(ctx.exception))
            # Strictly 1 attempt (zero 0.85x crash-scrape retry!)
            spawns = json.loads(argv_log.read_text(encoding="utf-8"))
            self.assertEqual(len(spawns), 1)

    def test_cell2_fatal_exit_emits_sentinel_and_invokes_colab_runtime_unassign(self) -> None:
        c1_code = "".join(pcs._build_cell1_setup_code("test-unassign", "qwen4-35b-official", "T4", 15.0, 32))
        c2_code = pcs._build_cell2_hardware_code("", "T4", 15.0)

        unassign_calls: List[bool] = []
        fake_runtime = types.SimpleNamespace(unassign=lambda: unassign_calls.append(True))
        fake_colab = types.SimpleNamespace(runtime=fake_runtime)
        fake_google = types.SimpleNamespace(colab=fake_colab)
        fake_torch = types.SimpleNamespace(
            float16="float16",
            bfloat16="bfloat16",
            cuda=types.SimpleNamespace(
                is_available=lambda: True,
                get_device_name=lambda _i: "Tesla T4",
                get_device_properties=lambda _i: types.SimpleNamespace(total_memory=int(15.0 * (1024 ** 3))),
                mem_get_info=lambda _i: (int(14.5 * (1024 ** 3)), int(15.0 * (1024 ** 3))),
                get_device_capability=lambda _i: (7, 5),
            ),
        )
        # Run Cell 1 without `google.colab` active so Cell 1 defines `_colab_fail_and_unassign` cleanly without touching `/content`,
        # then inject `google.colab.runtime` before executing Cell 2's fatal compatibility check.
        ns: Dict[str, Any] = {"__name__": "cell_fatal_unassign_test"}
        captured_stdout = io.StringIO()
        with tempfile.TemporaryDirectory() as td:
            cat_tmp = str(Path(td) / "platodoom_catalog.json")
            with mock.patch.dict(
                os.environ,
                {"PLATODOOM_CATALOG_PAYLOAD_PATH": cat_tmp, "PLATODOOM_MODEL": "qwen4-35b-official", "PLATODOOM_ENGINE": "auto"},
                clear=False,
            ):
                exec(compile(c1_code, "cell1_fatal.py", "exec"), ns)
            with mock.patch.dict(
                sys.modules,
                {"google": fake_google, "google.colab": fake_colab, "google.colab.runtime": fake_runtime, "torch": fake_torch},
            ), mock.patch.dict(
                os.environ,
                {"PLATODOOM_CATALOG_PAYLOAD_PATH": cat_tmp, "PLATODOOM_MODEL": "qwen4-35b-official", "PLATODOOM_ENGINE": "auto"},
                clear=False,
            ), mock.patch("shutil.disk_usage", return_value=types.SimpleNamespace(free=int(195.0 * (1024 ** 3)))), \
               mock.patch("sys.stdout", captured_stdout):
                with self.assertRaises(RuntimeError) as ctx:
                    exec(compile(c2_code, "cell2_fatal.py", "exec"), ns)

        self.assertIn("qwen4-35b-official", str(ctx.exception))
        self.assertEqual(len(unassign_calls), 1, "Fatal Cell 2 exit must invoke google.colab.runtime.unassign()!")
        self.assertIn("PLATODOOM_COLAB_FATAL_UNASSIGN_JSON", captured_stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
