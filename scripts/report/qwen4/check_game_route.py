from pathlib import Path
import json, re
from playwright.sync_api import sync_playwright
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
url = web.as_uri()
report = dict(
    mode="scripted interaction checks using native pickups and exits, not an unaided playthrough",
    errors=[],
    steps=[],
)


def dump():
    (out / "chain.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))


with sync_playwright() as pw:
    br = pw.chromium.launch(
        channel="chromium",
        headless=True,
        args=["--disable-gpu", "--enable-unsafe-swiftshader"],
    )
    p = br.new_page(offline=True, viewport=dict(width=900, height=560))
    p.on("pageerror", lambda e: report["errors"].append(str(e)[:240]))
    p.route("http**", lambda r: r.abort())
    p.goto(url + "#smoke:0")
    p.wait_for_function("window.__smokeOK")
    for i in range(6):
        p.wait_for_function('n=>G.state==="playing" && G.save.li===n', arg=i)
        if i in (0, 2, 5):
            p.wait_for_timeout(450)
            p.screenshot(path=str(out / ("scene" + str(i) + ".png")))
        item = p.evaluate("""()=>{const row={level:G.save.li,location:G.def.title,atStart:exitLabel(),inventoryBefore:collectedOf(G.def),notes:[]};
   for(const rec of G.rt.items){pickupItem(rec);
    if(G.state==='note'){row.notes.push([rec.data.id, G.ui.note.innerText]);closeNote()}
   }
   row.inventoryAfter=collectedOf(G.def);
   if(G.def.id===0)G.acts.find(x=>x.label().includes('装上保险丝')).act();
   if(G.def.id===5||G.def.id===3)exitAct();
   row.action=exitLabel();return row;
  }""")
        print(item, flush=True)
        report["steps"].append(item)
        dump()
        if i == 3:
            parts = [
                re.search("【 ([0-9]) 】", text)[1]
                for key, text in sorted(item["notes"])
            ]
            digits = "".join(parts) + parts[-1]
            p.keyboard.type(digits)
            p.keyboard.press("Enter")
            p.wait_for_function("G.flags.codeOK")
            item["code"] = digits
        if i in (2, 4):
            p.wait_for_timeout(4600)
        progress = p.evaluate(
            """()=>{for(let i=0;i<250;i++)updateLevelAnim(.05,i/20);const desc=exitLabel(),timer=G.flags.redOpenT;exitAct();return {desc,timer,state:G.state,canPass:!!G.rt.exitRT.passable}}"""
        )
        item.update(progress)
        print(progress, flush=True)
        dump()
        assert progress["state"] == "transition"
    p.wait_for_function('G.state==="ending"')
    p.wait_for_selector("#end.show")
    p.wait_for_timeout(1200)
    report["end"] = p.evaluate(
        "()=>[G.state,G.ui.endText.textContent.slice(0,32),G.save.li]"
    )
    p.screenshot(path=str(out / "ending.png"))
    print(report["end"], report["errors"])
    dump()
    br.close()
