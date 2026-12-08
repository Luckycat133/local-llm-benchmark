import './style.css'
import * as THREE from 'three'
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js'
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js'
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js'
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js'
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js'
import { buildWorlds, worldWeights, SEG, TOTAL, WORLD_COUNT } from './worlds.js'
import { buildTrain } from './train.js'
import { clamp, lerp, damp, smoothstep, blendColors, mulberry32, hash1, canvasTexture, radialTexture } from './utils.js'

// ------------------------------------------------------------------
// setup
// ------------------------------------------------------------------
const canvas = document.getElementById('scene')
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' })
const DPR = Math.min(window.devicePixelRatio || 1, 1.75)
renderer.setPixelRatio(DPR)
renderer.setSize(window.innerWidth, window.innerHeight)
renderer.toneMapping = THREE.ACESFilmicToneMapping
renderer.toneMappingExposure = 1.05

const scene = new THREE.Scene()
scene.background = new THREE.Color(0x2b1d22)
scene.fog = new THREE.FogExp2(0x2b1d22, 0.0068)

const camera = new THREE.PerspectiveCamera(46, window.innerWidth / window.innerHeight, 0.5, 2600)
camera.position.set(-40, 16, 32)

window.__DEBUG__ = { camera, scene, THREE }

const mobile = window.matchMedia('(pointer: coarse)').matches || window.innerWidth < 760
const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
const motionScale = reduced ? 0.25 : 1

// ------------------------------------------------------------------
// light rig (colors & intensities morph with the worlds)
// ------------------------------------------------------------------
const hemi = new THREE.HemisphereLight(0x7a5a3a, 0x241408, 0.9)
scene.add(hemi)
const dir = new THREE.DirectionalLight(0xffcf9a, 1.1)
dir.position.set(-60, 140, 80)
scene.add(dir)
scene.add(dir.target)

// ------------------------------------------------------------------
// ground: one continuous surface that changes material character
// ------------------------------------------------------------------
const woodTex = canvasTexture(256, 256, (ctx, w, h) => {
  ctx.fillStyle = '#b08858'
  ctx.fillRect(0, 0, w, h)
  const rr = mulberry32(5)
  for (let i = 0; i < 90; i++) {
    ctx.strokeStyle = `rgba(${(50 + rr() * 40) | 0},${(32 + rr() * 26) | 0},18,${(0.08 + rr() * 0.22).toFixed(2)})`
    ctx.lineWidth = 1 + rr() * 3
    ctx.beginPath()
    const y = rr() * h
    ctx.moveTo(0, y)
    for (let x = 0; x <= w; x += 24) ctx.lineTo(x, y + Math.sin(x * 0.05 + i) * 3)
    ctx.stroke()
  }
})
woodTex.wrapS = woodTex.wrapT = THREE.RepeatWrapping
woodTex.repeat.set(26, 12)

const groundGeo = new THREE.PlaneGeometry(TOTAL + 800, 940, 260, 96)
groundGeo.rotateX(-Math.PI / 2)
{
  const pos = groundGeo.attributes.position
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i), z = pos.getZ(i)
    const az = Math.abs(z)
    const far = smoothstep(110, 340, az)
    const n = hash1(x * 0.013 + z * 0.071) - 0.5
    const hills = Math.sin(x * 0.008) * Math.cos(z * 0.011) * 0.5 + 0.5
    pos.setY(i, (n * 14 + hills * 18) * far)
  }
  groundGeo.computeVertexNormals()
}
const groundMat = new THREE.MeshStandardMaterial({
  map: woodTex, color: 0x55391f, roughness: 0.95, metalness: 0.02,
  transparent: true, opacity: 1,
})
const ground = new THREE.Mesh(groundGeo, groundMat)
ground.position.x = TOTAL / 2
scene.add(ground)

