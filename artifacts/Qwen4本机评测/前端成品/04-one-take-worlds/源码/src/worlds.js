import * as THREE from 'three'
import {
  clamp, lerp, smoothstep, mulberry32, hash1,
  radialTexture, gradientTexture, streakTexture, windowTexture, planetTexture, canvasTexture,
} from './utils.js'

export const WORLD_COUNT = 5
export const SEG = 240
export const TOTAL = SEG * WORLD_COUNT

// smooth normalized influence weights for the 5 worlds at progress p (0..1).
// adjacent worlds overlap so environments morph into each other in one shot.
export function worldWeights(p) {
  const raw = []
  for (let i = 0; i < WORLD_COUNT; i++) {
    const c = (i + 0.5) / WORLD_COUNT
    const half = 0.5 / WORLD_COUNT
    const d = Math.abs(p - c) / (half * 1.62)
    raw.push(smoothstep(0, 1, clamp(1 - d, 0, 1)))
  }
  let sum = 0
  for (const w of raw) sum += w
  if (sum <= 0.0001) { raw[0] = 1; sum = 1 }
  return raw.map((w) => w / sum)
}

const wrapAround = (v, c, span) => c + ((((v - c) % span) + span + span / 2) % span) - span / 2

function pointsCloud(n, place, material) {
  const geo = new THREE.BufferGeometry()
  const pos = new Float32Array(n * 3)
  for (let i = 0; i < n; i++) {
    const p = place(i)
    pos[i * 3] = p[0]; pos[i * 3 + 1] = p[1]; pos[i * 3 + 2] = p[2]
  }
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3))
  const pts = new THREE.Points(geo, material)
  pts.frustumCulled = false
  return pts
}

function particleMat(color, size, tex, opacity, blending = THREE.AdditiveBlending) {
  return new THREE.PointsMaterial({
    color, size, map: tex, transparent: true, opacity,
    depthWrite: false, blending, sizeAttenuation: true,
  })
}

