import './style.css';
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { DREAMS, pickDream, pickChoices } from './dreams.js';
import { AudioEngine } from './audio.js';
import * as S from './shaders.js';

const TAU = Math.PI * 2;
const PLANET_R = 1.6;
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const lerp = (a, b, t) => a + (b - a) * t;
const easeInOut = (p) => (p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2);
const C = (hex) => new THREE.Color(hex);

// discrete look-up tables (swap at the midpoint of a dream transition)
const TERRAIN = { ridged: 0, cracks: 1, waves: 2, mounds: 3, facets: 4, drifts: 5, sheets: 6, terraces: 7 };
const SKYT = { nebula: 0, aurora: 1, milkyway: 2, emberhaze: 3, shafts: 4, mist: 5, prism: 6, clouds: 7, haze: 8 };
const STARSHAPE = { round: 0, flare: 1, diamond: 2, soft: 3 };
const MOTION = { orbit: 0, rise: 1, fall: 2, wander: 3, flock: 4, firefly: 5, float: 6, wisp: 7 };
const SHAPE = { spark: 0, soft: 1, dot: 2, diamond: 3, star: 4, flake: 5, firefly: 6, wisp: 7, seed: 8 };
const TAG_LABEL = { surface: '地表', sky: '天空', creature: '生物', sound: '声音' };

// per-dream fauna behaviour
const FAUNA_CONFIG = {
  jelly:   { count: 10, rMin: 1.45, rMax: 2.30, speed: [0.08, 0.20], incl: 0.55, bob: 0.22, bobSpeed: [0.4, 0.9], spin: 0.05, scale: [0.75, 1.15], face: false },
  shard:   { count: 14, rMin: 1.35, rMax: 2.00, speed: [0.15, 0.35], incl: 0.95, bob: 0.12, bobSpeed: [0.5, 1.0], spin: 0.70, scale: [0.60, 1.00], face: false },
  swift:   { count: 12, rMin: 1.25, rMax: 1.70, speed: [0.30, 0.55], incl: 0.60, bob: 0.15, bobSpeed: [0.6, 1.2], spin: 0.00, scale: [0.70, 1.10], face: true },
  moth:    { count: 12, rMin: 1.30, rMax: 1.90, speed: [0.12, 0.30], incl: 0.85, bob: 0.30, bobSpeed: [0.8, 1.6], spin: 0.16, scale: [0.60, 1.00], face: false },
  flake:   { count: 16, rMin: 1.40, rMax: 2.50, speed: [0.06, 0.16], incl: 1.05, bob: 0.18, bobSpeed: [0.3, 0.7], spin: 0.90, scale: [0.70, 1.30], face: false },
  spindle: { count: 10, rMin: 1.60, rMax: 2.60, speed: [0.10, 0.25], incl: 1.25, bob: 0.25, bobSpeed: [0.4, 0.8], spin: 0.15, scale: [0.80, 1.30], face: false },
  seed:    { count: 14, rMin: 1.35, rMax: 2.20, speed: [0.07, 0.18], incl: 0.70, bob: 0.30, bobSpeed: [0.5, 1.0], spin: 0.30, scale: [0.60, 1.10], face: false },
};

// ---------- renderer / scene ----------
const canvas = document.getElementById('scene');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setClearColor(0x000000, 1);

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(50, 1, 0.1, 400);
camera.position.set(0, 0.2, 7.0);

let lastFrame = performance.now();
let elapsed = 0;

// ---------- sky ----------
const skyUniforms = {
  uTop: { value: C('#020208') },
  uBottom: { value: C('#0a0a1c') },
  uNebA: { value: C('#1a1a3c') },
  uNebB: { value: C('#0a0a24') },
  uTime: { value: 0 },
  uSkyType: { value: 0 },
  uSkyFade: { value: 1 },
};
const sky = new THREE.Mesh(
  new THREE.SphereGeometry(120, 32, 32),
  new THREE.ShaderMaterial({
    uniforms: skyUniforms,
    vertexShader: S.skyVert,
    fragmentShader: S.skyFrag,
    side: THREE.BackSide,
    depthWrite: false,
  })
);
scene.add(sky);

