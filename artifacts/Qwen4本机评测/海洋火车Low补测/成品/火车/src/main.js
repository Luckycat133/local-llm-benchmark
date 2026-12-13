import './style.css'
import * as THREE from 'three'

/* ============================================================
   ONE TAKE WORLDS — 一镜到底的微型列车旅程
   卧室桌面 → 暴雨森林 → 发光深海 → 赛博城市 → 宇宙空间
   滚动 = 旅程进度；整个世界是一条无限延伸的轨道，
   雾色、光照、天穹在所有世界间连续变形过渡。
   ============================================================ */

const SEG_LEN = 220            // 每个世界的长度
const ZONES = 5
const TRACK_LEN = SEG_LEN * ZONES

// ---------- renderer / scene ----------
const canvas = document.getElementById('scene')
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true })
renderer.setPixelRatio(Math.min(devicePixelRatio, 2))
renderer.setSize(innerWidth, innerHeight)
renderer.toneMapping = THREE.ACESFilmicToneMapping
renderer.toneMappingExposure = 1.1

const scene = new THREE.Scene()
scene.fog = new THREE.Fog(0x1a130d, 20, 160)
scene.background = new THREE.Color(0x1a130d)

const camera = new THREE.PerspectiveCamera(60, innerWidth / innerHeight, 0.1, 500)

// 相机位于局部原点朝 -Z 前进；整个世界沿 -Z 铺开
// zone i 占据 z ∈ [-i*L, -(i+1)*L]

// ---------- 每个世界的调色板（雾 / 天穹 / 环境光 / 主光） ----------
const PALETTES = [
  { fog: 0x241a10, sky: 0x0d0a06, amb: 0xffc98a, ambI: 0.55, key: 0xffb45e, keyI: 2.2, near: 20, far: 160 }, // 卧室
  { fog: 0x0c1f16, sky: 0x05130c, amb: 0x2f6b4f, ambI: 0.5,  key: 0x9fe8c0, keyI: 0.9, near: 8,  far: 110 }, // 森林（雨幕压近）
  { fog: 0x021a33, sky: 0x010a1c, amb: 0x1a5f8a, ambI: 0.65, key: 0x3fd4ff, keyI: 1.4, near: 4,  far: 60  }, // 深海（最闷）
  { fog: 0x120621, sky: 0x07030f, amb: 0x5a2d8a, ambI: 0.5,  key: 0xff2fa5, keyI: 1.6, near: 10, far: 190 }, // 赛博城
  { fog: 0x020208, sky: 0x000003, amb: 0x223355, ambI: 0.4,  key: 0xaaccff, keyI: 1.0, near: 30, far: 420 }, // 宇宙（最空旷）
]

const ambLight = new THREE.AmbientLight(0xffc98a, 0.55)
scene.add(ambLight)
const keyLight = new THREE.DirectionalLight(0xffb45e, 2)
keyLight.position.set(-4, 8, 2)
scene.add(keyLight)
// 跟随相机的“车头灯”，保证任意世界都有主体照明
const headLight = new THREE.PointLight(0xffffff, 0, 60, 1.6)
scene.add(headLight)

// ---------- 小工具 ----------
const rand = (a, b) => a + Math.random() * (b - a)
function scatter(count, cb) { for (let i = 0; i < count; i++) cb(i) }
const zoneCenter = i => -(i + 0.5) * SEG_LEN

// 每个世界一个 group + 一组“材质列表”，用于按距离整体淡入淡出（无缝变形的关键）
const worlds = []
function makeWorld(i, build) {
  const g = new THREE.Group()
  const mats = []
  const ctx = {
    g, mats,
    mat(m) { m.transparent = true; mats.push(m); return m },
  }
  build(ctx)
  scene.add(g)
  worlds.push({ group: g, mats, center: zoneCenter(i) })
  return g
}

