#!/usr/bin/env python3
"""Offline unit tests for Qwen4 Splash profiles, runtime helpers, and suite CLI."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
BENCHMARK_DIR = REPO_ROOT / "scripts" / "benchmark"
if str(BENCHMARK_DIR) not in sys.path:
    sys.path.insert(0, str(BENCHMARK_DIR))

import qwen4_runtime  # noqa: E402

CONFIG_PATH = REPO_ROOT / "configs" / "mlx_speedbench_profiles.json"
SUITE_CLI = BENCHMARK_DIR / "qwen4_suite.py"


class TestQwen4ProfilesAndRuntime(unittest.TestCase):
    def test_profiles_json_valid_and_three_qwen4_profiles_load(self) -> None:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        self.assertEqual(data["updated_at"], "2026-12-14")
        self.assertEqual(
            data["env_defaults"]["MODEL_LIBRARY_ROOT"],
            "~/.cache/local-llm-models",
        )
        for key in (
            "qwen4-splash-q4",
            "qwen4-splash-unsloth-radix",
            "qwen4-splash-unsloth-inco",
        ):
            prof = qwen4_runtime.load_qwen4_profile(
                key, config_path=CONFIG_PATH, model_library_root="/tmp/fake-hf"
            )
            self.assertEqual(prof["profile_name"], key)
            self.assertIn("cohort", prof)
            self.assertTrue(prof["cohort"])
            self.assertIn("source", prof)
            self.assertIn("repo", prof["source"])
            self.assertIn("revision", prof["source"])
            self.assertIn("draft_repo", prof["source"])
            self.assertIn("draft_revision", prof["source"])
            self.assertIn("native_sampler", prof)
            cmd_str = " ".join(prof["server_launch"]["command"])
            self.assertIn("/tmp/fake-hf/", cmd_str)
            self.assertNotIn("${MODEL_LIBRARY_ROOT}", cmd_str)

    def test_build_qwen4_report_compatibility(self) -> None:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        self.assertIn("qwen4-splash-q4", data["models"])
        q4 = data["models"]["qwen4-splash-q4"]
        src = q4.get("source", {})
        self.assertEqual(src.get("repo"), "mlx-community/Qwen4-35B-A3B-oQ4e-mtp")
        self.assertEqual(
            src.get("revision"), "b2ba2a33a33b9885ec2795ad418bcf54735499d1"
        )
        self.assertEqual(src.get("draft_repo"), "RadixArk/Qwen4-35B-A3B-Dflash2")
        self.assertEqual(
            src.get("draft_revision"), "162f0a55c9d0649a91eaf7d4514df15f6c5c95c8"
        )

    def test_no_splash_view_and_q4_no_offline(self) -> None:
        raw = CONFIG_PATH.read_text(encoding="utf-8")
        self.assertNotIn("-Splash-view", raw)
        q4 = qwen4_runtime.load_qwen4_profile(
            "qwen4-splash-q4", config_path=CONFIG_PATH, model_library_root="/tmp/hf"
        )
        cmd = q4["server_launch"]["command"]
        self.assertNotIn("--offline", cmd)
        self.assertEqual(cmd.count("--max-cache-disk"), 1)
        self.assertIn("/tmp/hf/Qwen4-35B-A3B-oQ4e-mtp", cmd)

    def test_resolve_model_library_root_precedence(self) -> None:
        # 1. Explicit env var wins
        env_path = qwen4_runtime.resolve_model_library_root(
            env={"MODEL_LIBRARY_ROOT": "/custom/models"}
        )
        self.assertEqual(env_path, Path("/custom/models"))

        # 2. Falls back to user-local config file when present
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "model_library_root"
            cfg.write_text("/mnt/models/hf\n", encoding="utf-8")
            vol_path = qwen4_runtime.resolve_model_library_root(env={}, user_config_file=cfg)
            self.assertEqual(vol_path, Path("/mnt/models/hf"))

            # 3. Falls back to ~/.cache/local-llm-models when config file absent
            fb_path = qwen4_runtime.resolve_model_library_root(
                env={}, user_config_file=Path(tmp) / "missing"
            )
            self.assertEqual(fb_path, Path("~/.cache/local-llm-models").expanduser())

    def test_build_splash_serve_cmd_dedup_and_burst_edit(self) -> None:
        prof = qwen4_runtime.load_qwen4_profile(
            "qwen4-splash-unsloth-radix",
            config_path=CONFIG_PATH,
            model_library_root="/tmp/hf",
        )
        cmd = qwen4_runtime.build_splash_serve_cmd(
            prof,
            port=12345,
            max_memory="40G",
            max_cache_disk="64G",
            burst_edit=True,
            offline=True,
            extra_args=["--port", "9999", "--max-cache-disk", "16G", "--offline"],
        )
        self.assertEqual(cmd.count("--port"), 1)
        self.assertEqual(cmd[cmd.index("--port") + 1], "12345")
        self.assertEqual(cmd.count("--max-memory"), 1)
        self.assertEqual(cmd[cmd.index("--max-memory") + 1], "40G")
        self.assertEqual(cmd.count("--max-cache-disk"), 1)
        self.assertEqual(cmd[cmd.index("--max-cache-disk") + 1], "64G")
        self.assertEqual(cmd.count("--burst-edit"), 1)
        self.assertEqual(cmd[cmd.index("--burst-edit") + 1], "on")
        self.assertEqual(cmd.count("--offline"), 1)

    def test_build_splash_serve_cmd_auto_36g_for_384k_and_above(self) -> None:
        prof = qwen4_runtime.load_qwen4_profile(
            "qwen4-splash-unsloth-radix",
            config_path=CONFIG_PATH,
            model_library_root="/tmp/hf",
        )
        cmd_short = qwen4_runtime.build_splash_serve_cmd(prof, context_tokens=262144)
        self.assertNotIn("--max-memory", cmd_short)

        cmd_384k = qwen4_runtime.build_splash_serve_cmd(prof, context_tokens=393216)
        self.assertIn("--max-memory", cmd_384k)
        self.assertEqual(cmd_384k[cmd_384k.index("--max-memory") + 1], "36G")

        cmd_explicit = qwen4_runtime.build_splash_serve_cmd(
            prof, context_tokens=786432, max_memory="42G"
        )
        self.assertEqual(cmd_explicit.count("--max-memory"), 1)
        self.assertEqual(cmd_explicit[cmd_explicit.index("--max-memory") + 1], "42G")

    def test_songe_guard_mock_idempotent_and_conditional_resume(self) -> None:
        calls: list[list[str]] = []

        def ok_runner(cmd, **_kwargs):
            calls.append(list(cmd))
            return SimpleNamespace(returncode=0)

        with qwen4_runtime.SongeGuard(enabled=True, dry_run=False, runner=ok_runner) as g:
            self.assertTrue(g.paused)
        self.assertEqual(calls, [["songe", "pause"], ["songe", "resume"]])
        self.assertTrue(g.resumed)
        # Calling __exit__ again must be a no-op
        g.__exit__(None, None, None)
        self.assertEqual(len(calls), 2)

        # When pause fails, resume must NOT be called
        fail_calls: list[list[str]] = []

        def fail_runner(cmd, **_kwargs):
            fail_calls.append(list(cmd))
            return SimpleNamespace(returncode=1)

        with qwen4_runtime.SongeGuard(enabled=True, dry_run=False, runner=fail_runner) as g2:
            self.assertFalse(g2.paused)
        self.assertEqual(fail_calls, [["songe", "pause"]])

        # Dry-run must not call runner
        dry_calls: list[list[str]] = []
        with qwen4_runtime.SongeGuard(
            enabled=True, dry_run=True, runner=lambda c, **k: dry_calls.append(list(c))
        ):
            pass
        self.assertEqual(dry_calls, [])

    def test_is_run_paused_isolated_to_out_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old_run = root / "old-run"
            new_run = root / "new-run"
            old_run.mkdir()
            new_run.mkdir()
            (root / "pause").write_text("parent", encoding="utf-8")
            (old_run / "pause").write_text("sibling", encoding="utf-8")

            self.assertFalse(qwen4_runtime.is_run_paused(new_run))
            (new_run / "pause").write_text("current", encoding="utf-8")
            self.assertTrue(qwen4_runtime.is_run_paused(new_run))

    def test_cli_serve_cmd_and_plan_subcommands(self) -> None:
        # serve-cmd
        proc = subprocess.run(
            [
                sys.executable,
                str(SUITE_CLI),
                "serve-cmd",
                "--profile",
                "qwen4-splash-unsloth-radix",
                "--burst-edit",
                "--json",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["profile"], "qwen4-splash-unsloth-radix")
        self.assertIn("--burst-edit", payload["command"])
        self.assertEqual(
            payload["command"][payload["command"].index("--burst-edit") + 1],
            "on",
        )

        # All 4 plan subcommands must exit 0, emit valid JSON, and never write
        cases = [
            ["math", "--plan", "--papers", "aime,putnam", "--repeats", "3"],
            [
                "long-context",
                "--plan",
                "--profile",
                "qwen4-splash-unsloth-radix",
                "--lengths",
                "384k,512k,768k",
                "--repeats",
                "3",
            ],
            ["office", "--plan"],
            ["frontend", "--plan", "--projects", "01-threejs-ocean"],
        ]
        for cli_args in cases:
            res = subprocess.run(
                [sys.executable, str(SUITE_CLI), *cli_args],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, f"{cli_args}: {res.stderr}")
            plan = json.loads(res.stdout)
            self.assertEqual(plan["mode"], "plan")
            self.assertFalse(plan["writes_performed"])
            self.assertTrue(plan["pause_flag_path"].endswith("/pause"))
            self.assertTrue(plan["songe_guard"]["dry_run"])
            if cli_args[0] == "long-context":
                self.assertIn("--max-memory", plan["splash_command"])
                self.assertEqual(
                    plan["splash_command"][
                        plan["splash_command"].index("--max-memory") + 1
                    ],
                    "36G",
                )

    def test_cli_check_offline_with_temp_model_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            hf = Path(tmp)
            model_dir = hf / "Qwen4-35B-A3B-Unsloth-MLX-4bit"
            draft_dir = hf / "Qwen4-35B-A3B-Dflash2"
            model_dir.mkdir()
            draft_dir.mkdir()
            (model_dir / "config.json").write_text("{}", encoding="utf-8")
            (model_dir / "tokenizer.json").write_text("{}", encoding="utf-8")
            (model_dir / "model-00001.safetensors").write_bytes(b"")
            (draft_dir / "config.json").write_text("{}", encoding="utf-8")
            (draft_dir / "model.safetensors").write_bytes(b"")

            env = dict(**{"MODEL_LIBRARY_ROOT": str(hf), "PATH": "/opt/homebrew/bin:/usr/bin:/bin"})
            res = subprocess.run(
                [
                    sys.executable,
                    str(SUITE_CLI),
                    "check",
                    "--profile",
                    "qwen4-splash-unsloth-radix",
                    "--json",
                ],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            data = json.loads(res.stdout)
            self.assertEqual(data["profile"], "qwen4-splash-unsloth-radix")
            self.assertTrue(data["model_dir"]["exists"])
            self.assertEqual(data["model_dir"]["safetensors_count"], 1)
            self.assertTrue(data["model_dir"]["has_tokenizer_json"])
            self.assertTrue(data["draft_model_dir"]["exists"])


if __name__ == "__main__":
    unittest.main()
