import './style.css'
import * as THREE from 'three'

const TAU = Math.PI * 2
const rand = (a, b) => a + Math.random() * (b - a)
const clamp = (v, a, b) => Math.min(b, Math.max(a, v))
const lerp = (a, b, t) => a + (b - a) * t
const ease = t => t * t * (3 - 2 * t)

/* ---------------- dream definitions ---------------- */
const C = hex => new THREE.Color(hex)
const AWAKE = {
  id: 'awake', name: '沉睡', full: '沉睡的星球', style: 5,
  base: [0.06, 0.08, 0.12], acc: [0.16, 0.22, 0.32], glow: [0.30, 0.47, 0.72],
  atmo: C('#31517f'), atmoI: 0.5, star: C('#cdd9f2'), starTw: 0.6, nebula: C('#24304a'),
  creature: 'mote', creatureColor: 0x9db8e8, detail: 'rock',
  nCreatures: 4, nDetails: 3, chip: '#7d97c4', sound: 'awake',
}
const DREAMS = [
  {
    id: 'coral', name: '珊瑚海', full: '珊瑚海之梦', style: 0,
    base: [0.04, 0.20, 0.31], acc: [1.0, 0.37, 0.53], glow: [1.0, 0.70, 0.78],
    atmo: C('#ff9db8'), atmoI: 0.95, star: C('#ffe3ec'), starTw: 1.2, nebula: C('#ff6f9e'),
    creature: 'jelly', creatureColor: 0xff9db8, detail: 'coral',
    nCreatures: 12, nDetails: 9, chip: '#ff7a9c', sound: 'coral',
  },
  {
    id: 'frost', name: '霜晶雪', full: '霜晶雪之梦', style: 1,
    base: [0.84, 0.90, 0.96], acc: [0.49, 0.83, 1.0], glow: [0.81, 0.93, 1.0],
    atmo: C('#9fd8ff'), atmoI: 0.85, star: C('#eaf6ff'), starTw: 1.0, nebula: C('#5f8fc8'),
    creature: 'dart', creatureColor: 0xd8f4ff, detail: 'frost',
    nCreatures: 10, nDetails: 12, chip: '#8fd8ff', sound: 'frost',
  },
  {
    id: 'molten', name: '熔金岩', full: '熔金岩之梦', style: 2,
    base: [0.11, 0.05, 0.07], acc: [1.0, 0.48, 0.10], glow: [1.0, 0.62, 0.24],
    atmo: C('#ff6a2a'), atmoI: 1.1, star: C('#ffd9b0'), starTw: 0.8, nebula: C('#b8441c'),
    creature: 'ember', creatureColor: 0xffb066, detail: 'molten',
    nCreatures: 16, nDetails: 7, chip: '#ff8c3a', sound: 'molten',
  },
  {
    id: 'bio', name: '幽荧林', full: '幽荧林之梦', style: 3,
    base: [0.09, 0.06, 0.16], acc: [0.56, 0.49, 1.0], glow: [0.49, 1.0, 0.77],
    atmo: C('#8f6fe0'), atmoI: 0.9, star: C('#e0d4ff'), starTw: 1.6, nebula: C('#6a4fc0'),
    creature: 'firefly', creatureColor: 0xa0ffd0, detail: 'bio',
    nCreatures: 14, nDetails: 12, chip: '#86ffc0', sound: 'bio',
  },
  {
    id: 'stardust', name: '星尘环', full: '星尘环之梦', style: 4,
    base: [0.23, 0.26, 0.32], acc: [0.75, 0.91, 1.0], glow: [1.0, 1.0, 1.0],
    atmo: C('#a8c8ff'), atmoI: 0.95, star: C('#ffffff'), starTw: 2.2, nebula: C('#8fa8d8'),
    creature: 'comet', creatureColor: 0xeef6ff, detail: 'stardust',
    nCreatures: 8, nDetails: 9, chip: '#cfe0ff', sound: 'stardust',
  },
]
const DEPTH_NAMES = ['初梦', '入梦', '深梦']