// ============================================================
// WORLD 0 — 卧室桌面
// ============================================================
makeWorld(0, ({ g, mat }) => {
  const z0 = zoneCenter(0)

  // 桌面（木纹大平面）
  const desk = new THREE.Mesh(
    new THREE.BoxGeometry(60, 2, 260),
    mat(new THREE.MeshStandardMaterial({ color: 0x6b4a2b, roughness: 0.85 }))
  )
  desk.position.set(0, -3, z0)
  g.add(desk)

  // 台灯：灯柱 + 发光灯罩 + 暖光
  const lampPost = new THREE.Mesh(
    new THREE.CylinderGeometry(0.3, 0.5, 9, 12),
    mat(new THREE.MeshStandardMaterial({ color: 0x333333, roughness: 0.4, metalness: 0.7 }))
  )
  lampPost.position.set(-9, 2.5, z0 + 30)
  g.add(lampPost)
  const lampShade = new THREE.Mesh(
    new THREE.SphereGeometry(2.2, 20, 16),
    mat(new THREE.MeshStandardMaterial({
      color: 0xffe0a3, emissive: 0xffab40, emissiveIntensity: 2.4, roughness: 0.4,
    }))
  )
  lampShade.position.set(-9, 8, z0 + 30)
  g.add(lampShade)
  const lampLight = new THREE.PointLight(0xffb060, 60, 70, 1.8)
  lampLight.position.copy(lampShade.position)
  g.add(lampLight)

  // 书本 & 铅笔 & 马克杯 —— 桌面上的“巨物”
  const bookColors = [0x8a2f2f, 0x2f5a8a, 0x3f7a3a]
  bookColors.forEach((c, i) => {
    const book = new THREE.Mesh(
      new THREE.BoxGeometry(7, 1.2, 10),
      mat(new THREE.MeshStandardMaterial({ color: c, roughness: 0.7 }))
    )
    book.position.set(10 + rand(-1, 1), -1.4 + i * 1.3, z0 + 20 - i * 2)
    book.rotation.y = rand(-0.4, 0.4)
    g.add(book)
  })
  const mug = new THREE.Mesh(
    new THREE.CylinderGeometry(2.4, 2.1, 5, 20),
    mat(new THREE.MeshStandardMaterial({ color: 0xdad0c0, roughness: 0.5 }))
  )
  mug.position.set(11, 0.5, z0 - 40)
  g.add(mug)
  const pencil = new THREE.Mesh(
    new THREE.CylinderGeometry(0.5, 0.5, 14, 6),
    mat(new THREE.MeshStandardMaterial({ color: 0xe8b23a, roughness: 0.6 }))
  )
  pencil.rotation.z = Math.PI / 2
  pencil.rotation.y = 0.6
  pencil.position.set(-11, -1.6, z0 - 25)
  g.add(pencil)

  // 台灯灰尘微粒（暖色浮尘）
  const dustGeo = new THREE.BufferGeometry()
  const dustPos = new Float32Array(240 * 3)
  scatter(240, i => {
    dustPos[i * 3] = rand(-14, 14)
    dustPos[i * 3 + 1] = rand(-2, 12)
    dustPos[i * 3 + 2] = z0 + rand(-90, 90)
  })
  dustGeo.setAttribute('position', new THREE.BufferAttribute(dustPos, 3))
  const dust = new THREE.Points(dustGeo, new THREE.PointsMaterial({
    color: 0xffd9a0, size: 0.14, transparent: true, opacity: 0.8,
    depthWrite: false, blending: THREE.AdditiveBlending,
  }))
  g.add(dust)
  g.userData.dust = dust
})

