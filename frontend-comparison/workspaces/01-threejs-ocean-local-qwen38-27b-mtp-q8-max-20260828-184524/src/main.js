import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js'
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js'
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js'
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js'
import GUI from 'lil-gui'
import './style.css'

// ---------- 共享 GLSL：噪声 ----------
const NOISE = /* glsl */`
float hash21(vec2 p){
  p = fract(p * vec2(123.34, 345.45));
  p += dot(p, p + 34.345);
  return fract(p.x * p.y);
}
float vnoise(vec2 p){
  vec2 i = floor(p), f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  float a = hash21(i);
  float b = hash21(i + vec2(1.0, 0.0));
  float c = hash21(i + vec2(0.0, 1.0));
  float d = hash21(i + vec2(1.0, 1.0));
  return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}
float fbm(vec2 p){
  float v = 0.0;
  float amp = 0.5;
  mat2 m = mat2(1.6, 1.2, -1.2, 1.6);
  for (int i = 0; i < 5; i++){
    v += amp * vnoise(p);
    p = m * p;
    amp *= 0.5;
  }
  return v;
}
`

// 共享天空 uniforms 声明 + 天空颜色函数（水面反射复用）
const SKY_UNIFORMS = /* glsl */`
uniform vec3  uSunDir;
uniform vec3  uSunColor;
uniform vec3  uZenith;
uniform vec3  uHorizon;
uniform float uCloud;
uniform float uTime;
`
const SKY_FUNC = /* glsl */`
vec3 skyColor(vec3 d, float sunScale){
  float y = max(d.y, 0.0);
  vec3 col = mix(uHorizon, uZenith, pow(y, 0.25));
  float s = max(dot(d, uSunDir), 0.0);
  col += uSunColor * (pow(s, 1500.0) * 4.0
                    + pow(s, 300.0) * 0.9
                    + pow(s, 32.0) * 0.26
                    + pow(s, 5.0) * 0.05) * sunScale;
  if (d.y > 0.012){
    vec2 cuv = d.xz / (d.y + 0.18);
    cuv *= 0.14;
    cuv += vec2(uTime * 0.008, uTime * 0.004);
    float w = fbm(cuv * 1.35 + vec2(uTime * 0.012, 0.0));
    float c = fbm(cuv + w * 0.85);
    float cover = smoothstep(0.70 - uCloud * 0.30, 0.95 - uCloud * 0.20, c)
                * smoothstep(0.012, 0.16, d.y);
    float lit = 0.25 + 0.75 * pow(s, 1.5);
    vec3 cShadow = mix(uZenith * 0.78, vec3(0.34, 0.33, 0.44), 0.55);
    vec3 cLit = uSunColor * 0.9 + vec3(0.10, 0.08, 0.07);
    col = mix(col, mix(cShadow, cLit, lit), cover * 0.85);
  }
  return col;
}
`

const skyVert = /* glsl */`
varying vec3 vDir;
void main(){
  vDir = position;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}
`
const skyFrag = /* glsl */`
precision highp float;
${SKY_UNIFORMS}
varying vec3 vDir;
${NOISE}
${SKY_FUNC}
void main(){
  vec3 d = normalize(vDir);
  vec3 col = skyColor(d, 1.0);
  gl_FragColor = vec4(col, 1.0);
}
`

// ---------- 调色板：金色黄昏 -> 正午 ----------
const PALETTES = {
  golden: {
    sunElev: 0.115, azim: -0.35,
    sunColor: [1.55, 0.80, 0.42],
    zenith:   [0.09, 0.25, 0.52],
    horizon:  [0.99, 0.54, 0.29],
    deep:     [0.006, 0.055, 0.095],
    shallow:  [0.050, 0.270, 0.300],
    sss:      [0.10, 0.60, 0.48],
  },
  noon: {
    sunElev: 1.00, azim: 0.15,
    sunColor: [1.60, 1.45, 1.20],
    zenith:   [0.10, 0.36, 0.78],
    horizon:  [0.72, 0.84, 0.94],
    deep:     [0.006, 0.085, 0.150],
    shallow:  [0.030, 0.300, 0.360],
    sss:      [0.04, 0.66, 0.55],
  },
}
const state = {
  tod: 0.10,      // 0=黄昏 1=正午
  amp: 1.0,       // 浪高
  ripple: 1.0,    // 涟漪
  cloud: 0.30,    // 云量
  bloom: 0.15,   // 泛光
  drift: true,    // 镜头漂移
}

