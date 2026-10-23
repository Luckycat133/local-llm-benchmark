// 博物馆界面：标题页 / HUD / 铭牌 / 日志 / 变形字幕
export class UI {
  constructor(){
    const mk = (cls, html) => { const d=document.createElement('div'); d.className=cls; if(html!=null) d.innerHTML=html; document.body.appendChild(d); return d; };
    this.title = mk('overlay', `
      <div class="kicker">MUSEUM OF MECHANICAL LIFE</div>
      <h1>从未存在过的<br>机械生命博物馆</h1>
      <div class="en mono">THAT NEVER EXISTED · EST. 无年</div>
      <div class="rule"></div>
      <ul>
        <li><b>呼吸</b>每一件展品的胸腔都在起伏，核心随呼吸明灭</li>
        <li><b>捕食</b>金色养料孢子在厅内漂浮，饥饿的机械生物会追踪并吞食它们</li>
        <li><b>繁殖</b>能量满溢时，成体会分裂出更小的下一代</li>
        <li><b>衰老</b>机龄渐长，镀层锈蚀、动作迟滞，直至停止运转、零件散落</li>
        <li><b>触碰</b>靠近后点击（或轻点）可改变它：色相、体型、速度、甲片</li>
        <li><b>变形</b>展厅之间没有门，空间本身会连续地、不可能地折叠</li>
      </ul>
      <div class="warn mono">W A S D 移动 · 鼠标 环视 · SHIFT 疾行 · E 投喂 · 1–5 直达展厅 · M 静音</div>
      <button id="enter">进入博物馆</button>
    `);
    this.pause = mk('overlay', `<p>已暂停 · 点击画面继续环视</p>`);
    this.title.id='title'; this.pause.id='pause';
    this.warp = mk('overlay', `<div class="vortex"></div><div class="word"><span id="warpNm"></span><small id="warpEn"></small></div>`);
    this.warp.id='warp';
    this.warp.style.display='none'; this.warp.style.pointerEvents='none';
    this.hallTag = mk('hud', `<div class="idx mono" id="hIdx"></div><div class="nm" id="hNm"></div><div class="sub mono" id="hSub"></div>`);
    this.hallTag.style.cssText='position:fixed;left:28px;top:24px';
    this.stats = mk('hud', `<span class="mono">馆藏时间 <b id="sClock">00:00</b><br>本厅个体 <b id="sCount">0</b> / <b id="sCap">0</b><br>总世代峰值 <b id="sGen">1</b></span>`);
    this.stats.style.cssText='position:fixed;right:28px;top:24px;text-align:right';
    this.log = mk('hud'); this.log.id='log'; this.log.style.cssText='position:fixed;left:28px;bottom:26px';
    this.hint = mk('hud'); this.hint.id='hint'; this.hint.style.cssText='position:fixed;left:50%;bottom:118px;transform:translateX(-50%)';
    this.plate = mk('hud', `<div class="nm" id="pNm"></div><div class="row mono" id="pRow"></div>
      <div class="row mono">能量<span class="bar"><i id="pBar" style="width:50%"></i></span><b id="pEn">50</b>%</div>
      <div class="act mono">点击 · 触碰改变&nbsp;&nbsp;&nbsp;E · 投喂</div>`);
    this.plate.id='plate'; this.plate.style.cssText='position:fixed;left:50%;bottom:34px;transform:translateX(-50%);text-align:center';
    this.keys = mk('hud mono', 'WASD 移动 · 鼠标 环视<br>SHIFT 疾行 · E 投喂<br>1–5 直达展厅 · M 静音');
    this.keys.style.cssText='position:fixed;right:28px;bottom:26px;text-align:right;font-size:10px;line-height:2;letter-spacing:.18em;color:#5f5a48';
    this.vig = mk(''); this.vig.id='vignette';
    this.grain = mk(''); this.grain.id='grain';
    this.el = id => document.getElementById(id);
    this.started = 0; this.peakGen = 1;
  }
  onEnter(fn){ this.el('enter').addEventListener('click', fn); }
  onPause(fn){ this.pause.addEventListener('click', fn); }
  hideTitle(){ this.title.classList.add('gone'); }
  pause(show){ this.pause.classList.toggle('show', show); }
  hall(i, def){
    this.el('hIdx').textContent = `第 ${i+1} 厅 / 共 5 厅`;
    this.el('hNm').textContent = def.name;
    this.el('hSub').textContent = def.en;
    this.el('sCap').textContent = def.cap;
  }
  setCount(n){ this.el('sCount').textContent = n; }
  setGen(g){ if(g>this.peakGen) this.peakGen=g; this.el('sGen').textContent = this.peakGen; }
  setClock(t){
    const m = String(Math.floor(t/60)).padStart(2,'0'), s = String(Math.floor(t%60)).padStart(2,'0');
    this.el('sClock').textContent = `${m}:${s}`;
  }
  setNow(t){ this.now = t; }
  log(msg){
    const d = document.createElement('div');
    const t = this.now || 0;
    const stamp = `${String(Math.floor(t/60)).padStart(2,'0')}:${String(Math.floor(t%60)).padStart(2,'0')}`;
    d.textContent = `[${stamp}] ${msg}`;
    this.log.appendChild(d);
    while(this.log.children.length>5) this.log.removeChild(this.log.firstChild);
  }
  plateShow(p){
    this.plate.classList.add('show');
    this.el('pNm').textContent = p.name;
    this.el('pRow').textContent = `状态 ${p.status} · 机龄 ${p.age} 机年 · 第 ${p.gen} 代 · 体型 ×${p.size}`;
    this.el('pBar').style.width = p.energy+'%';
    this.el('pEn').textContent = p.energy;
  }
  plateEnergy(e){ this.el('pBar').style.width = e+'%'; this.el('pEn').textContent = e; }
  plateHide(){ this.plate.classList.remove('show'); }
  hintShow(t){ this.hint.textContent = t; this.hint.classList.add('show'); }
  hintHide(){ this.hint.classList.remove('show'); }
  warp(name, en){
    this.el('warpNm').textContent = name;
    this.el('warpEn').textContent = en;
    const w = this.warp;
    w.style.display='block'; w.classList.remove('show');
    void w.offsetWidth; w.classList.add('show');
    setTimeout(()=>{ w.style.display='none'; w.classList.remove('show'); }, 3300);
  }
}