// ---------- stars ----------
const starUniforms = {
  uTime: { value: 0 },
  uColor: { value: C('#ffffff') },
  uDensity: { value: 0.6 },
  uOpacity: { value: 1 },
  uStarShape: { value: 0 },
};
function buildStars() {
  const n = 1400;
  const pos = new Float32Array(n * 3);
  const seed = new Float32Array(n);
  const size = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    const u = Math.random() * 2 - 1;
    const th = Math.random() * TAU;
    const r = 70 + Math.random() * 40;
    const s = Math.sqrt(1 - u * u);
    pos[i * 3] = r * s * Math.cos(th);
    pos[i * 3 + 1] = r * u;
    pos[i * 3 + 2] = r * s * Math.sin(th);
    seed[i] = Math.random();
    size[i] = 0.6 + Math.random() * 1.8;
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.setAttribute('aSeed', new THREE.BufferAttribute(seed, 1));
  g.setAttribute('aSize', new THREE.BufferAttribute(size, 1));
  const m = new THREE.ShaderMaterial({
    uniforms: starUniforms,
    vertexShader: S.starVert,
    fragmentShader: S.starFrag,
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  const pts = new THREE.Points(g, m);
  pts.frustumCulled = false;
  return pts;
}
scene.add(buildStars());

// ---------- planet ----------
const PLANET_DETAIL = Math.min(window.innerWidth, window.innerHeight) < 700 ? 5 : 6;
const planetUniforms = {
  uTime: { value: 0 },
  uAmp: { value: 0.15 },
  uRadius: { value: PLANET_R },
  uNoiseScale: { value: 2.5 },
  uSeed: { value: Math.random() * 100 },
  uTouchDir: { value: new THREE.Vector3(0, 1, 0) },
  uTouchStrength: { value: 0 },
  uTerrain: { value: 0 },
  uDreamFade: { value: 1 },
  uLow: { value: C('#0a0a1a') },
  uMid: { value: C('#2a2a4a') },
  uHigh: { value: C('#e8e8ff') },
  uGlow: { value: C('#aab4ff') },
  uGlowAmt: { value: 1 },
};
const planet = new THREE.Mesh(
  new THREE.IcosahedronGeometry(PLANET_R, PLANET_DETAIL),
  new THREE.ShaderMaterial({
    uniforms: planetUniforms,
    vertexShader: S.planetVert,
    fragmentShader: S.planetFrag,
  })
);
scene.add(planet);

const atmoUniforms = { uColor: { value: C('#8a9aff') }, uIntensity: { value: 0.8 } };
const atmosphere = new THREE.Mesh(
  new THREE.SphereGeometry(PLANET_R * 1.16, 48, 48),
  new THREE.ShaderMaterial({
    uniforms: atmoUniforms,
    vertexShader: S.atmoVert,
    fragmentShader: S.atmoFrag,
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    side: THREE.FrontSide,
  })
);
scene.add(atmosphere);

// low-poly invisible sphere used for fast cursor picking
const pickSphere = new THREE.Mesh(
  new THREE.SphereGeometry(PLANET_R, 12, 12),
  new THREE.MeshBasicMaterial()
);
pickSphere.visible = false;
scene.add(pickSphere);

// ---------- creatures ----------
const creatureUniforms = {
  uTime: { value: 0 },
  uMotion: { value: 0 },
  uPlanetR: { value: PLANET_R },
  uSpread: { value: 2.2 },
  uSize: { value: 9 },
  uExcite: { value: 0 },
  uSpin: { value: 0 },
  uColorA: { value: C('#ffffff') },
  uColorB: { value: C('#aab4ff') },
  uOpacity: { value: 1 },
  uShape: { value: 2 },
};
const creatureMat = new THREE.ShaderMaterial({
  uniforms: creatureUniforms,
  vertexShader: S.creatureVert,
  fragmentShader: S.creatureFrag,
  transparent: true,
  depthWrite: false,
  blending: THREE.AdditiveBlending,
});
const creaturePoints = new THREE.Points(new THREE.BufferGeometry(), creatureMat);
creaturePoints.frustumCulled = false;
scene.add(creaturePoints);

function creatureGeometry(theme) {
  const n = theme.creature.count;
  const pos = new Float32Array(n * 3);
  const seed = new Float32Array(n);
  const radius = new Float32Array(n);
  const speed = new Float32Array(n);
  const phase = new Float32Array(n);
  const incl = new Float32Array(n);
  const size = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    seed[i] = Math.random();
    radius[i] = PLANET_R * (1.05 + Math.random() * 1.1);
    speed[i] = 0.2 + Math.random() * 0.6;
    phase[i] = Math.random() * TAU;
    incl[i] = (Math.random() - 0.5) * 1.3;
    size[i] = 0.5 + Math.random();
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.setAttribute('aSeed', new THREE.BufferAttribute(seed, 1));
  g.setAttribute('aRadius', new THREE.BufferAttribute(radius, 1));
  g.setAttribute('aSpeed', new THREE.BufferAttribute(speed, 1));
  g.setAttribute('aPhase', new THREE.BufferAttribute(phase, 1));
  g.setAttribute('aIncl', new THREE.BufferAttribute(incl, 1));
  g.setAttribute('aSize', new THREE.BufferAttribute(size, 1));
  return g;
}

// ---------- fauna (instanced, one distinct creature per dream) ----------
let faunaMesh = null;
let faunaMat = null;
let faunaData = [];
let faunaCfg = FAUNA_CONFIG.jelly;
const faunaDummy = new THREE.Object3D();

function buildFaunaGeo(type) {
  const parts = [];
  let flap = 0;
  let pulse = 0;
  if (type === 'jelly') {
    // bell + five trailing tentacles
    parts.push(new THREE.SphereGeometry(0.20, 14, 10, 0, TAU, 0, Math.PI * 0.62));
    for (let i = 0; i < 5; i++) {
      const a = (i / 5) * TAU;
      const tn = new THREE.CylinderGeometry(0.010, 0.003, 0.30, 5, 1, true);
      tn.translate(Math.cos(a) * 0.10, -0.17, Math.sin(a) * 0.10);
      parts.push(tn);
    }
    pulse = 0.5;
  } else if (type === 'shard') {
    // cluster of three elongated crystal points
    const main = new THREE.OctahedronGeometry(0.13);
    main.scale(1, 2.4, 1);
    parts.push(main);
    const s2 = new THREE.OctahedronGeometry(0.07);
    s2.scale(1, 1.9, 1);
    s2.rotateZ(0.5);
    s2.translate(0.10, -0.04, 0.03);
    parts.push(s2);
    const s3 = new THREE.OctahedronGeometry(0.05);
    s3.scale(1, 2.1, 1);
    s3.rotateX(-0.6);
    s3.translate(-0.08, 0.03, -0.04);
    parts.push(s3);
  } else if (type === 'swift') {
    // swept V wings + body: a bird silhouette
    const wingL = new THREE.PlaneGeometry(0.30, 0.10);
    wingL.rotateX(-Math.PI / 2);
    wingL.rotateY(0.35);
    wingL.translate(-0.17, 0, 0.02);
    parts.push(wingL);
    const wingR = new THREE.PlaneGeometry(0.30, 0.10);
    wingR.rotateX(-Math.PI / 2);
    wingR.rotateY(-0.35);
    wingR.translate(0.17, 0, 0.02);
    parts.push(wingR);
    const body = new THREE.ConeGeometry(0.035, 0.24, 6);
    body.rotateX(Math.PI / 2);
    parts.push(body);
    flap = 0.55;
  } else if (type === 'moth') {
    // broad fluttering wings + short body
    const wl = new THREE.PlaneGeometry(0.17, 0.24);
    wl.rotateX(-Math.PI / 2);
    wl.rotateY(0.5);
    wl.rotateZ(-0.45);   // dihedral so wings never read as a thin edge
    wl.translate(-0.11, 0, 0);
    parts.push(wl);
    const wr = new THREE.PlaneGeometry(0.17, 0.24);
    wr.rotateX(-Math.PI / 2);
    wr.rotateY(-0.5);
    wr.rotateZ(0.45);
    wr.translate(0.11, 0, 0);
    parts.push(wr);
    const body = new THREE.CylinderGeometry(0.022, 0.012, 0.16, 6);
    body.rotateX(Math.PI / 2);
    parts.push(body);
    flap = 0.85;
  } else if (type === 'flake') {
    // curled ash petal
    const g = new THREE.PlaneGeometry(0.17, 0.17, 3, 3);
    const pos = g.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i);
      const y = pos.getY(i);
      pos.setZ(i, -0.9 * (x * x + y * y));
    }
    g.computeVertexNormals();
    parts.push(g);
  } else if (type === 'spindle') {
    // glowing spindle of light
    const g = new THREE.SphereGeometry(0.055, 10, 8);
    g.scale(1, 3.4, 1);
    parts.push(g);
    const tip = new THREE.OctahedronGeometry(0.03);
    tip.scale(1, 2.2, 1);
    tip.translate(0, 0.24, 0);
    parts.push(tip);
  } else if (type === 'seed') {
    // dandelion seed: core + radiating filaments
    parts.push(new THREE.SphereGeometry(0.045, 10, 8));
    const dirs = [
      [1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -0.6, 0.8], [0, -0.6, -0.8], [0.6, 0.5, 0.6],
    ];
    const up = new THREE.Vector3(0, 1, 0);
    for (const [dx, dy, dz] of dirs) {
      const sp = new THREE.ConeGeometry(0.006, 0.16, 4);
      const dir = new THREE.Vector3(dx, dy, dz).normalize();
      const q = new THREE.Quaternion().setFromUnitVectors(up, dir);
      sp.applyMatrix4(new THREE.Matrix4().makeRotationFromQuaternion(q));
      sp.translate(dx * 0.09, dy * 0.09, dz * 0.09);
      parts.push(sp);
    }
  }
  // polyhedron geometries are non-indexed while sphere/cylinder/plane are
  // indexed — mergeGeometries needs a uniform set, so drop indices first
  const flat = parts.map((g) => (g.index ? g.toNonIndexed() : g));
  const merged = mergeGeometries(flat);
  return { geo: merged || new THREE.BufferGeometry(), flap, pulse };
}