/* ---------------- GLSL ---------------- */
const NOISE_GLSL = `
float hash(vec3 p){ p=fract(p*0.3183099+vec3(0.1,0.2,0.3)); p*=17.0; return fract(p.x*p.y*p.z*(p.x+p.y+p.z)); }
float noise(vec3 x){ vec3 i=floor(x); vec3 f=fract(x); f=f*f*(3.0-2.0*f);
  return mix(mix(mix(hash(i),hash(i+vec3(1,0,0)),f.x),mix(hash(i+vec3(0,1,0)),hash(i+vec3(1,1,0)),f.x),f.y),
             mix(mix(hash(i+vec3(0,0,1)),hash(i+vec3(1,0,1)),f.x),mix(hash(i+vec3(0,1,1)),hash(i+vec3(1,1,1)),f.x),f.y),f.z); }
float fbm(vec3 p){ float v=0.0; float a=0.5; for(int i=0;i<5;i++){ v+=a*noise(p); p*=2.03; a*=0.5; } return v; }
`
const SURFACE_GLSL = `
vec3 surfaceCol(float style, vec3 p, vec3 n, vec3 base, vec3 acc, vec3 glow, float time){
  vec3 c;
  if(style < 0.5){ // coral sea
    float d = fbm(p*2.0 + vec3(0.0, time*0.05, 0.0));
    float band = sin(d*6.0 + p.y*3.0 + time*0.3)*0.5+0.5;
    c = mix(base, acc, smoothstep(0.35,0.75,band));
    float foam = smoothstep(0.60,0.80,d);
    c += glow * foam * (0.45+0.35*sin(time*2.0+p.x*8.0));
    c = mix(c, acc*0.55, smoothstep(0.0,-0.55,n.y));
  } else if(style < 1.5){ // frost crystal
    float f = fbm(p*3.0);
    float facet = abs(fract(f*4.0)-0.5)*2.0;
    c = mix(base, acc, smoothstep(0.40,0.92,facet)*0.8);
    float ice = smoothstep(0.72,0.95,fbm(p*1.5+5.0));
    c = mix(c, vec3(0.86,0.95,1.0), ice*0.85);
    c += glow * pow(max(0.0, 1.0-abs(f*8.0-0.5)*2.0), 3.0) * 0.8;
  } else if(style < 2.5){ // molten rock
    float r = fbm(p*2.5);
    float crack = 1.0 - smoothstep(0.0,0.10,abs(r-0.5));
    float heat = fbm(p*1.2 + vec3(time*0.08));
    c = mix(base, base*1.6, heat);
    c += glow * crack * (0.7+0.3*sin(time*3.0+p.y*10.0));
    c += acc * smoothstep(0.68,0.9,heat) * 0.35;
  } else if(style < 3.5){ // bioluminescent
    float sp = fbm(p*3.5 + vec3(0.0,time*0.08,0.0));
    float spot = smoothstep(0.66,0.85,sp);
    c = base;
    c += glow * spot * (0.55+0.45*sin(time*1.5+p.x*12.0+p.z*7.0));
    float vein = 1.0-smoothstep(0.0,0.05,abs(fbm(p*2.0)-0.5));
    c += acc * vein * 0.22;
  } else if(style < 4.5){ // stardust iridescent
    float sh = fbm(p*4.0 + vec3(time*0.2));
    float irid = 0.5+0.5*sin((n.x*2.0+n.y*3.0+n.z*4.0)+sh*6.283+time*0.5);
    c = mix(base, acc, irid*0.7);
    c *= 0.8+0.45*sh;
    c += glow * smoothstep(0.8,1.0,sh) * 0.55;
  } else { // dormant
    float g = fbm(p*2.2);
    c = mix(base, acc, g*0.55);
    c *= 0.9+0.25*g;
    c += glow * smoothstep(0.85,0.95,fbm(p*5.0)) * 0.12;
  }
  return c;
}
`
const PLANET_VERT = `
varying vec3 vPos; varying vec3 vN; varying vec3 vW;
void main(){
  vPos = position;
  vN = normalize(mat3(modelMatrix) * normal);
  vec4 wp = modelMatrix * vec4(position, 1.0);
  vW = wp.xyz;
  gl_Position = projectionMatrix * viewMatrix * wp;
}
`
const PLANET_FRAG = `
uniform float uTime; uniform float uBlend;
uniform float uStyleA; uniform float uStyleB;
uniform vec3 uBaseA; uniform vec3 uAccA; uniform vec3 uGlowA;
uniform vec3 uBaseB; uniform vec3 uAccB; uniform vec3 uGlowB;
varying vec3 vPos; varying vec3 vN; varying vec3 vW;
${NOISE_GLSL}
${SURFACE_GLSL}
void main(){
  vec3 n = normalize(vN);
  vec3 v = normalize(cameraPosition - vW);
  float lam = max(dot(n, normalize(vec3(0.55, 0.75, 0.45))), 0.0);
  float rim = pow(1.0 - max(dot(n, v), 0.0), 2.2);
  vec3 a = surfaceCol(uStyleA, vPos, n, vec3(uBaseA), vec3(uAccA), uGlowA, uTime);
  vec3 b = surfaceCol(uStyleB, vPos, n, vec3(uBaseB), vec3(uAccB), uGlowB, uTime);
  vec3 surf = mix(a, b, uBlend);
  vec3 glow = mix(uGlowA, uGlowB, uBlend);
  vec3 col = surf * (0.18 + 0.95*lam) + glow * rim * 1.15;
  gl_FragColor = vec4(col, 1.0);
}
`
const ATMO_VERT = `
varying vec3 vN; varying vec3 vW;
void main(){
  vN = normalize(mat3(modelMatrix) * normal);
  vec4 wp = modelMatrix * vec4(position, 1.0);
  vW = wp.xyz;
  gl_Position = projectionMatrix * viewMatrix * wp;
}
`
const ATMO_FRAG = `
uniform vec3 uColor; uniform float uIntensity;
varying vec3 vN; varying vec3 vW;
void main(){
  vec3 v = normalize(cameraPosition - vW);
  float f = pow(1.0 - abs(dot(normalize(vN), v)), 3.0);
  gl_FragColor = vec4(uColor * f * uIntensity, f);
}
`
const STAR_VERT = `
attribute float aSize; attribute float aPhase;
uniform float uTime; uniform float uTwinkle; uniform float uDpr;
varying float vA;
void main(){
  vec4 mv = modelViewMatrix * vec4(position, 1.0);
  gl_PointSize = aSize * uDpr * (300.0 / -mv.z);
  vA = 0.55 + 0.45*sin(uTime*(0.4+aPhase*1.8)*uTwinkle + aPhase*40.0);
  gl_Position = projectionMatrix * mv;
}
`
const STAR_FRAG = `
uniform vec3 uTint;
varying float vA;
void main(){
  float d = length(gl_PointCoord - 0.5);
  float a = smoothstep(0.5, 0.05, d) * vA;
  gl_FragColor = vec4(uTint, a);
}
`
const PART_VERT = `
attribute vec3 aStart; attribute vec3 aEnd; attribute vec3 aOff;
attribute float aT; attribute float aSize;
uniform float uDpr;
varying float vA;
void main(){
  float k = smoothstep(0.0, 1.0, aT);
  vec3 p = mix(aStart, aEnd, k) + aOff * sin(k * 3.14159);
  vec4 mv = modelViewMatrix * vec4(p, 1.0);
  float fade = sin(k * 3.14159);
  gl_PointSize = aSize * uDpr * (200.0 / -mv.z) * (0.35 + 0.65*fade);
  vA = fade;
  gl_Position = projectionMatrix * mv;
}
`
const PART_FRAG = `
uniform vec3 uColor;
varying float vA;
void main(){
  float d = length(gl_PointCoord - 0.5);
  gl_FragColor = vec4(uColor, smoothstep(0.5, 0.05, d) * vA * 0.9);
}
`

/* ---------------- scene setup ---------------- */
const app = document.getElementById('app')
const renderer = new THREE.WebGLRenderer({ antialias: true })
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
renderer.setSize(window.innerWidth, window.innerHeight)
app.appendChild(renderer.domElement)

const scene = new THREE.Scene()
scene.background = new THREE.Color('#04050a')
const camera = new THREE.PerspectiveCamera(50, window.innerWidth / window.innerHeight, 0.1, 300)
camera.position.set(0, 0.8, 7)

const R = 2 // planet radius

const planetGroup = new THREE.Group()
scene.add(planetGroup)
const planetMat = new THREE.ShaderMaterial({
  vertexShader: PLANET_VERT, fragmentShader: PLANET_FRAG,
  uniforms: {
    uTime: { value: 0 }, uBlend: { value: 0 },
    uStyleA: { value: 5 }, uStyleB: { value: 5 },
    uBaseA: { value: new THREE.Vector3(...AWAKE.base) },
    uAccA: { value: new THREE.Vector3(...AWAKE.acc) },
    uGlowA: { value: new THREE.Vector3(...AWAKE.glow) },
    uBaseB: { value: new THREE.Vector3(...AWAKE.base) },
    uAccB: { value: new THREE.Vector3(...AWAKE.acc) },
    uGlowB: { value: new THREE.Vector3(...AWAKE.glow) },
  },
})
const planet = new THREE.Mesh(new THREE.SphereGeometry(R, 96, 96), planetMat)
planetGroup.add(planet)

const atmoMat = new THREE.ShaderMaterial({
  vertexShader: ATMO_VERT, fragmentShader: ATMO_FRAG,
  uniforms: { uColor: { value: AWAKE.atmo.clone() }, uIntensity: { value: AWAKE.atmoI } },
  side: THREE.BackSide, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
})
const atmo = new THREE.Mesh(new THREE.SphereGeometry(R * 1.45, 64, 64), atmoMat)
planetGroup.add(atmo)

const surfaceGroup = new THREE.Group() // holds surface details, rotates slowly
planetGroup.add(surfaceGroup)

