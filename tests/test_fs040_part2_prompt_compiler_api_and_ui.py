"""
Comprehensive Part 2 Automated Contract & Verification Suite for FS-040:
  - Authoritative Qwen/Qwen-Image-2.1 Local Multimodal Prompt Compiler (`platodoom/image_prompt_compiler.py`)
  - Pure-Stdlib `< 5 ms` Deterministic Syntax Linter (`lint_qwen_image_prompt`)
  - Bounded 1-Retry Structural Validator/Repair & Fail-Fast Zero-Fallback Guarantees
  - Isolated `0o700` Reference Staging, `<= 1,048,576` px Downscaling (RGB + RGBA), Zero Leaked Files
  - Loopback HTTP API Extensions (`/api/image-studio/lint-prompt`, `/compile-prompt`, `/status`, `/session/boot`, `/jobs`)
  - Runtime Bundle Manifest Parity (`platodoom/bundle.py` == `bin/platodoom.mjs`)
  - Utility-Only Image Studio UI HTML/CSS/JS Behavioral Contracts (via `node --check` & `node -e`)

Covers FS-040 §3, §4.2, §4.4, §5.2, §6, and §7.1 #1/#3/#5.
"""

from __future__ import annotations

import base64
from datetime import datetime, timezone
import http.client
import io
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
from typing import Any, Dict, List, Mapping, Optional, Tuple

import platodoom.bundle as plato_bundle
import platodoom.films as films_mod
import platodoom.image_prompt_compiler as ipc
from platodoom.films import (
    FILMS_MODES_REGISTRY,
    FilmsError,
    FilmsLocalServer,
    FilmsValidationError,
    _CSRF_HEADER_NAME,
    _SESSION_COOKIE_NAME,
    _render_studio_html,
)
from platodoom.image_studio import (
    RGBA_PROMPT_PREFIX,
    RGBA_PROMPT_SUFFIX,
    SESSION_ACTIVE_PATH,
    ImageStudioGCSStore,
)
from tests.test_fs037_part1_image_studio_engine import (
    _LoopbackGCSState,
    _make_png,
    _start_loopback_gcs_server,
)


def _http_req(
    port: int,
    method: str,
    path: str,
    *,
    json_body: Optional[Mapping[str, Any]] = None,
    cookie: Optional[str] = None,
    csrf: Optional[str] = None,
) -> Tuple[int, Dict[str, str], bytes]:
    conn = http.client.HTTPConnection("127.0.0.1", int(port), timeout=15)
    try:
        hdrs: Dict[str, str] = {"Host": f"127.0.0.1:{port}"}
        if cookie:
            hdrs["Cookie"] = cookie
        if csrf:
            hdrs[_CSRF_HEADER_NAME] = csrf
        payload: Optional[bytes] = None
        if json_body is not None:
            payload = json.dumps(json_body).encode("utf-8")
            hdrs["Content-Type"] = "application/json"
            hdrs["Content-Length"] = str(len(payload))
        conn.request(method, path, body=payload, headers=hdrs)
        resp = conn.getresponse()
        raw = resp.read()
        resp_hdrs = {k.lower(): v for k, v in resp.getheaders()}
        return resp.status, resp_hdrs, raw
    finally:
        conn.close()


def _make_agy_completed(obj: Mapping[str, Any], *, wrap_envelope: bool = True, think_prefix: str = "") -> subprocess.CompletedProcess[str]:
    if wrap_envelope:
        if think_prefix:
            body = json.dumps(
                {
                    "status": "SUCCESS",
                    "response": f"<think>{think_prefix}</think>\n{json.dumps(dict(obj))}",
                }
            )
        else:
            body = json.dumps({"status": "SUCCESS", "structured_output": dict(obj)})
    else:
        body = f"<think>{think_prefix}</think>\n{json.dumps(dict(obj))}" if think_prefix else json.dumps(dict(obj))
    return subprocess.CompletedProcess(args=["agy"], returncode=0, stdout=body, stderr="")


