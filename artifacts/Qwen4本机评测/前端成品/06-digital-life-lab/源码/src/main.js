import './style.css';

/* ============================================================
   数字生命实验室
   光 · 温度 · 重力 · 声音 · 时间 → 基因 → 孵化 → 学习游动
   → 族群 → 发光轨迹 → 繁殖 / 死亡 / 光尘循环
   ============================================================ */

'use strict';

const TAU = Math.PI * 2;
const rand = (a, b) => a + Math.random() * (b - a);
const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const hueDist = (a, b) => {
  const d = Math.abs(a - b) % 360;
  return d > 180 ? 360 - d : d;
};

/* ---------------- 环境参数 ---------------- */

const env = {
  light: 62, // 0..100
  temp: 22, // -20..60 °C
  gravity: 0.6, // 0..2 g
  sound: 35, // 0..100
  time: 1, // 0..3 ×
};

/* ---------------- 画布 ---------------- */

const stage = document.getElementById('stage');
const canvas = document.getElementById('sim');
const ctx = canvas.getContext('2d');
let W = 960;
let H = 720;

function resize() {
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  W = Math.max(320, stage.clientWidth);
  H = Math.max(320, stage.clientHeight);
  canvas.width = Math.round(W * dpr);
  canvas.height = Math.round(H * dpr);
  canvas.style.width = W + 'px';
  canvas.style.height = H + 'px';
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
}
window.addEventListener('resize', resize);

/* ---------------- 基因 ---------------- */

function makeGenes() {
  const L = env.light;
  const T = env.temp;
  const S = env.sound;
  return {
    hue: (170 + L * 1.6 + rand(-35, 35) + 360) % 360, // 光 → 体色
    size: clamp(4.5 + T * 0.06 + rand(-1.5, 1.5), 3, 9), // 温度 → 体型
    speed: clamp(0.7 + S * 0.012 + rand(-0.25, 0.25), 0.35, 1.9), // 声音 → 速度
    glow: clamp(0.45 + (L / 100) * 0.9 + rand(-0.1, 0.1), 0.25, 1.4), // 光 → 发光
    trail: Math.round(clamp(16 + T * 0.35 + rand(-6, 6), 10, 42)), // 轨迹长度
    wiggle: rand(2.5, 6.5), // 摆动幅度
    phototaxis: clamp(0.25 + (L / 100) * 0.85 + rand(-0.15, 0.15), 0.05, 1.2),
    buoyancy: clamp(0.7 + T * 0.004 + rand(-0.08, 0.08), 0.45, 1.0), // 温度 → 浮力
    metabolism: clamp(0.45 + ((T + 20) / 80) * 1.1, 0.25, 1.5),
    lifespan: rand(70, 130),
    social: rand(0.3, 1), // 群居倾向
  };
}

function mutate(g) {
  const m = (v, r, a, b) => clamp(v + rand(-r, r), a, b);
  return {
    hue: (g.hue + rand(-9, 9) + 360) % 360,
    size: m(g.size, 0.6, 3, 9),
    speed: m(g.speed, 0.12, 0.35, 1.9),
    glow: m(g.glow, 0.08, 0.25, 1.4),
    trail: Math.round(m(g.trail, 3, 10, 42)),
    wiggle: m(g.wiggle, 0.8, 2.5, 6.5),
    phototaxis: m(g.phototaxis, 0.1, 0.05, 1.2),
    buoyancy: m(g.buoyancy, 0.05, 0.45, 1),
    metabolism: m(g.metabolism, 0.06, 0.25, 1.5),
    lifespan: m(g.lifespan, 8, 50, 160),
    social: m(g.social, 0.12, 0.1, 1),
  };
}

/* ---------------- 世界状态 ---------------- */

let creatures = [];
let motes = []; // 光尘（营养）
let ripples = []; // 声波涟漪
let particles = []; // 爆发粒子
let floaters = []; // 漂浮文字

let simT = 0;
let realT = 0;
let paused = false;
let maxGen = 1;
let colonyCount = 0;
let moteTimer = 2;
let rippleTimer = 1;
let emptyTimer = 0;

const MAX_POP = 60;
const lightPos = { x: 480, y: 100 };

function updateLight() {
  lightPos.x = W * 0.5 + Math.cos(realT * 0.11) * W * 0.28;
  lightPos.y = H * 0.16 + Math.sin(realT * 0.16) * H * 0.06;
}

/* ---------------- 特效 ---------------- */

