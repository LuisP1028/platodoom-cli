"""
FS-050 Part 1 of 7 — Comprehensive Real-Runtime Verification Suite.

Verifies every Part 1 contract against live local mechanics (real ThreadingHTTPServer HTTP/SSE,
real npm pack --dry-run, real node --check & digest matching, real POSIX 0o600/0o700 modes,
real POSIX PGID process-group termination with 0 orphan PIDs in <= 5.0 s, real socket abort
in < 1.0 s, live `agy models` parsing, and cold-import subprocess probe <= 500 ms):
  1. Dynamic 12-Prompt Loader (`platodoom/prompt_loader.py`) & 5 Extracted Compiler Prompts
  2. 3-Manifest Packaging Parity (`package.json`, `bin/platodoom.mjs`, `platodoom/bundle.py`)
  3. Fresh Workspace Defaults, Recursive `.platodoom.json` Secret Stripping, `0o600` Secrets & Bug Fixes
  4. Runtime `"auto"` 4-Step Resolution, Lane 2 Auto-Discovery & Universal Secret Redaction
  5. HF Inference Router Tier 1 Probing, `:featherless`/`:fireworks` Stripping, Hub Fallback, Single Wire Control,
     `max_tokens` Cap, HTTP 200 & SSE In-Body Errors, and `COMPLETION_TRUNCATED_LENGTH`
  6. Anthropic, Gemini, OpenAI, OpenRouter, xAI, Ollama, LM Studio, llama.cpp, Colab Supervisor,
     and Tier 3 Custom/MLX Probes, Wire Contracts, Pre-Flight Guards, and Opaque Signature Passthrough
  7. Lane 2 CLIs (`agy`, `claude`, `codex`, `gemini`) Wire Contracts & Strict Mutual-Exclusion Guards
  8. Exclusive 5-Channel Reasoning Extractor, `CompileJobManager`, Real POSIX PGID Teardown & Socket Abort
  9. Operational Budget: Cold Import <= 500 ms & 0 Heavy Imports
"""

from __future__ import annotations

import base64
import http.server
import json
import os
import re
import shutil
import socketserver
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from platodoom import bundle as plato_bundle
from platodoom import config as plato_config
from platodoom import llm_providers as lp
from platodoom import prompt_loader as pl
from platodoom import security as plato_security


class _ThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request: Any, client_address: Any) -> None:
        _, exc, _ = sys.exc_info()
        if isinstance(exc, (ConnectionResetError, BrokenPipeError)):
            return
        super().handle_error(request, client_address)