// ------------------------------------------------------------------
// the track — the persistent anchor of the one take
// ------------------------------------------------------------------
const railMat = new THREE.MeshStandardMaterial({
  color: 0x9aa0ab, roughness: 0.28, metalness: 0.95,
  emissive: 0x000000, emissiveIntensity: 1, transparent: true, opacity: 1,
})
const trackLen = TOTAL + 700
for (const z of [-2.1, 2.1]) {
  const rail = new THREE.Mesh(new THREE.BoxGeometry(trackLen, 0.55, 0.7), railMat)
  rail.position.set(TOTAL / 2, 0.78, z)
  scene.add(rail)
}
const sleeperMat = new THREE.MeshStandardMaterial({ color: 0x241a12, roughness: 0.9, transparent: true, opacity: 1 })
const sleeperN = Math.floor(trackLen / 7)
const sleepers = new THREE.InstancedMesh(new THREE.BoxGeometry(2.6, 0.42, 13), sleeperMat, sleeperN)
{
  const m = new THREE.Matrix4()
  for (let i = 0; i < sleeperN; i++) {
    m.makeTranslation(-350 + i * 7, 0.42, 0)
    sleepers.setMatrixAt(i, m)
  }
}
scene.add(sleepers)

// ------------------------------------------------------------------
// starfield (global, brightens in the final world)
// ------------------------------------------------------------------
const starN = mobile ? 1500 : 3000
const starGeo = new THREE.BufferGeometry()
{
  const p = new Float32Array(starN * 3)
  const rr = mulberry32(99)
  for (let i = 0; i < starN; i++) {
    p[i * 3] = -350 + rr() * (TOTAL + 900)
    p[i * 3 + 1] = 10 + rr() * 640
    p[i * 3 + 2] = -1100 + rr() * 950
    if (rr() < 0.25) p[i * 3 + 2] = 120 + rr() * 300 // a few behind camera for parallax depth
  }
  starGeo.setAttribute('position', new THREE.BufferAttribute(p, 3))
}
const starMat = new THREE.PointsMaterial({
  color: 0xffffff, size: 2.6, map: radialTexture('255,255,255', 64),
  transparent: true, opacity: 0.1, depthWrite: false, blending: THREE.AdditiveBlending,
})
starMat.fog = false // stars live beyond the fog
const stars = new THREE.Points(starGeo, starMat)
stars.frustumCulled = false
scene.add(stars)

// ------------------------------------------------------------------
// worlds & train
// ------------------------------------------------------------------
const worlds = buildWorlds(scene, mobile)
const train = buildTrain()
scene.add(train.group)

// ------------------------------------------------------------------
// morph FX: ripple ring + particle burst at world boundaries
// ------------------------------------------------------------------
const ringMat = new THREE.MeshBasicMaterial({
  color: 0xffbe6e, transparent: true, opacity: 0, side: THREE.DoubleSide,
  blending: THREE.AdditiveBlending, depthWrite: false,
})
const ripple = new THREE.Mesh(new THREE.RingGeometry(0.9, 1, 80), ringMat)
ripple.visible = false
scene.add(ripple)
let rippleT = 1e9

const burstN = mobile ? 110 : 220
const burstGeo = new THREE.BufferGeometry()
const burstPos = new Float32Array(burstN * 3)
const burstVel = new Float32Array(burstN * 3)
burstGeo.setAttribute('position', new THREE.BufferAttribute(burstPos, 3))
const burstMat = new THREE.PointsMaterial({
  color: 0xffbe6e, size: 2.6, map: radialTexture('255,255,255', 64),
  transparent: true, opacity: 0, depthWrite: false, blending: THREE.AdditiveBlending,
})
const burst = new THREE.Points(burstGeo, burstMat)
burst.frustumCulled = false
burst.visible = false
scene.add(burst)
let burstT = 1e9
const rr2 = mulberry32(1234)

