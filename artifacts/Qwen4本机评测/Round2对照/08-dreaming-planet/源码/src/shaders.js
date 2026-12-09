// Shared GLSL: simplex noise + fbm + voronoi, then per-dream terrain / sky /
// star / creature / fauna shaders. Every dream switches real geometry and
// structure, not just palette.

export const NOISE = /* glsl */ `
vec3 mod289(vec3 x){ return x - floor(x * (1.0/289.0)) * 289.0; }
vec4 mod289(vec4 x){ return x - floor(x * (1.0/289.0)) * 289.0; }
vec4 permute(vec4 x){ return mod289(((x*34.0)+1.0)*x); }
vec4 taylorInvSqrt(vec4 r){ return 1.79284291400159 - 0.85373472095314 * r; }

float snoise(vec3 v){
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

float fbm(vec3 p){
  float f = 0.0;
  float a = 0.5;
  for(int i = 0; i < 5; i++){
    f += a * snoise(p);
    p *= 2.02;
    a *= 0.5;
  }
  return f;
}

vec3 hash33(vec3 p){
  p = vec3(dot(p, vec3(127.1, 311.7,  74.7)),
           dot(p, vec3(269.5, 183.3, 246.1)),
           dot(p, vec3(113.5, 271.9, 124.6)));
  return fract(sin(p) * 43758.5453123);
}

// 3D voronoi: returns vec2(F2-F1 edge distance, per-cell id)
vec2 voronoi(vec3 p){
  vec3 ip = floor(p);
  vec3 fp = fract(p);
  float m1 = 8.0;
  float m2 = 8.0;
  for (int z = -1; z <= 1; z++)
  for (int y = -1; y <= 1; y++)
  for (int x = -1; x <= 1; x++) {
    vec3 g = vec3(float(x), float(y), float(z));
    vec3 o = hash33(ip + g);
    vec3 r = g + o - fp;
    float d = dot(r, r);
    if (d < m1) { m2 = m1; m1 = d; }
    else if (d < m2) { m2 = d; }
  }
  float cid = hash33(ip + vec3(17.17, 9.13, 3.71)).x;
  return vec2(sqrt(m2) - sqrt(m1), cid);
}
`;

