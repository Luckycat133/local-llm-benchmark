from playwright.sync_api import sync_playwright
from pathlib import Path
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
url = web.as_uri()
record = {}
with sync_playwright() as pw:
    b = pw.chromium.launch(
        channel="chromium",
        headless=True,
        args=["--disable-gpu", "--enable-unsafe-swiftshader"],
    )
    for level in (5, 3, 0):
        p = b.new_page(offline=True, viewport=dict(width=800, height=500))
        p.goto(url + "#smoke:" + str(level))
        p.wait_for_function("window.__smokeOK===true")
        if level == 5:
            x = p.evaluate(
                """()=>{let before=exitLabel();for(let it of G.rt.items)pickupItem(it);let ready=exitLabel();exitAct();for(let i=0;i<240;i++) updateLevelAnim(0.05,i/20);let msg=exitLabel();exitAct();return {before,ready,msg,opened:G.rt.exitRT.passable,unlocked:G.flags.unlocked,count:collectedOf(G.def),timer:String(G.flags.redOpenT),state:G.state,toast:G.ui.toast.textContent}}"""
            )
        if level == 3:
            x = p.evaluate(
                """()=>{let code=G.data.code,notes=[];for(let it of G.rt.items){pickupItem(it);notes.push(fileTextFor(Number(it.data.id.slice(-1))).match(/【 (\\d) 】/)[1]);closeNote()}exitAct();let fromNotes=notes.join('')+notes[2];for(let n of fromNotes)kpPress(n);kpSubmit();let msg=G.ui.kpMsg.textContent,checks=[];for(let j=1;j<=50;j++){let c=genLevelData(LEVELS[3],j).code;if(c[2]!==c[3])checks.push([j,c])}return {code,fromNotes,msg,conflicts:checks.length,example:checks[0]}}"""
            )
        if level == 0:
            p.close()
            p = b.new_page(offline=True, viewport=dict(width=950, height=590))
            p.goto(url + "#smoke:0near")
            p.wait_for_function("window.__smokeOK===true")
            x = {"before": p.evaluate("G.ui.prompt.textContent")}
            p.keyboard.press("e")
            p.wait_for_timeout(250)
            x["after"] = p.evaluate("[G.save.collected,objText()]")
        print(level, x, flush=True)
        record[str(level)] = x
        (out / "probe.json").write_text(
            json.dumps(record, ensure_ascii=False, indent=2)
        )
        p.close()
    b.close()