// ---------------------------------------------------------------
// WORLD 0 — the bedroom desk at midnight
// ---------------------------------------------------------------
const deskDef = {
  chapter: '第一章',
  name: '午夜书桌',
  en: 'The Midnight Desk',
  palette: {
    fog: '#2b1d22', ground: '#6b4a2a', hemiSky: '#7a5a3a', hemiGround: '#241408',
    dir: '#ffcf9a', dirIntensity: 1.6, hemiIntensity: 1.6, fogDensity: 0.006,
    accent: '#ffbe6e', bloomStrength: 0.45, bloomThreshold: 0.9,
  },
  build(api) {
    const { rng, group, reg, center, seg0, seg1 } = api
    const up = api.updaters

    // --- bedroom wall backdrop ---
    const wallTex = gradientTexture([[0, '#160d13'], [0.55, '#2a1a17'], [1, '#3a2416']], 8, 256)
    const wall = new THREE.Mesh(
      new THREE.PlaneGeometry(760, 340),
      reg(new THREE.MeshStandardMaterial({ map: wallTex, roughness: 1, metalness: 0 })),
    )
    wall.position.set(center, 130, -345)
    group.add(wall)

    // --- window with night sky + moon ---
    const winG = new THREE.Group()
    const frameMat = reg(new THREE.MeshStandardMaterial({ color: 0x24170f, roughness: 0.8 }))
    const glassMat = reg(new THREE.MeshStandardMaterial({
      color: 0x0a1226, emissive: 0x24365e, emissiveIntensity: 1.1, roughness: 0.3,
    }))
    const glass = new THREE.Mesh(new THREE.PlaneGeometry(86, 104), glassMat)
    winG.add(glass)
    const fw = 5
    for (const [w, h, x, y] of [[96, fw, 0, 54], [96, fw, 0, -54], [fw, 112, -45, 0], [fw, 112, 45, 0], [fw, 108, 0, 0], [92, fw, 0, 0]]) {
      const bar = new THREE.Mesh(new THREE.BoxGeometry(w, h, 3), frameMat)
      bar.position.set(x, y, 1)
      winG.add(bar)
    }
    const moon = new THREE.Mesh(
      new THREE.SphereGeometry(9, 18, 14),
      reg(new THREE.MeshStandardMaterial({ color: 0x222222, emissive: 0xcfe0ff, emissiveIntensity: 2.6 })),
    )
    moon.position.set(22, 28, -4)
    winG.add(moon)
    const moonGlow = new THREE.Mesh(
      new THREE.PlaneGeometry(70, 70),
      reg(new THREE.MeshBasicMaterial({
        map: radialTexture('190,214,255', 128), transparent: true, opacity: 0.5,
        blending: THREE.AdditiveBlending, depthWrite: false,
      })),
    )
    moonGlow.material.opacity = 0.28
    moonGlow.position.set(22, 28, -3)
    winG.add(moonGlow)
    winG.position.set(center - 120, 120, -340)
    group.add(winG)

    // --- giant desk lamp ---
    const lamp = new THREE.Group()
    const metal = reg(new THREE.MeshStandardMaterial({ color: 0x8a6a3a, roughness: 0.35, metalness: 0.85 }))
    const lampBase = new THREE.Mesh(new THREE.CylinderGeometry(13, 16, 4, 24), metal)
    lampBase.position.y = 2
    lamp.add(lampBase)
    const arm1 = new THREE.Mesh(new THREE.CylinderGeometry(1.6, 1.6, 52, 10), metal)
    arm1.position.set(3, 28, 0); arm1.rotation.z = -0.18
    lamp.add(arm1)
    const arm2 = new THREE.Mesh(new THREE.CylinderGeometry(1.4, 1.4, 40, 10), metal)
    arm2.position.set(-8, 62, 0); arm2.rotation.z = 0.9
    lamp.add(arm2)
    const shade = new THREE.Mesh(
      new THREE.ConeGeometry(13, 18, 24, 1, true),
      reg(new THREE.MeshStandardMaterial({
        color: 0x9a3b2e, roughness: 0.5, metalness: 0.4, side: THREE.DoubleSide,
        emissive: 0xc96a3a, emissiveIntensity: 0.55, // never reads as a flat black/red slab
      })),
    )
    shade.scale.setScalar(0.85)
    shade.position.set(-18, 74, 0); shade.rotation.z = 2.5
    lamp.add(shade)
    const bulbMat = reg(new THREE.MeshStandardMaterial({ color: 0x1a1206, emissive: 0xffd9a0, emissiveIntensity: 2 }))
    const bulb = new THREE.Mesh(new THREE.SphereGeometry(4.4, 14, 10), bulbMat)
    bulb.position.set(-21, 68, 0)
    lamp.add(bulb)
    const bulbGlow = new THREE.Mesh(
      new THREE.PlaneGeometry(60, 60),
      reg(new THREE.MeshBasicMaterial({
        map: radialTexture('255,205,140', 128), transparent: true, opacity: 0.16,
        blending: THREE.AdditiveBlending, depthWrite: false,
      })),
    )
    bulbGlow.position.set(-16, 70, 3) // wraps the shade rim so the lamp reads lit from any angle
    lamp.add(bulbGlow)
    const lampLight = new THREE.PointLight(0xffc98a, 1500, 460, 2)
    lampLight.position.set(-21, 66, 6)
    lampLight.userData.base = 1500
    lamp.add(lampLight)
    api.lights.push(lampLight)
    lamp.position.set(center - 55, 0, -95)
    group.add(lamp)

    // --- book stacks ---
    const bookColors = [0x7a3b2e, 0x2e5a4a, 0x8a6a2e, 0x4a2e5a, 0x9a5a3a, 0x33506a]
    const stacks = [
      [center + 30, -60, 5], [center + 78, -110, 4], [center - 130, -140, 6],
    ]
    for (const [sx, sz, n] of stacks) {
      const stack = new THREE.Group()
      let y = 0
      for (let i = 0; i < n; i++) {
        const bw = 20 + rng() * 8, bh = 4.5 + rng() * 2.5, bd = 14 + rng() * 5
        const b = new THREE.Mesh(
          new THREE.BoxGeometry(bw, bh, bd),
          reg(new THREE.MeshStandardMaterial({ color: bookColors[Math.floor(rng() * bookColors.length)], roughness: 0.75 })),
        )
        b.position.set((rng() - 0.5) * 3, y + bh / 2, (rng() - 0.5) * 3)
        b.rotation.y = (rng() - 0.5) * 0.5
        stack.add(b)
        y += bh
      }
      stack.position.set(sx, 0, sz)
      group.add(stack)
      api.emergent.push({ obj: stack, baseY: 0, sink: 60, speed: 1.15, delay: rng() * 0.25 })
    }

    // --- coffee mug ---
    const mug = new THREE.Group()
    const mugMat = reg(new THREE.MeshStandardMaterial({ color: 0xb3452f, roughness: 0.4 }))
    const cup = new THREE.Mesh(new THREE.CylinderGeometry(10, 8.5, 18, 22), mugMat)
    cup.position.y = 9
    mug.add(cup)
    const handle = new THREE.Mesh(new THREE.TorusGeometry(6, 1.8, 10, 22), mugMat)
    handle.position.set(11, 10, 0)
    mug.add(handle)
    const coffee = new THREE.Mesh(
      new THREE.CircleGeometry(9.2, 22),
      reg(new THREE.MeshStandardMaterial({ color: 0x1d0f06, roughness: 0.25 })),
    )
    coffee.rotation.x = -Math.PI / 2
    coffee.position.y = 17.4
    mug.add(coffee)
    mug.position.set(center + 120, 0, -55)
    group.add(mug)
    api.emergent.push({ obj: mug, baseY: 0, sink: 50, speed: 1.1, delay: 0.1 })

    // --- pencil cup ---
    const cupG = new THREE.Group()
    const holder = new THREE.Mesh(
      new THREE.CylinderGeometry(7, 6.5, 16, 18),
      reg(new THREE.MeshStandardMaterial({ color: 0x3a4a5a, roughness: 0.5, metalness: 0.5 })),
    )
    holder.position.y = 8
    cupG.add(holder)
    for (let i = 0; i < 5; i++) {
      const pencil = new THREE.Mesh(
        new THREE.CylinderGeometry(0.9, 0.9, 26, 6),
        reg(new THREE.MeshStandardMaterial({ color: [0xd9a441, 0x4a7ad9, 0xd94a4a, 0x4ad97a, 0x1a1a1a][i], roughness: 0.6 })),
      )
      pencil.position.set((rng() - 0.5) * 6, 20, (rng() - 0.5) * 6)
      pencil.rotation.z = (rng() - 0.5) * 0.5
      pencil.rotation.x = (rng() - 0.5) * 0.5
      cupG.add(pencil)
    }
    cupG.position.set(center + 165, 0, -120)
    group.add(cupG)
    api.emergent.push({ obj: cupG, baseY: 0, sink: 45, speed: 1.2, delay: 0.2 })

    // --- scattered notes on the desk ---
    for (let i = 0; i < 4; i++) {
      const note = new THREE.Mesh(
        new THREE.BoxGeometry(26, 0.5, 18),
        reg(new THREE.MeshStandardMaterial({ color: 0xd8cdb8, roughness: 0.9 })),
      )
      note.position.set(center - 20 + rng() * 160, 0.3, -18 - rng() * 26)
      note.rotation.y = (rng() - 0.5) * 1.2
      group.add(note)
    }
    // a tiny ruler beside the track
    const ruler = new THREE.Mesh(
      new THREE.BoxGeometry(34, 0.9, 5),
      reg(new THREE.MeshStandardMaterial({ color: 0xc9a15a, roughness: 0.5 })),
    )
    ruler.position.set(center + 60, 0.55, -14)
    ruler.rotation.y = 0.12
    group.add(ruler)

    // --- fairy lights strung above ---
    const bulbs = []
    const x0 = center - 90, x1 = center + 90, yTop = 88, zFairy = -150
    const wirePts = []
    for (let i = 0; i <= 24; i++) {
      const t = i / 24
      const x = lerp(x0, x1, t)
      const y = yTop - Math.sin(t * Math.PI) * 22
      wirePts.push(new THREE.Vector3(x, y, zFairy))
      if (i % 2 === 0 && i > 0 && i < 24) {
        const bm = reg(new THREE.MeshStandardMaterial({ color: 0x1a1206, emissive: 0xffd9a0, emissiveIntensity: 1.3 }))
        const b = new THREE.Mesh(new THREE.SphereGeometry(1.5, 8, 6), bm)
        b.position.set(x, y - 2, zFairy)
        group.add(b)
        bulbs.push({ mat: bm, ph: rng() * 6.28 })
      }
    }
    const wire = new THREE.Mesh(
      new THREE.TubeGeometry(new THREE.CatmullRomCurve3(wirePts), 40, 0.28, 5),
      reg(new THREE.MeshStandardMaterial({ color: 0x120c08, roughness: 0.9 })),
    )
    group.add(wire)
    up.push((t, w, e) => {
      for (const b of bulbs) b.mat.emissiveIntensity = 0.9 + Math.sin(t * 2.2 + b.ph) * 0.45
      bulbMat.emissiveIntensity = 1.9 + Math.sin(t * 7.3) * 0.18 + Math.sin(t * 23.1) * 0.08
    })

    // --- dust motes in lamplight ---
    const dustTex = radialTexture('255,220,170', 64)
    const dustMat = particleMat(0xffd9a0, 1.5, dustTex, 0.5)
    reg(dustMat)
    const dust = pointsCloud(240, () => [
      seg0 - 40 + rng() * (seg1 - seg0 + 80), 4 + rng() * 130, -220 + rng() * 240,
    ], dustMat)
    group.add(dust)
    up.push((t) => {
      dust.position.y = Math.sin(t * 0.3) * 3
      dust.position.x = Math.sin(t * 0.13) * 6
      dustMat.opacity = 0.34 + Math.sin(t * 1.7) * 0.1
    })
  },
}