function burst(x, y, hue, n, scale = 1) {
  for (let i = 0; i < n; i++) {
    const a = rand(0, TAU);
    const s = rand(15, 70) * scale;
    particles.push({
      x, y,
      vx: Math.cos(a) * s,
      vy: Math.sin(a) * s,
      age: 0,
      life: rand(0.5, 1.1),
      hue,
      r: rand(1, 2.6),
    });
  }
}

function floater(x, y, txt, hue) {
  floaters.push({ x, y, txt, hue, age: 0, life: 1.9 });
}

function makeMote(x, y) {
  return {
    x, y,
    vx: rand(-6, 6),
    vy: rand(-6, 6),
    r: rand(1.6, 3),
    phase: rand(0, TAU),
    hue: rand(35, 55),
    eaten: false,
  };
}

/* ---------------- 生物 ---------------- */

class Creature {
  constructor(x, y, genes, gen = 1) {
    this.x = x;
    this.y = y;
    this.vx = rand(-8, 8);
    this.vy = rand(-4, 4);
    this.genes = genes;
    this.gen = gen;
    this.stage = 'cell'; // cell → larva → juvenile → adult
    this.progress = 0; // 孵化进度 / 学习进度
    this.age = 0;
    this.energy = 72;
    this.phase = rand(0, TAU);
    this.heading = rand(0, TAU);
    this.wobble = rand(0, TAU);
    this.reproCd = rand(3, 7);
    this.ax = 0;
    this.ay = 0;
    this.trail = [];
    this.tick = 0;
    this.dead = false;
  }

  get r() {
    const s = this.stage;
    return this.genes.size * (s === 'cell' ? 1.15 : s === 'larva' ? 0.85 : 1);
  }

  update(dt) {
    if (this.dead) return;
    const g = this.genes;
    this.age += dt;
    this.phase += dt * (2 + g.speed * 3);
    this.wobble += dt * 3;
    this.reproCd -= dt;

    // 温度压力
    const stress = Math.max(0, Math.max(14 - env.temp, env.temp - 32));
    const extreme = env.temp < -2 || env.temp > 52;

    if (this.stage === 'cell') {
      this.updateCell(dt);
    } else {
      this.think(dt);
      this.swim(dt);
      this.grow(dt, stress, extreme);
    }

    // 发光轨迹（每两帧采样一次，让光带更长）
    if (this.stage !== 'cell') {
      this.tick++;
      if (this.tick % 2 === 0) this.trail.push({ x: this.x, y: this.y });
      const cap =
        Math.round(g.trail * (this.stage === 'adult' ? 1 : 0.6)) * 2;
      while (this.trail.length > cap) this.trail.shift();
    }
  }

  updateCell(dt) {
    // 孵化：越温暖越快
    const warmth = clamp((env.temp + 10) / 45, 0.05, 1.3);
    this.progress += dt * (0.045 + warmth * 0.075);
    // 缓慢下沉漂移
    this.vy += env.gravity * 16 * dt;
    this.vx += Math.sin(this.wobble * 0.6 + this.phase) * 3 * dt;
    this.vx *= 1 - 0.8 * dt;
    this.vy *= 1 - 0.8 * dt;
    this.x += this.vx * dt;
    this.y += this.vy * dt;
    this.x = clamp(this.x, 8, W - 8);
    this.y = clamp(this.y, 8, H - 8);

    if (this.progress >= 1) this.hatch();
  }