// ============================================================
// WORLD 1 — 暴雨森林
// ============================================================
makeWorld(1, ({ g, mat }) => {
  const zc = zoneCenter(1)

  // 树：树干 + 层叠锥形树冠，两种绿色
  const trunkMat = mat(new THREE.MeshStandardMaterial({ color: 0x3a2a1a, roughness: 0.95 }))
  const leafMatA = mat(new THREE.MeshStandardMaterial({ color: 0x14532d, roughness: 0.9 }))
  const leafMatB = mat(new THREE.MeshStandardMaterial({ color: 0x1c7a45, roughness: 0.9 }))
  scatter(70, () => {
    const x = rand(-26, 26) * (Math.random() < 0.5 ? -1 : 1) * 0.5 + (Math.random() < 0.5 ? -14 : 14)
    const z = zc + rand(-105, 105)
    const h = rand(10, 26)
    const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.4, 0.7, h, 7), trunkMat)
    trunk.position.set(x, -3 + h / 2, z)
    g.add(trunk)
    for (let t = 0; t < 3; t++) {
      const cone = new THREE.Mesh(
        new THREE.ConeGeometry(rand(2.4, 4), rand(4, 7), 8),
        Math.random() < 0.5 ? leafMatA : leafMatB
      )
      cone.position.set(x, -3 + h - t * 2.4, z)
      g.add(cone)
    }
  })

  // 林地地面
  const ground = new THREE.Mesh(
    new THREE.PlaneGeometry(90, 240),
    mat(new THREE.MeshStandardMaterial({ color: 0x0e2417, roughness: 1 }))
  )
  ground.rotation.x = -Math.PI / 2
  ground.position.set(0, -3.01, zc)
  g.add(ground)

  // 暴雨：成百上千的雨丝（LineSegments），每帧下落
  const RAIN = 900
  const rainGeo = new THREE.BufferGeometry()
  const rp = new Float32Array(RAIN * 6)
  const rv = new Float32Array(RAIN)
  scatter(RAIN, i => {
    const x = rand(-30, 30), y = rand(-3, 40), z = zc + rand(-110, 110)
    rp.set([x, y, z, x + 0.15, y - 1.6, z], i * 6)
    rv[i] = rand(30, 55)
  })
  rainGeo.setAttribute('position', new THREE.BufferAttribute(rp, 3))
  const rain = new THREE.LineSegments(rainGeo, new THREE.LineBasicMaterial({
    color: 0x9fc8ff, transparent: true, opacity: 0.55, depthWrite: false,
  }))
  g.add(rain)
  g.userData.rain = { obj: rain, vel: rv, zc }

  // 闪电（点光，随机闪烁）
  const flash = new THREE.PointLight(0xcfe4ff, 0, 120, 1.5)
  flash.position.set(0, 30, zc)
  g.add(flash)
  g.userData.flash = flash
})

// ============================================================
// WORLD 2 — 发光深海
// ============================================================
makeWorld(2, ({ g, mat }) => {
  const zc = zoneCenter(2)

  // 海床与岩石
  const floor = new THREE.Mesh(
    new THREE.PlaneGeometry(90, 240),
    mat(new THREE.MeshStandardMaterial({ color: 0x032030, roughness: 1 }))
  )
  floor.rotation.x = -Math.PI / 2
  floor.position.set(0, -6, zc)
  g.add(floor)
  const rockMat = mat(new THREE.MeshStandardMaterial({ color: 0x0a3548, roughness: 0.9 }))
  scatter(26, () => {
    const rock = new THREE.Mesh(new THREE.DodecahedronGeometry(rand(1.5, 5), 0), rockMat)
    rock.position.set(rand(-28, 28), -6 + rand(0, 1), zc + rand(-100, 100))
    rock.rotation.set(rand(0, 3), rand(0, 3), rand(0, 3))
    g.add(rock)
  })

  // 发光水母：半透明钟体 + 触须，各自随机漂浮
  const jellies = []
  scatter(16, () => {
    const hue = [0x4fd8ff, 0x9a6bff, 0x3fffc8, 0xff6bd6][Math.floor(rand(0, 4))]
    const jg = new THREE.Group()
    const bell = new THREE.Mesh(
      new THREE.SphereGeometry(rand(1.4, 2.6), 18, 14, 0, Math.PI * 2, 0, Math.PI * 0.62),
      mat(new THREE.MeshStandardMaterial({
        color: hue, emissive: hue, emissiveIntensity: 2.2,
        roughness: 0.3, side: THREE.DoubleSide, opacity: 0.85,
      }))
    )
    jg.add(bell)
    scatter(6, k => {
      const t = new THREE.Mesh(
        new THREE.CylinderGeometry(0.05, 0.02, rand(3, 6), 5),
        mat(new THREE.MeshStandardMaterial({
          color: hue, emissive: hue, emissiveIntensity: 1.4, opacity: 0.7,
        }))
      )
      const a = (k / 6) * Math.PI * 2
      t.position.set(Math.cos(a) * 0.9, -2.2, Math.sin(a) * 0.9)
      jg.add(t)
    })
    jg.position.set(rand(-20, 20), rand(-2, 14), zc + rand(-100, 100))
    g.add(jg)
    jellies.push({ obj: jg, phase: rand(0, 6.28), speed: rand(0.4, 0.9), baseY: jg.position.y })
  })
  g.userData.jellies = jellies

  // 生物荧光浮游微粒
  const pGeo = new THREE.BufferGeometry()
  const pp = new Float32Array(500 * 3)
  scatter(500, i => {
    pp[i * 3] = rand(-30, 30); pp[i * 3 + 1] = rand(-5, 20); pp[i * 3 + 2] = zc + rand(-110, 110)
  })
  pGeo.setAttribute('position', new THREE.BufferAttribute(pp, 3))
  const plankton = new THREE.Points(pGeo, new THREE.PointsMaterial({
    color: 0x5fe8ff, size: 0.16, transparent: true, opacity: 0.9,
    depthWrite: false, blending: THREE.AdditiveBlending,
  }))
  g.add(plankton)
  g.userData.plankton = plankton
})

