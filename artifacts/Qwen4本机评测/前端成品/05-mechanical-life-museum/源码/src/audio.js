// 程序化音频：环境低鸣 + 机械音效，全部由 WebAudio 合成，无外部素材。
let ctx = null, master = null, drone = null, noiseBuf = null, muted = false;

function makeNoiseBuffer() {
  const len = ctx.sampleRate * 1.2;
  const buf = ctx.createBuffer(1, len, ctx.sampleRate);
  const d = buf.getChannelData(0);
  for (let i = 0; i < len; i++) d[i] = Math.random() * 2 - 1;
  return buf;
}

export function initAudio() {
  if (ctx) { if (ctx.state === 'suspended') ctx.resume(); return; }
  try {
    ctx = new (window.AudioContext || window.webkitAudioContext)();
  } catch (e) { return; }
  master = ctx.createGain();
  master.gain.value = muted ? 0 : 0.5;
  master.connect(ctx.destination);
  noiseBuf = makeNoiseBuffer();

  // 环境低鸣：两个失谐正弦 + 低通 + 缓慢 LFO
  drone = { oscs: [], gains: [] };
  const lp = ctx.createBiquadFilter();
  lp.type = 'lowpass'; lp.frequency.value = 240; lp.Q.value = 0.6;
  const dg = ctx.createGain(); dg.gain.value = 0.05;
  lp.connect(dg); dg.connect(master);
  [55, 55.4, 110.2].forEach((f, i) => {
    const o = ctx.createOscillator();
    o.type = i === 2 ? 'triangle' : 'sine';
    o.frequency.value = f;
    const g = ctx.createGain(); g.gain.value = i === 2 ? 0.25 : 1;
    o.connect(g); g.connect(lp); o.start();
    drone.oscs.push(o);
  });
  const lfo = ctx.createOscillator(); lfo.frequency.value = 0.06;
  const lfoG = ctx.createGain(); lfoG.gain.value = 0.022;
  lfo.connect(lfoG); lfoG.connect(dg.gain); lfo.start();

  // 高频微光
  const sh = ctx.createOscillator(); sh.type = 'sine'; sh.frequency.value = 661;
  const shg = ctx.createGain(); shg.gain.value = 0.004;
  const trem = ctx.createOscillator(); trem.frequency.value = 0.11;
  const tremG = ctx.createGain(); tremG.gain.value = 0.003;
  trem.connect(tremG); tremG.connect(shg.gain);
  sh.connect(shg); shg.connect(master); sh.start(); trem.start();
}

export function setHallTone(base) {
  if (!ctx || !drone) return;
  const t = ctx.currentTime;
  drone.oscs[0].frequency.linearRampToValueAtTime(base, t + 2);
  drone.oscs[1].frequency.linearRampToValueAtTime(base * 1.007, t + 2);
  drone.oscs[2].frequency.linearRampToValueAtTime(base * 2.004, t + 2);
}

function env(node, peak, attack, decay) {
  const t = ctx.currentTime;
  node.gain.cancelScheduledValues(t);
  node.gain.setValueAtTime(0.0001, t);
  node.gain.linearRampToValueAtTime(peak, t + attack);
  node.gain.exponentialRampToValueAtTime(0.0001, t + attack + decay);
}

function noiseSrc() {
  const s = ctx.createBufferSource();
  s.buffer = noiseBuf;
  s.loop = true;
  return s;
}

export function clank(intensity = 1) {
  if (!ctx) return;
  const n = noiseSrc();
  const bp = ctx.createBiquadFilter();
  bp.type = 'bandpass'; bp.frequency.value = 1800 + Math.random() * 2200; bp.Q.value = 3;
  const g = ctx.createGain();
  n.connect(bp); bp.connect(g); g.connect(master);
  env(g, 0.16 * intensity, 0.005, 0.14);
  n.start(); n.stop(ctx.currentTime + 0.2);
  const o = ctx.createOscillator(); o.type = 'sine';
  o.frequency.value = 700 + Math.random() * 900;
  const og = ctx.createGain();
  o.connect(og); og.connect(master);
  env(og, 0.05 * intensity, 0.004, 0.3);
  o.start(); o.stop(ctx.currentTime + 0.35);
}

export function hiss(strength = 1) {
  if (!ctx) return;
  const n = noiseSrc();
  const hp = ctx.createBiquadFilter();
  hp.type = 'highpass'; hp.frequency.value = 2600;
  const g = ctx.createGain();
  n.connect(hp); hp.connect(g); g.connect(master);
  env(g, 0.035 * strength, 0.06, 0.5);
  n.start(); n.stop(ctx.currentTime + 0.65);
}

