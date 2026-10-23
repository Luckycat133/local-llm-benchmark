#!/usr/bin/env python3
"""DeepSeek V4 Flash Q8 Context Scan — cache mode, KV-cache hot, no output limit"""
import http.client, json, time, os, random
from pathlib import Path
from datetime import datetime

OUT = Path.home() / "deepseek-v4-benchmark"
OUT.mkdir(exist_ok=True)
RESULTS = OUT / "ctx_scan.json"
MODEL = "deepseek-v4-flash:q8"

# ============================================================
def api(path, body=None, timeout=10800):
    c = http.client.HTTPConnection("127.0.0.1", 11434, timeout=timeout)
    c.request("POST" if body else "GET", path,
              body=json.dumps(body) if body else None,
              headers={"Content-Type":"application/json"} if body else {})
    r = c.getresponse()
    data = json.loads(r.read().decode())
    c.close()
    return data

def swap_gb():
    import subprocess
    s = subprocess.run(["sysctl","vm.swapusage"], capture_output=True, text=True)
    p = s.stdout.strip().split()
    for i,x in enumerate(p):
        if x=="used": return float(p[i+2].rstrip("M"))/1024 if i+2<len(p) else float(p[i+1].rstrip("M"))/1024
    return -1

def ps_models():
    return api("/api/ps").get("models",[])

# ============================================================
FILLER = ["system","config","analysis","module","process","implementation",
          "runtime","interface","protocol","benchmark","validation","review"]

def gen_fill(n):
    import random; random.seed(42)
    lines=[]; t=0
    while t<n*4:
        lines.append(f"s{t:07d} "+" ".join(random.choice(FILLER) for _ in range(8)))
        t+=len(lines[-1])
    return "\n".join(lines)

