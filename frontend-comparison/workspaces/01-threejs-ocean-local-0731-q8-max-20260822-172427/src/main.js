import './style.css'
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js'
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js'
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js'
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js'
import { GUI } from 'lil-gui'

// ------------------------------------------------------------------
// Shared procedural noise GLSL (value noise + fbm, analytic gradient)
// ------------------------------------------------------------------
const NOISE_GLSL = `
float hash21(vec2 p) {
  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}
float vnoiseD(vec2 p, out vec2 grad) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  vec2 du = 6.0 * f * (1.0 - f);
  float a = hash21(i);
  float b = hash21(i + vec2(1.0, 0.0));
  float c = hash21(i + vec2(0.0, 1.0));
  float d = hash21(i + vec2(1.0, 1.0));
  float x0 = mix(a, b, u.x);
  float x1 = mix(c, d, u.x);
  grad = vec2(mix(b - a, d - c, u.y) * du.x, (x1 - x0) * du.y);
  return mix(x0, x1, u.y);
}
float fbmD(vec2 p, out vec2 grad) {
  float v = 0.0;
  vec2 g = vec2(0.0);
  float amp = 0.5;
  float scale = 1.0;
  mat2 rot = mat2(0.8, 0.6, -0.6, 0.8);
  for (int i = 0; i < 5; i++) {
    vec2 gg;
    v += amp * vnoiseD(p, gg);
    g += amp * gg * scale;
    p = rot * p * 2.03;
    scale *= 2.03;
    amp *= 0.5;
  }
  grad = g;
  return v;
}
float fbm(vec2 p) {
  vec2 dummy;
  return fbmD(p, dummy);
}
`;

// ------------------------------------------------------------------
// Sky shader (gradient atmosphere + sun glow + procedural clouds)
// ------------------------------------------------------------------
const skyVertexShader = `
varying vec3 vDir;
void main() {
  vDir = position;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}
`;

const skyFragmentShader = `
varying vec3 vDir;
uniform vec3 uSunDir;
uniform vec3 uSunColor;
uniform vec3 uHorizonColor;
uniform vec3 uZenithColor;
uniform vec3 uGroundColor;
uniform float uTime;
${NOISE_GLSL}

vec3 skyColor(vec3 dir) {
  float h = dir.y;
  float up = max(h, 0.0);
  float down = max(-h, 0.0);

  // vertical atmosphere gradient
  vec3 col = mix(uHorizonColor, uZenithColor, pow(up, 0.55));
  col = mix(col, uGroundColor, smoothstep(0.0, 0.3, down));

  // sun glow: tight mie halo + hot core (kept narrow so the sky stays blue)
  float s = max(dot(dir, uSunDir), 0.0);
  col += uSunColor * (pow(s, 12.0) * 0.04 + pow(s, 64.0) * 0.22 + pow(s, 320.0) * 0.9);

  // procedural drifting clouds (sparse, soft and slightly cool-tinted so
  // they read as distinct cloud banks instead of washing out the sky)
  float t = uTime * 0.02;
  vec2 cp = dir.xz / (0.55 + dir.y * 0.9);
  cp = cp * 1.2 + vec2(t * 0.035, t * 0.008);
  float c = fbm(cp);
  float cloudMask = smoothstep(0.72, 0.94, c);
  cloudMask *= smoothstep(0.03, 0.16, h);          // fade near horizon
  cloudMask *= smoothstep(0.9, 0.55, h);           // fade near zenith
  float sunFacing = 0.35 + 0.65 * s;
  vec3 cloudCol = mix(col, vec3(0.92, 0.93, 0.95), 0.55 * sunFacing);
  cloudCol = mix(cloudCol, uHorizonColor * 0.95, 0.25);
  col = mix(col, cloudCol, cloudMask * 0.7);

  return col;
}

void main() {
  vec3 dir = normalize(vDir);
  gl_FragColor = vec4(skyColor(dir), 1.0);
}
`;