function triggerMorph(trainX, accent) {
  rippleT = 0
  ripple.visible = true
  ripple.position.set(trainX + 4, 6, 0)
  ringMat.color.copy(accent)
  burstT = 0
  burst.visible = true
  burstMat.color.copy(accent)
  for (let i = 0; i < burstN; i++) {
    const a = rr2() * Math.PI * 2
    const el = (rr2() - 0.5) * Math.PI
    const sp = 24 + rr2() * 66
    burstPos[i * 3] = trainX + 4
    burstPos[i * 3 + 1] = 6
    burstPos[i * 3 + 2] = 0
    burstVel[i * 3] = Math.cos(a) * Math.cos(el) * sp
    burstVel[i * 3 + 1] = Math.sin(el) * sp * 0.8 + 8
    burstVel[i * 3 + 2] = Math.sin(a) * Math.cos(el) * sp
  }
  burstGeo.attributes.position.needsUpdate = true
}

// ------------------------------------------------------------------
// post-processing: bloom + film grade
// ------------------------------------------------------------------
const composer = new EffectComposer(renderer)
composer.setPixelRatio(DPR)
composer.setSize(window.innerWidth, window.innerHeight)
composer.addPass(new RenderPass(scene, camera))

const bloom = new UnrealBloomPass(
  new THREE.Vector2(window.innerWidth, window.innerHeight), 0.6, 0.75, 0.8,
)
composer.addPass(bloom)

const CineShader = {
  uniforms: {
    tDiffuse: { value: null },
    uTime: { value: 0 },
    uRes: { value: new THREE.Vector2(window.innerWidth * DPR, window.innerHeight * DPR) },
    uGrain: { value: 0.05 },
    uVig: { value: 0.55 },
    uCA: { value: 0.0016 },
  },
  vertexShader: /* glsl */`
    varying vec2 vUv;
    void main() {
      vUv = uv;
      gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
    }`,
  fragmentShader: /* glsl */`
    uniform sampler2D tDiffuse;
    uniform float uTime, uGrain, uVig, uCA;
    uniform vec2 uRes;
    varying vec2 vUv;
    float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
    void main() {
      vec2 uv = vUv;
      vec2 d = uv - 0.5;
      float r2 = dot(d, d);
      vec2 off = d * uCA * (0.35 + r2 * 2.2);
      vec3 col;
      col.r = texture2D(tDiffuse, uv + off).r;
      col.g = texture2D(tDiffuse, uv).g;
      col.b = texture2D(tDiffuse, uv - off).b;
      col *= 1.0 - uVig * smoothstep(0.18, 0.78, r2 * 1.7);
      float g = hash(uv * uRes * 0.4 + fract(uTime) * 91.7);
      col += (g - 0.5) * uGrain;
      gl_FragColor = vec4(col, 1.0);
    }`,
}
const cinePass = new ShaderPass(CineShader)
composer.addPass(cinePass)
composer.addPass(new OutputPass())

// ------------------------------------------------------------------
// scroll state
// ------------------------------------------------------------------
let pTarget = 0
let pSmooth = 0
let prevP = 0
let trainSpeed = 0

function scrollMax() {
  return Math.max(1, document.documentElement.scrollHeight - window.innerHeight)
}
function readScroll() {
  pTarget = clamp(window.scrollY / scrollMax(), 0, 1)
}
window.addEventListener('scroll', readScroll, { passive: true })
readScroll()
pSmooth = pTarget

// autoplay
let auto = false
let autoPos = 0
const autoBtn = document.getElementById('autoplay')
function setAuto(on) {
  auto = on
  autoBtn.textContent = on ? '暂停巡航' : '自动巡航'
  if (on) autoPos = window.scrollY
}
autoBtn.addEventListener('click', () => {
  if (!auto && pTarget > 0.995) {
    window.scrollTo(0, 0)
    pTarget = 0
    autoPos = 0
  }
  setAuto(!auto)
})
const cancelAuto = () => { if (auto) setAuto(false) }
window.addEventListener('wheel', cancelAuto, { passive: true })
window.addEventListener('touchstart', cancelAuto, { passive: true })
window.addEventListener('keydown', cancelAuto)

document.getElementById('replay').addEventListener('click', () => {
  window.scrollTo({ top: 0, behavior: 'smooth' })
})

