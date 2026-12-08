import './style.css'
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { Sky } from 'three/examples/jsm/objects/Sky.js'
import { Water } from 'three/examples/jsm/objects/Water.js'
import GUI from 'lil-gui'

/* ============================================================
   海洋风景画 —— Three.js 写实海洋场景
   大气散射天空 / 反射折射海面 / 程序化云层 / 星空 / 远岛 / 海鸥
   ============================================================ */

// ---------- 基础 ----------

const app = document.querySelector('#app')
app.innerHTML = `
  <div class="overlay">
    <div class="title"><h1>海 洋</h1><p>OCEAN &mdash; A LIVING SEASCAPE</p></div>
    <div class="hint" id="hint">拖拽旋转视角 · 滚轮缩放 · 右上角面板调节天色与海浪</div>
  </div>
  <div class="loading" id="loading">正在生成海洋 …</div>
`

const renderer = new THREE.WebGLRenderer({ antialias: true })
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
renderer.setSize(window.innerWidth, window.innerHeight)
renderer.toneMapping = THREE.ACESFilmicToneMapping
renderer.toneMappingExposure = 0.5
app.appendChild(renderer.domElement)

const scene = new THREE.Scene()
const camera = new THREE.PerspectiveCamera(55, window.innerWidth / window.innerHeight, 1, 2000000)
camera.position.set(-60, 24, 140)

const controls = new OrbitControls(camera, renderer.domElement)
controls.target.set(0, 12, 0)
controls.enableDamping = true
controls.dampingFactor = 0.04
controls.minDistance = 30
controls.maxDistance = 900
controls.maxPolarAngle = Math.PI * 0.495 // 不允许钻到水面以下
controls.autoRotate = true
controls.autoRotateSpeed = 0.25
controls.update()

scene.fog = new THREE.FogExp2(0x8fa8bd, 0.00016)

// ---------- 工具 ----------

function mulberry32(seed) {
  let a = seed >>> 0
  return function () {
    a |= 0
    a = (a + 0x6d2b79f5) | 0
    let t = Math.imul(a ^ (a >>> 15), 1 | a)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

const rand = mulberry32(20261209)
const lerp = THREE.MathUtils.lerp
const clamp = THREE.MathUtils.clamp
const DEG = Math.PI / 180

// ---------- 程序化海浪法线贴图（可平铺） ----------
// 用一组整数波矢的正弦波叠加出高度场，再差分求法线。
// 整数波矢保证贴图四边无缝平铺，Water.js 会用不同速度/缩放采样它。

function makeWaterNormalTexture(size = 512) {
  const waves = []
  // 中尺度涌浪
  for (let i = 0; i < 18; i++) {
    let kx = Math.round((rand() * 2 - 1) * 18)
    let ky = Math.round((rand() * 2 - 1) * 18)
    if (kx === 0 && ky === 0) kx = 5
    const len = Math.hypot(kx, ky)
    waves.push({ kx, ky, amp: 1 / Math.pow(len, 0.8), phase: rand() * Math.PI * 2 })
  }
  // 细碎涟漪：高波矢、低幅度，让近看有碎光
  for (let i = 0; i < 46; i++) {
    let kx = Math.round((rand() * 2 - 1) * 64)
    let ky = Math.round((rand() * 2 - 1) * 64)
    if (kx === 0 && ky === 0) kx = 31
    const len = Math.hypot(kx, ky)
    waves.push({ kx, ky, amp: 0.32 / Math.pow(len, 1.0), phase: rand() * Math.PI * 2 })
  }

  const h = new Float32Array(size * size)
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      let v = 0
      for (const w of waves) {
        v += w.amp * Math.sin((2 * Math.PI * (w.kx * x + w.ky * y)) / size + w.phase)
      }
      h[y * size + x] = v
    }
  }

  const data = new Uint8Array(size * size * 4)
  const strength = 1.7
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const hl = h[y * size + ((x - 1 + size) % size)]
      const hr = h[y * size + ((x + 1) % size)]
      const hd = h[((y - 1 + size) % size) * size + x]
      const hu = h[((y + 1) % size) * size + x]
      const nx = (hl - hr) * strength
      const ny = (hd - hu) * strength
      const nz = 1
      const inv = 1 / Math.hypot(nx, ny, nz)
      const i = (y * size + x) * 4
      data[i] = ((nx * inv) * 0.5 + 0.5) * 255
      data[i + 1] = ((ny * inv) * 0.5 + 0.5) * 255
      data[i + 2] = ((nz * inv) * 0.5 + 0.5) * 255
      data[i + 3] = 255
    }
  }

  const tex = new THREE.DataTexture(data, size, size, THREE.RGBAFormat)
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping
  tex.minFilter = THREE.LinearMipmapLinearFilter
  tex.magFilter = THREE.LinearFilter
  tex.generateMipmaps = true
  tex.anisotropy = renderer.capabilities.getMaxAnisotropy()
  tex.needsUpdate = true
  return tex
}