// ------------------------------------------------------------------
// Ocean shader (Gerstner waves + fbm micro detail + fresnel + sun glint)
// ------------------------------------------------------------------
const oceanVertexShader = `
uniform float uTime;
uniform float uAmplitude;
uniform float uWindSpeed;
uniform vec2 uWindDir;
varying vec3 vWorldPos;
varying vec3 vNormal;
varying float vHeight;

#define PI 3.14159265359

void main() {
  vec2 p = position.xz;
  vec3 pos = vec3(p.x, 0.0, p.y);
  vec3 n = vec3(0.0, 1.0, 0.0);

  vec2 d0 = normalize(uWindDir);
  vec2 d1 = normalize(vec2(-d0.y, d0.x));

  // 6 Gerstner waves: swell -> chop
  vec2 dirs[6] = vec2[6](d0, d0, d1, d0, d1, d0);
  float wl[6] = float[6](62.0, 35.0, 22.0, 14.0, 9.0, 5.5);
  float amp[6] = float[6](0.55, 0.38, 0.26, 0.17, 0.10, 0.05);
  float st[6] = float[6](0.5, 0.45, 0.42, 0.38, 0.32, 0.28);

  for (int i = 0; i < 6; i++) {
    float k = 2.0 * PI / wl[i];
    float c = sqrt(9.81 / k);                    // deep-water dispersion
    float f = k * (dot(dirs[i], p) - c * uTime * uWindSpeed);
    float a = amp[i] * uAmplitude;
    float q = st[i] * a * k;
    pos.x += dirs[i].x * q * cos(f);
    pos.z += dirs[i].y * q * cos(f);
    pos.y += a * sin(f);
    n.x -= dirs[i].x * q * sin(f);
    n.z -= dirs[i].y * q * sin(f);
    n.y -= a * k * cos(f);
  }

  vWorldPos = pos;
  vNormal = normalize(n);
  vHeight = pos.y;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(pos, 1.0);
}
`;

const oceanFragmentShader = `
varying vec3 vWorldPos;
varying vec3 vNormal;
varying float vHeight;

uniform vec3 uSunDir;
uniform vec3 uSunColor;
uniform vec3 uCameraPos;
uniform vec3 uHorizonColor;
uniform vec3 uZenithColor;
uniform vec3 uDeepColor;
uniform float uTime;
uniform float uFoamAmount;
uniform float uMaxHeight;
${NOISE_GLSL}

vec3 skyColor(vec3 dir) {
  float h = dir.y;
  float up = max(h, 0.0);
  vec3 col = mix(uHorizonColor, uZenithColor, pow(up, 0.55));
  float s = max(dot(dir, uSunDir), 0.0);
  col += uSunColor * (pow(s, 12.0) * 0.04 + pow(s, 64.0) * 0.22 + pow(s, 320.0) * 0.9);

  // keep cloud coverage consistent with the visible sky dome
  float t = uTime * 0.02;
  vec2 cp = dir.xz / (0.55 + dir.y * 0.9);
  cp = cp * 1.2 + vec2(t * 0.035, t * 0.008);
  float c = fbm(cp);
  float cloudMask = smoothstep(0.68, 0.9, c);
  cloudMask *= smoothstep(0.03, 0.16, h);
  cloudMask *= smoothstep(0.9, 0.55, h);
  float sunFacing = 0.35 + 0.65 * s;
  vec3 cloudCol = mix(col, vec3(0.92, 0.93, 0.95), 0.55 * sunFacing);
  cloudCol = mix(cloudCol, uHorizonColor * 0.95, 0.25);
  col = mix(col, cloudCol, cloudMask * 0.75);
  return col;
}

void main() {
  vec3 N = normalize(vNormal);
  vec3 V = normalize(uCameraPos - vWorldPos);
  vec3 P = vWorldPos;
  float dist = distance(uCameraPos, P);

  // micro detail normal perturbation (wind-ripple scale); fade with distance
  // so far water stays calm instead of shimmering into noise
  float detailStrength = 0.55 * (1.0 - smoothstep(20.0, 160.0, dist));
  vec2 g;
  fbmD(P.xz * 1.1 + vec2(uTime * 0.06, uTime * 0.03), g);
  vec3 detailN = normalize(vec3(-g.x, 1.0, -g.y) * 0.35 + vec3(0.0, 1.0, 0.0));
  N = normalize(N + (detailN - vec3(0.0, 1.0, 0.0)) * detailStrength);

  float NdotV = max(dot(N, V), 0.0);
  float fresnel = 0.022 + 0.978 * pow(1.0 - NdotV, 5.0);

  // sky reflection (same sky function as the dome, so clouds reflect too)
  vec3 R = reflect(-V, N);
  vec3 refl = skyColor(R);

  // sun specular glint
  vec3 L = uSunDir;
  vec3 H = normalize(L + V);
  float specAngle = max(dot(N, H), 0.0);
  float glint = fbm(P.xz * 2.6 + vec2(uTime * 0.05, uTime * 0.02));
  float spec = pow(specAngle, 900.0) * (0.35 + 1.3 * glint) * 2.6;
  spec += pow(specAngle, 60.0) * 0.06;

  // water body color (fake depth by view distance)
  vec3 shallow = uDeepColor * 1.9 + vec3(0.015, 0.06, 0.045);
  vec3 waterCol = mix(shallow, uDeepColor, smoothstep(3.0, 130.0, dist));

  vec3 col = mix(waterCol, refl, fresnel);
  col += uSunColor * spec;

  // subsurface scattering: sunlit crests glow teal-green from within
  float sss = max(dot(N, L), 0.0);
  col += vec3(0.02, 0.085, 0.06) * pow(sss, 2.0) * 1.6;

  // foam on wave crests
  float crest = vHeight / uMaxHeight;
  float foamN = fbm(P.xz * 3.2 + vec2(0.0, uTime * 0.22));
  float foam = smoothstep(0.3, 0.72, crest * 0.9 + foamN * 0.55 - 0.3);
  foam *= smoothstep(0.0, 0.5, crest + 0.5);
  foam *= uFoamAmount;
  col = mix(col, vec3(0.93, 0.96, 0.98), foam * 0.92);

  // distance haze toward horizon (clamped so the far ocean stays slightly
  // darker than the bright horizon line, keeping depth contrast)
  float fogF = 1.0 - exp(-dist * 0.0042);
  col = mix(col, uHorizonColor, clamp(fogF, 0.0, 0.82));

  gl_FragColor = vec4(col, 1.0);
}
`;

