import * as THREE from 'three'
import { SKY_VERT, SKY_FRAG, STARS_VERT, STARS_FRAG, MOON_VERT, MOON_FRAG } from './shaders.js'

function makeStars(count, rMin, rMax, sizeMin, sizeMax) {
  const pos = new Float32Array(count * 3)
  const size = new Float32Array(count)
  const phase = new Float32Array(count)
  for (let i = 0; i < count; i++) {
    const r = rMin + Math.random() * (rMax - rMin)
    const th = Math.random() * Math.PI * 2
    const ph = Math.acos(2 * Math.random() - 1)
    pos[i*3]   = r * Math.sin(ph) * Math.cos(th)
    pos[i*3+1] = r * Math.cos(ph)
    pos[i*3+2] = r * Math.sin(ph) * Math.sin(th)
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
      uOpacity: { value: 1 },
      uColor: { value: new THREE.Color('#ffffff') },
    },
  })
  return new THREE.Points(geo, mat)
}

function makeRingTexture() {
  const c = document.createElement('canvas')
  c.width = 256; c.height = 8
  const g = c.getContext('2d')
  const grad = g.createLinearGradient(0, 0, 256, 0)
  grad.addColorStop(0.00, 'rgba(180,140,255,0)')
  grad.addColorStop(0.12, 'rgba(200,160,255,0.55)')
  grad.addColorStop(0.30, 'rgba(255,255,255,0.15)')
  grad.addColorStop(0.42, 'rgba(210,170,255,0.7)')
  grad.addColorStop(0.55, 'rgba(150,110,230,0.25)')
  grad.addColorStop(0.72, 'rgba(230,200,255,0.6)')
  grad.addColorStop(0.9,  'rgba(170,130,240,0.3)')
  grad.addColorStop(1.00, 'rgba(160,120,240,0)')
  g.fillStyle = grad
  g.fillRect(0, 0, 256, 8)
  const tex = new THREE.CanvasTexture(c)
  tex.wrapS = THREE.ClampToEdgeWrapping
  return tex
}

const DUST_COUNT = 380

export class Sky {
  constructor(scene) {
    this.scene = scene

    // 天空穹顶
    const domeGeo = new THREE.SphereGeometry(120, 48, 32)
    this.domeMat = new THREE.ShaderMaterial({
      vertexShader: SKY_VERT,
      fragmentShader: SKY_FRAG,
      side: THREE.BackSide,
      depthWrite: false,
      uniforms: {
        uTop: { value: new THREE.Color() },
        uBottom: { value: new THREE.Color() },
        uNebula: { value: new THREE.Color() },
        uNebulaI: { value: 0.5 },
        uAurora: { value: new THREE.Color('#000000') },
        uAuroraI: { value: 0 },
        uTime: { value: 0 },
      },
    })
    this.dome = new THREE.Mesh(domeGeo, this.domeMat)
    this.dome.renderOrder = -10
    scene.add(this.dome)

    // 双层星场
    this.starsA = makeStars(1500, 70, 110, 0.8, 1.8)
    this.starsB = makeStars(260, 60, 100, 2.2, 4.2)
    scene.add(this.starsA, this.starsB)

    // 晶环（晶簇之梦）
    const ringGeo = new THREE.RingGeometry(3.3, 5.6, 128, 1)
    // 让贴图沿半径方向变化：重写 uv，u = 径向
    const uv = ringGeo.attributes.uv
    const p = ringGeo.attributes.position
    for (let i = 0; i < uv.count; i++) {
      const r = Math.hypot(p.getX(i), p.getY(i))
      uv.setXY(i, (r - 3.3) / (5.6 - 3.3), 0.5)
    }
    this.ringMat = new THREE.MeshBasicMaterial({
      map: makeRingTexture(),
      transparent: true,
      opacity: 0,
      side: THREE.DoubleSide,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    })
    this.ring = new THREE.Mesh(ringGeo, this.ringMat)
    this.ring.rotation.x = -Math.PI / 2 + 0.42
    scene.add(this.ring)

    // 月亮
    this.moonMat = new THREE.ShaderMaterial({
      vertexShader: MOON_VERT,
      fragmentShader: MOON_FRAG,
      uniforms: {
        uColor: { value: new THREE.Color('#cfd8e4') },
        uLightDir: { value: new THREE.Vector3(0.4, 0.3, 1) },
      },
    })
    this.moon = new THREE.Mesh(new THREE.SphereGeometry(0.55, 32, 32), this.moonMat)
    this.moon.scale.setScalar(0)
    scene.add(this.moon)

    // 环境尘埃（每个梦境的参数化粒子层）
    const pos = new Float32Array(DUST_COUNT * 3)
    const size = new Float32Array(DUST_COUNT)
    const phase = new Float32Array(DUST_COUNT)
    this.p = []
    for (let i = 0; i < DUST_COUNT; i++) {
      this.p.push({
        th: Math.random() * Math.PI * 2,
        ph: Math.acos(2 * Math.random() - 1),
        r: 2.9 + Math.random() * 3.4,
        sp: (Math.random() - 0.5) * 0.16,
        ph2: Math.random() * Math.PI * 2,
      })
      size[i] = 0.8 + Math.random() * 1.6
      phase[i] = Math.random() * Math.PI * 2
      pos[i*3] = 0; pos[i*3+1] = 0; pos[i*3+2] = 0
    }
    const geo = new THREE.BufferGeometry()
    geo.setAttribute('position', new THREE.BufferAttribute(pos, 3))
    geo.setAttribute('aSize', new THREE.BufferAttribute(size, 1))
    geo.setAttribute('aPhase', new THREE.BufferAttribute(phase, 1))
    this.dustMat = new THREE.ShaderMaterial({
      vertexShader: STARS_VERT,
      fragmentShader: STARS_FRAG,
      transparent: true,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
      uniforms: {
        uTime: { value: 0 },
        uOpacity: { value: 0 },
        uColor: { value: new THREE.Color() },
      },
    })
    this.dust = new THREE.Points(geo, this.dustMat)
    scene.add(this.dust)
  }

