import './style.css'
import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js'
import { createSky } from './sky.js'
import { createDroplet } from './droplet.js'
import { createCity } from './city.js'
import { createWeather } from './weather.js'
import { bindUI } from './ui.js'
import { clamp } from './utils.js'

/* ---------------- renderer / camera ---------------- */
const canvas = document.getElementById('scene')
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true })
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
renderer.setSize(window.innerWidth, window.innerHeight)
renderer.toneMapping = THREE.ACESFilmicToneMapping
renderer.toneMappingExposure = 1.08

const scene = new THREE.Scene()

const camera = new THREE.PerspectiveCamera(48, window.innerWidth / window.innerHeight, 0.1, 500)
camera.position.set(16, 8, 26)

const controls = new OrbitControls(camera, canvas)
controls.target.set(0, -2.4, 0)
controls.enableDamping = true
controls.dampingFactor = 0.06
controls.minDistance = 12.5
controls.maxDistance = 80
controls.maxPolarAngle = Math.PI * 0.9
controls.minPolarAngle = Math.PI * 0.08
controls.autoRotateSpeed = 0.55
controls.update()

/* neutral studio environment so glass & metal have something to reflect */
const pmrem = new THREE.PMREMGenerator(renderer)
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture
scene.environmentIntensity = 0.65
pmrem.dispose()

/* ---------------- shared state ---------------- */
const state = {
  timeScale: 8,        // 0 = frozen
  dayAuto: true,
  dayHours: 8.5,       // start in the morning
  growth: 0,           // 0..1 city construction progress
  simTime: 0,          // accumulated simulation seconds
  autoRotate: true,
  flash: { flash: 0 }, // lightning flash envelope (shared with sky)
}

const GROWTH_SECONDS = 150   // sim-seconds for a full build
const DAY_SECONDS = 180      // sim-seconds per full day-night cycle

/* ---------------- world ---------------- */
let realTime = 0
const sky = createSky(scene)
const droplet = createDroplet(scene)
const city = createCity(scene)
const weather = createWeather(scene)

/* deep-link params, handy for sharing/testing: ?hour=21&weather=storm&growth=.9&speed=30 */
const q = new URLSearchParams(location.search)
if (q.has('hour')) {
  state.dayHours = clamp(parseFloat(q.get('hour')) || 0, 0, 23.99)
  state.dayAuto = false
}
if (q.has('speed')) state.timeScale = clamp(parseFloat(q.get('speed')) || 0, 0, 60)
if (q.has('growth')) state.growth = clamp(parseFloat(q.get('growth')) || 0, 0, 1)
if (q.has('autorotate') === false || q.get('autorotate') === '0') state.autoRotate = false
const qWeather = q.get('weather')
if (qWeather && ['clear', 'rain', 'storm', 'snow'].includes(qWeather)) {
  weather.w.target = qWeather
  for (const b of document.querySelectorAll('#weather-row button')) {
    b.classList.toggle('active', b.dataset.weather === qWeather)
  }
}

const ui = bindUI(state, {
  setWeather: (name) => { weather.w.target = name },
})

/* deterministic warm-start for shareable/tested states: ?warm=8&strike=7.6 */
const qWarm = parseFloat(q.get('warm') || '0')
if (q.get('snap')) weather.snap()
const qStrike = parseFloat(q.get('strike') || '0')
if (!Number.isNaN(qStrike) && q.has('strike')) weather.forceStrike(qStrike)
if (qWarm > 0) {
  const step = 1 / 60
  const n = Math.min(Math.floor(qWarm / step), 3600)
  for (let i = 0; i < n; i++) {
    state.simTime += step
    if (state.dayAuto) state.dayHours = (state.dayHours + step * (24 / DAY_SECONDS)) % 24
    state.growth = clamp(state.growth + step / GROWTH_SECONDS, 0, 1)
    const so = sky.update(state.dayHours, weather.w, state.flash, step)
    weather.update(state.simTime, step, state.flash)
    city.update(state.simTime, step, state.growth, so.nightFactor, weather.w.stormMix)
    realTime += step
    droplet.update(realTime, step, weather.w.stormMix)
  }
}

/* ---------------- loop ---------------- */
let lastNow = performance.now()
let firstFrame = true

function tick() {
  requestAnimationFrame(tick)

  const now = performance.now()
  const dt = Math.min((now - lastNow) / 1000, 0.05)
  lastNow = now
  realTime += dt
  const simDt = dt * state.timeScale
  state.simTime += simDt

  /* day-night auto cycle */
  if (state.dayAuto) {
    state.dayHours = (state.dayHours + simDt * (24 / DAY_SECONDS)) % 24
  }
  /* city growth */
  state.growth = clamp(state.growth + simDt / GROWTH_SECONDS, 0, 1)

  /* modules */
  const skyOut = sky.update(state.dayHours, weather.w, state.flash, dt)
  weather.update(state.simTime, simDt, state.flash)
  city.update(state.simTime, simDt, state.growth, skyOut.nightFactor, weather.w.stormMix)
  droplet.update(realTime, dt, weather.w.stormMix)

  controls.autoRotate = state.autoRotate
  controls.update()

  renderer.render(scene, camera)
  ui.updateHUD()

  if (firstFrame) {
    firstFrame = false
    const el = document.getElementById('loading')
    setTimeout(() => el.classList.add('hidden'), 250)
    setTimeout(() => el.remove(), 1600)
  }
}
tick()

/* ---------------- resize ---------------- */
window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight
  camera.updateProjectionMatrix()
  renderer.setSize(window.innerWidth, window.innerHeight)
})