/* stars */
const STAR_N = 1400
const starGeo = new THREE.BufferGeometry()
{
  const pos = new Float32Array(STAR_N * 3)
  const size = new Float32Array(STAR_N)
  const phase = new Float32Array(STAR_N)
  for (let i = 0; i < STAR_N; i++) {
    const v = new THREE.Vector3().randomDirection().multiplyScalar(rand(40, 95))
    pos.set([v.x, v.y, v.z], i * 3)
    size[i] = rand(0.5, 1.8)
    phase[i] = Math.random()
  }
  starGeo.setAttribute('position', new THREE.BufferAttribute(pos, 3))
  starGeo.setAttribute('aSize', new THREE.BufferAttribute(size, 1))
  starGeo.setAttribute('aPhase', new THREE.BufferAttribute(phase, 1))
}
const starMat = new THREE.ShaderMaterial({
  vertexShader: STAR_VERT, fragmentShader: STAR_FRAG,
  uniforms: { uTime: { value: 0 }, uTwinkle: { value: AWAKE.starTw }, uTint: { value: AWAKE.star.clone() }, uDpr: { value: Math.min(window.devicePixelRatio, 2) } },
  transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
})
const stars = new THREE.Points(starGeo, starMat)
scene.add(stars)

/* nebula sprites */
function makeGlowTexture(inner = 'rgba(255,255,255,1)', mid = 'rgba(255,255,255,0.35)') {
  const s = 128
  const cv = document.createElement('canvas')
  cv.width = cv.height = s
  const cx = cv.getContext('2d')
  const g = cx.createRadialGradient(s / 2, s / 2, 0, s / 2, s / 2, s / 2)
  g.addColorStop(0, inner)
  g.addColorStop(0.4, mid)
  g.addColorStop(1, 'rgba(255,255,255,0)')
  cx.fillStyle = g
  cx.fillRect(0, 0, s, s)
  const tex = new THREE.CanvasTexture(cv)
  tex.colorSpace = THREE.SRGBColorSpace
  return tex
}
const glowTex = makeGlowTexture()
const nebulae = []
for (let i = 0; i < 4; i++) {
  const m = new THREE.SpriteMaterial({ map: glowTex, color: AWAKE.nebula.clone(), transparent: true, opacity: 0.17, depthWrite: false, blending: THREE.AdditiveBlending })
  const sp = new THREE.Sprite(m)
  const dir = new THREE.Vector3().randomDirection()
  sp.position.copy(dir.multiplyScalar(rand(38, 60)))
  sp.scale.setScalar(rand(34, 64))
  sp.userData = { base: sp.position.clone(), ph: rand(0, TAU), sp: rand(0.02, 0.05) }
  scene.add(sp)
  nebulae.push(sp)
}

/* ---------------- creatures ---------------- */
const Y_UP = new THREE.Vector3(0, 1, 0)
function setGroupFade(g, f) {
  g.traverse(o => {
    if (o.material && o.userData.baseOp !== undefined) o.material.opacity = o.userData.baseOp * f
  })
}
function tagMat(m, op = 1) { m.userData.baseOp = op; return m }

function buildCreature(kind, color) {
  const g = new THREE.Group()
  let d = {}
  const add = (o, op = 1) => {
    if (o.material) { o.material.transparent = true; o.material.depthWrite = false; tagMat(o.material, op) }
    g.add(o)
    return o
  }
  const sprite = (scale, op = 1, col = color) => {
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: col, blending: THREE.AdditiveBlending, depthWrite: false }))
    s.scale.setScalar(scale)
    return add(s, op)
  }
  const addMat = o => { if (o.material) { o.material.transparent = true; o.material.depthWrite = false; o.material.blending = THREE.AdditiveBlending; tagMat(o.material, 1) } g.add(o); return o }

  if (kind === 'jelly') {
    const bell = add(new THREE.Mesh(new THREE.SphereGeometry(0.2, 12, 10), new THREE.MeshBasicMaterial({ color })), 0.7)
    bell.scale.set(1, 0.72, 1)
    for (let i = 0; i < 4; i++) {
      const t = add(new THREE.Mesh(new THREE.CylinderGeometry(0.008, 0.008, 0.42, 4), new THREE.MeshBasicMaterial({ color })), 0.5)
      t.position.set(Math.cos(i * 1.7) * 0.07, -0.36, Math.sin(i * 1.7) * 0.07)
    }
    sprite(0.45, 0.45)
    d = { radius: rand(2.5, 3.4), speed: rand(0.10, 0.25), phase: rand(0, TAU), y0: rand(-1.2, 1.2), pulse: rand(1.8, 3.2) }
    d.update = (t, f) => {
      const a = d.phase + t * d.speed
      g.position.set(Math.cos(a) * d.radius, d.y0 * 0.4 + Math.sin(t * d.pulse * 0.5 + d.phase) * 0.5, Math.sin(a) * d.radius)
      const s = 1 + 0.22 * Math.sin(t * d.pulse + d.phase)
      bell.scale.set(s, 0.72 * s, s)
      setGroupFade(g, f)
    }
  } else if (kind === 'dart') {
    add(new THREE.Mesh(new THREE.TetrahedronGeometry(0.13), new THREE.MeshBasicMaterial({ color })), 0.9)
    sprite(0.35, 0.6)
    d = { u: new THREE.Vector3().randomDirection(), phase: rand(0, TAU), speed: rand(0.5, 1.0), r: rand(2.7, 3.5), amp: rand(0.6, 1.4) }
    d.v = new THREE.Vector3().crossVectors(d.u, Y_UP).normalize()
    if (d.v.lengthSq() < 0.5) d.v.set(1, 0, 0)
    d.p = a => new THREE.Vector3()
      .addScaledVector(d.u, Math.cos(a) * d.r)
      .addScaledVector(d.v, Math.sin(a) * d.r)
      .addScaledVector(Y_UP, Math.sin(a * 1.7 + d.phase) * d.amp * 0.6)
    d.update = (t, f) => {
      const a = d.phase + t * d.speed
      const p1 = d.p(a), p2 = d.p(a + 0.15)
      g.position.copy(p1)
      g.lookAt(p2)
      setGroupFade(g, f)
    }
  } else if (kind === 'ember') {
    const m = addMat(new THREE.Mesh(new THREE.IcosahedronGeometry(0.05, 0), new THREE.MeshBasicMaterial({ color })))
    sprite(0.28, 0.7)
    d = { dir: new THREE.Vector3().randomDirection(), h0: rand(0, 1.8), speed: rand(0.10, 0.22), wob: rand(0, TAU) }
    d.t1 = new THREE.Vector3().crossVectors(d.dir, Y_UP).normalize()
    if (d.t1.lengthSq() < 0.5) d.t1.set(1, 0, 0)
    d.update = (t, f) => {
      const h = (d.h0 + t * d.speed) % 1.8
      const fade = clamp(Math.min(h / 0.35, (1.8 - h) / 0.6), 0, 1)
      const w = Math.sin(t * 2.2 + d.wob) * 0.09 * h
      g.position.copy(d.dir).multiplyScalar(R + 0.08 + h).addScaledVector(d.t1, w)
      const s = 0.6 + 0.4 * Math.abs(Math.sin(t * 5 + d.wob))
      m.scale.setScalar(s)
      setGroupFade(g, f * fade)
    }
  } else if (kind === 'firefly') {
    sprite(0.55, 0.9, color)
    sprite(0.16, 1.0, 0xffffff)
    d = { r: rand(2.4, 3.6), speed: rand(0.2, 0.45), phase: rand(0, TAU), ax: rand(0.4, 1.2), ay: rand(0.3, 1.0), az: rand(0.4, 1.2), fx: rand(0.7, 1.6), fy: rand(0.5, 1.3), pulse: rand(2, 4) }
    d.update = (t, f) => {
      const a = d.phase + t * d.speed
      const x = Math.cos(a) * d.r + Math.sin(t * d.fx + d.phase) * d.ax
      const y = Math.sin(a * 0.9 + d.phase) * 1.4 + Math.sin(t * d.fy) * d.ay
      const z = Math.sin(a) * d.r + Math.cos(t * d.fx * 1.3) * d.az
      g.position.set(x, y, z)
      const s = 0.7 + 0.5 * (0.5 + 0.5 * Math.sin(t * d.pulse + d.phase))
      g.children[0].scale.setScalar(0.55 * s)
      setGroupFade(g, f)
    }
  } else if (kind === 'comet') {
    const core = sprite(0.34, 1.0, 0xffffff)
    const tail = addMat(new THREE.Mesh(new THREE.ConeGeometry(0.05, 1.1, 8), new THREE.MeshBasicMaterial({ color })))
    tail.geometry.translate(0, -0.55, 0) // tip at origin, body behind
    d = { n: new THREE.Vector3().randomDirection(), speed: rand(0.8, 1.6), r: rand(2.6, 3.8), phase: rand(0, TAU) }
    d.u = Y_UP.clone()
    if (Math.abs(d.u.dot(d.n)) > 0.9) d.u.set(1, 0, 0)
    d.u.crossVectors(d.n, d.u).normalize()
    d.v = new THREE.Vector3().crossVectors(d.n, d.u).normalize()
    d.p = a => new THREE.Vector3().addScaledVector(d.u, Math.cos(a) * d.r).addScaledVector(d.v, Math.sin(a) * d.r)
    d.up = Y_UP
    d.update = (t, f) => {
      const a = d.phase + t * d.speed
      const p1 = d.p(a), p2 = d.p(a + 0.2)
      g.position.copy(p1)
      const dir = p2.clone().sub(p1).normalize()
      tail.quaternion.setFromUnitVectors(d.up, dir)
      setGroupFade(g, f)
      void core
    }
  } else { // mote (awake)
    sprite(0.24, 0.3)
    d = { phase: rand(0, TAU), speed: rand(0.05, 0.12), r: rand(2.6, 3.6), amp: rand(0.5, 1.2) }
    d.update = (t, f) => {
      const a = d.phase + t * d.speed
      g.position.set(Math.cos(a) * d.r, Math.sin(t * 0.2 + d.phase) * d.amp, Math.sin(a) * d.r)
      setGroupFade(g, f)
    }
  }
  return { g, d, update: d.update }
}

