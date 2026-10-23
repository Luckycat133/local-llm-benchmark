import * as THREE from 'three'
import { STARS_VERT, STARS_FRAG } from './shaders.js'

function glowTexture() {
  const c = document.createElement('canvas')
  c.width = c.height = 64
  const g = c.getContext('2d')
  const grad = g.createRadialGradient(32, 32, 0, 32, 32, 32)
  grad.addColorStop(0, 'rgba(255,255,255,1)')
  grad.addColorStop(0.35, 'rgba(255,255,255,0.45)')
  grad.addColorStop(1, 'rgba(255,255,255,0)')
  g.fillStyle = grad
  g.fillRect(0, 0, 64, 64)
  return new THREE.CanvasTexture(c)
}
// 延迟创建（需要 DOM）
let _glow = null
function glowTex() {
  if (!_glow) _glow = glowTexture()
  return _glow
}

function pointCloud(scene, count, sizeMin, sizeMax, baseOpacity) {
  const pos = new Float32Array(count * 3)
  const size = new Float32Array(count)
  const phase = new Float32Array(count)
  for (let i = 0; i < count; i++) {
    size[i] = sizeMin + Math.random() * (sizeMax - sizeMin)
    phase[i] = Math.random() * Math.PI * 2
  }
  const geo = new THREE.BufferGeometry()
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3))
  geo.setAttribute('aSize', new THREE.BufferAttribute(size, 1))
  geo.setAttribute('aPhase', new THREE.BufferAttribute(phase, 1))
  const mat = new THREE.ShaderMaterial({
    vertexShader: STARS_VERT,
    fragmentShader: STARS_FRAG,
    transparent: true,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
    uniforms: {
      uTime: { value: 0 },
      uOpacity: { value: baseOpacity },
      uColor: { value: new THREE.Color('#ffffff') },
    },
  })
  const points = new THREE.Points(geo, mat)
  points.frustumCulled = false
  scene.add(points)
  return { points, mat, pos, phase, baseOpacity }
}

function fadeMats(list, f) {
  for (const m of list) {
    if (m.uniform) m.uniform.value = m.base * f
    else m.opacity = m.base * f
  }
}

// ---------- 清醒：轨道微光 ----------
function makeSparks(scene) {
  const n = 14
  const sys = pointCloud(scene, n, 1.4, 2.6, 0.5)
  const data = []
  for (let i = 0; i < n; i++) {
    data.push({ r: 3.0 + Math.random() * 1.6, sp: 0.15 + Math.random() * 0.2, ph: Math.random() * 6.28, y: (Math.random() - 0.5) * 2.5 })
  }
  const mats = [{ uniform: sys.mat.uniforms.uOpacity, base: sys.baseOpacity }]
  return {
    fade: (f) => { fadeMats(mats, f); sys.points.visible = f > 0.01 },
    update: (t, dt) => {
      sys.mat.uniforms.uTime.value = t
      for (let i = 0; i < n; i++) {
        const d = data[i]
        const a = t * d.sp + d.ph
        sys.pos[i*3]   = Math.cos(a) * d.r
        sys.pos[i*3+1] = d.y + Math.sin(t * 0.4 + d.ph) * 0.4
        sys.pos[i*3+2] = Math.sin(a) * d.r
      }
      sys.points.geometry.attributes.position.needsUpdate = true
    },
  }
}

// ---------- 潮汐：磷光水母 ----------
function makeJellies(scene) {
  const N = 7
  const group = new THREE.Group()
  scene.add(group)
  const meshMat = new THREE.MeshBasicMaterial({
    color: '#7fe8ff', transparent: true, opacity: 0.4,
    blending: THREE.AdditiveBlending, depthWrite: false,
  })
  const sprMat = new THREE.SpriteMaterial({
    map: glowTex(), color: '#4fd8ff', transparent: true, opacity: 0.35,
    blending: THREE.AdditiveBlending, depthWrite: false,
  })
  const items = []
  for (let i = 0; i < N; i++) {
    const m = new THREE.Mesh(new THREE.IcosahedronGeometry(0.13 + Math.random() * 0.09, 1), meshMat)
    const s = new THREE.Sprite(sprMat)
    s.scale.setScalar(0.9)
    m.add(s)
    group.add(m)
    items.push({ m, r: 3.3 + i * 0.14, sp: 0.1 + Math.random() * 0.08, ph: (i / N) * 6.28, bob: Math.random() * 6.28 })
  }
  const mats = [
    { opacity: meshMat, base: 0.4 },
    { opacity: sprMat, base: 0.35 },
  ]
  return {
    fade: (f) => { fadeMats(mats, f); group.visible = f > 0.01 },
    update: (t) => {
      for (const it of items) {
        const a = t * it.sp + it.ph
        it.m.position.set(Math.cos(a) * it.r, Math.sin(t * 0.5 + it.bob) * 1.1, Math.sin(a) * it.r)
        const pulse = 1 + 0.28 * Math.sin(t * 1.8 + it.bob)
        it.m.scale.set(pulse, 1.3 * (2 - pulse), pulse)
      }
    },
  }
}

