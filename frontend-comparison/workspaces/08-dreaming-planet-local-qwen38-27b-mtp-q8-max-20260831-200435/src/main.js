import * as THREE from 'three'
import './style.css'
import { AWAKE, DREAMS, ALL } from './dreams.js'
import { Planet } from './planet.js'
import { Sky } from './sky.js'
import { buildCreatures } from './creatures.js'
import { AudioEngine } from './audio.js'

// ---------- 把梦境定义里的颜色字符串转成 THREE.Color ----------
for (const d of ALL) {
  d.planet.colA = new THREE.Color(d.planet.colA)
  d.planet.colB = new THREE.Color(d.planet.colB)
  d.planet.colC = new THREE.Color(d.planet.colC)
  d.planet.atmo = new THREE.Color(d.planet.atmo)
  d.sky.top = new THREE.Color(d.sky.top)
  d.sky.bottom = new THREE.Color(d.sky.bottom)
  d.sky.nebula = new THREE.Color(d.sky.nebula)
  d.sky.aurora = new THREE.Color(d.sky.aurora)
  d.sky.starColor = new THREE.Color(d.sky.starColor)
  d.dust.color = new THREE.Color(d.dust.color)
}

// ---------- 场景 ----------
const canvas = document.getElementById('scene')
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true })
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
renderer.setSize(window.innerWidth, window.innerHeight)

const scene = new THREE.Scene()
const camera = new THREE.PerspectiveCamera(45, window.innerWidth / window.innerHeight, 0.1, 400)

const planet = new Planet(scene)
const sky = new Sky(scene)
const creatures = buildCreatures(scene)
const audio = new AudioEngine()

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight
  camera.updateProjectionMatrix()
  renderer.setSize(window.innerWidth, window.innerHeight)
})

// ---------- 梦境状态机 ----------
let fromDream = AWAKE
let toDream = AWAKE
let blend = 1
let transitionDur = 3.4
let mode = 'awake'            // 'awake' | 'dreaming'
let pressure = 0
let dreamT = 0
let dreamDur = 30
let dreamCount = 0
let lastDreamId = null

const mouse = { x: 0, y: 0 }
let energy = 0
let lastMoveT = 0
const lightTarget = new THREE.Vector3(0.4, 0.3, 1).normalize()

const ease = (x) => x * x * (3 - 2 * x)
const lerp = (a, b, t) => a + (b - a) * t

// 视觉状态（复用的插值结果）
const vis = {
  planet: {
    modeA: 0, modeB: 0, blend: 1,
    colA: new THREE.Color(), colB: new THREE.Color(), colC: new THREE.Color(),
    atmo: new THREE.Color(), atmoI: 0, spin: 0,
  },
  sky: {
    top: new THREE.Color(), bottom: new THREE.Color(),
    nebula: new THREE.Color(), aurora: new THREE.Color(), starColor: new THREE.Color(),
    nebulaI: 0, auroraI: 0, stars: 0, ring: 0, moon: 0,
  },
  dust: { color: new THREE.Color(), size: 1, speed: 0.1, rise: 0, opacity: 0 },
  lightDir: new THREE.Vector3(0.4, 0.3, 1).normalize(),
}

function computeVis(a, b, t) {
  const P = a.planet, Q = b.planet
  const p = vis.planet
  p.modeA = P.mode; p.modeB = Q.mode; p.blend = t
  p.colA.copy(P.colA).lerp(Q.colA, t)
  p.colB.copy(P.colB).lerp(Q.colB, t)
  p.colC.copy(P.colC).lerp(Q.colC, t)
  p.atmo.copy(P.atmo).lerp(Q.atmo, t)
  p.atmoI = lerp(P.atmoI, Q.atmoI, t)
  p.spin = lerp(P.spin, Q.spin, t)

  const A = a.sky, B = b.sky
  const s = vis.sky
  s.top.copy(A.top).lerp(B.top, t)
  s.bottom.copy(A.bottom).lerp(B.bottom, t)
  s.nebula.copy(A.nebula).lerp(B.nebula, t)
  s.aurora.copy(A.aurora).lerp(B.aurora, t)
  s.starColor.copy(A.starColor).lerp(B.starColor, t)
  s.nebulaI = lerp(A.nebulaI, B.nebulaI, t)
  s.auroraI = lerp(A.auroraI, B.auroraI, t)
  s.stars = lerp(A.stars, B.stars, t)
  s.ring = lerp(A.ring, B.ring, t)
  s.moon = lerp(A.moon, B.moon, t)

  const D1 = a.dust, D2 = b.dust
  const du = vis.dust
  du.color.copy(D1.color).lerp(D2.color, t)
  du.size = lerp(D1.size, D2.size, t)
  du.speed = lerp(D1.speed, D2.speed, t)
  du.rise = lerp(D1.rise, D2.rise, t)
  du.opacity = lerp(D1.opacity, D2.opacity, t)
}