  think(dt) {
    const g = this.genes;
    let ax = 0;
    let ay = 0;
    const stageF = this.stage === 'larva' ? 0.3 : this.stage === 'juvenile' ? 0.7 : 1;

    // 随机游荡
    this.heading +=
      Math.sin(simT * 0.9 + this.wobble) * 1.6 * dt +
      rand(-1, 1) * 0.9 * dt;
    const thrust = 46 * g.speed * g.metabolism * stageF;
    ax += Math.cos(this.heading) * thrust;
    ay += Math.sin(this.heading) * thrust;

    // 趋光性（离光源太近会被灼退）
    const lt = env.light / 100;
    if (lt > 0.02 && g.phototaxis > 0.05) {
      const dx = lightPos.x - this.x;
      const dy = lightPos.y - this.y;
      const d = Math.hypot(dx, dy) || 1;
      if (d < 70) {
        ax -= (dx / d) * 55 * lt;
        ay -= (dy / d) * 55 * lt;
      } else {
        const f =
          26 *
          g.phototaxis *
          lt *
          stageF *
          clamp(1 - d / (Math.max(W, H) * 0.9), 0.15, 1);
        ax += (dx / d) * f;
        ay += (dy / d) * f;
      }
    }

    // 重力 vs 浮力
    ay += env.gravity * 60 * (1 - g.buoyancy);

    // 觅食：能量不足时游向最近的光尘
    if (this.energy < 65) {
      let best = null;
      let bd = 150 * 150;
      for (const m of motes) {
        if (m.eaten) continue;
        const dx = m.x - this.x;
        const dy = m.y - this.y;
        const d2 = dx * dx + dy * dy;
        if (d2 < bd) {
          bd = d2;
          best = m;
        }
      }
      if (best) {
        const d = Math.sqrt(bd) || 1;
        ax += ((best.x - this.x) / d) * 34;
        ay += ((best.y - this.y) / d) * 34;
      }
    }

    // 群聚：与相近色相的伙伴 cohesion + separation
    if (g.social > 0.25 && this.stage !== 'larva') {
      let cx = 0;
      let cy = 0;
      let n = 0;
      let sx = 0;
      let sy = 0;
      for (const o of creatures) {
        if (o === this || o.dead || o.stage === 'cell') continue;
        if (hueDist(o.genes.hue, g.hue) > 26) continue;
        const dx = o.x - this.x;
        const dy = o.y - this.y;
        const d2 = dx * dx + dy * dy;
        if (d2 > 110 * 110) continue;
        const d = Math.sqrt(d2) || 1;
        n++;
        cx += o.x;
        cy += o.y;
        if (d < 30) {
          sx -= (dx / d) * (30 - d);
          sy -= (dy / d) * (30 - d);
        }
      }
      if (n > 1) {
        const tx = cx / n - this.x;
        const ty = cy / n - this.y;
        const td = Math.hypot(tx, ty) || 1;
        ax += (tx / td) * 16 * g.social * stageF;
        ay += (ty / td) * 16 * g.social * stageF;
      }
      ax += sx * 1.3 * stageF;
      ay += sy * 1.3 * stageF;
    }

    // 声波涟漪的推动
    for (const r of ripples) {
      const dx = this.x - r.x;
      const dy = this.y - r.y;
      const d = Math.hypot(dx, dy) || 1;
      if (Math.abs(d - r.rad) < 30) {
        const f = 90 * r.alpha;
        ax += (dx / d) * f;
        ay += (dy / d) * f;
        this.energy = Math.min(100, this.energy + 2 * dt); // 声波带来微量声能
      }
    }

    // 软边界
    const m = 40;
    if (this.x < m) ax += (m - this.x) * 1.2;
    if (this.x > W - m) ax -= (this.x - (W - m)) * 1.2;
    if (this.y < m) ay += (m - this.y) * 1.2;
    if (this.y > H - m) ay -= (this.y - (H - m)) * 1.2;

    this.ax = ax;
    this.ay = ay;
    this.stageF = stageF;
  }

  swim(dt) {
    const g = this.genes;
    this.vx += this.ax * dt;
    this.vy += this.ay * dt;
    const drag = 1.2;
    this.vx -= this.vx * drag * dt;
    this.vy -= this.vy * drag * dt;
    const learn =
      this.stage === 'larva' ? 0.25 + this.progress * 0.75 : 1;
    const maxV =
      60 * g.speed * g.metabolism * (this.stageF || 1) * learn;
    const v = Math.hypot(this.vx, this.vy);
    if (v > maxV) {
      this.vx *= maxV / v;
      this.vy *= maxV / v;
    }
    this.x += this.vx * dt;
    this.y += this.vy * dt;
    this.x = clamp(this.x, 6, W - 6);
    this.y = clamp(this.y, 6, H - 6);
  }

  grow(dt, stress, extreme) {
    const g = this.genes;

    // 能量消耗
    let drain = 0.55 + stress * 0.3 + (extreme ? 2.5 : 0);
    drain *= g.metabolism;
    this.energy -= drain * dt;

    // 阶段成长
    if (this.stage === 'larva') {
      // 学习游动：声音与光帮助练习
      this.progress += dt * (0.09 + env.sound * 0.004 + env.light * 0.001);
      if (this.progress >= 1) {
        this.stage = 'juvenile';
        this.age = 0;
        this.progress = 0;
        burst(this.x, this.y, g.hue, 10, 0.7);
        floater(this.x, this.y - 14, '学会游动 ✦', g.hue);
      }
    } else if (this.stage === 'juvenile' && this.age > 18) {
      this.stage = 'adult';
      floater(this.x, this.y - 14, '成为成体', g.hue);
    }

    // 繁殖：条件适宜时分裂出新细胞
    if (
      this.stage === 'adult' &&
      this.reproCd <= 0 &&
      this.energy > 74 &&
      creatures.length < MAX_POP
    ) {
      const p = dt * (0.03 + env.sound * 0.0015 + env.light * 0.001);
      if (Math.random() < p) this.reproduce();
    }

    // 衰老 / 饿死
    if (this.energy <= 0 || this.age > g.lifespan) this.die();
  }