// ---------------------------------------------------------------
// WORLD 1 — the storm forest
// ---------------------------------------------------------------
const forestDef = {
  chapter: '第二章',
  name: '暴雨森林',
  en: 'The Storm Forest',
  palette: {
    fog: '#123036', ground: '#1a3a30', hemiSky: '#3a6f64', hemiGround: '#0a2018',
    dir: '#7fd8c8', dirIntensity: 1.6, hemiIntensity: 2.6, fogDensity: 0.0072,
    accent: '#5ce0b8', bloomStrength: 0.6, bloomThreshold: 0.75,
  },
  build(api) {
    const { rng, group, reg, center, seg0, seg1 } = api
    const up = api.updaters
    const mobile = api.mobile
    const span = seg1 - seg0 + 160

    // --- instanced pine forest, three depth bands ---
    const treeN = mobile ? 90 : 150
    const trunkGeo = new THREE.CylinderGeometry(1.1, 2.0, 1, 7)
    trunkGeo.translate(0, 0.5, 0)
    const coneGeo = new THREE.ConeGeometry(1, 1, 8)
    coneGeo.translate(0, 0.5, 0)
    const trunkMat = reg(new THREE.MeshStandardMaterial({ color: 0x4a3423, roughness: 0.95 }))
    const coneMat = reg(new THREE.MeshStandardMaterial({ color: 0x2e6b50, roughness: 0.9 }))
    const trunks = new THREE.InstancedMesh(trunkGeo, trunkMat, treeN)
    const cones = new THREE.InstancedMesh(coneGeo, coneMat, treeN * 2)
    const m4 = new THREE.Matrix4()
    const col = new THREE.Color()
    let ci = 0
    for (let i = 0; i < treeN; i++) {
      const x = seg0 - 80 + rng() * span
      const band = rng()
      // keep tall trees behind the camera plane (cam z ≈ 22..41); near band = low shrubs only
      const z = band < 0.55 ? -90 - rng() * 320 : (band < 0.85 ? -44 - rng() * 60 : 46 + rng() * 70)
      const h = band >= 0.85 ? 4 + rng() * 6 : 18 + rng() * 34
      const w = h * (0.22 + rng() * 0.12)
      m4.makeScale(w, h * 0.42, w)
      m4.setPosition(x, 0, z)
      trunks.setMatrixAt(i, m4)
      col.setHSL(0.42 + rng() * 0.07, 0.4 + rng() * 0.2, 0.1 + rng() * 0.07)
      // two stacked cones per tree
      for (let k = 0; k < 2; k++) {
        const ch = h * (k === 0 ? 0.75 : 0.55)
        const cw = w * (k === 0 ? 1.5 : 1.05)
        m4.makeScale(cw, ch, cw)
        m4.setPosition(x, h * (k === 0 ? 0.3 : 0.62), z)
        cones.setMatrixAt(ci, m4)
        cones.setColorAt(ci, col)
        ci++
      }
    }
    trunks.count = treeN
    cones.count = ci
    group.add(trunks, cones)

    // --- glowing mushrooms by the track ---
    const shroomMat = reg(new THREE.MeshStandardMaterial({ color: 0x0a2a20, emissive: 0x7dffd9, emissiveIntensity: 0.9, roughness: 0.4 }))
    const shrooms = new THREE.InstancedMesh(new THREE.SphereGeometry(1, 8, 6), shroomMat, mobile ? 30 : 60)
    for (let i = 0; i < shrooms.count; i++) {
      const x = seg0 - 40 + rng() * (span + 40)
      let z = (rng() < 0.5 ? -1 : 1) * (7 + rng() * 46)
      if (z > 13) z = 7 + rng() * 6 // keep near-side mushrooms off the camera lens
      const s = 0.5 + rng() * 0.9
      m4.makeScale(s, s * 0.7, s)
      m4.setPosition(x, s * 0.5, z)
      shrooms.setMatrixAt(i, m4)
    }
    group.add(shrooms)

    // --- puddles ---
    const puddleMat = reg(new THREE.MeshStandardMaterial({
      color: 0x06131a, roughness: 0.08, metalness: 0.9,
      emissive: 0x0a2a30, emissiveIntensity: 0.35,
    }))
    for (let i = 0; i < 7; i++) {
      const p = new THREE.Mesh(new THREE.CircleGeometry(8 + rng() * 12, 20), puddleMat)
      p.rotation.x = -Math.PI / 2
      p.position.set(seg0 + rng() * span, 0.12, (rng() - 0.5) * 120)
      p.scale.x = 1.4
      group.add(p)
    }

    // --- drifting mist banks ---
    const mistTex = radialTexture('120,220,200', 128)
    const mists = []
    for (let i = 0; i < 8; i++) {
      const mm = reg(new THREE.MeshBasicMaterial({
        map: mistTex, transparent: true, opacity: 0.028 + rng() * 0.02,
        blending: THREE.AdditiveBlending, depthWrite: false, color: 0x9fe8d8,
      }))
      const mist = new THREE.Mesh(new THREE.PlaneGeometry(200, 90), mm)
      mist.position.set(seg0 + rng() * span, 18 + rng() * 40, -80 - rng() * 240)
      group.add(mist)
      mists.push({ mesh: mist, v: 2 + rng() * 5, base: mm.opacity })
    }

    // --- rain ---
    const rainN = mobile ? 1000 : 2200
    const rainTex = streakTexture()
    const rainMat = particleMat(0xa8dce8, 3.6, rainTex, 0.6, THREE.NormalBlending)
    reg(rainMat)
    const rain = pointsCloud(rainN, () => [center + (rng() - 0.5) * 260, rng() * 210, -160 + rng() * 200], rainMat)
    const rainV = new Float32Array(rainN)
    for (let i = 0; i < rainN; i++) rainV[i] = 0.7 + rng() * 0.8
    group.add(rain)

    // --- lightning ---
    const bolt = new THREE.PointLight(0xdff4ff, 0, 900, 1.6)
    bolt.position.set(center, 240, -120)
    bolt.userData.base = 0
    group.add(bolt)
    api.lights.push(bolt)
    let flash = 0, nextBolt = 1.5 + rng() * 3
    up.push((t, w, e, env) => {
      const dt = env.dt
      if (t > nextBolt && w > 0.15) {
        flash = 1
        nextBolt = t + 2 + rng() * 6
        bolt.position.x = env.trainX + (rng() - 0.5) * 200
      }
      flash = Math.max(0, flash - dt * 3.4)
      const blink = flash > 0.55 ? 1 : flash > 0.3 ? 0.15 : flash > 0.12 ? 0.8 : flash * 2
      bolt.intensity = blink * 16000 * w
      // rain fall
      const pos = rain.geometry.attributes.position
      for (let i = 0; i < rainN; i++) {
        let y = pos.getY(i) - 150 * rainV[i] * dt
        if (y < 0) {
          y += 210
          pos.setX(i, env.trainX + (rng() - 0.5) * 260)
          pos.setZ(i, -160 + rng() * 200)
        }
        let x = pos.getX(i) + 26 * dt
        x = wrapAround(x, env.trainX, 260)
        pos.setY(i, y)
        pos.setX(i, x)
      }
      pos.needsUpdate = true
      rainMat.opacity = 0.6 * w * e
      // mist drift
      for (const m of mists) {
        m.mesh.position.x += m.v * dt
        if (m.mesh.position.x > seg1 + 140) m.mesh.position.x = seg0 - 140
        m.mesh.material.opacity = m.base * (0.7 + Math.sin(t * 0.4 + m.v) * 0.3) * e
      }
      shroomMat.emissiveIntensity = 0.8 + Math.sin(t * 2.1) * 0.3
    })
  },
}

