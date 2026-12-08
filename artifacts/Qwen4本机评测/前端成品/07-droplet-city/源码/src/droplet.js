import * as THREE from 'three'
import { mulberry32, makeGlowTexture, makeDotTexture } from './utils.js'

export const DROPLET_R = 10

/**
 * The glass water droplet, its floating pedestal and interior dust motes.
 */
export function createDroplet(scene) {
  const rng = mulberry32(777)

  /* --- water sphere --- */
  const geo = new THREE.SphereGeometry(DROPLET_R, 96, 96)
  const mat = new THREE.MeshPhysicalMaterial({
    color: 0xeaf6ff,
    metalness: 0,
    roughness: 0.06,
    transmission: 1,
    thickness: 3.2,
    ior: 1.33,
    clearcoat: 1,
    clearcoatRoughness: 0.12,
    attenuationColor: new THREE.Color(0x9fd8e8),
    attenuationDistance: 14,
    specularIntensity: 1,
    envMapIntensity: 0.6,
    transparent: true,
    side: THREE.FrontSide,
    depthWrite: false,
  })
  const droplet = new THREE.Mesh(geo, mat)
  droplet.renderOrder = 10
  scene.add(droplet)

  /* faint inner rim so the sphere reads even against dark sky */
  const rimMat = new THREE.MeshBasicMaterial({
    color: 0x8fd0ff, transparent: true, opacity: 0.05,
    side: THREE.BackSide, blending: THREE.AdditiveBlending, depthWrite: false,
  })
  const rim = new THREE.Mesh(new THREE.SphereGeometry(DROPLET_R * 0.995, 48, 48), rimMat)
  rim.renderOrder = 9
  scene.add(rim)

  /* --- pedestal: glowing holo ring under the droplet --- */
  const pedestal = new THREE.Group()
  pedestal.position.y = -12.4
  scene.add(pedestal)

  const ringMat = new THREE.MeshStandardMaterial({
    color: 0x0a2233, emissive: 0x35d6ff, emissiveIntensity: 2.2,
    roughness: 0.4, metalness: 0.6,
  })
  const ring = new THREE.Mesh(new THREE.TorusGeometry(5.4, 0.1, 12, 96), ringMat)
  ring.rotation.x = Math.PI / 2
  pedestal.add(ring)

  const ring2 = new THREE.Mesh(new THREE.TorusGeometry(6.3, 0.035, 8, 96), ringMat.clone())
  ring2.material.emissiveIntensity = 1.1
  ring2.rotation.x = Math.PI / 2
  pedestal.add(ring2)

  const glowTex = makeGlowTexture('rgba(90,210,255,0.9)')
  const baseGlow = new THREE.Mesh(
    new THREE.PlaneGeometry(20, 20),
    new THREE.MeshBasicMaterial({
      map: glowTex, transparent: true, opacity: 0.5,
      blending: THREE.AdditiveBlending, depthWrite: false,
    }),
  )
  baseGlow.rotation.x = -Math.PI / 2
  baseGlow.position.y = 0.15
  pedestal.add(baseGlow)

  const pedLight = new THREE.PointLight(0x49c8ff, 14, 26, 1.8)
  pedLight.position.set(0, -11.4, 0)
  scene.add(pedLight)

  /* --- interior dust motes --- */
  const N = 260
  const dPos = new Float32Array(N * 3)
  for (let i = 0; i < N; i++) {
    const u = rng() * 2 - 1
    const th = rng() * Math.PI * 2
    const s = Math.sqrt(1 - u * u)
    const r = 2 + rng() * 7.2
    dPos[i * 3] = Math.cos(th) * s * r
    dPos[i * 3 + 1] = u * r * 0.8
    dPos[i * 3 + 2] = Math.sin(th) * s * r
  }
  const dGeo = new THREE.BufferGeometry()
  dGeo.setAttribute('position', new THREE.BufferAttribute(dPos, 3))
  const dust = new THREE.Points(dGeo, new THREE.PointsMaterial({
    map: makeDotTexture(), color: 0xffe9c9, size: 0.09,
    transparent: true, opacity: 0.32, depthWrite: false,
    blending: THREE.AdditiveBlending, sizeAttenuation: true,
  }))
  scene.add(dust)

  function update(t, dt, stormMix) {
    /* gentle breathing wobble, stronger in storms */
    const wob = 1 + Math.sin(t * 0.9) * 0.005 + stormMix * Math.sin(t * 3.4) * 0.008
    droplet.scale.set(wob, 1 / Math.sqrt(wob), wob)
    droplet.rotation.y += dt * 0.01

    rim.material.opacity = 0.045 + stormMix * 0.05

    pedestal.rotation.y += dt * 0.15
    ring2.rotation.z += dt * 0.3
    ringMat.emissiveIntensity = 2.0 + Math.sin(t * 1.7) * 0.35 + stormMix * 0.6
    pedLight.intensity = 12 + Math.sin(t * 1.7) * 3

    dust.rotation.y += dt * 0.02
    dust.position.y = Math.sin(t * 0.4) * 0.15
  }

  return { droplet, pedestal, update }
}