function rebuildFauna(theme) {
  if (faunaMesh) {
    scene.remove(faunaMesh);
    faunaMesh.geometry.dispose();
    faunaMat.dispose();
    faunaMesh = null;
    faunaMat = null;
  }
  faunaData = [];
  if (!theme.fauna) return;
  const type = theme.fauna;
  const cfg = FAUNA_CONFIG[type];
  faunaCfg = cfg;
  const { geo, flap, pulse } = buildFaunaGeo(type);

  faunaMat = new THREE.ShaderMaterial({
    uniforms: {
      uTime: { value: 0 },
      uFlap: { value: flap },
      uPulse: { value: pulse },
      uColorA: { value: C(theme.creature.colorA) },
      uColorB: { value: C(theme.creature.colorB) },
      uOpacity: { value: 0.9 },
      uGlow: { value: 1.0 },
    },
    vertexShader: S.faunaVert,
    fragmentShader: S.faunaFrag,
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    side: THREE.DoubleSide,
  });

  faunaMesh = new THREE.InstancedMesh(geo, faunaMat, cfg.count);
  faunaMesh.frustumCulled = false;
  const phase = new Float32Array(cfg.count);
  const amp = new Float32Array(cfg.count);
  for (let i = 0; i < cfg.count; i++) {
    phase[i] = Math.random() * TAU;
    amp[i] = 0.6 + Math.random() * 0.8;
    faunaData.push({
      radius: PLANET_R * lerp(cfg.rMin, cfg.rMax, Math.random()),
      phase: Math.random() * TAU,
      speed: lerp(cfg.speed[0], cfg.speed[1], Math.random()) * (Math.random() < 0.5 ? 1 : -1),
      incl: (Math.random() - 0.5) * cfg.incl * 2,
      yOff: (Math.random() - 0.5) * 0.9,
      bobAmp: cfg.bob * (0.6 + Math.random() * 0.8),
      bobSpeed: lerp(cfg.bobSpeed[0], cfg.bobSpeed[1], Math.random()),
      tumble: cfg.spin * (0.6 + Math.random() * 0.8),
      spinSeed: Math.random() * TAU,
      scale: lerp(cfg.scale[0], cfg.scale[1], Math.random()),
    });
  }
  geo.setAttribute('aPhase', new THREE.InstancedBufferAttribute(phase, 1));
  geo.setAttribute('aAmp', new THREE.InstancedBufferAttribute(amp, 1));
  scene.add(faunaMesh);
}