// ---------------- Planet ----------------
// uTerrain: 0 ridged dunes, 1 lava cracks, 2 ocean waves, 3 spore mounds,
//           4 crystal facets, 5 ash drifts, 6 ice sheets, 7 warm terraces
export const planetVert = /* glsl */ `
uniform float uTime;
uniform float uAmp;
uniform float uRadius;
uniform float uNoiseScale;
uniform float uSeed;
uniform vec3  uTouchDir;
uniform float uTouchStrength;
uniform float uTerrain;

varying float vHeight;
varying vec3  vNormal;
varying vec3  vWorldPos;
varying float vCrack;

${NOISE}

float heightAt(vec3 dir, out float crack){
  crack = 0.0;
  float t = uTime;
  float h = 0.0;

  if (uTerrain < 0.5) {            // ridged dunes: long silver ridges
    float base  = fbm(dir * uNoiseScale + uSeed);
    float ridge = 1.0 - abs(snoise(dir * uNoiseScale * 1.9 + uSeed + 13.7));
    h = base * 0.55 + (ridge - 0.5) * 0.80;
  } else if (uTerrain < 1.5) {     // cracks: dark crust split by molten veins
    vec2 v = voronoi(dir * uNoiseScale * 1.35 + uSeed);
    float ck = 1.0 - smoothstep(0.0, 0.13, v.x);
    float dome = fbm(dir * uNoiseScale * 0.9 + uSeed);
    h = dome * 0.55 + 0.16 - ck * 0.55;
    crack = ck;
  } else if (uTerrain < 2.5) {     // waves: traveling ocean swell + ripples
    float swell = sin(dir.x * 5.0 + t * 0.9) * 0.5 + sin(dir.z * 6.3 - t * 0.7) * 0.5;
    float ripple = snoise(dir * uNoiseScale * 2.6 + vec3(t * 0.22, t * 0.10, 0.0));
    h = swell * 0.30 + ripple * 0.14 + fbm(dir * uNoiseScale * 0.7 + uSeed) * 0.18;
  } else if (uTerrain < 3.5) {     // mounds: stepped spore hummocks
    float m = fbm(dir * uNoiseScale * 1.5 + uSeed);
    float steps = floor(clamp(m, -1.0, 1.0) * 5.0 + 2.5) / 5.0;
    h = steps * 0.55 + m * 0.25;
  } else if (uTerrain < 4.5) {     // facets: terraced crystal plates
    float f1 = abs(snoise(dir * uNoiseScale * 2.1 + uSeed));
    float f2 = abs(snoise(dir * uNoiseScale * 4.3 + uSeed + 7.3));
    float f = f1 * 0.65 + f2 * 0.35;
    h = (floor(f * 5.0) / 5.0) * 0.78 + f * 0.22;
  } else if (uTerrain < 5.5) {     // drifts: soft ash drifts with wind ripples
    float d = fbm(dir * uNoiseScale * 0.85 + uSeed);
    float rip = sin(dir.y * 22.0 + snoise(dir * 3.1) * 3.0 + t * 0.12) * 0.09;
    h = d * 0.7 + rip + 0.10;
  } else if (uTerrain < 6.5) {     // sheets: ice plates with frozen seams
    vec2 v = voronoi(dir * uNoiseScale * 1.05 + uSeed);
    float seam = 1.0 - smoothstep(0.0, 0.10, v.x);
    float plate = fbm(dir * uNoiseScale * 0.65 + uSeed) * 0.5;
    h = plate + 0.12 - seam * 0.38;
    crack = seam * 0.7;
  } else {                          // terraces: warm memory steps
    float m = fbm(dir * uNoiseScale * 1.15 + uSeed);
    float steps = floor(m * 3.5 + 1.75) / 3.5;
    h = steps * 0.62 + snoise(dir * uNoiseScale * 4.0 + uSeed) * 0.06;
  }

  float td = distance(dir, uTouchDir);
  h += uTouchStrength * 0.22 * sin(td * 16.0 - t * 4.0) * exp(-td * 4.0);
  return h;
}

void main(){
  vec3 n = normalize(position);
  float c0;
  float h0 = heightAt(n, c0);

  vec3 up = abs(n.y) < 0.99 ? vec3(0.0,1.0,0.0) : vec3(1.0,0.0,0.0);
  vec3 t1 = normalize(cross(n, up));
  vec3 t2 = normalize(cross(n, t1));
  float eps = 0.015;
  vec3 pA = normalize(n + t1 * eps);
  vec3 pB = normalize(n + t2 * eps);
  float cA;
  float cB;
  float hA = heightAt(pA, cA);
  float hB = heightAt(pB, cB);

  vec3 P0 = n  * uRadius * (1.0 + h0 * uAmp);
  vec3 PA = pA * uRadius * (1.0 + hA * uAmp);
  vec3 PB = pB * uRadius * (1.0 + hB * uAmp);
  vec3 nrm = normalize(cross(PA - P0, PB - P0));
  if(dot(nrm, n) < 0.0) nrm = -nrm;

  vHeight = h0;
  vCrack = c0;
  vNormal = normalize(mat3(modelMatrix) * nrm);
  vec4 wp = modelMatrix * vec4(P0, 1.0);
  vWorldPos = wp.xyz;
  gl_Position = projectionMatrix * viewMatrix * wp;
}
`;

