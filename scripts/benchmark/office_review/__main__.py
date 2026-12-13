"""Read trusted local snapshots only. Never send tool calls, publish or grade."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from . import classic, mailbox, media, workspace


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    stage = commands.add_parser("stage", help="verify manifest and optionally stage copies")
    stage.add_argument("source", type=Path)
    stage.add_argument("manifest", type=Path)
    stage.add_argument("--dest", type=Path, help="new directory outside source")
    mail = commands.add_parser("mail", help="count recorded MCP tool calls and compare snapshots")
    for key in ("log", "before", "after"):
        mail.add_argument(key, type=Path)
    corpus = commands.add_parser("classic", help="check JSONL duplicates and held-out overlap")
    corpus.add_argument("--train", nargs="+", type=Path, required=True)
    corpus.add_argument("--heldout", nargs="+", type=Path, required=True)
    corpus.add_argument("--simplify", action="store_true", help="use macOS ICU Traditional-Simplified")
    video = commands.add_parser("media", help="compare local video streams and audio packets")
    video.add_argument("videos", nargs="+", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    try:
        status = 0
        if args.command == "stage":
            result = workspace.materialize(args.source, args.manifest, args.dest)
        elif args.command == "mail":
            result = mailbox.audit(args.log, args.before, args.after)
            if (result["errors"] or result["outside_allowlist"] or result["ids_changed"]
                    or result["read_state_changes"] or not result["observations"]):
                status = 2
        elif args.command == "classic":
            result = classic.audit(args.train, args.heldout, simplify=args.simplify)
        else:
            if len(args.videos) < 2:
                raise ValueError("expected two or more videos")
            result = media.compare([media.stream_hashes(path) for path in args.videos])
        print(json.dumps(result, sort_keys=True))
        return status
    except (OSError, ValueError, KeyError, TypeError, AttributeError, StopIteration,
            subprocess.SubprocessError) as exc:
        print("Review unavailable:", type(exc).__name__, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