function updateFauna(t) {
  if (!faunaMesh) return;
  const face = faunaCfg.face;
  for (let i = 0; i < faunaData.length; i++) {
    const d = faunaData[i];
    const ang = d.phase + t * d.speed;
    const x = Math.cos(ang) * d.radius;
    const z = Math.sin(ang) * d.radius;
    const y = d.yOff + Math.sin(t * d.bobSpeed + d.phase) * d.bobAmp;
    const ci = Math.cos(d.incl), si = Math.sin(d.incl);
    faunaDummy.position.set(x, y * ci - z * si, y * si + z * ci);
    if (face) {
      // birds point along their direction of travel, banking gently
      faunaDummy.rotation.set(Math.sin(t * 0.6 + d.spinSeed) * 0.12, -ang, Math.sin(t * 0.5 + d.spinSeed) * 0.18);
    } else {
      faunaDummy.rotation.set(
        d.spinSeed + t * d.tumble,
        d.spinSeed * 0.7 + t * d.tumble * 0.8,
        Math.cos(t * 0.7 + d.spinSeed) * 0.4
      );
    }
    faunaDummy.scale.setScalar(d.scale);
    faunaDummy.updateMatrix();
    faunaMesh.setMatrixAt(i, faunaDummy.matrix);
  }
  faunaMesh.instanceMatrix.needsUpdate = true;
}