/* ---------------- surface details ---------------- */
function buildDetail(kind, color) {
  const g = new THREE.Group()
  const put = (o, op = 1) => {
    o.material.transparent = true; o.material.depthWrite = false; tagMat(o.material, op)
    g.add(o)
    return o
  }
  if (kind === 'coral') {
    for (let i = 0; i < 3; i++) {
      const c = put(new THREE.Mesh(new THREE.ConeGeometry(rand(0.05, 0.09), rand(0.25, 0.6), 6), new THREE.MeshBasicMaterial({ color: 0xff6f96 })), 0.85)
      c.position.set(rand(-0.12, 0.12), rand(0.12, 0.3), rand(-0.12, 0.12))
      c.rotation.set(rand(-0.4, 0.4), 0, rand(-0.4, 0.4))
    }
  } else if (kind === 'frost') {
    const c = put(new THREE.Mesh(new THREE.OctahedronGeometry(0.12), new THREE.MeshBasicMaterial({ color: 0xcfeeff })), 0.9)
    c.scale.set(1, rand(2.0, 3.2), 1)
    c.position.y = 0.15
    c.rotation.y = rand(0, TAU)
  } else if (kind === 'molten') {
    const disc = put(new THREE.Mesh(new THREE.CircleGeometry(rand(0.2, 0.4), 24), new THREE.MeshBasicMaterial({ color: 0xff8c3a, blending: THREE.AdditiveBlending })), 0.55)
    disc.rotation.x = -Math.PI / 2
    const ring = put(new THREE.Mesh(new THREE.RingGeometry(0.24, 0.3, 24), new THREE.MeshBasicMaterial({ color: 0xffb066, side: THREE.DoubleSide, blending: THREE.AdditiveBlending })), 0.35)
    ring.rotation.x = -Math.PI / 2
    ring.position.y = 0.005
  } else if (kind === 'bio') {
    const stem = put(new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.03, 0.24, 6), new THREE.MeshBasicMaterial({ color: 0x2a4a3a })), 0.9)
    stem.position.y = 0.12
    const cap = put(new THREE.Mesh(new THREE.SphereGeometry(0.07, 10, 8), new THREE.MeshBasicMaterial({ color: 0x86ffc0, blending: THREE.AdditiveBlending })), 0.9)
    cap.position.y = 0.26
    const halo = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: 0x86ffc0, blending: THREE.AdditiveBlending, depthWrite: false }))
    halo.scale.setScalar(0.5); halo.position.y = 0.26
    tagMat(halo.material, 0.5); g.add(halo)
  } else if (kind === 'stardust') {
    const s = put(new THREE.Mesh(new THREE.TetrahedronGeometry(0.09), new THREE.MeshBasicMaterial({ color: 0xdfe9ff })), 0.85)
    s.scale.set(0.7, rand(2.2, 3.4), 0.7)
    s.position.y = 0.1
    s.rotation.set(rand(-0.5, 0.5), rand(0, TAU), rand(-0.5, 0.5))
  } else { // rock (awake)
    const c = put(new THREE.Mesh(new THREE.ConeGeometry(rand(0.08, 0.14), rand(0.15, 0.3), 5), new THREE.MeshBasicMaterial({ color: 0x2a3a52 })), 0.8)
    c.position.y = 0.08
    c.rotation.y = rand(0, TAU)
  }
  return g
}

function placeOnSurface(obj) {
  const dir = new THREE.Vector3().randomDirection()
  obj.position.copy(dir).multiplyScalar(R + 0.01)
  obj.quaternion.setFromUnitVectors(Y_UP, dir)
  obj.scale.setScalar(rand(0.75, 1.4))
}