// ============================================================
// WORLD 3 — 巨型赛博城市
// ============================================================
makeWorld(3, ({ g, mat }) => {
  const zc = zoneCenter(3)

  // 建筑：带自发光窗格的摩天楼（用 canvas 生成窗户纹理）
  const winTex = (() => {
    const c = document.createElement('canvas'); c.width = 64; c.height = 128
    const x = c.getContext('2d')
    x.fillStyle = '#0a0518'; x.fillRect(0, 0, 64, 128)
    for (let i = 0; i < 200; i++) {
      x.fillStyle = ['#ff2fa5', '#2fd8ff', '#ffe14f', '#8a5fff'][Math.floor(rand(0, 4))]
      x.globalAlpha = rand(0.3, 1)
      x.fillRect(Math.floor(rand(0, 8)) * 8 + 2, Math.floor(rand(0, 32)) * 4 + 1, 4, 2)
    }
    const t = new THREE.CanvasTexture(c)
    t.magFilter = THREE.NearestFilter
    return t
  })()
  scatter(46, () => {
    const h = rand(20, 70)
    const w = rand(5, 11)
    const b = new THREE.Mesh(
      new THREE.BoxGeometry(w, h, w),
      mat(new THREE.MeshStandardMaterial({
        color: 0x0a0618, emissive: 0xffffff, emissiveMap: winTex,
        emissiveIntensity: 1.6, roughness: 0.6,
      }))
    )
    const side = Math.random() < 0.5 ? -1 : 1
    b.position.set(side * rand(9, 30), -3 + h / 2, zc + rand(-105, 105))
    g.add(b)
    // 楼顶霓虹尖
    if (Math.random() < 0.6) {
      const beacon = new THREE.Mesh(
        new THREE.SphereGeometry(0.5, 8, 8),
        mat(new THREE.MeshStandardMaterial({
          color: 0xff2fa5, emissive: 0xff2fa5, emissiveIntensity: 3,
        }))
      )
      beacon.position.set(b.position.x, -3 + h + 1.5, b.position.z)
      g.add(beacon)
    }
  })

  // 悬浮车流：沿街道滑行的发光条
  const cars = []
  scatter(18, () => {
    const col = [0x2fd8ff, 0xff2fa5, 0xffe14f][Math.floor(rand(0, 3))]
    const car = new THREE.Mesh(
      new THREE.BoxGeometry(1.6, 0.4, 3.4),
      mat(new THREE.MeshStandardMaterial({ color: col, emissive: col, emissiveIntensity: 2.5 }))
    )
    car.position.set(rand(-4, 4) < 0 ? rand(-6, -3) : rand(3, 6), rand(2, 16), zc + rand(-105, 105))
    g.add(car)
    cars.push({ obj: car, v: rand(14, 30) * (Math.random() < 0.5 ? 1 : -1) })
  })
  g.userData.cars = cars

  // 全息广告牌
  scatter(6, () => {
    const hue = [0xff2fa5, 0x2fd8ff, 0x8a5fff][Math.floor(rand(0, 3))]
    const board = new THREE.Mesh(
      new THREE.PlaneGeometry(8, 5),
      mat(new THREE.MeshBasicMaterial({
        color: hue, transparent: true, opacity: 0.55, side: THREE.DoubleSide,
        blending: THREE.AdditiveBlending, depthWrite: false,
      }))
    )
    board.position.set((Math.random() < 0.5 ? -1 : 1) * 8, rand(8, 20), zc + rand(-90, 90))
    board.rotation.y = rand(-0.5, 0.5)
    g.add(board)
  })

  // 城市底光雾带
  const cityGlow = new THREE.PointLight(0xff2fa5, 40, 90, 1.6)
  cityGlow.position.set(0, 10, zc)
  g.add(cityGlow)
})

