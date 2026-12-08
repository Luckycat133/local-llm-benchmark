// Each dream is a complete world: surface, sky, creatures, and sound.
// motion: 0 orbit, 1 rise, 2 fall, 3 wander, 4 flock
// shape:  0 spark, 1 soft, 2 dot, 3 diamond, 4 star, 5 flake

export const DREAMS = [
  {
    id: 'embers', name: '余烬', line: '灰烬之下，仍有未熄的心跳。',
    surface: { low: '#1c0602', mid: '#6e1a06', high: '#ffb15e', glow: '#ff5a1f', noiseScale: 2.4, amp: 0.18, glowAmt: 1.0 },
    sky: { top: '#050208', bottom: '#180404', nebA: '#2a0a0a', nebB: '#140602', star: '#ffbe8a', density: 0.55 },
    atmo: '#ff4d00',
    creature: { motion: 1, shape: 0, colorA: '#ffb066', colorB: '#ff5a1f', count: 260, size: 9, spread: 2.2 },
    fauna: null,
    audio: { root: 55, scale: [0, 3, 5, 7, 10], wave: 'sawtooth', tempo: 0.62, drone: [55, 110, 164.8], filter: 480 },
    ui: '#ff7a3a',
  },
  {
    id: 'abyss', name: '深蓝', line: '光沉下去的地方，有温柔在游动。',
    surface: { low: '#02141c', mid: '#063a4a', high: '#35d0c0', glow: '#19e3c2', noiseScale: 1.8, amp: 0.10, glowAmt: 0.9 },
    sky: { top: '#010409', bottom: '#02121a', nebA: '#04222c', nebB: '#010a12', star: '#9fe8ff', density: 0.4 },
    atmo: '#12d3c4',
    creature: { motion: 3, shape: 1, colorA: '#7ff3e6', colorB: '#19e3c2', count: 200, size: 12, spread: 2.4 },
    fauna: 'jelly',
    audio: { root: 65.4, scale: [0, 2, 3, 7, 8], wave: 'sine', tempo: 0.42, drone: [65.4, 98, 130.8], filter: 340 },
    ui: '#35e0cf',
  },
  {
    id: 'moss', name: '苔原', line: '每一粒孢子，都记得春天的方向。',
    surface: { low: '#0a1a08', mid: '#1e4a1a', high: '#a8e05a', glow: '#7dff5a', noiseScale: 3.0, amp: 0.14, glowAmt: 0.85 },
    sky: { top: '#020603', bottom: '#0a1606', nebA: '#0a2a0a', nebB: '#06140a', star: '#d8ffb0', density: 0.5 },
    atmo: '#6fe04a',
    creature: { motion: 3, shape: 2, colorA: '#d6ff8a', colorB: '#8aff5a', count: 240, size: 7, spread: 2.3 },
    fauna: 'moth',
    audio: { root: 73.4, scale: [0, 2, 4, 7, 9], wave: 'triangle', tempo: 0.5, drone: [73.4, 110, 146.8], filter: 620 },
    ui: '#9be05a',
  },
  {
    id: 'crystal', name: '晶簇', line: '每一道棱，都折着一段没说完的话。',
    surface: { low: '#0a0420', mid: '#2a1a5e', high: '#9ad0ff', glow: '#6a8aff', noiseScale: 4.0, amp: 0.22, glowAmt: 1.1 },
    sky: { top: '#030109', bottom: '#0a0418', nebA: '#1a0a3a', nebB: '#06021c', star: '#cfe0ff', density: 0.6 },
    atmo: '#7a6aff',
    creature: { motion: 0, shape: 3, colorA: '#b0c8ff', colorB: '#7a8aff', count: 180, size: 10, spread: 2.1 },
    fauna: 'crystal',
    audio: { root: 82.4, scale: [0, 2, 5, 7, 10], wave: 'sine', tempo: 0.36, drone: [82.4, 123.5, 164.8], filter: 900 },
    ui: '#9a8aff',
  },
  {
    id: 'stardust', name: '星尘', line: '它们排成队，去把黑夜缝亮。',
    surface: { low: '#0a0a1a', mid: '#2a2a4a', high: '#e8e8ff', glow: '#aab4ff', noiseScale: 2.0, amp: 0.12, glowAmt: 0.9 },
    sky: { top: '#020208', bottom: '#0a0a1c', nebA: '#1a1a3c', nebB: '#0a0a24', star: '#ffffff', density: 0.85 },
    atmo: '#8a9aff',
    creature: { motion: 4, shape: 4, colorA: '#ffffff', colorB: '#aab4ff', count: 220, size: 9, spread: 2.5 },
    fauna: 'bird',
    audio: { root: 98, scale: [0, 2, 4, 7, 9], wave: 'triangle', tempo: 0.46, drone: [98, 147, 196], filter: 820 },
    ui: '#aab4ff',
  },
  {
    id: 'ash', name: '灰雪', line: '落下来的，都是曾经烧亮的东西。',
    surface: { low: '#101012', mid: '#3a3a3e', high: '#d8d8d8', glow: '#9a9aa0', noiseScale: 2.6, amp: 0.15, glowAmt: 0.6 },
    sky: { top: '#050506', bottom: '#101013', nebA: '#1a1a1e', nebB: '#0a0a0c', star: '#cfcfd4', density: 0.35 },
    atmo: '#8a8a92',
    creature: { motion: 2, shape: 5, colorA: '#cfcfd4', colorB: '#8a8a92', count: 300, size: 8, spread: 2.6 },
    fauna: null,
    audio: { root: 49, scale: [0, 3, 5, 7, 10], wave: 'sine', tempo: 0.3, drone: [49, 73.4, 98], filter: 300 },
    ui: '#b8b8c0',
  },
  {
    id: 'aurora', name: '极光', line: '夜空学会了跳舞，地面跟着发抖。',
    surface: { low: '#041a2a', mid: '#0a4a4a', high: '#8affd8', glow: '#4affc0', noiseScale: 2.2, amp: 0.13, glowAmt: 1.0 },
    sky: { top: '#020210', bottom: '#04161c', nebA: '#0a3a3a', nebB: '#2a0a3a', star: '#d0ffe8', density: 0.5 },
    atmo: '#4affc0',
    creature: { motion: 3, shape: 1, colorA: '#8affd8', colorB: '#c08aff', count: 220, size: 11, spread: 2.4 },
    fauna: 'jelly',
    audio: { root: 61.7, scale: [0, 2, 3, 7, 10], wave: 'sine', tempo: 0.4, drone: [61.7, 92.5, 123.5], filter: 700 },
    ui: '#6affc8',
  },
  {
    id: 'gold', name: '金忆', line: '所有暖色的东西，都是回不去的。',
    surface: { low: '#1a0e02', mid: '#6e4a1a', high: '#ffd88a', glow: '#ffb84a', noiseScale: 2.8, amp: 0.16, glowAmt: 0.95 },
    sky: { top: '#0a0602', bottom: '#1a0f04', nebA: '#2a1a06', nebB: '#140a02', star: '#ffe8b0', density: 0.45 },
    atmo: '#ffb040',
    creature: { motion: 3, shape: 2, colorA: '#ffd88a', colorB: '#ffb84a', count: 200, size: 8, spread: 2.3 },
    fauna: 'moth',
    audio: { root: 87.3, scale: [0, 2, 4, 7, 9], wave: 'triangle', tempo: 0.52, drone: [87.3, 130.8, 174.6], filter: 760 },
    ui: '#ffca6a',
  },
];

export function pickDream(excludeId) {
  const pool = DREAMS.filter((d) => d.id !== excludeId);
  return pool[Math.floor(Math.random() * pool.length)];
}

export function pickChoices(currentId, n = 3) {
  const pool = DREAMS.filter((d) => d.id !== currentId);
  const out = [];
  const copy = pool.slice();
  while (out.length < n && copy.length) {
    const i = Math.floor(Math.random() * copy.length);
    out.push(copy.splice(i, 1)[0]);
  }
  return out;
}