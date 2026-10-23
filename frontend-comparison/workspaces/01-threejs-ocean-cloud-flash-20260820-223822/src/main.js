import './style.css'
import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js'
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js'
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js'
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js'
import { Pass, FullScreenQuad } from 'three/addons/postprocessing/Pass.js'
import { GUI } from 'lil-gui'

/* ================================================================
 * 共享 GLSL —— 程序化噪声 / 天空（海洋反射与天空穹顶共用同一函数，
 * 保证海天交界处颜色完全连续）
 * ================================================================ */

const NOISE_GLSL = /* glsl */ `
float hash12(vec2 p) {
  vec3 p3 = fract(vec3(p.xyx) * 0.1031);
  p3 += dot(p3, p3.yzx + 33.33);
  return fract((p3.x + p3.y) * p3.z);
}

float vnoise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  float a = hash12(i);
  float b = hash12(i + vec2(1.0, 0.0));
  float c = hash12(i + vec2(0.0, 1.0));
  float d = hash12(i + vec2(1.0, 1.0));
  return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

float fbm(vec2 p) {
  float v = 0.0;
  float amp = 0.5;
  mat2 m = mat2(0.8, -0.6, 0.6, 0.8);
  for (int i = 0; i < 3; i++) {
    v += amp * vnoise(p);
    p = m * p * 2.03;
    amp *= 0.5;
  }
  return v;
}

// 2 层噪声，用于水纹细节等高频处，省性能
float fbm2(vec2 p) {
  return 0.55 * vnoise(p) + 0.45 * vnoise(p * 2.03 + 17.13);
}
`;

const SKY_FN_GLSL = /* glsl */ `
vec3 getSkyColor(
  vec3 dir, vec3 sunDir, vec3 sunColor, float sunIntensity,
  float time, float cloudCover, float cloudScale, float windSpeed,
  vec3 horizonColor, vec3 zenithColor, vec3 cloudDark, vec3 cloudBright
) {
  float sunDot = max(dot(dir, sunDir), 0.0);
  // 注意：pow() 的底数必须非负（GLSL 未定义行为），地平线以下统一取 0 → 纯地平线色
  float y = clamp(dir.y, 0.0, 1.0);

  // —— 大气基础渐变：天顶蓝 → 地平线雾白 ——
  vec3 sky = mix(horizonColor, zenithColor, pow(y, 0.5));

  // —— 太阳方位的地平线暖雾 ——
  float horizonAmt = pow(1.0 - y, 2.5) * 0.55;
  sky += sunColor * horizonAmt * sunIntensity * 0.26;

  // —— 太阳光晕：宽暖晕 + 紧致亮核 ——
  sky += sunColor * (pow(sunDot, 24.0) * 0.20 + pow(sunDot, 350.0) * 0.50) * sunIntensity;

  // —— 日轮 ——
  if (sunDir.y > -0.04) {
    float disc = smoothstep(0.999955, 0.999970, sunDot);
    sky += sunColor * disc * 3.2 * sunIntensity;
  }

  // —— 云层（立体投影，让云贴近地平线被压缩，更有纵深）——
  float denom = max(dir.y + 0.30, 0.28);
  vec2 uv = dir.xz / denom;
  uv *= cloudScale;
  uv += vec2(time * windSpeed * 0.30, time * windSpeed * 0.10);

  // 域扭曲，让云形状更自然
  vec2 warp = vec2(fbm(uv * 0.5 + vec2(3.7, 8.1)), fbm(uv * 0.5 + vec2(9.3, 1.2)));
  vec2 cuv = uv + (warp - 0.5) * 0.5;

  float dens = fbm(cuv * 1.6);
  float cov = 0.40 + cloudCover * 0.32;
  dens = smoothstep(cov, cov + 0.5, dens);
  dens *= 0.30 + 0.70 * cloudCover;

  // 云被太阳照亮的一侧亮、背光一侧暗
  float cloudLight = pow(max(dot(normalize(dir + vec3(0.0, 0.14, 0.0)), sunDir), 0.0), 1.8);
  vec3 cloudCol = mix(cloudDark, cloudBright, cloudLight);
  sky = mix(sky, cloudCol, clamp(dens * 1.45, 0.0, 1.0));

  // —— 高层卷云 ——
  float cir = fbm(dir.xz * 12.0 * (0.6 + cloudScale * 0.5) + vec2(time * windSpeed * 0.25, time * windSpeed * 0.06));
  float cirD = smoothstep(0.62, 0.90, cir) * 0.22;
  sky = mix(sky, mix(cloudDark, cloudBright, 0.55), cirD * (0.35 + 0.65 * cloudLight));

  return sky;
}
`;

