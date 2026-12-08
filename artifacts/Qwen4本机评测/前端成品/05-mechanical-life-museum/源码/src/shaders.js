// 会呼吸的建筑材质、传送门漩涡、馆外虚空天球。
import * as THREE from 'three';

export const timeUniform = { value: 0 };

// 在标准 PBR 材质上注入顶点位移，让墙与地面像活物一样起伏。
export function livingMaterial(color, opts = {}) {
  const {
    ripple = 0.07, freq = 0.33, metalness = 0.75, roughness = 0.5,
    emissive = 0x000000, emissiveIntensity = 1, flatShading = false,
  } = opts;
  const mat = new THREE.MeshStandardMaterial({
    color, metalness, roughness, emissive, emissiveIntensity, flatShading,
  });
  mat.onBeforeCompile = (shader) => {
    shader.uniforms.uTime = timeUniform;
    shader.uniforms.uAmp = { value: ripple };
    shader.uniforms.uFreq = { value: freq };
    shader.vertexShader =
      'uniform float uTime;\nuniform float uAmp;\nuniform float uFreq;\n' + shader.vertexShader;
    shader.vertexShader = shader.vertexShader.replace(
      '#include <begin_vertex>',
      `#include <begin_vertex>
       float wA = sin(position.x * uFreq + uTime * 0.7) * cos(position.z * uFreq * 0.83 + uTime * 0.53);
       float wB = sin((position.x + position.y) * uFreq * 0.6 - uTime * 0.41);
       transformed += normal * (wA * 0.7 + wB * 0.3) * uAmp;
       transformed.y += sin(position.x * 0.21 + uTime * 0.31) * cos(position.z * 0.19 - uTime * 0.23) * uAmp * 0.5;`
    );
  };
  return mat;
}

// 门内的漩涡：极坐标条带 + 径向衰减，加色混合。
export function portalMaterial(colorA, colorB) {
  return new THREE.ShaderMaterial({
    uniforms: {
      uTime: timeUniform,
      uA: { value: new THREE.Color(colorA) },
      uB: { value: new THREE.Color(colorB) },
      uPower: { value: 1.0 },
    },
    vertexShader: `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }`,
    fragmentShader: `
      uniform float uTime; uniform vec3 uA; uniform vec3 uB; uniform float uPower;
      varying vec2 vUv;
      void main() {
        vec2 p = vUv * 2.0 - 1.0;
        float r = length(p);
        if (r > 1.0) discard;
        float a = atan(p.y, p.x);
        float s1 = sin(a * 3.0 + r * 9.0 - uTime * 2.2);
        float s2 = sin(a * 5.0 - r * 13.0 + uTime * 1.4);
        float s = 0.5 + 0.5 * s1 * s2;
        float core = smoothstep(0.55, 0.0, r);
        float ring = smoothstep(1.0, 0.55, r) * smoothstep(0.3, 0.55, r);
        vec3 col = mix(uA, uB, s) * (0.6 + s * 0.8);
        col += uB * core * 1.4;
        col += uA * ring * 0.8;
        float alpha = smoothstep(1.0, 0.86, r) * (0.55 + 0.45 * s) * uPower;
        gl_FragColor = vec4(col * uPower, alpha);
      }`,
    transparent: true, depthWrite: false, side: THREE.DoubleSide,
    blending: THREE.AdditiveBlending,
  });
}

// 馆外虚空：巨大内翻球体，缓慢流动的星云渐变。
export function voidSky() {
  const mat = new THREE.ShaderMaterial({
    uniforms: {
      uTime: timeUniform,
      uTop: { value: new THREE.Color(0x2a1c10) },
      uBottom: { value: new THREE.Color(0x0a0705) },
      uBand: { value: new THREE.Color(0xc98f3d) },
    },
    vertexShader: `
      varying vec3 vPos;
      void main() {
        vPos = position;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }`,
    fragmentShader: `
      uniform float uTime; uniform vec3 uTop; uniform vec3 uBottom; uniform vec3 uBand;
      varying vec3 vPos;
      float hash(vec3 p){ return fract(sin(dot(p, vec3(12.9898,78.233,45.164))) * 43758.5453); }
      void main() {
        vec3 d = normalize(vPos);
        float h = d.y * 0.5 + 0.5;
        vec3 col = mix(uBottom, uTop, pow(h, 1.4));
        float neb = sin(d.x * 3.1 + uTime * 0.05) * sin(d.z * 2.7 - uTime * 0.04)
                  + sin(d.y * 4.3 + uTime * 0.03) * 0.5;
        col += uBand * smoothstep(0.4, 1.2, neb) * 0.07;
        float star = step(0.9985, hash(floor(d * 340.0)));
        col += vec3(star) * (0.5 + 0.5 * sin(uTime * 2.0 + hash(d) * 30.0)) * 0.8;
        gl_FragColor = vec4(col, 1.0);
      }`,
    side: THREE.BackSide, depthWrite: false, fog: false,
  });
  const mesh = new THREE.Mesh(new THREE.SphereGeometry(160, 32, 24), mat);
  mesh.frustumCulled = false;
  return mesh;
}

// 径向光晕纹理：让粒子/光尘的 sprite 没有硬边。
export function glowTexture() {
  const cv = document.createElement('canvas');
  cv.width = cv.height = 128;
  const g = cv.getContext('2d');
  const grad = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  grad.addColorStop(0, 'rgba(255,255,255,1)');
  grad.addColorStop(0.35, 'rgba(255,255,255,0.45)');
  grad.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = grad;
  g.fillRect(0, 0, 128, 128);
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

// 文字标签（门楣、展签）：Canvas 纹理。
export function labelTexture(text, sub = '') {
  const cv = document.createElement('canvas');
  cv.width = 512; cv.height = 128;
  const g = cv.getContext('2d');
  g.clearRect(0, 0, 512, 128);
  g.font = '600 52px "Songti SC","Noto Serif SC",serif';
  g.textAlign = 'center'; g.textBaseline = 'middle';
  g.fillStyle = '#f0d9a8';
  g.shadowColor = 'rgba(255,190,100,0.6)'; g.shadowBlur = 18;
  g.fillText(text, 256, sub ? 48 : 64);
  if (sub) {
    g.font = '400 22px system-ui,sans-serif';
    g.fillStyle = 'rgba(240,217,168,0.55)';
    g.shadowBlur = 8;
    g.fillText(sub, 256, 96);
  }
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  return tex;
}