import * as THREE from 'three'
import { clamp, lerp, smoothstep, mulberry32, makeGlowTexture } from './utils.js'

const ORBIT_R = 95
const TILT = 0.42

/**
 * Sun / moon / stars / sky-color / fog / global lights.
 * update(hours, weather, state) — state.flash is a 0..1 lightning flash value.
 */
export function createSky(scene) {
  const rng = mulberry32(20261209)

  /* --- lights --- */
  const sunLight = new THREE.DirectionalLight(0xfff2d8, 2.6)
  const moonLight = new THREE.DirectionalLight(0x9db8ff, 0.0)
  const hemi = new THREE.HemisphereLight(0xbdd7ff, 0x4a3b28, 0.55)
  scene.add(sunLight, moonLight, hemi)

  /* --- stars --- */
  const starGeo = new THREE.BufferGeometry()
  const N = 900
  const pos = new Float32Array(N * 3)
  for (let i = 0; i < N; i++) {
    const u = rng() * 2 - 1
    const th = rng() * Math.PI * 2
    const s = Math.sqrt(1 - u * u)
    const r = 110 + rng() * 40
    pos[i * 3] = Math.cos(th) * s * r
    pos[i * 3 + 1] = Math.abs(u) * r * (rng() < 0.85 ? 1 : -0.4)
    pos[i * 3 + 2] = Math.sin(th) * s * r
  }
  starGeo.setAttribute('position', new THREE.BufferAttribute(pos, 3))
  const starMat = new THREE.PointsMaterial({
    color: 0xcfe0ff, size: 0.55, sizeAttenuation: true,
    transparent: true, opacity: 0, depthWrite: false,
  })
  const stars = new THREE.Points(starGeo, starMat)
  scene.add(stars)

  /* --- sun & moon sprites --- */
  const sunMat = new THREE.SpriteMaterial({
    map: makeGlowTexture('rgba(255,236,190,1)'),
    color: 0xffe9b8, transparent: true, depthWrite: false,
    blending: THREE.AdditiveBlending,
  })
  const sunSprite = new THREE.Sprite(sunMat)
  sunSprite.scale.setScalar(26)
  scene.add(sunSprite)

  const moonMat = new THREE.SpriteMaterial({
    map: makeGlowTexture('rgba(214,228,255,1)'),
    color: 0xd8e4ff, transparent: true, depthWrite: false,
    blending: THREE.AdditiveBlending,
  })
  const moonSprite = new THREE.Sprite(moonMat)
  moonSprite.scale.setScalar(14)
  scene.add(moonSprite)

  /* --- palette --- */
  const COL_NIGHT = new THREE.Color(0x04060f)
  const COL_DAY = new THREE.Color(0x6fa8d8)
  const COL_DUSK = new THREE.Color(0xc96a35)
  const COL_STORM = new THREE.Color(0x22282f)
  const COL_RAIN = new THREE.Color(0x46525e)
  const bg = new THREE.Color()
  const tmp = new THREE.Color()

  scene.fog = new THREE.FogExp2(0x04060f, 0.004)
  scene.background = bg

  const out = { nightFactor: 0, dayFactor: 1, sunAlt: 1 }

  function orbitPos(angle, radius) {
    return new THREE.Vector3(
      Math.cos(angle) * radius,
      Math.sin(angle) * radius * Math.cos(TILT),
      Math.sin(angle) * radius * Math.sin(TILT),
    )
  }

  function update(hours, weather, state, dt) {
    const a = (hours / 24) * Math.PI * 2 - Math.PI / 2
    const sunP = orbitPos(a, ORBIT_R)
    const alt = sunP.y / ORBIT_R
    out.sunAlt = alt

    const dayF = smoothstep(-0.02, 0.24, alt)
    const nightF = smoothstep(0.10, -0.08, alt)
    const duskF = Math.exp(-Math.pow(alt / 0.2, 2))
    out.dayFactor = dayF
    out.nightFactor = nightF

    sunLight.position.copy(sunP).multiplyScalar(0.34)
    sunLight.intensity = 2.8 * dayF * (1 - weather.cloud * 0.75)
    sunLight.color.setHex(0xffe8c4).lerp(tmp.setHex(0xff9a4d), duskF * 0.8)

    const moonP = orbitPos(a + Math.PI, ORBIT_R)
    moonLight.position.copy(moonP).multiplyScalar(0.34)
    moonLight.intensity = 0.5 * nightF * (1 - weather.cloud * 0.6)

    hemi.intensity = lerp(0.18, 0.78, dayF) * (1 - weather.cloud * 0.35) + state.flash * 1.0
    hemi.color.setHex(0xbdd7ff).lerp(tmp.setHex(0x5a6c88), weather.cloud * 0.7)

    /* sky color */
    bg.copy(COL_NIGHT).lerp(COL_DAY, dayF)
    bg.lerp(COL_DUSK, duskF * 0.55 * (1 - weather.cloud * 0.8))
    tmp.copy(COL_RAIN).lerp(COL_STORM, weather.stormMix)
    bg.lerp(tmp, clamp(weather.cloud * 0.85, 0, 0.9))
    if (state.flash > 0.01) bg.lerp(tmp.setRGB(0.85, 0.9, 1), state.flash * 0.3)

    scene.fog.color.copy(bg).multiplyScalar(0.92)
    scene.fog.density = 0.002 + weather.rain * 0.006 + weather.stormMix * 0.006 + weather.snow * 0.004

    /* sprites */
    sunSprite.position.copy(sunP)
    sunSprite.material.opacity = clamp(dayF + duskF * 0.8, 0, 1) * (1 - weather.cloud * 0.85)
    moonSprite.position.copy(moonP)
    moonSprite.material.opacity = nightF * (1 - weather.cloud * 0.8)

    starMat.opacity = nightF * (1 - weather.cloud * 0.9)
    stars.rotation.y += dt * 0.004

    return out
  }

  return { update, sunLight, moonLight, hemi, stars }
}