// ---------------------------------------------------------------
// WORLD 2 — the bioluminescent deep
// ---------------------------------------------------------------
const seaDef = {
  chapter: '第三章',
  name: '发光深海',
  en: 'The Luminous Deep',
  palette: {
    fog: '#051a2c', ground: '#0d3448', hemiSky: '#2a7089', hemiGround: '#03101c',
    dir: '#59c8e8', dirIntensity: 1.2, hemiIntensity: 2.2, fogDensity: 0.0105,
    accent: '#4df0d6', bloomStrength: 0.8, bloomThreshold: 0.6,
  },
  build(api) {
    const { rng, group, reg, center, seg0, seg1 } = api
    const up = api.updaters
    const mobile = api.mobile
    const span = seg1 - seg0 + 160

    // --- god rays from the surface ---
    const shaftMat = reg(new THREE.MeshBasicMaterial({
      color: 0x8fe8ff, transparent: true, opacity: 0.075,
      blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide,
    }))
    const shafts = []
    for (let i = 0; i < 5; i++) {
      const shaft = new THREE.Mesh(new THREE.ConeGeometry(26, 260, 16, 1, true), shaftMat)
      shaft.position.set(seg0 + 20 + i * (span / 5), 118, -60 - rng() * 120)
      shaft.rotation.z = (rng() - 0.5) * 0.22
      group.add(shaft)
      shafts.push(shaft)
    }

    // --- seabed rocks ---
    const rockMat = reg(new THREE.MeshStandardMaterial({ color: 0x1a4a66, roughness: 0.9 }))
    const rocks = new THREE.InstancedMesh(new THREE.IcosahedronGeometry(1, 1), rockMat, mobile ? 24 : 46)
    const m4 = new THREE.Matrix4()
    for (let i = 0; i < rocks.count; i++) {
      const s = 4 + rng() * 16
      m4.makeRotationY(rng() * 6.28)
      m4.scale(new THREE.Vector3(s, s * (0.4 + rng() * 0.5), s))
      m4.setPosition(seg0 - 60 + rng() * span, s * 0.1, (rng() - 0.5) * 380)
      rocks.setMatrixAt(i, m4)
    }
    group.add(rocks)

    // --- swaying kelp ---
    const kelpMat = reg(new THREE.MeshStandardMaterial({ color: 0x1a7a5c, roughness: 0.8, emissive: 0x0a3a2c, emissiveIntensity: 0.8 }))
    const kelps = []
    for (let i = 0; i < (mobile ? 16 : 30); i++) {
      const h = 34 + rng() * 66
      const geo = new THREE.ConeGeometry(1.5 + rng(), h, 6)
      geo.translate(0, h / 2, 0)
      const k = new THREE.Mesh(geo, kelpMat)
      k.position.set(seg0 - 40 + rng() * span, 0, -30 - rng() * 280)
      group.add(k)
      kelps.push({ mesh: k, ph: rng() * 6.28, amp: 0.06 + rng() * 0.1 })
    }

    // --- jellyfish ---
    const jellyColors = [0xff7ad9, 0x64e8ff, 0xb48cff, 0x7dffd9]
    const jellies = []
    for (let i = 0; i < (mobile ? 6 : 10); i++) {
      const c = jellyColors[i % jellyColors.length]
      const jg = new THREE.Group()
      const r = 5 + rng() * 6
      const domeMat = reg(new THREE.MeshStandardMaterial({
        color: 0x101828, emissive: c, emissiveIntensity: 2.4,
        transparent: true, opacity: 0.85, roughness: 0.3, side: THREE.DoubleSide,
      }))
      const dome = new THREE.Mesh(new THREE.SphereGeometry(r, 18, 12, 0, Math.PI * 2, 0, Math.PI * 0.55), domeMat)
      jg.add(dome)
      const core = new THREE.Mesh(
        new THREE.SphereGeometry(r * 0.5, 12, 8),
        reg(new THREE.MeshBasicMaterial({ color: c, transparent: true, opacity: 0.5, blending: THREE.AdditiveBlending, depthWrite: false })),
      )
      core.position.y = r * 0.25
      jg.add(core)
      const tentMat = reg(new THREE.MeshBasicMaterial({ color: c, transparent: true, opacity: 0.4, blending: THREE.AdditiveBlending, depthWrite: false }))
      const tents = []
      for (let k = 0; k < 6; k++) {
        const len = r * (1.6 + rng())
        const tg = new THREE.CylinderGeometry(0.14, 0.05, len, 4)
        tg.translate(0, -len / 2, 0)
        const tent = new THREE.Mesh(tg, tentMat)
        const a = (k / 6) * Math.PI * 2
        tent.position.set(Math.cos(a) * r * 0.6, -r * 0.15, Math.sin(a) * r * 0.6)
        jg.add(tent)
        tents.push({ mesh: tent, ph: rng() * 6.28 })
      }
      jg.position.set(seg0 + rng() * span, 16 + rng() * 62, -30 - rng() * 250)
      group.add(jg)
      jellies.push({ g: jg, dome, ph: rng() * 6.28, drift: 2 + rng() * 5, tents, baseY: jg.position.y })
    }
    // one roaming bio-light
    const bio = new THREE.PointLight(0x64e8ff, 1400, 320, 2)
    bio.userData.base = 1400
    group.add(bio)
    api.lights.push(bio)

    // --- bubbles ---
    const bubN = mobile ? 260 : 520
    const bubMat = particleMat(0xcdf6ff, 3.0, radialTexture('205,246,255', 64), 0.5)
    reg(bubMat)
    const bubbles = pointsCloud(bubN, () => [center + (rng() - 0.5) * 320, rng() * 190, -170 + rng() * 230], bubMat)
    const bubV = new Float32Array(bubN)
    for (let i = 0; i < bubN; i++) bubV[i] = 0.5 + rng()
    group.add(bubbles)

    // --- plankton field ---
    const plankN = mobile ? 240 : 520
    const plankMat = particleMat(0x7dffe8, 1.5, radialTexture('125,255,232', 64), 0.5)
    reg(plankMat)
    const plankton = pointsCloud(plankN, () => [seg0 - 80 + rng() * span, 2 + rng() * 170, -260 + rng() * 330], plankMat)
    group.add(plankton)

    up.push((t, w, e, env) => {
      const dt = env.dt
      for (const j of jellies) {
        const pulse = 1 + Math.sin(t * 2 + j.ph) * 0.16
        j.dome.scale.set(pulse, 2 - pulse, pulse)
        j.g.position.y = j.baseY + Math.sin(t * 0.8 + j.ph) * 6 + Math.sin(t * 2 + j.ph) * 1.4
        j.g.position.x += j.drift * dt * 0.4
        j.g.position.x = wrapAround(j.g.position.x, center, span)
        for (const tn of j.tents) {
          tn.mesh.rotation.x = Math.sin(t * 1.6 + tn.ph) * 0.22
          tn.mesh.rotation.z = Math.cos(t * 1.3 + tn.ph) * 0.22
        }
      }
      bio.position.set(env.trainX + 20, 60 + Math.sin(t * 0.7) * 20, -40)
      bio.intensity = bio.userData.base * w * (0.8 + Math.sin(t * 1.9) * 0.2)
      for (const k of kelps) {
        k.mesh.rotation.z = Math.sin(t * 0.9 + k.ph) * k.amp
        k.mesh.rotation.x = Math.cos(t * 0.7 + k.ph) * k.amp * 0.7
      }
      shaftMat.opacity = (0.06 + Math.sin(t * 0.6) * 0.02) * e
      const bp = bubbles.geometry.attributes.position
      for (let i = 0; i < bubN; i++) {
        let y = bp.getY(i) + (7 + bubV[i] * 9) * dt
        if (y > 200) { y = -4; bp.setX(i, env.trainX + (rng() - 0.5) * 320) }
        bp.setX(i, wrapAround(bp.getX(i) + Math.sin(t * 1.4 + i) * 3 * dt, env.trainX, 320))
        bp.setY(i, y)
      }
      bp.needsUpdate = true
      bubMat.opacity = 0.45 * e
      plankMat.opacity = (0.22 + Math.sin(t * 2.4) * 0.12) * e
      plankton.rotation.y = Math.sin(t * 0.05) * 0.02
    })
  },
}