// ============================================================
// WORLD 4 — 宇宙空间
// ============================================================
makeWorld(4, ({ g, mat }) => {
  const zc = zoneCenter(4)

  // 星空（大范围球壳）
  const starGeo = new THREE.BufferGeometry()
  const N = 2600
  const sp = new Float32Array(N * 3)
  scatter(N, i => {
    const r = rand(80, 220)
    const th = rand(0, Math.PI * 2), ph = Math.acos(rand(-1, 1))
    sp[i * 3] = r * Math.sin(ph) * Math.cos(th)
    sp[i * 3 + 1] = r * Math.cos(ph)
    sp[i * 3 + 2] = zc + r * Math.sin(ph) * Math.sin(th)
  })
  starGeo.setAttribute('position', new THREE.BufferAttribute(sp, 3))
  const stars = new THREE.Points(starGeo, new THREE.PointsMaterial({
    color: 0xffffff, size: 0.5, transparent: true, opacity: 1,
    depthWrite: false, blending: THREE.AdditiveBlending,
  }))
  g.add(stars)
  g.userData.stars = stars

  // 行星 + 星环
  const planet = new THREE.Mesh(
    new THREE.SphereGeometry(16, 32, 24),
    mat(new THREE.MeshStandardMaterial({ color: 0x7a5fd0, roughness: 0.7, emissive: 0x2a1a5a, emissiveIntensity: 0.6 }))
  )
  planet.position.set(-24, 6, zc - 30)
  g.add(planet)
  const ring = new THREE.Mesh(
    new THREE.TorusGeometry(24, 2.4, 2, 64),
    mat(new THREE.MeshStandardMaterial({
      color: 0xd8b8ff, emissive: 0x8a5fff, emissiveIntensity: 0.8,
      transparent: true, opacity: 0.8,
    }))
  )
  ring.position.copy(planet.position)
  ring.rotation.x = Math.PI / 2.4
  g.add(ring)
  g.userData.planet = planet
  g.userData.ring = ring

  // 小卫星
  const moon = new THREE.Mesh(
    new THREE.SphereGeometry(3.4, 20, 16),
    mat(new THREE.MeshStandardMaterial({ color: 0xbfc8d8, roughness: 0.9 }))
  )
  moon.position.set(20, 10, zc + 20)
  g.add(moon)
  g.userData.moon = moon

  // 流星尘埃
  const nebGeo = new THREE.BufferGeometry()
  const np = new Float32Array(700 * 3)
  scatter(700, i => {
    np[i * 3] = rand(-40, 40); np[i * 3 + 1] = rand(-20, 30); np[i * 3 + 2] = zc + rand(-110, 110)
  })
  nebGeo.setAttribute('position', new THREE.BufferAttribute(np, 3))
  const nebula = new THREE.Points(nebGeo, new THREE.PointsMaterial({
    color: 0x88a8ff, size: 0.3, transparent: true, opacity: 0.5,
    depthWrite: false, blending: THREE.AdditiveBlending,
  }))
  g.add(nebula)
  g.userData.nebula = nebula
})

