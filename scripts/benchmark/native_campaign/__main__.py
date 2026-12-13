"""Audit a native project, run one local paper, or recheck its answer sheet."""

import argparse
import json
from pathlib import Path

from ..benchmark_io import read_json
from .audit import LEVELS, audit, digest, require, rows
from .paper import execute, grade


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    case = commands.add_parser("case")
    case.add_argument("directory", type=Path, help="run/cases/project")
    case.add_argument("--prior", type=Path, help="original run/cases/project for --resume")
    case.add_argument("--effort", default="max")
    review = commands.add_parser("review-paper")
    review.add_argument("directory", type=Path)
    review.add_argument("--answer-key", type=Path, help="Optional numbered integer answers")
    run = commands.add_parser("paper")
    run.add_argument("--claude-bin-dir", type=Path, required=True)
    run.add_argument("--output", type=Path, required=True)
    run.add_argument("--base-url", required=True)
    run.add_argument("--model", required=True)
    run.add_argument("--server-pid", type=int, required=True)
    run.add_argument("--execute", action="store_true", help="Without this flag, only print a plan")
    for command in (case, review, run):
        command.add_argument(
            "--prompt", type=Path, required=True, help="Independent original prompt or whole paper"
        )
        if command != case:
            command.add_argument("--effort", choices=LEVELS, required=True)
    args = parser.parse_args()
    prompt = args.prompt.read_text().strip()
    require(prompt, "Empty input")
    if args.action == "paper":
        report = (
            execute(args, prompt)
            if args.execute
            else {
                "dispatch": False,
                "prompt_sha256": digest(prompt),
                "effort": args.effort,
                "mode": "isolated_full_paper",
            }
        )
    elif args.action == "review-paper":
        report = audit(args.directory, prompt, args.effort, paper=True)
        if args.answer_key:
            report["sheet"] = grade((args.directory / "answer.txt").read_text(), read_json(args.answer_key))
    else:
        directory = args.directory.resolve()
        prior = None
        finished = [
            r
            for r in rows(directory.parents[1] / "results.jsonl")
            if r.get("event") == "project_end" and r["project"] == directory.name
        ]
        require(len(finished) == 1 and finished[0]["agent_exit_code"] == 0, "Check project terminal")
        sid = finished[0]["session_id"]
        if args.prior:
            require(read_json(args.prior / "launch.json")["session_id"] == sid, "Wrong prior session")
            prior = (args.prior / "prompt.txt").read_text().strip()
        report = audit(directory, prompt, args.effort, prior=prior, expected_session=sid)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
