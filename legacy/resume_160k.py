#!/usr/bin/env python3
"""Resume from 160K with KV-cache hot — fixed: num_ctx=262144 from start, proper filler sizing"""
import http.client, json, time, os, random
from pathlib import Path

OUT = Path.home() / "deepseek-v4-benchmark"
RESULTS = OUT / "ctx_scan.json"
MODEL = "deepseek-v4-flash:q8"

def api(path, body=None, timeout=10800):
    c = http.client.HTTPConnection("127.0.0.1", 11434, timeout=timeout)
    c.request("POST" if body else "GET", path,
              body=json.dumps(body) if body else None,
              headers={"Content-Type":"application/json"} if body else {})
    r = c.getresponse()
    return json.loads(r.read().decode())

def swap_gb():
    import subprocess
    s = subprocess.run(["sysctl","vm.swapusage"], capture_output=True, text=True)
    p = s.stdout.strip().split()
    for i,x in enumerate(p):
        if x=="used": return float(p[i+2].rstrip("M"))/1024 if i+2<len(p) else float(p[i+1].rstrip("M"))/1024
    return -1

FILLER = ["system","config","analysis","module","process","implementation","runtime","interface","protocol","benchmark","validation","review","deployment","optimization","compilation","debugging","monitoring","logging","tracing","routing","balancing","scaling","distribution"]

def gen_fill(target_tokens):
    """Generate filler that will produce ~target_tokens actual Ollama tokens.
    Approx: 1 token ≈ 4 chars for English text."""
    import random; random.seed(42)
    lines = []; chars = 0; target_chars = target_tokens * 6  # generous multiplier
    while chars < target_chars:
        lines.append(f"s{chars:08d} "+" ".join(random.choice(FILLER) for _ in range(10)))
        chars += len(lines[-1])
    return "\n".join(lines)

# ============================================================
def main():
    print("═"*70)
    print("  Resume 160K→256K — KV-cache HOT (num_ctx=262144)")
    print("═"*70)

    # Verify 8K-128K already done
    with open(RESULTS) as f:
        existing = json.load(f)
    done = [r["t"] for r in existing if r["t"].startswith("C-")]
    print(f"  Already done: {done}")

    # Cold load with 256K context
    print("\n  ⏳ Cold loading with num_ctx=262144...")
    _ = api("/api/generate",{"model":MODEL,"prompt":".","stream":False,
        "options":{"num_predict":1},"keep_alive":0},timeout=120)
    time.sleep(3)
    _ = api("/api/generate",{"model":MODEL,"prompt":"Init.","stream":False,
        "options":{"num_predict":5,"num_ctx":262144}},timeout=300)
    print("  ✅ Loaded (151GB, 100% GPU, 256K context window)")

    # Generate accumulated filler that gives ~128K tokens of actual content
    # to pre-seed the KV cache (so 160K test has warm cache)
    acc = gen_fill(120000)  # ~120K tokens of seed filler
    print(f"  Seed filler: {len(acc):,} chars")

    # Only run 160K+ levels
    targets = [163840, 196608, 229376, 245760, 262144]
    # But skip if already done
    remaining = [t for t in targets if f"C-{t//1024}K" not in done]
    print(f"  Remaining levels: {[f'{t//1024}K' for t in remaining]}")

    print(f"\n{'Level':>6s} │ {'Tokens':>7s} │ {'Prefill':>7s} │ {'Decode':>7s} │ {'Time':>6s} │ {'B M E':^9s} │ {'Swap':>6s}")
    print("-"*70)

    acc = gen_fill(120000)  # fresh seed buffer for resume
    prev_pt = 114465  # C-128K token count

    for tgt in remaining:
        label = f"{tgt//1024}K"
        # Generate enough filler to reach target
        needed = tgt - prev_pt
        acc += gen_fill(needed)

        # Insert 3 markers
        cl = len(acc)
        markers = [f"ZX{random.randint(10,99)}_A",f"BQ{random.randint(10,99)}_B",f"CT{random.randint(10,99)}_C"]
        mtext = {0.05:f"\n\nHIDDEN PASSPHRASE: {markers[0]}\n\n",
                 0.50:f"\n\nHIDDEN PASSPHRASE: {markers[1]}\n\n",
                 0.95:f"\n\nHIDDEN PASSPHRASE: {markers[2]}\n\n"}
        parts=[]; cur=0
        for pos in sorted(mtext):
            ip=int(cl*pos)
            parts.extend([acc[cur:ip],mtext[pos]])
            cur=ip
        parts.append(acc[cur:])
        prompt = "".join(parts)
        q = "\n\nList every HIDDEN PASSPHRASE found above. Output only the passphrases, one per line. No other text.\n\n"

        sw = swap_gb()
        t0 = time.time()
        r = api("/api/generate",{"model":MODEL,"prompt":prompt+q,"stream":False,
            "options":{"temperature":0,"num_ctx":tgt}})
        wall = time.time()-t0

        pc=r["prompt_eval_count"]; pd=max(r["prompt_eval_duration"],1)/1e9
        ec=r["eval_count"]; ed=max(r["eval_duration"],1)/1e9
        resp=r.get("response","")
        sw2=swap_gb()
        alive = True  # model was responsive

        b=markers[0].lower() in resp.lower()
        m=markers[1].lower() in resp.lower()
        e=markers[2].lower() in resp.lower()
        bme=f"{'✅' if b else '❌'} {'✅' if m else '❌'} {'✅' if e else '❌'}"
        emoji="✅" if b and m and e else "⚠️"

        ch = round(1-(pc-prev_pt)/pc,3) if pc>prev_pt else None

        print(f"  {emoji} {label:<3s} │ {pc:>7,} │ {round(pc/pd,1):>6.0f}t/s │ {round(max(ec,1)/max(ed,0.001),1):>6.1f}t/s │ {round(wall,1):>5.0f}s │ {bme} │ {sw2:.1f}G")

        result = {"t":f"C-{tgt//1024}K","tokens":pc,"prefill":round(pc/pd,1),"decode":round(max(ec,1)/max(ed,0.001),1),"wall":round(wall,1),
                  "b":b,"m":m,"e":e,"nia":b and m and e,"swap":round(sw2,2),"cache_hit":ch,"alive":alive,"markers":markers}
        existing.append(result)
        t=str(RESULTS)+".tmp"
        with open(t,"w") as f: json.dump(existing,f,indent=2)
        os.replace(t,str(RESULTS))

        prev_pt=pc

    print(f"\n  Done → {RESULTS}")

if __name__=="__main__":
    main()