// ---------- 熔炉：上升的余烬 ----------
function makeEmbers(scene) {
  const n = 90
  const sys = pointCloud(scene, n, 1.2, 2.6, 0.9)
  sys.mat.uniforms.uColor.value.set('#ff8a3d')
  const data = []
  for (let i = 0; i < n; i++) {
    const a = Math.random() * 6.28
    const r = 2.3 + Math.random() * 1.2
    data.push({ x: Math.cos(a) * r, z: Math.sin(a) * r, y: 2.3 + Math.random() * 4.5, vy: 0.3 + Math.random() * 0.7, ph: Math.random() * 6.28 })
  }
  const mats = [{ uniform: sys.mat.uniforms.uOpacity, base: sys.baseOpacity }]
  return {
    fade: (f) => { fadeMats(mats, f); sys.points.visible = f > 0.01 },
    update: (t, dt) => {
      sys.mat.uniforms.uTime.value = t
      for (let i = 0; i < n; i++) {
        const d = data[i]
        d.y += d.vy * dt
        if (d.y > 7.2) { d.y = 2.3; d.ph = Math.random() * 6.28 }
        const w = Math.sin(t * 1.3 + d.ph) * 0.25
        sys.pos[i*3]   = d.x + w
        sys.pos[i*3+1] = d.y
        sys.pos[i*3+2] = d.z + Math.cos(t * 1.1 + d.ph) * 0.25
      }
      sys.points.geometry.attributes.position.needsUpdate = true
    },
  }
}

// ---------- 晶簇：轨道晶体碎片 ----------
function makeCrystals(scene) {
  const N = 14
  const geo = new THREE.TetrahedronGeometry(0.13)
  const mat = new THREE.MeshBasicMaterial({
    color: '#e2ccff', transparent: true, opacity: 0.85,
    blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide,
  })
  const mesh = new THREE.InstancedMesh(geo, mat, N)
  mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage)
  mesh.frustumCulled = false
  scene.add(mesh)
  const dummy = new THREE.Object3D()
  const data = []
  for (let i = 0; i < N; i++) {
    data.push({
      r: 3.1 + Math.random() * 1.7,
      sp: (0.08 + Math.random() * 0.14) * (Math.random() > 0.5 ? 1 : -1),
      ph: Math.random() * 6.28,
      inc: (Math.random() - 0.5) * 1.2,
      rs: 0.5 + Math.random() * 2,
      sc: 0.7 + Math.random() * 1.1,
    })
  }
  return {
    fade: (f) => { mat.opacity = 0.85 * f; mesh.visible = f > 0.01 },
    update: (t) => {
      for (let i = 0; i < N; i++) {
        const d = data[i]
        const a = t * d.sp + d.ph
        dummy.position.set(
          Math.cos(a) * d.r,
          Math.sin(a) * d.r * Math.sin(d.inc) + Math.sin(t * 0.5 + d.ph) * 0.3,
          Math.sin(a) * d.r * Math.cos(d.inc)
        )
        dummy.rotation.set(t * d.rs, t * d.rs * 0.7 + d.ph, 0)
        dummy.scale.setScalar(d.sc)
        dummy.updateMatrix()
        mesh.setMatrixAt(i, dummy.matrix)
      }
      mesh.instanceMatrix.needsUpdate = true
    },
  }
}