/* ================================================================
 * 海洋着色器 —— Gerstner 波 + 有限差分法线 + 菲涅尔 + 太阳高光
 * + 各向异性波光路径 + 白浪泡沫 + 次表面散射 + 距离雾
 * ================================================================ */

// 天空与海洋共用的 uniform 声明（GLSL 里必须先声明才能用）
const SHARED_UNIFORM_DECL = /* glsl */ `
uniform vec3 uSunDir;
uniform vec3 uSunColor;
uniform float uSunIntensity;
uniform float uTime;
uniform float uCloudCover;
uniform float uCloudScale;
uniform float uWindSpeed;
uniform vec3 uHorizonColor;
uniform vec3 uZenithColor;
uniform vec3 uCloudDarkColor;
uniform vec3 uCloudBrightColor;
`;

const OCEAN_UNIFORM_DECL = /* glsl */ `
uniform vec3 uDeepColor;
uniform vec3 uShallowColor;
uniform vec3 uFoamColor;
uniform float uFoamAmount;
uniform float uDetail;
uniform float uSpecular;
uniform float uFogDensity;
`;

const WAVE_COUNT = 8

const oceanVertexShader = /* glsl */ `
varying vec3 vWorldPos;
varying vec3 vHorizonFogColor;

void main() {
  // 世界空间基准位置（网格经 rotateX(-PI/2) 旋转，local (x,y,0) → world (x,0,-y)）
  vec3 base = (modelMatrix * vec4(position, 1.0)).xyz;
  vec3 disp = waveDisplacement(base.xz, uTime);
  vec3 wp = base + disp;
  vWorldPos = wp;

  // 地平线雾色：逐顶点计算后插值，避免每像素再算一遍天空（性能优化）
  vec3 viewDir = normalize(cameraPosition - wp);
  vec3 hz = vec3(viewDir.x, 0.0, viewDir.z);
  if (length(hz) < 0.001) hz = vec3(0.0, 0.0, 1.0);
  vHorizonFogColor = getSkyColor(normalize(hz), uSunDir, uSunColor, uSunIntensity, uTime,
    uCloudCover, uCloudScale, uWindSpeed,
    uHorizonColor, uZenithColor, uCloudDarkColor, uCloudBrightColor);

  gl_Position = projectionMatrix * viewMatrix * vec4(wp, 1.0);
}
`;