// mouse parallax
const mouse = { x: 0, y: 0, sx: 0, sy: 0 }
window.addEventListener('pointermove', (e) => {
  mouse.x = (e.clientX / window.innerWidth) * 2 - 1
  mouse.y = (e.clientY / window.innerHeight) * 2 - 1
}, { passive: true })

// ------------------------------------------------------------------
// DOM refs & HUD state
// ------------------------------------------------------------------
const els = {
  intro: document.getElementById('intro'),
  chapter: document.getElementById('chapter'),
  chNum: document.querySelector('#chapter .num'),
  chName: document.querySelector('#chapter .name'),
  chEn: document.querySelector('#chapter .en'),
  fill: document.querySelector('#hud .fill'),
  labels: [...document.querySelectorAll('#hud .labels span')],
  ticksBox: document.querySelector('#hud .ticks'),
  endcard: document.getElementById('endcard'),
  fade: document.getElementById('fade'),
}
const tickEls = []
for (let i = 0; i < WORLD_COUNT; i++) {
  const t = document.createElement('div')
  t.className = 'tick'
  t.style.left = `${((i + 0.5) / WORLD_COUNT) * 100}%`
  els.ticksBox.appendChild(t)
  tickEls.push(t)
}
let shownChapter = -1
let shownAccent = ''

// ------------------------------------------------------------------
// blend helpers
// ------------------------------------------------------------------
const palettes = worlds.map((w) => w.def.palette)
const fogKeys = palettes.map((p) => p.fog)
const groundKeys = palettes.map((p) => p.ground)
const hemiSkyKeys = palettes.map((p) => p.hemiSky)
const hemiGndKeys = palettes.map((p) => p.hemiGround)
const dirKeys = palettes.map((p) => p.dir)
const accentKeys = palettes.map((p) => p.accent)
const dirIntKeys = palettes.map((p) => p.dirIntensity)
const hemiIntKeys = palettes.map((p) => p.hemiIntensity)
const fogDenKeys = palettes.map((p) => p.fogDensity)
const bloomStrKeys = palettes.map((p) => p.bloomStrength)
const bloomThrKeys = palettes.map((p) => p.bloomThreshold)

const cFog = new THREE.Color()
const cGround = new THREE.Color()
const cHemiSky = new THREE.Color()
const cHemiGnd = new THREE.Color()
const cDir = new THREE.Color()
const cAccent = new THREE.Color(0xffbe6e)

const BOUNDARIES = []
for (let i = 1; i < WORLD_COUNT; i++) BOUNDARIES.push(i / WORLD_COUNT)

function boundaryFlare(p) {
  let f = 0
  for (const b of BOUNDARIES) {
    const d = (p - b) / 0.03
    f += Math.exp(-d * d)
  }
  return clamp(f, 0, 1.4)
}

// ------------------------------------------------------------------
// resize
// ------------------------------------------------------------------
window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight
  camera.updateProjectionMatrix()
  renderer.setSize(window.innerWidth, window.innerHeight)
  composer.setSize(window.innerWidth, window.innerHeight)
  cinePass.uniforms.uRes.value.set(window.innerWidth * DPR, window.innerHeight * DPR)
})

// ------------------------------------------------------------------
// main loop
// ------------------------------------------------------------------
const clock = new THREE.Clock()
let elapsed = 0
const env = { dt: 0, t: 0, trainX: 0, camPos: new THREE.Vector3() }
const camOffset = new THREE.Vector3()
const lookTarget = new THREE.Vector3()