// ---------- UI ----------
const $ = (id) => document.getElementById(id)
const stateLine = $('state-line')
const dreamDesc = $('dream-desc')
const depthBar = $('depth-bar')
const depthLabel = $('depth-label')
const sessionLabel = $('session-label')
const announceEl = $('dream-announce')
const audioHint = $('audio-hint')

function announce(name) {
  announceEl.textContent = name
  announceEl.classList.remove('show')
  void announceEl.offsetWidth
  announceEl.classList.add('show')
}

// 梦境种子按钮
const seedRow = $('seed-row')
for (const d of DREAMS) {
  const btn = document.createElement('button')
  btn.className = 'seed'
  btn.dataset.id = d.id
  btn.innerHTML = `<i style="background:${d.seedColor}"></i>${d.seed}`
  btn.title = d.tagline
  btn.addEventListener('click', () => selectDream(d))
  seedRow.appendChild(btn)
}
$('wake-btn').addEventListener('click', () => selectDream(AWAKE))

function updateSeedButtons() {
  for (const b of seedRow.children) {
    b.classList.toggle('active', b.dataset.id === toDream.id && blend >= 1 && mode === 'dreaming')
  }
}

function startDream(target, opts = {}) {
  if (blend < 1) fromDream = toDream   // 过渡中途改梦：以当前目标为起点
  else fromDream = toDream
  toDream = target
  blend = 0
  transitionDur = opts.dur ?? 3.4
  mode = target === AWAKE ? 'awake' : 'dreaming'
  pressure = 0
  dreamT = 0
  dreamDur = opts.dur ?? (22 + Math.random() * 18)
  if (target !== AWAKE) {
    dreamCount++
    lastDreamId = target.id
    announce(target.name)
  }
  audio.setDream(target, transitionDur)
  updateSeedButtons()
}

function pickAutoDream() {
  const bias = mouse.x * 0.5 + 0.5
  let idx = Math.floor(((bias * 0.9 + Math.random() * 0.5) * DREAMS.length) % DREAMS.length)
  let d = DREAMS[idx]
  if (d.id === lastDreamId) d = DREAMS[(idx + 2) % DREAMS.length]
  return d
}

function selectDream(d) {
  if (d === toDream && blend >= 1) return
  startDream(d)
}

// ---------- 输入 ----------
let downPos = null
window.addEventListener('pointermove', (e) => {
  const nx = (e.clientX / window.innerWidth) * 2 - 1
  const ny = -((e.clientY / window.innerHeight) * 2 - 1)
  const dx = nx - mouse.x, dy = ny - mouse.y
  energy = Math.min(2, energy + Math.hypot(dx, dy) * 14)
  mouse.x = nx
  mouse.y = ny
  lastMoveT = tNow
})
window.addEventListener('pointerdown', (e) => {
  downPos = { x: e.clientX, y: e.clientY }
  audio.start()
  if (audioHint) audioHint.classList.add('hide')
})
window.addEventListener('pointerup', (e) => {
  if (!downPos) return
  const moved = Math.hypot(e.clientX - downPos.x, e.clientY - downPos.y)
  downPos = null
  if (moved > 8 || e.target !== canvas) return
  // 点击星球 → 随机入梦
  const ndc = new THREE.Vector2(
    (e.clientX / window.innerWidth) * 2 - 1,
    -((e.clientY / window.innerHeight) * 2 - 1)
  )
  const ray = new THREE.Raycaster()
  ray.setFromCamera(ndc, camera)
  if (ray.intersectObject(planet.mesh, false).length) {
    const pool = DREAMS.filter(d => d.id !== toDream.id)
    selectDream(pool[Math.floor(Math.random() * pool.length)])
  }
})
window.addEventListener('keydown', (e) => {
  audio.start()
  if (audioHint) audioHint.classList.add('hide')
  const n = parseInt(e.key, 10)
  if (n >= 1 && n <= DREAMS.length) selectDream(DREAMS[n - 1])
  if (e.key === 'w' || e.key === 'W') selectDream(AWAKE)
})