  apply(vis, t) {
    const du = this.domeMat.uniforms
    du.uTop.value.copy(vis.sky.top)
    du.uBottom.value.copy(vis.sky.bottom)
    du.uNebula.value.copy(vis.sky.nebula)
    du.uNebulaI.value = vis.sky.nebulaI
    du.uAurora.value.copy(vis.sky.aurora)
    du.uAuroraI.value = vis.sky.auroraI
    du.uTime.value = t

    for (const s of [this.starsA, this.starsB]) {
      const u = s.material.uniforms
      u.uTime.value = t
      u.uOpacity.value = vis.sky.stars
      u.uColor.value.copy(vis.sky.starColor)
    }

    this.ringMat.opacity = vis.sky.ring * 0.85
    this.ring.rotation.z = t * 0.02

    const ms = vis.sky.moon
    this.moon.scale.setScalar(ms < 0.001 ? 0 : ms)
    const ma = t * 0.06
    this.moon.position.set(Math.cos(ma) * 9.5, 1.6 + Math.sin(ma) * 1.2, Math.sin(ma) * 9.5)
    this.moonMat.uniforms.uLightDir.value.copy(vis.lightDir)
  }

  updateDust(vis, t, dt) {
    const attr = this.dust.geometry.attributes.position
    const arr = attr.array
    const { speed, rise } = vis.dust
    for (let i = 0; i < DUST_COUNT; i++) {
      const d = this.p[i]
      d.th += d.sp * speed * 12 * dt
      const ph = d.ph + Math.sin(t * 0.1 + d.ph2) * 0.25
      // rise: 正数向上飘（灰烬），负数向下落（雪）；三角波平滑循环
      const cyc = (t * (0.15 + speed * 0.5) + d.ph2) % 1.0
      const tri = 1 - Math.abs(2 * cyc - 1)
      const y = d.r * Math.cos(ph) + rise * tri * 2.4
      const rr = d.r + Math.sin(t * 0.2 + d.ph2) * 0.3
      arr[i*3]   = rr * Math.sin(ph) * Math.cos(d.th)
      arr[i*3+1] = y
      arr[i*3+2] = rr * Math.sin(ph) * Math.sin(d.th)
    }
    attr.needsUpdate = true
    const u = this.dustMat.uniforms
    u.uTime.value = t
    u.uOpacity.value = vis.dust.opacity
    u.uColor.value.copy(vis.dust.color)
  }
}