// ============================================================
// 列车 + 轨道（贯穿全线的“同一镜头”主体）
// ============================================================
const train = new THREE.Group()
{
  const bodyMat = new THREE.MeshStandardMaterial({ color: 0xc23b2e, roughness: 0.35, metalness: 0.4 })
  const trimMat = new THREE.MeshStandardMaterial({ color: 0xf2e6c8, roughness: 0.4 })
  const glassMat = new THREE.MeshStandardMaterial({
    color: 0x9fd8ff, emissive: 0x6fc0ff, emissiveIntensity: 0.8, roughness: 0.1,
  })
  // 车头
  const nose = new THREE.Mesh(new THREE.SphereGeometry(1.05, 20, 14), bodyMat)
  nose.scale.set(1, 0.85, 1.5)
  nose.position.set(0, 0.35, -1.4)
  train.add(nose)
  const cabin = new THREE.Mesh(new THREE.BoxGeometry(1.7, 1.3, 2.2), bodyMat)
  cabin.position.set(0, 0.55, 0.6)
  train.add(cabin)
  const win = new THREE.Mesh(new THREE.BoxGeometry(1.74, 0.55, 1.2), glassMat)
  win.position.set(0, 0.75, 0.4)
  train.add(win)
  const roof = new THREE.Mesh(new THREE.BoxGeometry(1.9, 0.18, 3.6), trimMat)
  roof.position.set(0, 1.28, -0.1)
  train.add(roof)
  // 车厢
  for (let c = 0; c < 2; c++) {
    const car = new THREE.Mesh(new THREE.BoxGeometry(1.6, 1.2, 2.6), c % 2 ? trimMat : bodyMat)
    car.position.set(0, 0.5, 2.6 + c * 3)
    train.add(car)
    const cw = new THREE.Mesh(new THREE.BoxGeometry(1.66, 0.5, 1.6), glassMat)
    cw.position.set(0, 0.7, 2.6 + c * 3)
    train.add(cw)
  }
  // 前灯
  const lamp = new THREE.Mesh(
    new THREE.SphereGeometry(0.22, 10, 8),
    new THREE.MeshStandardMaterial({ color: 0xfff2c0, emissive: 0xffe28a, emissiveIntensity: 4 })
  )
  lamp.position.set(0, 0.55, -2.85)
  train.add(lamp)
  const trainLight = new THREE.PointLight(0xffe2a0, 14, 26, 1.8)
  trainLight.position.copy(lamp.position)
  train.add(trainLight)

  train.scale.setScalar(0.9)
  scene.add(train)
}

// 轨道：双轨 + 枕木，InstancedMesh 贯穿全线（在深海悬空、在宇宙成为星轨）
{
  const railMat = new THREE.MeshStandardMaterial({
    color: 0x8a93a5, roughness: 0.3, metalness: 0.9,
  })
  const railGeo = new THREE.BoxGeometry(0.16, 0.14, TRACK_LEN + 40)
  for (const dx of [-0.7, 0.7]) {
    const rail = new THREE.Mesh(railGeo, railMat)
    rail.position.set(dx, -1.05, -(TRACK_LEN + 40) / 2 + 8)
    scene.add(rail)
  }
  const sleeperGeo = new THREE.BoxGeometry(2.4, 0.1, 0.5)
  const COUNT = Math.floor((TRACK_LEN + 40) / 2.2)
  const sleepers = new THREE.InstancedMesh(sleeperGeo,
    new THREE.MeshStandardMaterial({ color: 0x4a3a28, roughness: 0.9 }), COUNT)
  const m = new THREE.Matrix4()
  for (let i = 0; i < COUNT; i++) {
    m.makeTranslation(0, -1.16, 8 - i * 2.2)
    sleepers.setMatrixAt(i, m)
  }
  scene.add(sleepers)
}

// ============================================================
// 滚动控制旅程
// ============================================================
let progress = 0          // 0..1 当前（平滑后）
let targetProgress = 0
let maxScroll = 1

function readScroll() {
  const y = window.scrollY || document.documentElement.scrollTop
  maxScroll = Math.max(1, document.documentElement.scrollHeight - innerHeight)
  targetProgress = Math.min(1, Math.max(0, y / maxScroll))
}
addEventListener('scroll', readScroll, { passive: true })
readScroll()