export function chime() {
  if (!ctx) return;
  [523.25, 784, 1046.5].forEach((f, i) => {
    const o = ctx.createOscillator(); o.type = 'sine'; o.frequency.value = f;
    const g = ctx.createGain();
    o.connect(g); g.connect(master);
    const t = ctx.currentTime + i * 0.09;
    g.gain.setValueAtTime(0.0001, t);
    g.gain.linearRampToValueAtTime(0.05, t + 0.02);
    g.gain.exponentialRampToValueAtTime(0.0001, t + 0.9);
    o.start(t); o.stop(t + 1);
  });
}

export function zap() {
  if (!ctx) return;
  const o = ctx.createOscillator(); o.type = 'sawtooth';
  const t = ctx.currentTime;
  o.frequency.setValueAtTime(140, t);
  o.frequency.exponentialRampToValueAtTime(1400, t + 0.14);
  const bp = ctx.createBiquadFilter(); bp.type = 'bandpass'; bp.Q.value = 6;
  bp.frequency.setValueAtTime(600, t);
  bp.frequency.exponentialRampToValueAtTime(3000, t + 0.14);
  const g = ctx.createGain();
  o.connect(bp); bp.connect(g); g.connect(master);
  env(g, 0.09, 0.01, 0.22);
  o.start(t); o.stop(t + 0.3);
}

export function thud() {
  if (!ctx) return;
  const o = ctx.createOscillator(); o.type = 'sine';
  const t = ctx.currentTime;
  o.frequency.setValueAtTime(85, t);
  o.frequency.exponentialRampToValueAtTime(38, t + 0.4);
  const g = ctx.createGain();
  o.connect(g); g.connect(master);
  env(g, 0.22, 0.01, 0.5);
  o.start(t); o.stop(t + 0.6);
  const n = noiseSrc();
  const lp = ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 300;
  const ng = ctx.createGain();
  n.connect(lp); lp.connect(ng); ng.connect(master);
  env(ng, 0.1, 0.01, 0.35);
  n.start(t); n.stop(t + 0.4);
}

export function portalSweep(dur = 1.7) {
  if (!ctx) return;
  const t = ctx.currentTime;
  const o = ctx.createOscillator(); o.type = 'sine';
  o.frequency.setValueAtTime(90, t);
  o.frequency.exponentialRampToValueAtTime(520, t + dur * 0.55);
  o.frequency.exponentialRampToValueAtTime(110, t + dur);
  const g = ctx.createGain();
  g.gain.setValueAtTime(0.0001, t);
  g.gain.linearRampToValueAtTime(0.07, t + dur * 0.4);
  g.gain.linearRampToValueAtTime(0.0001, t + dur);
  o.connect(g); g.connect(master);
  o.start(t); o.stop(t + dur + 0.1);
  const n = noiseSrc();
  const bp = ctx.createBiquadFilter(); bp.type = 'bandpass'; bp.Q.value = 1.4;
  bp.frequency.setValueAtTime(300, t);
  bp.frequency.exponentialRampToValueAtTime(2400, t + dur * 0.55);
  bp.frequency.exponentialRampToValueAtTime(200, t + dur);
  const ng = ctx.createGain();
  ng.gain.setValueAtTime(0.0001, t);
  ng.gain.linearRampToValueAtTime(0.05, t + dur * 0.5);
  ng.gain.linearRampToValueAtTime(0.0001, t + dur);
  n.connect(bp); bp.connect(ng); ng.connect(master);
  n.start(t); n.stop(t + dur + 0.1);
}

export function foldRumble() {
  if (!ctx) return;
  thud();
  const t = ctx.currentTime;
  const o = ctx.createOscillator(); o.type = 'triangle';
  o.frequency.setValueAtTime(42, t);
  o.frequency.linearRampToValueAtTime(30, t + 1.6);
  const g = ctx.createGain();
  g.gain.setValueAtTime(0.0001, t);
  g.gain.linearRampToValueAtTime(0.09, t + 0.3);
  g.gain.linearRampToValueAtTime(0.0001, t + 1.7);
  o.connect(g); g.connect(master);
  o.start(t); o.stop(t + 1.8);
}

export function toggleMute() {
  muted = !muted;
  if (master) master.gain.value = muted ? 0 : 0.5;
  return muted;
}