// ------------------------------------------------------------------
// Scene setup
// ------------------------------------------------------------------
const canvas = document.querySelector('#app canvas') || (() => {
  const c = document.createElement('canvas');
  document.querySelector('#app').appendChild(c);
  return c;
})();

const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.1;
renderer.outputColorSpace = THREE.SRGBColorSpace;

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(55, window.innerWidth / window.innerHeight, 0.1, 6000);
camera.position.set(0, 3.4, -11);

const controls = new OrbitControls(camera, renderer.domElement);
controls.target.set(0, 0.6, 6);
controls.enableDamping = true;
controls.dampingFactor = 0.06;
controls.maxPolarAngle = Math.PI * 0.52;
controls.minDistance = 3;
controls.maxDistance = 500;
controls.update();

// ------------------------------------------------------------------
// Sky dome
// ------------------------------------------------------------------
const skyGeo = new THREE.SphereGeometry(1800, 48, 24);
// Sun ahead of the camera (toward the horizon the camera faces), right of
// the view axis and low — a late-afternoon sun that paints a warm glow in
// the sky and a glittering sun path on the water, clear of the GUI panel.
const sunDir = new THREE.Vector3(0.5, 0.12, 0.85).normalize();

const skyUniforms = {
  uSunDir: { value: sunDir },
  uSunColor: { value: new THREE.Color(1.0, 0.82, 0.55) },
  uHorizonColor: { value: new THREE.Color(0.5, 0.64, 0.78) },
  uZenithColor: { value: new THREE.Color(0.045, 0.14, 0.44) },
  uGroundColor: { value: new THREE.Color(0.16, 0.21, 0.26) },
  uTime: { value: 0 },
};
const skyMat = new THREE.ShaderMaterial({
  vertexShader: skyVertexShader,
  fragmentShader: skyFragmentShader,
  uniforms: skyUniforms,
  side: THREE.BackSide,
  depthWrite: false,
  fog: false,
});
const sky = new THREE.Mesh(skyGeo, skyMat);
sky.renderOrder = -10;
scene.add(sky);

// Sky dome must follow the camera so the horizon stays put when orbiting
// (a real sky is infinitely far away). The ocean shader mirrors this same
// sky function, so reflections keep matching the visible sky.
function syncSkyToCamera() {
  sky.position.copy(camera.position);
}
syncSkyToCamera();