// ---------------------------------------------------------------
// WORLD 3 — the giant cyber city
// ---------------------------------------------------------------
const cityDef = {
  chapter: '第四章',
  name: '霓虹巨城',
  en: 'The Neon Megalopolis',
  palette: {
    fog: '#1b0c30', ground: '#180b2a', hemiSky: '#6b3591', hemiGround: '#0e071c',
    dir: '#ff5fb0', dirIntensity: 0.7, hemiIntensity: 1.6, fogDensity: 0.0045,
    accent: '#ff3d9a', bloomStrength: 0.85, bloomThreshold: 0.62,
  },
  build(api) {
    const { rng, group, reg, center, seg0, seg1, mobile } = api
    const up = api.updaters
    const span = seg1 - seg0 + 200

    // --- instanced towers with lit windows ---
    const winTex = windowTexture(rng, '#9be8ff')
    const towerMat = reg(new THREE.MeshStandardMaterial({
      color: 0x0b0b16, roughness: 0.55, metalness: 0.5,
      emissive: 0xffffff, emissiveMap: winTex, emissiveIntensity: 1.0,
    }))
    const towerN = mobile ? 70 : 120
    const towers = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), towerMat, towerN)
    const m4 = new THREE.Matrix4()
    const col = new THREE.Color()
    const towerData = []
    for (let i = 0; i < towerN; i++) {
      const w = 14 + rng() * 22
      const d = 14 + rng() * 22
      const h = 46 + rng() * 190
      const x = seg0 - 100 + rng() * span
      const z = -50 - rng() * 370
      towerData.push({ x, z, w, d, h })
      m4.makeScale(w, h, d)
      m4.setPosition(x, h / 2, z)
      towers.setMatrixAt(i, m4)
      col.setHSL(0.6 + rng() * 0.2, 0.3, 0.05 + rng() * 0.06)
      towers.setColorAt(i, col)
    }
    group.add(towers)

    // --- rooftop antenna beacons ---
    const beaconMat = reg(new THREE.MeshBasicMaterial({ color: 0xff3b3b, transparent: true, opacity: 0.9, blending: THREE.AdditiveBlending, depthWrite: false }))
    const beacons = new THREE.InstancedMesh(new THREE.SphereGeometry(1.1, 6, 5), beaconMat, Math.min(24, towerN))
    for (let i = 0; i < beacons.count; i++) {
      const td = towerData[i * 3 % towerData.length]
      m4.makeScale(1, 1, 1)
      m4.setPosition(td.x + (rng() - 0.5) * td.w * 0.5, td.h + 3, td.z)
      beacons.setMatrixAt(i, m4)
    }
    group.add(beacons)

    // --- neon signs on tower faces ---
    const neonColors = [0xff2e88, 0x21e6ff, 0xb46bff, 0xffe14d, 0x4dff9e]
    const signs = []
    for (let i = 0; i < (mobile ? 14 : 26); i++) {
      const td = towerData[Math.floor(rng() * towerData.length)]
      const c = neonColors[Math.floor(rng() * neonColors.length)]
      const mat = reg(new THREE.MeshBasicMaterial({
        color: c, transparent: true, opacity: 0.6,
        blending: THREE.AdditiveBlending, depthWrite: false,
      }))
      const sign = new THREE.Mesh(new THREE.PlaneGeometry(td.w * 0.7, 8 + rng() * 18), mat)
      sign.position.set(td.x + (rng() - 0.5) * td.w * 0.3, 16 + rng() * Math.max(10, td.h - 30), td.z + td.d / 2 + 0.6)
      group.add(sign)
      signs.push({ mat, base: 0.45 + rng() * 0.2, ph: rng() * 40 })
    }

    // --- holographic billboards ---
    const holoTex = canvasTexture(128, 72, (ctx, w, h) => {
      const g = ctx.createLinearGradient(0, 0, w, h)
      g.addColorStop(0, 'rgba(255,46,136,0.95)')
      g.addColorStop(0.5, 'rgba(120,80,255,0.8)')
      g.addColorStop(1, 'rgba(33,230,255,0.95)')
      ctx.fillStyle = g
      ctx.fillRect(0, 0, w, h)
      ctx.fillStyle = 'rgba(0,0,0,0.32)'
      for (let y = 0; y < h; y += 4) ctx.fillRect(0, y, w, 2)
      ctx.fillStyle = 'rgba(255,255,255,0.55)'
      const rr = mulberry32(9)
      for (let i = 0; i < 26; i++) ctx.fillRect(rr() * w, rr() * h, 4 + rr() * 14, 3 + rr() * 5)
    })
    const holos = []
    for (let i = 0; i < 5; i++) {
      const mat = reg(new THREE.MeshBasicMaterial({
        map: holoTex, transparent: true, opacity: 0.22,
        blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide,
      }))
      const holo = new THREE.Mesh(new THREE.PlaneGeometry(64, 36), mat)
      holo.position.set(seg0 + 10 + i * (span / 5.4), 95 + rng() * 75, -150 - rng() * 160)
      group.add(holo)
      holos.push({ mesh: holo, mat, baseY: holo.position.y, ph: rng() * 6.28 })
    }

    // --- elevated maglev guide lights along the track ---
    const stripCyan = reg(new THREE.MeshStandardMaterial({ color: 0x08131a, emissive: 0x21e6ff, emissiveIntensity: 0.85 }))
    const stripMag = reg(new THREE.MeshStandardMaterial({ color: 0x1a0812, emissive: 0xff2e88, emissiveIntensity: 0.85 }))
    // trackside neon edges hugging the rails (read as glowing track, not lasers)
    const stripGeo = new THREE.BoxGeometry(span, 0.25, 0.4)
    const s1 = new THREE.Mesh(stripGeo, stripCyan)
    s1.position.set(center, 1.5, 8)
    const s2 = new THREE.Mesh(stripGeo, stripMag)
    s2.position.set(center, 1.5, -8)
    group.add(s1, s2)
    // short marker posts
    const pylonMat = reg(new THREE.MeshStandardMaterial({ color: 0x0d0d18, roughness: 0.7, metalness: 0.5 }))
    const pylons = new THREE.InstancedMesh(new THREE.BoxGeometry(0.8, 1.5, 0.8), pylonMat, 60)
    for (let i = 0; i < 30; i++) {
      const x = seg0 - 60 + (i / 29) * span
      m4.makeScale(1, 1, 1)
      m4.setPosition(x, 0.75, 8)
      pylons.setMatrixAt(i * 2, m4)
      m4.setPosition(x, 0.75, -8)
      pylons.setMatrixAt(i * 2 + 1, m4)
    }
    group.add(pylons)

    // --- flying vehicle traffic ---
    const vehMat = reg(new THREE.MeshBasicMaterial({ color: 0xfff2d9, transparent: true, opacity: 0.95 }))
    const vehTrailMat = reg(new THREE.MeshBasicMaterial({
      map: radialTexture('160,210,255', 64), color: 0x88ccff, transparent: true, opacity: 0.2,
      blending: THREE.AdditiveBlending, depthWrite: false,
    }))
    const vehicles = []
    for (let i = 0; i < (mobile ? 8 : 16); i++) {
      const v = new THREE.Mesh(new THREE.BoxGeometry(3.4, 0.7, 0.7), vehMat)
      const trail = new THREE.Mesh(new THREE.PlaneGeometry(26, 1.8), vehTrailMat)
      trail.position.x = -14
      v.add(trail)
      v.position.set(seg0 + rng() * span, 60 + rng() * 120, -70 - rng() * 280)
      group.add(v)
      vehicles.push({ mesh: v, dir: rng() < 0.5 ? 1 : -1, speed: 45 + rng() * 85 })
    }

    // --- sweeping searchlights ---
    const beamMat = reg(new THREE.MeshBasicMaterial({
      color: 0x66d9ff, transparent: true, opacity: 0.03,
      blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide,
    }))
    const beams = []
    for (let i = 0; i < 3; i++) {
      const pivot = new THREE.Group()
      pivot.position.set(seg0 + 20 + i * (span / 3.2), 8, -140 - i * 70)
      const b = new THREE.Mesh(new THREE.ConeGeometry(15, 330, 14, 1, true), beamMat)
      b.position.y = 165
      b.rotation.x = Math.PI
      pivot.add(b)
      group.add(pivot)
      beams.push({ pivot, ph: i * 2.1, mat: beamMat })
    }

    // --- horizon glow: the city burns at the vanishing point ---
    const horizonMats = []
    for (const [rgb, op, zz] of [['255,60,160', 0.12, -260], ['33,230,255', 0.09, -420]]) {
      const hm = reg(new THREE.MeshBasicMaterial({
        map: radialTexture(rgb, 128), transparent: true, opacity: op, fog: false,
        blending: THREE.AdditiveBlending, depthWrite: false,
      }))
      const hp = new THREE.Mesh(new THREE.PlaneGeometry(1100, 420), hm)
      hp.rotation.y = -Math.PI / 2
      hp.position.set(seg1 + 220, 110, zz)
      group.add(hp)
      horizonMats.push(hm)
    }

    // --- street glow + digital neon dust ---
    const glowMat = reg(new THREE.MeshBasicMaterial({
      map: radialTexture('255,60,160', 128), color: 0xff3d9a, transparent: true, opacity: 0.025,
      blending: THREE.AdditiveBlending, depthWrite: false,
    }))
    const glow = new THREE.Mesh(new THREE.PlaneGeometry(span, 90), glowMat)
    glow.rotation.x = -Math.PI / 2
    glow.position.set(center, 0.25, 0)
    group.add(glow)

    const dustN = mobile ? 200 : 420
    const dustGeo = new THREE.BufferGeometry()
    const dPos = new Float32Array(dustN * 3)
    const dCol = new Float32Array(dustN * 3)
    const cA = new THREE.Color(0x21e6ff), cB = new THREE.Color(0xff2e88)
    for (let i = 0; i < dustN; i++) {
      dPos[i * 3] = seg0 - 80 + rng() * span
      dPos[i * 3 + 1] = rng() * 240
      dPos[i * 3 + 2] = -200 + rng() * 260
      const c = rng() < 0.5 ? cA : cB
      dCol[i * 3] = c.r; dCol[i * 3 + 1] = c.g; dCol[i * 3 + 2] = c.b
    }
    dustGeo.setAttribute('position', new THREE.BufferAttribute(dPos, 3))
    dustGeo.setAttribute('color', new THREE.BufferAttribute(dCol, 3))
    const dustMat = new THREE.PointsMaterial({
      size: 1.8, vertexColors: true, transparent: true, opacity: 0.5,
      map: radialTexture('255,255,255', 64), depthWrite: false, blending: THREE.AdditiveBlending,
    })
    reg(dustMat)
    const neonDust = new THREE.Points(dustGeo, dustMat)
    neonDust.frustumCulled = false
    group.add(neonDust)

    up.push((t, w, e, env) => {
      const dt = env.dt
      // sign flicker
      for (const s of signs) {
        s.mat.opacity = s.base * (0.7 + 0.3 * hash1(Math.floor(t * 7) + s.ph)) * e
      }
      beaconMat.opacity = (Math.sin(t * 4) > 0.4 ? 0.7 : 0.08) * e
      // holos bob & glitch
      for (const h of holos) {
        h.mesh.position.y = h.baseY + Math.sin(t * 0.7 + h.ph) * 4
        if (hash1(Math.floor(t * 3) + h.ph) > 0.93) h.mat.opacity *= 0.3
      }
      // guide strips pulse alternately
      stripCyan.emissiveIntensity = 0.45 + Math.sin(t * 3.1) * 0.2
      stripMag.emissiveIntensity = 0.45 + Math.sin(t * 3.1 + Math.PI) * 0.2
      // traffic
      for (const v of vehicles) {
        v.mesh.position.x += v.dir * v.speed * dt
        v.mesh.position.x = wrapAround(v.mesh.position.x, center, span + 200)
        v.mesh.rotation.y = v.dir > 0 ? 0 : Math.PI
      }
      // searchlight sweep
      for (const b of beams) {
        b.pivot.rotation.z = Math.sin(t * 0.32 + b.ph) * 0.55
        b.pivot.rotation.x = Math.cos(t * 0.21 + b.ph) * 0.18
      }
      // digital rain falls
      const pos = neonDust.geometry.attributes.position
      for (let i = 0; i < dustN; i++) {
        let y = pos.getY(i) - (14 + (i % 7) * 3) * dt
        if (y < 0) { y += 240; pos.setX(i, env.trainX - 100 + rng() * 220) }
        pos.setY(i, y)
      }
      pos.needsUpdate = true
      dustMat.opacity = 0.35 * e
      glowMat.opacity = 0.025 * e
    })
  },
}

