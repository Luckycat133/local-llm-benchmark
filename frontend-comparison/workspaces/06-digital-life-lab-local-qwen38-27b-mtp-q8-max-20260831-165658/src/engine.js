// 数字生命实验室 · 核心模拟引擎
const TAU = Math.PI * 2;
const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const lerp = (a, b, t) => a + (b - a) * t;
const rand = (a = 1, b) => (b === undefined ? Math.random() * a : a + Math.random() * (b - a));
const dist2 = (ax, ay, bx, by) => { const dx = ax - bx, dy = ay - by; return dx * dx + dy * dy; };
const angDiff = (a, b) => { let d = (b - a) % TAU; if (d > Math.PI) d -= TAU; if (d < -Math.PI) d += TAU; return d; };

const HUE_WORDS = [
  [25, '绯烬'], [55, '灼金'], [95, '荧黄'], [150, '翠流'], [195, '苍澜'],
  [250, '幽蓝'], [290, '紫霭'], [330, '樱雾'], [361, '绯烬'],
];
const hueWord = h => (HUE_WORDS.find(w => h < w[0]) || HUE_WORDS[0])[1];

export class Lab {
  constructor(canvas, logEl, statEls) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
    this.trail = document.createElement('canvas');
    this.tctx = this.trail.getContext('2d');
    this.stars = document.createElement('canvas');
    this.logEl = logEl;
    this.statEls = statEls;
    this.env = { light: 0.62, temp: 0.48, gravity: 0.30, sound: 0.42, time: 0.5 };
    this.orgs = [];
    this.motes = [];
    this.ripples = [];
    this.sparks = [];
    this.t = 0;
    this.idc = 0;
    this.paused = false;
    this.pulseT = 0;
    this.statAcc = 0;
    this.resize();
    for (let i = 0; i < 36; i++) this.motes.push(this.newMote());
    this.hatch();
    this.hatch();
    this.log('舱体环境已建立,等待生命信号……');
  }

  resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    this.dpr = dpr;
    this.w = window.innerWidth;
    this.h = window.innerHeight;
    for (const c of [this.canvas, this.trail]) { c.width = this.w * dpr; c.height = this.h * dpr; }
    this.canvas.style.width = this.w + 'px';
    this.canvas.style.height = this.h + 'px';
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    this.tctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    this.makeStars();
  }

  makeStars() {
    const { w, h, dpr } = this;
    const c = this.stars;
    c.width = w * dpr; c.height = h * dpr;
    const g = c.getContext('2d');
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, w, h);
    const n = Math.floor((w * h) / 5500);
    for (let i = 0; i < n; i++) {
      const x = rand(w), y = rand(h), r = rand(0.4, 1.5);
      const hue = Math.random() < 0.18 ? rand(170, 330) : 222;
      g.fillStyle = `hsla(${hue},80%,82%,${rand(0.2, 0.85)})`;
      g.beginPath(); g.arc(x, y, r, 0, TAU); g.fill();
    }
    for (let i = 0; i < 6; i++) {
      const x = rand(w), y = rand(h), r = rand(120, 340), hue = rand(190, 330);
      const gr = g.createRadialGradient(x, y, 0, x, y, r);
      gr.addColorStop(0, `hsla(${hue},70%,55%,0.055)`);
      gr.addColorStop(1, 'hsla(0,0%,0%,0)');
      g.fillStyle = gr;
      g.fillRect(x - r, y - r, r * 2, r * 2);
    }
  }

  log(msg) {
    const li = document.createElement('li');
    li.innerHTML = msg;
    const ul = this.logEl;
    ul.prepend(li);
    while (ul.children.length > 9) ul.removeChild(ul.lastChild);
  }

  flow(x, y, t) {
    const s = 0.0016;
    return (Math.sin(x * s * 1.3 + t * 0.35) + Math.cos(y * s * 1.7 - t * 0.28) +
      Math.sin((x + y) * s * 0.8 + t * 0.13)) * 1.1;
  }

  newMote() {
    return { x: rand(this.w), y: rand(this.h), p: rand(TAU), e: 1 };
  }

  // 依据当前环境生成基因并放置一枚细胞
  hatch(x, y) {
    const e = this.env;
    const hue = ((e.light * 270 + rand(-34, 34)) % 360 + 360) % 360;
    const dna = {
      hue,
      sat: Math.round(lerp(68, 96, e.light)),
      size: lerp(7, 15, e.light) * rand(0.85, 1.2),
      speed: lerp(32, 98, e.temp) * rand(0.85, 1.15),
      tail: 8 + Math.floor(e.light * 7) + Math.floor(rand(0, 5)),
      wiggle: rand(0.5, 1.5),
      sound: Math.random() < 0.65 ? 1 : -1,
      wander: rand(0.6, 1.5),
      gen: 0,
    };
    const o = {
      id: ++this.idc,
      dna,
      name: hueWord(dna.hue) + '·' + this.idc + '号',
      x: x !== undefined ? x : rand(this.w * 0.2, this.w * 0.62),
      y: y !== undefined ? y : rand(this.h * 0.28, this.h * 0.72),
      vx: 0, vy: 0,
      heading: rand(TAU),
      stage: 'egg',
      eggT: 0,
      eggTime: rand(4, 7),
      energy: 0.55,
      learning: 0,
      age: 0,
      phase: rand(TAU),
      dead: false,
    };
    o.spine = Array.from({ length: dna.tail }, () => ({ x: o.x, y: o.y }));
    this.orgs.push(o);
    this.log(`一枚细胞在 <b>${hueWord(hue)}</b> 光域中凝聚 · ${o.name}`);
    return o;
  }

  hatchOut(o) {
    o.stage = 'larva';
    o.learning = 0;
    this.burst(o.x, o.y, o.dna.hue, 16);
    this.log(`<b>${o.name}</b> 破壳孵化,正在学习游动`);
  }

  split(o) {
    if (this.orgs.length >= 42) return;
    const d = o.dna;
    const md = {
      hue: ((d.hue + rand(-22, 22)) % 360 + 360) % 360,
      sat: clamp(d.sat + rand(-10, 10), 50, 100),
      size: d.size * rand(0.85, 1.12),
      speed: d.speed * rand(0.88, 1.12),
      tail: clamp(Math.round(d.tail + rand(-3, 3)), 6, 22),
      wiggle: d.wiggle * rand(0.8, 1.25),
      sound: Math.random() < 0.75 ? d.sound : -d.sound,
      wander: d.wander * rand(0.8, 1.25),
      gen: d.gen + 1,
    };
    const c = {
      id: ++this.idc,
      dna: md,
      name: hueWord(md.hue) + '·' + this.idc + '号',
      x: o.x + rand(-26, 26),
      y: o.y + rand(-26, 26),
      vx: o.vx, vy: o.vy,
      heading: o.heading + rand(-0.8, 0.8),
      stage: 'larva',
      eggT: 0, eggTime: 1,
      energy: 0.5,
      learning: 0.18,
      age: 0,
      phase: rand(TAU),
      dead: false,
    };
    c.spine = Array.from({ length: md.tail }, () => ({ x: c.x, y: c.y }));
    this.orgs.push(c);
    o.energy = 0.45;
    this.burst(c.x, c.y, md.hue, 12);
    this.log(`<b>${o.name}</b> 分裂,<b>${c.name}</b> 诞生(第 ${md.gen + 1} 世)`);
  }

  burst(x, y, hue, n) {
    for (let i = 0; i < n; i++) {
      const a = rand(TAU), v = rand(20, 130);
      this.sparks.push({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, life: rand(0.4, 1), max: 1, hue });
    }
  }

  pulse(x, y) {
    const e = this.env;
    this.ripples.push({
      x, y, r: 8,
      v: lerp(80, 230, e.sound),
      s: lerp(50, 240, 0.25 + e.sound * 0.75),
      hue: clamp(e.light * 300, 0, 360),
    });
  }

  clearAll() {
    this.orgs = [];
    this.sparks = [];
    this.ripples = [];
    this.tctx.clearRect(0, 0, this.w, this.h);
    this.log('舱体已清空,静候新的基因信号');
  }
}

