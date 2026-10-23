import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import './style.css'

/* ================= helpers ================= */
const clamp = (x, a, b) => Math.min(b, Math.max(a, x))
const sstep = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t) }
const easeOutCubic = (t) => 1 - Math.pow(1 - t, 3)
const easeOutBack = (t) => { const c1 = 1.28, c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2) }
function mulberry32(a) {
  return function () {
    a |= 0; a = a + 0x6D2B79F5 | 0
    let t = Math.imul(a ^ a >>> 15, 1 | a)
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t
    return ((t ^ t >>> 14) >>> 0) / 4294967296
  }
}

/* ================= constants ================= */
const DROPLET_R = 26
const GROUND_Y = -8
const CITY_R = 14.8
const ROAD_R = [3.6, 5.8, 8.0, 10.2, 12.4]
const SPOKES = 8
const HOURS_PER_SEC = 2.0   // game hours per real second at 1x
const AGE_FULL = 72         // hours of city-time to full growth
const N_BUILDINGS = 102
const N_ROCKS = 90
const N_TREES = 48
const N_RAIN = 1300
const N_CARS = 84
const N_BEACON = 40

/* ================= state ================= */
const state = {
  age: 0,          // city growth, game hours
  clock: 6.3,      // time of day 0..24
  speed: 1,        // time flow multiplier
  weather: 0,      // 0 clear .. 1 storm
  autoRotate: true,
}
let worldTime = 0   // accumulated scaled time (drives all world animation)
let rt = 0          // real time

// optional URL params for sharing/test states: ?clock=20&weather=1&age=80&cam=12
{
  const q = new URLSearchParams(location.search)
  if (q.has('clock')) state.clock = clamp(parseFloat(q.get('clock')), 0, 24)
  if (q.has('weather')) state.weather = clamp(parseFloat(q.get('weather')), 0, 1)
  if (q.has('age')) state.age = Math.max(0, parseFloat(q.get('age')))
}

/* ================= dom ================= */
const $ = (id) => document.getElementById(id)
const canvas = $('scene')
const clockRange = $('clockRange'), weatherRange = $('weatherRange')
const clockSmall = $('clockSmall'), clockText = $('clockText')
const dayText = $('dayText'), phaseText = $('phaseText'), phaseDot = $('phaseDot')
const weatherLabel = $('weatherLabel')
const stormBtn = $('stormBtn'), regrowBtn = $('regrowBtn'), rotateBtn = $('rotateBtn')
const speedSeg = $('speedSeg')

/* ================= renderer / scene / camera ================= */
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' })
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
renderer.toneMapping = THREE.ACESFilmicToneMapping
renderer.toneMappingExposure = 1.15
const scene = new THREE.Scene()
scene.background = new THREE.Color(0x05070d)
const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 1200)
camera.position.set(38, 9, 52)

const pmrem = new THREE.PMREMGenerator(renderer)
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture
scene.environmentIntensity = 0.35
pmrem.dispose()

const controls = new OrbitControls(camera, canvas)
controls.target.set(0, -2, 0)
controls.enableDamping = true
controls.dampingFactor = 0.06
controls.enablePan = false
controls.minDistance = 7
controls.maxDistance = 150
controls.autoRotate = true
controls.autoRotateSpeed = 0.55
{
  const q = new URLSearchParams(location.search)
  if (q.has('cam')) camera.position.setLength(clamp(parseFloat(q.get('cam')), 7, 150))
}
let interacting = false, lastEnd = -10
controls.addEventListener('start', () => { interacting = true })
controls.addEventListener('end', () => { interacting = false; lastEnd = rt })
canvas.addEventListener('dblclick', () => {
  camera.position.set(38, 9, 52)
  controls.target.set(0, -2, 0)
})

/* ================= canvas textures ================= */
function makeTex(size, draw, linear = false) {
  const c = document.createElement('canvas'); c.width = c.height = size
  const g = c.getContext('2d'); draw(g, size)
  const t = new THREE.CanvasTexture(c)
  if (!linear) t.colorSpace = THREE.SRGBColorSpace
  return t
}
const glowTex = makeTex(128, (g, s) => {
  const r = g.createRadialGradient(s / 2, s / 2, 0, s / 2, s / 2, s / 2)
  r.addColorStop(0, 'rgba(255,255,255,1)')
  r.addColorStop(0.35, 'rgba(255,255,255,0.55)')
  r.addColorStop(1, 'rgba(255,255,255,0)')
  g.fillStyle = r; g.fillRect(0, 0, s, s)
})
const shadowTex = makeTex(256, (g, s) => {
  const r = g.createRadialGradient(s / 2, s / 2, 0, s / 2, s / 2, s / 2)
  r.addColorStop(0, 'rgba(0,0,0,0.6)')
  r.addColorStop(0.6, 'rgba(0,0,0,0.25)')
  r.addColorStop(1, 'rgba(0,0,0,0)')
  g.fillStyle = r; g.fillRect(0, 0, s, s)
})
const rainTex = makeTex(32, (g, s) => {
  g.clearRect(0, 0, s, s)
  const r = g.createLinearGradient(0, 0, 0, s)
  r.addColorStop(0, 'rgba(255,255,255,0)')
  r.addColorStop(0.25, 'rgba(255,255,255,0.9)')
  r.addColorStop(0.75, 'rgba(255,255,255,0.9)')
  r.addColorStop(1, 'rgba(255,255,255,0)')
  g.fillStyle = r
  g.fillRect(13, 0, 6, s)
  g.fillStyle = 'rgba(255,255,255,0.25)'
  g.fillRect(9, 0, 14, s)
}, true)
const cloudTex = makeTex(256, (g, s) => {
  g.clearRect(0, 0, s, s)
  const R = mulberry32(7)
  for (let i = 0; i < 6; i++) {
    const x = s * (0.25 + 0.5 * R()), y = s * (0.4 + 0.3 * R()), rr = s * (0.16 + 0.16 * R())
    const rg = g.createRadialGradient(x, y, 0, x, y, rr)
    rg.addColorStop(0, 'rgba(255,255,255,0.75)')
    rg.addColorStop(1, 'rgba(255,255,255,0)')
    g.fillStyle = rg
    g.beginPath(); g.arc(x, y, rr, 0, Math.PI * 2); g.fill()
  }
}, true)