const oceanFragmentShader = /* glsl */ `
varying vec3 vWorldPos;
varying vec3 vHorizonFogColor;

void main() {
  vec2 p = vWorldPos.xz;
  float t = uTime;

  // —— 大波法线与波高（解析导数，单循环）——
  float h;
  vec3 N = normalize(waveNormalAndHeight(p, t, h));

  // —— 小尺度涟漪法线（风生碎波感）——
  float de = 1.0;
  vec2 off = vec2(t * 0.35, -t * 0.22);
  float hL = fbm2(p - vec2(de, 0.0) + off);
  float hR = fbm2(p + vec2(de, 0.0) + off);
  float hD = fbm2(p - vec2(0.0, de) + off);
  float hU = fbm2(p + vec2(0.0, de) + off);
  vec3 dN = normalize(vec3(hL - hR, 2.0 * de, hD - hU));
  N = normalize(N + dN * uDetail);

  vec3 V = normalize(cameraPosition - vWorldPos);
  float ndv = max(dot(N, V), 0.0);

  // —— 菲涅尔（海水折射率 ~1.34，R0≈0.02）——
  float fresnel = 0.02 + 0.98 * pow(1.0 - ndv, 5.0);

  // —— 反射的天空（与天空穹顶同一函数，海天连续）——
  vec3 R = reflect(-V, N);
  vec3 skyRefl = getSkyColor(R, uSunDir, uSunColor, uSunIntensity, t,
    uCloudCover, uCloudScale, uWindSpeed,
    uHorizonColor, uZenithColor, uCloudDarkColor, uCloudBrightColor);

  // —— 水体本色：近处透亮青绿 → 远处/掠射角深邃蓝黑 ——
  float viewDist = length(cameraPosition - vWorldPos);
  float depthMix = clamp(fresnel * 1.8 + viewDist * 0.0032, 0.0, 1.0);
  vec3 waterBody = mix(uShallowColor, uDeepColor, depthMix);

  // —— 太阳直射水体（迎光面泛亮）——
  vec3 L = uSunDir;
  float ndl = max(dot(N, L), 0.0);
  waterBody += uSunColor * pow(ndl, 3.0) * 0.075 * uSunIntensity;

  // —— 次表面散射：光穿透波峰，透出暖色 ——
  float sss = pow(ndl, 2.0) * (1.0 - fresnel);
  vec3 sssCol = uSunColor * sss * 0.12 * uSunIntensity;

  vec3 color = mix(waterBody, skyRefl, fresnel) + sssCol;

  // —— 太阳镜面高光（Blinn-Phong 高幂）——
  vec3 H = normalize(V + L);
  float spec = pow(max(dot(N, H), 0.0), 320.0) * uSpecular;
  color += uSunColor * spec * uSunIntensity * 1.8;

  // —— 各向异性太阳波光路径（拉平法线后反射到太阳，拉出横向光带）——
  vec3 Nflat = normalize(vec3(N.x, N.y * 0.12, N.z));
  vec3 Rflat = reflect(-V, Nflat);
  float streak = pow(max(dot(Rflat, L), 0.0), 1100.0);
  color += uSunColor * streak * uSunIntensity * 0.4;

  // —— 波光粼粼：太阳路径上的高频闪点 ——
  float sparkle = pow(vnoise(p * 4.0 + vec2(t * 0.20, -t * 0.08)), 28.0);
  color += uSunColor * sparkle * streak * uSunIntensity * 2.0;

  // —— 白浪泡沫：只在高耸波峰（高度 > ~1.6σ）与陡峭波面出现 + 噪声破碎 ——
  float crest = smoothstep(1.6 * uWaveScale, 3.0 * uWaveScale, h);
  float foamN = fbm2(p * 2.4 + vec2(t * 0.6, -t * 0.4));
  float face = smoothstep(0.72, 0.90, 1.0 - N.y);
  float foam = clamp(crest * smoothstep(0.42, 0.75, foamN) + face * 0.35, 0.0, 1.0) * uFoamAmount;
  color = mix(color, uFoamColor, foam);

  // —— 距离雾：向视方向地平线天空色过渡（颜色来自顶点插值）——
  float fogF = 1.0 - exp(-viewDist * uFogDensity);
  color = mix(color, vHorizonFogColor, fogF);

  gl_FragColor = vec4(color, 1.0);
}
`;

/* ================================================================
 * 场景初始化
 * ================================================================ */

const app = document.getElementById('app')

const renderer = new THREE.WebGLRenderer({
  antialias: true,
  powerPreference: 'high-performance',
})
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
renderer.setSize(window.innerWidth, window.innerHeight)
renderer.toneMapping = THREE.ACESFilmicToneMapping
renderer.toneMappingExposure = 1.05
renderer.domElement.style.width = '100%'
renderer.domElement.style.height = '100%'
app.appendChild(renderer.domElement)

const scene = new THREE.Scene()

const camera = new THREE.PerspectiveCamera(50, window.innerWidth / window.innerHeight, 0.1, 8000)
camera.position.set(0, 30, 125)

/* ---------- 参数 ---------- */

const params = {
  // 时间
  timeScale: 1.0,
  paused: false,
  // 太阳（默认黄金时刻构图：低角度暖阳 + 海面波光路径）
  sunElevation: 13,
  sunAzimuth: 192,
  sunIntensity: 1.0,
  // 云
  cloudCover: 0.55,
  cloudScale: 1.0,
  windSpeed: 1.0,
  // 波浪
  waveScale: 1.0,
  chop: 0.85,
  foam: 1.0,
  // 水体
  deepColor: '#01253b',
  shallowColor: '#0b7d80',
  foamColor: '#e9f4f8',
  specular: 1.0,
  detail: 0.55,
  // 后期
  bloomStrength: 1.15,
  bloomRadius: 0.6,
  bloomThreshold: 0.78,
  exposure: 0.78,
  saturation: 1.12,
  vignette: 0.30,
  // 相机
  autoRotate: true,
}