// ---------- 更新 ----------
Lab.prototype.update = function (rawDt) {
  if (this.paused) return;
  const e = this.env;
  const dt = rawDt * lerp(0.25, 2.6, e.time);
  this.t += dt;

  // 声场自动脉冲
  this.pulseT += dt;
  if (e.sound > 0.04 && this.pulseT > lerp(4.5, 0.8, e.sound)) {
    this.pulseT = 0;
    this.ripples.push({
      x: this.w / 2, y: this.h / 2, r: 12,
      v: lerp(60, 170, e.sound),
      s: lerp(20, 95, e.sound),
      hue: clamp(e.light * 300, 0, 360),
    });
  }

  for (const m of this.motes) {
    m.p += dt;
    const a = this.flow(m.x, m.y, this.t * 0.7);
    m.x += Math.cos(a) * 9 * dt;
    m.y += Math.sin(a) * 9 * dt;
    if (m.x < -20) m.x = this.w + 20; if (m.x > this.w + 20) m.x = -20;
    if (m.y < -20) m.y = this.h + 20; if (m.y > this.h + 20) m.y = -20;
    if (m.e < 1) m.e = Math.min(1, m.e + dt * 0.35);
  }

  for (const r of this.ripples) { r.r += r.v * dt; r.s *= 1 - dt * 0.85; }
  this.ripples = this.ripples.filter(r => r.s > 3 && r.r < Math.max(this.w, this.h) * 0.75);

  for (const s of this.sparks) { s.x += s.vx * dt; s.y += s.vy * dt; s.vx *= 0.96; s.vy *= 0.96; s.life -= dt; }
  this.sparks = this.sparks.filter(s => s.life > 0);

  for (const o of [...this.orgs]) this.updateOrg(o, dt);
  this.orgs = this.orgs.filter(o => !o.dead);

  this.drawTrails();
  this.draw();

  this.statAcc += rawDt;
  if (this.statAcc > 0.25) { this.statAcc = 0; this.emitStats(); }
};

