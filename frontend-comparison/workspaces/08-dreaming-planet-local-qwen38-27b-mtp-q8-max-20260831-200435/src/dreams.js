// 梦境定义：每个梦境拥有完全不同的 地表 / 天空 / 生物 / 声音
// planet.mode 对应行星着色器中的图案 (0 清醒..5 沙丘)

const D = (o) => o

export const AWAKE = D({
  id: 'awake',
  name: '清醒',
  tagline: '灰色的岩层在黑暗中缓缓自转，等待入梦。',
  seed: null,
  planet: {
    mode: 0,
    colA: '#2b333d', colB: '#55677a', colC: '#9fb6cc',
    atmo: '#6f9ec6', atmoI: 0.75, spin: 0.05,
  },
  sky: {
    top: '#0b101c', bottom: '#04050a',
    nebula: '#2a3550', nebulaI: 0.5,
    aurora: '#000000', auroraI: 0,
    stars: 1.0, starColor: '#dfe9f5',
    ring: 0, moon: 0,
  },
  dust: { color: '#7f8fa3', size: 1.0, speed: 0.05, rise: 0.0, opacity: 0.35 },
  creature: 'sparks',
  audio: {
    masterG: 0.55,
    drones: [ { t: 'sine', f: 98, g: 0.045 }, { t: 'sine', f: 147, g: 0.018 } ],
    filter: { t: 'lowpass', f: 320, lfo: { r: 0.05, d: 0.3 } },
    noise: null,
    events: null,
  },
})

