import * as THREE from 'three'
import {
  clamp, lerp, smoothstep, mulberry32,
  makeFacadeTextures, makeGroundTexture, makeGlowTexture,
} from './utils.js'

export const ISLAND_Y = -5.2
export const ISLAND_R = 6.0

const RADIAL_ANGLES = [15, 75, 135, 195, 255, 315].map(d => d * Math.PI / 180)
const ROAD_Y = ISLAND_Y + 0.06

export function stageFor(g) {
  if (g < 0.06) return '荒芜之地'
  if (g < 0.30) return '奠基施工'
  if (g < 0.55) return '楼宇生长'
  if (g < 0.72) return '霓虹点亮'
  if (g < 0.92) return '道路通车'
  if (g < 1) return '全面竣工'
  return '未来都市 · 运转中'
}

export function createCity(scene) {
  const rng = mulberry32(424242)
  const group = new THREE.Group()
  scene.add(group)

  /* ============ island ============ */
  const groundTex = makeGroundTexture(rng)
  const groundMat = new THREE.MeshStandardMaterial({
    map: groundTex, roughness: 0.95, metalness: 0.02,
  })
  const ground = new THREE.Mesh(new THREE.CircleGeometry(ISLAND_R, 72), groundMat)
  ground.rotation.x = -Math.PI / 2
  ground.position.y = ISLAND_Y
  group.add(ground)

  const cliffMat = new THREE.MeshStandardMaterial({ color: 0x574636, roughness: 1 })
  const cliff = new THREE.Mesh(
    new THREE.CylinderGeometry(ISLAND_R, ISLAND_R * 0.82, 1.5, 72, 1, true), cliffMat)
  cliff.position.y = ISLAND_Y - 0.75
  group.add(cliff)
  const cliffBottom = new THREE.Mesh(new THREE.CircleGeometry(ISLAND_R * 0.82, 48),
    new THREE.MeshStandardMaterial({ color: 0x3d3126, roughness: 1 }))
  cliffBottom.rotation.x = Math.PI / 2
  cliffBottom.position.y = ISLAND_Y - 1.5
  group.add(cliffBottom)

  const DRY = new THREE.Color(0xffffff)
  const LUSH = new THREE.Color(0x9fd8a0)

  /* ============ roads ============ */
  const roadMat = new THREE.MeshStandardMaterial({
    color: 0x23262e, roughness: 0.85, transparent: true, opacity: 0,
  })
  const laneMat = new THREE.MeshStandardMaterial({
    color: 0x0a2a33, emissive: 0x59e8ff, emissiveIntensity: 0,
    transparent: true, opacity: 0, roughness: 0.5,
  })
  const roads = new THREE.Group()
  roads.position.y = ROAD_Y
  group.add(roads)

  function addRing(rIn, rOut, y = 0) {
    const m = new THREE.Mesh(new THREE.RingGeometry(rIn, rOut, 96), roadMat)
    m.rotation.x = -Math.PI / 2
    m.position.y = y
    roads.add(m)
    return m
  }
  addRing(2.05, 2.55)          // inner ring
  addRing(4.15, 4.65)          // outer ring
  /* plaza */
  const plaza = new THREE.Mesh(new THREE.CircleGeometry(1.05, 48), roadMat)
  plaza.rotation.x = -Math.PI / 2
  plaza.position.y = 0.005
  roads.add(plaza)
  /* radial avenues */
  for (const a of RADIAL_ANGLES) {
    const strip = new THREE.Mesh(new THREE.PlaneGeometry(4.7, 0.42), roadMat)
    strip.rotation.x = -Math.PI / 2
    strip.rotation.z = -a + Math.PI / 2
    strip.position.set(Math.cos(a) * 3.3, 0.002, Math.sin(a) * 3.3)
    roads.add(strip)
  }
  /* lane glow lines */
  function addLaneRing(r) {
    const m = new THREE.Mesh(new THREE.RingGeometry(r - 0.025, r + 0.025, 96), laneMat)
    m.rotation.x = -Math.PI / 2
    m.position.y = 0.012
    roads.add(m)
  }
  addLaneRing(2.3); addLaneRing(4.4); addLaneRing(1.0)
  for (const a of RADIAL_ANGLES) {
    const strip = new THREE.Mesh(new THREE.PlaneGeometry(4.7, 0.05), laneMat)
    strip.rotation.x = -Math.PI / 2
    strip.rotation.z = -a + Math.PI / 2
    strip.position.set(Math.cos(a) * 3.3, 0.014, Math.sin(a) * 3.3)
    roads.add(strip)
  }

  /* ============ buildings ============ */
  const facadeVariants = [
    makeFacadeTextures(rng, '#6b7484', ['#ffd9a0', '#ffe9c9', '#bfe8ff']),
    makeFacadeTextures(rng, '#3a5c80', ['#9fd8ff', '#cfeaff', '#7ec8ff']),
    makeFacadeTextures(rng, '#7d675a', ['#ffca7a', '#ffd9a0', '#ff9d5c']),
  ].map(v => new THREE.MeshStandardMaterial({
    map: v.map, emissiveMap: v.emissiveMap,
    emissive: 0xffffff, emissiveIntensity: 0,
    roughness: 0.75, metalness: 0.25,
  }))

  const boxGeo = new THREE.BoxGeometry(1, 1, 1)
  boxGeo.translate(0, 0.5, 0)
  const cylGeo = new THREE.CylinderGeometry(0.5, 0.55, 1, 10)
  cylGeo.translate(0, 0.5, 0)

  const buildings = []   // {obj, threshold, height}
  const placed = []      // {x,z,r} for spacing
  const tallCandidates = []

  function tryPlace(band, count, hMin, hMax, tBase) {
    let tries = 0, done = 0
    while (done < count && tries < 500) {
      tries++
      const a = rng() * Math.PI * 2
      const r = band[0] + rng() * (band[1] - band[0])
      const x = Math.cos(a) * r, z = Math.sin(a) * r
      /* keep radial road corridors clear */
      const roadAng = Math.atan2(z, x)
      let onRoad = false
      for (const ra of RADIAL_ANGLES) {
        let d = Math.abs(roadAng - ra)
        if (d > Math.PI) d = Math.PI * 2 - d
        if (d * r < 0.55) { onRoad = true; break }
      }
      if (onRoad) continue
      const h = lerp(hMin, hMax, rng())
      const footprint = 0.28 + rng() * 0.3
      let ok = true
      for (const p of placed) {
        const dx = p.x - x, dz = p.z - z
        if (Math.hypot(dx, dz) < (p.r + footprint) * 1.25) { ok = false; break }
      }
      if (!ok) continue
      placed.push({ x, z, r: footprint })

      const variant = facadeVariants[(rng() * facadeVariants.length) | 0]
      let obj
      const kind = rng()
      if (kind < 0.62) {
        obj = new THREE.Mesh(boxGeo, variant)
        obj.scale.set(footprint * 1.7, 0.001, footprint * 1.7)
      } else if (kind < 0.85) {
        obj = new THREE.Mesh(cylGeo, variant)
        obj.scale.set(footprint * 1.6, 0.001, footprint * 1.6)
      } else {
        /* setback tower */
        obj = new THREE.Group()
        const b1 = new THREE.Mesh(boxGeo, variant)
        b1.scale.set(footprint * 1.8, h * 0.55, footprint * 1.8)
        const b2 = new THREE.Mesh(boxGeo, variant)
        b2.scale.set(footprint * 1.25, h * 0.32, footprint * 1.25)
        b2.position.y = h * 0.55
        const b3 = new THREE.Mesh(boxGeo, variant)
        b3.scale.set(footprint * 0.8, h * 0.13, footprint * 0.8)
        b3.position.y = h * 0.87
        obj.add(b1, b2, b3)
        obj.userData.setback = true
      }
      if (!obj.userData.setback) obj.userData.h = h
      else obj.userData.h = h
      obj.position.set(x, ISLAND_Y, z)
      obj.rotation.y = rng() * Math.PI
      group.add(obj)
      const threshold = clamp(tBase + (1 - r / ISLAND_R) * 0.3 + rng() * 0.22, 0.08, 0.82)
      buildings.push({ obj, threshold, height: h, grown: 0 })
      tallCandidates.push({ obj, h, x, z, threshold })
      done++
    }
  }
  tryPlace([1.25, 2.0], 14, 1.1, 3.0, 0.12)    // inner band, tallest
  tryPlace([2.65, 4.05], 26, 0.7, 2.2, 0.22)   // middle band
  tryPlace([4.75, 5.6], 20, 0.4, 1.3, 0.34)    // outer band, low

  /* ============ central spire ============ */
  const spire = new THREE.Group()
  spire.position.set(0, ISLAND_Y, 0)
  group.add(spire)
  const spireMat = new THREE.MeshStandardMaterial({ color: 0x8fa8c8, roughness: 0.35, metalness: 0.8 })
  const sBase = new THREE.Mesh(new THREE.CylinderGeometry(0.62, 0.85, 0.9, 8), spireMat)
  sBase.position.y = 0.45
  const sMid = new THREE.Mesh(new THREE.CylinderGeometry(0.3, 0.5, 2.4, 8), spireMat)
  sMid.position.y = 2.1
  const sTop = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.26, 1.5, 8), spireMat)
  sTop.position.y = 4.0
  const sAnt = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.05, 1.3, 6),
    new THREE.MeshStandardMaterial({ color: 0xcfe4ff, emissive: 0x66d9ff, emissiveIntensity: 0.4 }))
  sAnt.position.y = 5.3
  spire.add(sBase, sMid, sTop, sAnt)

  const spireRingMat = new THREE.MeshStandardMaterial({
    color: 0x0d3340, emissive: 0x4fe3ff, emissiveIntensity: 0, roughness: 0.4, metalness: 0.5,
  })
  const spireRing1 = new THREE.Mesh(new THREE.TorusGeometry(0.62, 0.035, 8, 48), spireRingMat)
  spireRing1.rotation.x = Math.PI / 2
  spireRing1.position.y = 1.6
  const spireRing2 = new THREE.Mesh(new THREE.TorusGeometry(0.44, 0.03, 8, 48), spireRingMat)
  spireRing2.rotation.x = Math.PI / 2
  spireRing2.position.y = 3.1
  spire.add(spireRing1, spireRing2)

  const beaconTex = makeGlowTexture('rgba(255,90,90,1)')
  const spireBeacon = new THREE.Sprite(new THREE.SpriteMaterial({
    map: beaconTex, color: 0xff6a6a, transparent: true, opacity: 0,
    blending: THREE.AdditiveBlending, depthWrite: false,
  }))
  spireBeacon.scale.setScalar(0.7)
  spireBeacon.position.y = 6.0
  spire.add(spireBeacon)

  tallCandidates.sort((a, b) => b.h - a.h)
  const beacons = []
  for (const t of tallCandidates.slice(0, 6)) {
    const s = new THREE.Sprite(new THREE.SpriteMaterial({
      map: beaconTex, color: 0xff7b7b, transparent: true, opacity: 0,
      blending: THREE.AdditiveBlending, depthWrite: false,
    }))
    s.scale.setScalar(0.4)
    s.position.set(t.x, ISLAND_Y + t.h + 0.12, t.z)
    group.add(s)
    beacons.push({ sprite: s, target: t })
  }

  /* ============ rocks & dead trees (wasteland) ============ */
  const rockMat = new THREE.MeshStandardMaterial({ color: 0x6b5d4d, roughness: 1 })
  const rockGeo = new THREE.DodecahedronGeometry(0.16, 0)
  const rocks = []
  for (let i = 0; i < 14; i++) {
    const a = rng() * Math.PI * 2, r = 1 + rng() * 4.7
    const m = new THREE.Mesh(rockGeo, rockMat)
    m.position.set(Math.cos(a) * r, ISLAND_Y + 0.05, Math.sin(a) * r)
    m.rotation.set(rng() * 3, rng() * 3, rng() * 3)
    m.scale.setScalar(0.5 + rng() * 1.1)
    group.add(m)
    rocks.push(m)
  }

  const deadMat = new THREE.MeshStandardMaterial({ color: 0x40342a, roughness: 1 })
  const deadTrees = []
  for (let i = 0; i < 7; i++) {
    const a = rng() * Math.PI * 2, r = 1.4 + rng() * 4.2
    const t = new THREE.Group()
    const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.05, 0.55, 5), deadMat)
    trunk.position.y = 0.27
    t.add(trunk)
    for (let b = 0; b < 3; b++) {
      const br = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.025, 0.3, 4), deadMat)
      br.position.y = 0.42 + b * 0.06
      br.rotation.z = (rng() - 0.5) * 1.6
      br.rotation.x = (rng() - 0.5) * 1.2
      br.position.x = (rng() - 0.5) * 0.12
      t.add(br)
    }
    t.position.set(Math.cos(a) * r, ISLAND_Y, Math.sin(a) * r)
    group.add(t)
    deadTrees.push(t)
  }

  /* living trees (late growth) */
  const treeTrunkMat = new THREE.MeshStandardMaterial({ color: 0x5d4630, roughness: 1 })
  const treeTopMat = new THREE.MeshStandardMaterial({ color: 0x3fae6a, roughness: 0.8 })
  const liveTrees = []
  for (let i = 0; i < 16; i++) {
    const a = rng() * Math.PI * 2, r = 2.7 + rng() * 3.1
    const t = new THREE.Group()
    const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.05, 0.3, 5), treeTrunkMat)
    trunk.position.y = 0.15
    const top = new THREE.Mesh(new THREE.ConeGeometry(0.16, 0.42, 7), treeTopMat)
    top.position.y = 0.48
    t.add(trunk, top)
    t.position.set(Math.cos(a) * r, ISLAND_Y, Math.sin(a) * r)
    t.scale.setScalar(0.001)
    group.add(t)
    liveTrees.push({ obj: t, threshold: 0.55 + rng() * 0.3 })
  }

  /* ============ street lamps (instanced) ============ */
  const lampSpots = []
  for (let i = 0; i < 12; i++) {
    const a = (i / 12) * Math.PI * 2 + 0.26
    lampSpots.push({ x: Math.cos(a) * 4.4, z: Math.sin(a) * 4.4 })
  }
  for (let i = 0; i < 8; i++) {
    const a = (i / 8) * Math.PI * 2
    lampSpots.push({ x: Math.cos(a) * 2.3, z: Math.sin(a) * 2.3 })
  }
  const poleGeo = new THREE.CylinderGeometry(0.018, 0.028, 0.55, 5)
  poleGeo.translate(0, 0.27, 0)
  const poleMesh = new THREE.InstancedMesh(poleGeo,
    new THREE.MeshStandardMaterial({ color: 0x39424f, roughness: 0.6, metalness: 0.6 }), lampSpots.length)
  const bulbMat = new THREE.MeshStandardMaterial({
    color: 0x111a22, emissive: 0xffd9a0, emissiveIntensity: 0, roughness: 0.4,
  })
  const bulbGeo = new THREE.SphereGeometry(0.05, 8, 8)
  const bulbMesh = new THREE.InstancedMesh(bulbGeo, bulbMat, lampSpots.length)
  group.add(poleMesh, bulbMesh)
  const lampDummy = new THREE.Object3D()

  /* ============ cars (instanced) ============ */
  const CAR_N = 44
  const carBodyGeo = new THREE.BoxGeometry(0.15, 0.07, 0.3)
  const carBodyMat = new THREE.MeshStandardMaterial({ roughness: 0.3, metalness: 0.7 })
  const carBody = new THREE.InstancedMesh(carBodyGeo, carBodyMat, CAR_N)
  const glowGeo = new THREE.BoxGeometry(0.13, 0.035, 0.03)
  glowGeo.translate(0, 0.005, 0.16)
  const glowMat = new THREE.MeshBasicMaterial({
    transparent: true, opacity: 0.9, blending: THREE.AdditiveBlending, depthWrite: false,
  })
  const carGlow = new THREE.InstancedMesh(glowGeo, glowMat, CAR_N)
  group.add(carBody, carGlow)

  const carColors = [0x66e0ff, 0xffb35c, 0xff7bd5, 0x9dffb0, 0xfff3c4, 0x8f9dff]
  const glowColors = [0x9fe8ff, 0xffd9a0, 0xffc4ee, 0xd6ffe4, 0xffffff, 0xc4ccff]
  const cars = []
  const dummyColor = new THREE.Color()
  for (let i = 0; i < CAR_N; i++) {
    const type = i < 16 ? 'ringA' : i < 32 ? 'ringB' : 'radial'
    let lane, speed, dir, phase
    if (type === 'ringA' || type === 'ringB') {
      const baseR = type === 'ringA' ? 2.3 : 4.4
      dir = i % 2 === 0 ? 1 : -1
      lane = baseR + dir * 0.11
      speed = (type === 'ringA' ? 0.5 : 0.65) + rng() * 0.25
      phase = rng() * Math.PI * 2
    } else {
      const ra = RADIAL_ANGLES[(i - 32) % RADIAL_ANGLES.length]
      dir = (i % 2 === 0) ? 1 : -1
      lane = ra
      speed = 0.8 + rng() * 0.5
      phase = rng()
    }
    cars.push({ type, lane, speed, dir, phase, r: lane })
    carBody.setColorAt(i, dummyColor.setHex(carColors[i % carColors.length]))
    carGlow.setColorAt(i, dummyColor.setHex(glowColors[i % glowColors.length]))
  }
  carBody.instanceColor.needsUpdate = true
  carGlow.instanceColor.needsUpdate = true

  /* ============ drones (sky traffic, late stage) ============ */
  const droneMat = new THREE.MeshStandardMaterial({
    color: 0x183040, emissive: 0x59e8ff, emissiveIntensity: 1.4, roughness: 0.3, metalness: 0.6,
  })
  const droneGeo = new THREE.OctahedronGeometry(0.09, 0)
  const droneGlowTex = makeGlowTexture('rgba(120,230,255,0.9)')
  const drones = []
  for (let i = 0; i < 6; i++) {
    const d = new THREE.Mesh(droneGeo, droneMat)
    const s = new THREE.Sprite(new THREE.SpriteMaterial({
      map: droneGlowTex, color: 0x7fe4ff, transparent: true, opacity: 0.7,
      blending: THREE.AdditiveBlending, depthWrite: false,
    }))
    s.scale.setScalar(0.55)
    d.add(s)
    group.add(d)
    drones.push({
      obj: d, r: 2.4 + rng() * 2.6, h: 1.9 + rng() * 1.9,
      speed: (0.25 + rng() * 0.3) * (rng() < 0.5 ? 1 : -1),
      phase: rng() * Math.PI * 2, bob: rng() * Math.PI * 2,
    })
  }

  /* ============ per-frame update ============ */
  const dummy = new THREE.Object3D()
  const zeroScale = new THREE.Vector3(0.0001, 0.0001, 0.0001)

  function update(simTime, simDt, g, nightF, stormMix) {
    /* terrain greening */
    groundMat.color.copy(DRY).lerp(LUSH, smoothstep(0.35, 0.95, g) * 0.75)

    /* rocks pop in early */
    const rockIn = smoothstep(0.0, 0.08, g)
    for (const r of rocks) r.scale.setScalar((0.5 + (r.id % 7) / 7) * rockIn + 0.0001)

    /* dead trees wither away as construction starts */
    const deadOut = 1 - smoothstep(0.15, 0.45, g)
    for (const t of deadTrees) {
      t.scale.setScalar(Math.max(deadOut, 0.0001))
      t.visible = deadOut > 0.01
    }

    /* roads fade in */
    const roadIn = smoothstep(0.35, 0.58, g)
    roadMat.opacity = roadIn
    roads.visible = roadIn > 0.01

    /* lane glow + window lights */
    const lightsPhase = smoothstep(0.58, 0.78, g)
    const glowAmt = lightsPhase * (0.35 + 1.5 * nightF) * (1 - stormMix * 0.3)
    laneMat.opacity = lightsPhase * (0.5 + 0.5 * nightF)
    laneMat.emissiveIntensity = glowAmt * 2.2
    for (const m of facadeVariants) m.emissiveIntensity = clamp(glowAmt, 0, 1.7)
    bulbMat.emissiveIntensity = lightsPhase * (0.4 + 2.4 * nightF)
    spireRingMat.emissiveIntensity = lightsPhase * (0.8 + 1.6 * nightF)
    sAnt.material.emissiveIntensity = 0.3 + lightsPhase * 2

    /* buildings grow */
    for (const b of buildings) {
      const t = smoothstep(b.threshold, b.threshold + 0.07, g)
      b.grown = t
      if (b.obj.userData.setback) {
        b.obj.scale.y = Math.max(t, 0.0001)
      } else {
        b.obj.scale.y = Math.max(b.height * t, 0.0001)
      }
      b.obj.visible = t > 0.005
    }

    /* spire grows first */
    const spireT = smoothstep(0.05, 0.4, g)
    spire.scale.y = Math.max(spireT, 0.0001)
    spire.visible = spireT > 0.005
    spireRing1.rotation.z = simTime * 0.8
    spireRing2.rotation.z = -simTime * 1.2
    const blink = (Math.sin(simTime * 3.2) > 0.4) ? 1 : 0.08
    spireBeacon.material.opacity = spireT * blink * (0.35 + 0.65 * nightF) * lightsPhase + spireT * 0.15

    /* rooftop beacons */
    for (const bc of beacons) {
      const on = bc.target.grown > 0.9 && lightsPhase > 0.3
      const bl = (Math.sin(simTime * 2.4 + bc.target.x * 7) > 0.55) ? 1 : 0.05
      bc.sprite.material.opacity = on ? bl * (0.3 + 0.7 * nightF) : 0
    }

    /* live trees */
    for (const t of liveTrees) {
      const s = smoothstep(t.threshold, t.threshold + 0.12, g)
      t.obj.scale.setScalar(Math.max(s, 0.0001))
      t.obj.visible = s > 0.01
    }

    /* street lamps rise */
    const lampIn = smoothstep(0.55, 0.72, g)
    for (let i = 0; i < lampSpots.length; i++) {
      const s = lampSpots[i]
      const sc = Math.max(lampIn, 0.0001)
      lampDummy.position.set(s.x, ROAD_Y, s.z)
      lampDummy.scale.set(sc, sc, sc)
      lampDummy.rotation.set(0, 0, 0)
      lampDummy.updateMatrix()
      poleMesh.setMatrixAt(i, lampDummy.matrix)
      lampDummy.position.y = ROAD_Y + 0.55 * sc
      lampDummy.scale.setScalar(Math.max(sc, 0.0001))
      lampDummy.updateMatrix()
      bulbMesh.setMatrixAt(i, lampDummy.matrix)
    }
    poleMesh.instanceMatrix.needsUpdate = true
    bulbMesh.instanceMatrix.needsUpdate = true

    /* cars */
    const active = Math.floor(smoothstep(0.68, 0.95, g) * CAR_N)
    const speedF = (1 - stormMix * 0.45)
    glowMat.opacity = 0.25 + 0.7 * clamp(nightF + stormMix * 0.6, 0, 1) * lightsPhase + 0.15
    for (let i = 0; i < CAR_N; i++) {
      const c = cars[i]
      if (i >= active) {
        dummy.position.set(0, -999, 0)
        dummy.scale.copy(zeroScale)
        dummy.updateMatrix()
        carBody.setMatrixAt(i, dummy.matrix)
        carGlow.setMatrixAt(i, dummy.matrix)
        continue
      }
      let x, z, ry
      if (c.type === 'ringA' || c.type === 'ringB') {
        const th = c.phase + simTime * c.speed * c.dir / c.lane * 1.4
        x = Math.cos(th) * c.lane
        z = Math.sin(th) * c.lane
        const tx = -Math.sin(th) * c.dir, tz = Math.cos(th) * c.dir
        ry = Math.atan2(tx, tz)
      } else {
        /* ping-pong along radial avenue */
        const span = 4.6
        const raw = (c.phase + simTime * c.speed * 0.14) % 2
        const u = raw > 1 ? 2 - raw : raw
        const outDir = raw > 1 ? -1 : 1
        const dist = 1.0 + u * span
        x = Math.cos(c.lane) * dist
        z = Math.sin(c.lane) * dist
        ry = Math.atan2(Math.cos(c.lane) * outDir, Math.sin(c.lane) * outDir)
      }
      dummy.position.set(x, ROAD_Y + 0.05, z)
      dummy.rotation.set(0, ry, 0)
      dummy.scale.setScalar(1)
      dummy.updateMatrix()
      carBody.setMatrixAt(i, dummy.matrix)
      carGlow.setMatrixAt(i, dummy.matrix)
    }
    carBody.instanceMatrix.needsUpdate = true
    carGlow.instanceMatrix.needsUpdate = true

    /* drones */
    const droneIn = smoothstep(0.85, 1.0, g)
    for (const d of drones) {
      const th = d.phase + simTime * d.speed * 0.35
      const y = ISLAND_Y + d.h + Math.sin(simTime * 1.3 + d.bob) * 0.15
      d.obj.position.set(Math.cos(th) * d.r, y, Math.sin(th) * d.r)
      d.obj.rotation.y = simTime * 2 + d.phase
      const sc = Math.max(droneIn, 0.0001)
      d.obj.scale.setScalar(sc)
      d.obj.visible = droneIn > 0.01
    }

    /* storm wind sway on tall spire */
    if (stormMix > 0.05) {
      spire.rotation.z = Math.sin(simTime * 5.5) * 0.012 * stormMix
      spire.rotation.x = Math.cos(simTime * 4.7) * 0.01 * stormMix
    } else {
      spire.rotation.z = 0; spire.rotation.x = 0
    }
  }

  return { group, update, ISLAND_Y, ISLAND_R }
}