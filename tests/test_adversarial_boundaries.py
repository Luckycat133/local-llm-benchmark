from __future__ import annotations

import builtins
import hashlib
import io
from pathlib import Path
import shutil
import subprocess
import symtable
import sys
import tempfile
import unittest
from unittest import mock

from scripts.benchmark import (
    benchmark_io,
    benchmark_memory,
    boundary_guard,
    dflash_common,
    mlx_profile_runner,
    ollama_dflash_pair_driver,
    q4_optiq_server,
    speedbench,
    stop_after_case,
)

TOOLS_DIR = Path(__file__).resolve().parents[1] / "frontend-comparison" / "scripts" / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
import frontend_lock  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_PINNED_RUNTIME_PATCHES = {
    'scripts/benchmark/image_apc_hash_fix.py': '9303a4a51d3e7ccbadf6c48f856cf79e1821aede77050d64adcc4c90c3a23fbf',
    'scripts/benchmark/bonsai_prompt_alias.py': 'dcc392de6723c663e08847f2d0ceb1697f0ce9d3ff24962963d1209280f613c9',
    'scripts/benchmark/long_kv_vector_attention.py': 'e38f32923c7f571ea2e211a33b062459bf22def37eece4c930f9f26352c53de0',
    'artifacts/qwen38-dashboard/data.js': 'fbd2af08027b7228653e9ee71c1a632e388945e80332ac773e1afcb682a49f5d',
}


def _collect_undefined_globals(path: Path) -> list[tuple[str, str]]:
    builtin_names = set(dir(builtins)) | {"__annotations__", "__conditional_annotations__", "__file__", "__name__", "__package__", "__doc__", "__spec__"}
    root_table = symtable.symtable(path.read_text(encoding="utf-8"), str(path), "exec")

    def defined_in(st: symtable.SymbolTable) -> set[str]:
        names: set[str] = set()
        for sym in st.get_symbols():
            if sym.is_imported() or sym.is_assigned() or sym.is_parameter() or sym.is_namespace():
                names.add(sym.get_name())
        return names

    top_defined = defined_in(root_table)

    def walk(st: symtable.SymbolTable, enclosing: set[str]) -> list[tuple[str, str]]:
        missing: list[tuple[str, str]] = []
        local_defs = defined_in(st)
        visible_globals = top_defined | enclosing
        for sym in st.get_symbols():
            name = sym.get_name()
            if sym.is_global() and name not in visible_globals and name not in builtin_names:
                missing.append((st.get_name(), name))
        next_enclosing = set(enclosing)
        if st.get_type() != "class":
            next_enclosing |= local_defs
        for child in st.get_children():
            missing.extend(walk(child, next_enclosing))
        return missing

    return walk(root_table, set())