/* state: live sets */
const live = { creatures: [], details: [] } // {item, fade, born}
function spawnDreamSet(dream, initialFade = 0) {
  const cs = []
  for (let i = 0; i < dream.nCreatures; i++) cs.push(buildCreature(dream.creature, dream.creatureColor))
  cs.forEach(c => scene.add(c.g))
  live.creatures = cs
  const ds = []
  for (let i = 0; i < dream.nDetails; i++) {
    const m = buildDetail(dream.detail, dream.creatureColor)
    placeOnSurface(m)
    surfaceGroup.add(m)
    ds.push(m)
  }
  live.details = ds
  setAllFades(initialFade)
}
function setAllFades(f) {
  live.creatures.forEach(c => c.update(lastT, f))
  live.details.forEach(d => setGroupFade(d, f))
}
function clearDreamSet() {
  live.creatures.forEach(c => scene.remove(c.g))
  live.details.forEach(d => surfaceGroup.remove(d))
  live.creatures = []
  live.details = []
}
let lastT = 0

/* ---------------- energy particles ---------------- */
const P_N = 260
const pGeo = new THREE.BufferGeometry()
const pStart = new Float32Array(P_N * 3)
const pEnd = new Float32Array(P_N * 3)
const pOff = new Float32Array(P_N * 3)
const pT = new Float32Array(P_N)
const pSize = new Float32Array(P_N)
for (let i = 0; i < P_N; i++) pSize[i] = rand(0.6, 1.6)
pGeo.setAttribute('aStart', new THREE.BufferAttribute(pStart, 3))
pGeo.setAttribute('aEnd', new THREE.BufferAttribute(pEnd, 3))
pGeo.setAttribute('aOff', new THREE.BufferAttribute(pOff, 3))
pGeo.setAttribute('aT', new THREE.BufferAttribute(pT, 1))
pGeo.setAttribute('aSize', new THREE.BufferAttribute(pSize, 1))
const pMat = new THREE.ShaderMaterial({
  vertexShader: PART_VERT, fragmentShader: PART_FRAG,
  uniforms: { uColor: { value: new THREE.Color('#4d79b8') }, uDpr: { value: Math.min(window.devicePixelRatio, 2) } },
  transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
})
const particles = new THREE.Points(pGeo, pMat)
particles.frustumCulled = false
scene.add(particles)
const pState = Array.from({ length: P_N }, () => ({ t: 0, max: 1, active: false }))
let pCursor = 0
function spawnParticles(n, from, to) {
  for (let k = 0; k < n; k++) {
    const i = pCursor = (pCursor + 1) % P_N
    const s = pState[i]
    s.active = true; s.t = 0; s.max = rand(0.7, 1.5)
    pStart.set([from.x, from.y, from.z], i * 3)
    const tgt = to ? to.clone() : new THREE.Vector3().randomDirection().multiplyScalar(R)
    pEnd.set([tgt.x, tgt.y, tgt.z], i * 3)
    const off = new THREE.Vector3().randomDirection().multiplyScalar(rand(0.1, 0.5))
    pOff.set([off.x, off.y, off.z], i * 3)
  }
  pGeo.attributes.aStart.needsUpdate = true
  pGeo.attributes.aEnd.needsUpdate = true
  pGeo.attributes.aOff.needsUpdate = true
}
function updateParticles(dt) {
  let any = false
  for (let i = 0; i < P_N; i++) {
    const s = pState[i]
    if (!s.active) { pT[i] = 0; continue }
    any = true
    s.t += dt
    const k = s.t / s.max
    if (k >= 1) { s.active = false; pT[i] = 0; continue }
    pT[i] = k
  }
  pGeo.attributes.aT.needsUpdate = true
  if (!any) return
}

/* pulse rings */
const rings = []
for (let i = 0; i < 5; i++) {
  const m = new THREE.Mesh(
    new THREE.RingGeometry(0.92, 1.0, 64),
    new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false })
  )
  m.visible = false
  scene.add(m)
  rings.push({ m, t: 0, active: false, col: new THREE.Color() })
}
function spawnRing(color, power = 1) {
  const r = rings.find(r => !r.active) || rings[0]
  r.active = true; r.t = 0
  r.col.copy(color)
  r.m.material.color.copy(color)
  r.m.visible = true
  r.power = power
}
function updateRings(dt) {
  for (const r of rings) {
    if (!r.active) continue
    r.t += dt * 1.4
    if (r.t >= 1) { r.active = false; r.m.visible = false; continue }
    const s = (2 + r.t * 5 * (r.power || 1))
    r.m.scale.setScalar(s)
    r.m.material.opacity = (1 - r.t) * 0.7
    r.m.quaternion.copy(camera.quaternion)
  }
}