export const planetFrag = /* glsl */ `
uniform vec3  uLow;
uniform vec3  uMid;
uniform vec3  uHigh;
uniform vec3  uGlow;
uniform float uTime;
uniform float uGlowAmt;
uniform float uTerrain;
uniform float uDreamFade;

varying float vHeight;
varying vec3  vNormal;
varying vec3  vWorldPos;
varying float vCrack;

${NOISE}

void main(){
  float h = clamp(vHeight * 0.8 + 0.5, 0.0, 1.0);
  vec3 col = mix(uLow, uMid, smoothstep(0.05, 0.5, h));
  col = mix(col, uHigh, smoothstep(0.5, 0.9, h));

  vec3 L = normalize(vec3(0.55, 0.75, 0.5));
  vec3 N = normalize(vNormal);
  float diff = max(dot(N, L), 0.0);
  col *= 0.30 + 0.85 * diff;

  vec3 V = normalize(cameraPosition - vWorldPos);
  float fres = pow(1.0 - max(dot(N, V), 0.0), 2.6);
  col += uGlow * fres * (0.55 * uGlowAmt);

  if (uTerrain < 0.5) {            // ridged: crest glow on the dunes
    col += uGlow * smoothstep(0.78, 1.0, h) * 0.28 * uGlowAmt;
  } else if (uTerrain < 1.5) {     // cracks: molten veins, hot cores
    float pulse = 0.75 + 0.25 * sin(uTime * 2.2 + vWorldPos.x * 9.0 + vWorldPos.y * 7.0);
    col = mix(col, col * 0.25, vCrack * 0.5);
    col += uGlow * vCrack * (1.0 * pulse) * uGlowAmt;
    col += vec3(1.0, 0.82, 0.55) * pow(vCrack, 3.0) * 0.8 * pulse;
  } else if (uTerrain < 2.5) {     // waves: sun-glint specular + crests
    vec3 R = reflect(-L, N);
    float spec = pow(max(dot(R, V), 0.0), 42.0);
    col += vec3(0.65, 0.95, 1.0) * spec * 0.9;
    col += uHigh * smoothstep(0.70, 0.95, h) * 0.35;
    col += uGlow * (0.5 + 0.5 * sin(uTime * 1.3 + vWorldPos.y * 14.0)) * smoothstep(0.55, 0.9, h) * 0.18;
  } else if (uTerrain < 3.5) {     // mounds: glowing spore dots on the moss
    float sp = snoise(vWorldPos * 9.0 + vec3(0.0, uTime * 0.25, 0.0));
    float dots = smoothstep(0.60, 0.76, sp);
    col += uGlow * dots * 0.75 * uGlowAmt;
    col += uGlow * smoothstep(0.75, 1.0, h) * 0.20;
  } else if (uTerrain < 4.5) {     // facets: prism glints + banded plates
    vec3 H = normalize(L + V);
    float glint = pow(max(dot(N, H), 0.0), 90.0);
    col += vec3(0.85, 0.90, 1.0) * glint * 1.5;
    col += uGlow * smoothstep(0.72, 1.0, h) * 0.35 * uGlowAmt;
    col *= 0.86 + 0.28 * step(0.5, fract(h * 5.0));
  } else if (uTerrain < 5.5) {     // drifts: soft sheen + faint ash sparkle
    col += uHigh * smoothstep(0.70, 1.0, h) * 0.22;
    float tw = snoise(vWorldPos * 24.0 + uTime * 0.4);
    col += vec3(0.9) * smoothstep(0.86, 0.95, tw) * 0.30;
  } else if (uTerrain < 6.5) {     // sheets: frozen seams + icy sheen
    col += uGlow * vCrack * 0.80 * uGlowAmt;
    vec3 R = reflect(-L, N);
    col += vec3(0.55, 0.80, 1.0) * pow(max(dot(R, V), 0.0), 30.0) * 0.55;
    col += uHigh * smoothstep(0.72, 1.0, h) * 0.22;
  } else {                          // terraces: warm rim-light on each step
    float edge = smoothstep(0.60, 0.72, h) * (1.0 - smoothstep(0.72, 0.88, h));
    col += uGlow * edge * 0.55;
    col += uGlow * smoothstep(0.80, 1.0, h) * 0.25;
  }

  col *= uDreamFade;
  gl_FragColor = vec4(col, 1.0);
}
`;

// ---------------- Atmosphere ----------------
export const atmoVert = /* glsl */ `
varying vec3 vNormal;
varying vec3 vWorldPos;
void main(){
  vNormal = normalize(mat3(modelMatrix) * normal);
  vec4 wp = modelMatrix * vec4(position, 1.0);
  vWorldPos = wp.xyz;
  gl_Position = projectionMatrix * viewMatrix * wp;
}
`;