Lab.prototype.updateOrg = function (o, dt) {
  const e = this.env;
  const meta = lerp(0.55, 1.35, e.temp);
  o.age += dt;

  if (o.stage === 'egg') {
    o.eggT += dt * meta;
    const a = this.flow(o.x, o.y, this.t);
    o.vx = Math.cos(a) * 7;
    o.vy = Math.sin(a) * 7 + e.gravity * 14;
    o.x += o.vx * dt; o.y += o.vy * dt;
    this.contain(o, dt);
    if (o.eggT >= o.eggTime) this.hatchOut(o);
    this.followSpine(o, dt);
    return;
  }

  if (o.stage === 'larva') {
    o.learning = clamp(o.learning + dt / lerp(30, 10, e.time + 0.4), 0, 1);
    const jitter = 1 - o.learning;
    o.heading += (Math.sin(o.age * 1.7 * o.dna.wander + o.phase) * 0.9 +
      (Math.random() - 0.5) * 2.6 * jitter) * dt;
    if (o.learning >= 1) {
      o.stage = 'adult';
      this.burst(o.x, o.y, o.dna.hue, 14);
      this.log(`<b>${o.name}</b> 学会了游动,开始寻找同类`);
    }
  } else {
    // 成体:同类聚合(群体行为)+ 趋食
    let cx = 0, cy = 0, avx = 0, avy = 0, sx = 0, sy = 0, n = 0;
    for (const b of this.orgs) {
      if (b === o || b.stage !== 'adult' || b.dead) continue;
      const d2 = dist2(o.x, o.y, b.x, b.y);
      if (d2 > 250 * 250) continue;
      const d = Math.sqrt(d2) || 1;
      cx += b.x; cy += b.y; avx += b.vx; avy += b.vy; n++;
      if (d < 72) { sx += (o.x - b.x) / d; sy += (o.y - b.y) / d; }
    }
    if (n) {
      o.heading += angDiff(o.heading, Math.atan2(cy / n - o.y, cx / n - o.x)) * 0.55 * dt;
      o.heading += angDiff(o.heading, Math.atan2(avy, avx)) * 0.85 * dt;
      if (sx || sy) o.heading += angDiff(o.heading, Math.atan2(sy, sx)) * 2.6 * dt;
    }
  }

  // 趋食(成体转向最近光尘)
  let near = null, nd = 1e9;
  for (const m of this.motes) {
    if (m.e < 0.4) continue;
    const d2 = dist2(o.x, o.y, m.x, m.y);
    if (d2 < 130 * 130 && d2 < nd) { nd = d2; near = m; }
  }
  if (near && o.stage === 'adult') {
    o.heading += angDiff(o.heading, Math.atan2(near.y - o.y, near.x - o.x)) * 2.4 * dt;
  }

  // 推进(学习越好越稳定)
  const smoothness = o.stage === 'adult' ? 1 : o.learning;
  const sp = o.dna.speed * lerp(0.35, 1, smoothness) * (0.8 + 0.4 * o.energy);
  o.vx += (Math.cos(o.heading) * sp - o.vx) * Math.min(1, dt * 2.4);
  o.vy += (Math.sin(o.heading) * sp - o.vy) * Math.min(1, dt * 2.4);

  // 重力 + 流场
  o.vy += e.gravity * 46 * (o.stage === 'adult' ? 0.35 : 0.5) * dt;
  const fa = this.flow(o.x, o.y, this.t);
  o.vx += Math.cos(fa) * 15 * dt;
  o.vy += Math.sin(fa) * 15 * dt;

  // 声脉冲:亲和者被吸引,排斥者被推离
  for (const r of this.ripples) {
    const d = Math.hypot(o.x - r.x, o.y - r.y) || 1;
    const band = Math.abs(d - r.r);
    if (band < 48) {
      const push = (1 - band / 48) * r.s * o.dna.sound * dt;
      o.vx += ((o.x - r.x) / d) * push;
      o.vy += ((o.y - r.y) / d) * push;
    }
  }

  this.contain(o, dt);
  o.x += o.vx * dt;
  o.y += o.vy * dt;

  // 能量:光合作用 - 代谢 + 捕食
  let gain = 0;
  for (const m of this.motes) {
    if (dist2(o.x, o.y, m.x, m.y) < 26 * 26) { gain += 0.55; m.e -= dt * 1.5; if (m.e < 0.12) { m.e = 0; m.x = rand(this.w); m.y = rand(this.h); } }
  }
  o.energy = clamp(o.energy + (e.light * 0.042 - 0.026 * meta + gain) * dt * 0.6, 0, 1);

  if (o.energy <= 0) {
    o.dead = true;
    this.burst(o.x, o.y, o.dna.hue, 20);
    this.log(`<b>${o.name}</b> 能量耗尽,在光尘中湮灭`);
    return;
  }
  if (o.stage === 'adult' && o.energy > 0.92 && o.age > 25) this.split(o);

  this.followSpine(o, dt);
};