class TestFS040Part2LinterAndColdImport(unittest.TestCase):
    def test_01_cold_import_hygiene_and_cold_linter_under_5ms(self) -> None:
        script = (
            "import sys, time\n"
            "t0 = time.perf_counter()\n"
            "import platodoom.image_prompt_compiler as ipc\n"
            "t_imp = (time.perf_counter() - t0) * 1000.0\n"
            "t1 = time.perf_counter()\n"
            "res = ipc.lint_qwen_image_prompt('Place <image 1> beside <image 2> in 16:9', reference_count=2)\n"
            "t_lint = (time.perf_counter() - t1) * 1000.0\n"
            "heavy = [m for m in ('PIL','numpy','torch','selenium','google','google.genai','platodoom.films') if m in sys.modules]\n"
            "import json\n"
            "print(json.dumps({'t_imp': t_imp, 't_lint': t_lint, 'heavy': heavy, 'suggested': res['suggested_prompt']}))\n"
        )
        proc = subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True,
            text=True,
            timeout=15,
            cwd=str(Path(__file__).resolve().parents[1]),
        )
        self.assertEqual(proc.returncode, 0, f"Subprocess failed:\n{proc.stderr}")
        out = json.loads(proc.stdout.strip())
        self.assertLessEqual(out["t_imp"], 500.0, f"Cold import exceeded 500ms: {out['t_imp']:.1f}ms")
        self.assertLessEqual(out["t_lint"], 5.0, f"Cold lint exceeded 5ms: {out['t_lint']:.3f}ms")
        self.assertEqual(out["heavy"], [], f"Unexpected eager imports: {out['heavy']}")
        self.assertEqual(out["suggested"], "Place <image1> beside <image2> in 16:9")

    def test_02_linter_all_5_warning_codes_quote_awareness_and_p99_budget(self) -> None:
        # 1) SPACED_IMAGE_TAG + 1-click suggested_prompt for N >= 2
        r_multi = ipc.lint_qwen_image_prompt(
            "Place <image 1> beside [Image 2] and Picture 3 using <Picture 4> lighting.",
            reference_count=4,
        )
        self.assertTrue(r_multi["ok"])
        self.assertTrue(r_multi["valid"])
        self.assertEqual(r_multi["mode"], "multi_ref")
        codes = [w["code"] for w in r_multi["warnings"]]
        self.assertIn("SPACED_IMAGE_TAG", codes)
        self.assertIn("UNREFERENCED_MULTI_REF_SLOTS", codes)
        self.assertEqual(
            r_multi["suggested_prompt"],
            "Place <image1> beside <image2> and <image3> using <image4> lighting.",
        )

        # After applying suggested_prompt -> zero warnings!
        r_fixed = ipc.lint_qwen_image_prompt(r_multi["suggested_prompt"], reference_count=4)
        self.assertTrue(r_fixed["valid"])
        self.assertEqual(r_fixed["warnings"], [])
        self.assertIsNone(r_fixed["suggested_prompt"])

        # 2) Single-Edit (N == 1): spaced tag warns without rewriting to <image1>; explicit <image1> warns
        r_s1 = ipc.lint_qwen_image_prompt("Change the hat in <image 1> to velvet.", reference_count=1)
        self.assertEqual(r_s1["mode"], "single_edit")
        self.assertIn("SPACED_IMAGE_TAG", [w["code"] for w in r_s1["warnings"]])
        self.assertIsNone(r_s1["suggested_prompt"])

        r_s2 = ipc.lint_qwen_image_prompt("Change the hat in <image1> to velvet.", reference_count=1)
        self.assertIn("SINGLE_EDIT_EXPLICIT_TAG", [w["code"] for w in r_s2["warnings"]])
        self.assertTrue(r_s2["valid"])

        # 3) OUT_OF_RANGE_IMAGE_TAG (severity='error', valid=False)
        r_oor = ipc.lint_qwen_image_prompt("Put <image1> on <image5>.", reference_count=2)
        self.assertFalse(r_oor["valid"])
        oor_w = [w for w in r_oor["warnings"] if w["code"] == "OUT_OF_RANGE_IMAGE_TAG"]
        self.assertEqual(len(oor_w), 1)
        self.assertEqual(oor_w[0]["severity"], "error")

        r_oor_t2i = ipc.lint_qwen_image_prompt("A portrait of <image1> outdoors.", reference_count=0)
        self.assertFalse(r_oor_t2i["valid"])
        self.assertEqual(r_oor_t2i["warnings"][0]["code"], "OUT_OF_RANGE_IMAGE_TAG")

        # 4) UNREFERENCED_MULTI_REF_SLOTS lists missing slots explicitly
        r_miss = ipc.lint_qwen_image_prompt("Place <image1> on a wooden table.", reference_count=3)
        miss_w = [w for w in r_miss["warnings"] if w["code"] == "UNREFERENCED_MULTI_REF_SLOTS"]
        self.assertEqual(len(miss_w), 1)
        self.assertIn("<image2>", miss_w[0]["message"])
        self.assertIn("<image3>", miss_w[0]["message"])

        # 5) RATIO_OR_RES_IN_PROMPT + quote/currency/clock non-false-positives
        r_ratio = ipc.lint_qwen_image_prompt("Studio still at 16:9 in 2048x2048 4K UHD.", reference_count=0)
        self.assertIn("RATIO_OR_RES_IN_PROMPT", [w["code"] for w in r_ratio["warnings"]])

        r_clean = ipc.lint_qwen_image_prompt(
            'A neon theater marquee reading "4K CINEMA 16:9" on a rainy street at 3:40 pm with a "$2k" vintage Y2K poster.',
            reference_count=0,
        )
        self.assertTrue(r_clean["valid"])
        self.assertEqual(r_clean["warnings"], [], f"False-positive warnings: {r_clean['warnings']}")

        # 6) Empty prompt + invalid input types
        r_empty = ipc.lint_qwen_image_prompt("   ", reference_count=0)
        self.assertTrue(r_empty["valid"])
        self.assertEqual(r_empty["warnings"], [])

        with self.assertRaises(FilmsValidationError) as ctx_p:
            ipc.lint_qwen_image_prompt(123, reference_count=0)  # type: ignore[arg-type]
        self.assertEqual(ctx_p.exception.code, "INVALID_PROMPT")

        with self.assertRaises(FilmsValidationError) as ctx_n:
            ipc.lint_qwen_image_prompt("ok", reference_count=11)
        self.assertEqual(ctx_n.exception.code, "INVALID_REFERENCE_COUNT")

        with self.assertRaises(FilmsValidationError) as ctx_b:
            ipc.lint_qwen_image_prompt("ok", reference_count=True)  # type: ignore[arg-type]
        self.assertEqual(ctx_b.exception.code, "INVALID_REFERENCE_COUNT")

        # 7) P99 latency check on 10 KB prompt
        big_prompt = ("A detailed editorial photograph of a ceramic vase on weathered oak. " * 140) + "<image 1> <image 2>"
        timings: List[float] = []
        for _ in range(25):
            t0 = time.perf_counter()
            ipc.lint_qwen_image_prompt(big_prompt, reference_count=2)
            timings.append((time.perf_counter() - t0) * 1000.0)
        timings.sort()
        self.assertLessEqual(timings[-1], 5.0, f"Linter max latency {timings[-1]:.3f}ms > 5ms")