  hatch() {
    this.stage = 'larva';
    this.progress = 0;
    this.age = 0;
    this.energy = 80;
    this.vx = rand(-20, 20);
    this.vy = rand(-20, 20);
    burst(this.x, this.y, this.genes.hue, 14, 0.8);
    floater(this.x, this.y - 16, '孵化 ✦', this.genes.hue);
  }

  reproduce() {
    this.reproCd = rand(6, 10);
    this.energy -= 34;
    const child = new Creature(
      this.x + rand(-14, 14),
      this.y + rand(-14, 14),
      mutate(this.genes),
      this.gen + 1
    );
    child.energy = 55;
    creatures.push(child);
    maxGen = Math.max(maxGen, child.gen);
    burst(this.x, this.y, child.genes.hue, 10, 0.7);
    floater(this.x, this.y - 12, '第 ' + child.gen + ' 代诞生', child.genes.hue);
  }

  die() {
    if (this.dead) return;
    this.dead = true;
    burst(this.x, this.y, this.genes.hue, 18, 1);
    // 化作光尘，滋养族群
    for (let i = 0; i < 2; i++) {
      motes.push(makeMote(this.x + rand(-16, 16), this.y + rand(-16, 16)));
    }
  }

  /* ---------- 绘制 ---------- */

  draw(c) {
    if (this.stage === 'cell') {
      this.drawCell(c);
      return;
    }
    this.drawTrail(c);
    this.drawBody(c);
  }

  drawCell(c) {
    const g = this.genes;
    const pulse = 1 + Math.sin(this.phase * 1.6) * 0.07 + this.progress * 0.1;
    const r = this.r * pulse;
    c.save();
    c.globalCompositeOperation = 'lighter';

    const R = r * 3.4;
    const grad = c.createRadialGradient(this.x, this.y, 0, this.x, this.y, R);
    grad.addColorStop(0, `hsla(${g.hue}, 90%, 65%, ${0.28 + this.progress * 0.3})`);
    grad.addColorStop(1, `hsla(${g.hue}, 90%, 60%, 0)`);
    c.fillStyle = grad;
    c.beginPath();
    c.arc(this.x, this.y, R, 0, TAU);
    c.fill();

    // 细胞膜
    c.strokeStyle = `hsla(${g.hue}, 90%, 75%, 0.8)`;
    c.lineWidth = 1.6;
    c.beginPath();
    c.arc(this.x, this.y, r, 0, TAU);
    c.stroke();

    // 内核
    c.fillStyle = `hsla(${g.hue}, 100%, 80%, 0.9)`;
    c.beginPath();
    c.arc(this.x, this.y, r * 0.35 * (1 + this.progress * 0.5), 0, TAU);
    c.fill();

    // 孵化进度环
    c.strokeStyle = `hsla(${g.hue}, 100%, 85%, 0.9)`;
    c.lineWidth = 2;
    c.beginPath();
    c.arc(this.x, this.y, r + 5, -Math.PI / 2, -Math.PI / 2 + TAU * clamp(this.progress, 0, 1));
    c.stroke();

    c.restore();
  }

  drawTrail(c) {
    const t = this.trail;
    const n = t.length;
    if (n < 4) return;
    const g = this.genes;

    // 预计算带波动偏移的轨迹点
    const pts = [];
    for (let i = 0; i < n; i++) {
      const p = t[i];
      const q = t[Math.max(0, i - 1)];
      const dx = p.x - q.x;
      const dy = p.y - q.y;
      const len = Math.hypot(dx, dy) || 1;
      const px = -dy / len;
      const py = dx / len;
      const a = i / (n - 1);
      const off = Math.sin(this.phase * 2.2 - i * 0.8) * g.wiggle * a;
      pts.push({ x: p.x + px * off, y: p.y + py * off });
    }

    c.save();
    c.globalCompositeOperation = 'lighter';
    c.lineCap = 'round';
    c.lineJoin = 'round';

    // 分段绘制：越新越亮越粗
    const CH = 4;
    for (let k = 0; k < CH; k++) {
      const i0 = Math.floor((k * (n - 1)) / CH);
      const i1 = Math.min(n - 1, Math.floor(((k + 1) * (n - 1)) / CH));
      if (i1 <= i0) continue;
      c.beginPath();
      c.moveTo(pts[i0].x, pts[i0].y);
      for (let i = i0 + 1; i <= i1; i++) c.lineTo(pts[i].x, pts[i].y);
      const a = (k + 1) / CH;
      c.strokeStyle = `hsla(${g.hue}, 95%, 62%, ${a * a * 0.36 * g.glow})`;
      c.lineWidth = Math.max(0.8, this.r * 1.4 * a);
      c.stroke();
    }

    // 亮芯
    c.beginPath();
    c.moveTo(pts[0].x, pts[0].y);
    for (let i = 1; i < n; i++) c.lineTo(pts[i].x, pts[i].y);
    c.strokeStyle = `hsla(${g.hue}, 100%, 82%, ${0.34 * g.glow})`;
    c.lineWidth = Math.max(0.5, this.r * 0.4);
    c.stroke();

    c.restore();
  }