Lab.prototype.contain = function (o, dt) {
  const m = 44;
  if (o.x < m) o.vx += (m - o.x) * 1.5 * dt;
  if (o.x > this.w - m) o.vx -= (o.x - (this.w - m)) * 1.5 * dt;
  if (o.y < m) o.vy += (m - o.y) * 1.5 * dt;
  if (o.y > this.h - m) o.vy -= (o.y - (this.h - m)) * 1.5 * dt;
  const s = Math.hypot(o.vx, o.vy), max = o.dna.speed * 1.7 + 40;
  if (s > max) { o.vx *= max / s; o.vy *= max / s; }
};

Lab.prototype.followSpine = function (o, dt) {
  const s = o.dna.size * 0.55;
  const k = Math.min(1, dt * 11);
  let px = o.x, py = o.y;
  for (let i = 0; i < o.spine.length; i++) {
    const p = o.spine[i];
    const dx = p.x - px, dy = p.y - py;
    const d = Math.hypot(dx, dy) || 1;
    const tx = px + (dx / d) * s, ty = py + (dy / d) * s;
    p.x += (tx - p.x) * k;
    p.y += (ty - p.y) * k;
    px = p.x; py = p.y;
  }
};

Lab.prototype.emitStats = function () {
  const S = this.statEls;
  let adults = 0, eggs = 0, maxGen = 0, lsum = 0, ln = 0;
  for (const o of this.orgs) {
    if (o.stage === 'adult') adults++;
    else if (o.stage === 'egg') eggs++;
    else { lsum += o.learning; ln++; }
    if (o.dna.gen > maxGen) maxGen = o.dna.gen;
  }
  S.pop.textContent = this.orgs.length;
  S.adult.textContent = adults;
  S.egg.textContent = eggs;
  S.gen.textContent = maxGen;
  S.learn.textContent = (ln ? Math.round((lsum / ln) * 100) : 0) + '%';
};