/* ================= sky ================= */
const skyUniforms = {
  uTop: { value: new THREE.Color(0x3d7bd9) },
  uBot: { value: new THREE.Color(0xbfe0f5) },
  uSunDir: { value: new THREE.Vector3(0, 1, 0) },
  uSunColor: { value: new THREE.Color(0xffe9b8) },
  uSunI: { value: 1 },
  uDusk: { value: 0 },
  uDuskColor: { value: new THREE.Color(0xff9a5c) },
  uNight: { value: 0 },
  uFlash: { value: 0 },
  uHaze: { value: 0 },
  uTime: { value: 0 },
}
const sky = new THREE.Mesh(
  new THREE.SphereGeometry(320, 32, 24),
  new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, uniforms: skyUniforms,
    vertexShader: `
      varying vec3 vDir;
      void main(){ vDir = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
    fragmentShader: `
      uniform vec3 uTop, uBot, uSunDir, uSunColor, uDuskColor;
      uniform float uSunI, uDusk, uNight, uFlash, uHaze, uTime;
      varying vec3 vDir;
      float h21(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
      void main(){
        vec3 d = normalize(vDir);
        float h = d.y;
        vec3 col = mix(uBot, uTop, pow(clamp(h, 0.0, 1.0), 0.55));
        col = mix(col * 0.55, col, smoothstep(-0.35, 0.02, h));
        float hz = exp(-abs(h) * 4.5);
        vec2 sdH = uSunDir.xz;
        float hl = length(sdH);
        sdH = hl > 0.001 ? sdH / hl : vec2(1.0, 0.0);
        float dl = length(d.xz);
        float sunSide = dl > 0.001 ? pow(clamp(dot(d.xz / dl, sdH), 0.0, 1.0), 2.0) : 0.0;
        col += uDuskColor * sunSide * hz * uDusk * mix(0.35, 1.0, step(0.0, uSunDir.y));
        col = mix(col, col + uDuskColor * 0.06, uDusk * hz);
        float sd = clamp(dot(d, uSunDir), 0.0, 1.0);
        col += uSunColor * (pow(sd, 600.0) * 6.0 + pow(sd, 24.0) * 0.38 + pow(sd, 5.0) * 0.10) * uSunI;
        float md = clamp(dot(d, normalize(-uSunDir)), 0.0, 1.0);
        col += vec3(0.85, 0.9, 1.0) * (pow(md, 900.0) * 3.0 + pow(md, 60.0) * 0.12) * uNight;
        if (uNight > 0.02) {
          vec3 q = d * 320.0;
          vec3 id = floor(q);
          vec3 f = fract(q) - 0.5;
          float s = h21(id.xy + id.z * 7.13);
          float star = step(0.996, s) * smoothstep(0.42, 0.0, length(f));
          float tw = 0.55 + 0.45 * sin(uTime * (1.0 + 3.0 * s) + s * 40.0);
          col += vec3(0.9, 0.95, 1.0) * star * tw * uNight * smoothstep(0.0, 0.15, h) * (1.0 - uHaze * 0.85);
        }
        col += vec3(0.85, 0.9, 1.0) * uFlash * (0.3 + 0.7 * clamp(h + 0.2, 0.0, 1.0));
        gl_FragColor = vec4(col, 1.0);
      }`,
  })
)
scene.add(sky)

const sunSprite = new THREE.Sprite(new THREE.SpriteMaterial({
  map: glowTex, color: 0xffe9b0, transparent: true, opacity: 0,
  blending: THREE.AdditiveBlending, depthWrite: false,
}))
sunSprite.scale.setScalar(52)
scene.add(sunSprite)
const moonSprite = new THREE.Sprite(new THREE.SpriteMaterial({
  map: glowTex, color: 0xdfe8ff, transparent: true, opacity: 0,
  blending: THREE.AdditiveBlending, depthWrite: false,
}))
moonSprite.scale.setScalar(17)
scene.add(moonSprite)

/* ================= lights ================= */
const hemi = new THREE.HemisphereLight(0x88bbee, 0x1a2026, 0.5)
scene.add(hemi)
const amb = new THREE.AmbientLight(0x99aacc, 0.13)
scene.add(amb)
const sunLight = new THREE.DirectionalLight(0xfff2d8, 2.2)
scene.add(sunLight)
const moonLight = new THREE.DirectionalLight(0x8fa4d4, 0)
scene.add(moonLight)
const lightningLight = new THREE.DirectionalLight(0xcfe0ff, 0)
scene.add(lightningLight)

/* ================= droplet ================= */
const dropMat = new THREE.MeshPhysicalMaterial({
  color: 0xffffff, metalness: 0, roughness: 0.055,
  transmission: 1.0, ior: 1.333, thickness: 7,
  attenuationColor: new THREE.Color(0xbfe6f2), attenuationDistance: 34,
  clearcoat: 0.55, clearcoatRoughness: 0.3,
  iridescence: 0.22, iridescenceIOR: 1.25,
  envMapIntensity: 0.45,
})
const droplet = new THREE.Mesh(new THREE.SphereGeometry(DROPLET_R, 96, 64), dropMat)
scene.add(droplet)

const rimMat = new THREE.ShaderMaterial({
  transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
  uniforms: { uI: { value: 0.5 } },
  vertexShader: `
    varying vec3 vN, vV;
    void main(){
      vN = normalize(normalMatrix * normal);
      vec4 mv = modelViewMatrix * vec4(position, 1.0);
      vV = -mv.xyz;
      gl_Position = projectionMatrix * mv;
    }`,
  fragmentShader: `
    uniform float uI;
    varying vec3 vN, vV;
    void main(){
      float f = pow(1.0 - abs(dot(normalize(vN), normalize(vV))), 3.2);
      gl_FragColor = vec4(vec3(0.62, 0.84, 1.0) * f * uI, f * uI);
    }`,
})
const rim = new THREE.Mesh(new THREE.SphereGeometry(DROPLET_R * 1.004, 64, 48), rimMat)
droplet.add(rim)

const underGlow = new THREE.Mesh(
  new THREE.CircleGeometry(19, 48).rotateX(-Math.PI / 2),
  new THREE.MeshBasicMaterial({ map: glowTex, color: 0x3fa8ff, transparent: true, opacity: 0.13, blending: THREE.AdditiveBlending, depthWrite: false })
)
underGlow.position.y = -27.6
scene.add(underGlow)
const underShadow = new THREE.Mesh(
  new THREE.CircleGeometry(11, 48).rotateX(-Math.PI / 2),
  new THREE.MeshBasicMaterial({ map: shadowTex, color: 0x000000, transparent: true, opacity: 0.42, depthWrite: false })
)
underShadow.position.y = -27.1
scene.add(underShadow)

/* ================= city group ================= */
const city = new THREE.Group()
city.position.y = GROUND_Y
scene.add(city)

/* ================= ground / roads ================= */
const groundMat = new THREE.MeshStandardMaterial({ color: 0x7d6a50, roughness: 0.95, metalness: 0 })
const ground = new THREE.Mesh(new THREE.CircleGeometry(CITY_R + 0.6, 72).rotateX(-Math.PI / 2), groundMat)
city.add(ground)

const pavementMat = new THREE.MeshStandardMaterial({ color: 0x232936, roughness: 0.9, metalness: 0.1 })
const pavement = new THREE.Mesh(new THREE.CircleGeometry(CITY_R, 72).rotateX(-Math.PI / 2), pavementMat)
pavement.position.y = 0.012
city.add(pavement)

const plaza = new THREE.Mesh(
  new THREE.CircleGeometry(2.7, 48).rotateX(-Math.PI / 2),
  new THREE.MeshStandardMaterial({ color: 0x2a3140, roughness: 0.85, metalness: 0.15 })
)
plaza.position.y = 0.02
city.add(plaza)

const roadGeos = []
for (const r of ROAD_R) roadGeos.push(new THREE.TorusGeometry(r, 0.42, 6, 96).rotateX(Math.PI / 2).translate(0, 0.04, 0))
for (let i = 0; i < SPOKES; i++) {
  const a = (i / SPOKES) * Math.PI * 2
  roadGeos.push(new THREE.BoxGeometry(12.4, 0.06, 0.8).rotateY(-a).translate(Math.cos(a) * 7.4, 0.04, Math.sin(a) * 7.4))
}
const roadMesh = new THREE.Mesh(
  mergeGeometries(roadGeos),
  new THREE.MeshStandardMaterial({ color: 0x1c222c, roughness: 0.92, metalness: 0.05 })
)
city.add(roadMesh)

const enGeos = []
for (const r of ROAD_R) enGeos.push(new THREE.TorusGeometry(r, 0.05, 4, 96).rotateX(Math.PI / 2).translate(0, 0.075, 0))
for (let i = 0; i < SPOKES; i++) {
  const a = (i / SPOKES) * Math.PI * 2
  enGeos.push(new THREE.BoxGeometry(12.4, 0.02, 0.12).rotateY(-a).translate(Math.cos(a) * 7.4, 0.075, Math.sin(a) * 7.4))
}
const energyMat = new THREE.MeshBasicMaterial({
  color: 0x2fd8ff, transparent: true, opacity: 0, blending: THREE.AdditiveBlending,
  depthWrite: false, toneMapped: false,
})
const energyMesh = new THREE.Mesh(mergeGeometries(enGeos), energyMat)
city.add(energyMesh)

/* ================= buildings ================= */
const uNight = { value: 0 }
const uWorldTime = { value: 0 }
const bldGeo = new THREE.BoxGeometry(1, 1, 1)
const aScale = new THREE.InstancedBufferAttribute(new Float32Array(N_BUILDINGS * 3), 3)
const aSeed = new THREE.InstancedBufferAttribute(new Float32Array(N_BUILDINGS), 1)
bldGeo.setAttribute('aScale', aScale)
bldGeo.setAttribute('aSeed', aSeed)

const bldMat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.5, metalness: 0.35, envMapIntensity: 0.7 })
bldMat.onBeforeCompile = (shader) => {
  shader.uniforms.uNight = uNight
  shader.uniforms.uWorldTime = uWorldTime
  shader.vertexShader = shader.vertexShader
    .replace('#include <common>', `#include <common>
      attribute vec3 aScale;
      attribute float aSeed;
      varying vec3 vWinObj;
      varying vec3 vWinN;
      varying vec3 vWinScale;
      varying float vWinSeed;`)
    .replace('#include <begin_vertex>', `#include <begin_vertex>
      vWinObj = position;
      vWinN = normal;
      vWinScale = aScale;
      vWinSeed = aSeed;`)
  shader.fragmentShader = shader.fragmentShader
    .replace('#include <common>', `#include <common>
      uniform float uNight;
      uniform float uWorldTime;
      varying vec3 vWinObj;
      varying vec3 vWinN;
      varying vec3 vWinScale;
      varying float vWinSeed;
      float winHash(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
      vec2 winPlane(out float band){
        vec3 nn = normalize(vWinN);
        float wAxis = abs(nn.x) > 0.5 ? vWinScale.z : vWinScale.x;
        float hAxis = vWinScale.y;
        vec2 p = (abs(nn.x) > 0.5 ? vec2(vWinObj.z, vWinObj.y) : vec2(vWinObj.x, vWinObj.y)) * vec2(wAxis, hAxis);
        p.x += vWinSeed * 47.0;
        band = step(1.4, p.y + hAxis * 0.5) * step(0.8, hAxis * 0.5 - p.y);
        return p;
      }
      vec4 winCell(vec2 p, float band){
        vec2 g = vec2(1.45, 2.1);
        vec2 id = floor(p / g);
        vec2 f = fract(p / g);
        float m = (smoothstep(0.16, 0.28, f.x) * (1.0 - smoothstep(0.72, 0.84, f.x)))
                * (smoothstep(0.18, 0.30, f.y) * (1.0 - smoothstep(0.70, 0.82, f.y))) * band;
        return vec4(m, id.x, id.y, 0.0);
      }`)
    .replace('#include <color_fragment>', `#include <color_fragment>
      {
        float band = 0.0;
        vec2 p = winPlane(band);
        if (band > 0.0) {
          float m = winCell(p, band).x;
          diffuseColor.rgb *= 1.0 - 0.42 * m;
          diffuseColor.rgb *= 0.72 + 0.28 * (vWinObj.y + 0.5);
        }
      }`)
    .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
      {
        float band = 0.0;
        vec2 p = winPlane(band);
        vec4 w = winCell(p, band);
        vec2 id = w.yz;
        float rate = 0.38 + 0.42 * winHash(vec2(vWinSeed * 13.7, vWinSeed * 7.31 + 2.0));
        float lit = uNight * rate;
        float on = step(1.0 - lit, winHash(id * 1.37 + vec2(vWinSeed * 3.1, 7.7)));
        on *= 0.8 + 0.2 * sin(uWorldTime * (1.5 + 2.5 * winHash(id + 3.3)) + id.x * 17.0);
        float tc = winHash(id * 0.71 + vec2(2.2, 9.1) + vWinSeed);
        vec3 wc = mix(vec3(1.0, 0.85, 0.62), vec3(0.78, 0.92, 1.0), step(0.7, tc));
        wc = mix(wc, vec3(0.5, 1.0, 0.85), step(0.93, tc));
        totalEmissiveRadiance += wc * w.x * on * (2.4 * uNight);
      }`)
}
const bldMesh = new THREE.InstancedMesh(bldGeo, bldMat, N_BUILDINGS)
bldMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage)
city.add(bldMesh)

