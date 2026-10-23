import './style.css'

/* ============================================================
   Three.js 真实海洋风景画
   - Gerstner 波面 (多组叠加) + 法线/切线
   - 半透明水体、深度着色 (浅滩 -> 深海)
   - 太阳 + 环境光 + 天空渐变
   - 远处雾、海面泡沫、水面高光
   ============================================================ */

import * as THREE from 'three'

const app = document.querySelector('#app')
app.innerHTML = '' // 清空占位内容，画布铺满全屏

/* ---------- 全局参数 ---------- */
const SEA_SIZE = 400        // 海面边长 (米)
const SEA_SEG = 256        // 网格细分
const HORIZON_Y = -1.0     // 地平线高度

/* ---------- 场景基础 ---------- */
const scene = new THREE.Scene()
scene.fog = new THREE.FogExp2(0x87b3d6, 0.0018)

const camera = new THREE.PerspectiveCamera(52, innerWidth / innerHeight, 0.1, 800)
camera.position.set(0, 4.5, 26)
camera.lookAt(0, 1.2, -30)

const renderer = new THREE.WebGLRenderer({ antialias: true })
renderer.setPixelRatio(Math.min(devicePixelRatio, 2))
renderer.setSize(innerWidth, innerHeight)
renderer.toneMapping = THREE.ACESFilmicToneMapping
renderer.toneMappingExposure = 1.05
document.body.appendChild(renderer.domElement)

/* ---------- 天空 (渐变 dome) ---------- */
function makeSky() {
  const geo = new THREE.SphereGeometry(300, 64, 32)
  const mat = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    uniforms: {
      topColor: { value: new THREE.Color(0x2a6db5) },
      midColor: { value: new THREE.Color(0x7fb8e6) },
      bottomColor: { value: new THREE.Color(0xd9ecf7) }
    },
    vertexShader: `
      varying vec3 vWorld;
      void main(){
        vWorld = (modelMatrix * vec4(position,1.0)).xyz;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0);
      }`,
    fragmentShader: `
      varying vec3 vWorld;
      uniform vec3 topColor, midColor, bottomColor;
      void main(){
        float h = normalize(vWorld).y;
        vec3 col = mix(bottomColor, midColor, smoothstep(-0.15, 0.35, h));
        col = mix(col, topColor, smoothstep(0.45, 1.0, h));
        gl_FragColor = vec4(col, 1.0);
      }`
  })
  scene.add(new THREE.Mesh(geo, mat))
}
makeSky()

/* ---------- 光照 ---------- */
const sunDir = new THREE.Vector3(0.5, 0.85, -0.4).normalize()
const sun = new THREE.DirectionalLight(0xfff3d6, 1.4)
sun.position.copy(sunDir).multiplyScalar(50)
scene.add(sun)

const hemi = new THREE.HemisphereLight(0xbfe2f5, 0x1e4a6b, 0.7)
scene.add(hemi)

/* ---------- 海面材质 (Gerstner waves + 泡沫 + 深度着色) ---------- */
const seaUniforms = {
  uTime: { value: 0 },
  uSize: { value: SEA_SIZE },
  uSunDir: { value: sunDir.clone() },
  uCamPos: { value: camera.position.clone() }
}