/* ---------- 共享 uniforms（天空与海洋保持一致） ---------- */

const sharedUniforms = {
  uTime: { value: 0 },
  uSunDir: { value: new THREE.Vector3(0.3, 0.45, -0.85).normalize() },
  uSunColor: { value: new THREE.Color('#fff1d0') },
  uSunIntensity: { value: 1.2 },
  uCloudCover: { value: params.cloudCover },
  uCloudScale: { value: params.cloudScale },
  uWindSpeed: { value: params.windSpeed },
  uHorizonColor: { value: new THREE.Color('#c3dcee') },
  uZenithColor: { value: new THREE.Color('#0f3f9c') },
  uCloudDarkColor: { value: new THREE.Color('#7088a2') },
  uCloudBrightColor: { value: new THREE.Color('#ffffff') },
}

/* ---------- 天空穹顶 ---------- */

const skyMaterial = new THREE.ShaderMaterial({
  uniforms: { ...sharedUniforms },
  vertexShader: /* glsl */ `
    varying vec3 vDir;
    void main() {
      vDir = position;
      gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
    }
  `,
  fragmentShader: /* glsl */ `
    ${SHARED_UNIFORM_DECL}
    ${NOISE_GLSL}
    ${SKY_FN_GLSL}
    varying vec3 vDir;
    void main() {
      vec3 dir = normalize(vDir);
      vec3 col = getSkyColor(dir, uSunDir, uSunColor, uSunIntensity, uTime,
        uCloudCover, uCloudScale, uWindSpeed,
        uHorizonColor, uZenithColor, uCloudDarkColor, uCloudBrightColor);
      gl_FragColor = vec4(col, 1.0);
    }
  `,
  side: THREE.BackSide,
  depthWrite: false,
})

const sky = new THREE.Mesh(new THREE.SphereGeometry(1, 64, 32), skyMaterial)
sky.scale.setScalar(3400)
sky.renderOrder = -1
scene.add(sky)

/* ---------- 海洋平面 ---------- */

// Gerstner 波参数：8 组方向/波长/振幅/角速度/陡度（自行平衡，避免自相交）
const waveDirs = [
  [0.78, 0.62], [0.95, -0.31], [-0.35, 0.94], [-0.87, -0.49],
  [0.42, 0.91], [-0.72, 0.69], [0.13, -0.99], [-0.99, 0.12],
].map(([x, z]) => {
  const l = Math.hypot(x, z)
  return new THREE.Vector2(x / l, z / l)
})
const waveLambdas = [70, 45, 28, 18, 11, 6.5, 3.6, 1.8]
const waveAmps = [1.4, 0.9, 0.6, 0.45, 0.3, 0.18, 0.1, 0.045]
const waveOmegas = [0.9, 1.15, 1.5, 1.9, 2.4, 3.0, 3.8, 4.8]
const waveSteeps = [0.55, 0.6, 0.65, 0.7, 0.72, 0.7, 0.6, 0.5]

const oceanUniforms = {
  ...sharedUniforms,
  uWaveDir: { value: waveDirs },
  uWaveK: { value: waveLambdas.map((l) => (2 * Math.PI) / l) },
  uWaveAmp: { value: [...waveAmps] },
  uWaveSpeed: { value: [...waveOmegas] },
  uWaveSteep: { value: [...waveSteeps] },
  uWaveScale: { value: params.waveScale },
  uChop: { value: params.chop },
  uDeepColor: { value: new THREE.Color(params.deepColor) },
  uShallowColor: { value: new THREE.Color(params.shallowColor) },
  uFoamColor: { value: new THREE.Color(params.foamColor) },
  uFoamAmount: { value: params.foam },
  uDetail: { value: params.detail },
  uSpecular: { value: params.specular },
  uFogDensity: { value: 0.0016 },
}

