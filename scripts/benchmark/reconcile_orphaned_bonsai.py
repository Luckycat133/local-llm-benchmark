"""Preserve a known orphaned harness workspace and record an interruption."""
import json
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
run = ROOT / 'runs/bonsai-agent-web-metal-submit-20261001-161556'
artifact_name = '01-threejs-ocean-local-bonsai-27b-mlx-2bit-max-20261001-161643'
artifact = ROOT / 'frontend-comparison/runs' / artifact_name
state_path = run / 'state.json'
state = json.loads(state_path.read_text())
for pid in (state['server_pid'], state['agent_harness_pid'], 20646, 20888):
    if subprocess.run(['ps', '-p', str(pid), '-o', 'pid='], capture_output=True).stdout.strip():
        raise RuntimeError(f'process {pid} still alive; refusing reconciliation')
source = Path((artifact / 'workspace-runtime-path.txt').read_text().strip())
destination = ROOT / 'frontend-comparison/workspaces' / artifact_name
if destination.exists() or not source.is_dir() or 'deepseek-frontend-01-threejs-ocean.' not in str(source):
    raise RuntimeError('unexpected workspace/archive state')
shutil.copy2(state_path, run / 'state-before-orphan-reconciliation.json')
shutil.move(str(source), str(destination))
incident = {'detected_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
            'kind': 'orphaned_harness_and_vision_template_failure',
            'facts': ['supervisor/queue/server/harness absent', 'image tokens=0 features=2040'],
            'cause_of_process_exit': 'not established; do not infer from image error',
            'workspace_preserved': str(destination.relative_to(ROOT)), 'not_quality_result': True}
with (run / 'runtime-incidents.jsonl').open('a') as handle:
    handle.write(json.dumps(incident) + '\n')
state.update(status='interrupted', server_stopped=True, error='orphaned execution owner; image prompt routing failure',
             updated_at=incident['detected_at'])
state['completed'].append({'task': '01-threejs-ocean', 'exit_code': 130,
    'run_paths': [str(artifact.relative_to(ROOT))], 'interrupted': True})
state_path.write_text(json.dumps(state, indent=2))
print(json.dumps(incident))
