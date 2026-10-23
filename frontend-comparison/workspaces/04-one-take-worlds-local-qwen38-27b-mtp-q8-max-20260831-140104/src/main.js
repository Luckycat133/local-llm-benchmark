import './style.css'
// ============ One-Take Worlds · 一镜世界列车 ============
const cv = document.getElementById('c');
const ctx = cv.getContext('2d');

// ---------- utils ----------
const TAU = Math.PI * 2;
const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const lerp = (a, b, t) => a + (b - a) * t;
const sm = (a, b, x) => { x = clamp((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x); };
const wrap = (v, m) => ((v % m) + m) % m;
function hash(i, s) {
  let h = (i * 374761393 + s * 668265263) | 0;
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  h ^= h >>> 16;
  return (h >>> 0) / 4294967296;
}
const css = (c, a = 1) => `rgba(${c[0] | 0},${c[1] | 0},${c[2] | 0},${a})`;
const mix = (a, b, t) => [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];
function mixN(list, ws) {
  let r = 0, g = 0, b = 0;
  for (let i = 0; i < ws.length; i++) { r += list[i][0] * ws[i]; g += list[i][1] * ws[i]; b += list[i][2] * ws[i]; }
  return [r, g, b];
}
function rr(x, y, w, h, r) {
  r = Math.min(r, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}
function circle(x, y, r) { ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.fill(); }

// ---------- worlds ----------
const WORLDS = [
  { name: '卧室桌面', en: 'THE DESK', desc: '一切从书桌上的玩具轨道开始，车灯点亮了房间。', pal: [[36, 30, 56], [92, 62, 66], [44, 32, 30]], accent: [255, 176, 102] },
  { name: '暴雨森林', en: 'STORM FOREST', desc: '雨点敲打着发光的叶冠，闪电劈开绿色的夜。', pal: [[10, 28, 27], [17, 46, 40], [6, 21, 19]], accent: [125, 255, 176] },
  { name: '发光深海', en: 'GLOWING ABYSS', desc: '雨滴化作气泡上升，水母点亮了深渊。', pal: [[6, 20, 46], [3, 11, 31], [1, 4, 15]], accent: [79, 216, 255] },
  { name: '赛博都市', en: 'NEON MEGACITY', desc: '列车从水中升起，霓虹在湿漉漉的街道燃烧。', pal: [[14, 10, 32], [30, 12, 48], [18, 8, 34]], accent: [255, 84, 215] },
  { name: '宇宙空间', en: 'OPEN COSMOS', desc: '轨道化为光轨，伸向星辰之间。', pal: [[3, 3, 11], [5, 4, 17], [1, 1, 6]], accent: [207, 214, 255] },
];
// continuous scene position -> normalized 5-way weights (always sum to 1 => seamless)
function weights(p) {
  let u = sm(0.14, 0.30, p) + sm(0.44, 0.58, p) + sm(0.70, 0.82, p) + sm(0.86, 0.96, p);
  const w = [0, 0, 0, 0, 0];
  let s = 0;
  for (let i = 0; i < 5; i++) { const v = clamp(1 - Math.abs(u - i), 0, 1); w[i] = v * v * (3 - 2 * v); s += w[i]; }
  for (let i = 0; i < 5; i++) w[i] /= s;
  return w;
}

// ---------- dom / state ----------
const $ = (id) => document.getElementById(id);
const el = {
  fill: $('fill'), hint: $('hint'), speed: $('speed'), end: $('end'),
  wInner: $('wInner'), wNum: $('wNum'), wName: $('wName'), wEn: $('wEn'), wDesc: $('wDesc'),
  btnAuto: $('btnAuto'),
  nodes: [...document.querySelectorAll('.node')],
};

let W = 0, H = 0, DPR = 1, vg = null;
let target = 0, p = 0, dist = 0, t = 0, last = performance.now();
let boost = 0, auto = false, autoT = 0;
let flash = 0, flashX = 0, nextFlash = 3;
const mouse = { x: 0, y: 0, tx: 0, ty: 0 };
let stars = [], puffs = [], shoots = [];
let lastP = 0, hudTick = 0, curWorld = -1, swapTimer = 0;
const maxScroll = () => Math.max(1, document.documentElement.scrollHeight - innerHeight);

function resize() {
  DPR = Math.min(2, devicePixelRatio || 1);
  W = innerWidth; H = innerHeight;
  cv.width = W * DPR; cv.height = H * DPR;
  ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
  stars = [];
  const counts = [130, 80, 36];
  for (let L = 0; L < 3; L++) {
    const arr = [];
    for (let i = 0; i < counts[L]; i++) arr.push({ x: Math.random(), y: Math.random() * 0.92, ph: Math.random() * TAU, sp: 0.5 + Math.random() * 2 });
    stars.push(arr);
  }
  vg = ctx.createRadialGradient(W / 2, H / 2, Math.min(W, H) * 0.42, W / 2, H / 2, Math.max(W, H) * 0.72);
  vg.addColorStop(0, 'rgba(0,0,0,0)');
  vg.addColorStop(1, 'rgba(0,0,0,0.5)');
}
addEventListener('resize', resize);

addEventListener('mousemove', (e) => { mouse.tx = (e.clientX / innerWidth - 0.5) * 2; mouse.ty = (e.clientY / innerHeight - 0.5) * 2; });
cv.addEventListener('pointerdown', () => { boost = 1; });
function setAuto(v) {
  auto = v; if (v) autoT = t;
  el.btnAuto.classList.toggle('active', v);
  el.btnAuto.textContent = v ? '⏸ 暂停行驶' : '▶ 自动行驶';
}
el.btnAuto.addEventListener('click', () => setAuto(!auto));
$('btnReset').addEventListener('click', resetJourney);
$('btnAgain').addEventListener('click', resetJourney);
function resetJourney() { setAuto(false); scrollTo({ top: 0, behavior: 'smooth' }); }
addEventListener('keydown', (e) => {
  if (e.code === 'Space') { e.preventDefault(); setAuto(!auto); }
  else if (e.code === 'ArrowDown') scrollBy(0, 140);
  else if (e.code === 'ArrowUp') scrollBy(0, -140);
  else if (e.code === 'KeyR') resetJourney();
});

// one continuous track across all worlds
function trackY(x, ws) {
  return ws[0] * (H * 0.78)
    + ws[1] * (H * 0.78 + Math.sin(x * 0.004) * 5)
    + ws[2] * (H * 0.80 + Math.sin(x * 0.006 + t * 0.8) * 9)
    + ws[3] * (H * 0.84 + Math.sin(x * 0.003) * 3)
    + ws[4] * (H * 0.60 + Math.sin(x * 0.0022 + 0.5) * H * 0.05);
}

// ---------- main loop ----------
function frame(now) {
  const dt = clamp((now - last) / 1000, 0, 0.05);
  last = now; t += dt;
  target = clamp(scrollY / maxScroll(), 0, 1);
  p += (target - p) * clamp(dt * 4.2, 0, 1);
  dist = p * 32000;
  mouse.x += (mouse.tx - mouse.x) * clamp(dt * 3, 0, 1);
  mouse.y += (mouse.ty - mouse.y) * clamp(dt * 3, 0, 1);
  const ws = weights(p);
  if (ws[1] > 0.5) {
    nextFlash -= dt;
    if (nextFlash <= 0) { flash = 1; flashX = Math.random() * W; nextFlash = 2.5 + Math.random() * 5; }
  }
  flash *= Math.exp(-dt * 6);
  if (auto) {
    const ease = clamp((t - autoT) / 1.2, 0, 1);
    scrollBy(0, 1.7 * ease * dt * 60);
    if (p > 0.999) setAuto(false);
  }
  if (boost > 0.02) { scrollBy(0, boost * 16 * dt * 60); boost *= Math.pow(0.92, dt * 60); }
  render(ws);
  hud(ws, dt);
  requestAnimationFrame(frame);
}

// one continuous shot: painter order back -> front, train always frontmost
function render(ws) {
  const top = mixN(WORLDS.map(w => w.pal[0]), ws);
  const mid = mixN(WORLDS.map(w => w.pal[1]), ws);
  const bot = mixN(WORLDS.map(w => w.pal[2]), ws);
  const g = ctx.createLinearGradient(0, 0, 0, H);
  g.addColorStop(0, css(top)); g.addColorStop(0.55, css(mid)); g.addColorStop(1, css(bot));
  ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
  const overlap = ws[0] * ws[1] + ws[1] * ws[2] + ws[2] * ws[3] + ws[3] * ws[4];
  const camY = ws[2] * H * 0.03 - ws[4] * H * 0.05 + ws[3] * H * 0.015;
  const zoom = 1 + overlap * 0.03;
  ctx.save();
  ctx.translate(W / 2, H / 2 + camY);
  ctx.scale(zoom, zoom);
  ctx.translate(-W / 2, -H / 2);
  drawSpace(ws[4]);
  drawForest(ws[1]);
  drawCyber(ws[3]);
  drawSea(ws[2]);
  drawDesk(ws[0], ws[1]);
  drawRainMorph(ws);
  drawTrack(ws);
  drawSmoke();
  drawTrain(ws);
  ctx.restore();
  ctx.fillStyle = vg; ctx.fillRect(0, 0, W, H);
}

// ---------- 01 desk ----------
function poster(x, y, w, h, c, kind) {
  ctx.save();
  ctx.globalAlpha *= 1;
  ctx.fillStyle = c; ctx.fillRect(x, y, w, h);
  ctx.strokeStyle = 'rgba(255,255,255,0.35)'; ctx.lineWidth = 2; ctx.strokeRect(x + 1, y + 1, w - 2, h - 2);
  ctx.beginPath(); ctx.rect(x, y, w, h); ctx.clip();
  ctx.strokeStyle = 'rgba(255,255,255,0.7)'; ctx.fillStyle = 'rgba(255,255,255,0.7)'; ctx.lineWidth = 1.5;
  if (kind === 0) {
    ctx.beginPath();
    ctx.moveTo(x + w * 0.15, y + h * 0.8); ctx.lineTo(x + w * 0.5, y + h * 0.35); ctx.lineTo(x + w * 0.85, y + h * 0.8);
    ctx.closePath(); ctx.fill();
    circle(x + w * 0.75, y + h * 0.28, Math.min(w, h) * 0.09);
  } else {
    const rx = x + w * 0.5, ry = y + h * 0.45;
    ctx.beginPath(); ctx.ellipse(rx, ry, w * 0.12, h * 0.26, 0, 0, TAU); ctx.fill();
    ctx.beginPath(); ctx.moveTo(rx - w * 0.12, ry + h * 0.12); ctx.lineTo(rx - w * 0.24, ry + h * 0.3);
    ctx.lineTo(rx - w * 0.12, ry + h * 0.24); ctx.moveTo(rx + w * 0.12, ry + h * 0.12);
    ctx.lineTo(rx + w * 0.24, ry + h * 0.3); ctx.lineTo(rx + w * 0.12, ry + h * 0.24); ctx.fill();
    ctx.fillStyle = 'rgba(255,200,120,0.8)';
    ctx.beginPath(); ctx.moveTo(rx - w * 0.06, ry + h * 0.26); ctx.lineTo(rx, ry + h * 0.46); ctx.lineTo(rx + w * 0.06, ry + h * 0.26); ctx.fill();
  }
  ctx.restore();
}

function drawDesk(wd, wf) {
  if (wd < 0.01 && wf < 0.02) return;
  ctx.save();
  ctx.translate(-mouse.x * 5, -mouse.y * 3);
  const deskY = H * 0.78;

  // window
  const wx = W * 0.56, wy = H * 0.12, ww = W * 0.30, wh = H * 0.36;
  ctx.globalAlpha = wd;
  let g = ctx.createLinearGradient(0, wy, 0, wy + wh);
  g.addColorStop(0, '#0b1132'); g.addColorStop(1, '#232a5c');
  ctx.fillStyle = g; rr(wx, wy, ww, wh, 12); ctx.fill();
  ctx.save(); rr(wx, wy, ww, wh, 12); ctx.clip();
  for (let i = 0; i < 30; i++) {
    const a = wd * (0.35 + 0.65 * Math.abs(Math.sin(t * 1.4 + i * 1.7)));
    ctx.fillStyle = `rgba(232,239,255,${a * 0.9})`;
    circle(wx + hash(i, 11) * ww, wy + hash(i, 12) * wh, 1 + hash(i, 13));
  }
  const mr = Math.min(ww, wh) * 0.13;
  ctx.fillStyle = '#f6edcf'; circle(wx + ww * 0.72, wy + wh * 0.3, mr);
  ctx.fillStyle = '#1b2350'; circle(wx + ww * 0.72 - mr * 0.45, wy + wh * 0.3 - mr * 0.3, mr * 0.92);
  ctx.restore();
  ctx.strokeStyle = '#4a3527'; ctx.lineWidth = 8; rr(wx, wy, ww, wh, 12); ctx.stroke();
  ctx.lineWidth = 3;
  ctx.beginPath(); ctx.moveTo(wx + ww / 2, wy + 4); ctx.lineTo(wx + ww / 2, wy + wh - 4);
  ctx.moveTo(wx + 4, wy + wh / 2); ctx.lineTo(wx + ww - 4, wy + wh / 2); ctx.stroke();
  ctx.globalAlpha = 1;

  // posters
  ctx.globalAlpha = wd;
  poster(W * 0.07, H * 0.18, W * 0.075, H * 0.13, '#2e3f66', 0);
  poster(W * 0.17, H * 0.28, W * 0.06, H * 0.10, '#5d3550', 1);
  ctx.globalAlpha = 1;

  // table
  g = ctx.createLinearGradient(0, deskY, 0, H);
  g.addColorStop(0, '#7c4f2e'); g.addColorStop(0.25, '#5f3b22'); g.addColorStop(1, '#20110a');
  ctx.globalAlpha = Math.max(wd, wf * 0.3);
  ctx.fillStyle = g; ctx.fillRect(-30, deskY, W + 60, H - deskY + 30);
  ctx.fillStyle = 'rgba(255,205,140,0.22)'; ctx.fillRect(-30, deskY, W + 60, 3);
  ctx.globalAlpha = 1;

  // lamp
  const lx = W * 0.815;
  ctx.globalAlpha = wd;
  ctx.fillStyle = '#2c3550';
  ctx.beginPath(); ctx.ellipse(lx, deskY + 2, 20, 5, 0, 0, TAU); ctx.fill();
  ctx.fillRect(lx - 2, deskY - 74, 4, 76);
  ctx.strokeStyle = '#2c3550'; ctx.lineWidth = 4;
  ctx.beginPath(); ctx.moveTo(lx, deskY - 72); ctx.lineTo(lx - 26, deskY - 88); ctx.stroke();
  ctx.fillStyle = '#e8b23c';
  ctx.beginPath();
  ctx.moveTo(lx - 44, deskY - 86); ctx.lineTo(lx - 8, deskY - 92);
  ctx.lineTo(lx - 14, deskY - 72); ctx.lineTo(lx - 40, deskY - 70); ctx.closePath(); ctx.fill();
  ctx.globalCompositeOperation = 'lighter';
  g = ctx.createRadialGradient(lx - 26, deskY - 76, 4, lx - 26, deskY - 76, 90);
  g.addColorStop(0, `rgba(255,190,100,${0.55 * wd})`); g.addColorStop(1, 'rgba(255,190,100,0)');
  ctx.fillStyle = g; ctx.fillRect(lx - 116, deskY - 166, 180, 180);
  ctx.fillStyle = `rgba(255,207,142,${0.1 * wd})`;
  ctx.beginPath();
  ctx.moveTo(lx - 42, deskY - 78); ctx.lineTo(lx - 12, deskY - 78);
  ctx.lineTo(lx + 26, deskY); ctx.lineTo(lx - 84, deskY); ctx.closePath(); ctx.fill();
  ctx.globalCompositeOperation = 'source-over';
  ctx.globalAlpha = 1;

  // books
  ctx.globalAlpha = wd;
  ctx.fillStyle = '#a34a3f'; ctx.fillRect(W * 0.13, deskY - 12, 74, 12);
  ctx.fillStyle = '#3f6a8a'; ctx.fillRect(W * 0.13 + 5, deskY - 24, 64, 12);
  ctx.fillStyle = '#c7a24a'; ctx.fillRect(W * 0.13 + 10, deskY - 35, 52, 11);
  ctx.globalAlpha = 1;

  // mug + steam
  ctx.globalAlpha = wd;
  const mxg = W * 0.29;
  ctx.fillStyle = '#d96a4a'; rr(mxg, deskY - 22, 22, 22, 4); ctx.fill();
  ctx.strokeStyle = '#d96a4a'; ctx.lineWidth = 4;
  ctx.beginPath(); ctx.arc(mxg + 24, deskY - 11, 7, -1.2, 1.2); ctx.stroke();
  ctx.strokeStyle = `rgba(255,233,208,${0.5 * wd})`; ctx.lineWidth = 1.5;
  for (let s = 0; s < 2; s++) {
    ctx.beginPath();
    for (let k = 0; k <= 15; k++) {
      const xx = mxg + 8 + s * 6 + Math.sin(t * 2 + k * 0.6 + s * 2) * 3;
      const yy = deskY - 26 - k * 2.4;
      k ? ctx.lineTo(xx, yy) : ctx.moveTo(xx, yy);
    }
    ctx.stroke();
  }
  ctx.globalAlpha = 1;

  // plant: grows into the forest canopy (THE morph)
  const px = W * 0.47, ps = 1 + wf * 3.4;
  ctx.globalAlpha = Math.max(wd, wf * 0.5);
  ctx.fillStyle = '#b0553a';
  ctx.beginPath();
  ctx.moveTo(px - 17, deskY - 30); ctx.lineTo(px + 17, deskY - 30);
  ctx.lineTo(px + 12, deskY); ctx.lineTo(px - 12, deskY); ctx.closePath(); ctx.fill();
  for (let i = 0; i < 6; i++) {
    const a = -Math.PI / 2 + (i - 2.5) * 0.42 + Math.sin(t * 0.8 + i) * 0.04;
    const len = (46 + 26 * hash(i, 9)) * ps;
    const ex = px + Math.cos(a) * len, ey = deskY - 30 + Math.sin(a) * len;
    ctx.strokeStyle = '#2c6e44'; ctx.lineWidth = 3 * Math.min(ps, 1.8);
    ctx.beginPath(); ctx.moveTo(px, deskY - 30);
    ctx.quadraticCurveTo(px + Math.cos(a) * len * 0.5, deskY - 30 + Math.sin(a) * len * 0.55, ex, ey); ctx.stroke();
    ctx.fillStyle = i % 2 ? '#3f9e5f' : '#2f8a52';
    ctx.save(); ctx.translate(ex, ey); ctx.rotate(a + Math.PI / 2);
    ctx.beginPath(); ctx.ellipse(0, -8 * ps, 5 * ps, 11 * ps, 0, 0, TAU); ctx.fill();
    ctx.restore();
  }
  ctx.globalAlpha = 1;

  // toy blocks
  ctx.globalAlpha = wd;
  ctx.fillStyle = '#59c8e8'; ctx.fillRect(W * 0.62, deskY - 15, 15, 15);
  ctx.fillStyle = '#e86a59'; ctx.fillRect(W * 0.62 + 17, deskY - 15, 15, 15);
  ctx.fillStyle = '#e8c959'; ctx.fillRect(W * 0.62 + 8, deskY - 30, 15, 15);
  ctx.fillStyle = `rgba(255,217,168,${0.55 * wd})`;
  ctx.font = '600 11px ui-monospace,monospace';
  ctx.fillText('TOY TRACK · 001', W * 0.40, deskY + 34);
  ctx.globalAlpha = 1;
  ctx.restore();
}

// ---------- 02 storm forest ----------
function hillLayer(baseY, amp, freq, seed, col, par) {
  const off = dist * par;
  ctx.fillStyle = col;
  ctx.beginPath(); ctx.moveTo(-20, H + 20);
  for (let x = -20; x <= W + 20; x += 24) {
    const y = baseY + Math.sin((x + off) * freq) * amp + Math.sin((x + off) * freq * 2.7 + seed) * amp * 0.4;
    ctx.lineTo(x, y);
  }
  ctx.lineTo(W + 20, H + 20); ctx.closePath(); ctx.fill();
}
function treeRow(sp, par, baseY, hM, trunk, canopy, wf, seed) {
  const off = dist * par;
  const start = Math.floor(off / sp) - 1;
  const n = Math.ceil(W / sp) + 3;
  for (let i = start; i < start + n; i++) {
    const x = i * sp - off + (hash(i, seed) - 0.5) * sp * 0.5;
    const h = hM * (0.55 + 0.45 * hash(i, seed + 1));
    const sway = Math.sin(t * 1.3 + i * 0.9) * 4;
    ctx.globalAlpha = wf * 0.95;
    ctx.fillStyle = trunk;
    ctx.fillRect(x - 2.5, baseY - h, 5, h);
    const r = h * 0.3;
    ctx.fillStyle = canopy;
    circle(x + sway, baseY - h * 0.78, r);
    circle(x - r * 0.75 + sway, baseY - h * 0.6, r * 0.78);
    circle(x + r * 0.75 + sway, baseY - h * 0.62, r * 0.72);
    if (hash(i, seed + 2) > 0.55) {
      ctx.fillStyle = `rgba(125,255,176,${wf * (0.4 + 0.4 * Math.sin(t * 2 + i))})`;
      circle(x + sway + r * 0.3, baseY - h * 0.8, 2.2);
    }
  }
  ctx.globalAlpha = 1;
}
function drawForest(wf) {
  if (wf < 0.01) return;
  ctx.save();
  ctx.globalAlpha = wf;
  hillLayer(H * 0.55, 46, 0.0016, 11, 'rgba(10,32,29,0.95)', 0.05);
  hillLayer(H * 0.62, 60, 0.0021, 27, 'rgba(8,26,24,0.98)', 0.1);
  ctx.globalAlpha = 1;
  let g = ctx.createLinearGradient(0, H * 0.5, 0, H * 0.78);
  g.addColorStop(0, 'rgba(140,220,190,0)');
  g.addColorStop(0.5, `rgba(140,220,190,${wf * 0.16})`);
  g.addColorStop(1, 'rgba(140,220,190,0)');
  ctx.fillStyle = g; ctx.fillRect(0, H * 0.5, W, H * 0.3);
  treeRow(95, 0.22, H * 0.74, H * 0.30, '#123528', '#1d5741', wf, 101);
  treeRow(150, 0.5, H * 0.84, H * 0.52, '#0d2a1e', '#146b44', wf, 202);
  g = ctx.createLinearGradient(0, H * 0.78, 0, H);
  g.addColorStop(0, 'rgba(10,36,28,0.9)'); g.addColorStop(1, 'rgba(4,18,13,1)');
  ctx.globalAlpha = wf; ctx.fillStyle = g; ctx.fillRect(0, H * 0.78, W, H * 0.22);
  ctx.globalAlpha = wf * 0.25; ctx.fillStyle = '#9fe8c8';
  for (let i = 0; i < 8; i++) {
    const x = wrap(hash(i, 301) * (W + 100) - dist * 0.5, W + 100) - 50;
    const y = H * 0.82 + hash(i, 302) * H * 0.12;
    ctx.beginPath(); ctx.ellipse(x, y, 14 + 22 * hash(i, 303), 2, 0, 0, TAU); ctx.fill();
  }
  ctx.globalAlpha = 1;
  if (flash > 0.02) {
    ctx.fillStyle = `rgba(215,233,255,${flash * 0.28 * wf})`; ctx.fillRect(0, 0, W, H);
    ctx.strokeStyle = '#eaf4ff'; ctx.lineWidth = 2.5;
    ctx.shadowColor = '#bfe0ff'; ctx.shadowBlur = 22;
    ctx.beginPath(); let bx = flashX, by = -10; ctx.moveTo(bx, by);
    for (let k = 0; k < 9; k++) { bx += (hash(k, 311) - 0.5) * 90; by += H * 0.06; ctx.lineTo(bx, by); }
    ctx.stroke(); ctx.shadowBlur = 0;
  }
  ctx.restore();
}

// rain (forest) <-> bubbles (sea) morph on the SAME particle positions
function drawRainMorph(ws) {
  const wf = ws[1], wv = ws[2];
  if (wf + wv < 0.01) return;
  ctx.save();
  ctx.globalCompositeOperation = 'lighter';
  for (let i = 0; i < 130; i++) {
    const spd = 0.6 + hash(i, 70);
    const x = wrap(hash(i, 71) * (W + 240) - dist * 0.3 - t * 46 * spd, W + 240) - 120;
    const yFall = wrap(hash(i, 72) * H + t * (280 + 260 * spd), H + 160) - 80;
    const yRise = H + 80 - wrap(hash(i, 73) * H + t * (60 + 90 * spd), H + 160);
    const y = lerp(yFall, yRise, wv);
    if (wf > 0.02) {
      ctx.strokeStyle = `rgba(205,232,255,${0.5 * wf})`; ctx.lineWidth = 1.4;
      ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x - 5, y + 13 + 9 * spd); ctx.stroke();
    }
    if (wv > 0.02) {
      const r = 1.6 + 2.4 * spd;
      ctx.strokeStyle = `rgba(140,225,255,${0.55 * wv})`; ctx.lineWidth = 1.2;
      ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.stroke();
      ctx.fillStyle = `rgba(200,245,255,${0.25 * wv})`;
      circle(x - r * 0.3, y - r * 0.3, r * 0.3);
    }
  }
  ctx.restore();
}

// ---------- 03 glowing abyss ----------
function drawSea(wv) {
  if (wv < 0.01) return;
  ctx.save();
  ctx.translate(-mouse.x * 8, -mouse.y * 5);
  ctx.globalCompositeOperation = 'lighter';
  for (let i = 0; i < 5; i++) {
    const rx = W * (0.14 + i * 0.17) + Math.sin(t * 0.3 + i * 1.8) * 46;
    const wdt = 34 + i * 20;
    ctx.fillStyle = `rgba(143,216,255,${wv * (0.05 + 0.03 * Math.sin(t * 0.7 + i * 2))})`;
    ctx.beginPath();
    ctx.moveTo(rx - 8, -20); ctx.lineTo(rx + 8, -20);
    ctx.lineTo(rx + wdt, H * 0.82); ctx.lineTo(rx - wdt, H * 0.82);
    ctx.closePath(); ctx.fill();
  }
  ctx.globalCompositeOperation = 'source-over';
  for (let i = 0; i < 70; i++) {
    const x = wrap(hash(i, 31) * (W + 80) - dist * (0.05 + 0.08 * hash(i, 32)), W + 80) - 40;
    const y = wrap(hash(i, 33) * H + Math.sin(t * 0.5 + i) * 26 - dist * 0.04, H + 60) - 30;
    const c = hash(i, 35) > 0.82 ? '#ff7ae0' : '#59e6ff';
    ctx.fillStyle = c;
    ctx.globalAlpha = wv * (0.25 + 0.55 * Math.abs(Math.sin(t * (0.6 + hash(i, 34)) + i)));
    circle(x, y, 1 + 2.2 * hash(i, 36));
  }
  ctx.globalAlpha = 1;
  for (let j = 0; j < 4; j++) {
    const jx = wrap(hash(j, 41) * (W + 260) - dist * 0.12, W + 260) - 130;
    const jy = H * (0.2 + 0.45 * hash(j, 42)) + Math.sin(t * 0.6 + j * 1.3) * 20;
    const R = 24 + 16 * hash(j, 43);
    const pulse = 0.86 + 0.14 * Math.sin(t * 2.3 + j * 1.7);
    const col = j % 2 ? '122,224,255' : '255,138,226';
    ctx.globalCompositeOperation = 'lighter';
    let g = ctx.createRadialGradient(jx, jy, 2, jx, jy, R * 3);
    g.addColorStop(0, `rgba(${col},${0.3 * wv})`); g.addColorStop(1, `rgba(${col},0)`);
    ctx.fillStyle = g; ctx.fillRect(jx - R * 3, jy - R * 3, R * 6, R * 6);
    ctx.globalCompositeOperation = 'source-over';
    ctx.fillStyle = `rgba(${col},${0.75 * wv})`;
    ctx.beginPath();
    ctx.arc(jx, jy, R * pulse, Math.PI, 0);
    ctx.quadraticCurveTo(jx + R * 0.6 * pulse, jy + R * 0.5 * pulse, jx + R * 0.2, jy + R * 0.34 * pulse);
    ctx.quadraticCurveTo(jx, jy + R * 0.5 * pulse, jx - R * 0.2, jy + R * 0.34 * pulse);
    ctx.quadraticCurveTo(jx - R * 0.6 * pulse, jy + R * 0.5 * pulse, jx - R * pulse, jy);
    ctx.closePath(); ctx.fill();
    ctx.strokeStyle = `rgba(${col},${0.5 * wv})`; ctx.lineWidth = 1.4;
    for (let k = 0; k < 5; k++) {
      const x0 = jx - R * 0.7 + k * R * 0.35;
      ctx.beginPath();
      for (let s = 0; s <= 10; s++) {
        const xx = x0 + Math.sin(t * 1.8 + k + s * 0.5) * 4 * (s / 10);
        const yy = jy + s * R * 0.2;
        s ? ctx.lineTo(xx, yy) : ctx.moveTo(xx, yy);
      }
      ctx.stroke();
    }
  }
  ctx.globalAlpha = wv * 0.8; ctx.strokeStyle = '#14513f'; ctx.lineWidth = 5; ctx.lineCap = 'round';
  for (let i = 0; i < 9; i++) {
    const kx = wrap(hash(i, 45) * (W + 120) - dist * 0.45, W + 120) - 60;
    const kh = H * (0.16 + 0.12 * hash(i, 46));
    ctx.beginPath();
    for (let s = 0; s <= 6; s++) {
      const xx = kx + Math.sin(t * 1.1 + i + s * 0.7) * 8 * (s / 6);
      const yy = H + 10 - s * (kh / 6);
      s ? ctx.lineTo(xx, yy) : ctx.moveTo(xx, yy);
    }
    ctx.stroke();
  }
  ctx.lineCap = 'butt'; ctx.globalAlpha = 1;
  let g2 = ctx.createLinearGradient(0, H * 0.86, 0, H);
  g2.addColorStop(0, 'rgba(4,16,28,0)'); g2.addColorStop(1, 'rgba(2,8,15,0.95)');
  ctx.globalAlpha = wv; ctx.fillStyle = g2; ctx.fillRect(0, H * 0.86, W, H * 0.14);
  ctx.fillStyle = '#03101c';
  for (let i = 0; i < 6; i++) {
    const x = wrap(hash(i, 47) * (W + 200) - dist * 0.5, W + 200) - 100;
    ctx.beginPath();
    ctx.ellipse(x, H + 14, 90 + 70 * hash(i, 48), 40 + 26 * hash(i, 49), 0, Math.PI, 0);
    ctx.fill();
  }
  ctx.globalAlpha = 1;
  ctx.restore();
}

// ---------- 04 neon megacity ----------
function glow(x, y, r, c, a) {
  const g = ctx.createRadialGradient(x, y, 2, x, y, r);
  g.addColorStop(0, css(c, a)); g.addColorStop(1, css(c, 0));
  ctx.fillStyle = g; ctx.fillRect(x - r, y - r, r * 2, r * 2);
}
function buildingRow(sp, par, baseY, hMax, fill, wc, win, seed) {
  const off = dist * par;
  const start = Math.floor(off / sp) - 1;
  const n = Math.ceil(W / sp) + 3;
  for (let i = start; i < start + n; i++) {
    const x = i * sp - off + (hash(i, seed) - 0.5) * 22;
    const bh = hMax * (0.45 + 0.55 * hash(i, seed + 1));
    const bw = sp * (0.55 + 0.3 * hash(i, seed + 2));
    const y = baseY - bh;
    ctx.globalAlpha = wc;
    ctx.fillStyle = fill; ctx.fillRect(x, y, bw, bh);
    if (hash(i, seed + 3) > 0.62) {
      ctx.fillRect(x + bw * 0.5 - 1, y - 16, 2, 16);
      if (Math.sin(t * 3 + i) > 0.55) { ctx.fillStyle = '#ff4d5e'; circle(x + bw * 0.5, y - 18, 2); }
    }
    if (win) {
      const cols = Math.max(2, Math.floor(bw / 15)), rows = Math.max(3, Math.floor(bh / 21));
      for (let c = 0; c < cols; c++) for (let r = 0; r < rows; r++) {
        if (hash(i * 97 + c * 13 + r * 7, seed + 4) <= 0.55) continue;
        const pick = hash(i * 31 + c + r * 5, seed + 5);
        ctx.fillStyle = pick > 0.75 ? '#ff6adf' : pick > 0.4 ? '#6fe8ff' : '#ffe45a';
        ctx.globalAlpha = wc * (0.45 + 0.3 * Math.sin(t * 2 + c * 1.3 + r * 0.7));
        ctx.fillRect(x + 5 + c * 14, y + 7 + r * 20, 7, 10);
      }
    }
    if (hash(i, seed + 6) > 0.55) {
      const nc = hash(i, seed + 7) > 0.5 ? '#ff5ad0' : '#59f7ff';
      ctx.shadowColor = nc; ctx.shadowBlur = 12;
      ctx.fillStyle = nc;
      ctx.globalAlpha = wc * (0.75 + 0.25 * Math.sin(t * 3.1 + i));
      ctx.fillRect(x - 2, y + 4, 3, bh * 0.75);
      ctx.shadowBlur = 0;
    }
  }
  ctx.globalAlpha = 1;
}
function holo(x, y, a, col) {
  const s = 34 + 6 * Math.sin(t * 1.4);
  ctx.save();
  ctx.globalCompositeOperation = 'lighter';
  ctx.strokeStyle = col; ctx.lineWidth = 1.6;
  ctx.globalAlpha = a * (0.5 + 0.3 * Math.sin(t * 2.2));
  for (let i = 0; i < 3; i++) {
    const squash = 0.32 * (0.6 + 0.4 * Math.cos(t * 1.2 + i * 2.1));
    ctx.beginPath();
    ctx.ellipse(x, y + i * 10, s * (1 + i * 0.45), Math.max(3, s * (1 + i * 0.45) * squash), 0, 0, TAU);
    ctx.stroke();
  }
  ctx.beginPath();
  ctx.moveTo(x, y - s * 0.5); ctx.lineTo(x + s * 0.4, y + s * 0.35);
  ctx.lineTo(x - s * 0.4, y + s * 0.35); ctx.closePath(); ctx.stroke();
  ctx.restore();
}
function drawRain(w, col, alpha) {
  if (w < 0.02) return;
  ctx.save();
  ctx.globalCompositeOperation = 'lighter';
  ctx.strokeStyle = css(col, alpha * w); ctx.lineWidth = 1.2;
  ctx.beginPath();
  for (let i = 0; i < 70; i++) {
    const spd = 0.5 + hash(i, 80);
    const x = wrap(hash(i, 81) * (W + 200) - dist * 0.25 - t * 40 * spd, W + 200) - 100;
    const y = wrap(hash(i, 82) * H + t * (240 + 200 * spd), H + 120) - 60;
    ctx.moveTo(x, y); ctx.lineTo(x - 4, y + 11 + 7 * spd);
  }
  ctx.stroke();
  ctx.restore();
}
function drawCyber(wc) {
  if (wc < 0.01) return;
  ctx.save();
  ctx.translate(-mouse.x * 10, -mouse.y * 6);
  ctx.globalCompositeOperation = 'lighter';
  glow(W * 0.25, H * 0.5, W * 0.3, [255, 84, 215], wc * 0.10);
  glow(W * 0.75, H * 0.45, W * 0.32, [0, 220, 255], wc * 0.10);
  ctx.globalCompositeOperation = 'source-over';
  buildingRow(78, 0.18, H * 0.86, H * 0.55, '#0e0822', wc, false, 501);
  buildingRow(132, 0.42, H * 0.86, H * 0.72, '#180d31', wc, true, 601);
  let g = ctx.createLinearGradient(0, H * 0.86, 0, H);
  g.addColorStop(0, 'rgba(18,8,38,0.9)'); g.addColorStop(1, 'rgba(5,3,16,1)');
  ctx.globalAlpha = wc; ctx.fillStyle = g; ctx.fillRect(0, H * 0.86, W, H * 0.14);
  ctx.globalAlpha = 1;
  ctx.globalCompositeOperation = 'lighter';
  for (let i = 0; i < 26; i++) {
    const x = wrap(hash(i, 711) * (W + 100) - dist * 0.5, W + 100) - 50;
    const y = H * 0.87 + hash(i, 712) * H * 0.1;
    const len = 14 + 30 * hash(i, 713);
    ctx.fillStyle = hash(i, 714) > 0.5 ? '#ff5ad0' : '#59f7ff';
    ctx.globalAlpha = wc * (0.1 + 0.12 * Math.abs(Math.sin(t * 1.5 + i)));
    ctx.fillRect(x, y, len, 1.6);
  }
  ctx.globalAlpha = 1;
  for (let i = 0; i < 10; i++) {
    const lane = i % 2, spd = 320 + 240 * hash(i, 721);
    const x = lane ? W + 60 - wrap(t * spd + i * (W / 9), W + 120) : wrap(t * spd + i * (W / 9), W + 120) - 60;
    const y = lane ? H * 0.905 : H * 0.875;
    const dir = lane ? -1 : 1;
    const g2 = ctx.createLinearGradient(x - 46 * dir, y, x, y);
    g2.addColorStop(0, 'rgba(0,0,0,0)');
    g2.addColorStop(1, lane ? 'rgba(255,120,150,0.9)' : 'rgba(160,255,255,0.9)');
    ctx.strokeStyle = g2; ctx.lineWidth = 2.4;
    ctx.globalAlpha = wc * 0.8;
    ctx.beginPath(); ctx.moveTo(x - 46 * dir, y); ctx.lineTo(x, y); ctx.stroke();
  }
  ctx.globalAlpha = 1;
  ctx.globalCompositeOperation = 'source-over';
  holo(W * 0.3, H * 0.34, wc, '#59f7ff');
  holo(W * 0.72, H * 0.30, wc, '#ff5ad0');
  drawRain(wc * 0.5, [150, 190, 255], 0.22);
  ctx.restore();
}

// ---------- 05 open cosmos ----------
function drawSpace(wsp) {
  if (wsp < 0.01) return;
  const pars = [0.03, 0.06, 0.1], sizes = [1, 1.6, 2.3];
  for (let L = 0; L < 3; L++) {
    for (let i = 0; i < stars[L].length; i++) {
      const st = stars[L][i];
      const x = wrap(st.x * (W + 80) - dist * pars[L], W + 80) - 40;
      const y = st.y * H;
      const tw = 0.45 + 0.55 * Math.abs(Math.sin(t * st.sp + st.ph));
      ctx.fillStyle = `rgba(232,236,255,${wsp * tw * (L === 2 ? 1 : 0.7)})`;
      circle(x, y, sizes[L]);
      if (L === 2 && hash(i, 900) > 0.6) {
        ctx.strokeStyle = `rgba(255,255,255,${wsp * tw * 0.5})`; ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(x - 5, y); ctx.lineTo(x + 5, y);
        ctx.moveTo(x, y - 5); ctx.lineTo(x, y + 5);
        ctx.stroke();
      }
    }
  }
  ctx.globalCompositeOperation = 'lighter';
  const blobs = [[0.2, 0.32, 0.55, [110, 60, 240]], [0.66, 0.5, 0.6, [40, 120, 255]], [0.44, 0.78, 0.42, [255, 80, 200]], [0.86, 0.2, 0.45, [80, 220, 255]]];
  for (let i = 0; i < blobs.length; i++) {
    const [bx, by, br, bc] = blobs[i];
    const x = wrap(bx * (W + 400) - dist * 0.015, W + 400) - 200;
    const y = by * H + Math.sin(t * 0.1 + i) * 14;
    const g = ctx.createRadialGradient(x, y, 2, x, y, br * H);
    g.addColorStop(0, css(bc, 0.2 * wsp)); g.addColorStop(1, css(bc, 0));
    ctx.fillStyle = g; ctx.fillRect(x - br * H, y - br * H, br * H * 2, br * H * 2);
  }
  ctx.globalCompositeOperation = 'source-over';
  // ringed planet
  const px = W * 0.74, py = H * 0.28, R = H * 0.16;
  let g = ctx.createRadialGradient(px - R * 0.4, py - R * 0.4, R * 0.1, px, py, R);
  g.addColorStop(0, '#aebfff'); g.addColorStop(0.55, '#4a5cae'); g.addColorStop(1, '#131b44');
  ctx.globalAlpha = wsp; ctx.fillStyle = g; circle(px, py, R);
  ctx.fillStyle = 'rgba(13,20,54,0.35)';
  circle(px - R * 0.3, py + R * 0.2, R * 0.16);
  circle(px + R * 0.25, py - R * 0.1, R * 0.12);
  circle(px + R * 0.05, py + R * 0.45, R * 0.09);
  ctx.save();
  ctx.translate(px, py); ctx.rotate(-0.32); ctx.scale(1, 0.3);
  ctx.strokeStyle = `rgba(205,185,255,${wsp * 0.75})`; ctx.lineWidth = 7;
  ctx.beginPath(); ctx.arc(0, 0, R * 1.65, 0, TAU); ctx.stroke();
  ctx.strokeStyle = `rgba(205,185,255,${wsp * 0.45})`; ctx.lineWidth = 3;
  ctx.beginPath(); ctx.arc(0, 0, R * 1.88, 0, TAU); ctx.stroke();
  ctx.restore();
  ctx.globalAlpha = 1;
  // shooting stars
  if (wsp > 0.25 && Math.random() < 0.008) shoots.push({ x: Math.random() * W, y: Math.random() * H * 0.4, vx: -(500 + Math.random() * 300), vy: 160 + Math.random() * 120, life: 1 });
  for (let i = shoots.length - 1; i >= 0; i--) {
    const sh = shoots[i];
    sh.x += sh.vx * 0.016; sh.y += sh.vy * 0.016; sh.life -= 0.012;
    if (sh.life <= 0 || sh.x < -100) { shoots.splice(i, 1); continue; }
    const g2 = ctx.createLinearGradient(sh.x, sh.y, sh.x - sh.vx * 0.22, sh.y - sh.vy * 0.22);
    g2.addColorStop(0, `rgba(255,255,255,${0.9 * sh.life * wsp})`);
    g2.addColorStop(1, 'rgba(255,255,255,0)');
    ctx.strokeStyle = g2; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(sh.x, sh.y); ctx.lineTo(sh.x - sh.vx * 0.22, sh.y - sh.vy * 0.22); ctx.stroke();
  }
}

// ---------- shared continuous track ----------
const railCols = [[122, 74, 42], [96, 62, 40], [64, 150, 175], [0, 229, 255], [225, 235, 255]];
function drawTrack(ws) {
  const col = mixN(railCols, ws);
  const glowAmt = ws[2] * 0.35 + ws[3] * 0.8 + ws[4] * 0.95;
  if (glowAmt > 0.02) { ctx.shadowColor = css(col, 0.9); ctx.shadowBlur = 16 * glowAmt; }
  ctx.strokeStyle = css(col, 0.95); ctx.lineWidth = 3;
  ctx.beginPath();
  for (let x = -20; x <= W + 20; x += 16) {
    const y = trackY(x, ws);
    x === -20 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
  }
  ctx.stroke();
  ctx.strokeStyle = css(mix(col, [255, 255, 255], 0.25), 0.8); ctx.lineWidth = 2;
  ctx.beginPath();
  for (let x = -20; x <= W + 20; x += 16) {
    const y = trackY(x, ws) - 4;
    x === -20 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
  }
  ctx.stroke();
  ctx.shadowBlur = 0;
  const sp = 26, off = wrap(dist, sp);
  ctx.strokeStyle = css(mix(col, [0, 0, 0], 0.4), 0.9); ctx.lineWidth = 2;
  ctx.beginPath();
  for (let x = -off - 30; x <= W + 30; x += sp) {
    const y = trackY(x, ws);
    ctx.moveTo(x, y + 3); ctx.lineTo(x, y + 9);
  }
  ctx.stroke();
}

// ---------- smoke / bubbles / sparks ----------
function emitSmoke(x, y, ws) {
  if (puffs.length >= 46) return;
  puffs.push({ x, y, vx: -(20 + Math.random() * 15), vy: -(26 + Math.random() * 18), r: 3 + Math.random() * 3, life: 0, max: 1.6 + Math.random() * 0.8, ws: ws.slice() });
}
function drawSmoke() {
  ctx.save();
  ctx.globalCompositeOperation = 'lighter';
  for (let i = puffs.length - 1; i >= 0; i--) {
    const f = puffs[i];
    f.life += 0.016;
    const k = f.life / f.max;
    if (k >= 1) { puffs.splice(i, 1); continue; }
    f.x += f.vx * 0.016; f.y += f.vy * 0.016;
    const r = f.r * (1 + k * 2.2);
    if (f.ws[2] > 0.5) {
      ctx.strokeStyle = `rgba(159,228,255,${(1 - k) * 0.5})`; ctx.lineWidth = 1.2;
      ctx.beginPath(); ctx.arc(f.x, f.y, r * 0.8, 0, TAU); ctx.stroke();
    } else if (f.ws[4] > 0.5) {
      ctx.fillStyle = `rgba(207,214,255,${(1 - k) * 0.55})`;
      circle(f.x, f.y, r * 0.35);
    } else {
      ctx.fillStyle = `rgba(174,182,200,${(1 - k) * 0.22})`;
      circle(f.x, f.y, r);
    }
  }
  ctx.restore();
}

// ---------- the train (always frontmost) ----------
function wheel(x, y, r) {
  ctx.fillStyle = '#1c2230'; circle(x, y, r);
  ctx.strokeStyle = '#8a94ad'; ctx.lineWidth = 1.6;
  ctx.beginPath(); ctx.arc(x, y, r - 2.4, 0, TAU); ctx.stroke();
  for (let k = 0; k < 4; k++) {
    const a = dist * 0.06 + k * TAU / 4;
    ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + Math.cos(a) * (r - 3), y + Math.sin(a) * (r - 3)); ctx.stroke();
  }
}
function car(x, c1) {
  rr(x, -34, 46, 24, 5); ctx.fillStyle = c1; ctx.fill();
  rr(x + 6, -30, 34, 9, 3); ctx.fillStyle = 'rgba(255,255,255,0.25)'; ctx.fill();
  wheel(x + 10, -6, 7); wheel(x + 36, -6, 7);
  ctx.strokeStyle = '#3a4358'; ctx.lineWidth = 3;
  ctx.beginPath(); ctx.moveTo(x + 46, -24); ctx.lineTo(x + 58, -24); ctx.stroke();
}
function drawTrain(ws) {
  const tx = W * 0.38, ty = trackY(tx, ws);
  const tilt = Math.atan2(trackY(tx + 12, ws) - trackY(tx - 12, ws), 24);
  const s = Math.min(W, H) / 720;
  const bob = Math.sin(t * 6) * 1.1;
  const accent = mixN(WORLDS.map(w => w.accent), ws);
  ctx.save();
  ctx.translate(tx, ty + bob); ctx.rotate(tilt); ctx.scale(s, s);
  ctx.globalCompositeOperation = 'lighter';
  let g = ctx.createLinearGradient(56, -18, 250, -18);
  g.addColorStop(0, css(accent, 0.3)); g.addColorStop(1, css(accent, 0));
  ctx.fillStyle = g;
  ctx.beginPath();
  ctx.moveTo(54, -22); ctx.lineTo(250, -72); ctx.lineTo(250, 8); ctx.lineTo(54, -12);
  ctx.closePath(); ctx.fill();
  ctx.globalCompositeOperation = 'source-over';
  car(-112, '#3f6aa8'); car(-58, '#c8863c');
  // cargo orb — accent color morphs with the world
  ctx.globalCompositeOperation = 'lighter';
  g = ctx.createRadialGradient(-35, -40, 1, -35, -40, 20);
  g.addColorStop(0, css(accent, 0.95)); g.addColorStop(1, css(accent, 0));
  ctx.fillStyle = g; ctx.fillRect(-55, -60, 40, 40);
  ctx.fillStyle = 'rgba(255,255,255,0.95)'; circle(-35, -40, 3.2);
  ctx.globalCompositeOperation = 'source-over';
  // locomotive
  rr(-8, -38, 62, 30, 7); ctx.fillStyle = '#e14b3c'; ctx.fill();
  ctx.fillStyle = '#f2f2f2'; ctx.fillRect(-8, -22, 62, 4);
  rr(18, -52, 30, 16, 4); ctx.fillStyle = '#b83a2e'; ctx.fill();
  rr(24, -49, 12, 10, 2); ctx.fillStyle = 'rgba(210,240,255,0.8)'; ctx.fill();
  rr(2, -50, 10, 14, 2); ctx.fillStyle = '#2c3550'; ctx.fill();
  rr(0, -53, 14, 5, 2); ctx.fill();
  ctx.fillStyle = '#8a2f26';
  ctx.beginPath(); ctx.moveTo(54, -8); ctx.lineTo(62, -2); ctx.lineTo(54, -2); ctx.closePath(); ctx.fill();
  ctx.fillStyle = '#fff6d8'; circle(52, -16, 3.5);
  wheel(4, -6, 8); wheel(34, -6, 8); wheel(50, -6, 6);
  ctx.fillStyle = '#222838'; ctx.fillRect(-10, -10, 66, 4);
  ctx.restore();
  if (Math.random() < 0.6) emitSmoke(tx + 7 * s, ty - 55 * s + bob, ws);
}