// ---------- 渲染 ----------
Lab.prototype.drawTrails = function () {
  const e = this.env;
  const g = this.tctx;
  const fade = clamp(0.11 - e.time * 0.075, 0.015, 0.12);
  g.globalCompositeOperation = 'destination-out';
  g.fillStyle = `rgba(0,0,0,${fade})`;
  g.fillRect(0, 0, this.w, this.h);
  g.globalCompositeOperation = 'lighter';
  for (const o of this.orgs) {
    if (o.stage === 'egg') continue;
    g.fillStyle = `hsla(${o.dna.hue},95%,64%,0.5)`;
    g.beginPath();
    g.arc(o.x, o.y, o.dna.size * 0.5, 0, TAU);
    g.fill();
  }
};

Lab.prototype.draw = function () {
  const { ctx: g, w, h } = this;
  const e = this.env;

  g.globalCompositeOperation = 'source-over';
  const bg = g.createLinearGradient(0, 0, 0, h);
  bg.addColorStop(0, `hsl(${222 + e.light * 18},46%,${3 + e.light * 5}%)`);
  bg.addColorStop(1, `hsl(${252 - e.light * 26},50%,${2 + e.light * 4}%)`);
  g.fillStyle = bg;
  g.fillRect(0, 0, w, h);

  g.globalAlpha = 0.3 + e.light * 0.7;
  g.drawImage(this.stars, 0, 0, w, h);
  g.globalAlpha = 1;

  g.globalCompositeOperation = 'lighter';
  g.globalAlpha = 0.45 + e.light * 0.55;
  g.drawImage(this.trail, 0, 0, w, h);
  g.globalAlpha = 1;

  // 光尘(食物)
  for (const m of this.motes) {
    if (m.e <= 0.02) continue;
    const tw = 0.6 + 0.4 * Math.sin(m.p * 2);
    const r = 2.2 * tw + 0.8;
    g.fillStyle = `hsla(190,90%,75%,${0.5 * m.e * tw})`;
    g.beginPath(); g.arc(m.x, m.y, r, 0, TAU); g.fill();
    g.fillStyle = `hsla(190,90%,88%,${0.8 * m.e * tw})`;
    g.beginPath(); g.arc(m.x, m.y, r * 0.4, 0, TAU); g.fill();
  }

  // 声脉冲环
  for (const r of this.ripples) {
    g.strokeStyle = `hsla(${r.hue},95%,70%,${clamp(r.s / 220, 0, 0.5)})`;
    g.lineWidth = 2;
    g.beginPath(); g.arc(r.x, r.y, r.r, 0, TAU); g.stroke();
    g.strokeStyle = `hsla(${r.hue},95%,80%,${clamp(r.s / 400, 0, 0.25)})`;
    g.lineWidth = 6;
    g.beginPath(); g.arc(r.x, r.y, r.r * 0.96, 0, TAU); g.stroke();
  }

  // 族群纽带
  const adults = this.orgs.filter(o => o.stage === 'adult');
  for (let i = 0; i < adults.length; i++) {
    for (let j = i + 1; j < adults.length; j++) {
      const a = adults[i], b = adults[j];
      const d2 = dist2(a.x, a.y, b.x, b.y);
      if (d2 > 220 * 220) continue;
      const d = Math.sqrt(d2);
      const al = (1 - d / 220) * 0.22;
      g.strokeStyle = `hsla(${(a.dna.hue + b.dna.hue) / 2},90%,72%,${al})`;
      g.lineWidth = 1;
      g.beginPath(); g.moveTo(a.x, a.y); g.lineTo(b.x, b.y); g.stroke();
    }
  }

  for (const o of this.orgs) this.drawOrg(o);

  // 火花
  for (const s of this.sparks) {
    const f = s.life / s.max;
    g.fillStyle = `hsla(${s.hue},95%,75%,${f * 0.9})`;
    g.beginPath(); g.arc(s.x, s.y, 1.6 * f + 0.4, 0, TAU); g.fill();
  }

  g.globalCompositeOperation = 'source-over';
};