const waveUniformChunk = /* glsl */ `
const int WAVE_COUNT = ${WAVE_COUNT};
uniform vec2 uWaveDir[${WAVE_COUNT}];
uniform float uWaveK[${WAVE_COUNT}];
uniform float uWaveAmp[${WAVE_COUNT}];
uniform float uWaveSpeed[${WAVE_COUNT}];
uniform float uWaveSteep[${WAVE_COUNT}];
uniform float uWaveScale;
uniform float uChop;

vec3 waveDisplacement(vec2 p, float t) {
  vec3 sum = vec3(0.0);
  for (int i = 0; i < WAVE_COUNT; i++) {
    vec2 d = uWaveDir[i];
    float k = uWaveK[i] / uWaveScale;
    float a = uWaveAmp[i] * uWaveScale;
    float f = k * dot(d, p) + t * uWaveSpeed[i];
    float s = sin(f);
    float c = cos(f);
    float st = uWaveSteep[i] * uChop;
    sum += vec3(-d.x * a * st * c, a * s, -d.y * a * st * c);
  }
  return sum;
}

// 解析法线 + 波高（单次循环，替代有限差分 —— 性能优化）
vec3 waveNormalAndHeight(vec2 p, float t, out float h) {
  vec2 dh = vec2(0.0);
  h = 0.0;
  for (int i = 0; i < WAVE_COUNT; i++) {
    vec2 d = uWaveDir[i];
    float k = uWaveK[i] / uWaveScale;
    float a = uWaveAmp[i] * uWaveScale;
    float f = k * dot(d, p) + t * uWaveSpeed[i];
    float c = cos(f);
    h += a * sin(f);
    dh += d * (a * k * c);
  }
  return vec3(-dh.x, 1.0, -dh.y);
}
`

const oceanMaterial = new THREE.ShaderMaterial({
  uniforms: oceanUniforms,
  vertexShader: `${SHARED_UNIFORM_DECL}${NOISE_GLSL}${SKY_FN_GLSL}${waveUniformChunk}${oceanVertexShader}`,
  fragmentShader: `${SHARED_UNIFORM_DECL}${OCEAN_UNIFORM_DECL}${NOISE_GLSL}${SKY_FN_GLSL}${waveUniformChunk}${oceanFragmentShader}`,
})

const ocean = new THREE.Mesh(
  new THREE.PlaneGeometry(2048, 2048, 224, 224),
  oceanMaterial
)
ocean.rotation.x = -Math.PI / 2
scene.add(ocean)

/* ---------- 控制器 ---------- */

const controls = new OrbitControls(camera, renderer.domElement)
controls.target.set(0, 0, -35)
controls.enableDamping = true
controls.dampingFactor = 0.06
controls.autoRotate = params.autoRotate
controls.autoRotateSpeed = 0.5
controls.minDistance = 18
controls.maxDistance = 700
controls.maxPolarAngle = Math.PI * 0.53
controls.update()

/* ---------- 后期：自定义泛光 + 暗角/颗粒 + 色调映射 ----------
 * 说明：不依赖 UnrealBloomPass（其 HalfFloat mip 链在软件渲染/部分 GPU 上
 * 会导致整条 post 管线失效），改用自研四遍式泛光：
 * 阈值提亮(1/2) → 水平模糊(1/4) → 垂直模糊(1/4) → 与原图合成。
 */

const composer = new EffectComposer(renderer)
composer.addPass(new RenderPass(scene, camera))

// 自定义全屏 pass：可指定独立渲染目标
class ScreenPass extends Pass {
  constructor(material, target = null, needsSwap = true) {
    super()
    this.material = material
    this.target = target
    this.needsSwap = needsSwap
    this.fsQuad = new FullScreenQuad(material)
  }
  render(renderer, writeBuffer, readBuffer) {
    if (this.material.uniforms.tDiffuse) {
      this.material.uniforms.tDiffuse.value = readBuffer.texture
    }
    // 最后一个 pass 画到屏幕，否则画到自己的 target 或 writeBuffer
    if (this.renderToScreen) renderer.setRenderTarget(null)
    else if (this.target) renderer.setRenderTarget(this.target)
    else renderer.setRenderTarget(writeBuffer)
    this.fsQuad.render(renderer)
  }
}

const bloomVs = /* glsl */ `
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`

