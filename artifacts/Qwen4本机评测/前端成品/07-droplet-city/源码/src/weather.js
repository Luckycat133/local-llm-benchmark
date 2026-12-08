import * as THREE from 'three'
import { clamp, damp, lerp, mulberry32, makeCloudTexture, makeDotTexture } from './utils.js'
import { DROPLET_R } from './droplet.js'
import { ISLAND_Y } from './city.js'

const RAIN_N = 1300
const SNOW_N = 700
const CLOUD_N = 9

const TARGETS = {
  clear: { cloud: 0.06, rain: 0, storm: 0, snow: 0 },
  rain: { cloud: 0.62, rain: 0.8, storm: 0.06, snow: 0 },
  storm: { cloud: 1.0, rain: 1.0, storm: 1.0, snow: 0 },
  snow: { cloud: 0.5, rain: 0, storm: 0, snow: 1.0 },
}

export function createWeather(scene) {
  const rng = mulberry32(9090909)

  /* ---------- rain (streak line segments) ---------- */
  const rainPos = new Float32Array(RAIN_N * 6)
  const rainVel = new Float32Array(RAIN_N)
  const rainGeo = new THREE.BufferGeometry()
  rainGeo.setAttribute('position', new THREE.BufferAttribute(rainPos, 3))
  const rainMat = new THREE.LineBasicMaterial({
    color: 0xa8cdee, transparent: true, opacity: 0, depthWrite: false,
  })
  const rain = new THREE.LineSegments(rainGeo, rainMat)
  rain.frustumCulled = false
  rain.visible = false
  scene.add(rain)

  function spawnDrop(i, anywhere) {
    const y0 = anywhere ? (ISLAND_Y + 1) + rng() * (DROPLET_R - 2 - ISLAND_Y) : 5.5 + rng() * 3
    const maxR2 = (DROPLET_R - 0.7) * (DROPLET_R - 0.7) - y0 * y0
    const maxR = maxR2 > 0 ? Math.sqrt(maxR2) : 0.5
    const a = rng() * Math.PI * 2
    const r = Math.sqrt(rng()) * maxR
    const x = Math.cos(a) * r, z = Math.sin(a) * r
    const v = 9 + rng() * 6
    rainVel[i] = v
    const j = i * 6
    rainPos[j] = x; rainPos[j + 1] = y0; rainPos[j + 2] = z
    rainPos[j + 3] = x; rainPos[j + 4] = y0 + 0.3; rainPos[j + 5] = z
  }
  for (let i = 0; i < RAIN_N; i++) spawnDrop(i, true)

  /* ---------- snow (points) ---------- */
  const snowPos = new Float32Array(SNOW_N * 3)
  const snowVel = new Float32Array(SNOW_N)
  const snowPhase = new Float32Array(SNOW_N)
  for (let i = 0; i < SNOW_N; i++) {
    snowPos[i * 3] = (rng() - 0.5) * 14
    snowPos[i * 3 + 1] = ISLAND_Y + rng() * 13
    snowPos[i * 3 + 2] = (rng() - 0.5) * 14
    snowVel[i] = 0.5 + rng() * 0.8
    snowPhase[i] = rng() * Math.PI * 2
  }
  const snowGeo = new THREE.BufferGeometry()
  snowGeo.setAttribute('position', new THREE.BufferAttribute(snowPos, 3))
  const snowMat = new THREE.PointsMaterial({
    map: makeDotTexture(), color: 0xffffff, size: 0.17,
    transparent: true, opacity: 0, depthWrite: false, sizeAttenuation: true,
  })
  const snow = new THREE.Points(snowGeo, snowMat)
  snow.frustumCulled = false
  snow.visible = false
  scene.add(snow)

  function spawnFlake(i) {
    const y0 = 5.5 + rng() * 3
    const maxR2 = (DROPLET_R - 0.7) * (DROPLET_R - 0.7) - y0 * y0
    const maxR = maxR2 > 0 ? Math.sqrt(maxR2) : 0.5
    const a = rng() * Math.PI * 2
    const r = Math.sqrt(rng()) * maxR
    snowPos[i * 3] = Math.cos(a) * r
    snowPos[i * 3 + 1] = y0
    snowPos[i * 3 + 2] = Math.sin(a) * r
  }

  /* ---------- clouds (sprites inside the droplet top) ---------- */
  const cloudTex = makeCloudTexture(rng)
  const clouds = []
  for (let i = 0; i < CLOUD_N; i++) {
    const m = new THREE.SpriteMaterial({
      map: cloudTex, transparent: true, opacity: 0, depthWrite: false,
      color: 0xffffff, rotation: rng() * Math.PI * 2,
    })
    const s = new THREE.Sprite(m)
    const y = 3.6 + rng() * 3.2
    const maxR = Math.sqrt(Math.max((DROPLET_R - 1.2) ** 2 - y * y, 1))
    const a = rng() * Math.PI * 2
    const r = rng() * maxR * 0.85
    s.position.set(Math.cos(a) * r, y, Math.sin(a) * r)
    const sc = 3.2 + rng() * 2.6
    s.scale.set(sc, sc * 0.5, 1)
    s.userData = { orbitA: a, orbitR: r, orbitY: y, speed: (0.02 + rng() * 0.04) * (rng() < 0.5 ? 1 : -1) }
    scene.add(s)
    clouds.push(s)
  }
  const CLOUD_WHITE = new THREE.Color(0xf2f6fb)
  const CLOUD_GRAY = new THREE.Color(0x8a97a6)
  const CLOUD_STORM = new THREE.Color(0x39414d)
  const cloudCol = new THREE.Color()

  /* ---------- lightning ---------- */
  const boltPts = 14
  const boltGeo = new THREE.BufferGeometry()
  boltGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(boltPts * 3), 3))
  const boltMat = new THREE.LineBasicMaterial({
    color: 0xeaf4ff, transparent: true, opacity: 0,
    blending: THREE.AdditiveBlending, depthWrite: false,
  })
  const bolt = new THREE.Line(boltGeo, boltMat)
  bolt.frustumCulled = false
  bolt.visible = false
  scene.add(bolt)

  const boltLight = new THREE.PointLight(0xcfe0ff, 0, 34, 1.5)
  boltLight.position.set(0, 1, 0)
  scene.add(boltLight)

  let strikeTimer = 2 + rng() * 3
  let boltTimer = 0
  let flashVal = 0

  function makeStrike() {
    const arr = boltGeo.attributes.position.array
    const a = rng() * Math.PI * 2
    const topR = rng() * 3
    let x = Math.cos(a) * topR, z = Math.sin(a) * topR, y = 7.5
    const endX = x + (rng() - 0.5) * 4, endZ = z + (rng() - 0.5) * 4
    for (let i = 0; i < boltPts; i++) {
      const t = i / (boltPts - 1)
      arr[i * 3] = lerp(x, endX, t) + (rng() - 0.5) * 1.1 * (1 - t * 0.6)
      arr[i * 3 + 1] = lerp(y, ISLAND_Y + 0.4, t)
      arr[i * 3 + 2] = lerp(z, endZ, t) + (rng() - 0.5) * 1.1 * (1 - t * 0.6)
    }
    boltGeo.attributes.position.needsUpdate = true
    boltLight.position.set(endX * 0.6, 0.5, endZ * 0.6)
    bolt.visible = true
    boltTimer = 0.22
  }

  /* ---------- shared weather state (mutated in place) ---------- */
  const w = {
    target: 'clear',
    cloud: 0.06, rain: 0, stormMix: 0, snow: 0, wind: 0,
  }

  function update(simTime, dt, flashState) {
    const tgt = TARGETS[w.target] || TARGETS.clear
    w.cloud = damp(w.cloud, tgt.cloud, 0.7, dt)
    w.rain = damp(w.rain, tgt.rain, 0.9, dt)
    w.stormMix = damp(w.stormMix, tgt.storm, 0.55, dt)
    w.snow = damp(w.snow, tgt.snow, 0.8, dt)
    w.wind = w.rain * 0.7 + w.stormMix * 1.5

    /* rain */
    const rainActive = Math.floor(w.rain * RAIN_N)
    rain.visible = rainActive > 2
    if (rain.visible) {
      rainMat.opacity = 0.15 + w.rain * 0.4
      rainMat.color.setHex(0xa8cdee).lerp(CLOUD_STORM, w.stormMix * 0.5)
      const drift = w.wind * 0.55
      for (let i = 0; i < rainActive; i++) {
        const j = i * 6
        const dy = rainVel[i] * dt
        rainPos[j + 1] -= dy
        rainPos[j + 4] -= dy
        rainPos[j] += drift * dt
        rainPos[j + 3] += drift * dt
        if (rainPos[j + 1] < ISLAND_Y + 0.05 ||
            rainPos[j] * rainPos[j] + rainPos[j + 1] * rainPos[j + 1] + rainPos[j + 2] * rainPos[j + 2] > (DROPLET_R - 0.35) ** 2) {
          spawnDrop(i, false)
        } else {
          /* keep streak tail just above head */
          rainPos[j + 3] = rainPos[j] - drift * 0.02
          rainPos[j + 4] = rainPos[j + 1] + 0.26 + rainVel[i] * 0.012
          rainPos[j + 5] = rainPos[j + 2]
        }
      }
      rainGeo.attributes.position.needsUpdate = true
      rainGeo.setDrawRange(0, rainActive * 2)
    }

    /* snow */
    const snowActive = Math.floor(w.snow * SNOW_N)
    snow.visible = snowActive > 2
    if (snow.visible) {
      snowMat.opacity = 0.35 + w.snow * 0.5
      for (let i = 0; i < snowActive; i++) {
        snowPos[i * 3 + 1] -= snowVel[i] * dt
        snowPos[i * 3] += Math.sin(simTime * 1.4 + snowPhase[i]) * 0.25 * dt
        snowPos[i * 3 + 2] += Math.cos(simTime * 1.1 + snowPhase[i]) * 0.25 * dt
        const r2 = snowPos[i * 3] ** 2 + snowPos[i * 3 + 1] ** 2 + snowPos[i * 3 + 2] ** 2
        if (snowPos[i * 3 + 1] < ISLAND_Y + 0.05 || r2 > (DROPLET_R - 0.35) ** 2) spawnFlake(i)
      }
      snowGeo.attributes.position.needsUpdate = true
      snowGeo.setDrawRange(0, snowActive)
    }

    /* clouds */
    const cloudOpacity = clamp(w.cloud * 0.85, 0, 0.9)
    cloudCol.copy(CLOUD_WHITE).lerp(CLOUD_GRAY, clamp(w.cloud, 0, 1))
    cloudCol.lerp(CLOUD_STORM, w.stormMix)
    for (const c of clouds) {
      const u = c.userData
      u.orbitA += u.speed * dt * (1 + w.wind * 0.6)
      c.position.x = Math.cos(u.orbitA) * u.orbitR
      c.position.z = Math.sin(u.orbitA) * u.orbitR
      c.material.opacity = damp(c.material.opacity, cloudOpacity, 1.2, dt)
      c.material.color.copy(cloudCol)
      c.visible = c.material.opacity > 0.01
    }

    /* lightning — only in real storms, driven by simulation time */
    if (w.stormMix > 0.55) {
      strikeTimer -= dt
      if (strikeTimer <= 0) {
        makeStrike()
        strikeTimer = 1.6 + rng() * 4.2
      }
    } else {
      strikeTimer = Math.max(strikeTimer, 1.5)
    }

    if (boltTimer > 0) {
      boltTimer -= dt
      const env = clamp(boltTimer / 0.22, 0, 1)
      const flicker = (Math.sin(boltTimer * 90) > -0.2) ? 1 : 0.15
      boltMat.opacity = env * flicker
      boltLight.intensity = env * flicker * 90
      flashVal = env * flicker
      if (boltTimer <= 0) { bolt.visible = false; boltLight.intensity = 0; flashVal = 0 }
    } else {
      flashVal = 0
    }
    flashState.flash = damp(flashState.flash, flashVal, 18, dt)
  }

  /* instant-snap helpers (deep-link / warm-start support) */
  function snap() {
    const tgt = TARGETS[w.target] || TARGETS.clear
    w.cloud = tgt.cloud; w.rain = tgt.rain
    w.stormMix = tgt.storm; w.snow = tgt.snow
  }
  function forceStrike(t) { strikeTimer = t }

  return { update, w, snap, forceStrike, get flash() { return flashVal } }
}