const waterNormals = makeWaterNormalTexture(512)

// ---------- 天空 ----------

const sky = new Sky()
sky.scale.setScalar(450000)
scene.add(sky)
const skyU = sky.material.uniforms

// ---------- 太阳 ----------

const sunDirection = new THREE.Vector3()
const sunLight = new THREE.DirectionalLight(0xfff2e0, 2.2)
scene.add(sunLight)
scene.add(sunLight.target)
const hemiLight = new THREE.HemisphereLight(0xbfd6e8, 0x16323f, 0.55)
scene.add(hemiLight)

// ---------- 海面 ----------

const waterGeometry = new THREE.PlaneGeometry(20000, 20000, 128, 128)
const water = new Water(waterGeometry, {
  textureWidth: 1024,
  textureHeight: 1024,
  waterNormals,
  sunDirection,
  sunColor: new THREE.Color(0xffffff),
  waterColor: new THREE.Color(0x0e4152),
  distortionScale: 3.6,
  fog: true,
  alpha: 1.0,
})
water.rotation.x = -Math.PI / 2
water.position.y = 0
scene.add(water)
const waterU = water.material.uniforms

// ---------- 星空（夜幕降临时显现） ----------

function makeStars() {
  const count = 1600
  const pos = new Float32Array(count * 3)
  const r = 4600
  for (let i = 0; i < count; i++) {
    // 上半球随机分布
    const u = rand()
    const v = rand() * 0.92 + 0.02
    const theta = u * Math.PI * 2
    const phi = Math.acos(1 - v)
    pos[i * 3] = r * Math.sin(phi) * Math.cos(theta)
    pos[i * 3 + 1] = r * Math.cos(phi)
    pos[i * 3 + 2] = r * Math.sin(phi) * Math.sin(theta)
  }
  const geo = new THREE.BufferGeometry()
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3))
  const mat = new THREE.PointsMaterial({
    color: 0xdfe8ff,
    size: 1.6,
    sizeAttenuation: false,
    transparent: true,
    opacity: 0,
    depthWrite: false,
    fog: false,
  })
  const pts = new THREE.Points(geo, mat)
  pts.frustumCulled = false
  scene.add(pts)
  return pts
}
const stars = makeStars()

// ---------- 程序化云层（穹顶着色器） ----------

const cloudUniforms = {
  uTime: { value: 0 },
  uCoverage: { value: 0.42 },
  uOpacity: { value: 0.85 },
  uWind: { value: new THREE.Vector2(1, 0.35) },
  uSunDir: { value: new THREE.Vector3(0, 1, 0) },
  uLit: { value: new THREE.Color(0xfdfdfd) },
  uDark: { value: new THREE.Color(0x8fa2b5) },
  uTint: { value: new THREE.Color(0xffffff) },
}