function frame() {
  requestAnimationFrame(frame)
  const dt = Math.min(clock.getDelta(), 0.05)
  elapsed += dt
  const t = elapsed

  // autoplay drives native scroll
  if (auto) {
    autoPos += (scrollMax() / 85) * dt
    if (autoPos >= scrollMax()) {
      autoPos = scrollMax()
      setAuto(false)
    }
    window.scrollTo(0, autoPos)
  }

  // smooth journey progress
  prevP = pSmooth
  pSmooth = damp(pSmooth, pTarget, 3.4, dt)
  const weights = worldWeights(pSmooth)
  if (window.__DEBUG__) {
    window.__DEBUG__.p = pSmooth
    window.__DEBUG__.weights = weights.slice()
  }
  const flare = boundaryFlare(pSmooth)

  // boundary crossings trigger the morph ripple
  for (const b of BOUNDARIES) {
    if ((prevP < b && pSmooth >= b) || (prevP > b && pSmooth <= b)) {
      triggerMorph(-40 + pSmooth * (TOTAL + 80), cAccent)
      break
    }
  }

  // train position along the track
  const trainX = -40 + pSmooth * (TOTAL + 80)
  trainSpeed = dt > 0 ? Math.abs(trainX - (-40 + prevP * (TOTAL + 80))) / dt : 0
  train.group.position.x = trainX

  // ---- global palette morph ----
  blendColors(cFog, fogKeys, weights)
  blendColors(cGround, groundKeys, weights)
  blendColors(cHemiSky, hemiSkyKeys, weights)
  blendColors(cHemiGnd, hemiGndKeys, weights)
  blendColors(cDir, dirKeys, weights)
  blendColors(cAccent, accentKeys, weights)

  scene.fog.color.copy(cFog)
  ;(scene.background).copy(cFog)
  let fogDen = 0
  for (let i = 0; i < WORLD_COUNT; i++) fogDen += weights[i] * fogDenKeys[i]
  scene.fog.density = fogDen

  hemi.color.copy(cHemiSky)
  hemi.groundColor.copy(cHemiGnd)
  let hemiInt = 0
  for (let i = 0; i < WORLD_COUNT; i++) hemiInt += weights[i] * hemiIntKeys[i]
  hemi.intensity = hemiInt
  dir.color.copy(cDir)
  let dirInt = 0
  for (let i = 0; i < WORLD_COUNT; i++) dirInt += weights[i] * dirIntKeys[i]
  dir.intensity = dirInt
  dir.position.set(trainX - 60, 150, 90)
  dir.target.position.set(trainX, 0, 0)
  dir.target.updateMatrixWorld()

  groundMat.color.copy(cGround)
  groundMat.opacity = 1 - weights[4] * 0.93
  railMat.emissive.copy(cAccent).multiplyScalar(0.3)
  railMat.emissiveIntensity = 0.5 + weights[4] * 1.2 + weights[3] * 0.7
  // in the final world the physical track dissolves into stardust light
  const trackFade = 1 - weights[4] * 0.9
  railMat.opacity = trackFade
  sleeperMat.opacity = trackFade

  // ---- worlds ----
  env.dt = dt
  env.t = t
  env.trainX = trainX
  for (let i = 0; i < worlds.length; i++) {
    worlds[i].applyWeight(weights[i], t, dt, env)
  }

  // ---- train ----
  train.update(dt, t, trainSpeed, weights, cAccent, motionScale)

  // ---- stars ----
  starMat.opacity = (0.08 + weights[4] * 0.92) * (0.9 + Math.sin(t * 1.7) * 0.1)

  // ---- morph FX ----
  if (rippleT < 1.4) {
    rippleT += dt
    const k = clamp(rippleT / 1.3, 0, 1)
    const ease = 1 - Math.pow(1 - k, 3)
    ripple.scale.setScalar(4 + ease * 120)
    ringMat.opacity = (1 - k) * 0.5 * motionScale + (1 - k) * 0.2
    ripple.quaternion.copy(camera.quaternion)
    if (k >= 1) { ripple.visible = false; rippleT = 1e9 }
  }
  if (burstT < 1.5) {
    burstT += dt
    const k = clamp(burstT / 1.4, 0, 1)
    for (let i = 0; i < burstN; i++) {
      burstPos[i * 3] += burstVel[i * 3] * dt
      burstPos[i * 3 + 1] += burstVel[i * 3 + 1] * dt
      burstPos[i * 3 + 2] += burstVel[i * 3 + 2] * dt
      burstVel[i * 3] *= 1 - 1.4 * dt
      burstVel[i * 3 + 1] -= 14 * dt
      burstVel[i * 3 + 2] *= 1 - 1.4 * dt
    }
    burstGeo.attributes.position.needsUpdate = true
    burstMat.opacity = (1 - k) * 0.85
    if (k >= 1) { burst.visible = false; burstT = 1e9 }
  }

  // ---- camera: one continuous take ----
  mouse.sx = damp(mouse.sx, mouse.x, 3, dt)
  mouse.sy = damp(mouse.sy, mouse.y, 3, dt)
  const trainY = train.group.position.y
  const orbit = Math.sin(t * 0.06) * 0.1 + Math.sin(pSmooth * 5.2) * 0.07 + weights[3] * 0.12
  const bx = -29, bz = 26
  camOffset.set(
    bx * Math.cos(orbit) - bz * Math.sin(orbit) + mouse.sx * 4,
    13 + mouse.sy * -4 + Math.sin(t * 0.5) * 0.6 * motionScale + trainY * 0.55,
    bz * Math.cos(orbit) + bx * Math.sin(orbit) + mouse.sx * 2.5,
  )
  const shake = (0.25 + flare * 1.4 + weights[1] * 0.35) * motionScale
  camera.position.set(
    trainX + camOffset.x + Math.sin(t * 13.7) * shake * 0.5,
    camOffset.y + Math.sin(t * 17.3) * shake * 0.4,
    camOffset.z + Math.sin(t * 11.1) * shake * 0.3,
  )
  lookTarget.set(
    trainX + 16 + mouse.sx * 5,
    6.5 + trainY * 0.35 + mouse.sy * -2.5,
    0,
  )
  camera.lookAt(lookTarget)
  env.camPos.copy(camera.position)

  const targetFov = 46 + weights[4] * 9 + flare * 5
  if (Math.abs(camera.fov - targetFov) > 0.02) {
    camera.fov = damp(camera.fov, targetFov, 4, dt)
    camera.updateProjectionMatrix()
  }

  // ---- post fx blend ----
  let bStr = 0, bThr = 0
  for (let i = 0; i < WORLD_COUNT; i++) {
    bStr += weights[i] * bloomStrKeys[i]
    bThr += weights[i] * bloomThrKeys[i]
  }
  bloom.strength = bStr + flare * 0.85
  bloom.threshold = bThr
  renderer.toneMappingExposure = 1.05 + flare * 0.22 + weights[4] * 0.08
  cinePass.uniforms.uTime.value = t
  cinePass.uniforms.uGrain.value = 0.028 + flare * 0.02

  // ---- HUD ----
  els.fill.style.width = `${(pSmooth * 100).toFixed(2)}%`
  let dom = 0
  for (let i = 1; i < WORLD_COUNT; i++) if (weights[i] > weights[dom]) dom = i
  const showChapter = weights[dom] > 0.55 && pSmooth < 0.985
  if (showChapter && dom !== shownChapter) {
    shownChapter = dom
    const d = worlds[dom].def
    els.chNum.textContent = d.chapter
    els.chName.textContent = d.name
    els.chEn.textContent = d.en
    els.chapter.classList.add('show')
  } else if (!showChapter && shownChapter !== -1) {
    shownChapter = -1
    els.chapter.classList.remove('show')
  }
  if (shownChapter >= 0) {
    const acc = palettes[shownChapter].accent
    if (acc !== shownAccent) {
      shownAccent = acc
      document.documentElement.style.setProperty('--accent', acc)
    }
  }
  for (let i = 0; i < WORLD_COUNT; i++) {
    tickEls[i].classList.toggle('on', showChapter && i === dom)
    els.labels[i].classList.toggle('cur', showChapter && i === dom)
  }
  els.intro.classList.toggle('hidden', pSmooth > 0.012)
  els.endcard.classList.toggle('show', pSmooth > 0.988)

  composer.render()
}

// kick off
frame()
setTimeout(() => els.fade.classList.add('gone'), 250)