// ---------- HUD ----------
function hud(ws, dt) {
  el.fill.style.width = (p * 100).toFixed(2) + '%';
  el.hint.style.opacity = p < 0.02 ? 1 : 0;
  hudTick -= dt;
  if (hudTick <= 0) {
    hudTick = 0.15;
    const kmh = Math.round(Math.abs(p - lastP) / Math.max(dt, 0.001) * 520);
    el.speed.textContent = kmh + ' km/h';
  }
  lastP = p;
  let idx = 0;
  for (let i = 1; i < 5; i++) if (ws[i] > ws[idx]) idx = i;
  if (idx !== curWorld) {
    curWorld = idx;
    el.wInner.classList.add('hide');
    clearTimeout(swapTimer);
    swapTimer = setTimeout(() => {
      el.wNum.textContent = '0' + (idx + 1) + ' / 05';
      el.wName.textContent = WORLDS[idx].name;
      el.wEn.textContent = WORLDS[idx].en;
      el.wDesc.textContent = WORLDS[idx].desc;
      el.wInner.classList.remove('hide');
    }, 360);
  }
  const centers = [0, 0.22, 0.51, 0.76, 0.91];
  el.nodes.forEach((nd, i) => {
    nd.classList.toggle('on', p >= centers[i] - 0.03);
    nd.classList.toggle('cur', i === idx);
  });
  el.end.classList.toggle('show', p > 0.985);
}

// ---------- init ----------
history.scrollRestoration = 'manual';
scrollTo(0, 0);
resize();
last = performance.now();
requestAnimationFrame(frame);