const cloudMat = new THREE.ShaderMaterial({
  uniforms: cloudUniforms,
  transparent: true,
  depthWrite: false,
  side: THREE.BackSide,
  fog: false,
  vertexShader: /* glsl */ `
    varying vec3 vWorldDir;
    void main() {
      vec4 wp = modelMatrix * vec4(position, 1.0);
      vWorldDir = wp.xyz - cameraPosition;
      gl_Position = projectionMatrix * viewMatrix * wp;
    }
  `,
  fragmentShader: /* glsl */ `
    uniform float uTime;
    uniform float uCoverage;
    uniform float uOpacity;
    uniform vec2 uWind;
    uniform vec3 uSunDir;
    uniform vec3 uLit;
    uniform vec3 uDark;
    uniform vec3 uTint;
    varying vec3 vWorldDir;

    float hash(vec2 p) {
      return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
    }
    float noise(vec2 p) {
      vec2 i = floor(p), f = fract(p);
      f = f * f * (3.0 - 2.0 * f);
      return mix(
        mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x),
        mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x),
        f.y);
    }
    float fbm(vec2 p) {
      float v = 0.0, a = 0.5;
      for (int i = 0; i < 5; i++) {
        v += a * noise(p);
        p = p * 2.03 + vec2(1.7, 9.2);
        a *= 0.5;
      }
      return v;
    }

    void main() {
      vec3 d = normalize(vWorldDir);
      if (d.y < 0.015) discard;

      // 把视线投影到高空平面上，得到稳定的云平面坐标
      vec2 p = d.xz / d.y * 2.6;
      p += uWind * uTime * 0.012;

      // 域扭曲，让云团有卷曲的纤维感
      vec2 q = vec2(fbm(p * 1.4), fbm(p * 1.4 + vec2(5.2, 1.3)));
      float f = fbm(p * 1.1 + q * 0.9 + vec2(uTime * 0.004, 0.0));

      float thresh = 1.0 - uCoverage;
      float cov = smoothstep(thresh, thresh + 0.24, f);
      if (cov <= 0.001) discard;

      // 云层厚度 -> 明暗；朝阳面染上太阳色
      float thick = smoothstep(0.15, 0.85, f);
      vec3 col = mix(uDark, uLit, thick);
      float sunFacing = max(dot(normalize(vec3(d.x, 0.0, d.z)), normalize(vec3(uSunDir.x, 0.0, uSunDir.z))), 0.0);
      col += uLit * pow(sunFacing, 3.0) * (1.0 - thick) * 0.25;
      col *= uTint;

      // 地平线附近淡出，天顶方向更实
      float horizonFade = smoothstep(0.015, 0.22, d.y);
      float alpha = cov * horizonFade * uOpacity;
      gl_FragColor = vec4(col, alpha);
      #include <tonemapping_fragment>
      #include <colorspace_fragment>
    }
  `,
})

const cloudDome = new THREE.Mesh(new THREE.SphereGeometry(4500, 48, 32), cloudMat)
cloudDome.frustumCulled = false
scene.add(cloudDome)

// ---------- 远岛（剪影，营造“风景画”纵深） ----------

function islandNoise(x, y, z) {
  // 轻量 3D 值噪声
  const s = Math.sin(x * 12.9898 + y * 78.233 + z * 37.719) * 43758.5453
  return s - Math.floor(s)
}

function makeIsland(seed, radius, height) {
  const r2 = mulberry32(seed)
  const geo = new THREE.SphereGeometry(1, 56, 40)
  const pos = geo.attributes.position
  const v = new THREE.Vector3()
  for (let i = 0; i < pos.count; i++) {
    v.fromBufferAttribute(pos, i)
    // 用几组正弦“伪噪声”做山体起伏
    let n = 0
    n += Math.sin(v.x * 3.1 + seed) * Math.cos(v.z * 2.7 - seed) * 0.5
    n += Math.sin(v.x * 6.3 - v.z * 5.1 + seed * 2.0) * 0.25
    n += Math.cos(v.x * 11.7 + v.z * 9.3 + seed * 3.0) * 0.12
    n += (islandNoise(v.x * 4 + seed, v.y * 4, v.z * 4) - 0.5) * 0.3
    const d = 1 + n * 0.45
    v.multiplyScalar(d)
    v.y = Math.max(v.y, -0.25) * (v.y > 0 ? 1 : 0.3) // 压扁水下部分
    pos.setXYZ(i, v.x * radius, v.y * height, v.z * radius)
  }
  geo.computeVertexNormals()
  const mat = new THREE.MeshStandardMaterial({
    color: 0x18221d,
    roughness: 1,
    metalness: 0,
    flatShading: false,
  })
  const mesh = new THREE.Mesh(geo, mat)
  return mesh
}