export const DREAMS = [
  D({
    id: 'tide',
    name: '潮汐之梦',
    tagline: '整颗星球沉入幽蓝的海，磷光水母在低轨游弋。',
    seed: '潮汐',
    seedColor: '#4fd8ff',
    planet: {
      mode: 1,
      colA: '#041225', colB: '#0a4a72', colC: '#7fe3ff',
      atmo: '#3fa9e8', atmoI: 1.15, spin: 0.035,
    },
    sky: {
      top: '#051426', bottom: '#02060d',
      nebula: '#123a5e', nebulaI: 0.8,
      aurora: '#000000', auroraI: 0,
      stars: 0.75, starColor: '#bfe3ff',
      ring: 0, moon: 1.0,
    },
    dust: { color: '#59c8ff', size: 1.4, speed: 0.09, rise: 0.15, opacity: 0.55 },
    creature: 'jellies',
    audio: {
      masterG: 1.0,
      drones: [ { t: 'sine', f: 55, g: 0.09 }, { t: 'sine', f: 82.41, g: 0.05, d: 4 } ],
      filter: { t: 'lowpass', f: 420, lfo: { r: 0.06, d: 0.35 } },
      noise: { t: 'bandpass', f: 320, q: 0.7, g: 0.045, lfo: { r: 0.08, d: 0.6 } },
      events: { min: 5, max: 10, notes: [659.25, 880, 987.77], t: 'sine', g: 0.05, dec: 5 },
    },
  }),
  D({
    id: 'furnace',
    name: '熔炉之梦',
    tagline: '地壳龟裂，岩浆的脉动从内部透出，灰烬向上坠落。',
    seed: '熔炉',
    seedColor: '#ff7a3c',
    planet: {
      mode: 2,
      colA: '#160604', colB: '#5e150a', colC: '#ff9a3c',
      atmo: '#ff5a1f', atmoI: 1.25, spin: 0.07,
    },
    sky: {
      top: '#1c0503', bottom: '#070101',
      nebula: '#5e1408', nebulaI: 1.1,
      aurora: '#000000', auroraI: 0,
      stars: 0.15, starColor: '#ff9d7a',
      ring: 0, moon: 0,
    },
    dust: { color: '#ff8a3d', size: 1.7, speed: 0.35, rise: 1.0, opacity: 0.8 },
    creature: 'embers',
    audio: {
      masterG: 0.95,
      drones: [
        { t: 'sawtooth', f: 41.2, g: 0.05, d: 6 },
        { t: 'sawtooth', f: 41.2, g: 0.04, d: -7 },
        { t: 'sine', f: 55, g: 0.05 },
      ],
      filter: { t: 'lowpass', f: 220, lfo: { r: 0.13, d: 0.5 } },
      noise: { t: 'lowpass', f: 150, q: 1, g: 0.09, lfo: { r: 0.2, d: 0.4 } },
      events: { min: 2.5, max: 5, notes: [55, 49], t: 'sine', g: 0.11, dec: 1.1, slide: 0.55 },
    },
  }),
  D({
    id: 'crystal',
    name: '晶簇之梦',
    tagline: '大地凝固为紫罗兰色的晶格，碎片脱离表面进入轨道。',
    seed: '晶簇',
    seedColor: '#c99bff',
    planet: {
      mode: 3,
      colA: '#120a24', colB: '#4b2a86', colC: '#e9d5ff',
      atmo: '#a86bff', atmoI: 1.2, spin: 0.045,
    },
    sky: {
      top: '#170b2e', bottom: '#05020c',
      nebula: '#5b2a9e', nebulaI: 1.0,
      aurora: '#8f5bff', auroraI: 0.25,
      stars: 1.0, starColor: '#e8d9ff',
      ring: 1.0, moon: 0,
    },
    dust: { color: '#d9b8ff', size: 1.3, speed: 0.12, rise: 0.05, opacity: 0.6 },
    creature: 'crystals',
    audio: {
      masterG: 0.85,
      drones: [
        { t: 'triangle', f: 523.25, g: 0.012 },
        { t: 'triangle', f: 659.25, g: 0.01 },
        { t: 'triangle', f: 784, g: 0.008 },
      ],
      filter: { t: 'highpass', f: 260 },
      noise: { t: 'highpass', f: 2400, q: 0.5, g: 0.007 },
      events: { min: 3, max: 7, notes: [1318.5, 1567.98, 2093, 1046.5], t: 'sine', g: 0.05, dec: 2.6 },
    },
  }),
  D({
    id: 'forest',
    name: '萤林之梦',
    tagline: '磷光苔原蔓延全球，千万流萤在绿色的极光下成群飞舞。',
    seed: '萤林',
    seedColor: '#7dff9e',
    planet: {
      mode: 4,
      colA: '#04120a', colB: '#0c3a1e', colC: '#8cffb0',
      atmo: '#3dff8f', atmoI: 1.05, spin: 0.05,
    },
    sky: {
      top: '#03140c', bottom: '#010603',
      nebula: '#0f4d2a', nebulaI: 0.9,
      aurora: '#3dffa0', auroraI: 0.8,
      stars: 0.9, starColor: '#d8ffe8',
      ring: 0, moon: 0,
    },
    dust: { color: '#9dffbe', size: 1.2, speed: 0.14, rise: 0.3, opacity: 0.6 },
    creature: 'fireflies',
    audio: {
      masterG: 0.9,
      drones: [ { t: 'sine', f: 130.81, g: 0.05 }, { t: 'sine', f: 196, g: 0.032 } ],
      filter: { t: 'lowpass', f: 620, lfo: { r: 0.05, d: 0.4 } },
      noise: { t: 'bandpass', f: 900, q: 0.6, g: 0.028, lfo: { r: 0.04, d: 0.7 } },
      events: { min: 0.8, max: 3, notes: [2093, 2637, 3136, 2349], t: 'sine', g: 0.014, dec: 1.4 },
    },
  }),
  D({
    id: 'white',
    name: '寂白之梦',
    tagline: '一切归于白色的沙丘与无声，白鸟绕着最后一缕光缓慢盘旋。',
    seed: '寂白',
    seedColor: '#f5f0e6',
    planet: {
      mode: 5,
      colA: '#5c5850', colB: '#b9b2a4', colC: '#fff8e8',
      atmo: '#fff3d6', atmoI: 1.35, spin: 0.03,
    },
    sky: {
      top: '#2a2620', bottom: '#0c0a08',
      nebula: '#8a7f6a', nebulaI: 0.55,
      aurora: '#000000', auroraI: 0,
      stars: 0.4, starColor: '#ffffff',
      ring: 0, moon: 0.5,
    },
    dust: { color: '#fff6df', size: 1.1, speed: 0.06, rise: -0.25, opacity: 0.5 },
    creature: 'doves',
    audio: {
      masterG: 0.7,
      drones: [ { t: 'sine', f: 174.61, g: 0.042 }, { t: 'sine', f: 175.5, g: 0.038 } ],
      filter: { t: 'lowpass', f: 900, lfo: { r: 0.03, d: 0.3 } },
      noise: null,
      events: { min: 10, max: 18, notes: [87.31, 110], t: 'sine', g: 0.06, dec: 8 },
    },
  }),
]

export const ALL = [AWAKE, ...DREAMS]
export const byId = Object.fromEntries(ALL.map(d => [d.id, d]))