// ---------------------------------------------------------------
// WORLD 4 — deep space
// ---------------------------------------------------------------
const spaceDef = {
  chapter: '第五章',
  name: '星海无垠',
  en: 'The Boundless Star Ocean',
  palette: {
    fog: '#050211', ground: '#0a0618', hemiSky: '#332860', hemiGround: '#020108',
    dir: '#8f7aff', dirIntensity: 0.5, hemiIntensity: 1.1, fogDensity: 0.0018,
    accent: '#9db4ff', bloomStrength: 0.7, bloomThreshold: 0.75,
  },
  build(api) {
    const { rng, group, reg, center, seg0, seg1, mobile } = api
    const up = api.updaters
    const span = seg1 - seg0 + 240

    // --- nebula veils ---
    const nebRGB = ['122,60,255', '255,77,158', '46,107,255', '0,208,192']
    const nebs = []
    for (let i = 0; i < 7; i++) {
      const rgb = nebRGB[i % nebRGB.length]
      const tex = canvasTexture(256, 256, (ctx, w, h) => {
        ctx.clearRect(0, 0, w, h)
        const rr = mulberry32(31 + i * 7)
        for (let k = 0; k < 7; k++) {
          const x = w * (0.2 + rr() * 0.6), y = h * (0.2 + rr() * 0.6), r = w * (0.18 + rr() * 0.3)
          const g = ctx.createRadialGradient(x, y, 0, x, y, r)
          g.addColorStop(0, `rgba(${rgb},${(0.45 + rr() * 0.4).toFixed(2)})`)
          g.addColorStop(1, `rgba(${rgb},0)`)
          ctx.fillStyle = g
          ctx.fillRect(0, 0, w, h)
        }
      })
      const mat = reg(new THREE.MeshBasicMaterial({
        map: tex, transparent: true, opacity: 0.1, fog: false,
        blending: THREE.AdditiveBlending, depthWrite: false,
      }))
      const neb = new THREE.Mesh(new THREE.PlaneGeometry(300 + rng() * 170, 220 + rng() * 130), mat)
      neb.position.set(seg0 - 100 + rng() * span, 70 + rng() * 190, -330 - rng() * 260)
      neb.rotation.z = (rng() - 0.5) * 0.8
      group.add(neb)
      nebs.push({ mesh: neb, base: 0.07 + rng() * 0.07, ph: rng() * 6.28 })
    }

    // --- ringed planet + moon ---
    const planet = new THREE.Mesh(
      new THREE.SphereGeometry(95, 40, 28),
      reg(new THREE.MeshStandardMaterial({
        map: planetTexture('#3b2d6e', '#8f7ad6', '#e8b3ff'),
        roughness: 1, emissive: 0x3a2a6a, emissiveIntensity: 0.9, fog: false,
      })),
    )
    planet.position.set(center + 40, 150, -380)
    group.add(planet)
    const ringTex = canvasTexture(256, 256, (ctx, w, h) => {
      ctx.clearRect(0, 0, w, h)
      const cx = w / 2, cy = h / 2
      for (let r = w * 0.32; r < w * 0.5; r += 2) {
        const a = clamp(0.1 + 0.55 * Math.abs(Math.sin(r * 0.35)) * (1 - (r - w * 0.32) / (w * 0.18)), 0, 0.7)
        ctx.strokeStyle = `rgba(210,190,255,${a.toFixed(3)})`
        ctx.lineWidth = 1.6
        ctx.beginPath(); ctx.arc(cx, cy, r, 0, 6.283); ctx.stroke()
      }
    })
    const ring = new THREE.Mesh(
      new THREE.RingGeometry(120, 190, 72),
      reg(new THREE.MeshBasicMaterial({
        map: ringTex, transparent: true, opacity: 0.85, fog: false,
        side: THREE.DoubleSide, depthWrite: false,
      })),
    )
    ring.position.copy(planet.position)
    ring.rotation.set(-1.25, 0.2, 0.35)
    group.add(ring)
    const moon = new THREE.Mesh(
      new THREE.SphereGeometry(16, 20, 14),
      reg(new THREE.MeshStandardMaterial({ color: 0x8a8aa0, roughness: 1, emissive: 0x333344, emissiveIntensity: 0.3, fog: false })),
    )
    moon.position.set(center - 170, 225, -470)
    group.add(moon)

    // --- tumbling asteroids ---
    const astN = mobile ? 36 : 70
    const astMat = reg(new THREE.MeshStandardMaterial({ color: 0x7a6f92, roughness: 0.95, emissive: 0x2a2438, emissiveIntensity: 0.4 }))
    const asteroids = new THREE.InstancedMesh(new THREE.DodecahedronGeometry(1, 0), astMat, astN)
    const astData = []
    for (let i = 0; i < astN; i++) {
      astData.push({
        x: seg0 - 80 + rng() * span, y: 6 + rng() * 150, z: -240 + rng() * 300,
        s: 1.4 + rng() * 6, rx: rng() * 6.28, ry: rng() * 6.28,
        vx: (rng() - 0.5) * 2.4, vy: (rng() - 0.5) * 1.2, spin: 0.2 + rng() * 0.8,
      })
    }
    group.add(asteroids)

    // --- occasional comets ---
    const cometTex = canvasTexture(64, 16, (ctx, w, h) => {
      const g = ctx.createLinearGradient(0, 0, w, 0)
      g.addColorStop(0, 'rgba(255,255,255,0)')
      g.addColorStop(0.72, 'rgba(255,255,255,0.95)')
      g.addColorStop(1, 'rgba(255,255,255,0)')
      ctx.fillStyle = g
      ctx.fillRect(0, h / 2 - 2.5, w, 5)
    })
    const comets = []
    for (let i = 0; i < 3; i++) {
      const mat = reg(new THREE.MeshBasicMaterial({
        map: cometTex, color: 0xcfe0ff, transparent: true, opacity: 0, fog: false,
        blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide,
      }))
      const c = new THREE.Mesh(new THREE.PlaneGeometry(130, 6), mat)
      c.visible = false
      group.add(c)
      comets.push({
        mesh: c, mat, timer: 1.5 + rng() * 6, active: false, t: 0, dur: 4,
        from: new THREE.Vector3(), to: new THREE.Vector3(),
      })
    }

    // --- cosmic dust ---
    const dustN = mobile ? 200 : 420
    const dustMat = particleMat(0xbfd0ff, 1.3, radialTexture('191,208,255', 64), 0.5)
    dustMat.fog = false
    reg(dustMat)
    const cosmicDust = pointsCloud(dustN, () => [seg0 - 120 + rng() * span, -10 + rng() * 260, -300 + rng() * 380], dustMat)
    group.add(cosmicDust)

    // --- stardust rail: the track becomes light ---
    const railMat = reg(new THREE.MeshBasicMaterial({
      map: gradientTexture([[0, 'rgba(157,180,255,0)'], [0.5, 'rgba(210,222,255,0.85)'], [1, 'rgba(157,180,255,0)']], 64, 8),
      color: 0x9db4ff, transparent: true, opacity: 0.3,
      blending: THREE.AdditiveBlending, depthWrite: false,
    }))
    const rail = new THREE.Mesh(new THREE.PlaneGeometry(span, 16), railMat)
    rail.rotation.x = -Math.PI / 2
    rail.position.set(center, 0.4, 0)
    group.add(rail)

    const m4 = new THREE.Matrix4()
    const q = new THREE.Quaternion()
    const eul = new THREE.Euler()
    const sv = new THREE.Vector3()

    up.push((t, w, e, env) => {
      const dt = env.dt
      planet.rotation.y += dt * 0.02
      for (const n of nebs) {
        n.mesh.material.opacity = n.base * (0.75 + Math.sin(t * 0.3 + n.ph) * 0.25)
        n.mesh.position.x += dt * 1.4
        if (n.mesh.position.x > seg1 + 240) n.mesh.position.x = seg0 - 240
      }
      for (let i = 0; i < astN; i++) {
        const a = astData[i]
        a.x += a.vx * dt; a.y += a.vy * dt
        a.rx += a.spin * dt * 0.5; a.ry += a.spin * dt
        eul.set(a.rx, a.ry, 0)
        q.setFromEuler(eul)
        m4.makeRotationFromQuaternion(q)
        sv.setScalar(a.s)
        m4.scale(sv)
        m4.setPosition(a.x, a.y, a.z)
        asteroids.setMatrixAt(i, m4)
      }
      asteroids.instanceMatrix.needsUpdate = true
      for (const c of comets) {
        if (!c.active) {
          c.timer -= dt
          if (c.timer <= 0 && w > 0.2) {
            c.active = true; c.t = 0; c.dur = 3 + rng() * 3
            c.from.set(env.trainX - 280, 110 + rng() * 170, -220 - rng() * 200)
            c.to.set(env.trainX + 320, 50 + rng() * 130, -170 - rng() * 170)
            c.mesh.rotation.z = Math.atan2(c.to.y - c.from.y, c.to.x - c.from.x)
            c.mesh.visible = true
          }
        } else {
          c.t += dt / c.dur
          if (c.t >= 1) {
            c.active = false; c.mesh.visible = false; c.timer = 4 + rng() * 10
          } else {
            c.mesh.position.lerpVectors(c.from, c.to, c.t)
            c.mat.opacity = Math.sin(c.t * Math.PI) * 0.5 * e
          }
        }
      }
      cosmicDust.position.x = Math.sin(t * 0.05) * 8
      dustMat.opacity = 0.3 * e * (0.8 + Math.sin(t * 1.3) * 0.2)
      railMat.opacity = 0.3 * e * (0.8 + Math.sin(t * 3) * 0.2)
    })
  },
}

