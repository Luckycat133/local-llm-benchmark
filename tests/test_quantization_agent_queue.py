"""No model requests: exercise real crouter provider/launcher with curl mocked."""
import json
import tempfile
from unittest.mock import patch
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts/benchmark'))
import quantization_agent_queue as queue


class ContractTests(unittest.TestCase):
    def test_recovery_rejects_wrong_task_before_loading(self):
        with self.assertRaises(ValueError):
            queue.recovery_metadata(ROOT / 'runs/other-task', 'bonsai', queue.TASKS[0])

    def test_actual_agent_tools_fail_closed_before_model(self):
        payload = {'tools': [{'function': {'name': name}} for name in ('Bash', 'Read', 'Edit')]}
        with self.assertRaises(ValueError):
            queue.validate_agent_tools(payload)
        payload['tools'].append({'function': {'name': 'Write'}})
        queue.validate_agent_tools(payload)

    def test_nullable_stream_fields_and_real_usage(self):
        chunks = [
            {'choices': [{'delta': {'content': None, 'tool_calls': None, 'reasoning_content': 'thinking'}, 'finish_reason': None}]},
            {'choices': [{'delta': {'content': 'READY', 'tool_calls': None}, 'finish_reason': 'stop'}]},
            {'choices': None, 'usage': {'prompt_tokens': 20, 'completion_tokens': 4}}]
        class Stream:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def __iter__(self):
                return iter([('data: '+json.dumps(c)+'\n').encode() for c in chunks] + [b'data: [DONE]\n'])
        with tempfile.TemporaryDirectory() as folder, patch.object(queue.urllib.request, 'urlopen', return_value=Stream()):
            result = queue.request(Path(folder), 'bonsai', 'test-model', [{'role': 'user', 'content': 'READY'}])
        self.assertEqual(result['message']['content'], 'READY')
        self.assertEqual(result['message']['reasoning_content'], 'thinking')
        self.assertEqual(result['finish_reason'], 'stop')
        self.assertEqual(result['usage']['completion_tokens'], 4)

    def test_sanity_admission_is_twenty_minutes(self):
        now = queue.datetime(2026, 10, 2, 20, 30)
        self.assertTrue(queue.admitted(now, [], sanity_only=True)[0])
        self.assertFalse(queue.admitted(now, [])[0])
        self.assertFalse(queue.admitted(queue.datetime(2026, 10, 2, 20, 50), [], True)[0])

    def test_default_metal_and_unlimited_thinking(self):
        for model in ('bonsai', 'q2', 'q4', 'q8'):
            env = queue.environment(model)
            self.assertNotIn('MLX_MAX_OPS_PER_BUFFER', env)
            self.assertNotIn('MLX_MAX_MB_PER_BUFFER', env)
            self.assertNotIn('THINKING_BUDGET', env)
            self.assertEqual(env['MLX_PROXY_PORT'], '11436')
            self.assertEqual(env['MLX_UPSTREAM_PORT'], '8001')
            self.assertEqual(env['MLX_VLM_BATCH_CACHE_EVAL_INTERVAL'], '1')
            self.assertNotIn('CLAUDE_CODE_SIMPLE', env)

    def test_no_bare_mode_tool_filter_in_agent_launchers(self):
        for filename in ('quantization_agent_queue.py', 'quantization_engineering_agent.py'):
            self.assertNotIn("'--bare'", (ROOT / 'scripts/benchmark' / filename).read_text())

    def test_real_crouter_prestart_and_launcher_bind_owned_adapter(self):
        crouter_root = queue.resolve_crouter_root(ROOT)
        if crouter_root is None or not (crouter_root / 'providers/ollama.sh').is_file():
            self.skipTest('crouter checkout not available')
        script = r'''
set -eu
load_last_selected_model() { return 0; }
remember_last_selected_model() { return 0; }
die() { printf '%s\n' "$*" >&2; exit 71; }
curl() {
  case "$*" in
    *127.0.0.1:8001/v1/models*) printf '%s' '{"data":[{"id":"test-model"}]}' ;;
    *127.0.0.1:11436/health*) printf '%s' '{"service":"crouter-mlx-anthropic-adapter","upstream":"127.0.0.1:8001"}' ;;
    *127.0.0.1:11434*) printf '%s' 'Ollama is running' ;;
    *127.0.0.1:11435/health*) printf '%s' '{"service":"crouter-ollama-heartbeat","system_order_models":"","effort_cap":""}' ;;
    *) die 'Unexpected endpoint; would contact another runtime' ;;
  esac
}
ROOT_DIR="${CROUTER_ROOT:-$(cd .. && pwd)/crouter}"
. "$ROOT_DIR/providers/ollama.sh"
_main_model=qwen3.8-27b
if [ -n "${MODEL_SETUP:-}" ]; then "$MODEL_SETUP" "$_main_model"; fi
eval "$PRE_START"
if [ "$MODEL_SERVICE" = mlx-anthropic-adapter ]; then
  expected_base_url='http://127.0.0.1:11436'
else
  expected_base_url='http://127.0.0.1:11435'
fi
[ "$BASE_URL" = "$expected_base_url" ]
[ -z "$POST_STOP" ] || :
[ -z "${_MLX_PROXY_PID:-}" ] && [ -z "${_OLLAMA_HEARTBEAT_PROXY_PID:-}" ] || die 'PRE_START attempted to spawn another adapter'
CLAUDE_BIN=/bin/sh
EFFORT=
AUTH_TOKEN=
KEYPOOL_URL=
MODEL_OPUS=qwen3.8-27b
MODEL_SONNET=qwen3.8-27b
MODEL_HAIKU=qwen3.8-27b
MODEL_SUBAGENT=qwen3.8-27b
. "$ROOT_DIR/lib/launch.sh"
launch_claude qwen3.8-27b 0 -c 'printf "%s\n" "$ANTHROPIC_BASE_URL" "$ANTHROPIC_MODEL"'
'''
        env = queue.environment('bonsai')
        env['CROUTER_ROOT'] = str(crouter_root)
        result = subprocess.run(['/bin/sh', '-c', script], env=env,
            text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        # Mirror crouter's contract in providers/ollama.sh: the selected model's
        # MODEL_SERVICE decides the owned adapter port
        # (mlx-anthropic-adapter -> 11436, ollama-heartbeat -> 11435). Derive it
        # from crouter itself rather than grepping its source.
        model_service = subprocess.run(
            ['/bin/sh', '-c',
             '. "{}/providers/ollama.sh" && ollama_model_plan qwen3.8-27b && printf "%s" "$MODEL_SERVICE"'.format(crouter_root)],
            capture_output=True, text=True).stdout.strip()
        expected_url = (
            'http://127.0.0.1:11436'
            if model_service == 'mlx-anthropic-adapter'
            else 'http://127.0.0.1:11435'
        )
        self.assertEqual(result.stdout.splitlines(), [expected_url, 'qwen3.8-27b'])

    def test_resolve_crouter_root_precedence(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            env_root = tmp_path / 'env-crouter'
            (env_root / 'providers').mkdir(parents=True)
            (env_root / 'providers/ollama.sh').write_text('# stub\n')

            repo_root = tmp_path / 'worktree/repo'
            sibling_root = tmp_path / 'worktree/crouter'
            (sibling_root / 'providers').mkdir(parents=True)
            (sibling_root / 'providers/ollama.sh').write_text('# stub\n')
            repo_root.mkdir(parents=True)

            with patch.dict('os.environ', {'CROUTER_ROOT': str(env_root)}, clear=False):
                self.assertEqual(queue.resolve_crouter_root(repo_root), env_root.resolve())

            with patch.dict('os.environ', {'CROUTER_ROOT': '', 'CROUTER_DIR': ''}, clear=False):
                self.assertEqual(queue.resolve_crouter_root(repo_root), sibling_root.resolve())

            common_main = tmp_path / 'main-repo'
            main_sibling = tmp_path / 'crouter'
            (main_sibling / 'providers').mkdir(parents=True)
            (main_sibling / 'providers/ollama.sh').write_text('# stub\n')
            worktree_repo = tmp_path / 'worktrees/feature-branch'
            worktree_repo.mkdir(parents=True)

            with patch.dict('os.environ', {'CROUTER_ROOT': '', 'CROUTER_DIR': ''}, clear=False), \
                 patch.object(queue.subprocess, 'check_output', return_value=str(common_main / '.git') + '\n'):
                self.assertEqual(queue.resolve_crouter_root(worktree_repo), main_sibling.resolve())


if __name__ == '__main__':
    unittest.main()
