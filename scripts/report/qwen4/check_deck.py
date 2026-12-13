from pathlib import Path
from playwright.sync_api import sync_playwright
import json
import argparse

if not __debug__:
    raise RuntimeError("Run without -O so all checks execute")
parser = argparse.ArgumentParser()
parser.add_argument("source", type=Path)
parser.add_argument("output", type=Path)
opts = parser.parse_args()
web = opts.source.resolve(strict=True)
out = opts.output.resolve()
out.mkdir(parents=True, exist_ok=False)
errors = []
results = []
demos = set()
with sync_playwright() as w:
    b = w.chromium.launch(
        channel="chromium",
        headless=True,
        args=["--disable-gpu", "--enable-unsafe-swiftshader"],
    )
    p = b.new_page(
        offline=True, viewport=dict(width=1920, height=1080), reduced_motion="reduce"
    )
    p.set_default_timeout(30000)
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("requestfailed", lambda req: errors.append(req.url[:126]))
    p.goto((web / "index.html").as_uri())

    def ready():
        p.evaluate(
            "Promise.all([...document.images].map(i=>i.decode().catch(()=>false)))"
        )

    def check(name, save=False):
        ready()
        issues = p.evaluate("""()=>{let m=document.querySelector('main'),f=m.querySelector('.foot'),hs=m.querySelector('.head'),su=m.querySelector('.sub'),bb=m.querySelector('.body'),b=e=>e.getBoundingClientRect(),result=[];if(!f)return result;let slim=m.classList.contains("focus");
  if(b(f).bottom>975)result.push(['footer',b(f).bottom]);if(b(bb.firstElementChild).top<b(su).bottom+3)result.push(['top',b(bb.firstElementChild).top-b(su).bottom]);if(!slim&&b(bb.lastElementChild).bottom>b(f).top-2)result.push(['bot',b(bb.lastElementChild).bottom-b(f).top]);if(b(hs.querySelector('h1')).height>100)result.push('h1wrap');
  for(let e of m.querySelectorAll('*')){if(e instanceof SVGElement)continue;if(!e.getClientRects().length)continue;let a=b(e);if(a.right>1845||a.left<74||a.bottom>984||e.scrollWidth>e.clientWidth+4&&e.clientWidth>0&&!e.matches('button,.paper,.body,.track,span'))result.push([e.className||e.tagName,Math.round(a.x),Math.round(a.right),Math.round(a.bottom),e.scrollWidth-e.clientWidth]);if(e.tagName=='IMG'&&e.naturalWidth<1)result.push(e.src)}return result}""")
        if issues:
            print(name, issues[:5], flush=True)
        results.append([name, issues])
        if save:
            p.screenshot(path=str(out / (name + ".png")))
        for elem in p.locator("main [data-demo]").all():
            demos.add(elem.get_attribute("data-demo"))

    for i in range(1, 33):
        p.evaluate("(i)=>go(i)", i)
        assert p.locator("#toStudio").get_attribute(
            "href"
        ) == "studio.html?slide=" + str(i)
        check(f"{i:02}-page", True)
        start = p.evaluate("state()")
        for k in range(p.locator("main [data-choice]").count()):
            o = p.locator("main [data-choice]").nth(k)
            n = int(o.get_attribute("data-choice"))
            if n == start:
                continue
            o.click()
            check(f"{i:02}-alt{n}", True)
        if i == 20:
            for k in range(11):
                p.locator(f'[data-pt="{k}"]').dispatch_event("click")
                check("point" + str(k))
        if i > 1:
            p.keyboard.press("d")
            assert p.evaluate("expanded")
            if i == 29:
                assert "四件工作" in p.locator("main h1").inner_text()
            if i == 30:
                assert "Burst" in p.locator("main h1").inner_text()
            check(f"{i:02}-detail", True)
            old = p.evaluate("state()")
            for j in range(p.locator("main [data-choice]").count()):
                if j == old:
                    continue
                p.locator("main [data-choice]").nth(j).click()
                check(f"{i:02}-detail{j}", True)
            p.keyboard.press("Escape")
            assert not p.evaluate("expanded")
        p.keyboard.press("n")
        assert len(p.locator("#panel p").inner_text()) > 50
        p.keyboard.press("Escape")
        p.keyboard.press("s")
        assert p.locator("#panel a").count() > 0
        p.keyboard.press("Escape")
    for n in (22, 23):
        p.evaluate("(n)=>go(n)", n)
        p.locator("input[type=range]").fill("1")
        check("calc" + str(n))
    p.keyboard.press("g")
    assert p.locator(".directory button").count() == 32
    p.locator('[data-go="14"]').last.click()
    assert p.evaluate("page") == 14
    p.locator("[data-act=prompts]").click()
    assert p.locator("#panel [data-demo]").count() == 7
    p.keyboard.press("Escape")
    p.keyboard.press("f")
    p.wait_for_function("!!document.fullscreenElement", timeout=3000)
    p.keyboard.press("f")
    p.wait_for_function("!document.fullscreenElement", timeout=3000)
    p.locator('main [data-demo="01"]').click()
    p.frame_locator("iframe").locator("body").wait_for(state="attached")
    p.locator("#variants").select_option("01-unsloth")
    assert p.locator("iframe").get_attribute("src") == "demos/01-unsloth.html"
    p.frame_locator("iframe").locator("body").wait_for(state="attached")
    p.locator("[data-act=exit]").click()
    p.locator('main [data-demo="06"]').click()
    assert p.locator("iframe").count() == 1
    p.frame_locator("iframe").locator("body").wait_for(state="attached")
    p.locator("[data-act=phone]").click()
    assert p.locator("iframe").evaluate("e=>e.clientWidth") == 390
    p.locator("[data-act=exit]").click()
    assert not p.locator("iframe").count()
    p.keyboard.press("t")
    p.keyboard.press("t")
    p.keyboard.press("ArrowRight")
    assert p.evaluate("page") == 15
    p.evaluate("go(22)")
    p.locator("#tariff").fill("1")
    assert p.locator("#costM").inner_text() == "¥0.176"
    p.evaluate("go(23)")
    p.locator("#hit").fill("100")
    assert p.locator("#cloud").inner_text() == "¥2.44"
    p.evaluate("states[24]=0;go(24);showDetail();states[page]=0;render(false)")
    p.locator("main [data-img]").first.click()
    ready()
    assert p.locator("#panel img").evaluate("i=>i.naturalWidth>0")
    p.keyboard.press("Escape")
    for res in [(1440, 900), (390, 844), (844, 390)]:
        p.set_viewport_size(dict(zip(["width", "height"], res)))
        p.evaluate("sizing()")
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
    b.close()
    (out / "qa.json").write_text(
        json.dumps(
            dict(checks=results, errors=errors, demos=sorted(demos)),
            ensure_ascii=False,
            indent=1,
        )
    )
    print(
        "checked", len(results), "demos", len(demos), "errors", errors[:4], flush=True
    )


if errors or any(issues for _, issues in results):
    raise SystemExit(1)