export function buildWorlds(scene, mobile) {
  const defs = [deskDef, forestDef, seaDef, cityDef, spaceDef]
  return defs.map((def, i) => {
    const rng = mulberry32(4242 + i * 977)
    const group = new THREE.Group()
    const mats = []
    const lights = []
    const updaters = []
    const emergent = []
    const reg = (m) => {
      m.transparent = true
      mats.push({ m, base: m.opacity })
      return m
    }
    const api = {
      rng, group, reg, mats, lights, updaters, emergent, mobile,
      i, center: (i + 0.5) * SEG, seg0: i * SEG, seg1: (i + 1) * SEG,
    }
    def.build(api)
    scene.add(group)

    const world = {
      def, group, mats, lights, updaters, emergent,
      applyWeight(w, t, dt, env) {
        const vis = w > 0.004
        group.visible = vis
        if (!vis) return
        const e = smoothstep(0.02, 0.85, w)
        for (const { m, base } of mats) m.opacity = base * e
        for (const l of lights) l.intensity = (l.userData.base !== undefined ? l.userData.base : l.intensity) * e
        for (const en of emergent) {
          const ee = clamp(e * en.speed - en.delay, 0.0001, 1)
          const s = ee * ee * (3 - 2 * ee)
          en.obj.position.y = en.baseY - (1 - s) * en.sink
          en.obj.scale.setScalar(Math.max(0.0001, 0.55 + 0.45 * s))
        }
        for (const u of updaters) u(t, w, e, env)
      },
    }
    return world
  })
}