function applyPalette(){
  const a = PALETTES.golden, b = PALETTES.noon, t = state.tod
  const L = (x, y) => x + (y - x) * t
  const C = (x, y) => [L(x[0], y[0]), L(x[1], y[1]), L(x[2], y[2])]
  const sunElev = L(a.sunElev, b.sunElev)
  const azim = L(a.azim, b.azim)
  const sunDir = new THREE.Vector3(
    Math.sin(azim) * Math.cos(sunElev),
    Math.sin(sunElev),
    -Math.cos(azim) * Math.cos(sunElev),
  ).normalize()
  const set = (u, v) => { u.value.set(v[0], v[1], v[2]) }
  for (const mat of [skyMat, waterMat]){
    mat.uniforms.uSunDir.value.copy(sunDir)
    set(mat.uniforms.uSunColor, C(a.sunColor, b.sunColor))
    set(mat.uniforms.uZenith, C(a.zenith, b.zenith))
    set(mat.uniforms.uHorizon, C(a.horizon, b.horizon))
    mat.uniforms.uCloud.value = state.cloud
  }
  set(waterMat.uniforms.uDeep, C(a.deep, b.deep))
  set(waterMat.uniforms.uShallow, C(a.shallow, b.shallow))
  set(waterMat.uniforms.uSss, C(a.sss, b.sss))
}
let skyMat, waterMat

// ---------- 水面：Gerstner 波（顶点位移）+ FBM 涟漪（片元法线） ----------
const waterVert = /* glsl */`
uniform float uTime;
uniform float uAmpScale;

varying vec3 vWorldPos;
varying vec3 vNormalW;
varying float vCrest;

// 单一 Gerstner 波：位移 disp，法线增量 nrm（DX/DY 为单位方向分量）
#define GW(DX, DY, L, A) { \
  float k  = 6.28318530718 / L; \
  float ph = k * (DX * pos.x + DY * pos.z) - t * sqrt(9.8 * k); \
  float a  = A * uAmpScale; \
  float cs = cos(ph); \
  disp.x += a * cs * DX; \
  disp.z += a * cs * DY; \
  disp.y += a * sin(ph); \
  nrm.x  -= a * k * cs * DX; \
  nrm.z  -= a * k * cs * DY; \
}

void main(){
  vec3 pos = position;
  float t = uTime;
  vec3 disp = vec3(0.0);
  vec3 nrm  = vec3(0.0, 1.0, 0.0);
  GW( 0.86,  0.51, 46.0, 1.05)
  GW( 0.55, -0.84, 23.0, 0.55)
  GW(-0.34,  0.94, 12.0, 0.30)
  GW( 0.98, -0.20,  6.5, 0.16)
  GW(-0.70,  0.71,  3.2, 0.085)
  vWorldPos = pos + disp;
  vNormalW  = normalize(nrm);
  vCrest    = clamp(disp.y / 2.15 * 0.5 + 0.5, 0.0, 1.0);
  gl_Position = projectionMatrix * modelViewMatrix * vec4(vWorldPos, 1.0);
}
`