class TestFS040Part2PromptCompilerContracts(unittest.TestCase):
    def setUp(self) -> None:
        self.gcs_state = _LoopbackGCSState(bucket="test-fs040-p2-bucket")
        self.gcs_srv, self.gcs_base, self.gcs_store = _start_loopback_gcs_server(self.gcs_state)
        self.tmp_home = tempfile.TemporaryDirectory(prefix="fs040_p2_comp_")
        self.env = {
            **os.environ,
            "PLATODOOM_HOME": self.tmp_home.name,
            "PLATODOOM_GCS_BUCKET": "test-fs040-p2-bucket",
        }
        self.image_store = ImageStudioGCSStore(
            self.gcs_store,
            config={},
            env=self.env,
        )
        # Seed compact RGB ref (320x240) and RGBA ref (224x368)
        self.small_rgb = _make_png(320, 240, color_type=2)
        self.small_rgba = _make_png(224, 368, color_type=6)
        self.gcs_state.seed("refs/people/hero.png", self.small_rgb, content_type="image/png")
        self.gcs_state.seed("refs/assets/props/badge_rgba.png", self.small_rgba, content_type="image/png")

    def tearDown(self) -> None:
        self.gcs_srv.shutdown()
        self.gcs_srv.server_close()
        self.tmp_home.cleanup()

    def test_01_backends_status_and_canvas_dimension_resolver(self) -> None:
        env_both = {
            "PATH": "",
            "HOME": self.tmp_home.name,
            "GEMINI_API_KEY": "test-gemini-key-123",
        }
        st = ipc.get_image_compiler_backends_status(config={}, env=env_both)
        self.assertEqual(st["default_backend"], "agy-local")
        self.assertFalse(st["backends"]["agy-local"]["available"])
        self.assertTrue(st["backends"]["gemini"]["available"])
        self.assertEqual(st["backends"]["gemini"]["key_source"], "env:GEMINI_API_KEY")

        # ratio_follow -> match_image_2
        d_rf = ipc.resolve_compiler_canvas_dimensions(
            wh_ratio="",
            ratio_follow="<image2>",
            resolution_tier="2k",
            references=[
                {"orig_width": 1000, "orig_height": 1000},
                {"orig_width": 224, "orig_height": 368},
            ],
        )
        self.assertEqual(d_rf["aspect_ratio_spec"], "match_image_2")
        self.assertEqual(d_rf["source"], "ratio_follow")
        self.assertEqual(d_rf["width"] % 32, 0)
        self.assertEqual(d_rf["height"] % 32, 0)
        self.assertLess(d_rf["width"], d_rf["height"])

        # official preset wh_ratio
        d_pre = ipc.resolve_compiler_canvas_dimensions(wh_ratio="16:9", ratio_follow="", resolution_tier="1k")
        self.assertEqual(d_pre["aspect_ratio_spec"], "16:9")
        self.assertEqual((d_pre["width"], d_pre["height"]), (1376, 768))

        # custom wh_ratio
        d_cust = ipc.resolve_compiler_canvas_dimensions(wh_ratio="5:4", ratio_follow="", resolution_tier="2k")
        self.assertEqual(d_cust["aspect_ratio_spec"], "custom")
        self.assertEqual(d_cust["source"], "wh_ratio_custom")
        self.assertEqual(d_cust["width"] % 32, 0)
        self.assertEqual(d_cust["height"] % 32, 0)
        self.assertLessEqual(d_cust["width"] * d_cust["height"], 4_300_800)

    def test_02_t2i_compilation_think_stripping_rgba_wrapper_and_no_gcs_required(self) -> None:
        calls: List[List[str]] = []

        def fake_agy(cmd: List[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
            calls.append(list(cmd))
            # T2I must NOT include --add-dir when N == 0
            self.assertNotIn("--add-dir", cmd)
            return _make_agy_completed(
                {
                    "rewritten_prompt": (
                        "A realistic editorial studio photograph of a matte terracotta espresso cup resting on a "
                        "brushed walnut counter against a deep navy plaster wall. In the foreground, delicate steam "
                        'curls rise beside a brass spoon and a small kraft card reading "ESPRESSO". The lighting is '
                        "soft directional daylight from the upper left casting crisp warm highlights. The overall "
                        "composition is balanced and intimate with rich warm contrast."
                    ),
                    "wh_ratio": "3:2",
                    "ratio_follow": "",
                },
                think_prefix="Checking declarative observer voice and ratio...",
            )

        res = ipc.compile_qwen_image_prompt(
            prompt="espresso cup on wood",
            references=(),
            transparent_background=True,
            resolution_tier="2k",
            backend="agy-local",
            store=None,  # Zero GCS required for T2I!
            env=self.env,
            agy_runner_fn=fake_agy,
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["mode"], "t2i")
        self.assertEqual(res["wh_ratio"], "3:2")
        self.assertEqual(res["ratio_follow"], "")
        self.assertFalse(res["repaired"])
        self.assertEqual(res["recommended_dimensions"]["aspect_ratio_spec"], "3:2")
        self.assertEqual((res["recommended_dimensions"]["width"], res["recommended_dimensions"]["height"]), (2528, 1696))
        self.assertNotIn(RGBA_PROMPT_PREFIX, res["compiled_prompt"])
        self.assertTrue(res["effective_prompt"].startswith(RGBA_PROMPT_PREFIX))
        self.assertTrue(res["effective_prompt"].endswith(RGBA_PROMPT_SUFFIX))
        self.assertEqual(len(calls), 1)

    def test_03_single_edit_newline_collapse_and_bounded_1_retry_repair(self) -> None:
        attempt_dirs: List[str] = []
        attempt_count = {"n": 0}

        def fake_agy(cmd: List[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
            attempt_count["n"] += 1
            cwd = str(kwargs.get("cwd") or "")
            attempt_dirs.append(cwd)
            # Verify isolated 0o700 dir and --add-dir flag
            self.assertIn("--add-dir", cmd)
            self.assertEqual(stat.S_IMODE(os.stat(cwd).st_mode), 0o700)
            slot_file = os.path.join(cwd, "slot_01.png")
            self.assertTrue(os.path.isfile(slot_file))
            self.assertEqual(stat.S_IMODE(os.stat(slot_file).st_mode), 0o600)

            if attempt_count["n"] == 1:
                # Violates SINGLE_EDIT_EXPLICIT_TAG (<image1> forbidden when N == 1)
                return _make_agy_completed(
                    {
                        "rewritten_prompt": "Change the jacket in <image1> to emerald wool.",
                        "wh_ratio": "",
                        "ratio_follow": "<image1>",
                    }
                )
            # Attempt 2 repair succeeds (with accidental newline that must be normalized cleanly)
            prompt_arg = cmd[-1]
            self.assertIn("SINGLE_EDIT_EXPLICIT_TAG", prompt_arg)
            return _make_agy_completed(
                {
                    "rewritten_prompt": (
                        "Change the person's jacket to deep emerald brushed wool with brass buttons,\n"
                        "keeping the person's facial identity, hair, pose, and background completely unchanged."
                    ),
                    "wh_ratio": "",
                    "ratio_follow": "<image1>",
                }
            )

        res = ipc.compile_qwen_image_prompt(
            prompt="make the jacket emerald wool",
            references=[{"gcs_object_path": "refs/people/hero.png"}],
            transparent_background=False,
            resolution_tier="2k",
            backend="agy-local",
            store=self.image_store,
            env=self.env,
            agy_runner_fn=fake_agy,
        )
        self.assertTrue(res["repaired"])
        self.assertEqual(attempt_count["n"], 2)
        self.assertNotIn("\n", res["compiled_prompt"])
        self.assertNotIn("<image1>", res["compiled_prompt"])
        self.assertEqual(res["ratio_follow"], "<image1>")
        self.assertEqual(res["recommended_dimensions"]["aspect_ratio_spec"], "match_image_1")
        # Zero leaked temp directories after success!
        for d in attempt_dirs:
            self.assertFalse(os.path.exists(d), f"Temp dir leaked: {d}")

    def test_04_multi_ref_repair_exhaustion_fails_fast_502_and_cleans_temp_dir(self) -> None:
        observed_dirs: List[str] = []
        calls = {"n": 0}

        def always_broken_agy(cmd: List[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
            calls["n"] += 1
            observed_dirs.append(str(kwargs.get("cwd") or ""))
            # Permanently violates OUT_OF_RANGE (<image5>) and missing <image2>
            return _make_agy_completed(
                {
                    "rewritten_prompt": "Place <image1> beside <image5> in a courtyard.",
                    "wh_ratio": "16:9",
                    "ratio_follow": "<image1>",  # also mutually exclusive violation!
                }
            )

        with self.assertRaises(FilmsError) as ctx:
            ipc.compile_qwen_image_prompt(
                prompt="combine hero and badge",
                references=[
                    {"gcs_object_path": "refs/people/hero.png"},
                    {"gcs_object_path": "refs/assets/props/badge_rgba.png"},
                ],
                store=self.image_store,
                env=self.env,
                agy_runner_fn=always_broken_agy,
            )
        self.assertEqual(ctx.exception.status_code, 502)
        self.assertEqual(ctx.exception.code, "INVALID_COMPILED_PROMPT")
        self.assertEqual(ctx.exception.details.get("suggested_fallback"), "raw")
        # Bounded to attempt 1 + AT MOST 1 repair retry = 2 total calls!
        self.assertEqual(calls["n"], 2)
        for d in observed_dirs:
            self.assertFalse(os.path.exists(d), f"Temp dir leaked on failure: {d}")

    def test_05_large_reference_downscale_rgb_and_rgba_under_1mp_and_gemini_multimodal(self) -> None:
        from PIL import Image

        # Create >1MP (1600x1200 = 1,920,000 px) RGB and RGBA PNGs in fake GCS
        buf_rgb = io.BytesIO()
        Image.new("RGB", (1600, 1200), (40, 110, 190)).save(buf_rgb, format="PNG")
        buf_rgba = io.BytesIO()
        Image.new("RGBA", (1600, 1200), (200, 60, 80, 128)).save(buf_rgba, format="PNG")

        self.gcs_state.seed("refs/scenes/large_rgb.png", buf_rgb.getvalue(), content_type="image/png")
        self.gcs_state.seed("refs/assets/props/large_rgba.png", buf_rgba.getvalue(), content_type="image/png")

        captured_parts: List[Dict[str, Any]] = []

        def fake_gemini(**kwargs: Any) -> Dict[str, Any]:
            captured_parts.extend(kwargs["image_parts"])
            return {
                "rewritten_prompt": (
                    "Place the translucent crimson emblem from <image2> in the upper-right sky of <image1>, "
                    "matching the warm ambient light while keeping the rest of <image1> unchanged."
                ),
                "wh_ratio": "",
                "ratio_follow": "<image1>",
            }

        res = ipc.compile_qwen_image_prompt(
            prompt="put badge in sky of scene",
            references=[
                {"gcs_object_path": "refs/scenes/large_rgb.png"},
                {"gcs_object_path": "refs/assets/props/large_rgba.png"},
            ],
            backend="gemini",
            store=self.image_store,
            env={**self.env, "GEMINI_API_KEY": "fake-key"},
            genai_client_fn=fake_gemini,
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["compiler_backend"], "gemini")
        self.assertEqual(len(captured_parts), 2)

        # Part 1: opaque >1MP downscaled to compact JPEG <= 1,048,576 px preserving ~4:3 aspect
        p1 = captured_parts[0]
        self.assertEqual(p1["mime_type"], "image/jpeg")
        self.assertLessEqual(p1["staged_width"] * p1["staged_height"], ipc.IMAGE_MAX_PIXELS)
        self.assertAlmostEqual(p1["staged_width"] / p1["staged_height"], 1600 / 1200, delta=0.02)

        # Part 2: RGBA >1MP downscaled to lossless RGBA PNG <= 1,048,576 px preserving alpha
        p2 = captured_parts[1]
        self.assertEqual(p2["mime_type"], "image/png")
        self.assertTrue(p2["has_alpha"])
        self.assertLessEqual(p2["staged_width"] * p2["staged_height"], ipc.IMAGE_MAX_PIXELS)
        with Image.open(io.BytesIO(p2["data"])) as check_rgba:
            self.assertEqual(check_rgba.mode, "RGBA")

    def test_06_fail_fast_error_codes_agy_unavailable_gemini_unconfigured_timeout_malformed(self) -> None:
        # 1) Missing agy binary -> 503 AGY_UNAVAILABLE
        with self.assertRaises(FilmsError) as ctx_agy:
            ipc.compile_qwen_image_prompt(
                prompt="red lantern",
                backend="agy-local",
                env={"PATH": "", "HOME": self.tmp_home.name},
            )
        self.assertEqual(ctx_agy.exception.status_code, 503)
        self.assertEqual(ctx_agy.exception.code, "AGY_UNAVAILABLE")
        self.assertEqual(ctx_agy.exception.details.get("suggested_fallback"), "raw")

        # 2) Missing Gemini key -> 503 GEMINI_NOT_CONFIGURED
        with self.assertRaises(FilmsError) as ctx_gem:
            ipc.compile_qwen_image_prompt(
                prompt="red lantern",
                backend="gemini",
                config={},
                env={"PATH": "", "HOME": self.tmp_home.name, "PLATODOOM_HOME": self.tmp_home.name},
            )
        self.assertEqual(ctx_gem.exception.status_code, 503)
        self.assertEqual(ctx_gem.exception.code, "GEMINI_NOT_CONFIGURED")

        # 3) Gemini HTTP 403 -> immediate 503 GEMINI_NOT_CONFIGURED (0 retries)
        gem_calls = {"n": 0}

        def failing_403_gemini(**_kwargs: Any) -> Any:
            gem_calls["n"] += 1
            err = RuntimeError("HTTP 403 PERMISSION_DENIED: invalid API key")
            setattr(err, "status_code", 403)
            raise err

        with self.assertRaises(FilmsError) as ctx_403:
            ipc.compile_qwen_image_prompt(
                prompt="red lantern",
                backend="gemini",
                env={**self.env, "GEMINI_API_KEY": "bad-key"},
                genai_client_fn=failing_403_gemini,
            )
        self.assertEqual(ctx_403.exception.status_code, 503)
        self.assertEqual(ctx_403.exception.code, "GEMINI_NOT_CONFIGURED")
        self.assertEqual(gem_calls["n"], 1)

        # 4) Timeout -> 504 PROMPT_COMPILE_TIMEOUT
        def timeout_agy(*_args: Any, **_kwargs: Any) -> Any:
            raise subprocess.TimeoutExpired(cmd=["agy"], timeout=5.0)

        with self.assertRaises(FilmsError) as ctx_to:
            ipc.compile_qwen_image_prompt(
                prompt="red lantern",
                backend="agy-local",
                env=self.env,
                agy_runner_fn=timeout_agy,
            )
        self.assertEqual(ctx_to.exception.status_code, 504)
        self.assertEqual(ctx_to.exception.code, "PROMPT_COMPILE_TIMEOUT")

        # 5) Malformed non-JSON stdout -> 502 PROMPT_COMPILE_FAILED
        def malformed_agy(*_args: Any, **_kwargs: Any) -> subprocess.CompletedProcess[str]:
            return subprocess.CompletedProcess(args=["agy"], returncode=0, stdout="not json at all", stderr="")

        with self.assertRaises(FilmsError) as ctx_bad:
            ipc.compile_qwen_image_prompt(
                prompt="red lantern",
                backend="agy-local",
                env=self.env,
                agy_runner_fn=malformed_agy,
            )
        self.assertEqual(ctx_bad.exception.status_code, 502)
        self.assertEqual(ctx_bad.exception.code, "PROMPT_COMPILE_FAILED")

        # 6) Missing GCS reference -> 400 REFERENCE_NOT_FOUND
        with self.assertRaises(FilmsValidationError) as ctx_ref:
            ipc.compile_qwen_image_prompt(
                prompt="edit missing ref",
                references=[{"gcs_object_path": "refs/people/does_not_exist.png"}],
                store=self.image_store,
                env=self.env,
                agy_runner_fn=malformed_agy,
            )
        self.assertEqual(ctx_ref.exception.status_code, 400)
        self.assertEqual(ctx_ref.exception.code, "REFERENCE_NOT_FOUND")

    def test_07_gemini_rest_multimodal_inline_data_and_posix_process_group_timeout(self) -> None:
        # 1) Verify REST fallback sends real inlineData base64 image parts for N >= 1
        captured_rest_body: Dict[str, Any] = {}

        class _FakeResp:
            def __enter__(self) -> "_FakeResp":
                return self

            def __exit__(self, *_a: Any) -> bool:
                return False

            def read(self) -> bytes:
                return json.dumps(
                    {
                        "candidates": [
                            {
                                "content": {
                                    "parts": [
                                        {
                                            "text": json.dumps(
                                                {
                                                    "rewritten_prompt": (
                                                        "Change the person's coat to deep charcoal wool, keeping facial "
                                                        "identity, hair, pose, and background unchanged."
                                                    ),
                                                    "wh_ratio": "",
                                                    "ratio_follow": "<image1>",
                                                }
                                            )
                                        }
                                    ]
                                }
                            }
                        ]
                    }
                ).encode("utf-8")

        def _fake_urlopen(req: Any, timeout: float = 10.0) -> _FakeResp:
            captured_rest_body["payload"] = json.loads(req.data.decode("utf-8"))
            captured_rest_body["timeout"] = timeout
            return _FakeResp()

        with mock.patch("platodoom.gemini_compiler.GEMINI_REST_API_BASE", "http://127.0.0.1:9/v1beta/models"), mock.patch(
            "urllib.request.urlopen", side_effect=_fake_urlopen
        ):
            res = ipc.compile_qwen_image_prompt(
                prompt="make coat charcoal wool",
                references=[{"gcs_object_path": "refs/people/hero.png"}],
                backend="gemini",
                store=self.image_store,
                env={**self.env, "GEMINI_API_KEY": "fake-rest-key"},
            )
        self.assertTrue(res["ok"])
        parts = captured_rest_body["payload"]["contents"][0]["parts"]
        inline_parts = [p["inlineData"] for p in parts if isinstance(p, dict) and "inlineData" in p]
        self.assertEqual(len(inline_parts), 1)
        self.assertEqual(inline_parts[0]["mimeType"], "image/png")
        self.assertEqual(base64.b64decode(inline_parts[0]["data"]), self.small_rgb)

        # 2) Verify production subprocess.Popen path terminates isolated POSIX process group cleanly on timeout
        fake_agy_bin = Path(self.tmp_home.name) / "slow_fake_agy.py"
        fake_agy_bin.write_text("#!/usr/bin/env python3\nimport time\ntime.sleep(30)\n", encoding="utf-8")
        os.chmod(fake_agy_bin, 0o755)
        with self.assertRaises(FilmsError) as ctx_real_to:
            ipc.compile_qwen_image_prompt(
                prompt="red lantern",
                backend="agy-local",
                env={**self.env, "PLATODOOM_AGY_BIN": str(fake_agy_bin)},
                timeout_sec=2.0,
            )
        self.assertEqual(ctx_real_to.exception.status_code, 504)
        self.assertEqual(ctx_real_to.exception.code, "PROMPT_COMPILE_TIMEOUT")


class TestFS040Part2LoopbackApiAndUi(unittest.TestCase):
    def setUp(self) -> None:
        self.gcs_state = _LoopbackGCSState(bucket="test-fs040-api-bucket")
        self.gcs_srv, self.gcs_base, self.gcs_store = _start_loopback_gcs_server(self.gcs_state)
        self.tmp_home = tempfile.TemporaryDirectory(prefix="fs040_p2_api_")
        self.env = {
            **os.environ,
            "PLATODOOM_HOME": self.tmp_home.name,
            "PLATODOOM_GCS_BUCKET": "test-fs040-api-bucket",
            "GEMINI_API_KEY": "fake-gemini-key-for-api-tests",
        }
        # Seed 5 reference images in GCS so we can test 4+ ref unlocked condition_resolution=2048 & 0
        for idx in range(1, 6):
            w, h = (224, 368) if idx == 2 else (640, 480)
            self.gcs_state.seed(
                f"refs/people/ref_{idx}.png",
                _make_png(w, h, color_type=(6 if idx == 2 else 2)),
                content_type="image/png",
            )

        self.agy_behavior: Dict[str, Any] = {
            "mode": "ok",
            "t2i_wh_ratio": "16:9",
            "multi_wh_ratio": "",
            "multi_ratio_follow": "<image2>",
            "single_wh_ratio": "",
            "single_ratio_follow": "<image1>",
        }
        self.gemini_calls: List[Dict[str, Any]] = []

        def _fake_agy(cmd: List[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
            mode = self.agy_behavior.get("mode", "ok")
            if mode == "fail_unavailable":
                return subprocess.CompletedProcess(args=cmd, returncode=1, stdout="", stderr="auth expired")
            if mode == "fail_invalid":
                return _make_agy_completed(
                    {"rewritten_prompt": "Create a masterpiece 8K image.", "wh_ratio": "16:9", "ratio_follow": "<image1>"}
                )
            prompt_str = cmd[-1]
            if "Compilation Mode: multi_ref" in prompt_str:
                rp = "Place the person from <image1> beside the emblem from <image2> in a sunlit limestone plaza, keeping both subjects unchanged."
                return _make_agy_completed(
                    {
                        "rewritten_prompt": rp,
                        "wh_ratio": self.agy_behavior.get("multi_wh_ratio", ""),
                        "ratio_follow": self.agy_behavior.get("multi_ratio_follow", "<image2>"),
                    }
                )
            if "Compilation Mode: single_edit" in prompt_str:
                rp = "Replace the background with a warm sunlit botanical conservatory, keeping the person's facial identity, hair, pose, and clothing unchanged."
                return _make_agy_completed(
                    {
                        "rewritten_prompt": rp,
                        "wh_ratio": self.agy_behavior.get("single_wh_ratio", ""),
                        "ratio_follow": self.agy_behavior.get("single_ratio_follow", "<image1>"),
                    }
                )
            rp = (
                "A realistic architectural photograph of a brushed steel observatory perched on dark basalt cliffs "
                "under a deep indigo twilight sky. In the foreground, wet slate steps curve upward toward a warm amber "
                "glass entrance. The lighting is crisp cool twilight balanced by warm interior tungsten glow. The overall "
                "composition is dramatic and balanced."
            )
            return _make_agy_completed(
                {
                    "rewritten_prompt": rp,
                    "wh_ratio": self.agy_behavior.get("t2i_wh_ratio", "16:9"),
                    "ratio_follow": "",
                }
            )

        def _fake_gemini(**kwargs: Any) -> Dict[str, Any]:
            self.gemini_calls.append(kwargs)
            return {
                "rewritten_prompt": (
                    "A realistic studio photograph of a cobalt glass decanter on rough travertine stone against a warm "
                    "ochre wall. The lighting is soft raking window light from the right. The overall composition is calm and tactile."
                ),
                "wh_ratio": "5:4",
                "ratio_follow": "",
            }

        self.srv = FilmsLocalServer(
            port=0,
            gcs_store=self.gcs_store,
            config={},
            env=self.env,
            agy_runner_fn=_fake_agy,
            genai_client_fn=_fake_gemini,
            drive_sync_fn=lambda nb_bytes, **kw: {
                "ok": True,
                "colab_url": f"https://colab.research.google.com/drive/fake_{kw.get('drive_filename', 'nb')}",
                "drive_file_id": "fake-drive-id",
            },
        )
        self.srv.start()
        self.port = self.srv.port
        self.cookie = f"{_SESSION_COOKIE_NAME}={self.srv.session_cookie_token}"
        self.csrf = self.srv.csrf_token

    def tearDown(self) -> None:
        self.srv.stop()
        self.gcs_srv.shutdown()
        self.gcs_srv.server_close()
        self.tmp_home.cleanup()

    def test_01_csrf_and_session_guards_on_new_routes(self) -> None:
        for route in ("/api/image-studio/lint-prompt", "/api/image-studio/compile-prompt"):
            st_no_ck, _, _ = _http_req(self.port, "POST", route, json_body={"prompt": "test"})
            self.assertEqual(st_no_ck, 403)
            st_no_csrf, _, _ = _http_req(self.port, "POST", route, json_body={"prompt": "test"}, cookie=self.cookie)
            self.assertEqual(st_no_csrf, 403)

    def test_02_lint_and_compile_routes_zero_gcs_writes_and_status_enrichment(self) -> None:
        # Seed live ComfyUI session in GCS
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.gcs_state.seed_json(
            SESSION_ACTIVE_PATH,
            {
                "session_id": "img_sess_comfy_01",
                "state": "ready",
                "backend": "comfyui",
                "precision": "bf16",
                "execution_mode": "comfyui_dynamic_vram",
                "gpu_name": "NVIDIA L4",
                "gpu_vram_gb": 22.03,
                "updated_at": now_iso,
            },
        )

        # GET /api/image-studio/status includes compiler_backends + ComfyUI fields
        st_s, _, raw_s = _http_req(self.port, "GET", "/api/image-studio/status", cookie=self.cookie)
        self.assertEqual(st_s, 200)
        b_s = json.loads(raw_s)
        self.assertIn("compiler_backends", b_s)
        self.assertEqual(b_s["compiler_backends"]["default_backend"], "agy-local")
        self.assertIn("agy-local", b_s["compiler_backends"]["backends"])
        self.assertTrue(b_s["compiler_backends"]["backends"]["gemini"]["available"])
        self.assertEqual(b_s["backend"], "comfyui")
        self.assertEqual(b_s["precision"], "bf16")
        self.assertEqual(b_s["execution_mode"], "comfyui_dynamic_vram")

        # Snapshot GCS object keys before lint & compile
        keys_before = set(self.gcs_state.objects.keys())

        # POST /api/image-studio/lint-prompt
        st_l, _, raw_l = _http_req(
            self.port,
            "POST",
            "/api/image-studio/lint-prompt",
            json_body={"prompt": "Place <image 1> next to <image 2> in 16:9", "reference_count": 2},
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertEqual(st_l, 200)
        b_l = json.loads(raw_l)
        self.assertTrue(b_l["ok"])
        self.assertEqual(b_l["suggested_prompt"], "Place <image1> next to <image2> in 16:9")

        # POST /api/image-studio/compile-prompt (agy-local multi-ref + gemini T2I)
        st_c1, _, raw_c1 = _http_req(
            self.port,
            "POST",
            "/api/image-studio/compile-prompt",
            json_body={
                "prompt": "combine ref 1 and ref 2",
                "references": [
                    {"gcs_object_path": "refs/people/ref_1.png"},
                    {"gcs_object_path": "refs/people/ref_2.png"},
                ],
                "resolution_tier": "2k",
                "backend": "agy-local",
            },
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertEqual(st_c1, 200)
        b_c1 = json.loads(raw_c1)
        self.assertEqual(b_c1["mode"], "multi_ref")
        self.assertEqual(b_c1["ratio_follow"], "<image2>")
        self.assertEqual(b_c1["recommended_dimensions"]["aspect_ratio_spec"], "match_image_2")

        st_c2, _, raw_c2 = _http_req(
            self.port,
            "POST",
            "/api/image-studio/compile-prompt",
            json_body={"prompt": "glass decanter", "backend": "gemini"},
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertEqual(st_c2, 200)
        b_c2 = json.loads(raw_c2)
        self.assertEqual(b_c2["compiler_backend"], "gemini")
        self.assertEqual(b_c2["wh_ratio"], "5:4")
        self.assertEqual(b_c2["recommended_dimensions"]["aspect_ratio_spec"], "custom")

        # Zero GCS writes from lint-prompt or compile-prompt!
        self.assertEqual(set(self.gcs_state.objects.keys()), keys_before)

    def test_03_boot_session_precision_validation_and_forwarding(self) -> None:
        # Valid int8_convrot
        st_ok, _, raw_ok = _http_req(
            self.port,
            "POST",
            "/api/image-studio/session/boot",
            json_body={"mode": "open_tab", "idle_timeout_min": 30, "precision": "int8_convrot"},
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertEqual(st_ok, 200, f"Unexpected boot error: {raw_ok.decode('utf-8', 'replace')}")
        b_ok = json.loads(raw_ok)
        self.assertTrue(b_ok["ok"])
        self.assertEqual(b_ok.get("precision"), "int8_convrot")

        # Invalid precision -> 400 INVALID_WEIGHT_PRECISION
        st_bad, _, raw_bad = _http_req(
            self.port,
            "POST",
            "/api/image-studio/session/boot",
            json_body={"mode": "open_tab", "precision": "fp4_invalid"},
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertEqual(st_bad, 400)
        self.assertEqual(json.loads(raw_bad)["code"], "INVALID_WEIGHT_PRECISION")

    def test_04_jobs_auto_compile_auto_ratio_fail_fast_zero_gcs_writes_and_unclamped_refs(self) -> None:
        # 1) Auto-compile T2I with aspect_ratio_spec="auto" -> resolves 16:9 (2752x1536)
        st1, _, raw1 = _http_req(
            self.port,
            "POST",
            "/api/image-studio/jobs",
            json_body={
                "prompt": "steel observatory on basalt cliffs",
                "prompt_mode": "compiled",
                "auto_compile": True,
                "aspect_ratio_spec": "auto",
                "resolution_tier": "2k",
            },
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertEqual(st1, 200, raw1.decode("utf-8", "replace"))
        j1 = json.loads(raw1)["job"]
        self.assertEqual(j1["prompt_mode"], "compiled")
        self.assertEqual(j1["raw_prompt"], "steel observatory on basalt cliffs")
        self.assertIsNotNone(j1["compiled_prompt"])
        self.assertEqual(j1["aspect_ratio_spec"], "16:9")
        self.assertEqual((j1["width"], j1["height"]), (2752, 1536))

        # 2) Explicit operator ratio ALWAYS wins over compiler_ratio_suggestion
        st2, _, raw2 = _http_req(
            self.port,
            "POST",
            "/api/image-studio/jobs",
            json_body={
                "prompt": "steel observatory on basalt cliffs",
                "prompt_mode": "compiled",
                "auto_compile": True,
                "aspect_ratio_spec": "9:16",
                "resolution_tier": "2k",
            },
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertEqual(st2, 200)
        j2 = json.loads(raw2)["job"]
        self.assertEqual(j2["aspect_ratio_spec"], "9:16")
        self.assertEqual((j2["width"], j2["height"]), (1536, 2752))
        self.assertEqual(j2["compiler_ratio_suggestion"]["wh_ratio"], "16:9")

        # 3) Custom wh_ratio ("5:4" via gemini) with aspect_ratio_spec="auto" -> valid multiple-of-32 custom dims
        st3, _, raw3 = _http_req(
            self.port,
            "POST",
            "/api/image-studio/jobs",
            json_body={
                "prompt": "cobalt decanter",
                "prompt_mode": "compiled",
                "compiler_backend": "gemini",
                "aspect_ratio_spec": "auto",
                "resolution_tier": "1k",
            },
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertEqual(st3, 200, raw3.decode("utf-8", "replace"))
        j3 = json.loads(raw3)["job"]
        self.assertEqual(j3["aspect_ratio_spec"], "custom")
        self.assertEqual(j3["width"] % 32, 0)
        self.assertEqual(j3["height"] % 32, 0)

        # 4) Compiler failure in auto_compile -> fails fast 503 with ZERO GCS writes!
        keys_before_fail = set(self.gcs_state.objects.keys())
        self.agy_behavior["mode"] = "fail_unavailable"
        st_fail, _, raw_fail = _http_req(
            self.port,
            "POST",
            "/api/image-studio/jobs",
            json_body={
                "prompt": "must not silently fall back",
                "prompt_mode": "compiled",
                "auto_compile": True,
            },
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.agy_behavior["mode"] = "ok"
        self.assertEqual(st_fail, 503)
        self.assertEqual(json.loads(raw_fail)["code"], "AGY_UNAVAILABLE")
        self.assertEqual(set(self.gcs_state.objects.keys()), keys_before_fail)

        # 5) condition_resolution=0 (Native) AND condition_resolution=2048 with 5 references (NO N>=4 cap!)
        five_refs = [{"gcs_object_path": f"refs/people/ref_{i}.png"} for i in range(1, 6)]
        for cond_res, kv_dev, kv_dt in ((0, "cpu", "int8"), (2048, "off", "default")):
            st_m, _, raw_m = _http_req(
                self.port,
                "POST",
                "/api/image-studio/jobs",
                json_body={
                    "prompt": "Combine <image1> <image2> <image3> <image4> <image5> in a courtyard.",
                    "prompt_mode": "raw",
                    "references": five_refs,
                    "condition_resolution": cond_res,
                    "kv_cache_device": kv_dev,
                    "kv_cache_dtype": kv_dt,
                    "use_kv_cache": (kv_dev != "off"),
                },
                cookie=self.cookie,
                csrf=self.csrf,
            )
            self.assertEqual(st_m, 200, raw_m.decode("utf-8", "replace"))
            jm = json.loads(raw_m)["job"]
            self.assertEqual(jm["condition_resolution"], cond_res)
            self.assertEqual(jm["kv_cache_device"], kv_dev)
            self.assertEqual(jm["kv_cache_dtype"], kv_dt)
            self.assertEqual(jm["use_kv_cache"], kv_dev != "off")

        # 6) Contradictory use_kv_cache=True + kv_cache_device="off" fails fast 400
        st_kv_bad, _, raw_kv_bad = _http_req(
            self.port,
            "POST",
            "/api/image-studio/jobs",
            json_body={
                "prompt": "test kv contradiction",
                "kv_cache_device": "off",
                "use_kv_cache": True,
            },
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertEqual(st_kv_bad, 400)
        self.assertEqual(json.loads(raw_kv_bad)["code"], "INVALID_KV_CACHE_SETTING")

        # 7) Raw mode automatically attaches non-blocking advisory syntax_warnings
        st_rw, _, raw_rw = _http_req(
            self.port,
            "POST",
            "/api/image-studio/jobs",
            json_body={
                "prompt": "Place <image 1> beside <image 2> in 16:9",
                "prompt_mode": "raw",
                "references": five_refs[:2],
            },
            cookie=self.cookie,
            csrf=self.csrf,
        )
        self.assertEqual(st_rw, 200)
        jrw = json.loads(raw_rw)["job"]
        self.assertEqual(jrw["prompt"], "Place <image 1> beside <image 2> in 16:9")
        self.assertIn("SPACED_IMAGE_TAG", [w["code"] for w in jrw["syntax_warnings"]])

        # 8) Historical FS-037 job.json reads cleanly with normalized FS-040 defaults
        legacy_job = {
            "schema_version": "1.0",
            "job_id": "img_20261220_120000_legacy",
            "status": "completed",
            "model_id": "Qwen/Qwen-Image-2.1",
            "mode": "t2i",
            "prompt": "Legacy FS-037 prompt without compiled fields",
            "effective_prompt": "Legacy FS-037 prompt without compiled fields",
            "transparent_background": False,
            "references": [],
            "width": 2048,
            "height": 2048,
            "resolution_tier": "2k",
            "aspect_ratio_spec": "1:1",
            "condition_resolution": 1024,
            "num_inference_steps": 40,
            "true_cfg_scale": 1.0,
            "num_images_per_prompt": 1,
            "seed": 42,
            "use_kv_cache": True,
            "outputs": [],
            "created_at": "2026-12-20T12:00:00Z",
        }
        self.gcs_state.seed_json(
            "image_studio/jobs/img_20261220_120000_legacy/job.json",
            legacy_job,
        )
        st_get, _, raw_get = _http_req(
            self.port,
            "GET",
            "/api/image-studio/jobs/img_20261220_120000_legacy",
            cookie=self.cookie,
        )
        self.assertEqual(st_get, 200)
        jleg = json.loads(raw_get)["job"]
        self.assertEqual(jleg["prompt_mode"], "raw")
        self.assertEqual(jleg["raw_prompt"], legacy_job["prompt"])
        self.assertIsNone(jleg["compiled_prompt"])
        self.assertEqual(jleg["kv_cache_device"], "auto")

    def test_05_bundle_manifest_parity_mode_registry_and_ui_js_behavior(self) -> None:
        # 1) Runtime bundle manifest parity across platodoom/bundle.py and bin/platodoom.mjs
        repo_root = Path(__file__).resolve().parents[1]
        mjs_text = (repo_root / "bin" / "platodoom.mjs").read_text(encoding="utf-8")
        m_arr = re.search(r"const\s+RUNTIME_BUNDLE_MANIFEST\s*=\s*\[([\s\S]*?)\];", mjs_text)
        self.assertIsNotNone(m_arr)
        mjs_entries = re.findall(r'"([^"]+)"', m_arr.group(1))  # type: ignore[union-attr]
        py_entries = list(plato_bundle.RUNTIME_BUNDLE_MANIFEST)
        self.assertEqual(py_entries, mjs_entries, "RUNTIME_BUNDLE_MANIFEST drifted between bundle.py and platodoom.mjs!")
        self.assertIn("platodoom/image_prompt_compiler.py", py_entries)

        # 2) Mode registry ComfyUI metadata
        img_reg = FILMS_MODES_REGISTRY["image"]
        self.assertIn("ComfyUI", img_reg["workflow_engine"])
        self.assertEqual(img_reg["sampling_profile"]["sampler"], "euler")
        self.assertEqual(img_reg["sampling_profile"]["scheduler"], "simple")
        self.assertEqual(img_reg["sampling_profile"]["steps"], 40)

        # 3) HTML DOM markers + single valid JS script
        html = _render_studio_html("csrf-fs040-p2", 8765)
        new_markers = [
            'id="imgWeightPrecisionSelect"',
            'id="imgPromptModeGroup"',
            'id="imgPromptModeCompiledBtn"',
            'id="imgPromptModeRawBtn"',
            'id="imgLintBar"',
            'id="imgLintMessages"',
            'id="imgFixTagsBtn"',
            'id="imgCompilerBar"',
            'id="imgCompilePromptBtn"',
            'id="imgCompilerBackendSelect"',
            'id="imgCompilerBackendBadge"',
            'id="imgCompiledPreviewWrap"',
            'id="imgCompiledPromptInput"',
            'id="imgCompiledRatioChip"',
            'id="imgCompiledStaleBadge"',
            'value="0">Native (0',
            'id="imgKvCacheDeviceSelect"',
            'id="imgKvCacheDtypeSelect"',
            "img-job-prompts-disclosure",
        ]
        for marker in new_markers:
            self.assertIn(marker, html, f"Missing FS-040 Part 2 UI marker: {marker}")

        # Ensure retired N>=4 cap copy & stale 33.2 GB string are gone
        self.assertNotIn("capped at 1024 px for 4+ references", html)
        self.assertNotIn("Downloading Model (33.2 GB)", html)

        scripts = re.findall(r"<script[^>]*>([\s\S]*?)</script>", html)
        self.assertEqual(len(scripts), 1)
        js_src = scripts[0]

        # Extract pure helper functions and test directly in Node!
        def _extract_fn(name: str) -> str:
            idx = js_src.find(f"function {name}(")
            self.assertGreaterEqual(idx, 0, f"JS function {name} not found")
            brace_start = js_src.index("{", idx)
            depth = 0
            for pos in range(brace_start, len(js_src)):
                ch = js_src[pos]
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        return js_src[idx : pos + 1]
            raise AssertionError(f"Unclosed braces in JS function {name}")

        node_harness = "\n".join(
            [
                "const imgState = { jobs: [], activeJobId: null };",
                _extract_fn("parseImgConditionResolution"),
                _extract_fn("lintImgPromptClient"),
                _extract_fn("formatImgPrecisionLabel"),
                _extract_fn("formatImgSessionLabel"),
                "const assert = require('assert');",
                "assert.strictEqual(parseImgConditionResolution('0'), 0);",
                "assert.strictEqual(parseImgConditionResolution(0), 0);",
                "assert.strictEqual(parseImgConditionResolution('2048'), 2048);",
                "assert.strictEqual(parseImgConditionResolution(''), 1024);",
                "const l1 = lintImgPromptClient('Place <image 1> beside <image 2> in 16:9', 2);",
                "assert.strictEqual(l1.suggested_prompt, 'Place <image1> beside <image2> in 16:9');",
                "assert.ok(l1.warnings.some(w => w.code === 'SPACED_IMAGE_TAG'));",
                "assert.ok(l1.warnings.some(w => w.code === 'RATIO_OR_RES_IN_PROMPT'));",
                "const l2 = lintImgPromptClient('Put <image5> here', 2);",
                "assert.strictEqual(l2.valid, false);",
                "assert.ok(l2.warnings.some(w => w.code === 'OUT_OF_RANGE_IMAGE_TAG'));",
                "const pill = formatImgSessionLabel({ configured: true, effective_state: 'ready', session: { backend: 'comfyui', precision: 'bf16', gpu_name: 'NVIDIA L4', gpu_vram_gb: 22.03 } });",
                "assert.strictEqual(pill.text, 'ComfyUI · BF16 · NVIDIA L4 (22 GiB)');",
                "const dl = formatImgSessionLabel({ configured: true, effective_state: 'downloading_model', session: { backend: 'comfyui', precision: 'int8_convrot' } });",
                "assert.strictEqual(dl.text, 'Downloading Weights (INT8 · 16.1 GiB)');",
                "console.log('JS_BEHAVIOR_OK');",
            ]
        )
        proc = subprocess.run(["node", "-e", node_harness], capture_output=True, text=True, timeout=10)
        self.assertEqual(proc.returncode, 0, f"Node JS behavior check failed:\n{proc.stderr}")
        self.assertIn("JS_BEHAVIOR_OK", proc.stdout)


if __name__ == "__main__":
    unittest.main()
