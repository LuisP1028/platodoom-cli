"""
Unit & Integration Contract Suite for Qwen4 CLI, Pre-Boot `Vision? [y/N]:` Prompt,
Session Lifecycle, Warm-GPU Vision State, and `omp` 1M Context Propagation
(`functional_specification_006.md`).

Owned exclusively by `architecture-implementer`.
Compatible with both `python3 -m unittest` and `pytest`.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict, List, Optional
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from platodoom import cli as plato_cli
from platodoom import repl as plato_repl
from platodoom import session as plato_session
from scripts import omp_qwen_adapter


def _contract_qwen4_entries() -> Dict[str, Dict[str, Any]]:
    """Contract-exact Qwen4 catalog entries for pre-merge worktree isolation."""
    return {
        "qwen4-35b-official": {
            "alias": "qwen4-35b-official",
            "family": "qwen",
            "model_type": "qwen4_moe",
            "architecture": "Qwen4MoeForConditionalGeneration",
            "hf_repo_id": "Qwen/Qwen4-35B-A3B-FP8",
            "weights_gb": 39.7,
            "gpu_resident_weights_gb": 39.7,
            "ple_host_ram_gb": 20.5,
            "host_ram_ple_gb": 20.5,
            "min_vram_gb": 44.0,
            "preferred_gpu": "H100",
            "supported_hardware_tiers": ["G4", "H100", "A100-80GB"],
            "compatible_gpus": ["G4", "H100", "A100-80GB"],
            "vision_capable": True,
            "supports_vision": True,
            "max_model_len": 1048576,
            "max_model_len_a100": 1048576,
            "ple_offload": True,
            "stop_token_ids": [248046, 248044],
        },
        "qwen4-cyberfrost-35b": {
            "alias": "qwen4-cyberfrost-35b",
            "family": "qwen",
            "model_type": "qwen4_moe",
            "architecture": "Qwen4MoeForConditionalGeneration",
            "hf_repo_id": "Blackfrost-AI/Cyber-Frost-35B-FP8",
            "weights_gb": 36.0,
            "gpu_resident_weights_gb": 36.0,
            "ple_host_ram_gb": 20.5,
            "host_ram_ple_gb": 20.5,
            "min_vram_gb": 40.5,
            "preferred_gpu": "H100",
            "supported_hardware_tiers": ["G4", "H100", "A100-80GB"],
            "compatible_gpus": ["G4", "H100", "A100-80GB"],
            "vision_capable": True,
            "supports_vision": True,
            "max_model_len": 1048576,
            "max_model_len_a100": 1048576,
            "ple_offload": True,
            "stop_token_ids": [248046, 248044],
        },
        "qwen4-obliteratus-35b": {
            "alias": "qwen4-obliteratus-35b",
            "family": "qwen",
            "model_type": "qwen4_moe",
            "architecture": "Qwen4MoeForConditionalGeneration",
            "hf_repo_id": "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED",
            "weights_gb": 72.0,
            "gpu_resident_weights_gb": 72.0,
            "ple_host_ram_gb": 41.0,
            "host_ram_ple_gb": 41.0,
            "min_vram_gb": 78.5,
            "preferred_gpu": "G4",
            "supported_hardware_tiers": ["G4"],
            "compatible_gpus": ["G4"],
            "vision_capable": True,
            "supports_vision": True,
            "max_model_len": 1048576,
            "max_model_len_a100": 1048576,
            "ple_offload": True,
            "stop_token_ids": [248046, 248044],
        },
    }


def _make_fake_http_response(payload: Any, *, content_type: str = "application/json") -> Any:
    raw = payload.encode("utf-8") if isinstance(payload, str) else json.dumps(payload).encode("utf-8")
    bio = io.BytesIO(raw)

    class _FakeResp:
        def __init__(self) -> None:
            self.headers = {"Content-Type": content_type}
            self.status = 200

        def read(self, n: int = -1) -> bytes:
            return bio.read(n)

        def readline(self) -> bytes:
            return bio.readline()

        def __enter__(self) -> "_FakeResp":
            return self

        def __exit__(self, *_args: Any) -> None:
            return None

    return _FakeResp()


class TestCliFlagsAndModelsOutput(unittest.TestCase):
    def test_vision_cli_flags_default_none_and_mutually_exclusive(self) -> None:
        parser = plato_cli.build_arg_parser()
        args_default = parser.parse_args([])
        self.assertIsNone(args_default.enable_vision)

        args_on = parser.parse_args(["--vision"])
        self.assertIs(args_on.enable_vision, True)

        args_off = parser.parse_args(["--no-vision"])
        self.assertIs(args_off.enable_vision, False)

        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                parser.parse_args(["--vision", "--no-vision"])

    def test_models_table_and_json_render_qwen4_repos_weights_and_ple(self) -> None:
        from platodoom import catalog as plato_catalog

        base_cat = plato_catalog.get_merged_model_catalog()
        merged_cat = dict(base_cat)
        for k, v in _contract_qwen4_entries().items():
            merged_cat.setdefault(k, v)
        priority_list = list(plato_catalog.PRIORITY_TEXT_MODELS)
        for qk in _contract_qwen4_entries():
            if qk not in priority_list:
                priority_list.append(qk)

        with (
            mock.patch.object(plato_catalog, "get_merged_model_catalog", return_value=merged_cat),
            mock.patch.object(plato_catalog, "PRIORITY_TEXT_MODELS", tuple(priority_list)),
        ):
            buf_json = io.StringIO()
            with contextlib.redirect_stdout(buf_json):
                rc_json = plato_cli.main(["models", "--json"])
            self.assertEqual(rc_json, 0)
            data = json.loads(buf_json.getvalue())
            self.assertEqual(data["default_model"], "qwen3.8-27b")
            for alias, exp in _contract_qwen4_entries().items():
                self.assertIn(alias, data["catalog"])
                self.assertEqual(data["catalog"][alias]["hf_repo_id"], exp["hf_repo_id"])
                self.assertEqual(data["catalog"][alias]["ple_host_ram_gb"], exp["ple_host_ram_gb"])

            buf_tbl = io.StringIO()
            with contextlib.redirect_stdout(buf_tbl):
                rc_tbl = plato_cli.main(["models"])
            self.assertEqual(rc_tbl, 0)
            tbl_txt = buf_tbl.getvalue()
            self.assertIn("qwen4-35b-official", tbl_txt)
            self.assertIn("Qwen/Qwen4-35B-A3B-FP8", tbl_txt)
            self.assertIn("39.7G", tbl_txt)
            self.assertIn("20.5G PLE", tbl_txt)
            self.assertIn("qwen4-cyberfrost-35b", tbl_txt)
            self.assertIn("Blackfrost-AI/Cyber-Frost-35B-FP8", tbl_txt)
            self.assertIn("36.0G", tbl_txt)
            self.assertIn("qwen4-obliteratus-35b", tbl_txt)
            self.assertIn("OBLITERATUS/Qwen4-35B-A3B-OBLITERATED", tbl_txt)
            self.assertIn("72.0G", tbl_txt)
            self.assertIn("41.0G PLE", tbl_txt)

            # Model selection screen shows only Qwen family models with no Auxiliary Image Models divider
            self.assertNotIn("Auxiliary Image Models", tbl_txt)
            for excluded in (
                "r1-14b",
                "r1-32b",
                "r1-7b",
                "deepseek-v2-lite",
                "flux-klein-4b",
                "flux-klein-9b",
                "z-image-turbo",
            ):
                self.assertNotIn(excluded, tbl_txt)

        # Primary menu is Qwen-only with qwen3.8-27b as [1] default
        self.assertEqual(plato_repl.PRIMARY_MENU_MODELS[0], "qwen3.8-27b")
        for alias in plato_repl.PRIMARY_MENU_MODELS:
            self.assertTrue(alias.startswith("qwen"), f"Unexpected non-Qwen primary menu alias: {alias}")


class TestPrebootVisionPromptLogic(unittest.TestCase):
    VISION_MODELS = (
        "qwen-9b",
        "qwen-27b",
        "qwen3.8-27b",
        "qwen-35b-moe",
        "qwen-122b-moe",
        "qwen4-35b-official",
        "qwen4-cyberfrost-35b",
        "qwen4-obliteratus-35b",
    )
    NON_VISION_MODELS = (
        "r1-7b",
        "r1-14b",
        "r1-32b",
        "qwen-4b",
        "qwen-8b",
        "qwen-14b",
        "qwen-30b-moe",
        "qwen-coder-30b-moe",
        "deepseek-v2-lite",
        "flux-klein-4b",
        "flux-klein-9b",
        "z-image-turbo",
    )

    def test_should_prompt_universal_across_all_vision_models_and_skips_correctly(self) -> None:
        for m in self.VISION_MODELS:
            self.assertTrue(
                plato_repl.should_prompt_preboot_vision(
                    model_alias=m,
                    explicit_vision=None,
                    is_tty=True,
                ),
                f"Expected Vision? prompt for vision-capable model {m}",
            )
            # Precision suffix should also resolve cleanly
            self.assertTrue(
                plato_repl.should_prompt_preboot_vision(
                    model_alias=f"{m}@FP8",
                    explicit_vision=None,
                    is_tty=True,
                ),
                f"Expected Vision? prompt for {m}@FP8",
            )

        for m in self.NON_VISION_MODELS:
            self.assertFalse(
                plato_repl.should_prompt_preboot_vision(
                    model_alias=m,
                    explicit_vision=None,
                    is_tty=True,
                ),
                f"Expected Vision? prompt skipped for non-vision model {m}",
            )

        # Auto-skip matrix
        skip_cases = [
            {"explicit_vision": True},
            {"explicit_vision": False},
            {"is_tty": False},
            {"non_interactive": True},
            {"as_json": True},
            {"dry_run": True},
            {"no_colab": True},
            {"has_explicit_endpoint": True},
            {"warm_attached": True},
        ]
        for overrides in skip_cases:
            kwargs: Dict[str, Any] = {
                "model_alias": "qwen4-35b-official",
                "explicit_vision": None,
                "is_tty": True,
            }
            kwargs.update(overrides)
            self.assertFalse(
                plato_repl.should_prompt_preboot_vision(**kwargs),
                f"Expected skip for {overrides}",
            )

    def test_prompt_preboot_vision_choice_inputs_reprompt_and_cancel(self) -> None:
        for raw, expected in [("", False), ("  ", False), ("n", False), ("No", False), ("y", True), ("YES", True)]:
            out_lines: List[str] = []
            res = plato_repl.prompt_preboot_vision_choice(
                model_alias="qwen3.8-27b",
                input_fn=lambda _p, val=raw: val,
                output_fn=out_lines.append,
            )
            self.assertIs(res, expected)
            self.assertEqual(out_lines, [])

        # Invalid input re-prompts cleanly
        seq = iter(["maybe", "2", "y"])
        hints: List[str] = []
        res_reprompt = plato_repl.prompt_preboot_vision_choice(
            model_alias="qwen4-35b-official",
            input_fn=lambda _p: next(seq),
            output_fn=hints.append,
        )
        self.assertIs(res_reprompt, True)
        self.assertEqual(hints, ["Please enter y or n (Enter for No)", "Please enter y or n (Enter for No)"])

        # Ctrl+C and EOF propagate cleanly
        with self.assertRaises(KeyboardInterrupt):
            plato_repl.prompt_preboot_vision_choice(
                model_alias="qwen4-35b-official",
                input_fn=lambda _p: "\x03",
            )
        with self.assertRaises(EOFError):
            plato_repl.prompt_preboot_vision_choice(
                model_alias="qwen4-35b-official",
                input_fn=lambda _p: "\x04",
            )


class TestCliAndReplEndToEndVisionFlow(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.plato_home = Path(self.tmp_dir.name) / "platodoom_home"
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

    def test_cli_main_does_not_prompt_vision_on_bootup_and_respects_explicit_flags(self) -> None:
        captured_sessions: List[plato_session.PlatoSession] = []

        def _fake_repl(sess: plato_session.PlatoSession, **_kw: Any) -> int:
            captured_sessions.append(sess)
            return 0

        # Bare boot (`platodoom`) and explicit model boot (`platodoom -m ...`) must NOT prompt Vision? on startup
        for argv_case in ([], ["-m", "qwen4-35b-official"], ["-m", "qwen3.8-27b"]):
            captured_sessions.clear()
            with (
                mock.patch.object(Path, "cwd", return_value=self.ws_dir),
                mock.patch("sys.stdin.isatty", return_value=True),
                mock.patch("platodoom.onboarding.should_run_first_run_onboarding", return_value=False),
                mock.patch.object(plato_session.PlatoSession, "try_attach_warm_endpoint", return_value=None),
                mock.patch("platodoom.repl.prompt_preboot_vision_choice") as prompt_mock,
                mock.patch("platodoom.repl.run_interactive_repl", side_effect=_fake_repl),
            ):
                rc = plato_cli.main(argv_case)
            self.assertEqual(rc, 0)
            self.assertEqual(len(captured_sessions), 1)
            self.assertIsNone(captured_sessions[0].enable_vision)
            prompt_mock.assert_not_called()

        # Explicit --vision / --no-vision CLI flags still propagate without prompting
        for flag, expected in (("--vision", True), ("--no-vision", False)):
            captured_sessions.clear()
            with (
                mock.patch.object(Path, "cwd", return_value=self.ws_dir),
                mock.patch("sys.stdin.isatty", return_value=True),
                mock.patch("platodoom.onboarding.should_run_first_run_onboarding", return_value=False),
                mock.patch.object(plato_session.PlatoSession, "try_attach_warm_endpoint", return_value=None),
                mock.patch("platodoom.repl.prompt_preboot_vision_choice") as prompt_mock,
                mock.patch("platodoom.repl.run_interactive_repl", side_effect=_fake_repl),
            ):
                rc = plato_cli.main(["-m", "qwen4-35b-official", flag])
            self.assertEqual(rc, 0)
            self.assertIs(captured_sessions[0].enable_vision, expected)
            prompt_mock.assert_not_called()

    def test_repl_interactive_model_menu_shows_only_qwen_and_prompts_vision_on_selection(self) -> None:
        sess = plato_session.PlatoSession(
            model_alias="qwen3.8-27b",
            workspace_dir=self.ws_dir,
            auto_attach_warm=False,
            no_colab=False,
        )
        # Interactive `/model` menu -> pick `[2]` (qwen4-35b-official) -> Vision? [y/N]: y -> /exit
        inputs_menu = iter(["/model", "2", "y", "/exit"])
        out_menu: List[str] = []
        switch_calls: List[Dict[str, Any]] = []

        def _fake_switch(new_alias: str, **kwargs: Any) -> Dict[str, Any]:
            switch_calls.append({"new_alias": new_alias, **kwargs})
            sess.active_model = new_alias
            sess.enable_vision = kwargs.get("enable_vision")
            return {
                "ok": True,
                "previous_model": "qwen3.8-27b",
                "active_model": new_alias,
                "hf_repo_id": "Qwen/Qwen4-35B-A3B-FP8",
                "transition_mode": "tier_transition",
                "gpu_tier": "H100",
                "messages_preserved": len(sess.messages),
                "enable_vision": sess.enable_vision,
            }

        with mock.patch.object(sess, "switch_model", side_effect=_fake_switch):
            rc = plato_repl.run_interactive_repl(
                sess,
                input_fn=lambda _p: next(inputs_menu),
                output_fn=out_menu.append,
            )
        self.assertEqual(rc, 0)
        rendered = "\n".join(out_menu)
        self.assertIn("qwen4-35b-official", rendered)
        self.assertNotIn("Auxiliary Image Models", rendered)
        for excluded in ("r1-14b", "r1-32b", "r1-7b", "deepseek-v2-lite", "flux-klein-4b", "z-image-turbo"):
            self.assertNotIn(excluded, rendered)
        self.assertEqual(len(switch_calls), 1)
        self.assertEqual(switch_calls[0]["new_alias"], "qwen4-35b-official")
        self.assertIs(switch_calls[0]["enable_vision"], True)

    def test_cli_main_skips_prompt_for_non_tty_oneshot_flags_and_warm_attach(self) -> None:
        # 1. Explicit --no-vision skips prompt
        with (
            mock.patch.object(Path, "cwd", return_value=self.ws_dir),
            mock.patch("sys.stdin.isatty", return_value=True),
            mock.patch("platodoom.onboarding.should_run_first_run_onboarding", return_value=False),
            mock.patch.object(plato_session.PlatoSession, "try_attach_warm_endpoint", return_value=None),
            mock.patch("platodoom.repl.prompt_preboot_vision_choice") as prompt_mock,
            mock.patch("platodoom.repl.run_interactive_repl", return_value=0),
        ):
            rc = plato_cli.main(["-m", "qwen4-35b-official", "--no-vision"])
        self.assertEqual(rc, 0)
        prompt_mock.assert_not_called()

        # 2. Text-only model skips prompt
        with (
            mock.patch.object(Path, "cwd", return_value=self.ws_dir),
            mock.patch("sys.stdin.isatty", return_value=True),
            mock.patch("platodoom.onboarding.should_run_first_run_onboarding", return_value=False),
            mock.patch.object(plato_session.PlatoSession, "try_attach_warm_endpoint", return_value=None),
            mock.patch("platodoom.repl.prompt_preboot_vision_choice") as prompt_mock,
            mock.patch("platodoom.repl.run_interactive_repl", return_value=0),
        ):
            rc = plato_cli.main(["-m", "r1-14b"])
        self.assertEqual(rc, 0)
        prompt_mock.assert_not_called()

        # 3. Non-TTY stdin skips prompt
        with (
            mock.patch.object(Path, "cwd", return_value=self.ws_dir),
            mock.patch("sys.stdin.isatty", return_value=False),
            mock.patch.object(plato_session.PlatoSession, "try_attach_warm_endpoint", return_value=None),
            mock.patch("platodoom.repl.prompt_preboot_vision_choice") as prompt_mock,
            mock.patch("platodoom.repl.run_interactive_repl", return_value=0),
        ):
            rc = plato_cli.main(["-m", "qwen4-35b-official"])
        self.assertEqual(rc, 0)
        prompt_mock.assert_not_called()

        # 4. Warm attach skips prompt and inherits warm vision state; --vision fails fast if text-only
        warm_probe = {
            "online": True,
            "ok": True,
            "models": ["qwen4-35b-official"],
            "model_details": {
                "qwen4-35b-official": {
                    "id": "qwen4-35b-official",
                    "max_model_len": 1048576,
                    "vision": False,
                    "input_modalities": ["text"],
                }
            },
        }
        warm_cand = {
            "endpoint_url": "https://warm-qwen4.trycloudflare.com/v1",
            "bearer_token": "sk-warm-tok",
            "gpu_tier": "H100",
            "vram_total_gb": 80.0,
            "session_slug": "platodoom-chat-owner1",
            "_registry_source": "standby",
        }
        warm_discovery = {"match_type": "exact_model_loaded", "candidate": warm_cand, "probe": warm_probe}

        with (
            mock.patch.object(Path, "cwd", return_value=self.ws_dir),
            mock.patch("sys.stdin.isatty", return_value=True),
            mock.patch("platodoom.onboarding.should_run_first_run_onboarding", return_value=False),
            mock.patch.object(plato_session, "discover_warm_colab_endpoints", return_value=warm_discovery),
            mock.patch.object(plato_session, "inspect_endpoint_leases", return_value={"status": "active", "owner_session_slug": "platodoom-chat-owner1"}),
            mock.patch.object(plato_session, "acquire_lease", return_value={"ok": True}),
            mock.patch("platodoom.repl.prompt_preboot_vision_choice") as prompt_mock,
            mock.patch("platodoom.repl.run_interactive_repl", return_value=0),
        ):
            # Without --vision: attaches cleanly and inherits vision=False
            rc_warm = plato_cli.main(["-m", "qwen4-35b-official"])
            self.assertEqual(rc_warm, 0)
            prompt_mock.assert_not_called()

            # With --vision against text-only warm GPU: fails fast with exit code 1
            err_buf = io.StringIO()
            with contextlib.redirect_stderr(err_buf):
                rc_mismatch = plato_cli.main(["-m", "qwen4-35b-official", "--vision"])
            self.assertEqual(rc_mismatch, 1)
            self.assertIn("text-only", err_buf.getvalue())

    def test_repl_model_command_prompts_vision_and_aborts_cleanly_on_cancel(self) -> None:
        sess = plato_session.PlatoSession(
            model_alias="r1-14b",
            workspace_dir=self.ws_dir,
            auto_attach_warm=False,
            no_colab=False,
        )
        sess.endpoint_url = "https://mock-h100.trycloudflare.com/v1"
        sess.gpu_tier = "H100"
        sess.vram_total_gb = 80.0
        sess.warm_vision_enabled = False

        # Cancel during Vision? prompt preserves active model r1-14b
        inputs_cancel = iter(["/model qwen4-35b-official", "\x03", "/exit"])
        out_cancel: List[str] = []
        with mock.patch.object(sess, "handle_slash_command", wraps=sess.handle_slash_command) as slash_spy:
            rc = plato_repl.run_interactive_repl(
                sess,
                input_fn=lambda _p: next(inputs_cancel),
                output_fn=out_cancel.append,
            )
        self.assertEqual(rc, 0)
        self.assertEqual(sess.active_model, "r1-14b")
        # Only /exit should have reached handle_slash_command
        called_cmds = [c.args[0] for c in slash_spy.call_args_list]
        self.assertEqual(called_cmds, ["/exit"])

        # Confirming 'y' propagates enable_vision=True into /model switch_model
        inputs_yes = iter(["/model qwen4-35b-official", "y", "/exit"])
        out_yes: List[str] = []
        switch_calls: List[Dict[str, Any]] = []

        def _fake_switch(new_alias: str, **kwargs: Any) -> Dict[str, Any]:
            switch_calls.append({"new_alias": new_alias, **kwargs})
            sess.active_model = new_alias
            sess.enable_vision = kwargs.get("enable_vision")
            sess.warm_vision_enabled = kwargs.get("enable_vision")
            return {
                "ok": True,
                "previous_model": "r1-14b",
                "active_model": new_alias,
                "hf_repo_id": "Qwen/Qwen4-35B-A3B-FP8",
                "transition_mode": "hot_swap",
                "gpu_tier": "H100",
                "messages_preserved": len(sess.messages),
                "enable_vision": sess.enable_vision,
            }

        with mock.patch.object(sess, "switch_model", side_effect=_fake_switch):
            rc2 = plato_repl.run_interactive_repl(
                sess,
                input_fn=lambda _p: next(inputs_yes),
                output_fn=out_yes.append,
            )
        self.assertEqual(rc2, 0)
        self.assertEqual(len(switch_calls), 1)
        self.assertEqual(switch_calls[0]["new_alias"], "qwen4-35b-official")
        self.assertIs(switch_calls[0]["enable_vision"], True)

        # Co-resident stack switch skips Vision? prompt
        sess.active_stack = {
            "stack_preset": "custom",
            "model_count": 2,
            "models": [{"alias": "qwen4-35b-official"}, {"alias": "qwen-9b"}],
        }
        self.assertFalse(sess.will_model_switch_require_boot_or_reload("qwen-9b"))


class TestSessionQwen4LifecycleAndOmpContext(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.plato_home = Path(self.tmp_dir.name) / "platodoom_home"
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

    def test_qwen4_family_classification_and_session_1m_context(self) -> None:
        for ident in (
            "qwen4-35b-official",
            "qwen4-cyberfrost-35b",
            "qwen4-obliteratus-35b",
            "Qwen/Qwen4-35B-A3B-FP8",
            "Blackfrost-AI/Cyber-Frost-35B-NVFP4",
            "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED",
        ):
            fam = plato_session._fallback_classify_family(ident)
            self.assertEqual(fam["architecture_family"], "qwen4_moe")
            self.assertEqual(fam["architecture"], "Qwen4MoeForConditionalGeneration")
            self.assertTrue(fam["is_qwen4_family"])
            self.assertFalse(fam["is_qwen35_family"])
            self.assertEqual(fam["vocab_size"], 248320)
            self.assertEqual(fam["template_family"], "qwen3_chatml")
            self.assertEqual(fam["eos_token_ids"], [248046, 248044])

        # Session inherits live 1M max_model_len and vision state on warm attach + welcome + /status
        sess = plato_session.PlatoSession(
            model_alias="qwen4-35b-official",
            gpu_tier="H100",
            workspace_dir=self.ws_dir,
            auto_attach_warm=False,
            no_colab=True,
            enable_vision=True,
        )
        probe_1m_vlm = {
            "online": True,
            "ok": True,
            "models": ["qwen4-35b-official"],
            "model_details": {
                "qwen4-35b-official": {
                    "id": "qwen4-35b-official",
                    "max_model_len": 1048576,
                    "vision": True,
                    "input_modalities": ["text", "image"],
                }
            },
        }
        with (
            mock.patch.object(plato_session, "inspect_endpoint_leases", return_value={"status": "active", "owner_session_slug": "owner-s"}),
            mock.patch.object(plato_session, "acquire_lease", return_value={"ok": True}),
        ):
            sess._adopt_warm_endpoint_record(
                {"endpoint_url": "https://qwen4-live.trycloudflare.com/v1", "gpu_tier": "H100", "vram_total_gb": 80.0},
                probe=probe_1m_vlm,
                save=True,
                role="borrower",
                acquire=True,
            )
        self.assertEqual(sess.max_model_len, 1048576)
        self.assertIs(sess.warm_vision_enabled, True)
        welcome_txt = plato_repl.render_compact_top_left_welcome(sess)
        self.assertIn("Vision: ON", welcome_txt)
        status_res = sess.handle_slash_command("/status")
        self.assertIn("Vision: ON", status_res["output"])
        self.assertEqual(status_res["max_model_len"], 1048576)

    def test_ensure_endpoint_and_switch_model_propagate_enable_vision(self) -> None:
        sess = plato_session.PlatoSession(
            model_alias="qwen4-35b-official",
            gpu_tier="H100",
            workspace_dir=self.ws_dir,
            auto_attach_warm=False,
            enable_vision=True,
        )
        captured_calls: List[Dict[str, Any]] = []

        def _fake_ensure(**kwargs: Any) -> Dict[str, Any]:
            captured_calls.append(dict(kwargs))
            return {
                "endpoint_url": "https://qwen4-boot.trycloudflare.com/v1",
                "bearer_token": "sk-boot-tok",
                "gpu_tier": "H100",
                "vram_total_gb": 80.0,
                "gpu_role": "owner",
                "vision": True,
                "max_model_len": 1048576,
            }

        # Wrap signature so ensure_endpoint forwards enable_vision even in pre-merge worktree
        def _fake_ensure_sig(
            *,
            enable_vision: Optional[bool] = None,
            **kwargs: Any,
        ) -> Dict[str, Any]:
            return _fake_ensure(enable_vision=enable_vision, **kwargs)

        with (
            mock.patch.object(plato_session, "ensure_colab_serving_endpoint", side_effect=_fake_ensure_sig),
            mock.patch.object(plato_session, "acquire_lease", return_value={"ok": True}),
        ):
            sess.ensure_endpoint(auto_provision=True, headless_launch=True)

        self.assertEqual(len(captured_calls), 1)
        self.assertIs(captured_calls[0]["enable_vision"], True)
        self.assertIs(sess.warm_vision_enabled, True)
        self.assertEqual(sess.max_model_len, 1048576)

        # Now test /model hot-swap sending enable_vision=False into /internal/switch-model
        seen_switch_payloads: List[Dict[str, Any]] = []

        def _fake_http(req: Any, timeout: float = 30.0) -> Any:
            seen_switch_payloads.append(json.loads(req.data.decode("utf-8")))
            return _make_fake_http_response({"ok": True, "active_model": "qwen4-cyberfrost-35b", "vision": False})

        post_probe_voff = {
            "online": True,
            "ok": True,
            "models": ["qwen4-cyberfrost-35b"],
            "model_details": {
                "qwen4-cyberfrost-35b": {
                    "id": "qwen4-cyberfrost-35b",
                    "max_model_len": 1048576,
                    "vision": False,
                    "input_modalities": ["text"],
                }
            },
        }
        with (
            mock.patch.object(plato_session, "inspect_endpoint_leases", return_value={"other_active_leases": []}),
            mock.patch.object(plato_session, "_open_session_http_request", side_effect=_fake_http),
            mock.patch.object(plato_session, "probe_colab_qwen_endpoint", return_value=post_probe_voff),
            mock.patch.object(plato_session, "heartbeat_lease", return_value={"ok": True}),
        ):
            sw = sess.switch_model("qwen4-cyberfrost-35b", enable_vision=False)

        self.assertEqual(len(seen_switch_payloads), 1)
        self.assertIs(seen_switch_payloads[0]["enable_vision"], False)
        self.assertIs(sw["enable_vision"], False)
        self.assertIs(sw["warm_vision_enabled"], False)
        self.assertEqual(sw["max_model_len"], 1048576)

    def test_run_turn_handles_reasoning_effort_and_streaming_deltas(self) -> None:
        import http.server
        import socketserver
        import threading

        seen_payloads: List[Dict[str, Any]] = []

        class _MockOaiHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args: Any) -> None:
                pass

            def do_GET(self) -> None:
                if self.path.endswith("/models"):
                    body = json.dumps(
                        {
                            "object": "list",
                            "data": [
                                {
                                    "id": "qwen4-35b-official",
                                    "object": "model",
                                    "model_type": "qwen4_moe",
                                    "max_model_len": 1048576,
                                    "reasoning": True,
                                }
                            ],
                        }
                    ).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                else:
                    self.send_response(404)
                    self.end_headers()

            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length", "0"))
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
                seen_payloads.append(payload)
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                chunks = [
                    'data: {"id":"c1","object":"chat.completion.chunk","model":"qwen4-35b-official","choices":[{"index":0,"delta":{"role":"assistant","reasoning_content":"Thinking..."}}]}\n\n',
                    'data: {"id":"c1","object":"chat.completion.chunk","model":"qwen4-35b-official","choices":[{"index":0,"delta":{"content":"Answer ready."},"finish_reason":"stop"}]}\n\n',
                    "data: [DONE]\n\n",
                ]
                for c in chunks:
                    self.wfile.write(c.encode("utf-8"))
                    self.wfile.flush()

        httpd = socketserver.TCPServer(("127.0.0.1", 0), _MockOaiHandler)
        port = httpd.server_address[1]
        srv_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        srv_thread.start()
        self.addCleanup(httpd.shutdown)
        self.addCleanup(httpd.server_close)

        agent_dir = Path(self.tmp_dir.name) / "omp_agent"
        agent_dir.mkdir(parents=True, exist_ok=True)
        with mock.patch.dict(os.environ, {"PI_CODING_AGENT_DIR": str(agent_dir)}, clear=False):
            sess = plato_session.PlatoSession(
                model_alias="qwen4-35b-official",
                gpu_tier="H100",
                access_mode="full-access",
                workspace_dir=self.ws_dir,
                endpoint_url=f"http://127.0.0.1:{port}/v1",
                auto_attach_warm=False,
                no_colab=True,
            )
            events: List[Dict[str, Any]] = []
            res = sess.run_turn(
                "Explain Qwen4 hybrid attention.",
                stream_callback=events.append,
                sampling_kwargs={"reasoning_effort": "high"},
                use_cache=False,
            )

        self.assertTrue(res["ok"], res.get("error"))
        self.assertEqual(res["response"], "Answer ready.")
        self.assertEqual(res["reasoning_content"], "Thinking...")
        self.assertGreaterEqual(len(seen_payloads), 1)
        self.assertEqual(seen_payloads[0].get("chat_template_kwargs", {}).get("enable_thinking"), True)
        self.assertTrue(any(ev.get("type") == "reasoning_delta" and "Thinking..." in str(ev.get("content")) for ev in events))
        self.assertTrue(any(ev.get("type") == "token_delta" and "Answer ready." in str(ev.get("content")) for ev in events))

    def test_omp_adapter_propagates_1m_context_and_qwen4_compat(self) -> None:
        reg = omp_qwen_adapter.resolve_omp_model_registration(
            "qwen4-35b-official",
            base_url="https://qwen4-live.trycloudflare.com/v1",
            live_model_record={
                "id": "qwen4-35b-official",
                "model_type": "qwen4_moe",
                "max_model_len": 1048576,
                "vision": True,
                "input_modalities": ["text", "image"],
                "reasoning": True,
            },
            gpu_tier="H100",
        )
        self.assertEqual(reg["contextWindow"], 1048576)
        self.assertEqual(reg["family"], "qwen4_moe")
        self.assertTrue(reg["reasoning"])
        self.assertEqual(reg["input"], ["text", "image"])
        self.assertEqual(reg["compat"]["streamMarkupHealingPattern"], "qwen")
        self.assertEqual(reg["compat"]["thinkingFormat"], "qwen-chat-template")

        # Even when live_model_record omits max_model_len, qwen4_moe defaults to 1,048,576 (never clamped to 16K/32K)
        reg_default = omp_qwen_adapter.resolve_omp_model_registration(
            "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED",
            base_url="https://qwen4-g4.trycloudflare.com/v1",
            live_model_record={"id": "OBLITERATUS/Qwen4-35B-A3B-OBLITERATED", "model_type": "qwen4_moe"},
            gpu_tier="G4",
        )
        self.assertEqual(reg_default["contextWindow"], 1048576)


if __name__ == "__main__":
    unittest.main()