const waterFrag = /* glsl */`
precision highp float;
${SKY_UNIFORMS}
uniform vec3  uDeep;
uniform vec3  uShallow;
uniform vec3  uSss;
uniform float uRipple;

varying vec3 vWorldPos;
varying vec3 vNormalW;
varying float vCrest;
${NOISE}
${SKY_FUNC}

void main(){
  vec3 N = normalize(vNormalW);
  vec2 p = vWorldPos.xz;
  float t = uTime;

  // 中频涟漪法线（FBM 高度场差分）
  float e = 0.6;
  vec2 flow = vec2(t * 0.55, t * 0.32);
  float h  = fbm(p * 0.55 + flow);
  float hx = fbm(p * 0.55 + vec2(e, 0.0) + flow);
  float hz = fbm(p * 0.55 + vec2(0.0, e) + flow);
  vec2 grad = vec2(hx - h, hz - h) / e;
  vec3 rN = normalize(vec3(-grad.x * uRipple * 0.9, 1.0, -grad.y * uRipple * 0.9));
  N = normalize(N * 0.80 + rN * 0.50);

  // 高频碎浪微法线（闪烁光斑）
  float e2 = 0.25;
  vec2 p2 = p * 2.2 + flow * 1.8;
  float g2x = vnoise(p2 + vec2(e2, 0.0)) - vnoise(p2);
  float g2z = vnoise(p2 + vec2(0.0, e2)) - vnoise(p2);
  N = normalize(N + vec3(-g2x / e2 * uRipple * 0.24, 0.0, -g2z / e2 * uRipple * 0.24));

  vec3 V = normalize(cameraPosition - vWorldPos);
  float ndv = max(dot(N, V), 0.0);
  float fres = 0.02 + 0.98 * pow(1.0 - ndv, 5.0);

  vec3 R = reflect(-V, N);
  R.y = abs(R.y) * 0.95 + 0.03;
  vec3 sky = skyColor(R, 0.35);

  // 水体基础色：深 -> 浪尖浅
  vec3 base = mix(uDeep, uShallow, smoothstep(0.45, 0.85, vCrest) * 0.7);
  vec3 col = mix(base, sky, fres);

  // 太阳镜面：锐利核心 + 宽光晕 -> 金色光路
  float s = max(dot(R, uSunDir), 0.0);
  float spec = pow(s, 350.0) * 5.0 + pow(s, 140.0) * 0.16;
  col += uSunColor * spec;

  // 次表面散射：夕阳穿透浪尖
  float sss = pow(max(dot(V, uSunDir), 0.0), 3.5)
            * smoothstep(0.40, 0.92, vCrest) * 0.7;
  col += uSss * sss * (0.4 + fres * 0.8);

  // 浪花泡沫：只出现在浪尖边缘
  float crestF = smoothstep(0.62, 0.95, vCrest);
  float fb = fbm(p * 2.4 + vec2(t * 0.7, t * 0.45));
  float foam = crestF * smoothstep(0.45, 0.78, fb);
  col = mix(col, vec3(0.93, 0.96, 0.97), clamp(foam, 0.0, 1.0) * 0.75);

  // 大气透视：远处融入天际线颜色
  float dist = length(cameraPosition - vWorldPos);
  float fog = 1.0 - exp(-0.0016 * dist);
  col = mix(col, uHorizon, fog);

  gl_FragColor = vec4(col, 1.0);
}
`

// ---------- 场景 ----------
const app = document.querySelector('#app')
app.innerHTML = ''
const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' })
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
renderer.setSize(window.innerWidth, window.innerHeight)
renderer.toneMapping = THREE.ACESFilmicToneMapping
renderer.toneMappingExposure = 1.05
app.appendChild(renderer.domElement)

const scene = new THREE.Scene()
const camera = new THREE.PerspectiveCamera(55, window.innerWidth / window.innerHeight, 0.1, 4000)
camera.position.set(0, 8, 62)

// 天空穹顶
const skyGeo = new THREE.SphereGeometry(1800, 48, 32)
skyMat = new THREE.ShaderMaterial({
  vertexShader: skyVert,
  fragmentShader: skyFrag,
  side: THREE.BackSide,
  depthWrite: false,
  uniforms: {
    uSunDir:   { value: new THREE.Vector3(0, 0.1, -1) },
    uSunColor: { value: new THREE.Color(1, 0.6, 0.3) },
    uZenith:   { value: new THREE.Color(0.2, 0.35, 0.6) },
    uHorizon:  { value: new THREE.Color(1, 0.6, 0.4) },
    uCloud:    { value: state.cloud },
    uTime:     { value: 0 },
  },
})
scene.add(new THREE.Mesh(skyGeo, skyMat))