const bX = new Float32Array(N_BUILDINGS), bZ = new Float32Array(N_BUILDINGS)
const bW = new Float32Array(N_BUILDINGS), bD = new Float32Array(N_BUILDINGS), bH = new Float32Array(N_BUILDINGS)
const bStart = new Float32Array(N_BUILDINGS), bDur = new Float32Array(N_BUILDINGS), bSeed = new Float32Array(N_BUILDINGS)

/* ================= rocks ================= */
const rockGeo = new THREE.DodecahedronGeometry(0.55, 0)
const rockMat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 1, metalness: 0, flatShading: true })
const rockMesh = new THREE.InstancedMesh(rockGeo, rockMat, N_ROCKS)
rockMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage)
city.add(rockMesh)
const rPos = new Float32Array(N_ROCKS * 3), rScl = new Float32Array(N_ROCKS), rRot = new Float32Array(N_ROCKS * 3)

/* ================= trees ================= */
const trunkMesh = new THREE.InstancedMesh(
  new THREE.CylinderGeometry(0.07, 0.09, 0.55, 6),
  new THREE.MeshStandardMaterial({ color: 0x5b4a3c, roughness: 1 }), N_TREES)
const crownMesh = new THREE.InstancedMesh(
  new THREE.ConeGeometry(0.55, 1.7, 7),
  new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.9, flatShading: true }), N_TREES)
trunkMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage)
crownMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage)
city.add(trunkMesh, crownMesh)
const tPos = new Float32Array(N_TREES * 2), tS0 = new Float32Array(N_TREES), tSc = new Float32Array(N_TREES)

/* ================= roof beacons ================= */
const beaconGeo = new THREE.BufferGeometry()
beaconGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(N_BEACON * 3), 3))
beaconGeo.setAttribute('aPhase', new THREE.BufferAttribute(new Float32Array(N_BEACON), 1))
const uBeaconI = { value: 0 }
const beaconMat = new THREE.ShaderMaterial({
  transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
  uniforms: { uI: uBeaconI, uT: uWorldTime, uPS: { value: 1000 } },
  vertexShader: `
    attribute float aPhase;
    uniform float uI, uT, uPS;
    varying float vA;
    void main(){
      float pulse = pow(0.5 + 0.5 * sin(uT * 2.0 + aPhase * 6.283), 3.0);
      vA = uI * (0.25 + 0.75 * pulse);
      vec4 mv = modelViewMatrix * vec4(position, 1.0);
      gl_PointSize = (0.35 + 0.45 * pulse) * uPS / -mv.z;
      gl_Position = projectionMatrix * mv;
    }`,
  fragmentShader: `
    varying float vA;
    void main(){
      float d = length(gl_PointCoord - 0.5);
      float a = smoothstep(0.5, 0.02, d) * vA;
      gl_FragColor = vec4(vec3(1.0, 0.32, 0.26) * a * 1.8, a);
    }`,
})
const beacons = new THREE.Points(beaconGeo, beaconMat)
beacons.frustumCulled = false
city.add(beacons)

/* ================= street glow ================= */
const glowN = ROAD_R.length * SPOKES + 6
const glowGeo = new THREE.BufferGeometry()
const glowPos = new Float32Array(glowN * 3), glowBr = new Float32Array(glowN)
{
  let i = 0
  for (const r of ROAD_R) for (let k = 0; k < SPOKES; k++) {
    const a = (k / SPOKES) * Math.PI * 2
    glowPos[i * 3] = Math.cos(a) * r; glowPos[i * 3 + 1] = 0.3; glowPos[i * 3 + 2] = Math.sin(a) * r
    glowBr[i] = 0.5 + Math.random() * 0.5; i++
  }
  for (let k = 0; k < 6; k++) {
    const a = (k / 6) * Math.PI * 2
    glowPos[i * 3] = Math.cos(a) * 1.8; glowPos[i * 3 + 1] = 0.3; glowPos[i * 3 + 2] = Math.sin(a) * 1.8
    glowBr[i] = 0.5 + Math.random() * 0.5; i++
  }
}
glowGeo.setAttribute('position', new THREE.BufferAttribute(glowPos, 3))
glowGeo.setAttribute('aBr', new THREE.BufferAttribute(glowBr, 1))
const uGlowI = { value: 0 }
const glowMat = new THREE.ShaderMaterial({
  transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
  uniforms: { uI: uGlowI, uPS: { value: 1000 } },
  vertexShader: `
    attribute float aBr;
    uniform float uI, uPS;
    varying float vA;
    void main(){
      vA = aBr * uI;
      vec4 mv = modelViewMatrix * vec4(position, 1.0);
      gl_PointSize = (0.45 + 0.5 * aBr) * uPS * 0.62 / -mv.z;
      gl_Position = projectionMatrix * mv;
    }`,
  fragmentShader: `
    varying float vA;
    void main(){
      float d = length(gl_PointCoord - 0.5);
      float a = smoothstep(0.5, 0.02, d) * vA;
      gl_FragColor = vec4(vec3(1.0, 0.83, 0.58) * a * 1.6, a);
    }`,
})
const streetGlow = new THREE.Points(glowGeo, glowMat)
streetGlow.frustumCulled = false
city.add(streetGlow)

/* ================= spire ================= */
const spireG = new THREE.Group()
city.add(spireG)
const spireMat = new THREE.MeshStandardMaterial({ color: 0x39424e, roughness: 0.4, metalness: 0.6, envMapIntensity: 0.8 })
{
  const base = new THREE.Mesh(new THREE.CylinderGeometry(1.5, 1.8, 1.4, 24), spireMat)
  base.position.y = 0.7
  const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.65, 1.1, 9.0, 20), spireMat)
  shaft.position.y = 1.4 + 4.5
  const tip = new THREE.Mesh(new THREE.ConeGeometry(0.55, 4.6, 16), spireMat)
  tip.position.y = 10.4 + 2.3
  spireG.add(base, shaft, tip)
}
const spireBeacon = new THREE.Sprite(new THREE.SpriteMaterial({
  map: glowTex, color: 0x6fe3ff, transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false,
}))
spireBeacon.position.y = 15.4
spireBeacon.scale.setScalar(3)
spireG.add(spireBeacon)
const holoMat = new THREE.MeshBasicMaterial({
  color: 0x53e6ff, transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false, side: THREE.DoubleSide,
})
const holo1 = new THREE.Mesh(new THREE.TorusGeometry(2.2, 0.045, 8, 64, Math.PI * 1.3).rotateX(Math.PI / 2), holoMat)
holo1.position.y = 11.8
const holo2 = new THREE.Mesh(new THREE.TorusGeometry(2.9, 0.035, 8, 64, Math.PI * 0.75).rotateX(Math.PI / 2), holoMat)
holo2.position.y = 12.8
spireG.add(holo1, holo2)

/* ================= drones ================= */
const droneGlowMat = () => new THREE.SpriteMaterial({
  map: glowTex, color: 0x6fe3ff, transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false,
})
const drones = []
{
  const R = mulberry32(99)
  for (let i = 0; i < 5; i++) {
    const glow = new THREE.Sprite(droneGlowMat())
    glow.scale.setScalar(1.1)
    const body = new THREE.Mesh(
      new THREE.CylinderGeometry(0.24, 0.3, 0.07, 10),
      new THREE.MeshBasicMaterial({ color: 0x141b24 })
    )
    scene.add(glow, body)
    drones.push({
      glow, body,
      r: 5 + R() * 7, y: 3 + R() * 5.5,
      w: (0.15 + R() * 0.3) * (R() > 0.5 ? 1 : -1),
      phase: R() * Math.PI * 2,
    })
  }
}