// ---------- dream state ----------
const audio = new AudioEngine();
window.__dream = { audio }; // debug/test handle
let activeTheme = DREAMS[4]; // stardust as the opening dream
let transition = null;
let sleep = 0;
let energy = 0;
let dreamCount = 0;

function snapState() {
  return {
    low: planetUniforms.uLow.value.clone(),
    mid: planetUniforms.uMid.value.clone(),
    high: planetUniforms.uHigh.value.clone(),
    glow: planetUniforms.uGlow.value.clone(),
    top: skyUniforms.uTop.value.clone(),
    bottom: skyUniforms.uBottom.value.clone(),
    nebA: skyUniforms.uNebA.value.clone(),
    nebB: skyUniforms.uNebB.value.clone(),
    star: starUniforms.uColor.value.clone(),
    atmo: atmoUniforms.uColor.value.clone(),
    colorA: creatureUniforms.uColorA.value.clone(),
    colorB: creatureUniforms.uColorB.value.clone(),
    amp: planetUniforms.uAmp.value,
    noiseScale: planetUniforms.uNoiseScale.value,
    seed: planetUniforms.uSeed.value,
    glowAmt: planetUniforms.uGlowAmt.value,
    density: starUniforms.uDensity.value,
    size: creatureUniforms.uSize.value,
    spread: creatureUniforms.uSpread.value,
  };
}
function snapTheme(theme) {
  return {
    colors: {
      low: C(theme.surface.low), mid: C(theme.surface.mid), high: C(theme.surface.high), glow: C(theme.surface.glow),
      top: C(theme.sky.top), bottom: C(theme.sky.bottom), nebA: C(theme.sky.nebA), nebB: C(theme.sky.nebB),
      star: C(theme.sky.star), atmo: C(theme.atmo),
      colorA: C(theme.creature.colorA), colorB: C(theme.creature.colorB),
    },
    nums: {
      amp: theme.surface.amp, noiseScale: theme.surface.noiseScale, glowAmt: theme.surface.glowAmt,
      density: theme.sky.density, size: theme.creature.size, spread: theme.creature.spread,
      seed: Math.random() * 100,
    },
  };
}

function applyDiscrete(theme) {
  creatureUniforms.uMotion.value = MOTION[theme.creature.motion];
  creatureUniforms.uShape.value = SHAPE[theme.creature.shape];
  creatureUniforms.uSpin.value = theme.creature.spin || 0;
  planetUniforms.uTerrain.value = TERRAIN[theme.terrain];
  skyUniforms.uSkyType.value = SKYT[theme.sky.type];
  starUniforms.uStarShape.value = STARSHAPE[theme.sky.starShape] ?? 0;
  const old = creaturePoints.geometry;
  creaturePoints.geometry = creatureGeometry(theme);
  if (old) old.dispose();
  rebuildFauna(theme);
  audio.setTheme(theme);
  audio.swell();
}