export const atmoFrag = /* glsl */ `
uniform vec3  uColor;
uniform float uIntensity;
varying vec3 vNormal;
varying vec3 vWorldPos;
void main(){
  vec3 V = normalize(cameraPosition - vWorldPos);
  float fres = pow(1.0 - abs(dot(normalize(vNormal), V)), 4.2);
  gl_FragColor = vec4(uColor, fres * uIntensity);
}
`;

// ---------------- Sky background ----------------
// uSkyType: 0 nebula, 1 aurora curtains, 2 milky way, 3 ember haze,
//           4 light shafts, 5 spore mist, 6 prism shards, 7 cloud deck, 8 warm haze
export const skyVert = /* glsl */ `
varying vec3 vDir;
void main(){
  vDir = normalize(position);
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}
`;

export const skyFrag = /* glsl */ `
uniform vec3  uTop;
uniform vec3  uBottom;
uniform vec3  uNebA;
uniform vec3  uNebB;
uniform float uTime;
uniform float uSkyType;
uniform float uSkyFade;
varying vec3 vDir;
${NOISE}
void main(){
  float t = clamp(vDir.y * 0.5 + 0.5, 0.0, 1.0);
  vec3 col = mix(uBottom, uTop, t);

  if (uSkyType < 0.5) {          // 0 nebula
    float n1 = fbm(vDir * 2.2 + vec3(uTime * 0.015, 0.0, uTime * 0.01));
    float n2 = fbm(vDir * 3.4 - vec3(0.0, uTime * 0.012, uTime * 0.02));
    col += uNebA * smoothstep(0.15, 0.95, n1) * 0.30;
    col += uNebB * smoothstep(0.25, 1.00, n2) * 0.22;
  } else if (uSkyType < 1.5) {   // 1 aurora curtains
    float x = vDir.x * 1.6 + vDir.z * 0.7;
    for (int i = 0; i < 3; i++) {
      float fi = float(i);
      float drift = uTime * (0.05 + fi * 0.02);
      float wave = sin(x * (2.0 + fi) + drift * 3.0 + fi * 2.1) * 0.22
                 + fbm(vec3(x * 1.5, fi * 3.7, drift)) * 0.30;
      float y = 0.10 + fi * 0.17 + wave;
      float band = exp(-pow((vDir.y - y) * (5.0 - fi), 2.0));
      float rays = 0.45 + 0.55 * sin(x * (26.0 + fi * 9.0) + fbm(vec3(x * 4.0, fi, uTime * 0.15)) * 6.0);
      vec3 rc = mix(uNebA, uNebB, fi / 2.0);
      col += rc * band * max(rays, 0.0) * 0.42;
    }
  } else if (uSkyType < 2.5) {   // 2 milky way band with dust lanes
    vec3 axis = normalize(vec3(0.72, 0.42, 0.18));
    float d = dot(vDir, axis);
    float band = exp(-d * d * 14.0);
    float dust = smoothstep(-0.1, 0.5, fbm(vDir * 3.5 + 9.0));
    float swirl = fbm(vDir * 7.0 + vec3(uTime * 0.008));
    col += (uNebA * 1.4 + uNebB) * band * dust * (0.65 + 0.45 * swirl);
    col += uNebB * exp(-d * d * 90.0) * 0.55;
  } else if (uSkyType < 3.5) {   // 3 ember haze + rising sparks
    float horizon = exp(-pow((vDir.y + 0.15) * 2.2, 2.0));
    col += uNebA * horizon * 0.45;
    float smoke = fbm(vDir * 2.6 + vec3(uTime * 0.02, -uTime * 0.03, 0.0));
    col += uNebB * smoothstep(0.20, 0.90, smoke) * 0.30;
    float emb = snoise(vDir * 26.0 + vec3(0.0, -uTime * 0.35, 0.0));
    col += uNebA * smoothstep(0.82, 0.98, emb) * 0.9;
    float emb2 = snoise(vDir * 44.0 + vec3(uTime * 0.10, -uTime * 0.55, 0.0));
    col += uNebA * smoothstep(0.88, 1.00, emb2) * 0.6;
  } else if (uSkyType < 4.5) {   // 4 underwater light shafts + caustics
    float cn = fbm(vec3(vDir.x * 2.6, vDir.y * 0.6 - uTime * 0.04, vDir.z * 2.6));
    float shaft = pow(max(cn, 0.0), 2.0) * smoothstep(-0.4, 0.9, vDir.y);
    col += uNebA * shaft * 1.7;
    float caus = snoise(vDir * 9.0 + vec3(uTime * 0.12, uTime * 0.05, 0.0));
    col += uNebB * smoothstep(0.55, 0.90, caus) * smoothstep(0.6, -0.2, vDir.y) * 0.85;
  } else if (uSkyType < 5.5) {   // 5 drifting spore mist
    float m1 = fbm(vDir * 1.3 + vec3(uTime * 0.012, uTime * 0.006, 0.0));
    float m2 = fbm(vDir * 2.7 - vec3(uTime * 0.008, 0.0, uTime * 0.01));
    col += uNebA * smoothstep(0.05, 0.90, m1) * 0.62;
    col += uNebB * smoothstep(0.30, 1.00, m2) * 0.42;
    float sp = snoise(vDir * 18.0 + vec3(0.0, uTime * 0.06, 0.0));
    col += uNebA * smoothstep(0.86, 0.97, sp) * 0.75;
  } else if (uSkyType < 6.5) {   // 6 prism shard nebula
    vec2 v = voronoi(vDir * 3.2 + vec3(0.0, uTime * 0.01, 0.0));
    float edge = 1.0 - smoothstep(0.0, 0.09, v.x);
    float fill = smoothstep(0.55, 1.0, 1.0 - v.x);
    col += mix(uNebA, uNebB, fract(v.y * 7.31)) * (edge * 0.85 + fill * 0.30);
    float glint = snoise(vDir * 12.0 + uTime * 0.05);
    col += vec3(0.80, 0.85, 1.0) * smoothstep(0.90, 1.0, glint) * 0.35;
  } else if (uSkyType < 7.5) {   // 7 slow heavy cloud deck
    float stri = 0.6 + 0.4 * sin(vDir.y * 7.0 + fbm(vDir * 2.0) * 3.0);
    float c1 = fbm(vDir * 1.8 + vec3(uTime * 0.008, 0.0, uTime * 0.004));
    float c2 = fbm(vDir * 3.6 - vec3(uTime * 0.012, uTime * 0.006, 0.0));
    col += uNebA * smoothstep(0.25, 0.95, c1) * 0.80 * stri;
    col += uNebB * smoothstep(0.35, 1.00, c2) * 0.60 * stri;
  } else {                       // 8 warm dusk haze + floating dust
    float bands = 0.5 + 0.5 * sin(vDir.y * 6.0 + fbm(vDir * 1.8 + uTime * 0.01) * 2.5);
    col += uNebA * bands * exp(-abs(vDir.y - 0.10) * 2.2) * 0.80;
    col += uNebB * smoothstep(0.30, 1.00, fbm(vDir * 2.4 - uTime * 0.01)) * 0.35;
    float dust = snoise(vDir * 30.0 + vec3(uTime * 0.05, uTime * 0.03, 0.0));
    col += uNebA * smoothstep(0.88, 0.99, dust) * 0.65;
  }

  gl_FragColor = vec4(col * uSkyFade, 1.0);
}
`;

