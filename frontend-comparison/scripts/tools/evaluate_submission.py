#!/usr/bin/env python3
"""Apply a frozen source/build/browser rubric without modifying the submission."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


IGNORED = {"node_modules", ".git", "dist", "artifacts", ".playwright-cli"}


def source_text(root: Path) -> str:
    parts: list[str] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or any(part in IGNORED for part in path.parts):
            continue
        if path.suffix.lower() in {".js", ".mjs", ".ts", ".tsx", ".css", ".html", ".vue", ".svelte"}:
            parts.append(path.read_text(errors="replace"))
    return "\n".join(parts)


def load_page_facts(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        value = json.loads(path.read_text())
        if isinstance(value, str):
            value = json.loads(value)
        return value if isinstance(value, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def canvas_intersects_viewport(facts: dict) -> bool:
    viewport = facts.get("viewport") or {}
    width = viewport.get("width")
    height = viewport.get("height")
    rects = facts.get("canvasRects") or []
    if not isinstance(width, (int, float)) or not isinstance(height, (int, float)):
        return False
    for rect in rects:
        if not isinstance(rect, dict):
            continue
        left = rect.get("left", rect.get("x"))
        top = rect.get("top", rect.get("y"))
        right = rect.get("right")
        bottom = rect.get("bottom")
        if all(isinstance(value, (int, float)) for value in (left, top, right, bottom)):
            if right > 0 and bottom > 0 and left < width and top < height:
                return True
    return False


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--rubric", type=Path, required=True)
    args = parser.parse_args()

    rubric = json.loads(args.rubric.read_text())
    text = source_text(args.workspace)
    checks: dict[str, bool] = {}
    for name, patterns in rubric.get("source_checks", {}).items():
        checks[name] = all(re.search(pattern, text, re.IGNORECASE | re.DOTALL) is not None for pattern in patterns)

    build_code = None
    if (args.artifacts / "build.exit-code").exists():
        build_code = int((args.artifacts / "build.exit-code").read_text().strip())
    console = (args.artifacts / "console.txt").read_text(errors="replace") if (args.artifacts / "console.txt").exists() else ""
    desktop_facts = load_page_facts(args.artifacts / "desktop-page-facts.json")
    mobile_facts = load_page_facts(args.artifacts / "mobile-page-facts.json")
    relevant_console = "\n".join(line for line in console.splitlines() if "favicon.ico" not in line.lower())
    blocking_error = bool(re.search(r"\b(error|uncaught|exception)\b", relevant_console, re.IGNORECASE)) and not bool(re.search(r"0 errors?", relevant_console, re.IGNORECASE))
    browser_checks = {
        "desktop_screenshot": (args.artifacts / "desktop-1440x900.png").exists(),
        "mobile_screenshot": (args.artifacts / "mobile-390x844.png").exists(),
    }
    if rubric.get("require_story_screenshots", False):
        browser_checks.update({
            "desktop_mid_scroll_screenshot": (args.artifacts / "desktop-mid-scroll.png").exists(),
            "desktop_end_scroll_screenshot": (args.artifacts / "desktop-end-scroll.png").exists(),
            "mobile_mid_scroll_screenshot": (args.artifacts / "mobile-mid-scroll.png").exists(),
        })
    if rubric.get("require_canvas_visible", False):
        browser_checks.update({
            "canvas_visible_in_desktop_viewport": canvas_intersects_viewport(desktop_facts),
            "canvas_visible_in_mobile_viewport": canvas_intersects_viewport(mobile_facts),
        })
    checks = {
        "production_build_passed": build_code == 0,
        **checks,
        **browser_checks,
        "no_blocking_console_error": not blocking_error,
    }
    passed = sum(checks.values())
    visual_review = load_page_facts(args.artifacts / "visual-review.json")
    scorecard = {
        "schema_version": 1,
        "checks": checks,
        "passed": passed,
        "total": len(checks),
        "functional_score_percent": round(passed / len(checks) * 100, 2),
        "visual_score": visual_review.get("visual_score"),
        "visual_score_note": visual_review.get(
            "visual_score_note",
            "Reserved for blinded local-versus-cloud comparison.",
        ),
    }
    (args.artifacts / "scorecard.json").write_text(json.dumps(scorecard, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(scorecard, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
