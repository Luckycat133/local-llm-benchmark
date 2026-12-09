// Each dream is a complete world: surface, sky, creatures, fauna and sound.
// terrain: ridged|cracks|waves|mounds|facets|drifts|sheets|terraces
// sky:     nebula|aurora|milkyway|emberhaze|shafts|mist|prism|clouds|haze
// starShape: round|flare|diamond|soft
// motion:  orbit|rise|fall|wander|flock|firefly|float|wisp
// shape:   spark|soft|dot|diamond|star|flake|firefly|wisp|seed
// fauna:   jelly|moth|shard|swift|flake|spindle|seed|null

export const DREAMS = [
  {
    id: 'embers', name: '余烬', line: '灰烬之下，仍有未熄的心跳。',
    terrain: 'cracks',
    surface: { low: '#1c0602', mid: '#6e1a06', high: '#ffb15e', glow: '#ff5a1f', noiseScale: 2.4, amp: 0.18, glowAmt: 1.15 },
    sky: { type: 'emberhaze', top: '#050208', bottom: '#180404', nebA: '#3a0e06', nebB: '#1c0703', star: '#ffbe8a', density: 0.55, starShape: 'flare' },
    atmo: '#ff4d00',
    creature: { motion: 'rise', shape: 'spark', spin: 1.2, colorA: '#ffb066', colorB: '#ff3a08', count: 280, size: 9, spread: 2.2 },
    fauna: null,
    audio: {
      root: 55, scale: [0, 3, 5, 7, 10], wave: 'sawtooth', tempo: 0.62, drone: [55, 110, 164.8], filter: 480,
      dur: [0.7, 1.6], oct: 0, crackle: true,
      ambience: { type: 'lowpass', freq: 620, q: 0.9, gain: 0.10, lfoRate: 0.7, lfoDepth: 0.05 },
    },
    tags: { surface: '熔岩裂隙', sky: '余烬烟霭', creature: '升腾火星', sound: '火啸爆裂' },
    ui: '#ff7a3a',
  },
  {
    id: 'abyss', name: '深蓝', line: '光沉下去的地方，有温柔在游动。',
    terrain: 'waves',
    surface: { low: '#02141c', mid: '#063a4a', high: '#35d0c0', glow: '#19e3c2', noiseScale: 1.8, amp: 0.13, glowAmt: 0.9 },
    sky: { type: 'shafts', top: '#010409', bottom: '#02121a', nebA: '#06303c', nebB: '#021018', star: '#9fe8ff', density: 0.4, starShape: 'soft' },
    atmo: '#12d3c4',
    creature: { motion: 'wander', shape: 'soft', spin: 0, colorA: '#7ff3e6', colorB: '#19e3c2', count: 200, size: 12, spread: 2.4 },
    fauna: 'jelly',
    audio: {
      root: 65.4, scale: [0, 2, 3, 7, 8], wave: 'sine', tempo: 0.42, drone: [65.4, 98, 130.8], filter: 340,
      dur: [1.6, 3.2], oct: 0, crackle: false,
      ambience: { type: 'lowpass', freq: 240, q: 0.6, gain: 0.16, lfoRate: 0.09, lfoDepth: 0.09 },
    },
    tags: { surface: '起伏暗涌', sky: '深海光柱', creature: '游光浮游·水母', sound: '浪涌低鸣' },
    ui: '#35e0cf',
  },
  {
    id: 'moss', name: '苔原', line: '每一粒孢子，都记得春天的方向。',
    terrain: 'mounds',
    surface: { low: '#0a1a08', mid: '#1e4a1a', high: '#a8e05a', glow: '#7dff5a', noiseScale: 3.0, amp: 0.14, glowAmt: 0.85 },
    sky: { type: 'mist', top: '#020603', bottom: '#0a1606', nebA: '#124212', nebB: '#0c2412', star: '#d8ffb0', density: 0.5, starShape: 'round' },
    atmo: '#6fe04a',
    creature: { motion: 'firefly', shape: 'firefly', spin: 0, colorA: '#eaff9a', colorB: '#8aff5a', count: 160, size: 10, spread: 2.0 },
    fauna: 'moth',
    audio: {
      root: 73.4, scale: [0, 2, 4, 7, 9], wave: 'triangle', tempo: 0.5, drone: [73.4, 110, 146.8], filter: 620,
      dur: [1.0, 2.2], oct: 12, crackle: false,
      ambience: { type: 'highpass', freq: 2400, q: 0.5, gain: 0.02, lfoRate: 0.15, lfoDepth: 0.012 },
    },
    tags: { surface: '孢子丘群', sky: '流萤雾霭', creature: '明灭萤火', sound: '轻灵泛音' },
    ui: '#9be05a',
  },
  {
    id: 'crystal', name: '晶簇', line: '每一道棱，都折着一段没说完的话。',
    terrain: 'facets',
    surface: { low: '#0a0420', mid: '#2a1a5e', high: '#9ad0ff', glow: '#6a8aff', noiseScale: 4.0, amp: 0.22, glowAmt: 1.1 },
    sky: { type: 'prism', top: '#030109', bottom: '#0a0418', nebA: '#221048', nebB: '#0a0424', star: '#cfe0ff', density: 0.6, starShape: 'diamond' },
    atmo: '#7a6aff',
    creature: { motion: 'orbit', shape: 'diamond', spin: 0.4, colorA: '#b0c8ff', colorB: '#7a8aff', count: 180, size: 10, spread: 2.1 },
    fauna: 'shard',
    audio: {
      root: 82.4, scale: [0, 2, 5, 7, 10], wave: 'sine', tempo: 0.36, drone: [82.4, 123.5, 164.8], filter: 900,
      dur: [0.8, 1.8], oct: 12, crackle: false,
      ambience: { type: 'highpass', freq: 3800, q: 0.8, gain: 0.022, lfoRate: 0.2, lfoDepth: 0.014 },
    },
    tags: { surface: '阶地晶棱', sky: '棱镜碎芒', creature: '环列晶屑', sound: '玻璃铃音' },
    ui: '#9a8aff',
  },
  {
    id: 'stardust', name: '星尘', line: '它们排成队，去把黑夜缝亮。',
    terrain: 'ridged',
    surface: { low: '#0a0a1a', mid: '#2a2a4a', high: '#e8e8ff', glow: '#aab4ff', noiseScale: 2.0, amp: 0.16, glowAmt: 0.9 },
    sky: { type: 'milkyway', top: '#020208', bottom: '#0a0a1c', nebA: '#26264e', nebB: '#10102c', star: '#ffffff', density: 0.85, starShape: 'flare' },
    atmo: '#8a9aff',
    creature: { motion: 'flock', shape: 'star', spin: 0.5, colorA: '#ffffff', colorB: '#aab4ff', count: 220, size: 9, spread: 2.5 },
    fauna: 'swift',
    audio: {
      root: 98, scale: [0, 2, 4, 7, 9], wave: 'triangle', tempo: 0.46, drone: [98, 147, 196], filter: 820,
      dur: [1.2, 2.4], oct: 0, crackle: false,
      ambience: { type: 'highpass', freq: 1600, q: 0.6, gain: 0.025, lfoRate: 0.12, lfoDepth: 0.012 },
    },
    tags: { surface: '银灰沙脊', sky: '银河光带', creature: '列队星鸟', sound: '明亮三角波' },
    ui: '#aab4ff',
  },
  {
    id: 'ash', name: '灰雪', line: '落下来的，都是曾经烧亮的东西。',
    terrain: 'drifts',
    surface: { low: '#101012', mid: '#3a3a3e', high: '#d8d8d8', glow: '#9a9aa0', noiseScale: 2.6, amp: 0.15, glowAmt: 0.6 },
    sky: { type: 'clouds', top: '#050506', bottom: '#101013', nebA: '#34343a', nebB: '#222226', star: '#cfcfd4', density: 0.35, starShape: 'soft' },
    atmo: '#8a8a92',
    creature: { motion: 'fall', shape: 'flake', spin: 1.5, colorA: '#cfcfd4', colorB: '#8a8a92', count: 300, size: 8, spread: 2.6 },
    fauna: 'flake',
    audio: {
      root: 49, scale: [0, 3, 5, 7, 10], wave: 'sine', tempo: 0.3, drone: [49, 73.4, 98], filter: 300,
      dur: [2.0, 3.6], oct: 0, crackle: false,
      ambience: { type: 'lowpass', freq: 460, q: 0.7, gain: 0.12, lfoRate: 0.06, lfoDepth: 0.07 },
    },
    tags: { surface: '灰烬风纹', sky: '缓滞云幕', creature: '旋落灰叶', sound: '风声低回' },
    ui: '#b8b8c0',
  },
  {
    id: 'aurora', name: '极光', line: '夜空学会了跳舞，地面跟着发抖。',
    terrain: 'sheets',
    surface: { low: '#041a2a', mid: '#0a4a4a', high: '#8affd8', glow: '#4affc0', noiseScale: 2.2, amp: 0.13, glowAmt: 1.0 },
    sky: { type: 'aurora', top: '#020210', bottom: '#04161c', nebA: '#19ffb0', nebB: '#8a4aff', star: '#d0ffe8', density: 0.5, starShape: 'round' },
    atmo: '#4affc0',
    creature: { motion: 'wisp', shape: 'wisp', spin: 0.2, colorA: '#8affd8', colorB: '#c08aff', count: 150, size: 13, spread: 2.4 },
    fauna: 'spindle',
    audio: {
      root: 61.7, scale: [0, 2, 3, 7, 10], wave: 'sine', tempo: 0.4, drone: [61.7, 92.5, 123.5], filter: 700,
      dur: [1.8, 3.4], oct: 12, crackle: false,
      ambience: { type: 'highpass', freq: 3000, q: 0.9, gain: 0.016, lfoRate: 0.08, lfoDepth: 0.01 },
    },
    tags: { surface: '冰原裂缝', sky: '极光帷幕', creature: '飘带光灵', sound: '冷冽长音' },
    ui: '#6affc8',
  },
  {
    id: 'gold', name: '金忆', line: '所有暖色的东西，都是回不去的。',
    terrain: 'terraces',
    surface: { low: '#1a0e02', mid: '#6e4a1a', high: '#ffd88a', glow: '#ffb84a', noiseScale: 2.8, amp: 0.16, glowAmt: 0.95 },
    sky: { type: 'haze', top: '#0a0602', bottom: '#1a0f04', nebA: '#5a3a10', nebB: '#2c1a06', star: '#ffe8b0', density: 0.45, starShape: 'diamond' },
    atmo: '#ffb040',
    creature: { motion: 'float', shape: 'seed', spin: 0.8, colorA: '#ffd88a', colorB: '#ffb84a', count: 190, size: 9, spread: 2.3 },
    fauna: 'seed',
    audio: {
      root: 87.3, scale: [0, 2, 4, 7, 9], wave: 'triangle', tempo: 0.52, drone: [87.3, 130.8, 174.6], filter: 760,
      dur: [1.4, 2.8], oct: 0, crackle: false,
      ambience: { type: 'bandpass', freq: 800, q: 0.8, gain: 0.05, lfoRate: 0.1, lfoDepth: 0.03 },
    },
    tags: { surface: '暖金台地', sky: '暮色尘霭', creature: '上浮花絮', sound: '温厚和弦' },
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