// ---------- 主循环 ----------
const clock = new THREE.Clock()
let t = 0
let tNow = 0
let uiFrame = 0

function frame() {
  requestAnimationFrame(frame)
  const dt = Math.min(clock.getDelta(), 0.05)
  t += dt
  tNow = t

  // 能量衰减（鼠标活跃度）
  energy *= Math.exp(-dt * 2.0)

  // 梦境压力：停留时间 + 静止加速 + 鼠标刺激
  const idle = t - lastMoveT
  let rate = 0.016
  if (idle > 2.5) rate += 0.045
  rate *= 1 + Math.min(1.2, energy * 1.5)
  if (mode === 'awake') {
    pressure += rate * dt
    if (pressure >= 1) startDream(pickAutoDream())
  } else {
    dreamT += dt
    if (dreamT >= dreamDur) startDream(AWAKE, { dur: 2.6 })
  }

  // 过渡推进
  if (blend < 1) {
    blend = Math.min(1, blend + dt / transitionDur)
    if (blend >= 1) updateSeedButtons()
  }

  // 视觉插值
  computeVis(fromDream, toDream, ease(blend))
  lightTarget.set(mouse.x * 1.1, mouse.y * 0.8, 1).normalize()
  vis.lightDir.lerp(lightTarget, 1 - Math.exp(-dt * 3))

  planet.apply(vis, t)
  planet.update(t, dt, vis)
  sky.apply(vis, t)
  sky.updateDust(vis, t, dt)

  // 生物：过渡时交叉淡入淡出
  const e = ease(blend)
  const fadeOf = (key) => {
    if (fromDream === toDream) return key === toDream.creature ? 1 : 0
    if (key === toDream.creature) return e
    if (key === fromDream.creature) return 1 - e
    return 0
  }
  for (const [key, sys] of Object.entries(creatures)) {
    const f = fadeOf(key)
    sys.fade(f)
    if (f > 0.01) sys.update(t, dt)
  }

  // 相机：缓慢公转 + 鼠标视差
  const ca = t * 0.03 + mouse.x * 0.35
  camera.position.set(
    Math.sin(ca) * 7.0,
    0.7 + mouse.y * 1.1 + Math.sin(t * 0.09) * 0.25,
    Math.cos(ca) * 7.0
  )
  camera.lookAt(0, 0, 0)

  audio.tick()
  renderer.render(scene, camera)

  // UI（每 6 帧刷新一次）
  if (++uiFrame % 6 === 0) updateUI()
}

function updateUI() {
  const mins = Math.floor(t / 60)
  const secs = Math.floor(t % 60)
  sessionLabel.textContent = `漂浮 ${mins}:${String(secs).padStart(2, '0')}`

  if (blend < 1) {
    stateLine.textContent = toDream === AWAKE ? '正在醒来 …' : `入梦中 → ${toDream.name}`
    dreamDesc.textContent = '星球的表面正在被新的梦重写。'
  } else if (mode === 'awake') {
    stateLine.textContent = dreamCount ? `清醒 · 第 ${dreamCount} 次梦后` : '清醒 · 等待入梦'
    dreamDesc.textContent = AWAKE.tagline
  } else {
    stateLine.textContent = toDream.name
    dreamDesc.textContent = toDream.tagline
  }

  if (mode === 'awake' && blend >= 1) {
    depthBar.style.width = `${(pressure * 100).toFixed(1)}%`
    depthLabel.textContent = `梦境压力 ${Math.round(pressure * 100)}%`
  } else if (mode === 'dreaming' && blend >= 1) {
    const remain = Math.max(0, 1 - dreamT / dreamDur)
    depthBar.style.width = `${(remain * 100).toFixed(1)}%`
    depthLabel.textContent = `梦境余韵 ${Math.round(remain * 100)}%`
  } else {
    depthBar.style.width = '0%'
    depthLabel.textContent = '—'
  }
}

frame()