const islands = new THREE.Group()
const islandDefs = [
  { seed: 3, x: -5200, z: -8600, r: 1100, h: 300 },
  { seed: 11, x: 6600, z: -9800, r: 1500, h: 380 },
  { seed: 23, x: 2200, z: -11800, r: 900, h: 220 },
  { seed: 37, x: -8600, z: -6200, r: 700, h: 180 },
]
for (const d of islandDefs) {
  const m = makeIsland(d.seed, d.r, d.h)
  m.position.set(d.x, -d.h * 0.18, d.z)
  m.rotation.y = d.seed * 1.7
  islands.add(m)
}
scene.add(islands)

// ---------- 海鸥 ----------

function makeBird() {
  const g = new THREE.Group()
  const mat = new THREE.MeshBasicMaterial({ color: 0x20262e, side: THREE.DoubleSide, fog: true })
  const wingGeo = new THREE.BufferGeometry()
  // 三角形翅膀
  wingGeo.setAttribute(
    'position',
    new THREE.Float32BufferAttribute([0, 0, 0, 1.25, 0.1, -0.26, 1.15, 0, 0.42], 3)
  )
  wingGeo.computeVertexNormals()
  const left = new THREE.Mesh(wingGeo, mat)
  const right = new THREE.Mesh(wingGeo, mat)
  right.scale.x = -1
  g.add(left, right)
  g.userData = { left, right, phase: rand() * Math.PI * 2, speed: 5.5 + rand() * 3 }
  return g
}

const flock = new THREE.Group()
const birds = []
for (let i = 0; i < 9; i++) {
  const b = makeBird()
  const angle = (i / 9) * Math.PI * 2 + rand() * 0.6
  const radius = 160 + rand() * 260
  b.userData.angle = angle
  b.userData.radius = radius
  b.userData.height = 35 + rand() * 60
  b.userData.speed *= 0.05 + rand() * 0.04
  b.scale.setScalar(0.9 + rand() * 0.9)
  birds.push(b)
  flock.add(b)
}
scene.add(flock)

// ---------- 太阳 / 天色联动 ----------

const params = {
  elevation: 12, // 太阳仰角（度）
  azimuth: 165, // 太阳方位角（度）
  exposure: 0.45,
  turbidity: 6,
  rayleigh: 2.2,
  mieCoefficient: 0.006,
  mieDirectionalG: 0.85,
  showSunDisc: true,
  waterColor: '#11576a',
  distortionScale: 3.6,
  waveSpeed: 1.0,
  cloudCoverage: 0.42,
  cloudOpacity: 0.85,
  cloudWind: 1.0,
  cloudTint: '#ffffff',
  fogDensity: 0.00013,
  autoOrbit: true,
  showIslands: true,
  showBirds: true,
  preset: '午后 · Afternoon',
}

const cSunHigh = new THREE.Color(0xfff6e6)
const cSunMid = new THREE.Color(0xffb46b)
const cSunLow = new THREE.Color(0xff6a2a)
const cCloudLitHigh = new THREE.Color(0xfdfdfd)
const cCloudLitLow = new THREE.Color(0xffc494)
const cCloudLitDusk = new THREE.Color(0x7a4a3e)
const cCloudDarkHigh = new THREE.Color(0x93a5b8)
const cCloudDarkLow = new THREE.Color(0x5c4a52)
const cCloudDarkDusk = new THREE.Color(0x1c1e26)
const cFogHigh = new THREE.Color(0x9db6cb)
const cFogLow = new THREE.Color(0xc98d5e)
const cFogDusk = new THREE.Color(0x141a22)
const cNightSky = new THREE.Color(0x1a2430)
const cNightGround = new THREE.Color(0x050a10)
const WHITE = new THREE.Color(0xffffff)
const tmpColor = new THREE.Color()