/* ---------------- audio engine ---------------- */
const audio = {
  ctx: null, master: null, noiseBuf: null, current: null, muted: false, started: false,
  init() {
    if (this.ctx) return
    try {
      const AC = window.AudioContext || window.webkitAudioContext
      this.ctx = new AC()
      this.master = this.ctx.createGain()
      this.master.gain.value = this.muted ? 0 : 0.5
      const comp = this.ctx.createDynamicsCompressor()
      this.master.connect(comp).connect(this.ctx.destination)
      const len = this.ctx.sampleRate * 2
      this.noiseBuf = this.ctx.createBuffer(1, len, this.ctx.sampleRate)
      const d = this.noiseBuf.getChannelData(0)
      for (let i = 0; i < len; i++) d[i] = Math.random() * 2 - 1
    } catch (e) { this.ctx = null }
  },
  blip(dest, freq, dur, vol, type = 'sine', when = 0) {
    const t = this.ctx.currentTime + when
    const o = this.ctx.createOscillator()
    o.type = type; o.frequency.value = freq
    const g = this.ctx.createGain()
    g.gain.setValueAtTime(0.0001, t)
    g.gain.linearRampToValueAtTime(vol, t + 0.02)
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur)
    o.connect(g).connect(dest)
    o.start(t); o.stop(t + dur + 0.05)
  },
  noiseBurst(dest, vol, freq, dur, when = 0) {
    const t = this.ctx.currentTime + when
    const s = this.ctx.createBufferSource()
    s.buffer = this.noiseBuf
    const f = this.ctx.createBiquadFilter()
    f.type = 'bandpass'; f.frequency.value = freq; f.Q.value = 1.2
    const g = this.ctx.createGain()
    g.gain.setValueAtTime(0.0001, t)
    g.gain.linearRampToValueAtTime(vol, t + 0.01)
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur)
    s.connect(f).connect(g).connect(dest)
    s.start(t); s.stop(t + dur + 0.05)
  },
  build(id) {
    const ctx = this.ctx
    const g = ctx.createGain()
    g.gain.value = 0
    g.connect(this.master)
    const stopList = []
    const drone = (freq, type, vol, cutoff = 900) => {
      const o = ctx.createOscillator(); o.type = type; o.frequency.value = freq
      const f = ctx.createBiquadFilter(); f.type = 'lowpass'; f.frequency.value = cutoff
      const gg = ctx.createGain(); gg.gain.value = vol
      o.connect(f).connect(gg).connect(g)
      o.start(); stopList.push(o)
      const lfo = ctx.createOscillator(); lfo.frequency.value = rand(0.04, 0.12)
      const lg = ctx.createGain(); lg.gain.value = cutoff * 0.5
      lfo.connect(lg).connect(f.frequency)
      lfo.start(); stopList.push(lfo)
    }
    const wind = (vol, cutoff) => {
      const s = ctx.createBufferSource(); s.buffer = this.noiseBuf; s.loop = true
      const f = ctx.createBiquadFilter(); f.type = 'bandpass'; f.frequency.value = cutoff; f.Q.value = 0.7
      const gg = ctx.createGain(); gg.gain.value = vol
      s.connect(f).connect(gg).connect(g)
      s.start(); stopList.push(s)
    }
    let tick = () => {}
    if (id === 'awake') {
      drone(55, 'sine', 0.14, 320); drone(82.4, 'triangle', 0.05, 500); wind(0.018, 320)
      const acc = { v: 0 }; acc.rate = 0.12
      tick = dt => { acc.v += dt * acc.rate; if (acc.v > 1) { acc.v = 0; if (Math.random() < 0.5) this.blip(g, rand(196, 247), 1.4, 0.02) } }
    } else if (id === 'coral') {
      ;[110, 164.81, 220, 261.63].forEach((f, i) => drone(f, 'sine', 0.075, 900 + i * 120))
      drone(55, 'sine', 0.08, 300); wind(0.012, 600)
      const acc = { v: 0 }
      tick = dt => { acc.v += dt * 0.7; if (acc.v > 1) { acc.v = 0; this.blip(g, rand(420, 1050), rand(0.25, 0.5), 0.045); if (Math.random() < 0.3) this.blip(g, rand(180, 260), 0.8, 0.03, 'triangle') } }
    } else if (id === 'frost') {
      ;[146.83, 185.0, 220.0, 329.63].forEach(f => drone(f, 'triangle', 0.045, 1400))
      wind(0.045, 1600)
      const acc = { v: 0 }
      tick = dt => { acc.v += dt * 0.28; if (acc.v > 1) { acc.v = 0; this.blip(g, rand(1300, 2600), 1.4, 0.035) } }
    } else if (id === 'molten') {
      drone(41.2, 'sine', 0.16, 220); drone(55, 'sawtooth', 0.05, 260); wind(0.02, 180)
      const acc = { v: 0, v2: 0 }
      tick = dt => {
        acc.v += dt; acc.v2 += dt * 0.5
        if (acc.v > 1.5) { acc.v = 0; this.blip(g, 55, 0.9, 0.13); this.blip(g, 110, 0.5, 0.05) }
        if (acc.v2 > 1) { acc.v2 = 0; if (Math.random() < 0.6) this.noiseBurst(g, 0.03, rand(300, 900), 0.15) }
      }
    } else if (id === 'bio') {
      ;[164.81, 196.0, 246.94, 329.63].forEach((f, i) => drone(f, 'sine', 0.06, 1200 + i * 300))
      wind(0.015, 900)
      const acc = { v: 0 }
      tick = dt => { acc.v += dt * 1.1; if (acc.v > 1) { acc.v = 0; this.blip(g, rand(880, 1900), rand(0.3, 0.7), 0.03) } }
    } else { // stardust
      ;[329.63, 415.3, 493.88].forEach(f => drone(f, 'triangle', 0.035, 4000))
      drone(82.41, 'sine', 0.07, 300)
      const acc = { v: 0, seq: 0 }
      const scale = [1567.98, 1760.0, 1975.53, 2093.0, 2349.32]
      tick = dt => { acc.v += dt * 0.8; if (acc.v > 1) { acc.v = 0; acc.seq = (acc.seq + 1) % scale.length; this.blip(g, scale[acc.seq], 1.1, 0.028) } }
    }
    const t0 = ctx.currentTime
    g.gain.setValueAtTime(0, t0)
    g.gain.linearRampToValueAtTime(0.55, t0 + 2.6)
    return {
      g, tick,
      stop() {
        const now = ctx.currentTime
        g.gain.cancelScheduledValues(now)
        g.gain.setValueAtTime(g.gain.value, now)
        g.gain.linearRampToValueAtTime(0.0001, now + 1.8)
        setTimeout(() => stopList.forEach(o => { try { o.stop() } catch (e) {} }), 2200)
      },
    }
  },
  play(id) {
    if (!this.ctx) return
    if (this.ctx.state === 'suspended') this.ctx.resume()
    if (this.current) { const old = this.current; this.current = null; old.stop() }
    this.current = this.build(id)
  },
  setDepth(d) {
    if (!this.current) return
    const t = this.ctx.currentTime
    this.current.g.gain.cancelScheduledValues(t)
    this.current.g.gain.setValueAtTime(this.current.g.gain.value, t)
    this.current.g.gain.linearRampToValueAtTime(0.5 + d * 0.08, t + 2)
  },
  tick(dt) { if (this.current) this.current.tick(dt) },
  toggleMute() {
    this.muted = !this.muted
    if (this.ctx && this.master) {
      const t = this.ctx.currentTime
      this.master.gain.cancelScheduledValues(t)
      this.master.gain.linearRampToValueAtTime(this.muted ? 0 : 0.5, t + 0.3)
    }
    return this.muted
  },
}

/* ---------------- state & transitions ---------------- */
const state = {
  mode: 'awake',
  dream: AWAKE,
  trans: null,
  energy: 0.3,
  dwell: 0,
  idle: 0,
  depth: 0,
  orbit: 0,
  time: 0,
  dreamStartDwell: 0,
  parallax: { x: 0, y: 0, tx: 0, ty: 0 },
  camShake: 0,
}
let _lastNow = performance.now()
function getDelta() {
  const n = performance.now()
  const d = (n - _lastNow) / 1000
  _lastNow = n
  return d
}
const raycaster = new THREE.Raycaster()
const _c1 = new THREE.Color(), _c2 = new THREE.Color()
const _v1 = new THREE.Vector3(), _v2 = new THREE.Vector3()

function applyDreamUniforms(key, d) {
  planetMat.uniforms['uStyle' + key].value = d.style
  planetMat.uniforms['uBase' + key].value.set(d.base[0], d.base[1], d.base[2])
  planetMat.uniforms['uAcc' + key].value.set(d.acc[0], d.acc[1], d.acc[2])
  planetMat.uniforms['uGlow' + key].value.set(d.glow[0], d.glow[1], d.glow[2])
}
applyDreamUniforms('A', AWAKE)
applyDreamUniforms('B', AWAKE)

const transColors = { from: {}, to: {} }
function snapshotColors(d, side) {
  transColors[side].atmo = d.atmo.clone()
  transColors[side].star = d.star.clone()
  transColors[side].nebula = d.nebula.clone()
  transColors[side].glow = new THREE.Color(d.glow[0], d.glow[1], d.glow[2])
  transColors[side].atmoI = d.atmoI
  transColors[side].starTw = d.starTw
}

let toastTimer = null
function toast(msg) {
  const el = document.getElementById('toast')
  if (!el) return
  el.textContent = msg
  el.classList.add('show')
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => el.classList.remove('show'), 2800)
}

