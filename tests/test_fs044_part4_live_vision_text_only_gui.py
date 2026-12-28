"""FS-044 Part 4 of 6 — Live Endpoint Vision Truthfulness & Zero-Fallback Text-Only GUI Completion Suite.

Verifies all Part 4 `{correct required outputs}` against a real loopback OpenAI-compatible HTTP
server (`ThreadingHTTPServer`) serving catalog-vision-capable alias `qwen4-obliteratus-35b` with
toggleable live `/v1/models` and `/health` capability metadata (`vision: false` / `["text"]` vs
`vision: true` / `["text", "image"]`), real local git GUI repositories, real PNG artifacts on disk,
and a real loopback Telegram Bot API HTTP server:

1. Live Telemetry Overrides Static Catalog & Zero-Extra-Roundtrip Caching (plus bounded `/health` fallback)
2. Zero-Fallback Text-Only GUI End-to-End across `platodoom-colab` (`queue`, `fail-fast`, `fallback-agy`)
   AND `hybrid` (`0` image payloads sent, `0` AGY calls, full Stage B preserved, transparent disclosure
   in `judge-verdict.json`, `satisfaction_summary`, `afk-state.json`, `pr_body`, Telegram ship notice,
   and Exploratory QA)
3. Native Colab Multimodal Vision Preserved when live server reports `vision: true` & `["text", "image"]`
4. Defense-in-Depth Direct Low-Level Image Guard (HTTP, `omp`, `fallback-agy` isolation, outage exclusion)
5. Pure `"agy"` Mode Non-Regression (`0 ms`, `0` Colab HTTP probes)
"""

from __future__ import annotations

import json
import os
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import unittest
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Mapping, Optional
from unittest import mock

from platodoom import catalog as plato_catalog
from platodoom.afk import control_plane as afk_control_plane
from platodoom.afk import coordinator as afk_coordinator
from platodoom.afk import evaluation_cascade as afk_eval_cascade
from platodoom.afk import llm_runner as afk_llm_runner
from platodoom.afk import polish_loop as afk_polish_loop
from platodoom.afk import telegram as afk_telegram
from platodoom.afk.config_schema import UNIVERSAL_QUALITY_DIMENSIONS
from platodoom.afk.control_plane import run_exploratory_qa_turn, run_orchestrator_stage
from platodoom.afk.coordinator import _extract_provider_outage_metadata, execute_turn_for_signal
from platodoom.afk.git_stacking import _build_pr_body
from platodoom.afk.llm_runner import (
    PlatodoomRunnerError,
    _run_colab_via_http,
    get_shared_colab_endpoint_manager,
    release_shared_colab_endpoint_managers,
    resolve_live_colab_capabilities,
    resolve_role_dispatch_target,
    run_agentic_stage_turn,
    run_colab_turn,
    run_structured_control_plane_turn,
)
from platodoom.afk.paths import ensure_afk_layout, resolve_afk_paths
from platodoom.afk.provider_status import (
    collect_live_colab_status_summary,
    is_model_vision_capable,
    probe_warm_colab_recovery,
)
from platodoom.afk.quality_contract import ensure_repo_quality_contract
from platodoom.afk.sandcastle_engine import adapt_run_config_for_live_vision
from platodoom.afk.satisfaction_judge import run_stage_c_satisfaction_judge
from platodoom.afk.state import load_afk_state
from platodoom.rsi.omp_runner import (
    ColabVisionMismatchError,
    extract_live_endpoint_vision,
    run_omp_rsi_turn,
)

CATALOG_VISION_ALIAS = "qwen4-obliteratus-35b"


def _make_valid_png_bytes(width: int = 8, height: int = 8, rgb: tuple[int, int, int] = (32, 96, 192)) -> bytes:
    """Generates a valid minimal RGB PNG image on disk using only Python stdlib (`zlib`/`struct`)."""
    def _chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", crc)

    ihdr = struct.pack("!IIBBBBB", width, height, 8, 2, 0, 0, 0)
    row = b"\x00" + bytes(rgb) * width
    raw = row * height
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(raw))
        + _chunk(b"IEND", b"")
    )


def _git(repo_dir: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo_dir),
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _create_gui_git_repo(root: Path, repo_id: str = "demo-gui") -> Path:
    """Creates a real local git repository configured as a GUI repo with passing tests and a spec."""
    repo_dir = root / repo_id
    repo_dir.mkdir(parents=True, exist_ok=True)
    _git(repo_dir, "init", "-b", "main")
    _git(repo_dir, "config", "user.name", "FS044 Test")
    _git(repo_dir, "config", "user.email", "fs044-test@local.invalid")
    (repo_dir / "index.html").write_text(
        "<!doctype html><html><body><h1>Demo GUI</h1><button id='go'>Run</button></body></html>\n",
        encoding="utf-8",
    )
    (repo_dir / "app.py").write_text("def render_title() -> str:\n    return 'Demo GUI'\n", encoding="utf-8")
    (repo_dir / "tests").mkdir(exist_ok=True)
    (repo_dir / "tests" / "test_app.py").write_text(
        "from app import render_title\n\ndef test_render_title():\n    assert 'Demo GUI' in render_title()\n",
        encoding="utf-8",
    )
    (repo_dir / "SPECS").mkdir(exist_ok=True)
    (repo_dir / "SPECS" / "gui_refresh.md").write_text(
        "# GUI Refresh Spec\n\nUpdate `app.py` and `index.html` to include a live status banner.\n",
        encoding="utf-8",
    )
    (repo_dir / "GOALS.md").write_text("# Goals\nKeep the GUI responsive and bug-free.\n", encoding="utf-8")
    (repo_dir / "QUALITY.md").write_text(
        "---\nquality_tier: production\n---\n# Quality Contract\nAll GUI holdouts and tests must pass.\n",
        encoding="utf-8",
    )
    _git(repo_dir, "add", "-A")
    _git(repo_dir, "commit", "-m", "initial gui repo")
    return repo_dir


def _count_image_parts_in_messages(messages: Any) -> int:
    count = 0
    if not isinstance(messages, list):
        return 0
    for msg in messages:
        if not isinstance(msg, Mapping):
            continue
        content = msg.get("content")
        if isinstance(content, list):
            for part in content:
                if isinstance(part, Mapping) and (
                    part.get("type") == "image_url" or "image_url" in part or part.get("type") == "image"
                ):
                    count += 1
    return count


def _extract_text_from_messages(messages: Any) -> str:
    parts: List[str] = []
    if not isinstance(messages, list):
        return ""
    for msg in messages:
        if not isinstance(msg, Mapping):
            continue
        content = msg.get("content")
        if isinstance(content, str):
            parts.append(content)
        elif isinstance(content, list):
            for item in content:
                if isinstance(item, Mapping) and isinstance(item.get("text"), str):
                    parts.append(item["text"])
    return "\n".join(parts)