Lab.prototype.drawOrg = function (o) {
  const g = this.ctx;
  const d = o.dna;
  if (o.stage === 'egg') {
    const pulse = 1 + Math.sin(o.age * 4 + o.phase) * 0.07;
    const r = d.size * 1.15 * pulse;
    let gr = g.createRadialGradient(o.x, o.y, 0, o.x, o.y, r * 3);
    gr.addColorStop(0, `hsla(${d.hue},90%,70%,0.5)`);
    gr.addColorStop(1, `hsla(${d.hue},90%,60%,0)`);
    g.fillStyle = gr;
    g.beginPath(); g.arc(o.x, o.y, r * 3, 0, TAU); g.fill();
    g.strokeStyle = `hsla(${d.hue},90%,82%,0.85)`;
    g.lineWidth = 1.5;
    g.beginPath(); g.arc(o.x, o.y, r, 0, TAU); g.stroke();
    gr = g.createRadialGradient(o.x, o.y, 0, o.x, o.y, r * 0.72);
    gr.addColorStop(0, 'rgba(255,255,255,0.95)');
    gr.addColorStop(0.4, `hsla(${d.hue},95%,74%,0.8)`);
    gr.addColorStop(1, `hsla(${d.hue},95%,60%,0)`);
    g.fillStyle = gr;
    g.beginPath(); g.arc(o.x, o.y, r * 0.72, 0, TAU); g.fill();
    const t = clamp(o.eggT / o.eggTime, 0, 1);
    g.strokeStyle = `hsla(${d.hue},100%,86%,0.85)`;
    g.lineWidth = 2;
    g.beginPath(); g.arc(o.x, o.y, r + 6, -Math.PI / 2, -Math.PI / 2 + t * TAU); g.stroke();
    return;
  }

  const n = o.spine.length;
  const bright = 0.5 + 0.5 * o.energy;
  for (let i = n - 1; i >= 0; i--) {
    const p = i === 0 ? { x: o.x, y: o.y } : o.spine[i];
    const f = 1 - i / (n + 2);
    const r = Math.max(0.6, d.size * f * 0.9);
    g.fillStyle = `hsla(${d.hue},${d.sat}%,${45 + f * 26}%,${(0.15 + 0.5 * f) * bright})`;
    g.beginPath(); g.arc(p.x, p.y, r, 0, TAU); g.fill();
  }
  const hr = d.size * 1.55;
  const gr = g.createRadialGradient(o.x, o.y, 0, o.x, o.y, hr);
  gr.addColorStop(0, `hsla(${d.hue},100%,88%,${0.9 * bright})`);
  gr.addColorStop(0.35, `hsla(${d.hue},${d.sat}%,64%,${0.5 * bright})`);
  gr.addColorStop(1, `hsla(${d.hue},${d.sat}%,60%,0)`);
  g.fillStyle = gr;
  g.beginPath(); g.arc(o.x, o.y, hr, 0, TAU); g.fill();
  g.fillStyle = 'rgba(255,255,255,0.95)';
  g.beginPath(); g.arc(o.x, o.y, Math.max(1.2, d.size * 0.28), 0, TAU); g.fill();

  if (o.stage === 'larva') {
    g.strokeStyle = `hsla(${d.hue},100%,86%,${0.45 + 0.3 * Math.sin(o.age * 6)})`;
    g.lineWidth = 1;
    g.beginPath(); g.arc(o.x, o.y, d.size * 2, o.age * 2, o.age * 2 + TAU * o.learning); g.stroke();
  }
};