// ---------------- Stars ----------------
// uStarShape: 0 round, 1 cross flare, 2 diamond, 3 soft blob
export const starVert = /* glsl */ `
attribute float aSeed;
attribute float aSize;
uniform float uTime;
uniform float uDensity;
uniform float uOpacity;
varying float vTw;
varying float vVis;
void main(){
  vec4 mv = modelViewMatrix * vec4(position, 1.0);
  gl_Position = projectionMatrix * mv;
  float tw = 0.6 + 0.4 * sin(uTime * (1.0 + aSeed * 3.0) + aSeed * 40.0);
  vTw = tw;
  vVis = 1.0 - smoothstep(uDensity - 0.12, uDensity, aSeed);
  gl_PointSize = aSize * uOpacity * vVis * (130.0 / max(0.1, -mv.z)) * (0.7 + 0.5 * tw);
}
`;

export const starFrag = /* glsl */ `
uniform vec3 uColor;
uniform float uOpacity;
uniform float uStarShape;
varying float vTw;
varying float vVis;
void main(){
  vec2 uv = gl_PointCoord * 2.0 - 1.0;
  float d = length(uv);
  float mask;
  if (uStarShape < 0.5) {          // round
    mask = smoothstep(1.0, 0.0, d);
    mask *= mask;
  } else if (uStarShape < 1.5) {   // cross flare
    float core = smoothstep(0.40, 0.0, d);
    float cx = smoothstep(0.14, 0.0, abs(uv.x)) * smoothstep(1.0, 0.15, abs(uv.y));
    float cy = smoothstep(0.14, 0.0, abs(uv.y)) * smoothstep(1.0, 0.15, abs(uv.x));
    mask = core + (cx + cy) * 0.85;
  } else if (uStarShape < 2.5) {   // diamond
    mask = smoothstep(0.85, 0.0, abs(uv.x) + abs(uv.y));
  } else {                         // soft blob
    mask = smoothstep(1.0, 0.20, d) * 0.75;
  }
  float a = mask * uOpacity * vVis * vTw;
  gl_FragColor = vec4(uColor * (0.7 + 0.6 * vTw), a);
}
`;