// 1) 阈值提亮（软膝），输出到 1/2 分辨率
const brightMaterial = new THREE.ShaderMaterial({
  uniforms: {
    tDiffuse: { value: null },
    uThreshold: { value: params.bloomThreshold },
    uStrength: { value: params.bloomStrength },
  },
  vertexShader: bloomVs,
  fragmentShader: /* glsl */ `
    uniform sampler2D tDiffuse;
    uniform float uThreshold;
    uniform float uStrength;
    varying vec2 vUv;
    void main() {
      vec3 c = texture2D(tDiffuse, vUv).rgb;
      float lum = dot(c, vec3(0.299, 0.587, 0.114));
      // 软膝：阈值以下平滑衰减，避免硬切
      float knee = uThreshold * 0.6;
      float soft = clamp((lum - knee) / max(uThreshold * 0.4, 1e-4), 0.0, 1.0);
      soft = soft * soft * (3.0 - 2.0 * soft);
      float boost = (max(lum - uThreshold, 0.0) + soft * uThreshold * 0.2) / max(lum, 1e-4);
      gl_FragColor = vec4(c * boost * uStrength, 1.0);
    }
  `,
})

const brightTarget = new THREE.WebGLRenderTarget(
  Math.floor(window.innerWidth / 2), Math.floor(window.innerHeight / 2),
  { type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter }
)
const brightPass = new ScreenPass(brightMaterial, brightTarget, false)
composer.addPass(brightPass)

// 2) 可分离高斯模糊（7 tap），1/4 分辨率，H+V 两遍
const blurMaterial = new THREE.ShaderMaterial({
  uniforms: {
    tDiffuse: { value: null },
    uTexelSize: { value: new THREE.Vector2(0, 0) },
    uDirection: { value: new THREE.Vector2(1, 0) },
    uRadius: { value: 1 },
  },
  vertexShader: bloomVs,
  fragmentShader: /* glsl */ `
    uniform sampler2D tDiffuse;
    uniform vec2 uTexelSize;
    uniform vec2 uDirection;
    uniform float uRadius;
    varying vec2 vUv;
    void main() {
      vec2 step = uDirection * uTexelSize * uRadius;
      vec4 sum = texture2D(tDiffuse, vUv) * 0.324;
      sum += texture2D(tDiffuse, vUv + step) * 0.232;
      sum += texture2D(tDiffuse, vUv - step) * 0.232;
      sum += texture2D(tDiffuse, vUv + step * 2.0) * 0.0855;
      sum += texture2D(tDiffuse, vUv - step * 2.0) * 0.0855;
      sum += texture2D(tDiffuse, vUv + step * 3.0) * 0.0205;
      sum += texture2D(tDiffuse, vUv - step * 3.0) * 0.0205;
      gl_FragColor = sum;
    }
  `,
})
const blurMatH = blurMaterial.clone()
const blurMatV = blurMaterial.clone()
blurMatH.uniforms.uDirection.value.set(1, 0)
blurMatV.uniforms.uDirection.value.set(0, 1)

const blurTargetA = new THREE.WebGLRenderTarget(
  Math.floor(window.innerWidth / 4), Math.floor(window.innerHeight / 4),
  { type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter }
)
const blurTargetB = blurTargetA.clone()

const blurPassH = new ScreenPass(blurMatH, blurTargetA, false)
const blurPassV = new ScreenPass(blurMatV, blurTargetB, false)
composer.addPass(blurPassH)
composer.addPass(blurPassV)

// 3) 合成：原图 + 泛光
const compositeMaterial = new THREE.ShaderMaterial({
  uniforms: {
    tDiffuse: { value: null },
    tBloom: { value: blurTargetB.texture },
    uStrength: { value: 1 },
  },
  vertexShader: bloomVs,
  fragmentShader: /* glsl */ `
    uniform sampler2D tDiffuse;
    uniform sampler2D tBloom;
    uniform float uStrength;
    varying vec2 vUv;
    void main() {
      vec3 c = texture2D(tDiffuse, vUv).rgb;
      vec3 b = texture2D(tBloom, vUv).rgb;
      gl_FragColor = vec4(c + b * uStrength, 1.0);
    }
  `,
})
const compositeScreenPass = new ScreenPass(compositeMaterial, null, true)
composer.addPass(compositeScreenPass)