function setTheme(theme, immediate = false) {
  const from = snapState();
  const to = snapTheme(theme);
  activeTheme = theme;
  updateHUD(theme);
  refreshChoices(theme.id);
  if (immediate) {
    planetUniforms.uLow.value.copy(to.colors.low);
    planetUniforms.uMid.value.copy(to.colors.mid);
    planetUniforms.uHigh.value.copy(to.colors.high);
    planetUniforms.uGlow.value.copy(to.colors.glow);
    skyUniforms.uTop.value.copy(to.colors.top);
    skyUniforms.uBottom.value.copy(to.colors.bottom);
    skyUniforms.uNebA.value.copy(to.colors.nebA);
    skyUniforms.uNebB.value.copy(to.colors.nebB);
    starUniforms.uColor.value.copy(to.colors.star);
    atmoUniforms.uColor.value.copy(to.colors.atmo);
    creatureUniforms.uColorA.value.copy(to.colors.colorA);
    creatureUniforms.uColorB.value.copy(to.colors.colorB);
    planetUniforms.uAmp.value = to.nums.amp;
    planetUniforms.uNoiseScale.value = to.nums.noiseScale;
    planetUniforms.uGlowAmt.value = to.nums.glowAmt;
    planetUniforms.uSeed.value = to.nums.seed;
    starUniforms.uDensity.value = to.nums.density;
    creatureUniforms.uSize.value = to.nums.size;
    creatureUniforms.uSpread.value = to.nums.spread;
    planetUniforms.uDreamFade.value = 1;
    skyUniforms.uSkyFade.value = 1;
    applyDiscrete(theme);
    transition = null;
    return;
  }
  transition = { from, to, t: 0, dur: 2.4, swapped: false, theme };
}

function updateTransition(dt) {
  if (!transition) return;
  transition.t += dt;
  const p = clamp(transition.t / transition.dur, 0, 1);
  const e = easeInOut(p);
  const { from, to } = transition;
  planetUniforms.uLow.value.lerpColors(from.low, to.colors.low, e);
  planetUniforms.uMid.value.lerpColors(from.mid, to.colors.mid, e);
  planetUniforms.uHigh.value.lerpColors(from.high, to.colors.high, e);
  planetUniforms.uGlow.value.lerpColors(from.glow, to.colors.glow, e);
  skyUniforms.uTop.value.lerpColors(from.top, to.colors.top, e);
  skyUniforms.uBottom.value.lerpColors(from.bottom, to.colors.bottom, e);
  skyUniforms.uNebA.value.lerpColors(from.nebA, to.colors.nebA, e);
  skyUniforms.uNebB.value.lerpColors(from.nebB, to.colors.nebB, e);
  starUniforms.uColor.value.lerpColors(from.star, to.colors.star, e);
  atmoUniforms.uColor.value.lerpColors(from.atmo, to.colors.atmo, e);
  creatureUniforms.uColorA.value.lerpColors(from.colorA, to.colors.colorA, e);
  creatureUniforms.uColorB.value.lerpColors(from.colorB, to.colors.colorB, e);
  planetUniforms.uAmp.value = lerp(from.amp, to.nums.amp, e);
  planetUniforms.uNoiseScale.value = lerp(from.noiseScale, to.nums.noiseScale, e);
  planetUniforms.uGlowAmt.value = lerp(from.glowAmt, to.nums.glowAmt, e);
  planetUniforms.uSeed.value = lerp(from.seed, to.nums.seed, e);
  starUniforms.uDensity.value = lerp(from.density, to.nums.density, e);
  creatureUniforms.uSize.value = lerp(from.size, to.nums.size, e);
  creatureUniforms.uSpread.value = lerp(from.spread, to.nums.spread, e);
  // the whole world dims at the midpoint so the discrete swap reads as a blink
  const dip = Math.sin(p * Math.PI);
  planetUniforms.uDreamFade.value = 1 - 0.78 * dip;
  skyUniforms.uSkyFade.value = 1 - 0.65 * dip;
  const fade = 1 - 0.9 * dip;
  creatureUniforms.uOpacity.value = fade;
  if (faunaMat) faunaMat.uniforms.uOpacity.value = 0.9 * fade;
  if (!transition.swapped && p > 0.5) {
    transition.swapped = true;
    applyDiscrete(transition.theme);
  }
  if (p >= 1) {
    planetUniforms.uDreamFade.value = 1;
    skyUniforms.uSkyFade.value = 1;
    creatureUniforms.uOpacity.value = 1;
    if (faunaMat) faunaMat.uniforms.uOpacity.value = 0.9;
    transition = null;
    dreamCount++;
    updateCount();
  }
}