// ---------------- Creatures (points) ----------------
// uMotion: 0 orbit, 1 rise, 2 fall, 3 wander, 4 flock, 5 firefly, 6 float, 7 wisp
// uShape:  0 spark, 1 soft, 2 dot, 3 diamond, 4 star, 5 flake, 6 firefly, 7 wisp, 8 seed
export const creatureVert = /* glsl */ `
attribute float aSeed;
attribute float aRadius;
attribute float aSpeed;
attribute float aPhase;
attribute float aIncl;
attribute float aSize;

uniform float uTime;
uniform float uMotion;
uniform float uPlanetR;
uniform float uSpread;
uniform float uSize;
uniform float uExcite;
uniform float uSpin;

varying float vSeed;
varying float vTw;
varying float vLife;
varying float vRot;
varying float vBlink;
varying float vPulse;

void main(){
  vec3 pos;
  float t = uTime;
  float life = 1.0;
  float r = aRadius * uSpread * 0.5;
  vBlink = 1.0;   // must be initialized: every branch reads these below
  vPulse = 1.0;

  if (uMotion < 0.5) {               // orbit
    float ang = aPhase + t * aSpeed * (0.6 + uExcite);
    pos = vec3(cos(ang) * r, 0.0, sin(ang) * r);
    float ci = cos(aIncl), si = sin(aIncl);
    pos = vec3(pos.x, -pos.z * si, pos.z * ci);
    pos.y += sin(t * 0.7 + aSeed * 6.28) * 0.15;
  } else if (uMotion < 1.5) {        // rise: embers with turbulent flicker
    life = fract(aSeed + t * aSpeed * 0.12);
    float ang = aPhase + t * 0.25;
    float rr = r * (0.25 + 0.85 * life);
    pos = vec3(cos(ang) * rr + sin(t * 2.0 + aSeed * 20.0) * 0.12 * life,
               uPlanetR * 0.85 + life * uSpread * 1.1,
               sin(ang) * rr + cos(t * 1.7 + aSeed * 16.0) * 0.12 * life);
  } else if (uMotion < 2.5) {        // fall: ash drifting down with sway
    life = 1.0 - fract(aSeed + t * aSpeed * 0.10);
    float ang = aPhase + t * 0.2;
    float rr = r * (0.4 + 0.6 * (1.0 - life));
    pos = vec3(cos(ang) * rr + sin(t * 0.8 + aSeed * 12.0) * 0.20,
               uPlanetR * 2.0 - (1.0 - life) * uSpread * 1.2,
               sin(ang) * rr + cos(t * 0.7 + aSeed * 9.0) * 0.20);
  } else if (uMotion < 3.5) {        // wander: drifting plankton, slow pulse
    float ang = aPhase + t * aSpeed * 0.4;
    float rad = r * (0.7 + 0.3 * sin(t * 0.5 + aSeed * 9.0));
    pos = vec3(cos(ang) * rad,
               sin(t * 0.6 + aSeed * 12.0) * r * 0.5,
               sin(ang) * rad);
    pos += vec3(sin(t * 1.3 + aSeed * 20.0), cos(t * 1.1 + aSeed * 15.0), sin(t * 0.9 + aSeed * 25.0)) * 0.25;
    vPulse = 0.65 + 0.35 * sin(t * 1.4 + aSeed * 18.0);
  } else if (uMotion < 4.5) {        // flock
    float ang = aPhase + t * aSpeed * (0.8 + uExcite);
    float rad = r * (0.85 + 0.15 * sin(t * 0.8 + aSeed * 5.0));
    pos = vec3(cos(ang) * rad,
               sin(ang * 2.0 + aSeed * 6.0) * r * 0.35,
               sin(ang) * rad);
    float ci = cos(aIncl), si = sin(aIncl);
    pos = vec3(pos.x, -pos.z * si, pos.z * ci);
  } else if (uMotion < 5.5) {        // firefly: hovering near the surface, blinking
    float ang = aPhase + t * aSpeed * 0.5;
    float rr = uPlanetR * (1.12 + 0.18 * sin(t * 0.4 + aSeed * 8.0));
    pos = vec3(cos(ang) * rr,
               sin(t * 0.5 + aSeed * 11.0) * uPlanetR * 0.75,
               sin(ang) * rr);
    float bl = sin(t * (1.2 + aSeed * 1.8) + aSeed * 40.0);
    vBlink = pow(max(bl, 0.0), 3.0);
  } else if (uMotion < 6.5) {        // float: pollen rising on warm air
    life = fract(aSeed + t * aSpeed * 0.06);
    float ang = aPhase + t * 0.12;
    float rr = r * (0.5 + 0.7 * life);
    pos = vec3(cos(ang) * rr + sin(t * 0.7 + aSeed * 9.0) * 0.30,
               uPlanetR * 0.6 + life * uSpread * 1.3,
               sin(ang) * rr + cos(t * 0.6 + aSeed * 7.0) * 0.30);
    vPulse = 0.7 + 0.3 * sin(t * 1.5 + aSeed * 20.0);
  } else {                            // wisp: high sweeping arcs of light
    float ang = aPhase + t * aSpeed * 0.35;
    float rr = r * 1.15;
    pos = vec3(cos(ang) * rr,
               uPlanetR * (0.9 + 0.5 * sin(ang * 2.0 + aSeed * 4.0)),
               sin(ang) * rr);
    pos += vec3(sin(t * 0.5 + aSeed * 12.0), 0.0, cos(t * 0.4 + aSeed * 9.0)) * 0.30;
    vPulse = 0.6 + 0.4 * sin(t * 0.9 + aSeed * 15.0);
  }

  vSeed = aSeed;
  vLife = life;
  vTw = 0.6 + 0.4 * sin(t * (2.0 + aSeed * 4.0) + aSeed * 30.0);
  vRot = aSeed * 6.2831 + t * uSpin * (0.6 + aSpeed);

  vec4 mv = modelViewMatrix * vec4(pos, 1.0);
  gl_Position = projectionMatrix * mv;
  gl_PointSize = uSize * aSize * (7.0 / max(0.1, -mv.z)) * (0.6 + 0.6 * vTw);
}
`;

