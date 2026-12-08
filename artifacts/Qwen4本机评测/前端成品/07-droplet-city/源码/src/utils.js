import * as THREE from 'three'

/* ---------- math ---------- */
export const clamp = (v, a, b) => Math.min(b, Math.max(a, v))
export const lerp = (a, b, t) => a + (b - a) * t
export const smoothstep = (e0, e1, x) => {
  const t = clamp((x - e0) / (e1 - e0), 0, 1)
  return t * t * (3 - 2 * t)
}
/* frame-rate independent exponential approach */
export const damp = (cur, target, lambda, dt) =>
  lerp(cur, target, 1 - Math.exp(-lambda * dt))

/* deterministic RNG so the city layout is stable across reloads */
export function mulberry32(seed) {
  let a = seed >>> 0
  return function () {
    a |= 0; a = (a + 0x6d2b79f5) | 0
    let t = Math.imul(a ^ (a >>> 15), 1 | a)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

/* ---------- canvas texture helpers ---------- */
function canvas2d(w, h) {
  const c = document.createElement('canvas')
  c.width = w; c.height = h
  return [c, c.getContext('2d')]
}

function texFrom(canvas, repeatX = 1, repeatY = 1) {
  const t = new THREE.CanvasTexture(canvas)
  t.colorSpace = THREE.SRGBColorSpace
  t.wrapS = t.wrapT = THREE.RepeatWrapping
  t.repeat.set(repeatX, repeatY)
  t.anisotropy = 4
  return t
}

/**
 * Facade + emissive-window texture pair.
 * facade: base CSS color; window hues picked randomly among `litHues`.
 */
export function makeFacadeTextures(rng, facade, litHues, cols = 6, rows = 14) {
  const W = 96, H = 224
  const [cA, gA] = canvas2d(W, H)   // albedo map
  const [cB, gB] = canvas2d(W, H)   // emissive map (windows only)

  gA.fillStyle = facade
  gA.fillRect(0, 0, W, H)
  gB.fillStyle = '#000'
  gB.fillRect(0, 0, W, H)

  const cw = W / cols, ch = H / rows
  const pad = Math.min(cw, ch) * 0.22
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const x = c * cw + pad * 0.5, y = r * ch + pad * 0.5
      const w = cw - pad, h = ch - pad
      const lit = rng() < 0.55
      if (lit) {
        const hue = litHues[(rng() * litHues.length) | 0]
        gA.fillStyle = '#10151f'
        gA.fillRect(x, y, w, h)
        gB.fillStyle = hue
        gB.globalAlpha = 0.55 + rng() * 0.45
        gB.fillRect(x, y, w, h)
        gB.globalAlpha = 1
      } else {
        gA.fillStyle = 'rgba(8,12,20,0.85)'
        gA.fillRect(x, y, w, h)
      }
    }
  }
  return { map: texFrom(cA), emissiveMap: texFrom(cB) }
}

/** soft radial glow sprite texture */
export function makeGlowTexture(inner = 'rgba(255,255,255,1)', outer = 'rgba(255,255,255,0)') {
  const [c, g] = canvas2d(128, 128)
  const grad = g.createRadialGradient(64, 64, 0, 64, 64, 64)
  grad.addColorStop(0, inner)
  grad.addColorStop(0.35, inner.replace(/[\d.]+\)$/, '0.55)'))
  grad.addColorStop(1, outer)
  g.fillStyle = grad
  g.fillRect(0, 0, 128, 128)
  const t = new THREE.CanvasTexture(c)
  t.colorSpace = THREE.SRGBColorSpace
  return t
}

/** puffy cloud sprite (alpha noise blobs) */
export function makeCloudTexture(rng) {
  const [c, g] = canvas2d(256, 128)
  g.clearRect(0, 0, 256, 128)
  for (let i = 0; i < 26; i++) {
    const x = 40 + rng() * 176
    const y = 44 + rng() * 44
    const r = 16 + rng() * 34
    const grad = g.createRadialGradient(x, y, 0, x, y, r)
    grad.addColorStop(0, 'rgba(255,255,255,0.5)')
    grad.addColorStop(1, 'rgba(255,255,255,0)')
    g.fillStyle = grad
    g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); g.fill()
  }
  const t = new THREE.CanvasTexture(c)
  t.colorSpace = THREE.SRGBColorSpace
  return t
}

/** dry-earth ground texture with patches */
export function makeGroundTexture(rng) {
  const [c, g] = canvas2d(512, 512)
  g.fillStyle = '#7d6547'
  g.fillRect(0, 0, 512, 512)
  const patchColors = ['#8a7150', '#6e5a40', '#94805f', '#5f4f3a', '#79694f']
  for (let i = 0; i < 340; i++) {
    const x = rng() * 512, y = rng() * 512
    const r = 6 + rng() * 42
    g.fillStyle = patchColors[(rng() * patchColors.length) | 0]
    g.globalAlpha = 0.25 + rng() * 0.4
    g.beginPath(); g.ellipse(x, y, r, r * (0.5 + rng() * 0.8), rng() * Math.PI, 0, Math.PI * 2); g.fill()
  }
  /* cracks */
  g.globalAlpha = 0.35; g.strokeStyle = '#4c3d2c'; g.lineWidth = 1.4
  for (let i = 0; i < 26; i++) {
    g.beginPath()
    let x = rng() * 512, y = rng() * 512
    g.moveTo(x, y)
    for (let s = 0; s < 5; s++) {
      x += (rng() - 0.5) * 90; y += (rng() - 0.5) * 90
      g.lineTo(x, y)
    }
    g.stroke()
  }
  g.globalAlpha = 1
  return texFrom(c)
}

/** small round soft particle (rain splash dot / snow / dust) */
export function makeDotTexture() {
  const [c, g] = canvas2d(64, 64)
  const grad = g.createRadialGradient(32, 32, 0, 32, 32, 32)
  grad.addColorStop(0, 'rgba(255,255,255,1)')
  grad.addColorStop(0.5, 'rgba(255,255,255,0.6)')
  grad.addColorStop(1, 'rgba(255,255,255,0)')
  g.fillStyle = grad
  g.fillRect(0, 0, 64, 64)
  const t = new THREE.CanvasTexture(c)
  t.colorSpace = THREE.SRGBColorSpace
  return t
}