// ---------- 萤林：流萤群 ----------
function makeFireflies(scene) {
  const n = 170
  const sys = pointCloud(scene, n, 1.0, 2.0, 0.85)
  sys.mat.uniforms.uColor.value.set('#8dffab')
  const A = 5
  const attrs = []
  for (let i = 0; i < A; i++) {
    attrs.push({ r: 3.4 + Math.random() * 1.2, sp: 0.14 + Math.random() * 0.1, ph: Math.random() * 6.28, y: (Math.random() - 0.5) * 2.4, bob: Math.random() * 6.28 })
  }
  const data = []
  for (let i = 0; i < n; i++) {
    data.push({ ax: i % A, x: 0, y: 0, z: 0, ox: (Math.random() - 0.5) * 1.4, oy: (Math.random() - 0.5) * 1.4, oz: (Math.random() - 0.5) * 1.4, ph: Math.random() * 6.28 })
  }
  const mats = [{ uniform: sys.mat.uniforms.uOpacity, base: sys.baseOpacity }]
  return {
    fade: (f) => { fadeMats(mats, f); sys.points.visible = f > 0.01 },
    update: (t, dt) => {
      sys.mat.uniforms.uTime.value = t
      const at = []
      for (const a of attrs) {
        const an = t * a.sp + a.ph
        at.push([Math.cos(an) * a.r, a.y + Math.sin(t * 0.4 + a.bob) * 0.7, Math.sin(an) * a.r])
      }
      for (let i = 0; i < n; i++) {
        const d = data[i]
        const a = at[d.ax]
        const tx = a[0] + d.ox + Math.sin(t * 1.7 + d.ph) * 0.5
        const ty = a[1] + d.oy + Math.cos(t * 1.3 + d.ph) * 0.5
        const tz = a[2] + d.oz + Math.sin(t * 1.1 + d.ph * 2.0) * 0.5
        const k = 1 - Math.exp(-dt * 1.6)
        d.x += (tx - d.x) * k
        d.y += (ty - d.y) * k
        d.z += (tz - d.z) * k
        sys.pos[i*3] = d.x; sys.pos[i*3+1] = d.y; sys.pos[i*3+2] = d.z
      }
      sys.points.geometry.attributes.position.needsUpdate = true
    },
  }
}

// ---------- 寂白：白鸟 ----------
function makeDoves(scene) {
  const N = 9
  const geo = new THREE.TetrahedronGeometry(0.1)
  geo.scale(1.8, 0.5, 1.2)
  const mat = new THREE.MeshBasicMaterial({
    color: '#fffaf0', transparent: true, opacity: 0.85, side: THREE.DoubleSide, depthWrite: false,
  })
  const group = new THREE.Group()
  scene.add(group)
  const items = []
  for (let i = 0; i < N; i++) {
    const m = new THREE.Mesh(geo, mat)
    group.add(m)
    items.push({ m, r: 3.6 + Math.random() * 1.8, sp: 0.1 + Math.random() * 0.12, ph: (i / N) * 6.28, y: 0.6 + Math.random() * 2.2 })
  }
  const next = new THREE.Vector3()
  return {
    fade: (f) => { mat.opacity = 0.85 * f; group.visible = f > 0.01 },
    update: (t, dt) => {
      for (const it of items) {
        const a = t * it.sp + it.ph
        const x = Math.cos(a) * it.r
        const y = it.y + Math.sin(t * 0.6 + it.ph) * 0.5
        const z = Math.sin(a) * it.r
        it.m.position.set(x, y, z)
        // 朝轨道切线方向
        const a2 = a + 0.1 * Math.sign(it.sp)
        next.set(Math.cos(a2) * it.r, y, Math.sin(a2) * it.r)
        it.m.lookAt(next)
        // 振翅
        const flap = Math.sin(t * 4.5 + it.ph * 3) * 0.45
        it.m.scale.set(1, 1 + flap, 1)
        it.m.rotateX(flap * 0.6)
      }
    },
  }
}

const BUILDERS = {
  sparks: makeSparks,
  jellies: makeJellies,
  embers: makeEmbers,
  crystals: makeCrystals,
  fireflies: makeFireflies,
  doves: makeDoves,
}

export function buildCreatures(scene) {
  const systems = {}
  for (const [key, fn] of Object.entries(BUILDERS)) {
    const sys = fn(scene)
    sys.fade(0)
    systems[key] = sys
  }
  return systems
}