export const creatureFrag = /* glsl */ `
uniform vec3  uColorA;
uniform vec3  uColorB;
uniform float uOpacity;
uniform float uShape;
varying float vSeed;
varying float vTw;
varying float vLife;
varying float vRot;
varying float vBlink;
varying float vPulse;

void main(){
  vec2 uv = gl_PointCoord * 2.0 - 1.0;
  float c = cos(vRot), s = sin(vRot);
  vec2 ruv = vec2(uv.x * c - uv.y * s, uv.x * s + uv.y * c);
  float d = length(uv);
  float ang = atan(ruv.y, ruv.x);
  float mask = 0.0;

  if (uShape < 0.5) {                 // spark
    mask = smoothstep(1.0, 0.0, d);
    mask += (smoothstep(0.45, 0.0, abs(ruv.x)) + smoothstep(0.45, 0.0, abs(ruv.y))) * 0.35 * smoothstep(1.0, 0.2, d);
  } else if (uShape < 1.5) {          // soft blob
    mask = smoothstep(1.0, 0.15, d);
  } else if (uShape < 2.5) {          // dot
    mask = smoothstep(0.55, 0.0, d);
  } else if (uShape < 3.5) {          // diamond
    mask = smoothstep(0.9, 0.0, abs(ruv.x) + abs(ruv.y));
  } else if (uShape < 4.5) {          // star
    float star = 0.45 + 0.55 * cos(ang * 4.0);
    mask = smoothstep(star, star * 0.25, d);
  } else if (uShape < 5.5) {          // flake
    mask = smoothstep(1.0, 0.0, d) * (0.55 + 0.45 * cos(ang * 6.0));
  } else if (uShape < 6.5) {          // firefly: hot core + wide halo
    mask = smoothstep(0.30, 0.0, d) * 1.35 + smoothstep(0.90, 0.25, d) * 0.30;
  } else if (uShape < 7.5) {          // wisp: wavy stroke of light
    float w = abs(ruv.y - sin(ruv.x * 3.5) * 0.28);
    mask = smoothstep(0.16, 0.02, w) * smoothstep(1.0, 0.45, abs(ruv.x));
    mask += smoothstep(0.5, 0.0, w) * 0.4 * smoothstep(0.9, 0.3, abs(ruv.x));
  } else {                             // seed: core + four spokes
    float core = smoothstep(0.26, 0.0, d);
    float spokes = (smoothstep(0.10, 0.0, abs(ruv.x)) + smoothstep(0.10, 0.0, abs(ruv.y)))
                 * smoothstep(0.90, 0.30, d) * 0.75;
    mask = core + spokes;
  }

  mask = clamp(mask, 0.0, 1.6);
  vec3 col = mix(uColorA, uColorB, vSeed);
  float a = mask * uOpacity * vLife * vBlink * vPulse * (0.6 + 0.5 * vTw);
  gl_FragColor = vec4(col * (0.8 + 0.7 * vTw), a);
}
`;

