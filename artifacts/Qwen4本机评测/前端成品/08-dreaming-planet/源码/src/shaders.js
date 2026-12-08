// Shared GLSL: simplex noise + fbm, then planet / atmosphere / sky / stars / creature shaders.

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
`;

// ---------------- Planet ----------------
export const planetVert = /* glsl */ `
uniform float uTime;
uniform float uAmp;
uniform float uRadius;
uniform float uNoiseScale;
uniform float uSeed;
uniform vec3  uTouchDir;
uniform float uTouchStrength;

varying float vHeight;
varying vec3  vNormal;
varying vec3  vWorldPos;

${NOISE}

float heightAt(vec3 dir){
  float base  = fbm(dir * uNoiseScale + uSeed);
  float ridge = 1.0 - abs(snoise(dir * uNoiseScale * 1.9 + uSeed + 13.7));
  float h = base * 0.62 + (ridge - 0.5) * 0.55;
  float td = distance(dir, uTouchDir);
  h += uTouchStrength * 0.22 * sin(td * 16.0 - uTime * 4.0) * exp(-td * 4.0);
  return h;
}

void main(){
  vec3 n = normalize(position);
  float h0 = heightAt(n);

  vec3 up = abs(n.y) < 0.99 ? vec3(0.0,1.0,0.0) : vec3(1.0,0.0,0.0);
  vec3 t1 = normalize(cross(n, up));
  vec3 t2 = normalize(cross(n, t1));
  float eps = 0.015;
  vec3 pA = normalize(n + t1 * eps);
  vec3 pB = normalize(n + t2 * eps);
  float hA = heightAt(pA);
  float hB = heightAt(pB);

  vec3 P0 = n  * uRadius * (1.0 + h0 * uAmp);
  vec3 PA = pA * uRadius * (1.0 + hA * uAmp);
  vec3 PB = pB * uRadius * (1.0 + hB * uAmp);
  vec3 nrm = normalize(cross(PA - P0, PB - P0));
  if(dot(nrm, n) < 0.0) nrm = -nrm;

  vHeight = h0;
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

varying float vHeight;
varying vec3  vNormal;
varying vec3  vWorldPos;

void main(){
  float h = clamp(vHeight * 0.8 + 0.5, 0.0, 1.0);
  vec3 col = mix(uLow, uMid, smoothstep(0.05, 0.5, h));
  col = mix(col, uHigh, smoothstep(0.5, 0.9, h));

  vec3 L = normalize(vec3(0.55, 0.75, 0.5));
  float diff = max(dot(normalize(vNormal), L), 0.0);
  col *= 0.30 + 0.85 * diff;

  vec3 V = normalize(cameraPosition - vWorldPos);
  float fres = pow(1.0 - max(dot(normalize(vNormal), V), 0.0), 2.6);
  col += uGlow * fres * (0.55 * uGlowAmt);
  col += uGlow * smoothstep(0.78, 1.0, h) * 0.28 * uGlowAmt;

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
  float fres = pow(1.0 - abs(dot(normalize(vNormal), V)), 3.0);
  gl_FragColor = vec4(uColor, fres * uIntensity);
}
`;

// ---------------- Sky background ----------------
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
varying vec3 vDir;
${NOISE}
void main(){
  float t = clamp(vDir.y * 0.5 + 0.5, 0.0, 1.0);
  vec3 col = mix(uBottom, uTop, t);
  float n1 = fbm(vDir * 2.2 + vec3(uTime * 0.015, 0.0, uTime * 0.01));
  float n2 = fbm(vDir * 3.4 - vec3(0.0, uTime * 0.012, uTime * 0.02));
  col += uNebA * smoothstep(0.15, 0.95, n1) * 0.30;
  col += uNebB * smoothstep(0.25, 1.00, n2) * 0.22;
  gl_FragColor = vec4(col, 1.0);
}
`;

// ---------------- Stars ----------------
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
varying float vTw;
varying float vVis;
void main(){
  vec2 uv = gl_PointCoord * 2.0 - 1.0;
  float d = length(uv);
  float mask = smoothstep(1.0, 0.0, d);
  mask *= mask;
  float a = mask * uOpacity * vVis * vTw;
  gl_FragColor = vec4(uColor * (0.7 + 0.6 * vTw), a);
}
`;

// ---------------- Creatures (points) ----------------
export const creatureVert = /* glsl */ `
attribute float aSeed;
attribute float aRadius;
attribute float aSpeed;
attribute float aPhase;
attribute float aIncl;
attribute float aSize;

uniform float uTime;
uniform float uMotion;   // 0 orbit, 1 rise, 2 fall, 3 wander, 4 flock
uniform float uPlanetR;
uniform float uSpread;
uniform float uSize;
uniform float uExcite;

varying float vSeed;
varying float vTw;
varying float vLife;

void main(){
  vec3 pos;
  float t = uTime;
  float life = 1.0;
  float r = aRadius * uSpread * 0.5;

  if(uMotion < 0.5){            // orbit
    float ang = aPhase + t * aSpeed * (0.6 + uExcite);
    pos = vec3(cos(ang) * r, 0.0, sin(ang) * r);
    float ci = cos(aIncl), si = sin(aIncl);
    pos = vec3(pos.x, -pos.z * si, pos.z * ci);
    pos.y += sin(t * 0.7 + aSeed * 6.28) * 0.15;
  } else if(uMotion < 1.5){     // rise
    life = fract(aSeed + t * aSpeed * 0.12);
    float ang = aPhase + t * 0.25;
    float rr = r * (0.25 + 0.85 * life);
    pos = vec3(cos(ang) * rr, uPlanetR * 0.85 + life * uSpread * 1.1, sin(ang) * rr);
  } else if(uMotion < 2.5){     // fall
    life = 1.0 - fract(aSeed + t * aSpeed * 0.10);
    float ang = aPhase + t * 0.2;
    float rr = r * (0.4 + 0.6 * (1.0 - life));
    pos = vec3(cos(ang) * rr, uPlanetR * 2.0 - (1.0 - life) * uSpread * 1.2, sin(ang) * rr);
  } else if(uMotion < 3.5){     // wander
    float ang = aPhase + t * aSpeed * 0.4;
    float rad = r * (0.7 + 0.3 * sin(t * 0.5 + aSeed * 9.0));
    pos = vec3(cos(ang) * rad,
               sin(t * 0.6 + aSeed * 12.0) * r * 0.5,
               sin(ang) * rad);
    pos += vec3(sin(t * 1.3 + aSeed * 20.0), cos(t * 1.1 + aSeed * 15.0), sin(t * 0.9 + aSeed * 25.0)) * 0.25;
  } else {                      // flock
    float ang = aPhase + t * aSpeed * (0.8 + uExcite);
    float rad = r * (0.85 + 0.15 * sin(t * 0.8 + aSeed * 5.0));
    pos = vec3(cos(ang) * rad,
               sin(ang * 2.0 + aSeed * 6.0) * r * 0.35,
               sin(ang) * rad);
    float ci = cos(aIncl), si = sin(aIncl);
    pos = vec3(pos.x, -pos.z * si, pos.z * ci);
  }

  vSeed = aSeed;
  vLife = life;
  vTw = 0.6 + 0.4 * sin(t * (2.0 + aSeed * 4.0) + aSeed * 30.0);

  vec4 mv = modelViewMatrix * vec4(pos, 1.0);
  gl_Position = projectionMatrix * mv;
  gl_PointSize = uSize * aSize * (7.0 / max(0.1, -mv.z)) * (0.6 + 0.6 * vTw);
}
`;

export const creatureFrag = /* glsl */ `
uniform vec3  uColorA;
uniform vec3  uColorB;
uniform float uOpacity;
uniform float uShape;   // 0 spark,1 soft,2 dot,3 diamond,4 star,5 flake
varying float vSeed;
varying float vTw;
varying float vLife;

void main(){
  vec2 uv = gl_PointCoord * 2.0 - 1.0;
  float d = length(uv);
  float mask = 0.0;
  float ang = atan(uv.y, uv.x);

  if(uShape < 0.5){            // spark
    mask = smoothstep(1.0, 0.0, d);
    mask += (smoothstep(0.45, 0.0, abs(uv.x)) + smoothstep(0.45, 0.0, abs(uv.y))) * 0.35 * smoothstep(1.0, 0.2, d);
  } else if(uShape < 1.5){     // soft blob
    mask = smoothstep(1.0, 0.15, d);
  } else if(uShape < 2.5){     // dot
    mask = smoothstep(0.55, 0.0, d);
  } else if(uShape < 3.5){     // diamond
    mask = smoothstep(0.9, 0.0, abs(uv.x) + abs(uv.y));
  } else if(uShape < 4.5){     // star
    float star = 0.45 + 0.55 * cos(ang * 4.0);
    mask = smoothstep(star, star * 0.25, d);
  } else {                     // flake
    mask = smoothstep(1.0, 0.0, d) * (0.55 + 0.45 * cos(ang * 6.0));
  }

  mask = clamp(mask, 0.0, 1.6);
  vec3 col = mix(uColorA, uColorB, vSeed);
  float a = mask * uOpacity * vLife * (0.6 + 0.5 * vTw);
  gl_FragColor = vec4(col * (0.8 + 0.7 * vTw), a);
}
`;