function startTransition(to, source) {
  if (state.trans) return false
  const from = state.dream
  snapshotColors(from, 'from')
  snapshotColors(to, 'to')
  applyDreamUniforms('B', to)
  state.trans = { t: 0, dur: 3.2, from, to, source, fadeIn: false }
  state.mode = to.id === 'awake' ? 'awake' : 'dream'
  if (audio.started) audio.play(to.sound)
  const oldSet = { creatures: live.creatures, details: live.details }
  setTimeout(() => {
    if (!state.trans) return
    const newDream = to.id === 'awake' ? AWAKE : to
    clearDreamSet()
    spawnDreamSet(newDream, 0)
    state.trans.fadeIn = true
  }, 1500)
  state.trans.oldSet = oldSet
  state.trans.fadeOutStart = performance.now()
  spawnRing(transColors.to.glow, to.id === 'awake' ? 0.8 : 1.2)
  return true
}
function finishTransition() {
  const tr = state.trans
  state.dream = tr.to
  applyDreamUniforms('A', tr.to)
  planetMat.uniforms.uBlend.value = 0
  const want = tr.to.id === 'awake' ? AWAKE : tr.to
  if (live.creatures.length !== want.nCreatures) {
    clearDreamSet()
    spawnDreamSet(want, 1)
  }
  state.trans = null
}

let currentDreamIndex = () => DREAMS.findIndex(d => d.id === state.dream.id)
let pickNextDream = () => {
  const i = currentDreamIndex()
  return i < 0 ? DREAMS[Math.floor(Math.random() * DREAMS.length)] : DREAMS[(i + 1) % DREAMS.length]
}

function chooseDream(d, byUser, force = false) {
  if (state.trans) return
  if (state.dream.id === d.id) {
    if (byUser) toast('它正沉浸在这个梦里')
    return
  }
  if (byUser && !force && state.energy < 0.25) {
    toast('星能不足 —— 多移动鼠标、点点星球来积攒能量')
    spawnRing(new THREE.Color('#3a4a66'), 0.5)
    return
  }
  const ok = startTransition(d, byUser ? 'user' : 'auto')
  if (ok) {
    if (byUser) {
      toast(`你选定了「${d.full}」，星能倾注而下…`)
      state.energy = Math.max(0, state.energy - 0.35)
    } else {
      toast(`它悄悄做了一个梦：${d.full}`)
      state.energy = 0.15
    }
  }
}
function wakePlanet(byUser) {
  if (state.trans || state.mode === 'awake') return
  const ok = startTransition(AWAKE, byUser ? 'user' : 'auto')
  if (ok) {
    toast(byUser ? '你把它唤醒了，它眨了眨眼' : '梦散了，星球安静下来')
    state.energy = Math.max(0.2, state.energy - 0.3)
  }
}
function addEnergy(v) {
  const before = state.energy
  state.energy = clamp(state.energy + v, 0, 1)
  if (before < 1 && state.energy >= 1) {
    toast('星能盈满，它自己坠入了梦中…')
    chooseDream(pickNextDream(), false, true)
  }
}

/* ---------------- input ---------------- */
let lastPointer = null
let lastMoveDist = 0
window.addEventListener('pointermove', e => {
  const nx = (e.clientX / window.innerWidth) * 2 - 1
  const ny = -(e.clientY / window.innerHeight) * 2 + 1
  if (lastPointer) {
    lastMoveDist += Math.hypot(nx - lastPointer.x, ny - lastPointer.y)
    if (lastMoveDist > 0.04) {
      addEnergy(lastMoveDist * 0.55)
      spawnParticles(1, cursorWorldPoint(nx, ny), null)
      lastMoveDist = 0
    }
  }
  lastPointer = { x: nx, y: ny }
  state.parallax.tx = nx
  state.parallax.ty = ny
  state.idle = 0
})
function cursorWorldPoint(nx, ny) {
  raycaster.setFromCamera(_v2.set(nx, ny, 0), camera)
  const sphere = new THREE.Sphere(new THREE.Vector3(0, 0, 0), R * 2.1)
  const hit = raycaster.ray.intersectSphere(sphere, _v1)
  return hit ? _v1.clone() : raycaster.ray.at(R * 2.1, _v1.clone())
}
const planetHitSphere = new THREE.Sphere(new THREE.Vector3(0, 0, 0), R)
window.addEventListener('pointerdown', e => {
  if (e.target.closest && e.target.closest('.ui')) return
  audio.init()
  if (!audio.started) { audio.started = true; audio.play(state.dream.sound) }
  if (audio.ctx && audio.ctx.state === 'suspended') audio.ctx.resume()
  const nx = (e.clientX / window.innerWidth) * 2 - 1
  const ny = -(e.clientY / window.innerHeight) * 2 + 1
  raycaster.setFromCamera(_v2.set(nx, ny, 0), camera)
  const hit = raycaster.ray.intersectSphere(planetHitSphere, _v1)
  if (hit) {
    addEnergy(0.35)
    state.camShake = 0.35
    spawnParticles(26, cursorWorldPoint(nx, ny), _v1.clone())
    spawnRing(new THREE.Color(state.dream.glow[0], state.dream.glow[1], state.dream.glow[2]), 1)
    if (audio.started) audio.blip(audio.master, 660, 0.4, 0.06)
  } else {
    addEnergy(0.06)
    spawnParticles(6, cursorWorldPoint(nx, ny), null)
  }
  state.idle = 0
})
window.addEventListener('keydown', e => {
  if (e.key >= '1' && e.key <= '5') {
    audio.init()
    if (!audio.started) { audio.started = true; audio.play(state.dream.sound) }
    chooseDream(DREAMS[+e.key - 1], true)
  } else if (e.key === 'w' || e.key === 'W' || e.key === '0') {
    wakePlanet(true)
  } else if (e.key === 'm' || e.key === 'M') {
    toggleMute()
  }
})
window.addEventListener('blur', () => { state.idle = 999 })
function toggleMute() {
  audio.init()
  const m = audio.toggleMute()
  const btn = document.getElementById('muteBtn')
  if (btn) btn.textContent = m ? '🔇 声音：关' : '🔊 声音：开'
  toast(m ? '声音关闭了' : '声音打开了')
}
function computeDepth() {
  if (state.mode !== 'dream') return 0
  return clamp(Math.floor((state.dwell - state.dreamStartDwell) / 75), 0, 2)
}

