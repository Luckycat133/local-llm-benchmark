#!/usr/bin/env python3
"""Apply the frozen functional rubric without changing the Agent workspace."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


def source_text(root: Path) -> str:
    parts: list[str] = []
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.suffix.lower() in {".js", ".mjs", ".ts", ".tsx", ".css", ".html"} and "node_modules" not in path.parts and "dist" not in path.parts:
            parts.append(path.read_text(errors="replace"))
    return "\n".join(parts)


def present(text: str, *patterns: str) -> bool:
    return all(re.search(pattern, text, re.IGNORECASE | re.DOTALL) is not None for pattern in patterns)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    text = source_text(args.workspace)
    build_code = None
    if (args.artifacts / "build.exit-code").exists():
        build_code = int((args.artifacts / "build.exit-code").read_text().strip())
    console = (args.artifacts / "console.txt").read_text(errors="replace") if (args.artifacts / "console.txt").exists() else ""
    console_has_error = bool(re.search(r"\b(error|uncaught|exception)\b", console, re.IGNORECASE)) and not bool(re.search(r"0 errors?", console, re.IGNORECASE))
    checks = {
        "production_build_passed": build_code == 0,
        "threejs_html_scene": present(text, r"THREE|from\s+['\"]three", r"WebGLRenderer|<canvas"),
        "ocean_scene": present(text, r"ocean|water|sea|wave"),
        "animated_rendering": present(text, r"requestAnimationFrame|setAnimationLoop", r"time|clock|sin\(|cos\("),
        "responsive_viewport": present(text, r"resize", r"setSize|aspect"),
        "desktop_screenshot": (args.artifacts / "desktop-1440x900.png").exists(),
        "mobile_screenshot": (args.artifacts / "mobile-390x844.png").exists(),
        "no_blocking_console_error": not console_has_error,
    }
    passed = sum(checks.values())
    scorecard = {
        "schema_version": 1,
        "checks": checks,
        "passed": passed,
        "total": len(checks),
        "functional_score_percent": round(passed / len(checks) * 100, 2),
        "visual_score": None,
        "visual_score_note": "Reserved for blinded human comparison after cloud runs.",
    }
    (args.artifacts / "scorecard.json").write_text(json.dumps(scorecard, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(scorecard, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