  drawBody(c) {
    const g = this.genes;
    const larva = this.stage === 'larva';
    c.save();
    c.globalCompositeOperation = 'lighter';

    // 外发光
    const R = this.r * (larva ? 3 : 4.6);
    const grad = c.createRadialGradient(this.x, this.y, 0, this.x, this.y, R);
    grad.addColorStop(0, `hsla(${g.hue}, 100%, 70%, ${(larva ? 0.3 : 0.5) * g.glow})`);
    grad.addColorStop(1, `hsla(${g.hue}, 100%, 60%, 0)`);
    c.fillStyle = grad;
    c.beginPath();
    c.arc(this.x, this.y, R, 0, TAU);
    c.fill();

    // 身体（沿速度方向拉伸）
    const sp = Math.hypot(this.vx, this.vy);
    const ang = sp > 2 ? Math.atan2(this.vy, this.vx) : this.heading;
    c.translate(this.x, this.y);
    c.rotate(ang);
    const stretch = 1 + Math.min(0.45, sp / 170);
    c.scale(stretch, 2 - stretch);
    const bodyA = larva ? 0.55 + this.progress * 0.3 : 0.92;
    c.fillStyle = `hsla(${g.hue}, 92%, 66%, ${bodyA})`;
    c.beginPath();
    c.ellipse(0, 0, this.r * 1.3, this.r * 0.82, 0, 0, TAU);
    c.fill();

    // 内核
    c.fillStyle = `hsla(${g.hue}, 100%, 88%, ${0.5 + 0.4 * bodyA})`;
    c.beginPath();
    c.arc(this.r * 0.4, 0, this.r * 0.4, 0, TAU);
    c.fill();
    c.restore();

    // 幼体：学习进度环
    if (larva) {
      c.save();
      c.strokeStyle = `hsla(${g.hue}, 100%, 85%, 0.55)`;
      c.lineWidth = 1.5;
      c.beginPath();
      c.arc(this.x, this.y, this.r + 7, -Math.PI / 2, -Math.PI / 2 + TAU * clamp(this.progress, 0, 1));
      c.stroke();
      c.restore();
    }
  }
}

/* ---------------- 世界更新 ---------------- */

function updateRipples(dt) {
  if (env.sound > 1) {
    rippleTimer -= dt;
    if (rippleTimer <= 0) {
      rippleTimer = rand(1.2, 3.4) * (2.2 - env.sound / 60);
      ripples.push({
        x: rand(W * 0.15, W * 0.85),
        y: rand(H * 0.2, H * 0.9),
        rad: 6,
        maxR: rand(120, 320) + env.sound * 2,
        alpha: 0.5 + env.sound / 250,
      });
    }
  }
  for (const r of ripples) {
    r.rad += dt * 90;
    r.alpha *= Math.pow(0.5, dt / 0.9);
  }
  ripples = ripples.filter((r) => r.rad < r.maxR && r.alpha > 0.02);
}

function updateMotes(dt) {
  for (const m of motes) {
    m.phase += dt * 2;
    m.vx += Math.sin(m.phase * 0.8) * 3 * dt;
    m.vy += (Math.cos(m.phase * 0.6) * 3 + env.gravity * 6) * dt;
    m.vx *= 1 - 0.6 * dt;
    m.vy *= 1 - 0.6 * dt;
    m.x += m.vx * dt;
    m.y += m.vy * dt;
    if (m.x < 8 || m.x > W - 8) m.vx *= -1;
    if (m.y > H - 10) {
      m.y = H - 10;
      m.vy *= -0.5;
    }
    if (m.y < 8) m.vy = Math.abs(m.vy) * 0.5;
  }

  // 被游动者吃掉
  for (const c of creatures) {
    if (c.dead || c.stage === 'cell' || c.stage === 'larva') continue;
    for (const m of motes) {
      if (m.eaten) continue;
      const d = Math.hypot(m.x - c.x, m.y - c.y);
      if (d < c.r + 8) {
        m.eaten = true;
        c.energy = Math.min(100, c.energy + 22);
        burst(m.x, m.y, m.hue, 5, 0.5);
      }
    }
  }
  motes = motes.filter((m) => !m.eaten);
}