// 标题 / 章节 UI
const titleEl = document.getElementById('title')
const chapterEl = document.getElementById('chapter')
const barEl = document.getElementById('bar-fill')
const CHAPTERS = ['卧室 · 出发', '暴雨森林', '发光深海', '赛博之城', '宇宙空间']
let lastChapter = -1

// ============================================================
// 主循环
// ============================================================
const clock = new THREE.Clock()
const fogColor = new THREE.Color()
const skyColor = new THREE.Color()
const ambColor = new THREE.Color()
const keyColor = new THREE.Color()
const tmpA = new THREE.Color(), tmpB = new THREE.Color()

function paletteAt(t) {
  // t: 0..4 的连续世界坐标，在相邻调色板间平滑插值
  const i = Math.min(ZONES - 1, Math.floor(t))
  const j = Math.min(ZONES - 1, i + 1)
  const f = THREE.MathUtils.smoothstep(t - i, 0.62, 1.0) // 靠近边界才开始变形
  const A = PALETTES[i], B = PALETTES[j]
  const mix = (ca, cb) => tmpA.set(ca).lerp(tmpB.set(cb), f)
  return {
    fog: mix(A.fog, B.fog).clone(),
    sky: mix(A.sky, B.sky).clone(),
    amb: mix(A.amb, B.amb).clone(),
    ambI: THREE.MathUtils.lerp(A.ambI, B.ambI, f),
    key: mix(A.key, B.key).clone(),
    keyI: THREE.MathUtils.lerp(A.keyI, B.keyI, f),
    near: THREE.MathUtils.lerp(A.near, B.near, f),
    far: THREE.MathUtils.lerp(A.far, B.far, f),
    index: f < 0.5 ? i : j,
  }
}

// 世界淡入淡出：以相机位置为中心，越远越透明/缩小 —— 无缝变形的另一层
function updateVisibility(camZ) {
  for (const w of worlds) {
    const d = Math.abs(camZ - w.center)
    const vis = 1 - THREE.MathUtils.smoothstep(d, SEG_LEN * 0.75, SEG_LEN * 1.25)
    w.group.visible = vis > 0.01
    if (!w.group.visible) continue
    for (const m of w.mats) m.opacity = vis * (m.userData.baseOpacity ?? (m.userData.baseOpacity = m.opacity))
    const s = 0.92 + 0.08 * vis
    w.group.scale.setScalar(s)
  }
}

let flashTimer = rand(2, 5)