class _LocalProviderHarness:
    """Real local ThreadingHTTPServer simulating HF Router, HF Hub, Anthropic, Gemini, OpenAI, OpenRouter, xAI, Ollama, LM Studio, llama.cpp, Colab Supervisor, and slow SSE streams."""

    def __init__(self) -> None:
        self.requests: List[Dict[str, Any]] = []
        self.lock = threading.Lock()
        self.slow_stream_started = threading.Event()
        self.slow_stream_release = threading.Event()
        harness = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

            def _read_json(self) -> Any:
                length = int(self.headers.get("Content-Length") or "0")
                raw = self.rfile.read(length) if length > 0 else b""
                if not raw:
                    return None
                try:
                    return json.loads(raw.decode("utf-8"))
                except Exception:
                    return raw.decode("utf-8", errors="replace")

            def _send_json(self, code: int, payload: Any) -> None:
                data = json.dumps(payload).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _record(self, method: str, body: Any) -> None:
                with harness.lock:
                    harness.requests.append(
                        {
                            "method": method,
                            "path": self.path,
                            "headers": {k.lower(): v for k, v in self.headers.items()},
                            "body": body,
                        }
                    )

            def do_GET(self) -> None:  # noqa: N802
                self._record("GET", None)
                path = self.path

                # --- HF Router ---
                if path == "/hf/v1/models":
                    self._send_json(
                        200,
                        {
                            "object": "list",
                            "data": [
                                {
                                    "id": "Qwen/Qwen4-35B-A3B",
                                    "architecture": {"input_modalities": ["text", "image"]},
                                    "providers": [
                                        {
                                            "provider": "novita",
                                            "status": "live",
                                            "supports_tools": True,
                                            "max_completion_tokens": 32768,
                                            "supported_parameters": ["reasoning_effort", "tools", "structured_outputs"],
                                        },
                                        {
                                            "provider": "together",
                                            "status": "live",
                                            "supports_tools": True,
                                            "max_completion_tokens": 943718,
                                            "supported_parameters": ["reasoning_effort", "tools"],
                                        },
                                    ],
                                },
                                {
                                    "id": "acme/unhosted-model",
                                    "providers": [],
                                },
                                {
                                    "id": "acme/dead-providers-model",
                                    "providers": [
                                        {"provider": "novita", "status": "staging"},
                                    ],
                                },
                                {
                                    "id": "acme/reasoning-object-model",
                                    "architecture": {"input_modalities": ["text"]},
                                    "providers": [
                                        {
                                            "provider": "together",
                                            "status": "live",
                                            "supports_tools": False,
                                            "supported_parameters": ["reasoning"],
                                            "supported_efforts": ["low", "high", "none"],
                                        }
                                    ],
                                },
                            ],
                        },
                    )
                    return

                if path == "/hf/v1/models/acme/unlisted-vl":
                    # Deliberately omit architecture.input_modalities to force HF Hub /api/models fallback
                    self._send_json(
                        200,
                        {
                            "id": "acme/unlisted-vl",
                            "providers": [
                                {
                                    "provider": "featherless-ai",
                                    "status": "live",
                                    "supports_tools": True,
                                    "max_completion_tokens": 16384,
                                    "supported_parameters": ["reasoning_effort", "tools"],
                                    "supported_efforts": ["low", "high", "none"],
                                },
                                {
                                    "provider": "fireworks-ai",
                                    "status": "live",
                                    "supports_tools": True,
                                    "max_completion_tokens": 65536,
                                    "supported_parameters": ["reasoning_effort", "tools"],
                                    "supported_efforts": ["low", "high", "none"],
                                },
                            ],
                        },
                    )
                    return

                if path == "/hf/v1/models/acme/text-only-model":
                    self._send_json(
                        200,
                        {
                            "id": "acme/text-only-model",
                            "providers": [
                                {
                                    "provider": "fireworks-ai",
                                    "status": "live",
                                    "supports_tools": False,
                                    "supported_parameters": ["reasoning_effort"],
                                }
                            ],
                        },
                    )
                    return

                if path == "/hub/api/models/acme/unlisted-vl":
                    self._send_json(
                        200,
                        {
                            "id": "acme/unlisted-vl",
                            "pipeline_tag": "image-text-to-text",
                            "gated": "auto",
                        },
                    )
                    return

                if path == "/hub/api/models/acme/text-only-model":
                    self._send_json(
                        200,
                        {
                            "id": "acme/text-only-model",
                            "pipeline_tag": "text-generation",
                            "gated": False,
                        },
                    )
                    return

                # --- OpenRouter ---
                if path == "/openrouter/v1/models":
                    self._send_json(
                        200,
                        {
                            "data": [
                                {
                                    "id": "anthropic/claude-sonnet-4",
                                    "supported_parameters": ["reasoning", "tools"],
                                    "reasoning": {"supported": True, "efforts": ["low", "medium", "high"]},
                                    "architecture": {"input_modalities": ["text", "image"]},
                                    "top_provider": {"max_completion_tokens": 64000},
                                }
                            ]
                        },
                    )
                    return

                # --- Direct Anthropic ---
                if path == "/anthropic/v1/models/claude-sonnet-4-6":
                    self._send_json(
                        200,
                        {
                            "id": "claude-sonnet-4-6",
                            "max_tokens": 64000,
                            "capabilities": {
                                "thinking": {
                                    "supported": True,
                                    "types": {"adaptive": {"supported": True}, "enabled": {"supported": True}},
                                },
                                "effort": {
                                    "supported": True,
                                    "low": {"supported": True},
                                    "medium": {"supported": True},
                                    "high": {"supported": True},
                                    "max": {"supported": True},
                                },
                                "image_input": {"supported": True},
                            },
                        },
                    )
                    return

                if path == "/anthropic/v1/models/claude-3-7-sonnet":
                    self._send_json(
                        200,
                        {
                            "id": "claude-3-7-sonnet",
                            "max_tokens": 64000,
                            "capabilities": {
                                "thinking": {
                                    "supported": True,
                                    "types": {"adaptive": {"supported": False}, "enabled": {"supported": True}},
                                },
                                "effort": {"supported": False},
                                "image_input": {"supported": True},
                            },
                        },
                    )
                    return

                # --- Direct Gemini ---
                if path == "/gemini/v1beta/models/gemini-2.5-flash":
                    self._send_json(200, {"name": "models/gemini-2.5-flash", "thinking": True, "outputTokenLimit": 65536})
                    return
                if path == "/gemini/v1beta/models/gemini-3-flash-preview":
                    self._send_json(200, {"name": "models/gemini-3-flash-preview", "thinking": True, "outputTokenLimit": 65536})
                    return
                if path == "/gemini/v1beta/models/gemini-mystery-99":
                    self._send_json(200, {"name": "models/gemini-mystery-99", "outputTokenLimit": 8192})
                    return

                # --- xAI ---
                if path == "/xai/v1/models/grok-3-mini":
                    self._send_json(
                        200,
                        {
                            "id": "grok-3-mini",
                            "capabilities": {"reasoning_effort": ["low", "high"], "tools": True},
                            "input_modalities": ["text"],
                        },
                    )
                    return

                # --- LM Studio ---
                if path == "/lmstudio/api/v1/models":
                    self._send_json(
                        200,
                        {
                            "models": [
                                {
                                    "key": "qwen3-32b-mlx",
                                    "reasoning": {"allowed_options": ["off", "low", "high"], "default": "low"},
                                    "capabilities": {"vision": False, "trained_for_tool_use": True},
                                }
                            ]
                        },
                    )
                    return

                # --- llama.cpp ---
                if path == "/llamacpp/props":
                    self._send_json(
                        200,
                        {
                            "chat_template_caps": {"supports_tools": True, "supports_thinking": True},
                            "reasoning_effort_levels": ["low", "medium", "high"],
                            "reasoning_effort_rejected": ["medium"],
                            "modalities": {"vision": False},
                        },
                    )
                    return

                # --- Colab Supervisor ---
                if path == "/colab/v1/models":
                    self._send_json(
                        200,
                        {
                            "object": "list",
                            "data": [
                                {
                                    "id": "qwen3.8-27b",
                                    "supports_enable_thinking": True,
                                    "reasoning": True,
                                    "vision": True,
                                    "max_output_tokens": 32768,
                                }
                            ],
                        },
                    )
                    return

                self._send_json(404, {"error": {"message": f"Not found: {path}"}})

            def do_POST(self) -> None:  # noqa: N802
                body = self._read_json()
                self._record("POST", body)
                path = self.path

                # --- Ollama /api/show ---
                if path == "/ollama/api/show":
                    self._send_json(
                        200,
                        {
                            "capabilities": ["completion", "tools", "thinking"],
                            "thinking": {"supported": True},
                        },
                    )
                    return

                # --- Slow streaming endpoint for socket-abort cancellation proof ---
                if path == "/slow/v1/chat/completions":
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Cache-Control", "no-cache")
                    self.end_headers()
                    first = 'data: {"choices":[{"index":0,"delta":{"reasoning":"pondering"}}]}\n\n'.encode("utf-8")
                    try:
                        self.wfile.write(first)
                        self.wfile.flush()
                        harness.slow_stream_started.set()
                        harness.slow_stream_release.wait(timeout=15.0)
                        tail = 'data: {"choices":[{"index":0,"delta":{"content":"{\\"ok\\":true}"},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n'.encode("utf-8")
                        self.wfile.write(tail)
                        self.wfile.flush()
                    except OSError:
                        pass
                    return

                # --- HF Router /v1/chat/completions ---
                if path == "/hf/v1/chat/completions":
                    msg_text = str(body)
                    if "TRIGGER_HTTP200_ERROR" in msg_text:
                        self._send_json(
                            200,
                            {"error": {"code": 502, "message": "upstream router overloaded for hf_secret_token_99999999"}},
                        )
                        return
                    if "TRIGGER_SSE_ERROR" in msg_text:
                        sse = (
                            'data: {"choices":[{"index":0,"delta":{"reasoning":"step 1"}}]}\n\n'
                            'data: {"error":{"code":500,"message":"mid-stream backend crash"}}\n\n'
                        ).encode("utf-8")
                        self.send_response(200)
                        self.send_header("Content-Type", "text/event-stream")
                        self.send_header("Content-Length", str(len(sse)))
                        self.end_headers()
                        self.wfile.write(sse)
                        return
                    if "TRIGGER_TRUNCATED_LENGTH" in msg_text:
                        self._send_json(
                            200,
                            {
                                "choices": [
                                    {
                                        "index": 0,
                                        "message": {"role": "assistant", "content": "", "reasoning": "ran out of tokens"},
                                        "finish_reason": "length",
                                    }
                                ],
                                "usage": {"completion_tokens": 32768},
                            },
                        )
                        return
                    if "TRIGGER_HTTP400_THINKING_REJECT" in msg_text:
                        self._send_json(
                            400,
                            {"error": {"message": "reasoning_effort value rejected by upstream provider"}},
                        )
                        return
                    self._send_json(
                        200,
                        {
                            "choices": [
                                {
                                    "index": 0,
                                    "message": {
                                        "role": "assistant",
                                        "reasoning": "deep qwen4 reasoning",
                                        "reasoning_content": "duplicate should not win",
                                        "content": '{"prompt":"ok"}',
                                    },
                                    "finish_reason": "stop",
                                }
                            ],
                            "usage": {"prompt_tokens": 10, "completion_tokens": 20},
                        },
                    )
                    return

                # --- Direct Anthropic /v1/messages ---
                if path == "/anthropic/v1/messages":
                    self._send_json(
                        200,
                        {
                            "id": "msg_1",
                            "type": "message",
                            "stop_reason": "end_turn",
                            "content": [
                                {"type": "thinking", "thinking": "anthropic chain", "signature": "sig_opaque_abc123"},
                                {"type": "redacted_thinking", "data": "redacted_blob_xyz"},
                                {"type": "text", "text": '{"prompt":"anthropic_ok"}'},
                            ],
                            "usage": {"input_tokens": 12, "output_tokens": 34},
                        },
                    )
                    return

                # --- Direct Gemini :generateContent ---
                if path.startswith("/gemini/v1beta/models/") and ":generateContent" in path:
                    self._send_json(
                        200,
                        {
                            "candidates": [
                                {
                                    "finishReason": "STOP",
                                    "content": {
                                        "role": "model",
                                        "parts": [
                                            {"thought": True, "text": "INTERNAL THOUGHT NOT JSON"},
                                            {
                                                "text": '{"prompt":"gemini_ok"}',
                                                "thoughtSignature": "gem_sig_opaque_987",
                                            },
                                        ],
                                    },
                                }
                            ],
                            "usageMetadata": {"promptTokenCount": 5, "candidatesTokenCount": 11},
                        },
                    )
                    return

                # --- OpenAI /v1/responses ---
                if path == "/openai/v1/responses":
                    self._send_json(
                        200,
                        {
                            "id": "resp_1",
                            "status": "completed",
                            "output": [
                                {
                                    "id": "rs_opaque_1",
                                    "type": "reasoning",
                                    "encrypted_content": "enc_opaque_blob",
                                    "summary": [{"type": "summary_text", "text": "openai reasoning summary"}],
                                },
                                {
                                    "type": "message",
                                    "role": "assistant",
                                    "content": [{"type": "output_text", "text": '{"prompt":"openai_responses_ok"}'}],
                                },
                            ],
                        },
                    )
                    return

                # --- Generic OpenAI-compat /chat/completions ---
                if path.endswith("/chat/completions"):
                    self._send_json(
                        200,
                        {
                            "choices": [
                                {
                                    "index": 0,
                                    "message": {"role": "assistant", "content": '{"prompt":"compat_ok"}'},
                                    "finish_reason": "stop",
                                }
                            ]
                        },
                    )
                    return

                self._send_json(404, {"error": {"message": f"Unknown POST path {path}"}})

        self.server = _ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        self.base = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def close(self) -> None:
        self.slow_stream_release.set()
        self.server.shutdown()
        self.server.server_close()

    def last_post(self, path_suffix: str) -> Dict[str, Any]:
        with self.lock:
            for req in reversed(self.requests):
                if req["method"] == "POST" and req["path"].endswith(path_suffix):
                    return req
        raise AssertionError(f"No POST request ending with {path_suffix} found")