function updateParticles(dt) {
  for (const p of particles) {
    p.age += dt;
    p.x += p.vx * dt;
    p.y += p.vy * dt;
    p.vx *= 1 - 2.4 * dt;
    p.vy *= 1 - 2.4 * dt;
    p.vy += env.gravity * 8 * dt;
  }
  particles = particles.filter((p) => p.age < p.life);
}

function updateFloaters(dt) {
  for (const f of floaters) {
    f.age += dt;
    f.y -= 16 * dt;
  }
  floaters = floaters.filter((f) => f.age < f.life);
}

function spawnCell(x, y) {
  if (creatures.length >= MAX_POP + 12) return null;
  const c = new Creature(x, y, makeGenes(), 1);
  creatures.push(c);
  burst(x, y, c.genes.hue, 8, 0.6);
  return c;
}

function seedWorld() {
  for (let i = 0; i < 3; i++) {
    spawnCell(rand(W * 0.25, W * 0.75), rand(H * 0.3, H * 0.7));
  }
  for (let i = 0; i < 16; i++) {
    motes.push(makeMote(rand(20, W - 20), rand(20, H * 0.8)));
  }
}

function resetWorld() {
  creatures = [];
  motes = [];
  ripples = [];
  particles = [];
  floaters = [];
  maxGen = 1;
  simT = 0;
  emptyTimer = 0;
  seedWorld();
}

/* ---------------- 渲染 ---------------- */

const dust = [];
for (let i = 0; i < 90; i++) {
  dust.push({
    fx: Math.random(),
    fy: Math.random(),
    r: rand(0.4, 1.4),
    ph: rand(0, TAU),
    sp: rand(0.3, 1.2),
  });
}

function drawDust() {
  for (const d of dust) {
    const a = 0.05 + 0.1 * (0.5 + 0.5 * Math.sin(realT * d.sp + d.ph));
    ctx.fillStyle = `hsla(210, 60%, 80%, ${a})`;
    ctx.beginPath();
    ctx.arc(d.fx * W, d.fy * H, d.r, 0, TAU);
    ctx.fill();
  }
}