/* ================= cars ================= */
const carMesh = new THREE.InstancedMesh(
  new THREE.BoxGeometry(0.62, 0.16, 0.3),
  new THREE.MeshBasicMaterial({ color: 0xffffff, toneMapped: false }), N_CARS)
carMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage)
city.add(carMesh)
const cars = []
{
  const R = mulberry32(1234)
  const warm = new THREE.Color(1.0, 0.93, 0.8)
  const red = new THREE.Color(1.0, 0.32, 0.26)
  for (let i = 0; i < N_CARS; i++) {
    let c
    if (i < 56) {
      const k = i % ROAD_R.length
      const dir = k % 2 === 0 ? 1 : -1
      c = { type: 0, k, dir, a0: R() * Math.PI * 2, v: 2.0 + R() * 1.6 }
    } else {
      const k = (i - 56) % SPOKES
      const dir = R() > 0.5 ? 1 : -1
      c = { type: 1, k, dir, d0: R() * 12.2, v: 1.4 + R() * 1.2 }
    }
    cars.push(c)
    carMesh.setColorAt(i, c.dir === 1 ? warm : red)
  }
  carMesh.instanceColor.needsUpdate = true
}

/* ================= rain ================= */
const rainGeo = new THREE.BufferGeometry()
const rainPos = new Float32Array(N_RAIN * 3)
const rainV = new Float32Array(N_RAIN)
for (let i = 0; i < N_RAIN; i++) {
  let x, y, z
  do {
    const a = Math.random() * Math.PI * 2, rr = Math.sqrt(Math.random()) * 21
    x = Math.cos(a) * rr; z = Math.sin(a) * rr
    y = GROUND_Y + Math.random() * (23 - GROUND_Y)
  } while (x * x + y * y + z * z > 22 * 22)
  rainPos[i * 3] = x; rainPos[i * 3 + 1] = y; rainPos[i * 3 + 2] = z
  rainV[i] = 26 + Math.random() * 14
}
rainGeo.setAttribute('position', new THREE.BufferAttribute(rainPos, 3))
rainGeo.setDrawRange(0, 0)
const rainMat = new THREE.PointsMaterial({
  map: rainTex, color: 0xb6d4ea, size: 1.0, sizeAttenuation: true,
  transparent: true, opacity: 0.5, depthWrite: false,
})
const rain = new THREE.Points(rainGeo, rainMat)
rain.frustumCulled = false
rain.visible = false
scene.add(rain)

/* ================= clouds ================= */
const cloudGroup = new THREE.Group()
scene.add(cloudGroup)
const cloudSprites = []
{
  const R = mulberry32(555)
  for (let i = 0; i < 12; i++) {
    const m = new THREE.SpriteMaterial({
      map: cloudTex, color: 0x5b6577, transparent: true, opacity: 0, depthWrite: false,
    })
    const s = new THREE.Sprite(m)
    const a = R() * Math.PI * 2, rr = 2 + R() * 11
    s.position.set(Math.cos(a) * rr, 13.5 + R() * 5.5, Math.sin(a) * rr)
    s.scale.setScalar(12 + R() * 9)
    s.userData.base = 0.6 + R() * 0.4
    cloudGroup.add(s)
    cloudSprites.push(s)
  }
}

/* ================= city generation ================= */
const _m4 = new THREE.Matrix4()
const _q = new THREE.Quaternion()
const _p = new THREE.Vector3()
const _s = new THREE.Vector3()
const _col = new THREE.Color()
const Y_AXIS = new THREE.Vector3(0, 1, 0)

let nBeacons = 0
let maxBEnd = 0

function generateCity() {
  const R = mulberry32((Math.random() * 1e9) | 0)

  // ---- buildings ----
  const bands = [
    { rMin: 1.2, rMax: 3.1, n: 12, hMul: 1.22 },
    { rMin: 4.1, rMax: 5.4, n: 16, hMul: 1.05 },
    { rMin: 6.3, rMax: 7.6, n: 20, hMul: 0.95 },
    { rMin: 8.5, rMax: 9.8, n: 24, hMul: 0.85 },
    { rMin: 10.7, rMax: 12.0, n: 30, hMul: 0.72 },
  ]
  const palette = [0x93a7bc, 0x78b3a6, 0x8091a8, 0x9d93bd, 0xb4c2d1, 0x6f97b4]
  let i = 0
  nBeacons = 0
  for (const b of bands) {
    for (let k = 0; k < b.n; k++, i++) {
      const a = R() * Math.PI * 2
      const r = b.rMin + R() * (b.rMax - b.rMin)
      let x = Math.cos(a) * r, z = Math.sin(a) * r
      for (let sIdx = 0; sIdx < SPOKES; sIdx++) {
        const sa = (sIdx / SPOKES) * Math.PI * 2
        const proj = x * Math.cos(sa) + z * Math.sin(sa)
        const perp = x * Math.sin(sa) - z * Math.cos(sa)
        if (Math.abs(perp) < 0.95) {
          const np = (perp < 0 ? -1 : 1) * 0.95
          x = proj * Math.cos(sa) - np * Math.sin(sa)
          z = proj * Math.sin(sa) + np * Math.cos(sa)
        }
      }
      let h = (2.0 + R() * R() * 10.5) * b.hMul
      h = clamp(h, 1.8, 11.8)
      const w = 1.0 + R() * 1.6, d = 1.0 + R() * 1.6
      bX[i] = x; bZ[i] = z; bW[i] = w; bD[i] = d; bH[i] = h
      bStart[i] = Math.pow(R(), 1.25) * AGE_FULL * 0.72
      bDur[i] = 5 + R() * 7
      maxBEnd = Math.max(maxBEnd, bStart[i] + bDur[i])
      bSeed[i] = R() * 100
      aScale.setXYZ(i, w, h, d)
      aSeed.setX(i, bSeed[i])
      _col.setHex(R() < 0.1 ? 0xd9a869 : palette[(R() * palette.length) | 0])
      _col.offsetHSL(0, 0, (R() - 0.5) * 0.1)
      bldMesh.setColorAt(i, _col)
      if (h > 8.6 && nBeacons < N_BEACON) {
        const bi = nBeacons++
        beaconGeo.attributes.position.setXYZ(bi, x, h + 0.3, z)
        beaconGeo.attributes.aPhase.setX(bi, R() * 6.283)
      }
    }
  }
  aScale.needsUpdate = true
  aSeed.needsUpdate = true
  bldMesh.instanceColor.needsUpdate = true
  beaconGeo.attributes.position.needsUpdate = true
  beaconGeo.attributes.aPhase.needsUpdate = true
  beacons.geometry.setDrawRange(0, nBeacons)

  // ---- rocks ----
  for (let k = 0; k < N_ROCKS; k++) {
    const a = R() * Math.PI * 2, r = 1.6 + R() * (CITY_R - 1.4)
    rPos[k * 3] = Math.cos(a) * r
    rPos[k * 3 + 1] = -0.15
    rPos[k * 3 + 2] = Math.sin(a) * r
    rScl[k] = 0.35 + R() * 1.0
    rRot[k * 3] = R() * Math.PI * 2
    rRot[k * 3 + 1] = R() * Math.PI * 2
    rRot[k * 3 + 2] = R() * Math.PI * 2
    _col.setHex(0x71604c).offsetHSL(0, 0, (R() - 0.5) * 0.12)
    rockMesh.setColorAt(k, _col)
  }
  rockMesh.instanceColor.needsUpdate = true

  // ---- trees ----
  for (let k = 0; k < N_TREES; k++) {
    let x = 0, z = 0, ok = false
    for (let tries = 0; tries < 40 && !ok; tries++) {
      const a = R() * Math.PI * 2, r = 4.0 + R() * 9.8
      x = Math.cos(a) * r; z = Math.sin(a) * r
      ok = true
      for (const rr of ROAD_R) if (Math.abs(r - rr) < 0.8) { ok = false; break }
      if (ok) for (let sIdx = 0; sIdx < SPOKES; sIdx++) {
        const sa = (sIdx / SPOKES) * Math.PI * 2
        if (Math.abs(x * Math.sin(sa) - z * Math.cos(sa)) < 0.95) { ok = false; break }
      }
      if (r > CITY_R - 0.3) ok = false
    }
    tPos[k * 2] = x; tPos[k * 2 + 1] = z
    tS0[k] = 0.3 + R() * 0.5
    tSc[k] = 0.75 + R() * 0.55
    _col.setHex(0x2f9e7d).offsetHSL(0.02 * (R() - 0.5), 0, (R() - 0.5) * 0.15)
    crownMesh.setColorAt(k, _col)
  }
  crownMesh.instanceColor.needsUpdate = true
  updateBuildings.dirty = true
}

