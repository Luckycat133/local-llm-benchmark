import './style.css'
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'

// ─── Scene Setup ──────────────────────────────────────────────────────────────
const scene = new THREE.Scene()
scene.fog = new THREE.FogExp2(0xaaccff, 0.00012)

const camera = new THREE.PerspectiveCamera(55, window.innerWidth / window.innerHeight, 0.1, 2000)
camera.position.set(40, 20, 50)
camera.lookAt(0, 0, 0)

const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false })
renderer.setSize(window.innerWidth, window.innerHeight)
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
renderer.toneMapping = THREE.ACESFilmicToneMapping
renderer.toneMappingExposure = 1.2
renderer.shadowMap.enabled = true
renderer.shadowMap.type = THREE.PCFSoftShadowMap
renderer.outputColorSpace = THREE.SRGBColorSpace
document.getElementById('app').appendChild(renderer.domElement)

const controls = new OrbitControls(camera, renderer.domElement)
controls.target.set(0, 2, 0)
controls.enableDamping = true
controls.dampingFactor = 0.05
controls.maxPolarAngle = Math.PI / 2.05
controls.minDistance = 5
controls.maxDistance = 300
controls.update()

// ─── Clock ────────────────────────────────────────────────────────────────────
const clock = new THREE.Clock()

// ─── Sky ──────────────────────────────────────────────────────────────────────
function createSky() {
  const geo = new THREE.SphereGeometry(800, 32, 32)
  const vert = `
    varying vec3 vWorldPos;
    void main() {
      vec4 wp = modelMatrix * vec4(position, 1.0);
      vWorldPos = wp.xyz;
      gl_Position = projectionMatrix * viewMatrix * wp;
    }
  `
  const frag = `
    varying vec3 vWorldPos;
    uniform vec3 uSunDir;
    uniform vec3 uSunColor;
    uniform vec3 uZenithColor;
    uniform vec3 uHorizonColor;

    void main() {
      vec3 dir = normalize(vWorldPos);
      float y = max(dir.y, 0.0);
      float horizonGlow = pow(1.0 - y, 3.0);
      vec3 skyCol = mix(uHorizonColor, uZenithColor, y);

      // Sun
      float sunDot = max(dot(dir, normalize(uSunDir)), 0.0);
      float sunDisk = pow(sunDot, 80.0);
      float sunGlow = pow(sunDot, 8.0) * 0.6;
      vec3 sunCol = uSunColor * (sunDisk * 2.0 + sunGlow);

      // Sun reflection on horizon
      float sunHorizon = pow(1.0 - abs(y - 0.02), 12.0) * 0.3;
      vec3 horizonSun = uSunColor * sunHorizon * (0.5 + 0.5 * sunDot);

      gl_FragColor = vec4(skyCol + sunCol + horizonSun, 1.0);
    }
  `
  const mat = new THREE.ShaderMaterial({
    uniforms: {
      uSunDir: { value: new THREE.Vector3(0.3, 0.4, 0.6).normalize() },
      uSunColor: { value: new THREE.Color(1.0, 0.85, 0.6) },
      uZenithColor: { value: new THREE.Color(0.15, 0.35, 0.75) },
      uHorizonColor: { value: new THREE.Color(0.75, 0.85, 0.95) },
    },
    side: THREE.BackSide,
    depthWrite: false,
    vertexShader: vert,
    fragmentShader: frag,
  })
  return new THREE.Mesh(geo, mat)
}
const sky = createSky()
scene.add(sky)

// ─── Ocean Shader ─────────────────────────────────────────────────────────────
const oceanUniforms = {
  uTime: { value: 0 },
  uSunDir: { value: new THREE.Vector3(0.3, 0.4, 0.6).normalize() },
  uSunColor: { value: new THREE.Color(1.0, 0.85, 0.6) },
  uWaterColorDeep: { value: new THREE.Color(0.003, 0.035, 0.065) },
  uWaterColorShallow: { value: new THREE.Color(0.02, 0.25, 0.35) },
  uFoamColor: { value: new THREE.Color(0.9, 0.95, 1.0) },
  uCameraPos: { value: camera.position },
}

