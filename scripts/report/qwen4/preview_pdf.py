"""Render a browser-native Qwen4 preview. No changes to the source deck."""

import argparse, hashlib, io, json, os, re, subprocess, tempfile
from pathlib import Path

W, H = 1920, 1080


def require(val, msg):
    if not val:
        raise RuntimeError(msg)


def pdf_stage(run):
    from reportlab.pdfgen import canvas
    from reportlab import rl_config
    from pypdf import PdfReader

    rl_config.useA85 = 0
    shots = json.loads((run / "shots.json").read_text())
    out = run / "deck.pdf"
    c = canvas.Canvas(str(out), pagesize=(960, 540), pageCompression=1, invariant=1)
    c.setTitle("Qwen4 35B-A3B 深度评测 · 网页课件预览")
    c.setAuthor("幸运的一只猫")
    c.setSubject("静态预览。交互演示请打开网页版。")
    for slide in shots:
        c.bookmarkPage(slide["key"], fit="Fit")
        label = (
            f"{slide['number']:02d}　{slide['title']}"
            if not slide["detail"]
            else slide["headline"] + "　·　详情"
        )
        c.addOutlineEntry(label, slide["key"], level=int(slide["detail"]))
        c.drawImage(str(run / slide["file"]), 0, 0, width=960, height=540)
        c.showPage()
    c.save()
    p = PdfReader(str(out))
    require(len(p.pages) == len(shots), "Page count mismatch")
    for page in p.pages:
        require(tuple(page.mediabox) == (0, 0, 960, 540), "Bad page size")
        image = next(iter(page["/Resources"]["/XObject"].values())).get_object()
        require((image["/Width"], image["/Height"]) == (W, H), "Wrong image size")
    require(
        len([o for o in p.outline if not isinstance(o, list)])
        == sum(not s["detail"] for s in shots),
        "Bad bookmarks",
    )
    require(out.stat().st_size < 50 * 1024 * 1024, "PDF too large for preview")


def render(source, details, expected, run):
    from PIL import Image, ImageStat
    from playwright.sync_api import sync_playwright

    errors = []
    shots = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            headless=True, args=["--disable-gpu", "--allow-file-access-from-files"]
        )
        try:
            p = browser.new_page(
                viewport={"width": W, "height": H},
                device_scale_factor=1,
                reduced_motion="reduce",
                locale="zh-CN",
                offline=True,
            )
            p.on("pageerror", lambda e: errors.append(str(e)))
            p.on("requestfailed", lambda req: errors.append(req.url[:160]))
            p.goto((source / "index.html").as_uri(), wait_until="load")
            titles = p.evaluate("titles")
            require(
                not expected or len(titles) == expected,
                f"Expected {expected} slides, got {len(titles)}",
            )
            require(all(1 < n <= len(titles) for n in details), "Check detail indices")
            for n, title in enumerate(titles, 1):
                p.evaluate("n => go(n)", n)
                for detail in [False, True] if n in details else [False]:
                    if detail:
                        p.keyboard.press("d")
                    key = f"slide-{n:02d}" + ("-details" if detail else "")
                    p.evaluate(
                        """async () => {await document.fonts.ready;await Promise.all([...document.images].map(img=>img.decode()));await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));}"""
                    )
                    el = p.evaluate(
                        """() => ({number:page,detail:expanded,headline:document.querySelector('main h1')?.innerText || document.title,broken:[...document.images].filter(e=>!e.naturalWidth).length,wordCount:document.querySelector('main').innerText.length,table:document.querySelectorAll('main tbody tr').length})"""
                    )
                    require(
                        el["number"] == n
                        and el["detail"] == detail
                        and not el["broken"]
                        and el["wordCount"] > 4,
                        f"Incomplete {key}: {el}",
                    )
                    if n == 29 and detail:
                        require(
                            el["table"] >= 4,
                            f"No four-row office table on page 29: {el}",
                        )
                    png = p.screenshot(
                        type="png", animations="disabled", scale="css", caret="hide"
                    )
                    im = Image.open(io.BytesIO(png)).convert("RGB")
                    require(
                        im.size == (W, H) and max(ImageStat.Stat(im).stddev) > 10,
                        f"Blank or wrong resolution {key}",
                    )
                    # Preserve UI text losslessly, JPEG only on photo-heavy pages.
                    if len(png) > 485_000:
                        dest = run / (key + ".jpg")
                        im.save(dest, "JPEG", quality=94, subsampling=0, optimize=True)
                    else:
                        dest = run / (key + ".png")
                        dest.write_bytes(png)
                    shots.append(
                        dict(
                            key=key,
                            number=n,
                            title=title,
                            detail=detail,
                            headline=el["headline"],
                            file=dest.name,
                        )
                    )
        finally:
            browser.close()
    require(not errors, repr(errors[:5]))
    (run / "shots.json").write_text(json.dumps(shots, ensure_ascii=False, indent=1))
    return shots


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--details", default="13,17,27,29")
    parser.add_argument("--expected", type=int, default=32)
    args = parser.parse_args()
    src = args.source.expanduser().resolve()
    dest = args.output.expanduser().resolve()
    require(
        not dest.exists() and dest.suffix.lower() == ".pdf", "Choose a new .pdf file"
    )
    dest.parent.mkdir(exist_ok=True, parents=True)
    detail = {int(n) for n in args.details.split(",") if n}
    run = Path(tempfile.mkdtemp(prefix="render-", dir=dest.parent))
    shots = render(src, detail, args.expected, run)
    pdf_stage(run)
    info = subprocess.check_output(["pdfinfo", str(run / "deck.pdf")]).decode()
    require(
        int(re.search(r"Pages:\s+(\d+)", info).group(1)) == len(shots), "pdfinfo count"
    )
    for i, shot in enumerate(shots, 1):
        if (
            shot["number"] in (1, 29, len([s for s in shots if not s["detail"]]))
            or shot["detail"]
        ):
            subprocess.run(
                [
                    "pdftoppm",
                    "-q",
                    "-png",
                    "-f",
                    str(i),
                    "-l",
                    str(i),
                    "-singlefile",
                    "-scale-to",
                    "1280",
                    str(run / "deck.pdf"),
                    str(run / (shot["key"] + "-proof")),
                ],
                check=True,
            )
    os.replace(run / "deck.pdf", dest)
    print(
        json.dumps(
            dict(
                pdf=str(dest),
                bytes=dest.stat().st_size,
                sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),
                web_pages=sum(not s["detail"] for s in shots),
                pdf_pages=len(shots),
                extra_details=sorted(detail),
                office_pages=[i for i, s in enumerate(shots, 1) if s["number"] == 29],
                proofs=str(run),
            ),
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