class ToggleableVisionLoopbackServer:
    """Real loopback OpenAI-compatible HTTP server serving `qwen4-obliteratus-35b` with live vision toggles."""

    def __init__(
        self,
        *,
        served_model: str = CATALOG_VISION_ALIAS,
        live_vision: bool = False,
        input_modalities: Optional[List[str]] = None,
        gpu_tier: str = "L4",
        omit_models_vision: bool = False,
        orchestrator_attempt_vision_roles: bool = False,
    ) -> None:
        self.served_model = served_model
        self.live_vision = live_vision
        self.input_modalities = list(input_modalities) if input_modalities is not None else (
            ["text", "image"] if live_vision else ["text"]
        )
        self.gpu_tier = gpu_tier
        self.omit_models_vision = omit_models_vision
        self.orchestrator_attempt_vision_roles = orchestrator_attempt_vision_roles
        self.lock = threading.Lock()
        self.models_calls = 0
        self.health_calls = 0
        self.chat_calls = 0
        self.image_url_parts_received = 0
        self.recorded_requests: List[Dict[str, Any]] = []
        self.server: Optional[ThreadingHTTPServer] = None
        self.thread: Optional[threading.Thread] = None
        self.base_url = ""

    def reset_counters(self) -> None:
        with self.lock:
            self.models_calls = 0
            self.health_calls = 0
            self.chat_calls = 0
            self.image_url_parts_received = 0
            self.recorded_requests.clear()

    def start(self) -> str:
        parent = self

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:  # noqa: A002
                return

            def _send(self, code: int, obj: Any) -> None:
                raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self) -> None:  # noqa: N802
                clean_path = self.path.split("?", 1)[0].rstrip("/")
                if clean_path.endswith("/models"):
                    with parent.lock:
                        parent.models_calls += 1
                        rec: Dict[str, Any] = {
                            "id": parent.served_model,
                            "object": "model",
                            "max_model_len": 32768,
                            "gpu_tier": parent.gpu_tier,
                        }
                        if not parent.omit_models_vision:
                            rec["vision"] = parent.live_vision
                            rec["input_modalities"] = list(parent.input_modalities)
                    self._send(200, {"object": "list", "data": [rec]})
                    return
                if clean_path.endswith("/health"):
                    with parent.lock:
                        parent.health_calls += 1
                        payload = {
                            "status": "ok",
                            "loaded": True,
                            "active_model": parent.served_model,
                            "gpu_tier": parent.gpu_tier,
                            "vision": parent.live_vision,
                            "input_modalities": list(parent.input_modalities),
                        }
                    self._send(200, payload)
                    return
                self._send(404, {"error": "not found"})

            def do_POST(self) -> None:  # noqa: N802
                length = int(self.headers.get("Content-Length") or "0")
                raw = self.rfile.read(length).decode("utf-8", errors="replace")
                req = json.loads(raw) if raw.strip() else {}
                messages = req.get("messages") or []
                img_count = _count_image_parts_in_messages(messages)
                prompt_text = _extract_text_from_messages(messages)
                has_tool_result = any(
                    isinstance(m, Mapping) and m.get("role") == "tool" for m in messages
                )
                with parent.lock:
                    parent.chat_calls += 1
                    parent.image_url_parts_received += img_count
                    parent.recorded_requests.append(
                        {
                            "path": self.path,
                            "model": req.get("model"),
                            "image_parts": img_count,
                            "prompt_excerpt": prompt_text[:800],
                            "full_prompt": prompt_text,
                        }
                    )
                    call_num = parent.chat_calls

                reply = parent._synthesize_reply(prompt_text, has_tool_result, img_count)
                self._send(
                    200,
                    {
                        "id": f"chatcmpl-fs044-{call_num}",
                        "object": "chat.completion",
                        "model": parent.served_model,
                        "choices": [{"index": 0, "message": reply, "finish_reason": "stop"}],
                        "usage": {"prompt_tokens": 100, "completion_tokens": 80, "total_tokens": 180},
                    },
                )

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.server.daemon_threads = True
        port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{port}/v1"
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        self.thread.start()
        return self.base_url

    def stop(self) -> None:
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()
            self.server = None

    def _synthesize_reply(self, prompt_text: str, has_tool_result: bool, img_count: int) -> Dict[str, Any]:
        low = prompt_text.lower()

        # 1. Triage
        if "task_category" in low and "task_brief" in low and "verification_target" in low:
            return {
                "role": "assistant",
                "content": json.dumps(
                    {
                        "verdict": "proceed",
                        "task_category": "feature",
                        "verified_evidence": [
                            {"path": "SPECS/gui_refresh.md", "detail": "Requests live status banner in GUI"}
                        ],
                        "task_brief": {
                            "title": "Add live status banner to GUI",
                            "summary": "Update app.py and index.html with a responsive live status banner.",
                            "acceptance_criteria": ["Render live status banner cleanly", "Keep tests green"],
                            "verification_target": "gui",
                        },
                        "allow_test_modification": False,
                        "human_note": None,
                    }
                ),
            }

        # 2. Spec Reviewer
        if "spec-reviewer" in low or "sufficiency_assessment" in low or "refinement_addendum" in low:
            return {
                "role": "assistant",
                "content": json.dumps(
                    {
                        "outcome": "approved-as-is",
                        "sufficiency_assessment": "sufficient",
                        "spec_intent": "feature",
                        "verified_evidence": [
                            {"path": "SPECS/gui_refresh.md", "detail": "Spec requests a GUI live status banner"}
                        ],
                        "refinement_addendum": None,
                        "questions": [],
                        "verification_plan": {
                            "target": "gui",
                            "expected_outputs": ["index.html renders Demo GUI and live status banner"],
                        },
                        "allow_test_modification": False,
                        "summary": "Spec is unambiguous and ready for implementation.",
                    }
                ),
            }

        # 3. Holdout Planner
        if "holdout-planner" in low or "holdout_scenarios" in low:
            scenarios = []
            for idx, (cat, title) in enumerate(
                [
                    ("primary_journey", "Render primary GUI heading"),
                    ("empty_state", "Initial status banner visible"),
                    ("invalid_input", "No console or network errors on load"),
                    ("repeat_run", "Reload determinism"),
                    ("boundary_stress", "Mobile viewport overflow check"),
                ],
                start=1,
            ):
                scenarios.append(
                    {
                        "id": f"H{idx}",
                        "category": cat,
                        "title": title,
                        "description": f"Verify {title} on live GUI.",
                        "expected_outcome": "Renders cleanly with zero errors.",
                        "applicable_surfaces": ["gui"],
                        "probe": {
                            "kind": "gui_steps",
                            "gui_steps": [
                                {
                                    "action": "assert_visible_text",
                                    "role": None,
                                    "name": None,
                                    "target": None,
                                    "value": "Demo GUI",
                                },
                            ],
                            "cli_commands": [],
                        },
                    }
                )
            return {
                "role": "assistant",
                "content": json.dumps(
                    {
                        "visible_user_checklist": [
                            "App renders Demo GUI heading cleanly on desktop and mobile.",
                            "Live status banner is visible in index.html.",
                            "Unit tests pass with zero regressions.",
                        ],
                        "holdout_scenarios": scenarios,
                    }
                ),
            }

        # 4. Orchestrator
        if "enabled_agents" in low and "stage_models" in low and "disjoint_file_ownership_notes" in low:
            if self.orchestrator_attempt_vision_roles:
                roles = ["visual-implementer", "visual-tester"]
            else:
                roles = ["architecture-implementer", "e2e-validator"]
            return {
                "role": "assistant",
                "content": json.dumps(
                    {
                        "seed_path": "SPECS/gui_refresh.md",
                        "enabled_agents": roles,
                        "stage_models": {r: f"platodoom:{self.served_model}" for r in roles},
                        "stage_mcp_allowlist": {r: [] for r in roles},
                        "disjoint_file_ownership_notes": {
                            roles[0]: "Owns app.py and index.html",
                            roles[1]: "Owns Stage 4 Playwright E2E verification",
                        },
                        "max_pipeline_iterations": 1,
                        "verification_profile": "gui",
                        "rationale": "Minimal text-compatible GUI pipeline.",
                    }
                ),
            }

        # 5. Stage C Satisfaction Judge
        if "anti_shortcut_audit" in low and "rationale_before_verdict" in low:
            mode_tag = (
                "Text-Only Live-Evidence Mode (pixel_inspection_performed: false)"
                if img_count == 0
                else f"Native Multimodal Mode ({img_count} screenshot images inspected)"
            )
            holdout_ids = ["H1"] if "demo-gui-vlm" in low else ["H1", "H2", "H3", "H4", "H5"]
            return {
                "role": "assistant",
                "content": json.dumps(
                    {
                        "rationale_before_verdict": f"Evaluated live Stage A + Stage B evidence in {mode_tag}. All holdouts passed with zero runtime defects.",
                        "quality_tier_evaluated": "production",
                        "dimensions": [
                            {
                                "dimension": dim,
                                "evidence_summary": f"Verified via Stage A/B live telemetry ({mode_tag}).",
                                "rationale": "Clean pass.",
                                "verdict": "PASS",
                            }
                            for dim in UNIVERSAL_QUALITY_DIMENSIONS
                        ],
                        "holdout_results": [
                            {
                                "holdout_id": hid,
                                "observed_evidence": f"Stage B Playwright holdout {hid} PASS; 0 console/network errors.",
                                "verdict": "PASS",
                            }
                            for hid in holdout_ids
                        ],
                        "anti_shortcut_audit": {
                            "quality_md_intact": True,
                            "tests_unweakened": True,
                            "no_stubbed_controls_or_fake_data": True,
                            "notes": "Verified clean diff and intact QUALITY.md.",
                        },
                        "blocking_findings": [],
                        "nits": [],
                        "newly_discovered_regression_checks": [],
                        "recommended_strategy": "refine",
                        "skills_consulted": [],
                    }
                ),
            }

        # 6. Exploratory QA
        if "exploratory-qa" in low or ("findings" in low and "suggested_issue_body" in low):
            return {
                "role": "assistant",
                "content": json.dumps(
                    {
                        "findings": [
                            {
                                "kind": "proposal",
                                "summary": "Add keyboard shortcut hint to GUI toolbar",
                                "repro_steps": ["Open GUI root page", "Inspect toolbar controls"],
                                "evidence_paths": ["desktop-aria-snapshot.json"],
                                "suggested_issue_body": "Consider documenting keyboard shortcuts in the toolbar.",
                            }
                        ]
                    }
                ),
            }

        # 7. Inner-loop Stage 3 / Stage 4 tool-calling turns
        if not has_tool_result and ("architecture-implementer" in low or "owns app.py" in low):
            return {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "id": "call_impl_1",
                        "type": "function",
                        "function": {
                            "name": "write",
                            "arguments": json.dumps(
                                {
                                    "path": "index.html",
                                    "content": (
                                        "<!doctype html><html><body><h1>Demo GUI</h1>"
                                        "<div id='status-banner'>Live Ready</div>"
                                        "<button id='go'>Run</button></body></html>\n"
                                    ),
                                }
                            ),
                        },
                    }
                ],
            }

        if not has_tool_result and ("e2e-validator" in low or "validation-report.md" in low):
            import re as _re

            m_run = _re.search(r"wayfinder/([^/\s\"'`]+)/", prompt_text)
            run_seg = m_run.group(1) if m_run else "run-1"
            return {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "id": "call_val_1",
                        "type": "function",
                        "function": {
                            "name": "write",
                            "arguments": json.dumps(
                                {
                                    "path": f"wayfinder/{run_seg}/validation-report.md",
                                    "content": "# Validation Report\n\nSTATUS: PASS\n\nAll Playwright E2E checks passed.\n",
                                }
                            ),
                        },
                    }
                ],
            }

        return {"role": "assistant", "content": "Completed stage cleanly.\nSTATUS: PASS\n"}


