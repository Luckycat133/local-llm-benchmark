"""Launch the recovery owner independently of chat/terminal cancellation."""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument('--source-run', required=True)
parser.add_argument('--control-name', required=True)
parser.add_argument('--vector-attention', action='store_true')
parser.add_argument('--verify-image', action='store_true')
args = parser.parse_args()
if Path(args.source_run).name != args.source_run or Path(args.control_name).name != args.control_name:
    parser.error('single path components required')
source = ROOT / 'runs' / args.source_run
if not source.is_dir() or (source / args.control_name).exists():
    parser.error('existing source and unused recovery control required')
command = [sys.executable, str(ROOT / 'scripts/benchmark/bonsai_runtime_repair.py'),
           '--source-run', args.source_run, '--control-name', args.control_name]
if args.vector_attention:
    command.append('--vector-attention')
if args.verify_image:
    command.append('--verify-image')
with (source / (args.control_name + '.supervisor.log')).open('a') as log:
    child = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log,
                             stderr=subprocess.STDOUT, start_new_session=True)
print('Independent recovery owner PID:', child.pid)