const vignettePass = new ShaderPass({
  uniforms: {
    tDiffuse: { value: null },
    uTime: { value: 0 },
    uResolution: { value: new THREE.Vector2(window.innerWidth, window.innerHeight) },
    uStrength: { value: params.vignette },
    uSaturation: { value: params.saturation },
  },
  vertexShader: /* glsl */ `
    varying vec2 vUv;
    void main() {
      vUv = uv;
      gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
    }
  `,
  fragmentShader: /* glsl */ `
    uniform sampler2D tDiffuse;
    uniform float uTime;
    uniform vec2 uResolution;
    uniform float uStrength;
    uniform float uSaturation;
    varying vec2 vUv;
    void main() {
      vec4 c = texture2D(tDiffuse, vUv);
      // 饱和度（补偿 ACES 的提灰）
      float lum = dot(c.rgb, vec3(0.299, 0.587, 0.114));
      c.rgb = mix(vec3(lum), c.rgb, uSaturation);
      // 暗角
      vec2 p = vUv - 0.5;
      float vig = 1.0 - uStrength * dot(p, p) * 4.0;
      c.rgb *= clamp(vig, 0.0, 1.0);
      // 细颗粒
      float g = fract(sin(dot(vUv * uResolution + fract(uTime) * 73.0, vec2(12.9898, 78.233))) * 43758.5453);
      c.rgb += (g - 0.5) * 0.016;
      gl_FragColor = c;
    }
  `,
})
composer.addPass(vignettePass)
composer.addPass(new OutputPass())

/* ---------- 参数应用与 GUI ---------- */

const applyParams = () => {
  sharedUniforms.uCloudCover.value = params.cloudCover
  sharedUniforms.uCloudScale.value = params.cloudScale
  sharedUniforms.uWindSpeed.value = params.windSpeed
  oceanUniforms.uWaveScale.value = params.waveScale
  oceanUniforms.uChop.value = params.chop
  oceanUniforms.uFoamAmount.value = params.foam
  oceanUniforms.uDeepColor.value.set(params.deepColor)
  oceanUniforms.uShallowColor.value.set(params.shallowColor)
  oceanUniforms.uFoamColor.value.set(params.foamColor)
  oceanUniforms.uDetail.value = params.detail
  oceanUniforms.uSpecular.value = params.specular

  brightMaterial.uniforms.uStrength.value = params.bloomStrength
  brightMaterial.uniforms.uThreshold.value = params.bloomThreshold
  blurMatH.uniforms.uRadius.value = params.bloomRadius
  blurMatV.uniforms.uRadius.value = params.bloomRadius
  renderer.toneMappingExposure = params.exposure
  vignettePass.uniforms.uStrength.value = params.vignette
  vignettePass.uniforms.uSaturation.value = params.saturation
  controls.autoRotate = params.autoRotate

  updateSun()
}

const updateSun = () => {
  const e = THREE.MathUtils.degToRad(params.sunElevation)
  const a = THREE.MathUtils.degToRad(params.sunAzimuth)
  const ce = Math.cos(e)
  sharedUniforms.uSunDir.value.set(ce * Math.sin(a), Math.sin(e), ce * Math.cos(a))

  // 太阳颜色：地平线暖橙 → 高悬冷白
  const t = THREE.MathUtils.smoothstep(params.sunElevation, -3, 50)
  sharedUniforms.uSunColor.value
    .set('#ff8c3b')
    .lerp(new THREE.Color('#fff3d8'), t)
  // 低角度时大气衰减更明显，强度略降；正午最强但不过曝
  sharedUniforms.uSunIntensity.value = params.sunIntensity * (0.9 + 0.45 * t)
}

const gui = new GUI({ title: '🌊 海洋参数' })

const timeFolder = gui.addFolder('时间')
timeFolder.add(params, 'timeScale', 0, 3, 0.01).name('时间流速')
timeFolder.add(params, 'paused').name('暂停')

const sunFolder = gui.addFolder('太阳')
sunFolder.add(params, 'sunElevation', -8, 65, 0.5).name('高度角')
sunFolder.add(params, 'sunAzimuth', 0, 360, 1).name('方位角')
sunFolder.add(params, 'sunIntensity', 0.2, 3, 0.05).name('强度')

const cloudFolder = gui.addFolder('云层')
cloudFolder.add(params, 'cloudCover', 0, 1, 0.01).name('云量')
cloudFolder.add(params, 'cloudScale', 0.2, 3, 0.05).name('云体尺度')
cloudFolder.add(params, 'windSpeed', 0, 2, 0.05).name('风速')

const waveFolder = gui.addFolder('波浪')
waveFolder.add(params, 'waveScale', 0.3, 2.5, 0.05).name('浪高')
waveFolder.add(params, 'chop', 0, 1.2, 0.01).name('浪尖陡度')
waveFolder.add(params, 'foam', 0, 2, 0.05).name('白浪泡沫')