class Round3AdversarialEdgeCaseTests(unittest.TestCase):
    def test_zero_undefined_globals_across_all_maintained_python_modules(self):
        offenders: dict[str, list[tuple[str, str]]] = {}
        for folder in ("scripts", "frontend-comparison/scripts", "tests", "skills"):
            base = ROOT / folder
            if not base.exists():
                continue
            for py_file in sorted(base.rglob("*.py")):
                missing = _collect_undefined_globals(py_file)
                if missing:
                    offenders[str(py_file.relative_to(ROOT))] = missing
        self.assertEqual(offenders, {})
        self.assertTrue(hasattr(q4_optiq_server, "os"))

    def test_speedbench_resource_snapshot_and_pid_type_guard(self):
        with mock.patch("scripts.benchmark.benchmark_memory.subprocess.check_output", return_value="ok") as mocked:
            snap = speedbench.resource_snapshot()
        self.assertNotIn("process", snap)
        called_cmds = [call.args[0] for call in mocked.call_args_list]
        self.assertFalse(any(cmd[0] == "ps" for cmd in called_cmds))
        with self.assertRaises(TypeError):
            benchmark_memory.raw_resource_snapshot(speedbench.run_command)  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            benchmark_memory.raw_resource_snapshot(True)  # type: ignore[arg-type]

    def test_frontend_lock_eperm_and_empty_or_prefix_session_guards(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runs_queue = root / "runs" / "_queue"
            runs_queue.mkdir(parents=True)
            lock = runs_queue / "frontend-agent-exclusive"
            lock.mkdir()
            (lock / "owner.txt").write_text("pid=999991 task=01-ocean started=100\n", encoding="utf-8")

            # 1) PermissionError (EPERM) means PID is alive under another user -> must refuse to reclaim!
            with mock.patch.object(frontend_lock.os, "kill", side_effect=PermissionError("operation not permitted")):
                with self.assertRaisesRegex(RuntimeError, "still exists; refusing to reclaim"):
                    frontend_lock.acquire(lock)

            # 2) Empty claude-session-id.txt must NOT false-match unrelated --resume processes
            run_dir = root / "runs" / "task-run-1"
            run_dir.mkdir(parents=True)
            (lock / "run.id").write_text("task-run-1\n", encoding="utf-8")
            (run_dir / "claude-session-id.txt").write_text("\n", encoding="utf-8")
            with (
                mock.patch.object(frontend_lock.os, "kill", side_effect=ProcessLookupError()),
                mock.patch("subprocess.check_output", return_value="python claude --resume unrelated-session-999\n"),
            ):
                frontend_lock.acquire(lock)
            self.assertTrue(lock.is_dir())

            # 3) Prefix session ID ("sess-1") must NOT match "sess-100", while exact "sess-1" MUST block
            (lock / "owner.txt").write_text("pid=999992 task=01-ocean started=101\n", encoding="utf-8")
            (lock / "run.id").write_text("task-run-1\n", encoding="utf-8")
            (run_dir / "claude-session-id.txt").write_text("sess-1\n", encoding="utf-8")
            with (
                mock.patch.object(frontend_lock.os, "kill", side_effect=ProcessLookupError()),
                mock.patch("subprocess.check_output", return_value="node crouter --resume sess-1 --port 8000\n"),
            ):
                with self.assertRaisesRegex(RuntimeError, "Agent client still owns the locked session"):
                    frontend_lock.acquire(lock)

            with (
                mock.patch.object(frontend_lock.os, "kill", side_effect=ProcessLookupError()),
                mock.patch("subprocess.check_output", return_value="node crouter --resume sess-100 --port 8000\n"),
            ):
                frontend_lock.acquire(lock)

    def test_owned_server_closes_stdout_and_guard_tolerates_blank_ps_args(self):
        fake_stdout = io.StringIO("booting line\n")
        fake_proc = mock.MagicMock()
        fake_proc.pid = 42424
        fake_proc.returncode = 0
        fake_proc.stdout = fake_stdout
        fake_proc.poll.return_value = 0

        args = mock.MagicMock()
        args.port = 18089
        args.ollama_url = "http://127.0.0.1:11434"
        args.runtime_binary = Path("/bin/echo")
        args.main_gguf = Path("/tmp/main.gguf")
        args.projector = Path("/tmp/mmproj.gguf")
        args.draft = Path("/tmp/draft.gguf")

        with tempfile.TemporaryDirectory() as tmp:
            launch_dir = Path(tmp) / "001-off"
            with (
                mock.patch.object(ollama_dflash_pair_driver.pair, "http", return_value={"models": []}),
                mock.patch.object(ollama_dflash_pair_driver.pair, "command", return_value="  101 \n  102 /usr/bin/python worker.py\n"),
                mock.patch.object(
                    ollama_dflash_pair_driver.subprocess,
                    "run",
                    return_value=subprocess.CompletedProcess(["lsof"], 1, "", ""),
                ),
                mock.patch.object(ollama_dflash_pair_driver.subprocess, "Popen", return_value=fake_proc),
                mock.patch.object(ollama_dflash_pair_driver.pair, "resource_snapshot", return_value={"time": "t"}),
            ):
                srv = ollama_dflash_pair_driver.OwnedServer(args, launch_dir, "off")
                srv.close()
            self.assertTrue(fake_stdout.closed)

    def test_modelfile_quotes_paths_with_spaces_and_flock_helper_works(self):
        mf = mlx_profile_runner.render_modelfile(
            "/Volumes/External SSD/Models/Qwen 3.8/model.gguf",
            num_ctx=8192,
            num_batch=512,
            draft_num_predict=16,
            sampler={"temperature": 0.7},
        )
        first_line = mf.splitlines()[0]
        self.assertEqual(first_line, 'FROM "/Volumes/External SSD/Models/Qwen 3.8/model.gguf"')
        with tempfile.NamedTemporaryFile("a+") as handle:
            dflash_common.acquire_nonblocking_flock(handle)

    def test_boundary_stop_tolerates_process_exit_race(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            benchmark_io.atomic_json(run_dir / "state.json", {"run_status": "in_progress", "current_case": "c1"})
            with (
                mock.patch.object(boundary_guard, "process_exists", side_effect=[True, False, True]),
                mock.patch.object(boundary_guard.os, "kill", side_effect=ProcessLookupError()),
                mock.patch.object(boundary_guard.subprocess, "run"),
            ):
                boundary_guard.stop_case(run_dir, 55555, "c1", "qwen", "pressure", {"swap": 0})
            saved = benchmark_io.read_json(run_dir / "state.json")
            self.assertEqual(saved["run_status"], "safety_stop")

        with (
            mock.patch.object(stop_after_case, "process_command", return_value="python benchmark.py --run-id r1"),
            mock.patch.object(stop_after_case.os, "kill", side_effect=ProcessLookupError()),
            mock.patch.object(stop_after_case.time, "sleep"),
        ):
            stop_after_case.stop_benchmark(55555, "r1")

    def test_executable_modes_zsh_syntax_and_data_integrity_redlines(self):
        git_bin = shutil.which("git")
        if not git_bin:
            self.skipTest("git binary not available")
        ls_files = subprocess.check_output([git_bin, "ls-files", "-s"], cwd=ROOT, text=True).splitlines()
        modes = {line.split("\t", 1)[1]: line.split()[0] for line in ls_files}
        # Every executable shell/.command launcher from baseline must preserve 100755
        expected_100755_launchers = [
            "frontend-comparison/scripts/run_project.zsh",
            "frontend-comparison/scripts/run_queue.zsh",
            "frontend-comparison/scripts/run_recorded.command",
            "frontend-comparison/scripts/run_showcase_queue.zsh",
            "frontend-comparison/scripts/run_task3_recorded.command",
            "frontend-comparison/scripts/tools/ollama_proxy_watchdog.zsh",
            "scripts/benchmark/resume_qwen38_main_after_256k.zsh",
            "scripts/benchmark/run_qwen38_256k_followup.zsh",
            "scripts/benchmark/run_qwen38_agent.zsh",
            "scripts/benchmark/run_qwen38_mlx_four_point.zsh",
            "scripts/benchmark/run_qwen38_mlx_multimodal.zsh",
            "scripts/benchmark/run_qwen38_mlx_multimodal_hard4.zsh",
            "scripts/benchmark/run_qwen38_mlx_yarn_queue.zsh",
            "scripts/benchmark/run_qwen38_mtp_q8_suite.zsh",
            "scripts/benchmark/run_qwen38_remaining_core.zsh",
            "scripts/benchmark/run_qwen38_yarn_suite.zsh",
            "scripts/benchmark/verify_qwen38_claude_multimodal.zsh",
            "scripts/benchmark/verify_qwen38_claude_native_video.zsh",
        ]
        for rel_path in expected_100755_launchers:
            self.assertEqual(modes.get(rel_path), "100755", f"Expected preserved 100755 mode on {rel_path}")

        zsh_and_cmd = [path for path in modes if path.endswith((".zsh", ".command"))]
        self.assertEqual(len(zsh_and_cmd), 19)
        zsh_bin = shutil.which("zsh")
        if zsh_bin:
            for rel_path in zsh_and_cmd:
                chk = subprocess.run([zsh_bin, "-n", str(ROOT / rel_path)], capture_output=True, text=True, check=False)
                self.assertEqual(chk.returncode, 0, f"zsh -n failed for {rel_path}: {chk.stderr}")

        # Byte-pinned runtime patch files must remain 100% bit-identical
        for rel_path, expected_sha in EXPECTED_PINNED_RUNTIME_PATCHES.items():
            actual_sha = hashlib.sha256((ROOT / rel_path).read_bytes()).hexdigest()
            self.assertEqual(actual_sha, expected_sha, f"Pinned runtime patch {rel_path} was modified!")

        # Dashboard data.js and artifact SHA256SUMS manifests must exist and remain non-empty
        self.assertTrue((ROOT / "artifacts" / "qwen38-dashboard" / "data.js").is_file())
        for manifest in ROOT.glob("artifacts/**/SHA256SUMS.txt"):
            self.assertGreater(manifest.stat().st_size, 0)