/* ---------------- UI ---------------- */
function buildUI() {
  const hud = document.createElement('div')
  hud.className = 'ui hud'
  hud.innerHTML = `
    <h1>梦境星球</h1>
    <p class="sub">一颗漂浮在黑暗里的孤独星球，正在做梦</p>
    <div class="rows">
      <div class="row"><span>状态</span><b id="status">沉睡中</b></div>
      <div class="row"><span>梦境深度</span><b id="depth">—</b></div>
      <div class="row"><span>停留时长</span><b id="dwell">00:00</b></div>
      <div class="row energy"><span>星能</span><div class="bar"><i id="ebar"></i></div></div>
    </div>`
  app.appendChild(hud)

  const hint = document.createElement('div')
  hint.className = 'ui hint'
  hint.innerHTML = `
    <div>移动鼠标 · 唤醒并积攒星能</div>
    <div>点击星球 · 注入能量</div>
    <div>静默等待 · 它会自己做梦</div>
    <div class="keys">1-5 选梦 · W 唤醒 · M 声音</div>`
  app.appendChild(hint)

  const dock = document.createElement('div')
  dock.className = 'ui dock'
  DREAMS.forEach((d, i) => {
    const b = document.createElement('button')
    b.className = 'chip'
    b.dataset.i = i
    b.innerHTML = `<i style="background:${d.chip};box-shadow:0 0 10px ${d.chip}"></i>${d.name}`
    b.onclick = () => {
      audio.init()
      if (!audio.started) { audio.started = true; audio.play(state.dream.sound) }
      state.idle = 0
      chooseDream(d, true)
    }
    dock.appendChild(b)
  })
  const w = document.createElement('button')
  w.className = 'chip wake'
  w.textContent = '让它醒来'
  w.onclick = () => { state.idle = 0; wakePlanet(true) }
  dock.appendChild(w)
  app.appendChild(dock)

  const mute = document.createElement('button')
  mute.className = 'ui mute'
  mute.id = 'muteBtn'
  mute.textContent = '🔇 点按开启声音'
  mute.onclick = () => {
    audio.init()
    if (!audio.started) { audio.started = true; audio.play(state.dream.sound); mute.textContent = '🔊 声音：开' }
    toggleMute()
  }
  app.appendChild(mute)

  const t = document.createElement('div')
  t.id = 'toast'
  t.className = 'ui toast'
  app.appendChild(t)
}

/* depth extras */
function spawnExtra() {
  const dream = state.dream
  if (dream.id === 'awake') return
  const want = dream.nCreatures + state.depth * 3
  while (live.creatures.length < want) {
    const c = buildCreature(dream.creature, dream.creatureColor)
    scene.add(c.g)
    live.creatures.push(c)
  }
}

/* ---------------- HUD ---------------- */
let hudTimer = 0
function updateHUD(dt) {
  hudTimer += dt
  if (hudTimer < 0.25) return
  hudTimer = 0
  const s = document.getElementById('status')
  const dp = document.getElementById('depth')
  const dw = document.getElementById('dwell')
  const eb = document.getElementById('ebar')
  if (!s) return
  if (state.trans) s.textContent = '正在入梦…'
  else if (state.mode === 'awake') s.textContent = '沉睡中 · 等待你的注视'
  else s.textContent = state.dream.full
  dp.textContent = state.mode === 'dream' && !state.trans ? DEPTH_NAMES[state.depth] : '—'
  const m = Math.floor(state.dwell / 60), sec = Math.floor(state.dwell % 60)
  dw.textContent = `${String(m).padStart(2, '0')}:${String(sec).padStart(2, '0')}`
  eb.style.width = (state.energy * 100).toFixed(1) + '%'
  document.querySelectorAll('.chip[data-i]').forEach((c, i) => {
    c.classList.toggle('active', !state.trans && state.dream.id === DREAMS[i].id)
  })
}

/* ---------------- main loop ---------------- */
function tick() {
  requestAnimationFrame(tick)
  const dt = clamp(getDelta(), 0, 0.05)
  state.time += dt
  state.dwell += dt
  state.idle += dt
  lastT = state.time
  state.energy = Math.max(0, state.energy - dt * 0.03)
  state.orbit += dt * 0.012

  planetMat.uniforms.uTime.value = state.time
  starMat.uniforms.uTime.value = state.time
  surfaceGroup.rotation.y += dt * 0.02

  planetGroup.rotation.x = lerp(planetGroup.rotation.x, -state.parallax.ty * 0.12, 0.03)
  planetGroup.rotation.y = lerp(planetGroup.rotation.y, state.parallax.tx * 0.18, 0.03)
  state.parallax.x = lerp(state.parallax.x, state.parallax.tx, 0.05)
  state.parallax.y = lerp(state.parallax.y, state.parallax.ty, 0.05)

  let camR = 7
  if (state.trans) {
    const tr = state.trans
    tr.t += dt
    const k = clamp(tr.t / tr.dur, 0, 1)
    planetMat.uniforms.uBlend.value = ease(k)
    const f = transColors.from, t = transColors.to
    atmoMat.uniforms.uColor.value.lerpColors(f.atmo, t.atmo, k)
    atmoMat.uniforms.uIntensity.value = lerp(f.atmoI, t.atmoI, k)
    starMat.uniforms.uTint.value.lerpColors(f.star, t.star, k)
    starMat.uniforms.uTwinkle.value = lerp(f.starTw, t.starTw, k)
    nebulae.forEach(n => n.material.color.lerpColors(f.nebula, t.nebula, k))
    pMat.uniforms.uColor.value.lerpColors(f.glow, t.glow, k)
    camR = 7 - Math.sin(Math.PI * k) * 0.7
    const outF = clamp(1 - (performance.now() - tr.fadeOutStart) / 900, 0, 1)
    tr.oldSet.creatures.forEach(c => c.update(lastT, outF))
    tr.oldSet.details.forEach(d => setGroupFade(d, outF))
    if (tr.fadeIn) {
      const inF = clamp((tr.t - 1.5) / 1.5, 0, 1)
      live.creatures.forEach(c => c.update(lastT, inF))
      live.details.forEach(d => setGroupFade(d, inF))
    }
    if (k >= 1) finishTransition()
  } else {
    live.creatures.forEach(c => c.update(lastT, 1))
    live.details.forEach(d => setGroupFade(d, 1))
  }

  const d = computeDepth()
  if (d > state.depth) {
    state.depth = d
    spawnExtra()
    audio.setDepth(d)
    toast(`梦境渐深 · ${DEPTH_NAMES[d]}`)
  } else if (d < state.depth) state.depth = d

  if (!state.trans) {
    if (state.mode === 'awake' && state.idle > 12) chooseDream(pickNextDream(), false, true)
    else if (state.mode === 'dream' && state.idle > 20) chooseDream(pickNextDream(), false, true)
  }

  const ang = state.orbit
  state.camShake = Math.max(0, state.camShake - dt * 1.2)
  const sh = state.camShake * 0.12
  camera.position.set(
    Math.sin(ang) * camR + state.parallax.x * 0.8 + (Math.random() - 0.5) * sh,
    0.7 + state.parallax.y * 0.6 + (Math.random() - 0.5) * sh,
    Math.cos(ang) * camR
  )
  camera.lookAt(0, 0, 0)

  stars.rotation.y += dt * 0.004
  nebulae.forEach(n => {
    const u = n.userData
    n.position.set(u.base.x + Math.sin(state.time * u.sp + u.ph) * 2, u.base.y + Math.cos(state.time * u.sp * 0.8 + u.ph) * 2, u.base.z)
  })

  updateParticles(dt)
  updateRings(dt)
  audio.tick(dt)
  updateHUD(dt)
  renderer.render(scene, camera)
}

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight
  camera.updateProjectionMatrix()
  renderer.setSize(window.innerWidth, window.innerHeight)
})

buildUI()
spawnDreamSet(AWAKE, 1)

// deep link: #dream=coral | frost | molten | bio | stardust
if (location.hash.startsWith('#dream=')) {
  const d = DREAMS.find(x => x.id === location.hash.slice(7))
  if (d) setTimeout(() => chooseDream(d, false, true), 700)
}

tick()