function autoDream() {
  sleep = 0; // a dream always resets the drowsiness meter
  const next = pickDream(activeTheme.id);
  setTheme(next);
  flashHint('你停留得太久，它睡着了……');
}

// ---------- interaction ----------
const mouse = new THREE.Vector2(0, 0);
const prevMouse = new THREE.Vector2(0, 0);
let lastMoveTime = 0;
let touchTarget = 0;
const raycaster = new THREE.Raycaster();
let started = false;
let testMode = false; // ?auto=1 : hide the intro instantly (headless screenshots)

function updateTouch() {
  raycaster.setFromCamera(mouse, camera);
  const hit = raycaster.intersectObject(pickSphere, false);
  if (hit.length) {
    const local = planet.worldToLocal(hit[0].point.clone()).normalize();
    planetUniforms.uTouchDir.value.copy(local);
    touchTarget = 1;
  } else {
    touchTarget = 0;
  }
}

canvas.addEventListener('pointermove', (e) => {
  const rect = canvas.getBoundingClientRect();
  mouse.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
  mouse.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
  const now = performance.now() / 1000;
  const dx = mouse.x - prevMouse.x;
  const dy = mouse.y - prevMouse.y;
  const speed = Math.sqrt(dx * dx + dy * dy);
  energy = clamp(energy + speed * 5, 0, 1);
  lastMoveTime = now;
  prevMouse.copy(mouse);
  updateTouch();
});

canvas.addEventListener('pointerdown', (e) => {
  if (!started) { startExperience(); return; }
  // a touch on the planet stirs it
  updateTouch();
  if (touchTarget > 0) {
    planetUniforms.uTouchStrength.value = 1.4;
    energy = clamp(energy + 0.35, 0, 1);
    audio.note((activeTheme.audio.root || 55) * 4, 1.2, 0.08);
  }
});

window.addEventListener('keydown', (e) => {
  if (!started) { startExperience(); return; }
  if (e.code === 'Space') { e.preventDefault(); autoDream(); }
  if (e.key === 'm' || e.key === 'M') toggleSound();
});

function startExperience() {
  if (started) return;
  started = true;
  audio.init();
  audio.resume();
  audio.setTheme(activeTheme);
  audio.swell();
  const intro = document.getElementById('intro');
  if (intro) {
    if (testMode) {
      intro.style.transition = 'none';
      intro.style.opacity = '0';
      intro.style.pointerEvents = 'none';
    }
    intro.classList.add('hidden');
  }
  flashHint('移动鼠标扰动它，或静静陪它一会儿——它会做梦。');
}

// ---------- HUD ----------
const dreamNameEl = document.getElementById('dreamName');
const dreamLineEl = document.getElementById('dreamLine');
const tagsEl = document.getElementById('dreamTags');
const choicesEl = document.getElementById('choices');
const sleepEl = document.getElementById('sleepFill');
const countEl = document.getElementById('dreamCount');
const hintEl = document.getElementById('hint');
const soundBtn = document.getElementById('soundBtn');
let hintTimer = null;