const oceanVertexShader = `
  uniform float uTime;
  uniform vec3 uSunDir;
  varying vec3 vWorldPos;
  varying vec3 vNormal;
  varying vec3 vViewDir;
  varying float vHeight;
  varying float vFoam;

  // Simplex noise helpers
  vec3 mod289(vec3 x) { return x - floor(x * (1.0/289.0)) * 289.0; }
  vec4 mod289(vec4 x) { return x - floor(x * (1.0/289.0)) * 289.0; }
  vec4 permute(vec4 x) { return mod289(((x*34.0)+1.0)*x); }
  vec4 taylorInvSqrt(vec4 r) { return 1.79284291400159 - 0.85373472095314 * r; }

  float snoise(vec3 v) {
    const vec2 C = vec2(1.0/6.0, 1.0/3.0);
    const vec4 D = vec4(0.0, 0.5, 1.0, 2.0);
    vec3 i  = floor(v + dot(v, C.yyy));
    vec3 x0 = v - i + dot(i, C.xxx);
    vec3 g = step(x0.yzx, x0.xyz);
    vec3 l = 1.0 - g;
    vec3 i1 = min(g.xyz, l.zxy);
    vec3 i2 = max(g.xyz, l.zxy);
    vec3 x1 = x0 - i1 + C.xxx;
    vec3 x2 = x0 - i2 + C.yyy;
    vec3 x3 = x0 - D.yyy;
    i = mod289(i);
    vec4 p = permute(permute(permute(
      i.z + vec4(0.0, i1.z, i2.z, 1.0))
    + i.y + vec4(0.0, i1.y, i2.y, 1.0))
    + i.x + vec4(0.0, i1.x, i2.x, 1.0));
    float n_ = 0.142857142857;
    vec3 ns = n_ * D.wyz - D.xzx;
    vec4 j = p - 49.0 * floor(p * ns.z * ns.z);
    vec4 x_ = floor(j * ns.z);
    vec4 y_ = floor(j - 7.0 * x_);
    vec4 x = x_ * ns.x + ns.yyyy;
    vec4 y = y_ * ns.x + ns.yyyy;
    vec4 h = 1.0 - abs(x) - abs(y);
    vec4 b0 = vec4(x.xy, y.xy);
    vec4 b1 = vec4(x.zw, y.zw);
    vec4 s0 = floor(b0)*2.0 + 1.0;
    vec4 s1 = floor(b1)*2.0 + 1.0;
    vec4 sh = -step(h, vec4(0.0));
    vec4 a0 = b0.xzyw + s0.xzyw*sh.xxyy;
    vec4 a1 = b1.xzyw + s1.xzyw*sh.zzww;
    vec3 p0 = vec3(a0.xy, h.x);
    vec3 p1 = vec3(a0.zw, h.y);
    vec3 p2 = vec3(a1.xy, h.z);
    vec3 p3 = vec3(a1.zw, h.w);
    vec4 norm = taylorInvSqrt(vec4(dot(p0,p0), dot(p1,p1), dot(p2,p2), dot(p3,p3)));
    p0 *= norm.x; p1 *= norm.y; p2 *= norm.z; p3 *= norm.w;
    vec4 m = max(0.6 - vec4(dot(x0,x0), dot(x1,x1), dot(x2,x2), dot(x3,x3)), 0.0);
    m = m * m;
    return 42.0 * dot(m*m, vec4(dot(p0,x0), dot(p1,x1), dot(p2,x2), dot(p3,x3)));
  }

  float wave(vec3 pos, float time, float freq, float amp, float speed, float steep) {
    float n = snoise(pos * freq + time * speed);
    return amp * (n * steep + (1.0 - steep) * sin(pos.x * freq + pos.z * freq * 0.7 + time * speed));
  }

  void main() {
    vec3 pos = position;
    float t = uTime;

    // Multiple octaves of waves
    float h = 0.0;
    float dhdx = 0.0;
    float dhdz = 0.0;

    // Gerstner-like wave accumulation
    for (int i = 0; i < 6; i++) {
      float fi = float(i);
      float freq = 0.08 + fi * 0.04;
      float amp = 1.2 / (fi + 1.0);
      float speed = 0.6 + fi * 0.15;
      float steep = 0.3 + fi * 0.05;

      vec3 p = pos;
      float wave1 = wave(p, t, freq, amp, speed, steep);
      h += wave1;

      // Approximate normals via central differences
      float eps = 0.5;
      float hx = wave(p + vec3(eps,0,0), t, freq, amp, speed, steep);
      float hz = wave(p + vec3(0,0,eps), t, freq, amp, speed, steep);
      dhdx += (hx - wave1) / eps;
      dhdz += (hz - wave1) / eps;
    }

    pos.y += h;

    vec3 worldPos = (modelMatrix * vec4(pos, 1.0)).xyz;
    vWorldPos = worldPos;
    vHeight = h;

    // Foam: whitecaps where wave height exceeds threshold
    float foam = smoothstep(0.8, 2.5, h) * 0.8;
    // Additional foam from wave steepness
    float steepness = abs(dhdx) + abs(dhdz);
    foam += smoothstep(0.3, 0.8, steepness) * 0.4;
    vFoam = clamp(foam, 0.0, 1.0);

    // Normal
    vec3 normal = normalize(vec3(-dhdx, 1.0, -dhdz));
    vNormal = normalize((modelMatrix * vec4(normal, 0.0)).xyz);

    vec4 worldPos4 = modelMatrix * vec4(pos, 1.0);
    vViewDir = normalize(cameraPosition - worldPos4.xyz);

    gl_Position = projectionMatrix * viewMatrix * worldPos4;
  }
`