function updateSun() {
  const phi = THREE.MathUtils.degToRad(90 - params.elevation)
  const theta = THREE.MathUtils.degToRad(params.azimuth)
  sunDirection.setFromSphericalCoords(1, phi, theta)

  skyU.sunPosition.value.copy(sunDirection)
  skyU.turbidity.value = params.turbidity
  skyU.rayleigh.value = params.rayleigh
  skyU.mieCoefficient.value = params.mieCoefficient
  skyU.mieDirectionalG.value = params.mieDirectionalG
  skyU.showSunDisc.value = params.showSunDisc ? 1 : 0

  renderer.toneMappingExposure = params.exposure

  // 太阳颜色随高度变化：低角度更暖更暗
  const e = params.elevation
  const warm = clamp(1 - e / 30, 0, 1) // 0 白天 -> 1 落日
  const dusk = clamp(1 - e / 8, 0, 1) // 0 高空 -> 1 暮色
  if (e > 25) tmpColor.copy(cSunHigh)
  else if (e > 8) tmpColor.lerpColors(cSunMid, cSunHigh, (e - 8) / 17)
  else tmpColor.lerpColors(cSunLow, cSunMid, clamp((e + 4) / 12, 0, 1))
  // 太阳落到地平线以下后，海面的日照色迅速熄灭（避免夜里的红色碎光）
  const horizonFade = THREE.MathUtils.smoothstep(e, -1.2, 0.6)
  // 海面 shader 的漫反射项会直接染上色，稍微去饱和避免海水发泥
  waterU.sunColor.value.copy(tmpColor).lerp(WHITE, 0.3).multiplyScalar(horizonFade)
  sunLight.color.copy(tmpColor)
  sunLight.intensity = clamp(e / 12, 0.05, 1) * 2.4 * horizonFade
  sunLight.position.copy(sunDirection).multiplyScalar(3000)

  hemiLight.intensity = clamp(0.15 + e / 40, 0.15, 0.8)
  hemiLight.color.set(0xbfd6e8).lerp(cNightSky, dusk)
  hemiLight.groundColor.set(0x16323f).lerp(cNightGround, dusk)

  // 云的颜色：白天 -> 落日暖色 -> 暮色暗紫；夜里只余星光轮廓
  cloudUniforms.uLit.value.lerpColors(cCloudLitHigh, cCloudLitLow, warm)
  cloudUniforms.uLit.value.lerp(cCloudLitDusk, dusk * 0.55)
  cloudUniforms.uLit.value.multiplyScalar(0.22 + 0.78 * horizonFade)
  cloudUniforms.uDark.value.lerpColors(cCloudDarkHigh, cCloudDarkLow, warm)
  cloudUniforms.uDark.value.lerp(cCloudDarkDusk, dusk)
  cloudUniforms.uSunDir.value.copy(sunDirection)

  // 雾色与天空地平线呼应；日落后迅速压暗
  scene.fog.color.lerpColors(cFogHigh, cFogLow, warm)
  scene.fog.color.lerp(cFogDusk, dusk)
  scene.fog.density = params.fogDensity

  // 星空：太阳落到地平线以下才浮现
  const starOpacity = clamp((0.5 - e) / 6, 0, 1)
  stars.material.opacity = starOpacity
  stars.visible = starOpacity > 0.01

  waterU.waterColor.value.set(params.waterColor)
  waterU.distortionScale.value = params.distortionScale
}