const waterFolder = gui.addFolder('水体')
waterFolder.addColor(params, 'deepColor').name('深海色')
waterFolder.addColor(params, 'shallowColor').name('浅海色')
waterFolder.addColor(params, 'foamColor').name('泡沫色')
waterFolder.add(params, 'specular', 0, 3, 0.05).name('高光强度')
waterFolder.add(params, 'detail', 0, 2, 0.05).name('涟漪细节')

const postFolder = gui.addFolder('后期')
postFolder.add(params, 'bloomStrength', 0, 3, 0.05).name('泛光强度')
postFolder.add(params, 'bloomRadius', 0, 2, 0.05).name('泛光半径')
postFolder.add(params, 'bloomThreshold', 0, 1.5, 0.01).name('泛光阈值')
postFolder.add(params, 'exposure', 0.4, 2.5, 0.05).name('曝光')
postFolder.add(params, 'saturation', 0.5, 1.6, 0.01).name('饱和度')
postFolder.add(params, 'vignette', 0, 1, 0.01).name('暗角')

const camFolder = gui.addFolder('相机')
camFolder.add(params, 'autoRotate').name('自动环视')

gui.onChange(applyParams)
gui.onFinishChange(applyParams)
applyParams()

// 仅开发模式暴露调试入口，便于自动化测试（生产构建会剔除）
if (import.meta.env.DEV) {
  window.__oceanParams = params
  window.__oceanGui = gui
  window.__oceanApply = applyParams
  window.__oceanMesh = ocean
  window.__oceanMaterial = oceanMaterial
  window.__oceanRenderer = renderer
  window.__oceanScene = scene
  window.__oceanCamera = camera
  window.__oceanComposer = composer
  window.__THREE = THREE
  window.__oceanInfo = () => ({ ...renderer.info.render })
  window.__oceanPauseLoop = () => renderer.setAnimationLoop(null)
  window.__oceanRenderComposer = () => { composer.render() }
}

/* ---------- 信息浮层 ---------- */

const overlay = document.createElement('div')
overlay.id = 'ui-overlay'
overlay.innerHTML = `
  <div class="caption">
    <b>海洋风景画</b> · three.js 程序化生成<br>
    拖拽旋转视角 · 滚轮缩放 · 右上角参数面板可调节
  </div>
  <div id="fps">FPS --</div>
`
app.appendChild(overlay)

const fpsEl = document.getElementById('fps')
let frames = 0
let fpsTime = 0

/* ---------- 动画循环 ---------- */

const timer = new THREE.Timer()
let elapsed = 0

renderer.setAnimationLoop(() => {
  timer.update()
  const dt = Math.min(timer.getDelta(), 0.05)
  if (!params.paused) elapsed += dt * params.timeScale

  sharedUniforms.uTime.value = elapsed
  vignettePass.uniforms.uTime.value = elapsed

  controls.update()
  composer.render()

  frames++
  fpsTime += dt
  if (fpsTime >= 0.5) {
    fpsEl.textContent = `FPS ${Math.round(frames / fpsTime)}`
    frames = 0
    fpsTime = 0
  }
})

/* ---------- 自适应 ---------- */

const resizeBloomTargets = () => {
  const bw = Math.max(2, Math.floor(window.innerWidth / 2))
  const bh = Math.max(2, Math.floor(window.innerHeight / 2))
  brightTarget.setSize(bw, bh)
  const qw = Math.max(2, Math.floor(window.innerWidth / 4))
  const qh = Math.max(2, Math.floor(window.innerHeight / 4))
  blurTargetA.setSize(qw, qh)
  blurTargetB.setSize(qw, qh)
  blurMatH.uniforms.uTexelSize.value.set(1 / qw, 1 / qh)
  blurMatV.uniforms.uTexelSize.value.set(1 / qw, 1 / qh)
}
resizeBloomTargets()

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight
  camera.updateProjectionMatrix()
  renderer.setSize(window.innerWidth, window.innerHeight)
  composer.setSize(window.innerWidth, window.innerHeight)
  resizeBloomTargets()
  vignettePass.uniforms.uResolution.value.set(window.innerWidth, window.innerHeight)
})