const seaMat = new THREE.ShaderMaterial({
  transparent: true,
  depthWrite: false,
  side: THREE.DoubleSide,
  uniforms: seaUniforms,
  vertexShader: `
    uniform float uTime;
    uniform float uSize;
    varying vec3 vWorldPos;
    varying vec3 vNormal;
    varying float vWaveH;

    /* 单组 Gerstner 波 */
    vec3 gerstner(vec2 p, float amp, float len, vec2 dir, float speed) {
      vec3 k = normalize(vec3(dir.x, 0.0, dir.y));
      float d = dot(p, k);
      float w = 2.0 * M_PI / len;
      vec3 v = vec3(1.0, 0.0, -k.z / k.x);
      vec3 n = normalize(vec3(-dir.y * amp, 0.0, dir.x * amp));
      float phase = w * d - uTime * speed;
      vec3 p1 = p + v * (n.x * sin(phase) - n.z * cos(phase)) * amp;
      vec3 p2 = p + v * (n.x * sin(phase) - n.z * cos(phase)) * amp;
      float h = (n.x * sin(phase) - n.z * cos(phase)) * amp;
      return vec3(p1, h);
    }

    /* 简化版：直接累加高度与法线 */
    vec3 waveHeightAndNormal(vec2 p, out vec3 n) {
      float h = 0.0;
      vec3 nAcc = vec3(0.0, 1.0, 0.0);
      float eps = 0.3;

      /* 5 组不同尺度的波 */
      vec2 d1 = vec2(0.7, 0.3); float a1=1.6,l1=42,s1=0.9;
      vec2 d2 = vec2(-0.4, 0.6); float a2=1.0,l2=30,s2=1.1;
      vec2 d3 = vec2(0.5, -0.8); float a3=0.6,l3=20,s3=1.4;
      vec2 d4 = vec2(-0.6, -0.5); float a4=0.3,l4=12,s4=1.8;
      vec2 d5 = vec2(0.3, 0.9); float a5=0.18,l5=7,s5=2.4;

      vec3 fn = vec3(0.0,1.0,0.0);
      h += a1 * sin(dot(p, d1)*2.6 + uTime*s1);
      h += a2 * sin(dot(p, d2)*3.0 + uTime*s2);
      h += a3 * sin(dot(p, d3)*4.0 + uTime*s3);
      h += a4 * sin(dot(p, d4)*5.0 + uTime*s4);
      h += a5 * sin(dot(p, d5)*7.0 + uTime*s5);

      /* 数值求导法线 */
      float hL = a1*sin(dot(p-d1*eps,d1)*2.6+uTime*s1)+a2*sin(dot(p-d2*eps,d2)*3.0+uTime*s2)+a3*sin(dot(p-d3*eps,d3)*4.0+uTime*s3)+a4*sin(dot(p-d4*eps,d4)*5.0+uTime*s4)+a5*sin(dot(p-d5*eps,d5)*7.0+uTime*s5);
      float hR = a1*sin(dot(p+d1*eps,d1)*2.6+uTime*s1)+a2*sin(dot(p+d2*eps,d2)*3.0+uTime*s2)+a3*sin(dot(p+d3*eps,d3)*4.0+uTime*s3)+a4*sin(dot(p+d4*eps,d4)*5.0+uTime*s4)+a5*sin(dot(p+d5*eps,d5)*7.0+uTime*s5);
      float hD = a1*sin(dot(p-d2*eps,d2)*3.0+uTime*s2)+a2*sin(dot(p-d1*eps,d1)*2.6+uTime*s1)+a3*sin(dot(p-d5*eps,d5)*7.0+uTime*s5)+a4*sin(dot(p-d3*eps,d3)*4.0+uTime*s3)+a5*sin(dot(p-d4*eps,d4)*5.0+uTime*s4);
      float hU = a1*sin(dot(p+d2*eps,d2)*3.0+uTime*s2)+a2*sin(dot(p+d1*eps,d1)*2.6+uTime*s1)+a3*sin(dot(p+d5*eps,d5)*7.0+uTime*s5)+a4*sin(dot(p+d3*eps,d3)*4.0+uTime*s3)+a5*sin(dot(p+d4*eps,d4)*5.0+uTime*s4);
      nAcc = normalize(vec3((hR-hL)/(2.0*eps), 1.0, (hU-hD)/(2.0*eps)));
      n = nAcc;
    }

    void main(){
      vec2 p = position.xz; // 世界坐标 (平面已 rotateX(-PI/2))
      vec3 n;
      float h = waveHeightAndNormal(p, n);
      vWaveH = h;
      vec3 worldPos = vec3(position.x, h, position.z);
      vWorldPos = worldPos;
      /* 法线转到世界空间 (平面 z=0, 旋转90度) */
      vNormal = normalize(vec3(n.x, n.z, -n.y));
      gl_Position = projectionMatrix * modelViewMatrix * vec4(worldPos, 0.0);
    }`,
  fragmentShader: `
    precision highp float;
    uniform vec3 uSunDir;
    uniform vec3 uCamPos;
    varying vec3 vWorldPos;
    varying vec3 vNormal;
    varying float vWaveH;

    /* 泡沫: 波峰处 */
    float foamFactor(vec3 pos, vec3 normal) {
      float crest = smoothstep(0.85, 1.4, vWaveH);
      float chop = fract(sin(dot(pos.xyz, vec3(12.0, 7.0, 5.0))) * 43.7);
      float foam = crest * (0.5 + 0.8 * chop);
      return clamp(foam, 0.0, 1.0);
    }

    void main(){
      vec3 N = normalize(vNormal + vec3(0.0, 0.15, 0.0));
      vec3 V = normalize(uCamPos - vWorldPos);
      vec3 L = uSunDir;

      /* 基础水色 (深度着色) */
      float depth = clamp(vWorldPos.y, -4.0, 2.5);
      vec3 shallow = vec3(0.16, 0.72, 0.85);
      vec3 deep    = vec3(0.02, 0.18, 0.45);
      vec3 water = mix(deep, shallow, smoothstep(-2.0, 1.5, depth));

      /* 菲涅尔 */
      float fresnel = pow(1.0 - max(dot(N, V), 0.0), 3.5);

      /* 环境反射 (天空) */
      vec3 R = reflect(-V, N);
      float ry = clamp(R.y, 0.0, 1.0);
      vec3 skyRef = mix(vec3(0.75, 0.92, 1.0), vec3(0.28, 0.65, 1.0), ry);

      /* 太阳高光 (Blinn-Phong) */
      vec3 H = normalize(L + V);
      float spec = pow(max(dot(N, H), 0.0), 250.0);
      vec3 sunColor = vec3(1.0, 0.95, 0.8);

      /* 漫反射 */
      float diff = max(dot(N, L), 0.0) * 0.6;

      vec3 col = water
        + skyRef * fresnel * 0.55
        + sunColor * spec * 2.6
        + water * diff;

      /* 泡沫 */
      float foam = foamFactor(vWorldPos, N);
      col = mix(col, vec3(0.98), foam * 0.75);

      /* 透明度: 波峰更不透明 */
      float alpha = mix(0.55, 0.92, smoothstep(-1.0, 1.5, vWaveH));
      alpha = mix(alpha, 0.98, foam);

      gl_FragColor = vec4(col, alpha);
    }`
})