const oceanFragmentShader = `
  uniform float uTime;
  uniform vec3 uSunDir;
  uniform vec3 uSunColor;
  uniform vec3 uWaterColorDeep;
  uniform vec3 uWaterColorShallow;
  uniform vec3 uFoamColor;
  uniform vec3 uCameraPos;
  varying vec3 vWorldPos;
  varying vec3 vNormal;
  varying vec3 vViewDir;
  varying float vHeight;
  varying float vFoam;

  void main() {
    vec3 N = normalize(vNormal);
    vec3 V = normalize(vViewDir);
    vec3 L = normalize(uSunDir);

    // Fresnel (Schlick approximation)
    float fresnel = pow(1.0 - max(dot(N, V), 0.0), 5.0);
    fresnel = mix(0.04, 1.0, fresnel);

    // Specular (sun reflection)
    vec3 H = normalize(V + L);
    float spec = pow(max(dot(N, H), 0.0), 512.0);
    float specular = spec * 1.5;

    // Diffuse
    float diffuse = max(dot(N, L), 0.0) * 0.6 + 0.4;

    // Subsurface scattering approximation
    float sss = pow(max(dot(V, -L), 0.0), 3.0) * 0.15;

    // Sky reflection color
    float y = max(N.y, 0.0);
    vec3 skyReflect = mix(
      vec3(0.75, 0.85, 0.95),
      vec3(0.15, 0.35, 0.75),
      y
    );

    // Water color based on depth/angle
    float depthFactor = clamp(1.0 - fresnel * 0.8, 0.0, 1.0);
    vec3 waterCol = mix(uWaterColorDeep, uWaterColorShallow, depthFactor);

    // Combine
    vec3 col = mix(waterCol, skyReflect, fresnel);
    col += uSunColor * (diffuse * 0.08 + specular);
    col += uSunColor * sss;
    col += uFoamColor * vFoam * 0.6;

    // Whitecaps highlight
    float whitecap = pow(max(dot(N, L), 0.0), 32.0) * vFoam * 0.5;
    col += uSunColor * whitecap;

    // Distance fog
    float dist = length(vWorldPos - uCameraPos);
    float fogFactor = 1.0 - exp(-dist * dist * 0.00002);
    vec3 fogCol = vec3(0.7, 0.8, 0.9);
    col = mix(col, fogCol, fogFactor);

    // Tone mapping
    col = col / (col + vec3(1.0));

    // Gamma
    col = pow(col, vec3(1.0/2.2));

    gl_FragColor = vec4(col, 1.0);
  }
`

// ─── Ocean Mesh ───────────────────────────────────────────────────────────────
const oceanGeometry = new THREE.PlaneGeometry(600, 600, 512, 512)
oceanGeometry.rotateX(-Math.PI / 2)

const oceanMaterial = new THREE.ShaderMaterial({
  uniforms: oceanUniforms,
  vertexShader: oceanVertexShader,
  fragmentShader: oceanFragmentShader,
  side: THREE.DoubleSide,
  transparent: false,
  wireframe: false,
})

const ocean = new THREE.Mesh(oceanGeometry, oceanMaterial)
ocean.receiveShadow = true
ocean.position.y = -2
scene.add(ocean)