function animate() {
  requestAnimationFrame(animate)
  const dt = Math.min(clock.getDelta(), 0.05)
  const t = clock.elapsedTime

  // 平滑滚动
  progress += (targetProgress - progress) * Math.min(1, dt * 4.5)

  // 相机沿 -Z 前进，轻微摇摆
  const camZ = 8 - progress * TRACK_LEN
  const speed = (targetProgress - progress) * 60 // 用于镜头晃动的速度感
  camera.position.set(
    Math.sin(t * 0.7) * 0.4 + Math.sin(t * 2.3) * 0.05 * Math.min(1, Math.abs(speed)),
    2.2 + Math.sin(t * 1.1) * 0.25,
    camZ
  )
  camera.lookAt(Math.sin(t * 0.5) * 0.3, 1.4 + Math.sin(t * 0.9) * 0.15, camZ - 12)
  camera.rotation.z = Math.sin(t * 0.8) * 0.008

  // 列车始终在相机前方轨道上，随速度微微点头
  train.position.set(0, -0.1 + Math.sin(t * 6) * 0.03, camZ - 7.5)
  train.rotation.x = Math.sin(t * 3) * 0.01 + THREE.MathUtils.clamp(speed * 0.002, -0.06, 0.06)

  // 世界坐标（0..4 连续值），驱动调色板与雾的插值
  const pal = paletteAt(progress * ZONES - 0.5 < 0 ? 0 : progress * ZONES - 0.5)
  scene.fog.color.copy(pal.fog)
  scene.fog.near = pal.near
  scene.fog.far = pal.far
  scene.background.copy(pal.sky)
  ambLight.color.copy(pal.amb); ambLight.intensity = pal.ambI
  keyLight.color.copy(pal.key); keyLight.intensity = pal.keyI
  // 离开卧室后，“车头灯”接管主体照明
  headLight.position.copy(camera.position)
  headLight.color.copy(pal.key)
  headLight.intensity = THREE.MathUtils.smoothstep(progress, 0.08, 0.18) * 22

  updateVisibility(camZ)

  // --- 各世界的动态元素 ---
  // 卧室浮尘
  const dust = worlds[0].group.userData.dust
  if (dust && worlds[0].group.visible) {
    const p = dust.geometry.attributes.position
    for (let i = 0; i < p.count; i++) {
      p.array[i * 3 + 1] += Math.sin(t * 0.5 + i) * 0.002
      p.array[i * 3] += Math.cos(t * 0.3 + i * 1.7) * 0.002
    }
    p.needsUpdate = true
  }
  // 暴雨下落
  const rn = worlds[1].group.userData.rain
  if (rn && worlds[1].group.visible) {
    const p = rn.obj.geometry.attributes.position
    for (let i = 0; i < rn.vel.length; i++) {
      const dy = rn.vel[i] * dt
      p.array[i * 6 + 1] -= dy
      p.array[i * 6 + 4] -= dy
      if (p.array[i * 6 + 1] < -3) { // 落地后回到天上
        const x = rand(-30, 30), z = rn.zc + rand(-110, 110)
        p.setXYZ(i * 2, x, rand(34, 42), z)
        p.setXYZ(i * 2 + 1, x + 0.15, rand(32, 40), z)
      }
    }
    p.needsUpdate = true
    // 闪电
    flashTimer -= dt
    const fl = worlds[1].group.userData.flash
    if (fl) {
      if (flashTimer <= 0) { flashTimer = rand(2.5, 6); fl.intensity = 300 }
      fl.intensity *= Math.pow(0.001, dt) // 快速衰减
    }
  }
  // 水母漂浮
  const jell = worlds[2].group.userData.jellies
  if (jell && worlds[2].group.visible) {
    for (const j of jell) {
      j.obj.position.y = j.baseY + Math.sin(t * j.speed + j.phase) * 2.2
      j.obj.rotation.y = t * 0.2 + j.phase
      const squash = 1 + Math.sin(t * j.speed * 2 + j.phase) * 0.12
      j.obj.scale.set(1 / squash ** 0.5, squash, 1 / squash ** 0.5)
    }
    const pk = worlds[2].group.userData.plankton
    if (pk) pk.rotation.y = t * 0.03
  }
  // 悬浮车流
  const cars = worlds[3].group.userData.cars
  if (cars && worlds[3].group.visible) {
    for (const c of cars) {
      c.obj.position.z += c.v * dt
      const zc = zoneCenter(3)
      if (c.obj.position.z > zc + 105) c.obj.position.z = zc - 105
      if (c.obj.position.z < zc - 105) c.obj.position.z = zc + 105
    }
  }
  // 宇宙：星球缓转、星空微闪
  const uw = worlds[4].group.userData
  if (uw.planet && worlds[4].group.visible) {
    uw.planet.rotation.y = t * 0.05
    uw.ring.rotation.z = t * 0.02
    uw.moon.position.y = 10 + Math.sin(t * 0.4) * 1.5
    uw.nebula.rotation.y = t * 0.01
    uw.stars.material.size = 0.5 + Math.sin(t * 2) * 0.08
  }

  // --- UI ---
  const chapter = Math.min(ZONES - 1, Math.floor(progress * ZONES))
  if (chapter !== lastChapter) {
    lastChapter = chapter
    chapterEl.textContent = CHAPTERS[chapter]
    chapterEl.classList.remove('show')
    void chapterEl.offsetWidth
    chapterEl.classList.add('show')
  }
  barEl.style.transform = `scaleX(${progress})`
  if (progress > 0.015) titleEl.classList.add('fade')
  else titleEl.classList.remove('fade')

  renderer.render(scene, camera)
}

addEventListener('resize', () => {
  camera.aspect = innerWidth / innerHeight
  camera.updateProjectionMatrix()
  renderer.setSize(innerWidth, innerHeight)
  readScroll()
})

animate()