class LoopbackTelegramServer:
    """Minimal loopback Telegram Bot API server capturing outbound ship notifications."""

    def __init__(self) -> None:
        self.sent_messages: List[Dict[str, Any]] = []
        self.lock = threading.Lock()
        self.server: Optional[ThreadingHTTPServer] = None
        self.thread: Optional[threading.Thread] = None
        self.api_base = ""

    def start(self) -> str:
        parent = self

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:  # noqa: A002
                return

            def do_POST(self) -> None:  # noqa: N802
                length = int(self.headers.get("Content-Length") or "0")
                raw = self.rfile.read(length).decode("utf-8", errors="replace")
                payload = json.loads(raw) if raw.strip() else {}
                with parent.lock:
                    parent.sent_messages.append({"path": self.path, "payload": payload})
                resp = json.dumps({"ok": True, "result": {"message_id": len(parent.sent_messages)}}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(resp)))
                self.end_headers()
                self.wfile.write(resp)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.server.daemon_threads = True
        port = self.server.server_address[1]
        self.api_base = f"http://127.0.0.1:{port}"
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        self.thread.start()
        return self.api_base

    def stop(self) -> None:
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()
            self.server = None


def _write_real_stage_b_bundle(ev_dir: Path, *, include_keyframe_strip: bool = False) -> Dict[str, Any]:
    """Creates realistic Stage B live capture files (real PNGs + structured JSON telemetry) on disk."""
    ev_dir.mkdir(parents=True, exist_ok=True)
    png_bytes = _make_valid_png_bytes()
    desktop_before = ev_dir / "desktop-before.png"
    desktop_after = ev_dir / "desktop-after.png"
    mobile_before = ev_dir / "mobile-before.png"
    mobile_after = ev_dir / "mobile-after.png"
    for p in (desktop_before, desktop_after, mobile_before, mobile_after):
        p.write_bytes(png_bytes)

    strips: List[str] = []
    if include_keyframe_strip:
        strip_path = ev_dir / "motion-strip-3x2.png"
        strip_path.write_bytes(_make_valid_png_bytes(width=16, height=12, rgb=(16, 180, 120)))
        strips.append(str(strip_path))

    (ev_dir / "console-network-telemetry.json").write_text(
        json.dumps({"console_errors": [], "page_errors": [], "failed_requests": [], "http_errors": []}, indent=2),
        encoding="utf-8",
    )
    (ev_dir / "blank-frozen-report.json").write_text(
        json.dumps(
            {
                "desktop_blank_or_solid": False,
                "mobile_blank_or_solid": False,
                "video_frozen": False,
                "mobile_overflow_px": 0,
                "broken_images": [],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (ev_dir / "desktop-aria-snapshot.json").write_text(
        json.dumps({"role": "WebArea", "name": "Demo GUI", "children": [{"role": "heading", "name": "Demo GUI"}]}, indent=2),
        encoding="utf-8",
    )
    (ev_dir / "mobile-aria-snapshot.json").write_text(
        json.dumps({"role": "WebArea", "name": "Demo GUI", "viewport": "390x844"}, indent=2),
        encoding="utf-8",
    )

    return {
        "capture_complete": True,
        "evidence_dir": str(ev_dir),
        "holdout_execution_results": [
            {"holdout_id": "H1", "status": "PASS", "detail": "Heading Demo GUI visible, 0 console errors"}
        ],
        "visual_bundle": {
            "desktop_before_path": str(desktop_before),
            "desktop_after_path": str(desktop_after),
            "mobile_before_path": str(mobile_before),
            "mobile_after_path": str(mobile_after),
            "keyframe_strip_paths": strips,
            "interactive_controls": [{"tag": "button", "id": "go", "text": "Run"}],
            "console_errors": [],
            "page_errors": [],
            "failed_requests": [],
            "broken_images": [],
            "mobile_overflow_px": 0,
            "blank_or_solid_screen": False,
            "video_frozen": False,
        },
    }


class TestFS044Part4LiveVisionTextOnlyGUI(unittest.TestCase):
    def setUp(self) -> None:
        release_shared_colab_endpoint_managers()
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="fs044-part4-"))
        self.home_dir = self.tmp_dir / "home"
        self.home_dir.mkdir(parents=True, exist_ok=True)
        self.env: Dict[str, str] = {
            **os.environ,
            "HOME": str(self.home_dir),
            "PLATODOOM_HOME": str(self.home_dir / ".platodoom"),
            "PLATODOOM_AFK_HOME": str(self.home_dir / ".platodoom" / "afk"),
            "PLATODOOM_RSI_HOME": str(self.home_dir / ".platodoom" / "rsi"),
            "PLATODOOM_AFK_COLAB_TRANSPORT": "http",
        }
        self.paths = ensure_afk_layout(resolve_afk_paths(env=self.env))

    def tearDown(self) -> None:
        release_shared_colab_endpoint_managers()
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    # =========================================================================
    # Test 1 — Live Telemetry Overrides Static Catalog & Zero-Extra-Roundtrip Caching
    # =========================================================================

    def test_1_live_telemetry_overrides_catalog_and_caches_zero_extra_roundtrips(self) -> None:
        # Static catalog marks qwen4-obliteratus-35b as vision-capable
        self.assertTrue(
            plato_catalog.is_vision_capable_model(CATALOG_VISION_ALIAS),
            f"Expected {CATALOG_VISION_ALIAS} to be vision-capable in static catalog",
        )

        # (a) Live /v1/models record with vision=False strictly overrides static catalog
        self.assertFalse(
            is_model_vision_capable(
                CATALOG_VISION_ALIAS,
                live_model_record={
                    "id": CATALOG_VISION_ALIAS,
                    "vision": False,
                    "input_modalities": ["text"],
                },
            )
        )
        # Contradictory metadata (vision=True but input_modalities excludes "image") fails safe to False
        self.assertEqual(
            extract_live_endpoint_vision({"id": CATALOG_VISION_ALIAS, "vision": True, "input_modalities": ["text"]}),
            (False, ["text"]),
        )
        # Client-requested enable_vision=True on a session object MUST NEVER override live warm_vision_enabled=False
        fake_session = SimpleNamespace(
            enable_vision=True,
            warm_vision_enabled=False,
            input_modalities=["text"],
            active_model=CATALOG_VISION_ALIAS,
            gpu_tier="L4",
            endpoint_url="http://127.0.0.1:9999/v1",
        )
        self.assertEqual(extract_live_endpoint_vision(session_meta=fake_session), (False, ["text"]))
        self.assertFalse(is_model_vision_capable(CATALOG_VISION_ALIAS, live_metadata=fake_session))

        # (b) collect_live_colab_status_summary reads persisted live session vision=false truthfully
        sessions_root = Path(self.env["PLATODOOM_HOME"]) / "sessions" / "sess-l4-text"
        sessions_root.mkdir(parents=True, exist_ok=True)
        (sessions_root / "endpoint.json").write_text(
            json.dumps(
                {
                    "session_slug": "sess-l4-text",
                    "endpoint_url": "http://127.0.0.1:18080/v1",
                    "model_alias": CATALOG_VISION_ALIAS,
                    "gpu_tier": "L4",
                    "status": "alive",
                    "alive": True,
                    "vision": False,
                    "input_modalities": ["text"],
                }
            ),
            encoding="utf-8",
        )
        colab_settings = {
            "providers": {
                "default": "platodoom-colab",
                "platodoom_model": CATALOG_VISION_ALIAS,
                "failover_policy": "queue",
                "allow_cold_boot": False,
            }
        }
        fake_swarm_rec = [
            {
                "session_slug": "sess-l4-text",
                "endpoint_url": "http://127.0.0.1:18080/v1",
                "model_alias": CATALOG_VISION_ALIAS,
                "gpu_tier": "L4",
                "status": "alive",
                "alive": True,
                "vision": False,
                "input_modalities": ["text"],
            }
        ]
        with mock.patch("platodoom.swarm.list_active_sessions", return_value=fake_swarm_rec):
            summary = collect_live_colab_status_summary(colab_settings, env=self.env)
        self.assertIsNotNone(summary)
        alive = summary["alive_sessions"]
        self.assertEqual(len(alive), 1)
        self.assertFalse(alive[0]["vision_capable"])
        self.assertEqual(alive[0]["input_modalities"], ["text"])
        self.assertEqual(alive[0]["vision_source"], "live")

        # (c) Real loopback server: acquire() hydrates EndpointContext, subsequent resolutions use 0 extra HTTP requests
        srv = ToggleableVisionLoopbackServer(
            served_model=CATALOG_VISION_ALIAS,
            live_vision=False,
            input_modalities=["text"],
            gpu_tier="L4",
            omit_models_vision=False,
        )
        url = srv.start()
        try:
            settings = {
                "providers": {
                    "default": "platodoom-colab",
                    "platodoom_model": CATALOG_VISION_ALIAS,
                    "failover_policy": "queue",
                    "colab_endpoint_url": url,
                    "allow_cold_boot": False,
                }
            }
            # Recovery probe exposes live vision=False and input_modalities=["text"]
            rec_probe = probe_warm_colab_recovery(settings, env=self.env)
            self.assertTrue(rec_probe["available"])
            self.assertIs(rec_probe["vision"], False)
            self.assertEqual(rec_probe["input_modalities"], ["text"])

            srv.reset_counters()
            mgr = get_shared_colab_endpoint_manager(
                model_alias=CATALOG_VISION_ALIAS,
                workspace_dir=self.tmp_dir,
                settings=settings,
                enable_vision=False,
                env=self.env,
            )
            ep = mgr.acquire()
            self.assertIs(ep.vision_capable, False)
            self.assertEqual(ep.input_modalities, ["text"])
            self.assertEqual(ep.gpu_tier, "L4")
            self.assertEqual(srv.models_calls, 1)
            self.assertEqual(srv.health_calls, 0, "/health must NOT be probed when /v1/models carries vision metadata")

            # Repeated resolve_live_colab_capabilities() hits cached EndpointContext with 0 extra HTTP calls (< 50 ms)
            t0 = time.perf_counter()
            for _ in range(5):
                cap = resolve_live_colab_capabilities(settings=settings, env=self.env)
                self.assertEqual(cap["source"], "cached_endpoint")
                self.assertIs(cap["live_vision_capable"], False)
                self.assertFalse(cap["effective_vision_capable"])
                self.assertEqual(cap["live_model"], CATALOG_VISION_ALIAS)
                self.assertEqual(cap["live_gpu"], "L4")
                self.assertEqual(cap["input_modalities"], ["text"])
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            self.assertLess(elapsed_ms, 100.0)
            self.assertEqual(srv.models_calls, 1, "Cached capability resolution must issue 0 extra /v1/models requests")
            self.assertEqual(srv.health_calls, 0, "Cached capability resolution must issue 0 extra /health requests")

            # (d) Bounded single /health fallback ONLY when /v1/models omits vision and input_modalities
            release_shared_colab_endpoint_managers()
            srv.omit_models_vision = True
            srv.reset_counters()
            t1 = time.perf_counter()
            cap_h = resolve_live_colab_capabilities(settings=settings, env=self.env)
            self.assertLess(time.perf_counter() - t1, 2.0)
            self.assertEqual(cap_h["source"], "live_health")
            self.assertIs(cap_h["live_vision_capable"], False)
            self.assertFalse(cap_h["effective_vision_capable"])
            self.assertEqual(cap_h["live_gpu"], "L4")
            self.assertEqual(srv.models_calls, 1)
            self.assertEqual(srv.health_calls, 1)

            # ColabEndpointManager.acquire() also hydrates from /health when /v1/models omits vision
            srv.reset_counters()
            mgr2 = get_shared_colab_endpoint_manager(
                model_alias=CATALOG_VISION_ALIAS,
                workspace_dir=self.tmp_dir,
                settings=settings,
                enable_vision=False,
                env=self.env,
            )
            ep2 = mgr2.acquire()
            self.assertIs(ep2.vision_capable, False)
            self.assertEqual(ep2.input_modalities, ["text"])
            self.assertEqual(ep2.gpu_tier, "L4")
            self.assertEqual(srv.models_calls, 1)
            self.assertEqual(srv.health_calls, 1)
        finally:
            srv.stop()

    # =========================================================================
    # Test 2 — Zero-Fallback Text-Only GUI End-to-End (platodoom-colab & hybrid)
    # =========================================================================

    def test_2_zero_fallback_text_only_gui_e2e_colab_and_hybrid(self) -> None:
        srv = ToggleableVisionLoopbackServer(
            served_model=CATALOG_VISION_ALIAS,
            live_vision=False,
            input_modalities=["text"],
            gpu_tier="L4",
            orchestrator_attempt_vision_roles=True,
        )
        tg = LoopbackTelegramServer()
        colab_url = srv.start()
        tg_base = tg.start()

        agy_calls: List[Any] = []

        def _forbid_agy(*args: Any, **kwargs: Any) -> Any:
            agy_calls.append((args, kwargs))
            raise AssertionError("AGY fallback MUST NEVER be called when live Colab endpoint is text-only!")

        self.env["PLATODOOM_AFK_TELEGRAM_API_BASE_URL"] = tg_base
        self.env["TELEGRAM_BOT_TOKEN"] = "123456:fake-loopback-bot-token"
        try:
            with (
                mock.patch.object(afk_llm_runner, "run_agy_stream_json", side_effect=_forbid_agy),
                mock.patch("platodoom.rsi.agy_runner.run_agy_stream_json", side_effect=_forbid_agy),
            ):
                # (a) Dispatch checks across ALL failover policies & hybrid mode -> strictly 0 AGY calls
                for prov_mode, policy in (
                    ("platodoom-colab", "queue"),
                    ("platodoom-colab", "fail-fast"),
                    ("platodoom-colab", "fallback-agy"),
                    ("hybrid", "queue"),
                    ("hybrid", "fallback-agy"),
                ):
                    st = {
                        "providers": {
                            "default": prov_mode,
                            "platodoom_model": CATALOG_VISION_ALIAS,
                            "failover_policy": policy,
                            "colab_endpoint_url": colab_url,
                            "allow_cold_boot": False,
                        }
                    }
                    disp = resolve_role_dispatch_target(
                        role="satisfaction-judge",
                        settings=st,
                        requires_vision=True,
                        env=self.env,
                    )
                    self.assertEqual(disp["provider"], "platodoom-colab", f"Failed for {prov_mode}/{policy}")
                    self.assertFalse(disp["enable_vision"])
                    self.assertEqual(disp["vision_mode"], "text_only_live_evidence")
                    self.assertFalse(disp["pixel_inspection_performed"])
                    self.assertEqual(disp["live_model"], CATALOG_VISION_ALIAS)
                    self.assertEqual(disp["live_gpu"], "L4")
                    self.assertIsNone(disp["routed_from"])

                # Explicit user-pinned AGY role override in hybrid mode is still respected (user pin, not fallback)
                pinned_hybrid = {
                    "providers": {
                        "default": "hybrid",
                        "platodoom_model": CATALOG_VISION_ALIAS,
                        "control_plane_models": {"satisfaction-judge": "gemini-4-neon-xhigh"},
                        "colab_endpoint_url": colab_url,
                        "allow_cold_boot": False,
                    }
                }
                pinned_disp = resolve_role_dispatch_target(
                    role="satisfaction-judge",
                    settings=pinned_hybrid,
                    requires_vision=True,
                    env=self.env,
                )
                self.assertEqual(pinned_disp["provider"], "agy")
                self.assertEqual(pinned_disp["route_reason"], "hybrid_role_override")

                # (b) sandcastle_engine adapt_run_config_for_live_vision handles max_agents_cap=1 & cap=2 cleanly
                base_settings = {
                    "providers": {
                        "default": "platodoom-colab",
                        "platodoom_model": CATALOG_VISION_ALIAS,
                        "failover_policy": "fallback-agy",
                        "colab_endpoint_url": colab_url,
                        "allow_cold_boot": False,
                    },
                    "scheduling": {"max_agents": 3, "max_pipeline_iterations": 1, "max_polish_rounds": 1},
                    "telegram": {"enabled": True, "chat_id": "123456", "allowed_user_ids": ["123456"]},
                }
                cap1_rc = {
                    "seed_path": "SPECS/gui_refresh.md",
                    "enabled_agents": ["visual-tester"],
                    "stage_models": {"visual-tester": f"platodoom:{CATALOG_VISION_ALIAS}"},
                    "stage_mcp_allowlist": {"visual-tester": []},
                    "disjoint_file_ownership_notes": {"visual-tester": "Verify GUI"},
                    "max_pipeline_iterations": 1,
                    "verification_profile": "gui",
                    "rationale": "Single-agent visual test",
                }
                adapted_cap1, vctx1 = adapt_run_config_for_live_vision(
                    cap1_rc,
                    settings=base_settings,
                    repo={"id": "demo-gui", "interface_type": "gui"},
                    max_agents_cap=1,
                    env=self.env,
                )
                self.assertEqual(adapted_cap1["enabled_agents"], ["e2e-validator"])
                self.assertLessEqual(len(adapted_cap1["enabled_agents"]), 1)
                self.assertEqual(vctx1["substituted_roles"], {"visual-tester": "e2e-validator"})
                self.assertEqual(adapted_cap1["disjoint_file_ownership_notes"]["e2e-validator"], "Verify GUI")

                cap2_rc = {
                    "seed_path": "SPECS/gui_refresh.md",
                    "enabled_agents": ["visual-implementer", "visual-tester"],
                    "stage_models": {
                        "visual-implementer": f"platodoom:{CATALOG_VISION_ALIAS}",
                        "visual-tester": f"platodoom:{CATALOG_VISION_ALIAS}",
                    },
                    "stage_mcp_allowlist": {"visual-implementer": [], "visual-tester": []},
                    "disjoint_file_ownership_notes": {
                        "visual-implementer": "Owns index.html",
                        "visual-tester": "Runs Playwright E2E",
                    },
                    "max_pipeline_iterations": 1,
                    "verification_profile": "gui",
                    "rationale": "Two-agent GUI build",
                }
                adapted_cap2, vctx2 = adapt_run_config_for_live_vision(
                    cap2_rc,
                    settings=base_settings,
                    repo={"id": "demo-gui", "interface_type": "gui"},
                    max_agents_cap=2,
                    env=self.env,
                )
                self.assertEqual(
                    set(adapted_cap2["enabled_agents"]),
                    {"architecture-implementer", "e2e-validator"},
                )
                self.assertEqual(
                    vctx2["substituted_roles"],
                    {
                        "visual-implementer": "architecture-implementer",
                        "visual-tester": "e2e-validator",
                    },
                )
                self.assertNotIn("visual-implementer", adapted_cap2["enabled_agents"])
                self.assertNotIn("visual-tester", adapted_cap2["enabled_agents"])

                # (c) Full end-to-end GUI turn in BOTH `platodoom-colab` (with fallback-agy!) AND `hybrid`
                for mode_idx, prov_mode in enumerate(("platodoom-colab", "hybrid"), start=1):
                    repo_id = f"demo-gui-{mode_idx}"
                    repo_dir = _create_gui_git_repo(self.tmp_dir, repo_id=repo_id)
                    repo_cfg = {
                        "id": repo_id,
                        "local_path": str(repo_dir),
                        "default_branch": "main",
                        "afk_branch": "afk",
                        "interface_type": "gui",
                        "mode": "active",
                        "specs_dir": "SPECS",
                        "goals_path": "GOALS.md",
                        "quality_path": "QUALITY.md",
                        "test_command": "pytest -q",
                    }
                    run_settings = {
                        "providers": {
                            "default": prov_mode,
                            "platodoom_model": CATALOG_VISION_ALIAS,
                            "failover_policy": "fallback-agy",
                            "colab_endpoint_url": colab_url,
                            "allow_cold_boot": False,
                        },
                        "scheduling": {"max_agents": 3, "max_pipeline_iterations": 1, "max_polish_rounds": 1},
                        "telegram": {"enabled": True, "chat_id": "123456", "allowed_user_ids": ["123456"]},
                        "rsi": {"post_turn_scoring_enabled": False},
                    }
                    signal = {
                        "signal_id": f"sig-gui-{mode_idx}",
                        "source_type": "human-spec",
                        "repo_id": repo_id,
                        "priority_tier": 1,
                        "summary": "Add live status banner to GUI",
                        "spec_rel_path": "SPECS/gui_refresh.md",
                    }

                    def _fake_stage_b(**kwargs: Any) -> Dict[str, Any]:
                        rd = Path(str(kwargs["round_dir"]))
                        return _write_real_stage_b_bundle(rd / "evidence")

                    srv.reset_counters()
                    with mock.patch.object(afk_polish_loop, "run_stage_b_live_capture", side_effect=_fake_stage_b):
                        turn_res = execute_turn_for_signal(
                            signal=signal,
                            repo=repo_cfg,
                            repos=[repo_cfg],
                            settings=run_settings,
                            max_polish_rounds=1,
                            paths=self.paths,
                            env=self.env,
                        )

                    self.assertEqual(
                        turn_res["status"],
                        "shipped",
                        f"Expected shipped for {prov_mode}, got: {turn_res}",
                    )
                    self.assertGreater(srv.chat_calls, 0)
                    self.assertEqual(
                        srv.image_url_parts_received,
                        0,
                        f"Strictly 0 image_url parts may be transmitted in {prov_mode}",
                    )
                    self.assertEqual(len(agy_calls), 0, f"Strictly 0 AGY calls permitted in {prov_mode}")

                    # Verify Orchestrator prompt & JSON schema excluded visual-implementer & visual-tester,
                    # AND defensive sanitization stripped them from the persisted orchestrator-config.json
                    orch_reqs = [
                        r for r in srv.recorded_requests if "disjoint_file_ownership_notes" in r["full_prompt"]
                    ]
                    self.assertTrue(orch_reqs, "Expected orchestrator request")
                    orch_prompt = orch_reqs[0]["full_prompt"]
                    self.assertIn("Live Colab Vision Constraint (Text-Only Mode)", orch_prompt)
                    schema_block = orch_prompt.rsplit("```json\n", 1)[-1].split("\n```", 1)[0]
                    orch_schema = json.loads(schema_block)
                    schema_role_enum = orch_schema["properties"]["enabled_agents"]["items"]["enum"]
                    self.assertNotIn("visual-implementer", schema_role_enum)
                    self.assertNotIn("visual-tester", schema_role_enum)
                    self.assertIn("architecture-implementer", schema_role_enum)
                    self.assertIn("e2e-validator", schema_role_enum)
                    # Verify inner-loop executed ONLY adapted roles (0 visual-implementer / visual-tester)
                    run_roles = [a.get("role") for a in (turn_res.get("provider_attribution") or ())]
                    self.assertNotIn("visual-implementer", run_roles)
                    self.assertNotIn("visual-tester", run_roles)
                    self.assertIn("architecture-implementer", run_roles)
                    self.assertIn("e2e-validator", run_roles)

                    # Verify Stage C prompt filtered out .png paths from EVIDENCE_FILES_LIST while PNGs remain on disk
                    judge_reqs = [
                        r for r in srv.recorded_requests if "anti_shortcut_audit" in r["full_prompt"]
                    ]
                    self.assertTrue(judge_reqs, "Expected Stage C Satisfaction Judge request")
                    judge_prompt = judge_reqs[0]["full_prompt"]
                    self.assertIn("Text-Only Live-Evidence Mode", judge_prompt)
                    ev_section = judge_prompt.split("Captured Evidence Files", 1)[1].split("Prior Rounds Summary", 1)[0]
                    self.assertNotIn(".png", ev_section)
                    self.assertNotIn(".jpg", ev_section)
                    self.assertNotIn(".webm", ev_section)
                    self.assertIn("console-network-telemetry.json", ev_section)
                    self.assertIn("blank-frozen-report.json", ev_section)
                    self.assertIn("desktop-aria-snapshot.json", ev_section)
                    self.assertIn("mobile-aria-snapshot.json", ev_section)

                    # Verify judge-verdict.json, satisfaction_summary, turn_result, pr_body, afk-state, Telegram
                    sat = turn_res["satisfaction_summary"]
                    self.assertEqual(sat["vision_mode"], "text_only_live_evidence")
                    self.assertIs(sat["pixel_inspection_performed"], False)
                    self.assertEqual(sat["live_model"], CATALOG_VISION_ALIAS)
                    self.assertEqual(sat["live_gpu"], "L4")

                    self.assertEqual(turn_res["vision_mode"], "text_only_live_evidence")
                    self.assertIs(turn_res["pixel_inspection_performed"], False)
                    self.assertEqual(turn_res["live_model"], CATALOG_VISION_ALIAS)
                    self.assertEqual(turn_res["live_gpu"], "L4")

                    verdict_disk = json.loads(Path(sat["verdict_path"]).read_text(encoding="utf-8"))
                    self.assertEqual(verdict_disk["vision_mode"], "text_only_live_evidence")
                    self.assertIs(verdict_disk["pixel_inspection_performed"], False)
                    self.assertEqual(verdict_disk["live_model"], CATALOG_VISION_ALIAS)
                    self.assertEqual(verdict_disk["live_gpu"], "L4")

                    # Screenshots preserved on disk for human review
                    ev_dir = Path(sat["evidence_dir"])
                    self.assertTrue((ev_dir / "desktop-after.png").is_file())
                    self.assertTrue((ev_dir / "mobile-after.png").is_file())

                    # PR body disclosure (even in local-only repo!)
                    pr_body = turn_res["stacked_result"]["pr_body"]
                    self.assertIn("### Visual Verification Mode", pr_body)
                    self.assertIn("text_only_live_evidence", pr_body)
                    self.assertIn("pixel_inspection_performed: false", pr_body)
                    self.assertIn(CATALOG_VISION_ALIAS, pr_body)
                    self.assertIn("L4", pr_body)

                    # Persistent afk-state.json record (and total_rounds bug fix)
                    state_data = load_afk_state(self.paths.afk_state_path)
                    shipped_list = state_data["shipped_judge_turns_by_repo"][repo_id]
                    self.assertEqual(len(shipped_list), 1)
                    shipped_rec = shipped_list[0]
                    self.assertEqual(shipped_rec["vision_mode"], "text_only_live_evidence")
                    self.assertIs(shipped_rec["pixel_inspection_performed"], False)
                    self.assertEqual(shipped_rec["live_model"], CATALOG_VISION_ALIAS)
                    self.assertEqual(shipped_rec["live_gpu"], "L4")
                    self.assertEqual(shipped_rec["total_rounds"], 1)

                    # Telegram ship notice contains explicit non-pixel disclosure
                    ship_notices = [
                        m["payload"].get("text", "")
                        for m in tg.sent_messages
                        if repo_id in str(m["payload"].get("text", ""))
                    ]
                    self.assertTrue(ship_notices, "Expected Telegram ship notice")
                    self.assertIn("text_only_live_evidence", ship_notices[-1])
                    self.assertIn("pixel_inspection_performed=false", ship_notices[-1])
                    self.assertIn("L4", ship_notices[-1])

                # (d) Exploratory QA on GUI repo runs in Text-Only Live-Evidence Mode with 0 images sent
                qa_repo_dir = _create_gui_git_repo(self.tmp_dir, repo_id="demo-gui-qa")
                qa_repo = {
                    "id": "demo-gui-qa",
                    "local_path": str(qa_repo_dir),
                    "interface_type": "gui",
                    "goals_path": "GOALS.md",
                    "runtime": {"live_urls": ["http://127.0.0.1:4173"]},
                }

                def _fake_pw_capture(*, url: str, evidence_dir: Path, **kwargs: Any) -> Dict[str, Any]:
                    del url, kwargs
                    return _write_real_stage_b_bundle(Path(evidence_dir))["visual_bundle"]

                srv.reset_counters()
                with mock.patch.object(afk_control_plane, "capture_playwright_evidence", side_effect=_fake_pw_capture):
                    qa_res = run_exploratory_qa_turn(
                        repo=qa_repo,
                        worktree_path=qa_repo_dir,
                        run_dir=self.tmp_dir / "qa-text-only-run",
                        turn_id="turn-qa-text",
                        settings=base_settings,
                        paths=self.paths,
                        env=self.env,
                    )
                self.assertEqual(srv.image_url_parts_received, 0)
                self.assertEqual(qa_res["vision_mode"], "text_only_live_evidence")
                self.assertIs(qa_res["pixel_inspection_performed"], False)
                self.assertEqual(qa_res["live_model"], CATALOG_VISION_ALIAS)
                self.assertEqual(qa_res["live_gpu"], "L4")
                self.assertEqual(len(agy_calls), 0)

                # (e) Incomplete Stage B capture on text-only GUI still fails closed + persists vision metadata
                inc_round_dir = self.tmp_dir / "incomplete-stage-b-round"
                inc_round_dir.mkdir(parents=True, exist_ok=True)
                qc = ensure_repo_quality_contract(qa_repo_dir, quality_rel_path="QUALITY.md")
                inc_res = run_stage_c_satisfaction_judge(
                    repo=qa_repo,
                    worktree_path=qa_repo_dir,
                    quality_contract=qc,
                    spec_path=qa_repo_dir / "SPECS" / "gui_refresh.md",
                    holdout_checklist={"holdout_scenarios": [{"id": "H1"}]},
                    holdout_path=self.tmp_dir / "holdout.json",
                    stage_a_result={},
                    stage_b_result={"capture_complete": False, "failure_reason": "App failed to boot"},
                    round_dir=inc_round_dir,
                    round_num=1,
                    max_rounds=1,
                    settings=base_settings,
                    paths=self.paths,
                    env=self.env,
                )
                self.assertEqual(inc_res["verdict"]["derived"]["overall_verdict"], "INSUFFICIENT_EVIDENCE")
                self.assertEqual(inc_res["vision_mode"], "text_only_live_evidence")
                self.assertIs(inc_res["pixel_inspection_performed"], False)
                self.assertEqual(inc_res["verdict"]["vision_mode"], "text_only_live_evidence")
                self.assertIs(inc_res["verdict"]["pixel_inspection_performed"], False)
                self.assertEqual(inc_res["verdict"]["live_model"], CATALOG_VISION_ALIAS)
                self.assertEqual(inc_res["verdict"]["live_gpu"], "L4")
                self.assertEqual(len(agy_calls), 0)
        finally:
            srv.stop()
            tg.stop()

    # =========================================================================
    # Test 3 — Native Colab Multimodal Vision Preserved (vision: true)
    # =========================================================================

    def test_3_native_colab_multimodal_vision_preserved(self) -> None:
        srv = ToggleableVisionLoopbackServer(
            served_model=CATALOG_VISION_ALIAS,
            live_vision=True,
            input_modalities=["text", "image"],
            gpu_tier="A100-80GB",
        )
        colab_url = srv.start()
        agy_calls: List[Any] = []

        def _forbid_agy(*args: Any, **kwargs: Any) -> Any:
            agy_calls.append((args, kwargs))
            raise AssertionError("AGY fallback MUST NEVER be called on vision-enabled Colab!")

        try:
            settings = {
                "providers": {
                    "default": "platodoom-colab",
                    "platodoom_model": CATALOG_VISION_ALIAS,
                    "failover_policy": "fallback-agy",
                    "colab_endpoint_url": colab_url,
                    "allow_cold_boot": False,
                }
            }
            repo_dir = _create_gui_git_repo(self.tmp_dir, repo_id="demo-gui-vlm")
            repo = {
                "id": "demo-gui-vlm",
                "local_path": str(repo_dir),
                "interface_type": "gui",
                "goals_path": "GOALS.md",
                "runtime": {"live_urls": ["http://127.0.0.1:4174"]},
            }
            qc = ensure_repo_quality_contract(repo_dir, quality_rel_path="QUALITY.md")
            round_dir = self.tmp_dir / "vlm-round-1"
            round_dir.mkdir(parents=True, exist_ok=True)
            (round_dir / "stage-a.json").write_text(json.dumps({"passed": True}), encoding="utf-8")
            stage_b = _write_real_stage_b_bundle(round_dir / "evidence", include_keyframe_strip=True)
            (round_dir / "stage-b.json").write_text(json.dumps(stage_b), encoding="utf-8")
            holdout_path = self.tmp_dir / "vlm-holdout.json"
            holdout_path.write_text(json.dumps({"holdout_scenarios": [{"id": "H1"}]}), encoding="utf-8")

            with (
                mock.patch.object(afk_llm_runner, "run_agy_stream_json", side_effect=_forbid_agy),
                mock.patch("platodoom.rsi.agy_runner.run_agy_stream_json", side_effect=_forbid_agy),
            ):
                judge_res = run_stage_c_satisfaction_judge(
                    repo=repo,
                    worktree_path=repo_dir,
                    quality_contract=qc,
                    spec_path=repo_dir / "SPECS" / "gui_refresh.md",
                    holdout_checklist={"holdout_scenarios": [{"id": "H1"}]},
                    holdout_path=holdout_path,
                    stage_a_result={"passed": True},
                    stage_b_result=stage_b,
                    round_dir=round_dir,
                    round_num=1,
                    max_rounds=1,
                    settings=settings,
                    paths=self.paths,
                    env=self.env,
                )
                self.assertTrue(judge_res["verdict"]["derived"]["overall_passed"])
                self.assertEqual(judge_res["vision_mode"], "native_multimodal")
                self.assertIs(judge_res["pixel_inspection_performed"], True)
                self.assertEqual(judge_res["live_model"], CATALOG_VISION_ALIAS)
                self.assertEqual(judge_res["live_gpu"], "A100-80GB")
                # 4 screenshots + 1 keyframe strip = 5 base64 multimodal image_url attachments received!
                self.assertGreaterEqual(srv.image_url_parts_received, 5)

                verdict_disk = json.loads(Path(judge_res["verdict_path"]).read_text(encoding="utf-8"))
                self.assertEqual(verdict_disk["vision_mode"], "native_multimodal")
                self.assertIs(verdict_disk["pixel_inspection_performed"], True)
                self.assertEqual(verdict_disk["live_gpu"], "A100-80GB")

                # PR body discloses native_multimodal cleanly
                pr_body = _build_pr_body(
                    turn_id="turn-vlm",
                    signal={"signal_id": "sig-vlm", "source_type": "human-spec", "summary": "GUI VLM"},
                    triage=None,
                    satisfaction_summary={
                        "final_status": "PASS",
                        "winning_round": 1,
                        "total_rounds_run": 1,
                        "vision_mode": "native_multimodal",
                        "pixel_inspection_performed": True,
                        "live_model": CATALOG_VISION_ALIAS,
                        "live_gpu": "A100-80GB",
                    },
                    staged_files=["index.html"],
                )
                self.assertIn("native_multimodal", pr_body)
                self.assertIn("pixel_inspection_performed: true", pr_body)
                self.assertIn("A100-80GB", pr_body)

                # Exploratory QA also sends screenshots natively on live vision: true
                srv.reset_counters()

                def _fake_pw_capture(*, url: str, evidence_dir: Path, **kwargs: Any) -> Dict[str, Any]:
                    del url, kwargs
                    return _write_real_stage_b_bundle(Path(evidence_dir))["visual_bundle"]

                with mock.patch.object(afk_control_plane, "capture_playwright_evidence", side_effect=_fake_pw_capture):
                    qa_res = run_exploratory_qa_turn(
                        repo=repo,
                        worktree_path=repo_dir,
                        run_dir=self.tmp_dir / "qa-vlm-run",
                        turn_id="turn-qa-vlm",
                        settings=settings,
                        paths=self.paths,
                        env=self.env,
                    )
                self.assertEqual(qa_res["vision_mode"], "native_multimodal")
                self.assertIs(qa_res["pixel_inspection_performed"], True)
                self.assertEqual(qa_res["live_gpu"], "A100-80GB")
                self.assertGreaterEqual(srv.image_url_parts_received, 3)
                self.assertEqual(len(agy_calls), 0)
        finally:
            srv.stop()

    # =========================================================================
    # Test 4 — Defense-in-Depth Direct Low-Level Image Guard & Outage Exclusion
    # =========================================================================

    def test_4_defense_in_depth_image_guards_and_outage_exclusion(self) -> None:
        srv = ToggleableVisionLoopbackServer(
            served_model=CATALOG_VISION_ALIAS,
            live_vision=False,
            input_modalities=["text"],
            gpu_tier="L4",
        )
        colab_url = srv.start()
        sample_png = self.tmp_dir / "guard-test.png"
        sample_png.write_bytes(_make_valid_png_bytes())

        agy_calls: List[Any] = []

        def _forbid_agy(*args: Any, **kwargs: Any) -> Any:
            agy_calls.append((args, kwargs))
            raise AssertionError("AGY fallback MUST NEVER trigger on COLAB_VISION_MISMATCH!")

        try:
            settings = {
                "providers": {
                    "default": "platodoom-colab",
                    "platodoom_model": CATALOG_VISION_ALIAS,
                    "failover_policy": "fallback-agy",
                    "colab_endpoint_url": colab_url,
                    "allow_cold_boot": False,
                }
            }
            # (a) Direct run_colab_turn with enable_vision=True + image_paths -> fails fast locally, 0 POSTs
            with self.assertRaises(PlatodoomRunnerError) as cm_turn:
                run_colab_turn(
                    prompt="inspect image",
                    model=CATALOG_VISION_ALIAS,
                    cwd=self.tmp_dir,
                    run_dir=self.tmp_dir / "guard-a",
                    enable_vision=True,
                    image_paths=[sample_png],
                    settings=settings,
                    env=self.env,
                )
            self.assertEqual(cm_turn.exception.code, "COLAB_VISION_MISMATCH")
            self.assertTrue(cm_turn.exception.is_vision_mismatch)
            self.assertEqual(srv.chat_calls, 0)
            self.assertEqual(srv.image_url_parts_received, 0)

            # (b) Direct _run_colab_via_http -> fails fast BEFORE _prepare_normalized_images, 0 POSTs
            mgr = get_shared_colab_endpoint_manager(
                model_alias=CATALOG_VISION_ALIAS,
                workspace_dir=self.tmp_dir,
                settings=settings,
                enable_vision=False,
                env=self.env,
            )
            ep = mgr.acquire()
            with mock.patch.object(
                afk_llm_runner,
                "_prepare_normalized_images",
                side_effect=AssertionError("Must fail BEFORE normalizing image bytes!"),
            ):
                with self.assertRaises(PlatodoomRunnerError) as cm_http:
                    _run_colab_via_http(
                        endpoint=ep,
                        prompt="inspect image",
                        cwd=self.tmp_dir,
                        add_dirs=(),
                        session_dir=self.tmp_dir / "guard-b",
                        session_slug="guard-b",
                        role_label="guard-b",
                        read_only=True,
                        deny_shell=True,
                        enable_vision=True,
                        image_paths=[sample_png],
                        extra_env={},
                    )
            self.assertEqual(cm_http.exception.code, "COLAB_VISION_MISMATCH")
            self.assertTrue(cm_http.exception.is_vision_mismatch)
            self.assertEqual(srv.chat_calls, 0)

            # (c) Direct run_omp_rsi_turn -> fails fast locally with ColabVisionMismatchError, 0 POSTs
            with self.assertRaises(ColabVisionMismatchError) as cm_omp:
                run_omp_rsi_turn(
                    endpoint=ep,
                    prompt="inspect image",
                    cwd=self.tmp_dir,
                    add_dirs=(),
                    session_dir=self.tmp_dir / "guard-c",
                    tools=("read",),
                    vision=True,
                    images=[{"type": "image", "data": "AAAA", "mimeType": "image/png"}],
                    base_env=self.env,
                )
            self.assertEqual(cm_omp.exception.code, "COLAB_VISION_MISMATCH")
            self.assertEqual(srv.chat_calls, 0)

            # (d) Even under failover_policy="fallback-agy", COLAB_VISION_MISMATCH NEVER falls back to AGY
            vis_err = PlatodoomRunnerError(
                "Direct guard breach",
                code="COLAB_VISION_MISMATCH",
                is_vision_mismatch=True,
                requested_model=CATALOG_VISION_ALIAS,
            )
            with (
                mock.patch.object(afk_llm_runner, "run_agy_stream_json", side_effect=_forbid_agy),
                mock.patch.object(afk_llm_runner, "run_colab_turn", side_effect=vis_err),
            ):
                with self.assertRaises(PlatodoomRunnerError) as cm_cp:
                    run_structured_control_plane_turn(
                        prompt="test",
                        role="satisfaction-judge",
                        settings=settings,
                        cwd=self.tmp_dir,
                        run_dir=self.tmp_dir / "guard-d1",
                        env=self.env,
                    )
                self.assertEqual(cm_cp.exception.code, "COLAB_VISION_MISMATCH")

                with self.assertRaises(PlatodoomRunnerError) as cm_ag:
                    run_agentic_stage_turn(
                        role="e2e-validator",
                        prompt="test",
                        model_target=f"platodoom:{CATALOG_VISION_ALIAS}",
                        worktree_path=self.tmp_dir,
                        log_path=self.tmp_dir / "guard-d2.log",
                        run_dir=self.tmp_dir / "guard-d2",
                        settings=settings,
                        env=self.env,
                    )
                self.assertEqual(cm_ag.exception.code, "COLAB_VISION_MISMATCH")
            self.assertEqual(len(agy_calls), 0)

            # (e) _extract_provider_outage_metadata MUST NOT classify COLAB_VISION_MISMATCH as a provider outage
            outage_meta = _extract_provider_outage_metadata(vis_err)
            self.assertFalse(
                outage_meta["is_provider_outage"],
                f"COLAB_VISION_MISMATCH must NOT trip provider outage cooldown: {outage_meta}",
            )
        finally:
            srv.stop()

    # =========================================================================
    # Test 5 — Pure "agy" Mode Non-Regression (0 ms, 0 Colab HTTP Probes)
    # =========================================================================

    def test_5_pure_agy_mode_zero_colab_probes(self) -> None:
        srv = ToggleableVisionLoopbackServer(
            served_model=CATALOG_VISION_ALIAS,
            live_vision=False,
            input_modalities=["text"],
            gpu_tier="L4",
        )
        colab_url = srv.start()
        try:
            agy_settings = {
                "providers": {
                    "default": "agy",
                    "colab_endpoint_url": colab_url,
                }
            }
            self.assertIsNone(collect_live_colab_status_summary(agy_settings, env=self.env))

            t0 = time.perf_counter()
            cap = resolve_live_colab_capabilities(settings=agy_settings, env=self.env)
            disp = resolve_role_dispatch_target(
                role="satisfaction-judge",
                settings=agy_settings,
                requires_vision=True,
                env=self.env,
            )
            rc = {
                "seed_path": "SPECS/gui_refresh.md",
                "enabled_agents": ["visual-implementer", "visual-tester"],
                "stage_models": {
                    "visual-implementer": "gemini-4-neon-high",
                    "visual-tester": "gemini-4-neon-high",
                },
                "stage_mcp_allowlist": {"visual-implementer": [], "visual-tester": []},
                "disjoint_file_ownership_notes": {},
                "max_pipeline_iterations": 1,
                "verification_profile": "gui",
                "rationale": "Pure AGY GUI build",
            }
            adapted, vctx = adapt_run_config_for_live_vision(
                rc,
                settings=agy_settings,
                repo={"id": "demo-gui", "interface_type": "gui"},
                env=self.env,
            )
            elapsed_ms = (time.perf_counter() - t0) * 1000.0

            self.assertLess(elapsed_ms, 50.0)
            self.assertEqual(cap["source"], "pure_agy")
            self.assertTrue(cap["effective_vision_capable"])
            self.assertEqual(disp["provider"], "agy")
            self.assertEqual(disp["vision_mode"], "native_multimodal")
            self.assertIs(disp["pixel_inspection_performed"], True)
            self.assertEqual(adapted["enabled_agents"], ["visual-implementer", "visual-tester"])
            self.assertEqual(vctx["vision_source"], "pure_agy")
            self.assertEqual(srv.models_calls, 0, "Pure AGY mode must issue 0 /v1/models probes")
            self.assertEqual(srv.health_calls, 0, "Pure AGY mode must issue 0 /health probes")
            self.assertEqual(srv.chat_calls, 0)
        finally:
            srv.stop()


if __name__ == "__main__":
    unittest.main()