// ---------------- Fauna (instanced, per-dream creatures) ----------------
export const faunaVert = /* glsl */ `
attribute float aPhase;
attribute float aAmp;

uniform float uTime;
uniform float uFlap;   // wing-fold amount (birds / moths)
uniform float uPulse;  // bell pulse amount (jellyfish)

varying vec3 vN;
varying vec3 vWP;
varying float vAmp;

void main(){
  vec3 p = position;

  if (uFlap > 0.001) {                // fold the wings around the body
    float flap = sin(uTime * 7.0 + aPhase) * uFlap * aAmp;
    p.y += abs(p.x) * flap * 0.9;
    p.x *= 1.0 - abs(flap) * 0.18;
  }
  if (uPulse > 0.001) {               // jellyfish bell contraction
    float pu = sin(uTime * 2.2 + aPhase) * uPulse * aAmp;
    p.y *= 1.0 + pu * 0.24;
    p.xz *= 1.0 - pu * 0.15;
  }

  vec4 wp = vec4(p, 1.0);
  vec3 n = normal;
  #ifdef USE_INSTANCING
    wp = instanceMatrix * wp;
    n = mat3(instanceMatrix) * n;
  #endif
  wp = modelMatrix * wp;
  vWP = wp.xyz;
  vN = normalize(mat3(modelMatrix) * n);
  vAmp = aAmp;
  gl_Position = projectionMatrix * viewMatrix * wp;
}
`;

export const faunaFrag = /* glsl */ `
uniform vec3  uColorA;
uniform vec3  uColorB;
uniform float uOpacity;
uniform float uTime;
uniform float uGlow;

varying vec3 vN;
varying vec3 vWP;
varying float vAmp;

void main(){
  vec3 V = normalize(cameraPosition - vWP);
  vec3 N = normalize(vN);
  float fres = pow(1.0 - abs(dot(N, V)), 1.8);
  float breathe = 0.85 + 0.15 * sin(uTime * 1.7 + vWP.y * 3.0 + vAmp * 20.0);
  vec3 col = mix(uColorA * 0.30, uColorB, fres) * breathe * uGlow;
  float a = uOpacity * (0.16 + fres * 1.05);
  gl_FragColor = vec4(col * (0.55 + fres), a);
}
`;