function updateAtmosphere() {
  cloudUniforms.uCoverage.value = params.cloudCoverage
  cloudUniforms.uOpacity.value = params.cloudOpacity
  cloudUniforms.uWind.value.set(params.cloudWind, params.cloudWind * 0.35)
  cloudUniforms.uTint.value.set(params.cloudTint)
  islands.visible = params.showIslands
  flock.visible = params.showBirds
  controls.autoRotate = params.autoOrbit
  updateSun()
}

updateAtmosphere()

// ---------- 预设 ----------

const presets = {
  '清晨 · Dawn': {
    elevation: 4, azimuth: 140, exposure: 0.55, turbidity: 4, rayleigh: 2.6,
    mieCoefficient: 0.004, mieDirectionalG: 0.8, waterColor: '#155062',
    distortionScale: 3.0, waveSpeed: 0.8, cloudCoverage: 0.3, cloudOpacity: 0.7,
    cloudWind: 0.7, fogDensity: 0.00022, showSunDisc: true,
  },
  '正午 · Noon': {
    elevation: 62, azimuth: 175, exposure: 0.38, turbidity: 2.5, rayleigh: 1.2,
    mieCoefficient: 0.004, mieDirectionalG: 0.78, waterColor: '#166a7e',
    distortionScale: 3.8, waveSpeed: 1.1, cloudCoverage: 0.22, cloudOpacity: 0.65,
    cloudWind: 1.0, fogDensity: 0.00010, showSunDisc: true,
  },
  '午后 · Afternoon': {
    elevation: 12, azimuth: 165, exposure: 0.45, turbidity: 6, rayleigh: 2.2,
    mieCoefficient: 0.006, mieDirectionalG: 0.85, waterColor: '#11576a',
    distortionScale: 3.6, waveSpeed: 1.0, cloudCoverage: 0.42, cloudOpacity: 0.85,
    cloudWind: 1.0, fogDensity: 0.00013, showSunDisc: true,
  },
  '黄昏 · Sunset': {
    elevation: 1.5, azimuth: 152, exposure: 0.55, turbidity: 8, rayleigh: 3.0,
    mieCoefficient: 0.012, mieDirectionalG: 0.9, waterColor: '#154a58',
    distortionScale: 4.2, waveSpeed: 0.9, cloudCoverage: 0.5, cloudOpacity: 0.9,
    cloudWind: 0.8, fogDensity: 0.00020, showSunDisc: true,
  },
  '夜幕 · Night': {
    elevation: -6, azimuth: 150, exposure: 1.1, turbidity: 2, rayleigh: 0.4,
    mieCoefficient: 0.002, mieDirectionalG: 0.7, waterColor: '#081826',
    distortionScale: 2.6, waveSpeed: 0.7, cloudCoverage: 0.35, cloudOpacity: 0.5,
    cloudWind: 0.6, fogDensity: 0.00026, showSunDisc: false,
  },
  '风暴 · Storm': {
    elevation: 22, azimuth: 150, exposure: 0.55, turbidity: 18, rayleigh: 0.8,
    mieCoefficient: 0.02, mieDirectionalG: 0.6, waterColor: '#24444c',
    distortionScale: 4.8, waveSpeed: 2.4, cloudCoverage: 0.92, cloudOpacity: 1.0,
    cloudWind: 3.0, cloudTint: '#76848f', fogDensity: 0.00034, showSunDisc: false,
  },
}

function applyPreset(name) {
  const p = presets[name]
  if (!p) return
  Object.assign(params, p)
  params.preset = name
  updateAtmosphere()
  gui.controllersRecursive().forEach((c) => c.updateDisplay())
}

// ---------- GUI ----------

const gui = new GUI({ title: '海洋控制台', width: 290 })