class TestFS050Part1PromptsPackagingAndProviders(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.harness = _LocalProviderHarness()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.harness.close()

    def setUp(self) -> None:
        lp.clear_capability_cache()

    # -----------------------------------------------------------------------
    # Row 1: Dynamic 12-Prompt Loader & All 4 Prompt Authoring Invariants
    # -----------------------------------------------------------------------

    def test_row1_all_12_prompts_present_invariant_clean_and_fail_fast_missing(self) -> None:
        summary = pl.verify_all_films_prompts_present(runtime_root=REPO_ROOT)
        self.assertTrue(summary["ok"])
        self.assertEqual(summary["count"], 12)
        self.assertEqual(summary["expected_count"], 12)
        self.assertEqual(summary["missing"], [])

        all_prompts = pl.load_all_films_prompts(runtime_root=REPO_ROOT)
        self.assertEqual(len(all_prompts), 12)
        for fname, content in all_prompts.items():
            violations = pl.audit_prompt_invariants(content, filename=fname)
            self.assertEqual(violations, [], f"Prompt invariant violation in {fname}: {violations}")

        # Verify pure native audio & key contract markers in extracted compiler prompts
        self.assertNotIn("<Audio 1>", all_prompts["minimax_h3_ref2va.md"])
        self.assertIn("while on-screen characters' lips remain closed.", all_prompts["minimax_h3_ref2va.md"])
        self.assertIn("ALREADY VISIBLE ON ATTACHED REFERENCE", all_prompts["minimax_h3_ref2va.md"])
        self.assertIn("ratio_follow", all_prompts["qwen_image_2_1_t2i.md"])
        self.assertIn("<image1>", all_prompts["qwen_image_2_1_edit.md"])
        self.assertIn("<Video 1>", all_prompts["character_swap_true_replace.md"])
        self.assertIn("non_diegetic_music", all_prompts["character_swap_refiner.md"])

        # Missing & empty files inside temp PLATODOOM_RUNTIME_ROOT fail fast with PROMPT_FILE_MISSING
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            tmp_prompts = tmp_root / "platodoom" / "films_prompts"
            tmp_prompts.mkdir(parents=True, exist_ok=True)
            for fname in pl.CANONICAL_FILMS_PROMPTS:
                shutil.copy2(REPO_ROOT / "platodoom" / "films_prompts" / fname, tmp_prompts / fname)

            env = {"PLATODOOM_RUNTIME_ROOT": str(tmp_root)}
            self.assertTrue(pl.verify_all_films_prompts_present(env=env)["ok"])

            # Delete one file -> immediate fail-fast naming filename & resolved path (no stale cache!)
            deleted_target = tmp_prompts / "minimax_h3_ref2va.md"
            deleted_target.unlink()
            with self.assertRaises(pl.PromptFileMissingError) as ctx:
                pl.load_prompt("minimax_h3_ref2va.md", env=env)
            self.assertEqual(ctx.exception.code, "PROMPT_FILE_MISSING")
            self.assertIn("minimax_h3_ref2va.md", str(ctx.exception))
            self.assertIn(str(deleted_target.resolve()), str(ctx.exception))

            # Empty file -> immediate fail-fast
            empty_target = tmp_prompts / "qwen_image_2_1_t2i.md"
            empty_target.write_text("   \n\t ", encoding="utf-8")
            with self.assertRaises(pl.PromptFileMissingError) as ctx_empty:
                pl.load_prompt("qwen_image_2_1_t2i", env=env)
            self.assertEqual(ctx_empty.exception.code, "PROMPT_FILE_MISSING")

            # YAML frontmatter -> fail-fast
            fm_target = tmp_prompts / "qwen_image_2_1_edit.md"
            fm_target.write_text("---\ntitle: bad\n---\nPrompt body", encoding="utf-8")
            with self.assertRaises(pl.PromptFileMissingError) as ctx_fm:
                pl.load_prompt("qwen_image_2_1_edit.md", env=env)
            self.assertEqual(ctx_fm.exception.code, "PROMPT_FILE_MISSING")

            # Path traversal -> fail-fast
            with self.assertRaises(pl.PromptFileMissingError) as ctx_trav:
                pl.load_prompt("../config.py", env=env)
            self.assertEqual(ctx_trav.exception.code, "PROMPT_FILE_MISSING")

    # -----------------------------------------------------------------------
    # Row 2: 3-Manifest Packaging Parity (`package.json`, `bin/platodoom.mjs`, `platodoom/bundle.py`)
    # -----------------------------------------------------------------------

    def test_row2_three_manifest_packaging_parity_node_check_and_npm_pack(self) -> None:
        py_manifest = list(plato_bundle.RUNTIME_BUNDLE_MANIFEST)
        self.assertGreaterEqual(len(py_manifest), 198)
        self.assertIn("platodoom/prompt_loader.py", py_manifest)
        self.assertIn("platodoom/llm_providers.py", py_manifest)
        for fname in pl.CANONICAL_FILMS_PROMPTS:
            self.assertIn(f"platodoom/films_prompts/{fname}", py_manifest)

        mjs_text = (REPO_ROOT / "bin" / "platodoom.mjs").read_text(encoding="utf-8")
        m = re.search(r"const RUNTIME_BUNDLE_MANIFEST = \[(.*?)\];", mjs_text, re.DOTALL)
        self.assertIsNotNone(m)
        assert m is not None
        mjs_manifest = re.findall(r'"([^"]+)"', m.group(1))
        self.assertEqual(py_manifest, mjs_manifest)

        # Verify Node syntax checks pass cleanly
        for rel_js in ("bin/platodoom.mjs", "src/index.mjs"):
            proc = subprocess.run(
                ["node", "--check", str(REPO_ROOT / rel_js)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, f"node --check failed on {rel_js}: {proc.stderr}")

        # Verify Python compute_bundle_digest matches Node computeSourceDigest bit-for-bit
        py_digest = plato_bundle.compute_bundle_digest(REPO_ROOT)
        node_digest_script = (
            'import { createHash } from "node:crypto";\n'
            'import { existsSync, readFileSync } from "node:fs";\n'
            'import { join } from "node:path";\n'
            f'const root = {json.dumps(str(REPO_ROOT))};\n'
            'const src = readFileSync(join(root, "bin/platodoom.mjs"), "utf8");\n'
            'const m = src.match(/const RUNTIME_BUNDLE_MANIFEST = \\[(.*?)\\];/s);\n'
            'const list = [...m[1].matchAll(/"([^"]+)"/g)].map(x => x[1]);\n'
            'const hash = createHash("sha256");\n'
            'for (const rel of list) {\n'
            '  const buf = readFileSync(join(root, rel));\n'
            '  hash.update(`${rel}:${buf.length}\\0`);\n'
            '  hash.update(buf);\n'
            '}\n'
            'console.log(hash.digest("hex").slice(0, 16));\n'
        )
        node_proc = subprocess.run(
            ["node", "--input-type=module", "-e", node_digest_script],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(node_proc.returncode, 0, node_proc.stderr)
        self.assertEqual(node_proc.stdout.strip(), py_digest)

        # Verify package.json has no films_prompts exclusion and `npm pack --dry-run` ships all 12 prompts + 2 modules
        pkg_json = json.loads((REPO_ROOT / "package.json").read_text(encoding="utf-8"))
        self.assertNotIn("!platodoom/films_prompts/**", pkg_json.get("files", []))

        pack_proc = subprocess.run(
            ["npm", "pack", "--dry-run", "--json"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(pack_proc.returncode, 0, pack_proc.stderr)
        pack_data = json.loads(pack_proc.stdout)
        packed_paths = {entry["path"] for entry in pack_data[0]["files"]}
        for fname in pl.CANONICAL_FILMS_PROMPTS:
            self.assertIn(f"platodoom/films_prompts/{fname}", packed_paths)
        self.assertIn("platodoom/prompt_loader.py", packed_paths)
        self.assertIn("platodoom/llm_providers.py", packed_paths)

    # -----------------------------------------------------------------------
    # Row 3: Fresh Defaults, Recursive Secret Stripping, 0o600 Mode & Bug Fixes
    # -----------------------------------------------------------------------

    def test_row3_fresh_defaults_recursive_secret_stripping_0600_and_bug_fixes(self) -> None:
        # Python fresh config defaults
        schema = plato_config.DEFAULT_USER_CONFIG_SCHEMA
        self.assertEqual(schema["colab"]["max_concurrent_sessions"], 1)
        self.assertNotIn("compile_timeout_sec", schema["batch"])
        self.assertEqual(schema["films"]["channels"]["knightcore"]["compiler_backend"], "auto")
        self.assertEqual(schema["films"]["channels"]["character-swap"]["compiler_backend"], "auto")
        self.assertNotIn("default_compiler_backend", schema["films"]["channels"]["character-swap"])
        self.assertEqual(schema["llm_providers"]["default_provider"], "auto")
        self.assertEqual(schema["llm_providers"]["lane2_cli_concurrency"], 2)

        # Node bin/platodoom.mjs fresh config defaults via real fresh workspace bootstrap
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "fresh_ws"
            ws.mkdir()
            proc = subprocess.run(
                ["node", str(REPO_ROOT / "bin" / "platodoom.mjs"), "--version"],
                cwd=str(ws),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            boot_cfg_path = ws / ".platodoom" / "config.json"
            self.assertTrue(boot_cfg_path.is_file())
            self.assertEqual(stat.S_IMODE(boot_cfg_path.stat().st_mode), 0o600)
            boot_cfg = json.loads(boot_cfg_path.read_text(encoding="utf-8"))
            self.assertEqual(boot_cfg["colab"]["max_concurrent_sessions"], 1)
            self.assertNotIn("compile_timeout_sec", boot_cfg["batch"])
            self.assertEqual(boot_cfg["films"]["channels"]["knightcore"]["compiler_backend"], "auto")
            self.assertEqual(boot_cfg["films"]["channels"]["character-swap"]["compiler_backend"], "auto")
            self.assertNotIn("default_compiler_backend", boot_cfg["films"]["channels"]["character-swap"])
            # Also confirm all 12 prompts synced into runtime dir
            for fname in pl.CANONICAL_FILMS_PROMPTS:
                self.assertTrue((ws / ".platodoom" / "runtime" / "platodoom" / "films_prompts" / fname).is_file())

        # Node SDK src/index.mjs colab.max_concurrent_sessions == 1
        sdk_proc = subprocess.run(
            [
                "node",
                "--input-type=module",
                "-e",
                f'import {{ resolvePlatoConfig }} from {json.dumps(str(REPO_ROOT / "src" / "index.mjs"))}; '
                'const cfg = resolvePlatoConfig({}, "/tmp", { PLATODOOM_CONFIG_DIR: "/nonexistent_dir_fs050" }); '
                'console.log(JSON.stringify(cfg.colab));',
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(sdk_proc.returncode, 0, sdk_proc.stderr)
        self.assertEqual(json.loads(sdk_proc.stdout)["max_concurrent_sessions"], 1)

        # Latent UnboundLocalError fix in get_user_config_value("colab.launch_mode")
        with tempfile.TemporaryDirectory() as tmp:
            env = {"PLATODOOM_CONFIG_DIR": tmp}
            self.assertEqual(plato_config.get_user_config_value("colab.launch_mode", env=env), "ask")

            # Legacy default_compiler_backend fallback helper
            self.assertEqual(
                plato_config.resolve_channel_compiler_backend({"default_compiler_backend": "gemini"}),
                "gemini",
            )
            self.assertEqual(
                plato_config.resolve_channel_compiler_backend({"compiler_backend": "auto", "default_compiler_backend": "gemini"}),
                "auto",
            )

            # Deeply nested (depth 4) secrets stripped from project .platodoom.json
            proj_dir = Path(tmp) / "project"
            proj_dir.mkdir()
            (proj_dir / ".platodoom.json").write_text(
                json.dumps(
                    {
                        "model": "qwen3.8-27b",
                        "llm_providers": {
                            "providers": {
                                "openai": {
                                    "model_id": "gpt-5",
                                    "api_key": "sk-proj-LEAKED_DEPTH_4_SECRET_999999",
                                    "nested_list": [{"xai_api_key": "xai-LEAKED_LIST_SECRET_123456"}],
                                }
                            }
                        },
                        "openrouter_api_key": "sk-or-v1-TOPLEVEL_SECRET_123456",
                    }
                ),
                encoding="utf-8",
            )
            loaded_proj = plato_config.load_project_config(cwd=proj_dir)
            dumped = json.dumps(loaded_proj)
            self.assertNotIn("LEAKED_DEPTH_4_SECRET", dumped)
            self.assertNotIn("LEAKED_LIST_SECRET", dumped)
            self.assertNotIn("TOPLEVEL_SECRET", dumped)
            self.assertEqual(loaded_proj["llm_providers"]["providers"]["openai"]["model_id"], "gpt-5")

            # atomic_write_json enforces 0o600 automatically for arbitrarily nested secret keys
            nested_secret_file = Path(tmp) / "nested_provider_state.json"
            plato_config.atomic_write_json(
                nested_secret_file,
                {"llm_providers": {"providers": {"xai": {"xai_api_key": "xai-testsecret12345678"}}}},
            )
            self.assertEqual(stat.S_IMODE(nested_secret_file.stat().st_mode), 0o600)

            # save_provider_credential writes 0o600 and reuses auth.hf_token & films.gemini_api_key
            res_hf = lp.save_provider_credential("hf_router", api_key="hf_LiveTestSecretToken12345", env=env)
            self.assertEqual(res_hf["storage_slot"], "auth.hf_token")
            self.assertNotIn("hf_LiveTestSecretToken12345", json.dumps(res_hf))

            res_gem = lp.save_provider_credential("gemini", api_key="AIzaSyTestSecretKeyValue1234567890", env=env)
            self.assertEqual(res_gem["storage_slot"], "films.gemini_api_key")
            self.assertNotIn("AIzaSyTestSecretKeyValue1234567890", json.dumps(res_gem))

            cfg_file = Path(tmp) / "config.json"
            self.assertEqual(stat.S_IMODE(cfg_file.stat().st_mode), 0o600)
            saved_raw = json.loads(cfg_file.read_text(encoding="utf-8"))
            self.assertEqual(saved_raw["auth"]["hf_token"], "hf_LiveTestSecretToken12345")
            self.assertEqual(saved_raw["films"]["gemini_api_key"], "AIzaSyTestSecretKeyValue1234567890")

    # -----------------------------------------------------------------------
    # Row 4: Runtime "auto" Resolution Cascade & Universal Secret Redaction
    # -----------------------------------------------------------------------

    def test_row4_auto_resolution_cascade_and_universal_secret_redaction(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_dir = Path(tmp) / "cfg"
            cfg_dir.mkdir()
            empty_bin = Path(tmp) / "empty_bin"
            empty_bin.mkdir()

            # (a) Mock executable `agy` on isolated PATH -> agy_local
            agy_bin = Path(tmp) / "agy_bin"
            agy_bin.mkdir()
            fake_agy = agy_bin / "agy"
            fake_agy.write_text("#!/bin/sh\necho ok\n", encoding="utf-8")
            os.chmod(fake_agy, 0o755)
            r1 = lp.resolve_auto_provider(env={"PATH": str(agy_bin), "PLATODOOM_CONFIG_DIR": str(cfg_dir)})
            self.assertEqual(r1.provider_id, "agy_local")
            self.assertEqual(r1.backend_alias, "agy-local")

            # (b) Empty PATH + HF_TOKEN -> hf_router Qwen/Qwen4-35B-A3B @ high
            r2 = lp.resolve_auto_provider(
                env={
                    "PATH": str(empty_bin),
                    "PLATODOOM_CONFIG_DIR": str(cfg_dir),
                    "HF_TOKEN": "hf_AutoTestToken12345678",
                }
            )
            self.assertEqual(r2.provider_id, "hf_router")
            self.assertEqual(r2.model_id, "Qwen/Qwen4-35B-A3B")
            self.assertEqual(r2.default_thinking, "high")

            # (c) Empty PATH + no HF_TOKEN + ANTHROPIC_API_KEY -> anthropic
            r3 = lp.resolve_auto_provider(
                env={
                    "PATH": str(empty_bin),
                    "PLATODOOM_CONFIG_DIR": str(cfg_dir),
                    "ANTHROPIC_API_KEY": "sk-ant-api03-TestKey1234567890",
                }
            )
            self.assertEqual(r3.provider_id, "anthropic")

            # (d) Empty PATH + claude executable -> claude_cli
            claude_bin = Path(tmp) / "claude_bin"
            claude_bin.mkdir()
            fake_claude = claude_bin / "claude"
            fake_claude.write_text("#!/bin/sh\necho ok\n", encoding="utf-8")
            os.chmod(fake_claude, 0o755)
            r4 = lp.resolve_auto_provider(env={"PATH": str(claude_bin), "PLATODOOM_CONFIG_DIR": str(cfg_dir)})
            self.assertEqual(r4.provider_id, "claude_cli")

            # (e) Nothing configured -> 503 NO_LLM_COMPILER_CONFIGURED
            with self.assertRaises(lp.LLMProviderError) as ctx_none:
                lp.resolve_auto_provider(env={"PATH": str(empty_bin), "PLATODOOM_CONFIG_DIR": str(cfg_dir)})
            self.assertEqual(ctx_none.exception.code, "NO_LLM_COMPILER_CONFIGURED")
            self.assertEqual(ctx_none.exception.status_code, 503)

            # Universal secret redaction across all key families & status payloads
            sample_tokens = [
                "hf_AbCdEfGh1234567890",
                "sk-proj-1234567890abcdef123456",
                "sk-ant-api03-abcdef1234567890",
                "sk-or-v1-abcdef12345678901234",
                "xai-abcdef12345678901234",
                "AIzaSyAbCdEfGhIjKlMnOpQrStUvWxYz12345",
                "ya29.a0AfH6SMB_TestOAuthToken12345",
                "Bearer MyCustomBearerToken987654",
            ]
            dirty = " ".join(sample_tokens)
            scrubbed = lp.scrub_secrets_text(dirty)
            for tok in sample_tokens:
                raw_core = tok.replace("Bearer ", "")
                self.assertNotIn(raw_core, scrubbed)

            # Verify platodoom.security parity on xai- and sk-or- too
            sec_scrubbed, count = plato_security.redact_secrets_strict(
                "xai-abcdef12345678901234 and sk-or-v1-abcdef12345678901234"
            )
            self.assertGreaterEqual(count, 2)
            self.assertNotIn("xai-abcdef", sec_scrubbed)
            self.assertNotIn("sk-or-v1-", sec_scrubbed)

            # get_llm_providers_status scrubs every configured key
            status = lp.get_llm_providers_status(
                env={
                    "PATH": str(empty_bin),
                    "PLATODOOM_CONFIG_DIR": str(cfg_dir),
                    "HF_TOKEN": "hf_StatusSecretToken9999999",
                    "XAI_API_KEY": "xai-StatusSecretXai9999999",
                    "OPENROUTER_API_KEY": "sk-or-v1-StatusSecretOR9999999",
                }
            )
            status_json = json.dumps(status)
            self.assertNotIn("hf_StatusSecretToken9999999", status_json)
            self.assertNotIn("xai-StatusSecretXai9999999", status_json)
            self.assertNotIn("sk-or-v1-StatusSecretOR9999999", status_json)

    # -----------------------------------------------------------------------
    # Row 5: HF Router Live Local Server Proof (Qwen4, :featherless/:fireworks, Hub Fallback, Wire & Errors)
    # -----------------------------------------------------------------------

    def test_row5_hf_router_local_server_probing_wire_errors_and_truncation(self) -> None:
        hf_base = f"{self.harness.base}/hf/v1"
        hub_base = f"{self.harness.base}/hub/api/models"
        schema = {"type": "object", "properties": {"prompt": {"type": "string"}}, "required": ["prompt"]}

        # (a) Qwen/Qwen4-35B-A3B exact efforts ["xhigh","high","low","none"], "off"->"none", "medium" fails fast
        desc = lp.probe_model_capabilities(
            "hf_router",
            "Qwen/Qwen4-35B-A3B",
            base_url=hf_base,
            hub_api_base_url=hub_base,
            api_key="hf_LocalServerTest123456",
        )
        self.assertEqual(desc.supported_efforts, ("xhigh", "high", "low", "none"))
        self.assertEqual(desc.max_completion_tokens, 32768)
        self.assertEqual(desc.wire_control, "reasoning_effort")
        self.assertTrue(desc.supports_vision)

        with self.assertRaises(lp.LLMProviderError) as ctx_med:
            lp.validate_preflight_capabilities(desc, thinking="medium")
        self.assertEqual(ctx_med.exception.code, "UNSUPPORTED_THINKING_EFFORT")

        # Execute "off" -> "none", explicit max_tokens=99999 clamped to 32768, strictly 1 wire control
        res_off = lp.invoke_llm_structured_json(
            system_prompt="sys",
            user_prompt="user",
            response_schema=schema,
            backend="hf_router",
            base_url=hf_base,
            hub_api_base_url=hub_base,
            model_id="Qwen/Qwen4-35B-A3B",
            api_key="hf_LocalServerTest123456",
            thinking="off",
            max_tokens=99999,
        )
        self.assertEqual(res_off.parsed_json, {"prompt": "ok"})
        self.assertEqual(res_off.reasoning_channel, "message.reasoning")
        self.assertEqual(res_off.reasoning, "deep qwen4 reasoning")
        sent = self.harness.last_post("/hf/v1/chat/completions")["body"]
        self.assertEqual(sent["reasoning_effort"], "none")
        self.assertNotIn("reasoning", sent)
        self.assertNotIn("chat_template_kwargs", sent)
        self.assertEqual(sent["max_tokens"], 32768)

        # (b) :featherless and :fireworks suffix stripping + Hub /api/models/{base_id} fallback
        desc_fl = lp.probe_model_capabilities(
            "hf_router",
            "acme/unlisted-vl:featherless",
            base_url=hf_base,
            hub_api_base_url=hub_base,
            api_key="hf_LocalServerTest123456",
        )
        self.assertEqual(desc_fl.base_model_id, "acme/unlisted-vl")
        self.assertEqual(desc_fl.pinned_provider, "featherless-ai")
        self.assertEqual(desc_fl.pipeline_tag, "image-text-to-text")
        self.assertTrue(desc_fl.supports_vision)
        self.assertTrue(desc_fl.gated)
        self.assertEqual(desc_fl.max_completion_tokens, 16384)

        desc_fw = lp.probe_model_capabilities(
            "hf_router",
            "acme/unlisted-vl:fireworks",
            base_url=hf_base,
            hub_api_base_url=hub_base,
            api_key="hf_LocalServerTest123456",
        )
        self.assertEqual(desc_fw.pinned_provider, "fireworks-ai")
        self.assertEqual(desc_fw.max_completion_tokens, 65536)

        # Missing pinned provider -> HF_ROUTER_PROVIDER_UNAVAILABLE
        with self.assertRaises(lp.LLMProviderError) as ctx_prov:
            lp.probe_model_capabilities(
                "hf_router",
                "acme/unlisted-vl:nonexistent",
                base_url=hf_base,
                hub_api_base_url=hub_base,
                api_key="hf_LocalServerTest123456",
            )
        self.assertEqual(ctx_prov.exception.code, "HF_ROUTER_PROVIDER_UNAVAILABLE")

        # (c) providers: [] and 0 live providers -> HF_ROUTER_MODEL_UNROUTABLE
        for bad_model in ("acme/unhosted-model", "acme/dead-providers-model", "acme/missing-404"):
            with self.assertRaises(lp.LLMProviderError) as ctx_unr:
                lp.probe_model_capabilities(
                    "hf_router",
                    bad_model,
                    base_url=hf_base,
                    hub_api_base_url=hub_base,
                    api_key="hf_LocalServerTest123456",
                )
            self.assertEqual(ctx_unr.exception.code, "HF_ROUTER_MODEL_UNROUTABLE")

        # (d) reasoning-object-only provider sends ONLY `reasoning` (never reasoning_effort or chat_template_kwargs)
        desc_ro = lp.probe_model_capabilities(
            "hf_router",
            "acme/reasoning-object-model",
            base_url=hf_base,
            hub_api_base_url=hub_base,
            api_key="hf_LocalServerTest123456",
        )
        _, _, ro_body, ro_wire, _ = lp.build_hf_router_request(
            desc_ro,
            system_prompt="s",
            user_prompt="u",
            thinking="high",
            base_url=hf_base,
        )
        self.assertEqual(ro_wire, "reasoning_object")
        self.assertEqual(ro_body["reasoning"], {"effort": "high"})
        self.assertNotIn("reasoning_effort", ro_body)
        self.assertNotIn("chat_template_kwargs", ro_body)
        self.assertNotIn("max_tokens", ro_body)

        # (e) HTTP 200 in-body error (with secret scrubbing), SSE mid-stream error, COMPLETION_TRUNCATED_LENGTH, HTTP 400 thinking rejection (0 retries)
        with self.assertRaises(lp.LLMProviderError) as ctx_200:
            lp.invoke_llm_structured_json(
                system_prompt="sys",
                user_prompt="TRIGGER_HTTP200_ERROR",
                backend="hf_router",
                base_url=hf_base,
                hub_api_base_url=hub_base,
                model_id="Qwen/Qwen4-35B-A3B",
                api_key="hf_LocalServerTest123456",
                thinking="high",
            )
        self.assertEqual(ctx_200.exception.code, "PROVIDER_IN_BODY_ERROR")
        self.assertNotIn("hf_secret_token_99999999", str(ctx_200.exception))

        with self.assertRaises(lp.LLMProviderError) as ctx_sse:
            lp.invoke_llm_structured_json(
                system_prompt="sys",
                user_prompt="TRIGGER_SSE_ERROR",
                backend="hf_router",
                base_url=hf_base,
                hub_api_base_url=hub_base,
                model_id="Qwen/Qwen4-35B-A3B",
                api_key="hf_LocalServerTest123456",
                thinking="high",
                stream=True,
            )
        self.assertEqual(ctx_sse.exception.code, "PROVIDER_IN_BODY_ERROR")

        with self.assertRaises(lp.LLMProviderError) as ctx_len:
            lp.invoke_llm_structured_json(
                system_prompt="sys",
                user_prompt="TRIGGER_TRUNCATED_LENGTH",
                backend="hf_router",
                base_url=hf_base,
                hub_api_base_url=hub_base,
                model_id="Qwen/Qwen4-35B-A3B",
                api_key="hf_LocalServerTest123456",
                thinking="high",
            )
        self.assertEqual(ctx_len.exception.code, "COMPLETION_TRUNCATED_LENGTH")

        before_posts = sum(1 for r in self.harness.requests if r["method"] == "POST" and r["path"] == "/hf/v1/chat/completions")
        with self.assertRaises(lp.LLMProviderError) as ctx_400:
            lp.invoke_llm_structured_json(
                system_prompt="sys",
                user_prompt="TRIGGER_HTTP400_THINKING_REJECT",
                backend="hf_router",
                base_url=hf_base,
                hub_api_base_url=hub_base,
                model_id="Qwen/Qwen4-35B-A3B",
                api_key="hf_LocalServerTest123456",
                thinking="high",
            )
        after_posts = sum(1 for r in self.harness.requests if r["method"] == "POST" and r["path"] == "/hf/v1/chat/completions")
        self.assertEqual(ctx_400.exception.code, "THINKING_PARAM_REJECTED_BY_PROVIDER")
        self.assertEqual(after_posts - before_posts, 1, "Must never silently drop thinking and retry on HTTP 400/422")

    # -----------------------------------------------------------------------
    # Row 6: Anthropic, Gemini, OpenAI, OpenRouter, xAI, Ollama, LM Studio, llama.cpp, Colab, Tier 3 & Pre-Flight Guards
    # -----------------------------------------------------------------------

    def test_row6_all_providers_wire_contracts_signatures_and_preflight_guards(self) -> None:
        schema = {"type": "object", "properties": {"prompt": {"type": "string"}}, "required": ["prompt"]}

        # (a) Anthropic Adaptive vs Legacy budget + omit temperature/top_p/top_k + opaque signature & redacted_thinking
        res_ant = lp.invoke_llm_structured_json(
            system_prompt="sys",
            user_prompt="user",
            response_schema=schema,
            backend="anthropic",
            base_url=f"{self.harness.base}/anthropic/v1/messages",
            model_id="claude-sonnet-4-6",
            api_key="sk-ant-testkey1234567890",
            thinking="high",
            temperature=0.7,
            top_p=0.9,
            top_k=40,
        )
        self.assertEqual(res_ant.parsed_json, {"prompt": "anthropic_ok"})
        self.assertEqual(res_ant.reasoning_channel, "structured_thinking_block")
        ant_sent = self.harness.last_post("/anthropic/v1/messages")["body"]
        self.assertEqual(ant_sent["thinking"], {"type": "adaptive"})
        self.assertEqual(ant_sent["output_config"]["effort"], "high")
        self.assertNotIn("temperature", ant_sent)
        self.assertNotIn("top_p", ant_sent)
        self.assertNotIn("top_k", ant_sent)
        ant_next = lp.append_assistant_turn_with_signatures([{"role": "user", "content": "hi"}], res_ant)
        self.assertEqual(ant_next[-1]["content"][0]["signature"], "sig_opaque_abc123")
        self.assertEqual(ant_next[-1]["content"][1]["type"], "redacted_thinking")

        desc_ant_legacy = lp.probe_model_capabilities(
            "anthropic",
            "claude-3-7-sonnet",
            base_url=f"{self.harness.base}/anthropic/v1/messages",
            api_key="sk-ant-testkey1234567890",
        )
        _, _, leg_body, _, _ = lp.build_anthropic_request(
            desc_ant_legacy,
            system_prompt="sys",
            user_prompt="user",
            thinking="high",
            max_tokens=1000,
            temperature=0.5,
        )
        self.assertEqual(leg_body["thinking"]["type"], "enabled")
        self.assertGreater(leg_body["max_tokens"], leg_body["thinking"]["budget_tokens"])
        self.assertNotIn("temperature", leg_body)

        # (b) Gemini 2.5 thinkingBudget XOR Gemini 3+ thinkingLevel, x-goog-api-key header, omit temperature, exclude part.thought, preserve thoughtSignature, unknown ID -> default
        res_g25 = lp.invoke_llm_structured_json(
            system_prompt="sys",
            user_prompt="user",
            response_schema=schema,
            backend="gemini",
            base_url=f"{self.harness.base}/gemini/v1beta/models",
            model_id="gemini-2.5-flash",
            api_key="AIzaSyGeminiTestKey12345678901234",
            thinking="high",
            temperature=0.4,
        )
        self.assertEqual(res_g25.parsed_json, {"prompt": "gemini_ok"})
        self.assertEqual(res_g25.reasoning, "INTERNAL THOUGHT NOT JSON")
        self.assertNotIn("INTERNAL THOUGHT", res_g25.content)
        g25_req = self.harness.last_post(":generateContent")
        self.assertNotIn("key=", g25_req["path"])
        self.assertEqual(g25_req["headers"].get("x-goog-api-key"), "AIzaSyGeminiTestKey12345678901234")
        g25_tc = g25_req["body"]["generationConfig"]["thinkingConfig"]
        self.assertIn("thinkingBudget", g25_tc)
        self.assertNotIn("thinkingLevel", g25_tc)
        self.assertNotIn("temperature", g25_req["body"]["generationConfig"])
        gem_next = lp.append_assistant_turn_with_signatures([{"role": "user", "parts": [{"text": "hi"}]}], res_g25)
        self.assertEqual(gem_next[-1]["parts"][1]["thoughtSignature"], "gem_sig_opaque_987")

        desc_g3 = lp.probe_model_capabilities(
            "gemini",
            "gemini-3-flash-preview",
            base_url=f"{self.harness.base}/gemini/v1beta/models",
            api_key="AIzaSyGeminiTestKey12345678901234",
        )
        _, _, g3_body, _, _ = lp.build_gemini_request(
            desc_g3,
            system_prompt="s",
            user_prompt="u",
            thinking="high",
            temperature=0.3,
        )
        self.assertEqual(g3_body["generationConfig"]["thinkingConfig"], {"thinkingLevel": "HIGH"})
        self.assertNotIn("thinkingBudget", g3_body["generationConfig"]["thinkingConfig"])
        self.assertNotIn("temperature", g3_body["generationConfig"])

        desc_gunk = lp.probe_model_capabilities(
            "gemini",
            "gemini-mystery-99",
            base_url=f"{self.harness.base}/gemini/v1beta/models",
            api_key="AIzaSyGeminiTestKey12345678901234",
        )
        self.assertFalse(desc_gunk.supports_thinking)
        self.assertEqual(desc_gunk.wire_control, "omit")

        # (c) OpenAI o3/gpt-5 max_completion_tokens, omit temperature/top_p/logprobs, /v1/responses for reasoning+tools, unknown ID -> default
        res_oai = lp.invoke_llm_structured_json(
            system_prompt="sys",
            user_prompt="user",
            response_schema=schema,
            backend="openai",
            base_url=f"{self.harness.base}/openai/v1",
            model_id="o3",
            api_key="sk-proj-OpenAITestKey12345678901234",
            thinking="high",
            tools=[{"type": "function", "name": "ping", "parameters": {"type": "object"}}],
            temperature=0.5,
            top_p=0.9,
            logprobs=True,
            max_tokens=4096,
        )
        self.assertEqual(res_oai.parsed_json, {"prompt": "openai_responses_ok"})
        oai_req = self.harness.last_post("/openai/v1/responses")
        self.assertEqual(oai_req["body"]["reasoning"], {"effort": "high"})
        self.assertNotIn("temperature", oai_req["body"])
        self.assertNotIn("top_p", oai_req["body"])
        self.assertNotIn("logprobs", oai_req["body"])
        oai_next = lp.append_assistant_turn_with_signatures([{"role": "user", "content": "hi"}], res_oai)
        self.assertEqual(oai_next[1]["encrypted_content"], "enc_opaque_blob")

        desc_o3 = lp.resolve_openai_family_capabilities("o3")
        _, _, o3_chat, _, _ = lp.build_openai_compat_request(
            desc_o3,
            system_prompt="s",
            user_prompt="u",
            thinking="high",
            base_url=f"{self.harness.base}/openai/v1",
            max_tokens=2048,
            temperature=0.5,
            top_p=0.8,
            logprobs=True,
        )
        self.assertEqual(o3_chat["max_completion_tokens"], 2048)
        self.assertNotIn("max_tokens", o3_chat)
        self.assertNotIn("temperature", o3_chat)
        self.assertNotIn("top_p", o3_chat)
        self.assertNotIn("logprobs", o3_chat)
        with self.assertRaises(lp.LLMProviderError) as ctx_o3_off:
            lp.validate_preflight_capabilities(desc_o3, thinking="off")
        self.assertEqual(ctx_o3_off.exception.code, "UNSUPPORTED_THINKING_EFFORT")
        self.assertFalse(lp.resolve_openai_family_capabilities("unknown-openai-custom-99").supports_thinking)

        # (d) OpenRouter, xAI, Ollama (reasoning_effort: "none", never think: false), LM Studio, llama.cpp, Colab Supervisor, Tier 3 Custom/MLX
        desc_or = lp.probe_model_capabilities(
            "openai_compat", "anthropic/claude-sonnet-4", preset_id="openrouter", base_url=f"{self.harness.base}/openrouter/v1", api_key="sk-or-v1-test1234567890"
        )
        _, _, or_body, _, _ = lp.build_openai_compat_request(desc_or, system_prompt="s", user_prompt="u", thinking="off", base_url=f"{self.harness.base}/openrouter/v1")
        self.assertEqual(or_body["reasoning"], {"enabled": False})

        desc_xai = lp.probe_model_capabilities(
            "openai_compat", "grok-3-mini", preset_id="xai", base_url=f"{self.harness.base}/xai/v1", api_key="xai-test1234567890"
        )
        self.assertEqual(desc_xai.supported_efforts, ("low", "high"))
        with self.assertRaises(lp.LLMProviderError) as ctx_xai:
            lp.validate_preflight_capabilities(desc_xai, thinking="medium")
        self.assertEqual(ctx_xai.exception.code, "UNSUPPORTED_THINKING_EFFORT")

        desc_oll = lp.probe_model_capabilities(
            "openai_compat", "qwen3:32b", preset_id="ollama", base_url=f"{self.harness.base}/ollama/v1"
        )
        _, _, oll_body, _, _ = lp.build_openai_compat_request(desc_oll, system_prompt="s", user_prompt="u", thinking="off", base_url=f"{self.harness.base}/ollama/v1")
        self.assertEqual(oll_body["reasoning_effort"], "none")
        self.assertNotIn("think", oll_body)

        desc_lms = lp.probe_model_capabilities(
            "openai_compat", "qwen3-32b-mlx", preset_id="lmstudio", base_url=f"{self.harness.base}/lmstudio/v1"
        )
        self.assertEqual(desc_lms.supported_efforts, ("off", "low", "high"))

        desc_lcpp = lp.probe_model_capabilities(
            "openai_compat", "local-gguf", preset_id="llamacpp", base_url=f"{self.harness.base}/llamacpp/v1"
        )
        self.assertEqual(desc_lcpp.supported_efforts, ("low", "high"))

        desc_colab = lp.probe_model_capabilities(
            "openai_compat", "qwen3.8-27b", preset_id="colab_supervisor", base_url=f"{self.harness.base}/colab/v1"
        )
        self.assertTrue(desc_colab.supports_thinking)
        _, _, colab_body, _, _ = lp.build_openai_compat_request(desc_colab, system_prompt="s", user_prompt="u", thinking="xhigh", base_url=f"{self.harness.base}/colab/v1")
        self.assertEqual(colab_body["reasoning_effort"], "xhigh")

        # Tier 3 Custom/MLX defaults strictly to Model Default + opt-in manual wire
        desc_mlx = lp.probe_model_capabilities("openai_compat", "mlx-community/qwen", preset_id="mlx")
        self.assertEqual(desc_mlx.tier, 3)
        self.assertEqual(desc_mlx.control_kind, "manual")
        with self.assertRaises(lp.LLMProviderError) as ctx_mlx:
            lp.validate_preflight_capabilities(desc_mlx, thinking="high")
        self.assertEqual(ctx_mlx.exception.code, "UNSUPPORTED_THINKING_EFFORT")
        _, _, mlx_opt, _, _ = lp.build_openai_compat_request(
            desc_mlx,
            system_prompt="s",
            user_prompt="u",
            thinking="high",
            base_url="http://127.0.0.1:8080/v1",
            manual_wire_protocol="chat_template_kwargs_enable_thinking",
        )
        self.assertEqual(mlx_opt["chat_template_kwargs"], {"enable_thinking": True})

        # (e) Pre-flight VISION_NOT_SUPPORTED (never strips images) & TOOL_CALLING_UNSUPPORTED_BY_MODEL
        desc_text_only = lp.probe_model_capabilities(
            "hf_router",
            "acme/text-only-model:fireworks",
            base_url=f"{self.harness.base}/hf/v1",
            hub_api_base_url=f"{self.harness.base}/hub/api/models",
            api_key="hf_LocalServerTest123456",
        )
        self.assertFalse(desc_text_only.supports_vision)
        self.assertFalse(desc_text_only.supports_tools)
        dummy_img = {"mime_type": "image/png", "data_base64": base64.b64encode(b"\x89PNG\r\n").decode("ascii")}
        with self.assertRaises(lp.LLMProviderError) as ctx_vis:
            lp.build_hf_router_request(desc_text_only, system_prompt="s", user_prompt="u", images=[dummy_img])
        self.assertEqual(ctx_vis.exception.code, "VISION_NOT_SUPPORTED")
        with self.assertRaises(lp.LLMProviderError) as ctx_tools:
            lp.build_hf_router_request(desc_text_only, system_prompt="s", user_prompt="u", tools=[{"type": "function"}])
        self.assertEqual(ctx_tools.exception.code, "TOOL_CALLING_UNSUPPORTED_BY_MODEL")

    # -----------------------------------------------------------------------
    # Row 7: Lane 2 CLIs (`agy`, `claude`, `codex`, `gemini`) Wire & Parser Proofs
    # -----------------------------------------------------------------------

    def test_row7_lane2_cli_parsers_mutual_exclusion_and_schema_validation(self) -> None:
        # (a) Parse live `agy models` if installed on host, plus fixture parsing
        fixture_stdout = (
            "\r⠋ Fetching available models...\r"
            "gemini-4-neon-high            Gemini Neon (High)\n"
            "gemini-4-neon-xhigh           Gemini Neon (XHigh)\n"
            "gemini-4-neon-low\tGemini Neon (Low)\n"
            "gemini-pro-orchestrator-neon  Orchestrator (Neon)\n"
        )
        parsed = lp.parse_agy_models_output(fixture_stdout)
        self.assertEqual(
            parsed["gemini-4-neon"]["effort_slugs"],
            {"high": "gemini-4-neon-high", "xhigh": "gemini-4-neon-xhigh", "low": "gemini-4-neon-low"},
        )
        self.assertTrue(parsed["gemini-pro-orchestrator-neon"]["standalone"])

        if shutil.which("agy"):
            live_proc = subprocess.run(["agy", "models"], capture_output=True, text=True, timeout=15, check=False)
            if live_proc.returncode == 0 and live_proc.stdout.strip():
                live_parsed = lp.parse_agy_models_output(live_proc.stdout)
                self.assertGreater(len(live_parsed), 0)

        # Strict mutual exclusion on agy: suffixed --model XOR base --model + --effort; always --print-timeout 0s
        desc_agy_suf = lp.probe_agy_cli_capabilities(
            "gemini-4-neon",
            subprocess_fn=lambda *a, **k: subprocess.CompletedProcess(a[0], 0, stdout=fixture_stdout, stderr=""),
            refresh=True,
        )
        argv_suf, _, _, wire_suf = lp.build_agy_cli_command(
            desc_agy_suf,
            system_prompt="sys",
            user_prompt="usr",
            thinking="xhigh",
        )
        self.assertEqual(wire_suf, "agy_model_suffix")
        self.assertIn("--print-timeout", argv_suf)
        self.assertEqual(argv_suf[argv_suf.index("--print-timeout") + 1], "0s")
        self.assertEqual(argv_suf[argv_suf.index("--model") + 1], "gemini-4-neon-xhigh")
        self.assertNotIn("--effort", argv_suf)
        self.assertNotIn("gemini-4-hydrogen-low", argv_suf)

        # Non-suffixed model uses base --model + --effort (never suffixed)
        desc_agy_base = lp.probe_agy_cli_capabilities(
            "custom-base-model",
            subprocess_fn=lambda *a, **k: subprocess.CompletedProcess(a[0], 0, stdout=fixture_stdout, stderr=""),
            refresh=True,
        )
        argv_base, _, _, wire_base = lp.build_agy_cli_command(
            desc_agy_base,
            system_prompt="sys",
            user_prompt="usr",
            thinking="high",
        )
        self.assertEqual(wire_base, "agy_effort_flag")
        self.assertEqual(argv_base[argv_base.index("--model") + 1], "custom-base-model")
        self.assertEqual(argv_base[argv_base.index("--effort") + 1], "high")

        # (b) claude: strips CLAUDE_CODE_EFFORT_LEVEL and pairs --verbose with stream-json
        desc_claude = lp.resolve_tier3_capabilities("claude_cli", "claude-sonnet-4-6")
        argv_c, env_c, _, _ = lp.build_claude_cli_command(
            desc_claude,
            system_prompt="sys",
            user_prompt="usr",
            thinking="high",
            env={"PATH": "/usr/bin", "CLAUDE_CODE_EFFORT_LEVEL": "low"},
        )
        self.assertNotIn("CLAUDE_CODE_EFFORT_LEVEL", env_c)
        self.assertIn("--verbose", argv_c)
        self.assertEqual(argv_c[argv_c.index("--output-format") + 1], "stream-json")
        self.assertEqual(argv_c[argv_c.index("--effort") + 1], "high")

        # (c) codex: --skip-git-repo-check --ephemeral -c 'model_reasoning_effort=...' --output-schema
        with lp.IsolatedScratchDir() as sdir:
            self.assertEqual(stat.S_IMODE(sdir.stat().st_mode), 0o700)
            desc_codex = lp.resolve_tier3_capabilities("codex_cli", "gpt-5-codex")
            argv_x, _, out_x, _ = lp.build_codex_cli_command(
                desc_codex,
                system_prompt="sys",
                user_prompt="usr",
                scratch_dir=sdir,
                thinking="xhigh",
                response_schema={"type": "object", "required": ["prompt"]},
            )
            self.assertIn("--skip-git-repo-check", argv_x)
            self.assertIn("--ephemeral", argv_x)
            self.assertIn('model_reasoning_effort="xhigh"', argv_x)
            self.assertIn("--output-schema", argv_x)
            self.assertIsNotNone(out_x)

            # (d) gemini CLI: 0o700 ephemeral GEMINI_CLI_SYSTEM_SETTINGS_PATH + Python schema validation fail-fast
            desc_gcli = lp.resolve_tier3_capabilities("gemini_cli", "gemini-2.5-flash")
            _, env_g, _, _ = lp.build_gemini_cli_command(
                desc_gcli,
                system_prompt="sys",
                user_prompt="usr",
                scratch_dir=sdir,
                thinking="high",
            )
            settings_path = Path(env_g["GEMINI_CLI_SYSTEM_SETTINGS_PATH"])
            self.assertTrue(settings_path.is_file())
            self.assertEqual(stat.S_IMODE(settings_path.stat().st_mode), 0o600)
            settings_doc = json.loads(settings_path.read_text(encoding="utf-8"))
            self.assertEqual(
                settings_doc["modelConfigs"]["customOverrides"][0]["modelConfig"]["generateContentConfig"]["thinkingConfig"]["thinkingBudget"],
                24576,
            )

        with self.assertRaises(lp.LLMProviderError) as ctx_schema:
            lp.invoke_llm_structured_json(
                system_prompt="sys",
                user_prompt="usr",
                response_schema={"type": "object", "properties": {"prompt": {"type": "string"}}, "required": ["prompt"]},
                backend="gemini_cli",
                model_id="gemini-2.5-flash",
                subprocess_fn=lambda *a, **k: subprocess.CompletedProcess(a[0], 0, stdout='{"wrong_key": 123}', stderr=""),
            )
        self.assertEqual(ctx_schema.exception.code, "SCHEMA_VALIDATION_ERROR")

    # -----------------------------------------------------------------------
    # Row 8: Exclusive 5-Channel Extractor, Real POSIX PGID Teardown & Socket Abort
    # -----------------------------------------------------------------------

    def test_row8_five_channel_precedence_real_pgid_cancellation_and_socket_abort(self) -> None:
        # Exclusive 5-channel reasoning precedence (1 > 2 > 3 > 4 > 5)
        r1 = lp.extract_reasoning_and_content(
            {
                "choices": [
                    {
                        "message": {
                            "reasoning": "ch1_wins",
                            "reasoning_content": "ch2_ignored",
                            "reasoning_details": [{"text": "ch3_ignored"}],
                            "content": "<think>ch5_stripped</think>{\"a\":1}",
                        },
                        "finish_reason": "stop",
                    }
                ]
            },
            provider_kind="openai_compat",
        )
        self.assertEqual(r1.reasoning_channel, "message.reasoning")
        self.assertEqual(r1.reasoning, "ch1_wins")
        self.assertEqual(r1.content, '{"a":1}')

        r2 = lp.extract_reasoning_and_content(
            {"choices": [{"message": {"reasoning_content": "ch2_wins", "reasoning_details": [{"text": "ch3"}], "content": "ok"}, "finish_reason": "stop"}]},
            provider_kind="openai_compat",
        )
        self.assertEqual(r2.reasoning_channel, "message.reasoning_content")
        self.assertEqual(r2.reasoning, "ch2_wins")

        r3 = lp.extract_reasoning_and_content(
            {"choices": [{"message": {"reasoning_details": [{"text": "ch3_wins"}], "content": "ok"}, "finish_reason": "stop"}]},
            provider_kind="openai_compat",
        )
        self.assertEqual(r3.reasoning_channel, "message.reasoning_details")
        self.assertEqual(r3.reasoning, "ch3_wins")

        r5 = lp.extract_reasoning_and_content(
            {"choices": [{"message": {"content": "<think>ch5_wins</think>visible"}, "finish_reason": "stop"}]},
            provider_kind="openai_compat",
        )
        self.assertEqual(r5.reasoning_channel, "think_tag_fallback")
        self.assertEqual(r5.reasoning, "ch5_wins")
        self.assertEqual(r5.content, "visible")

        # Real POSIX process-group cancellation with parent + grandchild `sleep 60` inside 0o700 scratch dir
        mgr = lp.CompileJobManager()
        pids_ready = threading.Event()
        recorded: Dict[str, Any] = {}

        def _pgid_worker(ctx: lp.CompileJobContext) -> Dict[str, Any]:
            with lp.IsolatedScratchDir(prefix="platodoom_pgid_test_", cancel_token=ctx.cancel_token) as sdir:
                recorded["scratch_dir"] = sdir
                recorded["scratch_mode"] = stat.S_IMODE(sdir.stat().st_mode)
                pid_file = sdir / "child_pids.txt"
                script = (
                    f'sleep 60 & c1=$!; sleep 60 & c2=$!; '
                    f'printf "%s %s\\n" "$c1" "$c2" > "{pid_file}"; wait'
                )
                proc = subprocess.Popen(
                    ["/bin/sh", "-c", script],
                    cwd=str(sdir),
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    start_new_session=True,
                )
                ctx.cancel_token.register_process(proc)
                recorded["parent_pid"] = proc.pid
                deadline = time.monotonic() + 3.0
                while time.monotonic() < deadline and not (pid_file.is_file() and pid_file.read_text().strip()):
                    time.sleep(0.02)
                recorded["child_pids"] = [int(x) for x in pid_file.read_text().split()]
                pids_ready.set()
                proc.wait()
                ctx.cancel_token.raise_if_cancelled()
                return {"done": True}

        job_init = mgr.submit(_pgid_worker, kind="pgid_test", metadata={"api_key": "sk-ant-should_redact_123456"})
        self.assertEqual(job_init["metadata"]["api_key"], "[REDACTED]")
        self.assertTrue(pids_ready.wait(timeout=5.0), "Subprocess tree did not start in time")
        self.assertEqual(recorded["scratch_mode"], 0o700)

        t_cancel = time.monotonic()
        cancel_res = mgr.cancel_job(job_init["compile_job_id"], reason="test_abort")
        cancel_elapsed = time.monotonic() - t_cancel
        final_snap = mgr.wait_for_job(job_init["compile_job_id"], timeout=5.0)

        self.assertTrue(cancel_res["ok"])
        self.assertEqual(final_snap["state"], "cancelled")
        self.assertLessEqual(cancel_elapsed, 5.0)
        self.assertFalse(recorded["scratch_dir"].exists(), "0o700 scratch dir must be deleted immediately on cancel")

        # Verify 0 orphan PIDs (both parent and both grandchild sleeps are dead)
        for pid in [recorded["parent_pid"], *recorded["child_pids"]]:
            alive = True
            for _ in range(20):
                try:
                    os.kill(pid, 0)
                    time.sleep(0.02)
                except ProcessLookupError:
                    alive = False
                    break
            self.assertFalse(alive, f"Orphan PID {pid} survived PGID cancellation!")

        # Real slow HTTP stream socket abort in < 1.0 s
        self.harness.slow_stream_started.clear()
        self.harness.slow_stream_release.clear()

        def _http_slow_worker(ctx: lp.CompileJobContext) -> lp.LLMInvocationResult:
            return lp.invoke_llm_structured_json(
                system_prompt="s",
                user_prompt="u",
                backend="custom",
                base_url=f"{self.harness.base}/slow/v1",
                model_id="slow-model",
                stream=True,
                cancel_token=ctx.cancel_token,
            )

        slow_job = mgr.submit(_http_slow_worker, kind="http_slow_test")
        self.assertTrue(self.harness.slow_stream_started.wait(timeout=5.0))
        t_http_cancel = time.monotonic()
        mgr.cancel_job(slow_job["compile_job_id"], reason="test_http_abort")
        slow_final = mgr.wait_for_job(slow_job["compile_job_id"], timeout=3.0)
        http_abort_sec = time.monotonic() - t_http_cancel
        self.assertEqual(slow_final["state"], "cancelled")
        self.assertLess(http_abort_sec, 1.0)

    # -----------------------------------------------------------------------
    # Row 9: Operational Budget — Cold Import <= 500 ms & 0 Heavy Imports
    # -----------------------------------------------------------------------

    def test_row9_cold_import_budget_and_zero_heavy_imports(self) -> None:
        probe_code = (
            "import json, sys, time\n"
            "t0 = time.perf_counter()\n"
            "import platodoom.prompt_loader\n"
            "import platodoom.llm_providers\n"
            "import platodoom.config\n"
            "import platodoom.bundle\n"
            "elapsed_ms = (time.perf_counter() - t0) * 1000.0\n"
            "heavy = ['numpy', 'scipy', 'torch', 'PIL', 'librosa', 'soundfile', 'google', 'httpx', 'requests', 'yaml', 'pydantic']\n"
            "loaded_heavy = [m for m in heavy if m in sys.modules]\n"
            "print(json.dumps({'elapsed_ms': elapsed_ms, 'loaded_heavy': loaded_heavy}))\n"
        )
        proc = subprocess.run(
            [sys.executable, "-c", probe_code],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["loaded_heavy"], [], f"Heavy eager imports detected: {data['loaded_heavy']}")
        self.assertLessEqual(data["elapsed_ms"], 500.0, f"Cold import exceeded 500 ms: {data['elapsed_ms']:.1f} ms")


if __name__ == "__main__":
    unittest.main()
