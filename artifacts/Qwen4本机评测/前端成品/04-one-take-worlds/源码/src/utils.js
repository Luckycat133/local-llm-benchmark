import * as THREE from 'three'

export const clamp = (v, a, b) => Math.min(b, Math.max(a, v))
export const lerp = (a, b, t) => a + (b - a) * t
export const smoothstep = (e0, e1, x) => {
  const t = clamp((x - e0) / (e1 - e0), 0, 1)
  return t * t * (3 - 2 * t)
}
// frame-rate independent exponential smoothing
export const damp = (cur, tgt, lambda, dt) => lerp(cur, tgt, 1 - Math.exp(-lambda * dt))

// deterministic pseudo-random from a number
export const hash1 = (n) => {
  const s = Math.sin(n * 127.1 + 311.7) * 43758.5453
  return s - Math.floor(s)
}

// seeded RNG (mulberry32)
export function mulberry32(seed) {
  let a = seed >>> 0
  return function () {
    a |= 0; a = (a + 0x6d2b79f5) | 0
    let t = Math.imul(a ^ (a >>> 15), 1 | a)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

const _c = new THREE.Color()
const _c2 = new THREE.Color()
// weighted blend of hex colors into `out`
export function blendColors(out, entries, weights) {
  out.setRGB(0, 0, 0)
  let sum = 0
  for (let i = 0; i < entries.length; i++) {
    const w = weights[i]
    if (w <= 0.0001) continue
    _c.set(entries[i])
    _c2.setRGB(_c.r * w, _c.g * w, _c.b * w)
    out.add(_c2)
    sum += w
  }
  if (sum > 0) out.multiplyScalar(1 / sum)
  return out
}

export function canvasTexture(w, h, draw) {
  const cv = document.createElement('canvas')
  cv.width = w; cv.height = h
  draw(cv.getContext('2d'), w, h)
  const tex = new THREE.CanvasTexture(cv)
  tex.colorSpace = THREE.SRGBColorSpace
  tex.anisotropy = 2
  return tex
}

// soft radial glow sprite texture
export function radialTexture(rgb = '255,255,255', size = 128, hard = 0.0) {
  return canvasTexture(size, size, (ctx, w, h) => {
    const g = ctx.createRadialGradient(w / 2, h / 2, w * hard * 0.5, w / 2, h / 2, w / 2)
    g.addColorStop(0, `rgba(${rgb},1)`)
    g.addColorStop(0.35, `rgba(${rgb},0.55)`)
    g.addColorStop(1, `rgba(${rgb},0)`)
    ctx.fillStyle = g
    ctx.fillRect(0, 0, w, h)
  })
}

// vertical gradient texture, stops = [[0,'#000'],[1,'#fff']]
export function gradientTexture(stops, w = 8, h = 256) {
  return canvasTexture(w, h, (ctx) => {
    const g = ctx.createLinearGradient(0, 0, 0, h)
    for (const [o, c] of stops) g.addColorStop(o, c)
    ctx.fillStyle = g
    ctx.fillRect(0, 0, w, h)
  })
}

// lit-window grid for cyberpunk towers (used as emissive map)
export function windowTexture(rng, tint = '#9be8ff') {
  return canvasTexture(64, 128, (ctx, w, h) => {
    ctx.fillStyle = '#000'
    ctx.fillRect(0, 0, w, h)
    const cols = 6, rows = 16
    const cw = w / cols, ch = h / rows
    for (let i = 0; i < cols; i++) {
      for (let j = 0; j < rows; j++) {
        const r = rng()
        if (r < 0.42) continue
        const warm = rng() < 0.3
        ctx.fillStyle = warm ? '#ffca7a' : tint
        ctx.globalAlpha = 0.35 + rng() * 0.65
        ctx.fillRect(i * cw + cw * 0.18, j * ch + ch * 0.22, cw * 0.64, ch * 0.5)
      }
    }
    ctx.globalAlpha = 1
  })
}

// streak texture for rain / comet points
export function streakTexture() {
  return canvasTexture(16, 64, (ctx, w, h) => {
    const g = ctx.createLinearGradient(0, 0, 0, h)
    g.addColorStop(0, 'rgba(255,255,255,0)')
    g.addColorStop(0.5, 'rgba(255,255,255,0.9)')
    g.addColorStop(1, 'rgba(255,255,255,0)')
    ctx.fillStyle = g
    ctx.fillRect(w / 2 - 2, 0, 4, h)
  })
}

// banded planet texture
export function planetTexture(base = '#3b2d6e', band = '#8f7ad6', accent = '#e8b3ff') {
  return canvasTexture(256, 128, (ctx, w, h) => {
    const g = ctx.createLinearGradient(0, 0, 0, h)
    g.addColorStop(0, base); g.addColorStop(0.5, band); g.addColorStop(1, base)
    ctx.fillStyle = g
    ctx.fillRect(0, 0, w, h)
    const rng = mulberry32(7)
    for (let i = 0; i < 26; i++) {
      ctx.globalAlpha = 0.06 + rng() * 0.16
      ctx.fillStyle = rng() < 0.5 ? accent : '#120b2e'
      const y = rng() * h
      ctx.fillRect(0, y, w, 2 + rng() * 9)
    }
    ctx.globalAlpha = 1
  })
}