/* ================= per-frame updaters ================= */
function updateBuildings() {
  if (state.age >= maxBEnd && !updateBuildings.dirty) return
  for (let i = 0; i < N_BUILDINGS; i++) {
    const t = clamp((state.age - bStart[i]) / bDur[i], 0, 1)
    if (t <= 0.0001) {
      _s.set(0.0001, 0.0001, 0.0001)
    } else {
      const eC = easeOutCubic(t)
      _s.set(
        bW[i] * (0.5 + 0.5 * eC),
        Math.max(0.001, bH[i] * easeOutBack(t)),
        bD[i] * (0.5 + 0.5 * eC)
      )
    }
    _p.set(bX[i], _s.y * 0.5, bZ[i])
    _m4.compose(_p, _q, _s)
    bldMesh.setMatrixAt(i, _m4)
  }
  bldMesh.instanceMatrix.needsUpdate = true
  updateBuildings.dirty = false
}
updateBuildings.dirty = true
generateCity()

function updateRocks(g) {
  const f = 1 - sstep(0.02, 0.3, g)
  const e = f > 0.001
  for (let k = 0; k < N_ROCKS; k++) {
    const sc = e ? Math.max(0.001, rScl[k] * f) : 0.001
    _p.set(rPos[k * 3], rPos[k * 3 + 1] * f, rPos[k * 3 + 2])
    _q.setFromEuler(new THREE.Euler(rRot[k * 3], rRot[k * 3 + 1], rRot[k * 3 + 2]))
    _s.set(sc, sc * (0.6 + 0.4 * rScl[k]), sc)
    _m4.compose(_p, _q, _s)
    rockMesh.setMatrixAt(k, _m4)
  }
  rockMesh.instanceMatrix.needsUpdate = true
}

function updateTrees(g) {
  for (let k = 0; k < N_TREES; k++) {
    const t = clamp((g - tS0[k]) / 0.16, 0, 1)
    const sc = t <= 0.001 ? 0.001 : tSc[k] * easeOutBack(t)
    const x = tPos[k * 2], z = tPos[k * 2 + 1]
    _q.identity()
    _p.set(x, 0.275 * sc, z); _s.set(sc, sc, sc); _m4.compose(_p, _q, _s); trunkMesh.setMatrixAt(k, _m4)
    _p.set(x, 1.4 * sc, z); _m4.compose(_p, _q, _s); crownMesh.setMatrixAt(k, _m4)
  }
  trunkMesh.instanceMatrix.needsUpdate = true
  crownMesh.instanceMatrix.needsUpdate = true
}

function updateCars() {
  const g = clamp(state.age / AGE_FULL, 0, 1)
  const night = uNight.value
  const traffic = sstep(0.5, 0.75, g) * (0.4 + 0.6 * clamp(night * 1.5, 0, 1))
  const active = Math.floor(N_CARS * traffic)
  carMesh.material.color.setScalar(0.35 + 1.15 * night)
  for (let i = 0; i < N_CARS; i++) {
    if (i >= active) {
      _p.set(0, -10, 0); _s.set(0.0001, 0.0001, 0.0001)
    } else {
      const c = cars[i]
      let yaw
      if (c.type === 0) {
        const r = ROAD_R[c.k]
        const dist = (c.v * worldTime) % (Math.PI * 2 * r)
        const a = c.a0 + c.dir * dist / r
        const rr = r + c.dir * 0.2
        _p.set(Math.cos(a) * rr, 0.15, Math.sin(a) * rr)
        yaw = a - c.dir * Math.PI / 2
        _s.set(1, 1, 1)
      } else {
        const th = (c.k / SPOKES) * Math.PI * 2
        const span = 12.2
        const d = c.dir === 1
          ? (c.d0 + c.v * worldTime) % span
          : span - ((c.d0 + c.v * worldTime) % span)
        const ux = Math.cos(th), uz = Math.sin(th)
        _p.set(ux * d - uz * 0.2 * c.dir, 0.15, uz * d + ux * 0.2 * c.dir)
        yaw = c.dir === 1 ? -th : -th + Math.PI
        _s.set(1, 1, 1)
      }
      _q.setFromAxisAngle(Y_AXIS, yaw)
      _m4.compose(_p, _q, _s)
    }
    carMesh.setMatrixAt(i, _m4)
  }
  carMesh.instanceMatrix.needsUpdate = true
}