const fSun = gui.addFolder('太阳与曝光')
fSun.add(params, 'elevation', -8, 80, 0.1).name('太阳仰角').onChange(updateSun)
fSun.add(params, 'azimuth', 0, 360, 1).name('太阳方位').onChange(updateSun)
fSun.add(params, 'exposure', 0.1, 1.5, 0.01).name('曝光').onChange(updateSun)
fSun.add(params, 'turbidity', 1, 20, 0.1).name('浑浊度').onChange(updateSun)
fSun.add(params, 'rayleigh', 0, 4, 0.05).name('瑞利散射').onChange(updateSun)
fSun.add(params, 'mieCoefficient', 0, 0.05, 0.001).name('米氏散射').onChange(updateSun)
fSun.add(params, 'mieDirectionalG', 0, 1, 0.01).name('各向异性').onChange(updateSun)
fSun.add(params, 'showSunDisc').name('太阳圆面').onChange(updateSun)

const fSea = gui.addFolder('海面')
fSea.addColor(params, 'waterColor').name('海水电色').onChange(updateSun)
fSea.add(params, 'distortionScale', 0, 12, 0.1).name('波浪扭曲').onChange(updateSun)
fSea.add(params, 'waveSpeed', 0, 4, 0.05).name('海浪速度')

const fSky = gui.addFolder('天空与云')
fSky.add(params, 'cloudCoverage', 0, 1, 0.01).name('云量').onChange(updateAtmosphere)
fSky.add(params, 'cloudOpacity', 0, 1, 0.01).name('云不透明度').onChange(updateAtmosphere)
fSky.add(params, 'cloudWind', 0, 5, 0.1).name('风速').onChange(updateAtmosphere)
fSky.addColor(params, 'cloudTint').name('云色染').onChange(updateAtmosphere)
fSky.add(params, 'fogDensity', 0, 0.0006, 0.00001).name('海雾浓度').onChange(updateSun)

const fScene = gui.addFolder('场景')
fScene.add(params, 'autoOrbit').name('自动环绕').onChange(updateAtmosphere)
fScene.add(params, 'showIslands').name('显示远岛').onChange(updateAtmosphere)
fScene.add(params, 'showBirds').name('海鸥').onChange(updateAtmosphere)

const fPreset = gui.addFolder('预设')
fPreset
  .add(params, 'preset', Object.keys(presets))
  .name('天色预设')
  .onChange(applyPreset)

fSun.close()
fSea.close()
fSky.close()
fScene.close()

// 支持 #预设名 直接打开某种天色
const hashPreset = decodeURIComponent(location.hash.replace('#', ''))
if (presets[hashPreset]) applyPreset(hashPreset)

// ---------- 交互 ----------

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight
  camera.updateProjectionMatrix()
  renderer.setSize(window.innerWidth, window.innerHeight)
})

const hintEl = document.getElementById('hint')
setTimeout(() => hintEl.classList.add('hidden'), 7000)

// ---------- 主循环 ----------

const clock = new THREE.Clock()
let waterTime = 0

renderer.setAnimationLoop(() => {
  const dt = Math.min(clock.getDelta(), 0.1)
  const t = clock.elapsedTime

  // 海水流动
  waterTime += dt * params.waveSpeed
  waterU.time.value = waterTime
  waterU.eye.value.copy(camera.position)

  // 云飘动
  cloudUniforms.uTime.value = t

  // 云穹顶跟随相机，保持包裹感
  cloudDome.position.copy(camera.position)

  // 星星缓慢旋转
  stars.rotation.y = t * 0.004

  // 海鸥盘旋
  for (const b of birds) {
    const u = b.userData
    u.angle += dt * u.speed * 0.35
    const x = Math.cos(u.angle) * u.radius
    const z = Math.sin(u.angle) * u.radius
    const y = u.height + Math.sin(t * 0.7 + u.phase) * 4
    b.position.set(x, y, z)
    b.rotation.y = -u.angle // 朝切线方向
    const flap = Math.sin(t * u.speed + u.phase)
    u.left.rotation.z = flap * 0.55
    u.right.rotation.z = -flap * 0.55
  }

  controls.update()
  renderer.render(scene, camera)
})

// 首帧渲染后淡出 loading
requestAnimationFrame(() => {
  document.getElementById('loading').classList.add('hidden')
})