// ------------------------------------------------------------------
// Ocean
// ------------------------------------------------------------------
const OCEAN_SIZE = 1600;
const oceanGeo = new THREE.PlaneGeometry(OCEAN_SIZE, OCEAN_SIZE, 320, 320);
oceanGeo.rotateX(-Math.PI / 2);

const MAX_WAVE_HEIGHT = 1.2;
const oceanUniforms = {
  uTime: { value: 0 },
  uAmplitude: { value: 1.0 },
  uWindSpeed: { value: 0.85 },
  uWindDir: { value: new THREE.Vector2(0.42, 0.91) },
  uSunDir: { value: sunDir },
  uSunColor: { value: new THREE.Color(1.0, 0.84, 0.58) },
  uCameraPos: { value: camera.position },
  uHorizonColor: { value: skyUniforms.uHorizonColor.value },
  uZenithColor: { value: skyUniforms.uZenithColor.value },
  uDeepColor: { value: new THREE.Color(0.008, 0.075, 0.11) },
  uFoamAmount: { value: 0.55 },
  uMaxHeight: { value: MAX_WAVE_HEIGHT },
};
const oceanMat = new THREE.ShaderMaterial({
  vertexShader: oceanVertexShader,
  fragmentShader: oceanFragmentShader,
  uniforms: oceanUniforms,
});
const ocean = new THREE.Mesh(oceanGeo, oceanMat);
scene.add(ocean);

// ------------------------------------------------------------------
// Distant haze disk: a filled horizon-colored plane under the ocean
// that hides the ocean grid's square corners beyond the horizon.
// It follows the camera in x/z so the visible edge always sits at the
// horizon distance, never sliding across the sky.
// ------------------------------------------------------------------
const hazeGeo = new THREE.CircleGeometry(1750, 64);
// Opaque so it renders with the depth-sorted opaque pass *under* the ocean
// instead of blending over it. With depthTest the ocean always wins where it
// exists; the haze only fills the gaps beyond the square plane's corners.
const hazeMat = new THREE.MeshBasicMaterial({
  color: skyUniforms.uHorizonColor.value,
  depthWrite: false,
  side: THREE.DoubleSide,
  fog: false,
});
const haze = new THREE.Mesh(hazeGeo, hazeMat);
haze.rotation.x = -Math.PI / 2;
haze.position.y = -0.05;
haze.renderOrder = -5;
scene.add(haze);

function syncHazeToCamera() {
  haze.position.x = camera.position.x;
  haze.position.z = camera.position.z;
}

// ------------------------------------------------------------------
// Post-processing
// ------------------------------------------------------------------
const composer = new EffectComposer(renderer);
composer.addPass(new RenderPass(scene, camera));
const bloom = new UnrealBloomPass(
  new THREE.Vector2(window.innerWidth, window.innerHeight),
  0.18,   // strength
  0.22,   // radius
  0.85    // threshold
);
composer.addPass(bloom);
composer.addPass(new OutputPass());

// ------------------------------------------------------------------
// GUI
// ------------------------------------------------------------------
const gui = new GUI({ title: 'Ocean Settings' });
gui.add(oceanUniforms.uWindSpeed, 'value', 0.2, 2.0, 0.01).name('Wind Speed');
gui.add(oceanUniforms.uAmplitude, 'value', 0.3, 1.8, 0.01).name('Wave Height');
gui.add(oceanUniforms.uFoamAmount, 'value', 0.0, 1.5, 0.01).name('Foam Amount');
gui.add(bloom, 'strength', 0.0, 1.2, 0.01).name('Bloom Strength');
gui.add(renderer, 'toneMappingExposure', 0.4, 2.0, 0.01).name('Exposure');

// ------------------------------------------------------------------
// Resize
// ------------------------------------------------------------------
window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
  composer.setSize(window.innerWidth, window.innerHeight);
});

// ------------------------------------------------------------------
// Animate
// ------------------------------------------------------------------
const timer = new THREE.Timer();
function animate() {
  requestAnimationFrame(animate);
  timer.update();
  const t = timer.getElapsed();
  oceanUniforms.uTime.value = t;
  skyUniforms.uTime.value = t;
  oceanUniforms.uCameraPos.value.copy(camera.position);
  syncSkyToCamera();
  syncHazeToCamera();
  controls.update();
  composer.render();
}
animate();