function updateRain(dt) {
  const count = Math.floor(state.weather * N_RAIN)
  rain.visible = count > 0
  rainGeo.setDrawRange(0, count)
  rainMat.opacity = Math.min(1, state.weather * 1.7) * 0.65
  if (count === 0) return
  const dtR = dt * state.speed * (0.7 + 0.6 * state.weather)
  if (dtR <= 0) return
  const arr = rainPos
  const windX = Math.sin(rt * 0.35) * 7 * state.weather
  const windZ = Math.cos(rt * 0.27) * 5 * state.weather
  for (let i = 0; i < count; i++) {
    let x = arr[i * 3], y = arr[i * 3 + 1], z = arr[i * 3 + 2]
    y -= rainV[i] * dtR
    x += windX * dtR
    z += windZ * dtR
    if (y < GROUND_Y + 0.15) {
      const a = Math.random() * Math.PI * 2, rr = Math.sqrt(Math.random()) * 21
      x = Math.cos(a) * rr; z = Math.sin(a) * rr
      y = 15 + Math.random() * 8
    }
    arr[i * 3] = x; arr[i * 3 + 1] = y; arr[i * 3 + 2] = z
  }
  rainGeo.attributes.position.needsUpdate = true
}

/* ================= lightning ================= */
let flash = 0
let flashes = []
let nextFlash = 3

function updateLightning(dt) {
  // trigger new flashes when stormy
  if (state.weather > 0.55 && rt > nextFlash) {
    flashes.push(rt)
    nextFlash = rt + 1.0 + Math.random() * 4.0 * (1.25 - state.weather)
  }
  let f = 0
  for (const t0 of flashes) {
    const dt0 = rt - t0
    if (dt0 < 0) continue
    // double-strike envelope
    const p1 = Math.max(0, 1 - dt0 * 14)
    const p2 = Math.max(0, Math.sin(Math.min(1, (dt0 - 0.12) * 10) * Math.PI)) * Math.exp(-(dt0 - 0.12) * 6)
    f = Math.max(f, p1, dt0 > 0.12 ? p2 : 0)
  }
  flashes = flashes.filter((t0) => rt - t0 < 1.2)
  flash = Math.min(1.6, f * (0.6 + 0.9 * state.weather))
  skyUniforms.uFlash.value = flash
  lightningLight.intensity = flash * 3.2
  if (flash > 0.02) {
    const a = Math.random() * Math.PI * 2
    lightningLight.position.set(Math.cos(a) * 40, 50, Math.sin(a) * 40)
  }
  amb.intensity = 0.13 + flash * 0.5
}

/* ================= day / night / weather ================= */
const _sunDir = new THREE.Vector3()
const _topC = new THREE.Color(), _botC = new THREE.Color()
const _tmpC = new THREE.Color()
const C = {
  dayTop: new THREE.Color(0x3d7bd9), dayBot: new THREE.Color(0xbfe0f5),
  nightTop: new THREE.Color(0x05070f), nightBot: new THREE.Color(0x0c1220),
  greyTop: new THREE.Color(0x39404c), greyBot: new THREE.Color(0x4a525e),
  sunHigh: new THREE.Color(0xfff3d0), sunLow: new THREE.Color(0xff8a3d),
  waste: new THREE.Color(0x7d6a50), city: new THREE.Color(0x2e3440),
  cloudDay: new THREE.Color(0x5b6577), cloudStorm: new THREE.Color(0x1b202a),
}

function updateEnvironment() {
  const clock = state.clock
  // sun angle: 6:00 sunrise, 12:00 zenith, 18:00 sunset
  const A = ((clock - 6) / 12) * Math.PI
  _sunDir.set(Math.cos(A), Math.sin(A), 0.32).normalize()
  const e = _sunDir.y // elevation
  const dayF = sstep(-0.08, 0.25, e)
  const night = 1 - sstep(-0.15, 0.12, e)
  const duskF = clamp(1 - Math.abs(e) * 3.4, 0, 1) * (1 - state.weather * 0.4)
  const w = state.weather

  // sky colors
  _topC.copy(C.nightTop).lerp(C.dayTop, dayF)
  _botC.copy(C.nightBot).lerp(C.dayBot, dayF)
  const haze = w * 0.8
  _topC.lerp(C.greyTop, haze * 0.75)
  _botC.lerp(C.greyBot, haze * 0.85)
  if (w > 0.6) { _topC.multiplyScalar(1 - (w - 0.6) * 0.5); _botC.multiplyScalar(1 - (w - 0.6) * 0.4) }
  skyUniforms.uTop.value.copy(_topC)
  skyUniforms.uBot.value.copy(_botC)
  skyUniforms.uSunDir.value.copy(_sunDir)
  skyUniforms.uSunI.value = dayF * (1 - w * 0.85)
  skyUniforms.uDusk.value = duskF
  skyUniforms.uNight.value = night * (1 - w * 0.6)
  skyUniforms.uHaze.value = haze
  skyUniforms.uTime.value = rt

  // sun / moon sprites
  sunSprite.position.copy(_sunDir).multiplyScalar(290)
  sunSprite.material.opacity = sstep(-0.16, 0.04, e) * (1 - w * 0.85)
  sunSprite.material.color.copy(C.sunHigh).lerp(C.sunLow, duskF)
  moonSprite.position.copy(_sunDir).multiplyScalar(-290)
  moonSprite.material.opacity = night * (1 - w * 0.6) * 0.9

  // lights
  sunLight.position.copy(_sunDir).multiplyScalar(60)
  sunLight.intensity = dayF * 2.6 * (1 - w * 0.55)
  sunLight.color.copy(C.sunHigh).lerp(C.sunLow, duskF)
  moonLight.position.copy(_sunDir).multiplyScalar(-60)
  moonLight.intensity = night * 0.5 * (1 - w * 0.5)
  hemi.intensity = 0.14 + 0.5 * dayF * (1 - w * 0.5) + 0.04
  hemi.color.copy(_topC).lerp(_botC, 0.4)

  // shared night uniform (window lights etc.)
  uNight.value = night * (1 - 0.45 * w)
  uGlowI.value = uNight.value * sstep(0.2, 0.45, clamp(state.age / AGE_FULL, 0, 1)) * 0.9
  uBeaconI.value = uNight.value * sstep(0.6, 0.8, clamp(state.age / AGE_FULL, 0, 1))
  return { e, dayF, night, duskF }
}

/* ================= UI ================= */
let storm = { active: false, t0: 0 }
const STORM_RISE = 5, STORM_HOLD = 5, STORM_FALL = 9