function updateHUD(theme) {
  dreamNameEl.textContent = theme.name;
  dreamLineEl.textContent = theme.line;
  document.documentElement.style.setProperty('--accent', theme.ui);
  if (tagsEl && theme.tags) {
    tagsEl.innerHTML = Object.keys(TAG_LABEL)
      .map((k) => `<span><i>${TAG_LABEL[k]}</i>${theme.tags[k]}</span>`)
      .join('');
  }
}
function updateCount() {
  countEl.textContent = dreamCount > 0 ? `已做梦 ${dreamCount} 次` : '';
}
function refreshChoices(excludeId) {
  const opts = pickChoices(excludeId, 3);
  choicesEl.innerHTML = '';
  opts.forEach((o) => {
    const b = document.createElement('button');
    b.className = 'choice';
    b.innerHTML = `<span class="dot" style="background:${o.ui}"></span>${o.name}`;
    b.addEventListener('click', () => {
      if (!started) startExperience();
      setTheme(o);
      flashHint(`你选择了「${o.name}」`);
    });
    choicesEl.appendChild(b);
  });
}
function flashHint(text) {
  hintEl.textContent = text;
  hintEl.classList.add('show');
  clearTimeout(hintTimer);
  hintTimer = setTimeout(() => hintEl.classList.remove('show'), 2600);
}
function toggleSound() {
  const muted = audio.toggleMute();
  soundBtn.textContent = muted ? '🔇' : '🔊';
  soundBtn.classList.toggle('off', muted);
}
soundBtn.addEventListener('click', toggleSound);
document.getElementById('enter').addEventListener('click', startExperience);
document.getElementById('intro').addEventListener('pointerdown', startExperience);

// ---------- resize ----------
function resize() {
  const w = window.innerWidth, h = window.innerHeight;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}
window.addEventListener('resize', resize);
resize();

// ---------- init ----------
const qs = new URLSearchParams(location.search);
const paramDream = qs.get('dream');
const paramAuto = qs.has('auto');
testMode = paramAuto;
const initial = (paramDream && DREAMS.find((d) => d.id === paramDream)) || DREAMS[4];
activeTheme = initial;

setTheme(activeTheme, true);
refreshChoices(activeTheme.id);
if (paramAuto) setTimeout(startExperience, 250);

// ---------- loop ----------
function animate() {
  requestAnimationFrame(animate);
  const nowMs = performance.now();
  const dt = Math.min((nowMs - lastFrame) / 1000, 0.05);
  lastFrame = nowMs;
  elapsed += dt;
  const now = nowMs / 1000;

  // energy decay
  energy = Math.max(0, energy - dt * 0.45);

  // dwell -> sleep -> dream (sleep cools down during a transition, so dreams
  // never chain back-to-back)
  const still = now - lastMoveTime;
  if (still > 1.0 && started && !transition) {
    sleep += dt * 0.30 * clamp((still - 1.0) / 3, 0.25, 1);
  } else {
    sleep -= dt * 0.6;
  }
  sleep = clamp(sleep, 0, 1);
  if (sleep >= 1 && !transition) { sleep = 0; autoDream(); }
  if (sleepEl) sleepEl.style.width = (sleep * 100).toFixed(1) + '%';

  // uniforms time
  planetUniforms.uTime.value = elapsed;
  skyUniforms.uTime.value = elapsed;
  starUniforms.uTime.value = elapsed;
  creatureUniforms.uTime.value = elapsed;
  creatureUniforms.uExcite.value = energy;
  if (faunaMat) faunaMat.uniforms.uTime.value = elapsed;

  // touch strength eases toward target (+ agitation)
  const tsTarget = clamp(touchTarget * (0.6 + energy * 0.8), 0, 1.4);
  planetUniforms.uTouchStrength.value = lerp(planetUniforms.uTouchStrength.value, tsTarget, dt * 4);

  // gentle planet motion + parallax
  planet.rotation.y += dt * 0.06;
  planet.rotation.x = lerp(planet.rotation.x, mouse.y * 0.18, dt * 2);
  planet.position.y = Math.sin(elapsed * 0.5) * 0.06;
  atmosphere.position.copy(planet.position);
  atmosphere.rotation.copy(planet.rotation);

  camera.position.x = lerp(camera.position.x, mouse.x * 0.7, dt * 2);
  camera.position.y = lerp(camera.position.y, 0.2 + mouse.y * 0.5, dt * 2);
  camera.lookAt(0, 0, 0);

  updateTransition(dt);
  updateFauna(elapsed);
  audio.update(energy);

  renderer.render(scene, camera);
}
animate();