# ============================================================
def do_test(target_ctx, markers, accumulated):
    label = f"{target_ctx//1024}K"
    new = gen_fill(target_ctx//2)
    accumulated += new
    cl = len(accumulated)

    # Insert 3 markers at 5%, 50%, 95%
    ms = {0.05:f"\n\nHIDDEN PASSPHRASE: {markers[0]}\n\n",
          0.50:f"\n\nHIDDEN PASSPHRASE: {markers[1]}\n\n",
          0.95:f"\n\nHIDDEN PASSPHRASE: {markers[2]}\n\n"}
    parts=[]; cur=0
    for pos in sorted(ms):
        ip=int(cl*pos)
        parts.extend([accumulated[cur:ip],ms[pos]])
        cur=ip
    parts.append(accumulated[cur:])
    prompt = "".join(parts)
    q = "\n\nList every HIDDEN PASSPHRASE found above. Output only the passphrases, one per line. No other text.\n\n"

    sw_before = swap_gb()
    t0 = time.time()
    try:
        r = api("/api/generate",{"model":MODEL,"prompt":prompt+q,"stream":False,
            "options":{"temperature":0,"num_ctx":target_ctx}})
    except Exception as e:
        return {"error":str(e)[:200],"swap_after":swap_gb(),"model_alive":len(ps_models())>0}

    wall = time.time()-t0
    pc=r["prompt_eval_count"]; pd=max(r["prompt_eval_duration"],1)/1e9
    ec=r["eval_count"]; ed=max(r["eval_duration"],1)/1e9
    resp = r.get("response","")
    sw_after = swap_gb()
    alive = len(ps_models())>0

    b=markers[0].lower() in resp.lower()
    m=markers[1].lower() in resp.lower()
    e=markers[2].lower() in resp.lower()

    return {"level":label,"target":target_ctx,"tokens":pc,"prefill":round(pc/pd,1),
            "decode":round(max(ec,1)/max(ed,0.001),1),"wall":round(wall,1),
            "b":b,"m":m,"e":e,"nia":b and m and e,
            "swap_before":round(sw_before,2),"swap_after":round(sw_after,2),
            "alive":alive,"output_tokens":ec,"response":resp[:300]}

# ============================================================
def main():
    print("DeepSeek V4 Flash Q8 Context Scan")
    print("-"*70)
    print(f"{'Level':>6s} │ {'Tokens':>7s} │ {'Prefill':>7s} │ {'Decode':>7s} │ {'Time':>6s} │ {'B M E':^9s} │ {'Swap':>6s}")
    print("-"*70)

    # Clean old, cold load
    if RESULTS.exists(): os.remove(RESULTS)
    _=api("/api/generate",{"model":MODEL,"prompt":".","stream":False,"options":{"num_predict":1},"keep_alive":0},timeout=120)
    time.sleep(3)
    _=api("/api/generate",{"model":MODEL,"prompt":"Init.","stream":False,"options":{"num_predict":5,"num_ctx":131072}},timeout=180)
    print(f"  Loaded (151GB, 100% GPU)\n")

    # Baseline ×3
    for i in range(3):
        r=api("/api/generate",{"model":MODEL,"prompt":"Write 512 tokens about AI inference.","stream":False,"options":{"temperature":0}})
        dc=r["eval_count"]/max(r["eval_duration"],1)*1e9
        print(f"  baseline #{i+1}: decode={dc:.1f} tok/s, {r['eval_count']}t in {r['total_duration']/1e9:.0f}s")
        save({"t":f"BL-{i+1}","decode_tok_s":round(dc,1),"output_tokens":r["eval_count"]})

    # Context scan
    targets=[8192,16384,32768,65536,98304,131072,163840,196608,
             229376,245760,262144,294912,327680,393216,458752,524288,
             655360,786432,917504,1048576]
    acc=""; prev_pt=21

    for tgt in targets:
        if tgt>131072:
            print(f"\n  ⚡ Reloading ctx={tgt}...")
            _=api("/api/generate",{"model":MODEL,"prompt":".","stream":False,"options":{"num_predict":1},"keep_alive":0},timeout=120)
            time.sleep(3)
            _=api("/api/generate",{"model":MODEL,"prompt":"Go.","stream":False,"options":{"num_predict":5,"num_ctx":tgt}},timeout=300)
            acc=""

        random.seed(42)
        mk=[f"ZX{random.randint(10,99)}_A",f"BQ{random.randint(10,99)}_B",f"CT{random.randint(10,99)}_C"]
        r=do_test(tgt,mk,acc)
        acc = acc + gen_fill(tgt//2) if "error" not in r else acc

        if "error" in r:
            print(f"  💥 {tgt//1024}K: {r['error'][:80]} (alive={r['model_alive']})")
            save({"t":f"C-{tgt//1024}K","error":r["error"],"alive":r["model_alive"]})
            if not r["model_alive"]: break
            continue

        ch = round(1-(r["tokens"]-prev_pt)/r["tokens"],3) if prev_pt and r["tokens"]>prev_pt else None
        prev_pt=r["tokens"]
        bme=f"{'✅' if r['b'] else '❌'} {'✅' if r['m'] else '❌'} {'✅' if r['e'] else '❌'}"
        emoji="✅" if r["nia"] else "⚠️"
        print(f"  {emoji} {r['level']:<3s} │ {r['tokens']:>7,} │ {r['prefill']:>6.0f}t/s │ {r['decode']:>6.1f}t/s │ {r['wall']:>5.0f}s │ {bme} │ {r['swap_after']:.1f}G")

        save({"t":f"C-{tgt//1024}K","tokens":r["tokens"],"prefill":r["prefill"],"decode":r["decode"],
              "wall":r["wall"],"b":r["b"],"m":r["m"],"e":r["e"],"nia":r["nia"],
              "swap":r["swap_after"],"cache_hit":ch,"alive":r["alive"],"markers":mk})

        if not r["alive"]:
            print(f"\n  🛑 Model died at {r['level']}")
            break

    print(f"\n  Done → {RESULTS}")

def save(d):
    existing=[]
    if RESULTS.exists():
        with open(RESULTS) as f:
            try: existing=json.load(f)
            except: pass
    existing.append(d)
    t=str(RESULTS)+".tmp"
    with open(t,"w") as f: json.dump(existing,f,indent=2)
    os.replace(t,str(RESULTS))

if __name__=="__main__":
    main()