function fmtClock(c) {
  const h = Math.floor(c) % 24
  const m = Math.floor((c % 1) * 60)
  return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}`
}
function phaseOf(g) {
  if (g < 0.06) return ['荒地', '#b0a48e']
  if (g < 0.5) return ['建设中', '#ffb454']
  if (g < 0.95) return ['初具规模', '#5fd39a']
  return ['灯火之城', '#6fe3ff']
}
function weatherName(w) {
  if (w < 0.2) return '☀️ 晴'
  if (w < 0.5) return '🌦 微雨'
  if (w < 0.8) return '🌧 雨'
  return '⛈ 暴风雨'
}

let draggingClock = false, draggingWeather = false
clockRange.addEventListener('pointerdown', () => (draggingClock = true))
window.addEventListener('pointerup', () => { draggingClock = false; draggingWeather = false })
clockRange.addEventListener('input', () => { state.clock = parseFloat(clockRange.value) })
weatherRange.addEventListener('pointerdown', () => (draggingWeather = true))
weatherRange.addEventListener('input', () => {
  state.weather = parseFloat(weatherRange.value) / 100
  storm.active = false
  stormBtn.classList.remove('busy')
  stormBtn.textContent = '⚡ 召唤暴风雨'
})

speedSeg.addEventListener('click', (ev) => {
  const btn = ev.target.closest('button')
  if (!btn) return
  state.speed = parseFloat(btn.dataset.s)
  for (const b of speedSeg.children) b.classList.toggle('on', b === btn)
})

stormBtn.addEventListener('click', () => {
  storm.active = true
  storm.t0 = rt
  stormBtn.classList.add('busy')
  stormBtn.textContent = '⛈ 暴风雨进行中…'
})

regrowBtn.addEventListener('click', () => {
  state.age = 0
  maxBEnd = 0
  generateCity()
})

rotateBtn.addEventListener('click', () => {
  state.autoRotate = !state.autoRotate
  rotateBtn.classList.toggle('on', state.autoRotate)
})

let lastUI = ''
function updateUI() {
  if (!draggingClock) clockRange.value = state.clock
  if (!draggingWeather) weatherRange.value = state.weather * 100
  const cs = fmtClock(state.clock)
  clockSmall.textContent = cs
  const day = Math.floor(state.age / 24) + 1
  const g = clamp(state.age / AGE_FULL, 0, 1)
  const [phName, phColor] = phaseOf(g)
  const key = cs + day + phName
  if (key !== lastUI) {
    lastUI = key
    clockText.textContent = cs
    dayText.textContent = `第 ${day} 天`
    phaseText.textContent = phName
    phaseDot.style.setProperty('--c', phColor)
  }
  weatherLabel.textContent = weatherName(state.weather)
}

/* ================= resize ================= */
function onResize() {
  const w = window.innerWidth, h = window.innerHeight
  renderer.setSize(w, h)
  camera.aspect = w / h
  camera.updateProjectionMatrix()
  const ps = renderer.domElement.height / (2 * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)))
  beaconMat.uniforms.uPS.value = ps
  glowMat.uniforms.uPS.value = ps
}
window.addEventListener('resize', onResize)
onResize()

/* ================= main loop ================= */
let last = performance.now()
renderer.setAnimationLoop((now) => {
  const dt = clamp((now - last) / 1000, 0, 0.05)
  last = now
  rt += dt

  // advance time
  state.age += dt * state.speed * HOURS_PER_SEC
  state.clock = (state.clock + dt * state.speed * HOURS_PER_SEC) % 24
  worldTime += dt * state.speed
  uWorldTime.value = worldTime

  // scripted storm
  if (storm.active) {
    const t = rt - storm.t0
    let wv
    if (t < STORM_RISE) wv = t / STORM_RISE
    else if (t < STORM_RISE + STORM_HOLD) wv = 1
    else if (t < STORM_RISE + STORM_HOLD + STORM_FALL) wv = 1 - (t - STORM_RISE - STORM_HOLD) / STORM_FALL
    else {
      wv = 0
      storm.active = false
      stormBtn.classList.remove('busy')
      stormBtn.textContent = '⚡ 召唤暴风雨'
    }
    state.weather = wv
  }

  updateEnvironment()
  updateLightning(dt)
  const g = clamp(state.age / AGE_FULL, 0, 1)

  // ground & city scale-in
  const gRoad = sstep(0.04, 0.3, g)
  const roadS = 0.001 + 0.999 * easeOutCubic(gRoad)
  pavement.scale.setScalar(roadS)
  roadMesh.scale.setScalar(roadS)
  plaza.scale.setScalar(roadS)
  groundMat.color.copy(C.waste).lerp(C.city, sstep(0.05, 0.4, g))
  energyMat.opacity = (0.18 + 0.82 * uNight.value) * sstep(0.3, 0.55, g) * (0.7 + 0.3 * Math.sin(worldTime * 1.6))

  // growth
  updateBuildings()
  updateRocks(g)
  updateTrees(g)
  updateCars()

  // spire
  const sS = sstep(0.03, 0.16, g)
  spireG.scale.set(0.55 + 0.45 * sS, Math.max(0.001, sS), 0.55 + 0.45 * sS)
  spireBeacon.material.opacity = sS * (0.3 + 0.7 * uNight.value) * (0.5 + 0.5 * Math.sin(worldTime * 2.4))
  holoMat.opacity = sS * (0.25 + 0.75 * uNight.value) * 0.9
  holo1.rotation.y = worldTime * 0.8
  holo2.rotation.y = -worldTime * 1.1

  // drones
  const droneG = sstep(0.8, 0.9, g)
  for (const d of drones) {
    if (droneG < 0.01) { d.body.visible = false; d.glow.visible = false; continue }
    const a = d.phase + d.w * worldTime
    const x = Math.cos(a) * d.r, z = Math.sin(a) * d.r
    const y = d.y + Math.sin(worldTime * 0.9 + d.phase * 3) * 0.6
    d.body.position.set(x, y, z)
    d.glow.position.set(x, y + 0.05, z)
    d.glow.material.opacity = droneG * (0.4 + 0.6 * (0.5 + 0.5 * Math.sin(worldTime * 2.2 + d.phase * 5)))
    d.body.visible = d.glow.visible = true
  }

  // weather: clouds & rain
  cloudGroup.rotation.y += dt * state.speed * (0.02 + 0.05 * state.weather)
  _tmpC.copy(C.cloudDay).lerp(C.cloudStorm, state.weather)
  for (const s of cloudSprites) {
    s.material.opacity = s.userData.base * state.weather
    s.material.color.copy(_tmpC)
  }
  updateRain(dt)

  // droplet wobble & rim
  const wob = 1 + 0.006 * Math.sin(rt * 1.9) * (0.4 + state.weather) + flash * 0.012
  droplet.scale.setScalar(wob)
  rimMat.uniforms.uI.value = 0.5 + 0.35 * state.weather + flash * 0.6

  // camera
  if (state.autoRotate && !interacting && rt - lastEnd > 3) controls.autoRotate = true
  else controls.autoRotate = false
  controls.update()

  renderer.render(scene, camera)
  updateUI()
})
