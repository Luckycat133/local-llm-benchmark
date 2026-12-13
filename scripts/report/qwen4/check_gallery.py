"""Verify a fully extracted public gallery in an offline browser."""

import argparse
import hashlib
import json
from pathlib import Path
from playwright.sync_api import sync_playwright


def check(root):
    entries = json.loads((root / "作品清单.json").read_text())
    if len(entries) != 21:
        raise ValueError("Expected 21 submissions")
    for key, row in entries.items():
        if (
            row["path"] != f"demos/{key}.html"
            or hashlib.sha256((root / row["path"]).read_bytes()).hexdigest()
            != row["sha256"]
        ):
            raise ValueError(f"Demo mismatch: {key}")
    with sync_playwright() as pw:
        b = pw.chromium.launch(
            channel="chromium",
            headless=True,
            args=["--disable-gpu", "--enable-unsafe-swiftshader"],
        )
        p = b.new_page(offline=True, viewport={"width": 1440, "height": 900})
        errors = []
        current = [""]
        p.on("pageerror", lambda e: errors.append((current[0], str(e))))
        p.goto((root / "index.html").as_uri())
        p.set_default_timeout(10000)
        if set(p.evaluate("Array.from(items.keys())")) != set(entries):
            raise ValueError("Missing gallery entries")
        p.evaluate("Promise.all([...document.images].map(i=>i.decode()))")
        for key in entries:
            current[0] = "#" + key
            p.evaluate("id=>openWork(id)", key)
            p.wait_for_function(
                "id=>document.querySelector('iframe')?.getAttribute('src')==='./demos/'+id+'.html'",
                arg=key,
            )
            frame = p.frames[-1]
            frame.wait_for_load_state()
            if not frame.url.endswith("/" + key + ".html"):
                frame.wait_for_url("**/" + key + ".html")
            p.locator("#prompt").click()
            if not p.locator("#text").inner_text().strip():
                raise ValueError("Missing prompt " + key)
            p.keyboard.press("Escape")
        p.locator("#home").click()
        for width, height in [(1440, 900), (390, 844)]:
            p.set_viewport_size({"width": width, "height": height})
            if not p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"):
                raise ValueError("Horizontal overflow")
        b.close()
        print(
            json.dumps(
                {"demos": len(entries), "browser_errors": errors}, ensure_ascii=False
            )
        )
        if any(
            key != "#04-standard" or "reading 'value'" not in e for key, e in errors
        ):
            raise ValueError(errors)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("root", type=Path)
    check(ap.parse_args().root.resolve())