// 海面
const waterGeo = new THREE.PlaneGeometry(4000, 4000, 512, 512)
waterGeo.rotateX(-Math.PI / 2)
waterMat = new THREE.ShaderMaterial({
  vertexShader: waterVert,
  fragmentShader: waterFrag,
  uniforms: {
    uSunDir:   { value: new THREE.Vector3(0, 0.1, -1) },
    uSunColor: { value: new THREE.Color(1, 0.6, 0.3) },
    uZenith:   { value: new THREE.Color(0.2, 0.35, 0.6) },
    uHorizon:  { value: new THREE.Color(1, 0.6, 0.4) },
    uCloud:    { value: state.cloud },
    uTime:     { value: 0 },
    uAmpScale: { value: state.amp },
    uRipple:   { value: state.ripple },
    uDeep:     { value: new THREE.Color(0.008, 0.07, 0.105) },
    uShallow:  { value: new THREE.Color(0.05, 0.27, 0.30) },
    uSss:      { value: new THREE.Color(0.1, 0.6, 0.48) },
  },
})
scene.add(new THREE.Mesh(waterGeo, waterMat))

// 后期：泛光（太阳辉光 / 浪花高光）
const composer = new EffectComposer(renderer)
composer.setPixelRatio(renderer.getPixelRatio())
composer.addPass(new RenderPass(scene, camera))
const bloomPass = new UnrealBloomPass(
  new THREE.Vector2(window.innerWidth, window.innerHeight),
  state.bloom, 0.45, 0.95,
)
composer.addPass(bloomPass)
composer.addPass(new OutputPass())

applyPalette()
window.__ocean = { skyMat, waterMat, camera, renderer, composer, state, applyPalette }

// ---------- 交互 ----------
const controls = new OrbitControls(camera, renderer.domElement)
controls.target.set(0, 2.5, -10)
controls.enableDamping = true
controls.dampingFactor = 0.06
controls.minDistance = 4
controls.maxDistance = 500
controls.maxPolarAngle = Math.PI * 0.495
controls.update()

let basePos = camera.position.clone()
let interacting = false
controls.addEventListener('start', () => { interacting = true; basePos.copy(camera.position) })
controls.addEventListener('end',   () => { interacting = false; basePos.copy(camera.position) })

// ---------- 参数面板 ----------
const gui = new GUI({ title: '参数' })
gui.add(state, 'tod', 0, 1, 0.01).name('时间 (黄昏→正午)').onChange(applyPalette)
gui.add(state, 'amp', 0.2, 2, 0.01).name('浪高')
    .onChange(v => { waterMat.uniforms.uAmpScale.value = v })
gui.add(state, 'ripple', 0, 2, 0.01).name('涟漪').onChange(v => { waterMat.uniforms.uRipple.value = v })
gui.add(state, 'cloud', 0, 1, 0.01).name('云量').onChange(applyPalette)
gui.add(state, 'bloom', 0, 1.5, 0.01).name('泛光').onChange(v => { bloomPass.strength = v })
gui.add(state, 'drift').name('镜头漂移')
gui.add({ reset: () => {
  camera.position.set(0, 8, 62)
  controls.target.set(0, 2.5, -10)
  basePos.copy(camera.position)
  controls.update()
}}, 'reset').name('重置视角')

// ---------- 字幕 ----------
const cap = document.createElement('div')
cap.className = 'caption'
cap.innerHTML = '<b>海 · Ocean</b><span>Three.js 实时渲染 — 拖拽旋转 · 滚轮缩放</span>'
app.appendChild(cap)

// ---------- 主循环 ----------
const timer = new THREE.Timer()
timer.connect(document)
function tick(timestamp){
  requestAnimationFrame(tick)
  timer.update(timestamp)
  const t = timer.getElapsed()
  skyMat.uniforms.uTime.value = t
  waterMat.uniforms.uTime.value = t
  waterMat.uniforms.uAmpScale.value = state.amp
  waterMat.uniforms.uRipple.value = state.ripple

  if (state.drift && !interacting){
    camera.position.x = basePos.x + Math.sin(t * 0.10) * 2.6
    camera.position.y = basePos.y + Math.sin(t * 0.063 + 1.7) * 1.0
  }
  controls.update()
  composer.render()
}
tick()

window.addEventListener('resize', () => {
  const w = window.innerWidth, h = window.innerHeight
  camera.aspect = w / h
  camera.updateProjectionMatrix()
  renderer.setSize(w, h)
  composer.setSize(w, h)
})