// ─── Sun Sphere ───────────────────────────────────────────────────────────────
function createSun() {
  const geo = new THREE.SphereGeometry(4, 16, 16)
  const mat = new THREE.ShaderMaterial({
    uniforms: {
      uSunDir: oceanUniforms.uSunDir,
      uSunColor: oceanUniforms.uSunColor,
    },
    vertexShader: `
      varying vec3 vPos;
      void main() {
        vPos = position;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: `
      uniform vec3 uSunColor;
      varying vec3 vPos;
      void main() {
        vec3 col = uSunColor * 2.0;
        float edge = 1.0 - length(vPos) / 4.0;
        col *= edge;
        gl_FragColor = vec4(col, 1.0);
      }
    `,
    depthWrite: false,
  })
  const mesh = new THREE.Mesh(geo, mat)
  const sunDir = oceanUniforms.uSunDir.value.clone().multiplyScalar(700)
  mesh.position.copy(sunDir)
  return mesh
}
scene.add(createSun())

// ─── Sun Glow (billboard) ─────────────────────────────────────────────────────
function createSunGlow() {
  const geo = new THREE.PlaneGeometry(80, 80)
  const mat = new THREE.ShaderMaterial({
    uniforms: {
      uSunDir: oceanUniforms.uSunDir,
      uSunColor: oceanUniforms.uSunColor,
      uCameraPos: oceanUniforms.uCameraPos,
    },
    vertexShader: `
      uniform vec3 uSunDir;
      uniform vec3 uCameraPos;
      varying vec2 vUv;
      void main() {
        vUv = uv;
        vec3 dir = normalize(uSunDir * 700.0 - uCameraPos);
        vec3 right = normalize(cross(dir, vec3(0,1,0)));
        vec3 up = normalize(cross(right, dir));
        vec3 pos = uSunDir * 700.0 + (position.x * right + position.y * up) * 40.0;
        gl_Position = projectionMatrix * viewMatrix * vec4(pos, 1.0);
      }
    `,
    fragmentShader: `
      uniform vec3 uSunColor;
      varying vec2 vUv;
      void main() {
        vec2 uv = vUv * 2.0 - 1.0;
        float d = length(uv);
        float glow = exp(-d * d * 0.8) * 0.5;
        glow += exp(-d * d * 0.15) * 0.3;
        vec3 col = uSunColor * glow;
        gl_FragColor = vec4(col, glow * 0.8);
      }
    `,
    transparent: true,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
    side: THREE.DoubleSide,
  })
  return new THREE.Mesh(geo, mat)
}
scene.add(createSunGlow())

// ─── Distant Clouds ───────────────────────────────────────────────────────────
function createClouds() {
  const group = new THREE.Group()
  const cloudMat = new THREE.ShaderMaterial({
    uniforms: {
      uSunDir: oceanUniforms.uSunDir,
      uSunColor: oceanUniforms.uSunColor,
    },
    vertexShader: `
      varying vec3 vPos;
      varying float vAlpha;
      attribute float aSize;
      attribute float aAlpha;
      void main() {
        vPos = position;
        vAlpha = aAlpha;
        vec4 mvPos = modelViewMatrix * vec4(position, 1.0);
        gl_PointSize = aSize * (300.0 / -mvPos.z);
        gl_Position = projectionMatrix * mvPos;
      }
    `,
    fragmentShader: `
      uniform vec3 uSunColor;
      varying vec3 vPos;
      varying float vAlpha;
      void main() {
        vec2 uv = gl_PointCoord * 2.0 - 1.0;
        float d = length(uv);
        if (d > 1.0) discard;
        float alpha = smoothstep(1.0, 0.0, d) * vAlpha;
        vec3 col = mix(vec3(0.7, 0.75, 0.85), uSunColor * 1.2, 0.3);
        gl_FragColor = vec4(col, alpha * 0.6);
      }
    `,
    transparent: true,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  })

  const count = 600
  const positions = new Float32Array(count * 3)
  const sizes = new Float32Array(count)
  const alphas = new Float32Array(count)

  for (let i = 0; i < count; i++) {
    const theta = Math.random() * Math.PI * 2
    const phi = Math.random() * Math.PI * 0.25 + 0.05
    const r = 400 + Math.random() * 200
    positions[i*3] = r * Math.sin(theta) * Math.cos(phi)
    positions[i*3+1] = r * Math.sin(phi) + 20
    positions[i*3+2] = r * Math.cos(theta) * Math.cos(phi)
    sizes[i] = 20 + Math.random() * 60
    alphas[i] = 0.3 + Math.random() * 0.5
  }

  const geo = new THREE.BufferGeometry()
  geo.setAttribute('position', new THREE.BufferAttribute(positions, 3))
  geo.setAttribute('aSize', new THREE.BufferAttribute(sizes, 1))
  geo.setAttribute('aAlpha', new THREE.BufferAttribute(alphas, 1))

  const mesh = new THREE.Points(geo, cloudMat)
  group.add(mesh)
  return group
}
scene.add(createClouds())

// ─── Horizon Fog Ring ─────────────────────────────────────────────────────────
function createHorizonRing() {
  const geo = new THREE.RingGeometry(350, 500, 64)
  geo.rotateX(-Math.PI / 2)
  const mat = new THREE.ShaderMaterial({
    uniforms: {
      uCameraPos: oceanUniforms.uCameraPos,
    },
    vertexShader: `
      varying float vDist;
      void main() {
        vec4 wp = modelMatrix * vec4(position, 1.0);
        vDist = length(wp.xz);
        gl_Position = projectionMatrix * viewMatrix * wp;
      }
    `,
    fragmentShader: `
      uniform vec3 uCameraPos;
      varying float vDist;
      void main() {
        float alpha = smoothstep(350.0, 500.0, vDist) * 0.3;
        vec3 col = vec3(0.75, 0.85, 0.95);
        gl_FragColor = vec4(col, alpha);
      }
    `,
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide,
  })
  const mesh = new THREE.Mesh(geo, mat)
  mesh.position.y = -1
  return mesh
}
scene.add(createHorizonRing())

// ─── Birds (distant seagulls) ─────────────────────────────────────────────────
function createBirds() {
  const count = 30
  const positions = new Float32Array(count * 3)
  const offsets = new Float32Array(count)
  const phases = new Float32Array(count)
  for (let i = 0; i < count; i++) {
    const a = Math.random() * Math.PI * 2
    const r = 60 + Math.random() * 120
    positions[i*3] = r * Math.cos(a)
    positions[i*3+1] = 8 + Math.random() * 15
    positions[i*3+2] = r * Math.sin(a)
    offsets[i] = Math.random() * 100
    phases[i] = Math.random() * Math.PI * 2
  }
  const geo = new THREE.BufferGeometry()
  geo.setAttribute('position', new THREE.BufferAttribute(positions, 3))
  geo.setAttribute('aOffset', new THREE.BufferAttribute(offsets, 1))
  geo.setAttribute('aPhase', new THREE.BufferAttribute(phases, 1))

  const mat = new THREE.ShaderMaterial({
    uniforms: { uTime: oceanUniforms.uTime },
    vertexShader: `
      uniform float uTime;
      attribute float aOffset;
      attribute float aPhase;
      varying float vAlpha;
      void main() {
        vec3 pos = position;
        float t = uTime * 0.5 + aOffset;
        pos.y += sin(t * 2.0 + aPhase) * 1.5;
        pos.x += sin(t * 0.7 + aPhase) * 2.0;
        vec4 mvPos = modelViewMatrix * vec4(pos, 1.0);
        gl_PointSize = max(2.0, 8.0 * (100.0 / -mvPos.z));
        gl_Position = projectionMatrix * mvPos;
        vAlpha = smoothstep(200.0, 50.0, -mvPos.z);
      }
    `,
    fragmentShader: `
      varying float vAlpha;
      void main() {
        vec2 uv = gl_PointCoord * 2.0 - 1.0;
        float d = length(uv);
        if (d > 1.0) discard;
        // V shape
        float wing = abs(uv.x) * 1.5 - uv.y * 0.8;
        float body = 1.0 - abs(uv.y * 3.0) - abs(uv.x * 0.3);
        float shape = max(wing, body);
        shape = smoothstep(0.0, 0.3, shape);
        gl_FragColor = vec4(0.1, 0.1, 0.12, shape * vAlpha);
      }
    `,
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  })
  return new THREE.Points(geo, mat)
}
scene.add(createBirds())

// ─── Ambient Light ────────────────────────────────────────────────────────────
const ambientLight = new THREE.AmbientLight(0x446688, 0.3)
scene.add(ambientLight)

const hemiLight = new THREE.HemisphereLight(0x87ceeb, 0x1a3a5a, 0.6)
scene.add(hemiLight)

const dirLight = new THREE.DirectionalLight(0xffddaa, 1.8)
dirLight.position.set(200, 300, 400)
dirLight.castShadow = true
dirLight.shadow.mapSize.width = 1024
dirLight.shadow.mapSize.height = 1024
dirLight.shadow.camera.near = 10
dirLight.shadow.camera.far = 800
dirLight.shadow.camera.left = -100
dirLight.shadow.camera.right = 100
dirLight.shadow.camera.top = 100
dirLight.shadow.camera.bottom = -100
scene.add(dirLight)

// ─── Resize ───────────────────────────────────────────────────────────────────
window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight
  camera.updateProjectionMatrix()
  renderer.setSize(window.innerWidth, window.innerHeight)
})

// ─── Animate ──────────────────────────────────────────────────────────────────
function animate() {
  requestAnimationFrame(animate)
  const elapsed = clock.getElapsedTime()

  oceanUniforms.uTime.value = elapsed
  oceanUniforms.uCameraPos.value.copy(camera.position)

  controls.update()
  renderer.render(scene, camera)
}

animate()