function drawSoundLine() {
  if (env.sound <= 1) return;
  const amp = env.sound * 0.18;
  ctx.save();
  ctx.strokeStyle = `hsla(265, 90%, 70%, ${0.1 + env.sound / 900})`;
  ctx.lineWidth = 1.2;
  ctx.beginPath();
  for (let x = 0; x <= W; x += 6) {
    const y =
      H - 14 +
      Math.sin(x * 0.045 + realT * (2 + env.sound * 0.05)) *
        amp *
        Math.sin(x * 0.011 + realT);
    if (x === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  }
  ctx.stroke();
  ctx.restore();
}

function drawLightOrb() {
  const L = env.light / 100;
  if (L <= 0.01) return;
  ctx.save();
  ctx.globalCompositeOperation = 'lighter';

  // 光锥（外层柔化 + 内层亮芯）
  const coneOuter = ctx.createLinearGradient(0, lightPos.y, 0, H);
  coneOuter.addColorStop(0, `hsla(48, 90%, 75%, ${0.045 * L})`);
  coneOuter.addColorStop(1, 'hsla(48, 90%, 75%, 0)');
  ctx.fillStyle = coneOuter;
  ctx.beginPath();
  ctx.moveTo(lightPos.x - 34, lightPos.y);
  ctx.lineTo(lightPos.x + 34, lightPos.y);
  ctx.lineTo(lightPos.x + W * 0.36, H);
  ctx.lineTo(lightPos.x - W * 0.36, H);
  ctx.closePath();
  ctx.fill();

  const cone = ctx.createLinearGradient(0, lightPos.y, 0, H);
  cone.addColorStop(0, `hsla(48, 90%, 78%, ${0.08 * L})`);
  cone.addColorStop(1, 'hsla(48, 90%, 75%, 0)');
  ctx.fillStyle = cone;
  ctx.beginPath();
  ctx.moveTo(lightPos.x - 14, lightPos.y);
  ctx.lineTo(lightPos.x + 14, lightPos.y);
  ctx.lineTo(lightPos.x + W * 0.2, H);
  ctx.lineTo(lightPos.x - W * 0.2, H);
  ctx.closePath();
  ctx.fill();

  // 光源本体
  const R = 30 + L * 70;
  const grad = ctx.createRadialGradient(lightPos.x, lightPos.y, 0, lightPos.x, lightPos.y, R);
  grad.addColorStop(0, `hsla(48, 100%, 85%, ${0.75 * L + 0.15})`);
  grad.addColorStop(0.35, `hsla(45, 100%, 70%, ${0.28 * L})`);
  grad.addColorStop(1, 'hsla(45, 100%, 60%, 0)');
  ctx.fillStyle = grad;
  ctx.beginPath();
  ctx.arc(lightPos.x, lightPos.y, R, 0, TAU);
  ctx.fill();
  ctx.restore();
}

function drawRipples() {
  ctx.save();
  ctx.globalCompositeOperation = 'lighter';
  for (const r of ripples) {
    ctx.strokeStyle = `hsla(265, 95%, 75%, ${r.alpha * 0.5})`;
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.arc(r.x, r.y, r.rad, 0, TAU);
    ctx.stroke();
    ctx.strokeStyle = `hsla(265, 95%, 75%, ${r.alpha * 0.18})`;
    ctx.lineWidth = 7;
    ctx.beginPath();
    ctx.arc(r.x, r.y, r.rad, 0, TAU);
    ctx.stroke();
  }
  ctx.restore();
}

function drawMotes() {
  ctx.save();
  ctx.globalCompositeOperation = 'lighter';
  for (const m of motes) {
    const tw = 0.6 + 0.4 * Math.sin(m.phase * 2);
    const R = m.r * 4;
    const grad = ctx.createRadialGradient(m.x, m.y, 0, m.x, m.y, R);
    grad.addColorStop(0, `hsla(${m.hue}, 100%, 75%, ${0.5 * tw})`);
    grad.addColorStop(1, `hsla(${m.hue}, 100%, 60%, 0)`);
    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.arc(m.x, m.y, R, 0, TAU);
    ctx.fill();
    ctx.fillStyle = `hsla(${m.hue}, 100%, 85%, ${0.8 * tw})`;
    ctx.beginPath();
    ctx.arc(m.x, m.y, m.r * 0.8, 0, TAU);
    ctx.fill();
  }
  ctx.restore();
}

function drawColonyLinks() {
  const groups = new Map();
  for (const c of creatures) {
    if (c.dead || c.stage === 'cell') continue;
    const k = Math.floor(c.genes.hue / 24);
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(c);
  }
  colonyCount = 0;
  ctx.save();
  ctx.globalCompositeOperation = 'lighter';
  ctx.lineWidth = 1;
  for (const arr of groups.values()) {
    if (arr.length < 3) continue;
    colonyCount++;
    for (let i = 0; i < arr.length; i++) {
      for (let j = i + 1; j < arr.length; j++) {
        const a = arr[i];
        const b = arr[j];
        const d = Math.hypot(a.x - b.x, a.y - b.y);
        if (d > 110) continue;
        const alpha = (1 - d / 110) * 0.1 * Math.min(a.genes.glow, b.genes.glow);
        ctx.strokeStyle = `hsla(${a.genes.hue}, 90%, 70%, ${alpha})`;
        ctx.beginPath();
        ctx.moveTo(a.x, a.y);
        ctx.lineTo(b.x, b.y);
        ctx.stroke();
      }
    }
  }
  ctx.restore();
}

function drawParticles() {
  ctx.save();
  ctx.globalCompositeOperation = 'lighter';
  for (const p of particles) {
    const a = 1 - p.age / p.life;
    ctx.fillStyle = `hsla(${p.hue}, 100%, 75%, ${a * 0.8})`;
    ctx.beginPath();
    ctx.arc(p.x, p.y, p.r * a + 0.4, 0, TAU);
    ctx.fill();
  }
  ctx.restore();
}

function drawFloaters() {
  ctx.save();
  ctx.textAlign = 'center';
  ctx.font = '12px "PingFang SC", "Microsoft YaHei", sans-serif';
  for (const f of floaters) {
    const a = 1 - f.age / f.life;
    ctx.fillStyle = `hsla(${f.hue}, 90%, 80%, ${a * 0.9})`;
    ctx.fillText(f.txt, f.x, f.y);
  }
  ctx.restore();
}

function drawVignette() {
  const g = ctx.createRadialGradient(
    W / 2, H / 2, Math.min(W, H) * 0.4,
    W / 2, H / 2, Math.max(W, H) * 0.75
  );
  g.addColorStop(0, 'rgba(0,0,0,0)');
  g.addColorStop(1, 'rgba(2,4,12,0.55)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, W, H);
}

function render() {
  // 背景（环境光影响亮度）
  const L = env.light / 100;
  ctx.globalCompositeOperation = 'source-over';
  const bg = ctx.createLinearGradient(0, 0, 0, H);
  bg.addColorStop(0, `hsl(222, 45%, ${3 + L * 7}%)`);
  bg.addColorStop(1, `hsl(230, 50%, ${2 + L * 4}%)`);
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, W, H);

  drawDust();
  drawSoundLine();
  drawLightOrb();
  drawRipples();
  drawMotes();
  drawColonyLinks();
  for (const c of creatures) c.draw(ctx);
  drawParticles();
  drawFloaters();
  drawVignette();
}

/* ---------------- HUD ---------------- */

function setText(id, v) {
  const el = document.getElementById(id);
  if (el) el.textContent = v;
}

let hudAcc = 0;
function updateHUD() {
  setText('st-pop', creatures.length);
  setText('st-colony', colonyCount);
  setText('st-gen', maxGen);
  setText('st-dust', motes.length);
}

/* ---------------- 主循环 ---------------- */

let last = performance.now();

function frame(now) {
  requestAnimationFrame(frame);
  const raw = clamp((now - last) / 1000, 0, 0.05);
  last = now;
  realT += raw;
  updateLight();

  const dt = paused ? 0 : raw * env.time;
  if (dt > 0) {
    simT += dt;
    updateRipples(dt);
    for (const c of creatures) c.update(dt);
    creatures = creatures.filter((c) => !c.dead);
    updateMotes(dt);
    updateParticles(dt);
    updateFloaters(dt);

    // 营养光尘缓缓渗入
    moteTimer -= dt;
    if (moteTimer <= 0) {
      moteTimer = rand(2.2, 4.5);
      if (motes.length < 42) {
        motes.push(makeMote(rand(16, W - 16), rand(-20, H * 0.15)));
      }
    }

    // 灭绝后，原始汤会自发孕育新的生命
    if (creatures.length === 0) {
      emptyTimer += dt;
      if (emptyTimer > 5) {
        emptyTimer = 0;
        const c = spawnCell(rand(W * 0.3, W * 0.7), rand(H * 0.3, H * 0.6));
        if (c) floater(c.x, c.y - 16, '原始汤孕育了新的生命', c.genes.hue);
      }
    } else {
      emptyTimer = 0;
    }
  }

  render();
  hudAcc += raw;
  if (hudAcc >= 0.25) {
    hudAcc = 0;
    updateHUD();
  }
}

/* ---------------- UI 绑定 ---------------- */

function bindSlider(id, key, fmt) {
  const el = document.getElementById(id);
  const val = document.getElementById('v-' + id);
  const ctrl = document.getElementById('ctrl-' + id);
  const show = () => {
    val.textContent = fmt(env[key]);
    if (ctrl) {
      ctrl.classList.toggle('danger', id === 'temp' && (env.temp < 2 || env.temp > 50));
    }
  };
  el.addEventListener('input', () => {
    env[key] = parseFloat(el.value);
    show();
  });
  show();
}

function togglePause() {
  paused = !paused;
  document.getElementById('btn-pause').textContent = paused ? '▶ 继续' : '⏸ 暂停';
  document.getElementById('chip-pause').hidden = !paused;
}

function bindUI() {
  bindSlider('light', 'light', (v) => v.toFixed(0));
  bindSlider('temp', 'temp', (v) => v.toFixed(0) + '°C');
  bindSlider('gravity', 'gravity', (v) => v.toFixed(2) + ' g');
  bindSlider('sound', 'sound', (v) => v.toFixed(0));
  bindSlider('time', 'time', (v) => v.toFixed(1) + '×');

  document.getElementById('btn-cell').addEventListener('click', () => {
    spawnCell(rand(W * 0.2, W * 0.8), rand(H * 0.25, H * 0.75));
  });
  document.getElementById('btn-mote').addEventListener('click', () => {
    for (let i = 0; i < 10; i++) {
      motes.push(makeMote(rand(20, W - 20), rand(20, H * 0.7)));
    }
  });
  document.getElementById('btn-pause').addEventListener('click', togglePause);
  document.getElementById('btn-reset').addEventListener('click', resetWorld);

  canvas.addEventListener('pointerdown', (e) => {
    const rect = canvas.getBoundingClientRect();
    spawnCell(e.clientX - rect.left, e.clientY - rect.top);
  });

  window.addEventListener('keydown', (e) => {
    if (e.code === 'Space') {
      e.preventDefault();
      togglePause();
    }
  });
}

/* ---------------- 启动 ---------------- */

resize();
seedWorld();
bindUI();
updateHUD();
requestAnimationFrame(frame);

// 调试钩子
window.__lab = {
  env,
  get creatures() {
    return creatures;
  },
  get motes() {
    return motes;
  },
  spawnCell,
};