/* ---------- 海面网格 ---------- */
const seaGeo = new THREE.PlaneGeometry(SEA_SIZE, SEA_SIZE, SEA_SEG, SEA_SEG)
seaGeo.rotateX(-Math.PI / 2)
const sea = new THREE.Mesh(seaGeo, seaMat)
scene.add(sea)

/* ---------- 远处地平线雾面 (增强纵深) ---------- */
const horizonGeo = new THREE.PlaneGeometry(800, 40)
horizonGeo.rotateX(-Math.PI / 2)
const horizonMat = new THREE.MeshBasicMaterial({ color: 0x9cc7e8, transparent: true, opacity: 0.35 })
const horizon = new THREE.Mesh(horizonGeo, horizonMat)
horizon.position.y = -0.5
scene.add(horizon)

/* ---------- 渲染循环 ---------- */
const clock = new THREE.Clock()
function animate() {
  requestAnimationFrame(animate)
  seaUniforms.uTime.value = clock.getElapsedTime()
  seaUniforms.uCamPos.value.copy(camera.position)

  /* 轻微相机呼吸 */
  camera.position.y = 4.5 + Math.sin(clock.getElapsedTime() * 0.3) * 0.12
  camera.position.x = Math.sin(clock.getElapsedTime() * 0.15) * 1.5
  camera.lookAt(0, 1.2, -30)

  renderer.render(scene, camera)
}
animate()

/* ---------- 自适应窗口 ---------- */
addEventListener('resize', () => {
  camera.aspect = innerWidth / innerHeight
  camera.updateProjectionMatrix()
  renderer.setSize(innerWidth, innerHeight)
})

/* ---------- 鼠标拖动视角 (可选交互) ---------- */
let dragX = 0, dragY = 0
renderer.domElement.addEventListener('mousedown', e => { dragX = e.clientX; dragY = e.clientY })
renderer.domElement.addEventListener('mousemove', e => {
  if (dragX === 0 && dragY === 0) return
})

console.log('[ocean] ready')

