import './style.css'

/* ================= 工具函数 ================= */
const $ = (sel, root = document) => root.querySelector(sel)
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)]
const rand = (min, max) => Math.random() * (max - min) + min
const round = (n, d = 1) => Number(n.toFixed(d))
const fmt = n => n.toLocaleString('zh-CN', { maximumFractionDigits: 1 })

const COLORS = {
  accent: '#38bdf8',
  indigo: '#818cf8',
  green: '#34d399',
  amber: '#fbbf24',
  red: '#f87171',
  cyan: '#22d3ee',
  violet: '#a78bfa',
  pink: '#f472b6',
}

const clamp = (v, a, b) => Math.min(b, Math.max(a, v))

/* roundRect 兼容降级 */
if (!CanvasRenderingContext2D.prototype.roundRect) {
  CanvasRenderingContext2D.prototype.roundRect = function (x, y, w, h, r) {
    const rad = Math.min(...(Array.isArray(r) ? r : [r, r, r, r]), w / 2, h / 2)
    this.moveTo(x + rad, y)
    this.arcTo(x + w, y, x + w, y + h, rad)
    this.arcTo(x + w, y + h, x, y + h, rad)
    this.arcTo(x, y + h, x, y, rad)
    this.arcTo(x, y, x + w, y, rad)
    this.closePath()
    return this
  }
}

/* 缓动数字动画（使用 rAF 时间戳，虚拟时间/后台标签页也能正确完成） */
function animateNumber(el, to, { duration = 900, decimals = 1, suffix = '' } = {}) {
  const from = parseFloat(el.dataset.value || '0')
  if (Number.isNaN(from)) return
  const start = performance.now()
  const ease = t => 1 - Math.pow(1 - t, 3)
  const step = now => {
    const p = clamp((now - start) / duration, 0, 1)
    const val = from + (to - from) * ease(p)
    el.textContent = val.toFixed(decimals) + suffix
    if (p < 1) requestAnimationFrame(step)
    else el.textContent = to.toFixed(decimals) + suffix
  }
  el.dataset.value = to
  requestAnimationFrame(step)
}

/* ================= 模拟数据 ================= */
function genSeries(n, base, amp, seed = 1) {
  const out = []
  let v = base
  for (let i = 0; i < n; i++) {
    v = v + (Math.random() - 0.48) * amp + Math.sin((i + seed) / 4) * amp * 0.35
    v = clamp(v, base - amp * 2.2, base + amp * 2.2)
    out.push(round(v, 1))
  }
  return out
}

const RANGE_POINTS = { '1H': 60, '6H': 72, '24H': 96 }
const RANGE_STEP = { '1H': 60, '6H': 300, '24H': 900 } // 秒/点

function buildLineData(range) {
  const n = RANGE_POINTS[range]
  const step = RANGE_STEP[range]
  const base = range === '1H' ? 1280 : range === '6H' ? 1120 : 940
  const amp = range === '1H' ? 260 : range === '6H' ? 340 : 420
  const values = genSeries(n, base, amp, { '1H': 3, '6H': 7, '24H': 11 }[range])
  const now = Date.now()
  return values.map((v, i) => ({
    t: now - (n - 1 - i) * step * 1000,
    v,
  }))
}

const barData = [62, 55, 48, 45, 50, 68, 96, 138, 172, 196, 214, 226, 231, 224, 208, 186, 174, 182, 198, 216, 228, 210, 168, 118]

const DONUT_SRC = [
  { name: '光伏发电', color: COLORS.amber, share: 42, value: 186.4 },
  { name: '风力发电', color: COLORS.accent, share: 31, value: 137.6 },
  { name: '储能放电', color: COLORS.green, share: 15, value: 66.5 },
  { name: '市电购入', color: COLORS.indigo, share: 12, value: 53.2 },
]

/* 设备 */
const DEVICES = [
  { id: 'd1', name: '光伏逆变器 #1', type: 'solar', online: true, on: true, load: 0.86, peak: true },
  { id: 'd2', name: '风力机组 #2', type: 'wind', online: true, on: true, load: 0.64 },
  { id: 'd3', name: '储能系统 B1', type: 'battery', online: true, on: true, load: 0.52 },
  { id: 'd4', name: '充电桩集群 A', type: 'charger', online: true, on: true, load: 0.38 },
  { id: 'd5', name: '中央空调主机', type: 'hvac', online: true, on: true, load: 0.47 },
  { id: 'd6', name: '备用柴油机组', type: 'diesel', online: true, on: false, load: 0 },
]

const DEVICE_ICONS = {
  solar: '<path d="M12 2v4M12 18v4M2 12h4M18 12h4M4.9 4.9l2.8 2.8M16.3 16.3l2.8 2.8M19.1 4.9l-2.8 2.8M7.7 16.3l-2.8 2.8"/><circle cx="12" cy="12" r="4"/>',
  wind: '<path d="M12 8V2M12 8a3 3 0 1 0-3-3M12 8a3 3 0 1 1 3-3M12 8v3M12 11a3 3 0 1 0 3 3M12 11a3 3 0 1 1-3 3"/><path d="M12 14v8"/>',
  battery: '<rect x="3" y="6" width="15" height="12" rx="2"/><path d="M21 10v4"/><path d="M7 10v4M11 10v4"/>',
  charger: '<path d="M8 2v4M12 2v4"/><rect x="4" y="6" width="12" height="16" rx="2"/><path d="M16 11h2a2 2 0 0 1 2 2v3M19 20v1M19 16v-1"/>',
  hvac: '<path d="M12 2v20M2 12h20"/><circle cx="12" cy="12" r="5"/>',
  diesel: '<path d="M14 2 6 12h5l-1 10 8-10h-5l1-10z"/>',
}

/* 告警 */
let alertSeq = 0
function makeAlerts() {
  const now = Date.now()
  return [
    { id: ++alertSeq, level: 'critical', title: '光伏逆变器 #1 功率波动超限', desc: '输出功率在 30s 内波动超过 ±18%，已自动限功率运行', time: now - 4 * 60000, status: 'open' },
    { id: ++alertSeq, level: 'warning', title: '储能系统 B1 温度偏高', desc: '电芯温度 47.2℃，接近预警阈值 50℃', time: now - 26 * 60000, status: 'open' },
    { id: ++alertSeq, level: 'info', title: '充电桩集群 A 峰值时段启用', desc: '已按策略自动进入削峰模式，充电功率下调 20%', time: now - 58 * 60000, status: 'acked' },
    { id: ++alertSeq, level: 'warning', title: '市电电压波动告警', desc: '10kV 进线电压短时波动，已由 UPS 补偿', time: now - 2 * 3600000, status: 'acked' },
    { id: ++alertSeq, level: 'info', title: '风力机组 #2 例行巡检完成', desc: '叶片、齿轮箱检查正常，无异常记录', time: now - 5 * 3600000, status: 'resolved' },
    { id: ++alertSeq, level: 'critical', title: '中央空调主机过载保护', desc: '瞬时电流超过额定值 1.2 倍，已触发保护停机', time: now - 26 * 3600000, status: 'resolved' },
  ]
}

const LEVEL_META = {
  critical: { label: '严重', color: COLORS.red, icon: '<path d="M12 9v4M12 17h.01"/><path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/>' },
  warning: { label: '警告', color: COLORS.amber, icon: '<path d="M12 9v4M12 17h.01"/><path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/>' },
  info: { label: '提示', color: COLORS.accent, icon: '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>' },
}
const STATUS_META = {
  open: { label: '未处理', cls: 'open' },
  acked: { label: '已确认', cls: 'acked' },
  resolved: { label: '已解决', cls: 'resolved' },
}

/* ================= 状态 ================= */
const state = {
  range: '1H',
  lineData: buildLineData('1H'),
  alerts: makeAlerts(),
  alertFilter: 'all',
  devices: DEVICES.map(d => ({ ...d })),
  kpi: {
    power: 1386.4,
    today: 443.7,
    month: 12680.2,
    carbon: 62.8,
  },
}

/* ================= Toast 通知 ================= */
function toast(type, title, msg) {
  const icons = {
    success: '<path d="M22 11.1V12a10 10 0 1 1-5.9-9.1"/><path d="M22 4 12 14l-3-3"/>',
    info: '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
    warning: '<path d="M12 9v4M12 17h.01"/><path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/>',
  }
  const el = document.createElement('div')
  el.className = `toast ${type}`
  el.innerHTML = `
    <span class="toast-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${icons[type]}</svg></span>
    <div><div class="toast-title">${title}</div><div class="toast-msg">${msg}</div></div>`
  $('#toasts').appendChild(el)
  setTimeout(() => {
    el.classList.add('out')
    el.addEventListener('animationend', () => el.remove(), { once: true })
  }, 3200)
}

/* ================= 时钟 ================= */
function tickClock() {
  const now = new Date()
  const p2 = n => String(n).padStart(2, '0')
  $('#clock').textContent = `${p2(now.getHours())}:${p2(now.getMinutes())}:${p2(now.getSeconds())}`
  $('#clockDate').textContent = `${now.getFullYear()}-${p2(now.getMonth() + 1)}-${p2(now.getDate())} ${'日一二三四五六'[now.getDay()]}`
}
setInterval(tickClock, 1000)
tickClock()

/* ================= 关键指标卡 ================= */
const KPI_DEFS = [
  {
    id: 'power', label: '实时总功率', unit: 'kW',
    icon: '<path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/>',
    iconBg: 'rgba(56,189,248,0.14)', iconColor: COLORS.accent, glow: 'rgba(56,189,248,0.16)',
    delta: +4.2, note: '较昨日同时段',
  },
  {
    id: 'today', label: '今日发电量', unit: 'MWh',
    icon: '<path d="M12 2v4M12 18v4M2 12h4M18 12h4M4.9 4.9l2.8 2.8M16.3 16.3l2.8 2.8M19.1 4.9l-2.8 2.8M7.7 16.3l-2.8 2.8"/><circle cx="12" cy="12" r="4"/>',
    iconBg: 'rgba(251,191,36,0.14)', iconColor: COLORS.amber, glow: 'rgba(251,191,36,0.14)',
    delta: +8.6, note: '目标完成 78%',
  },
  {
    id: 'month', label: '本月发电量', unit: 'MWh',
    icon: '<path d="M3 3v16a2 2 0 0 0 2 2h16"/><path d="M7 15v-3M12 15V7M17 15v-6"/>',
    iconBg: 'rgba(52,211,153,0.14)', iconColor: COLORS.green, glow: 'rgba(52,211,153,0.14)',
    delta: +3.1, note: '环比上月',
  },
  {
    id: 'carbon', label: 'CO₂ 减排量', unit: 't',
    icon: '<path d="M2 12h20"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/>',
    iconBg: 'rgba(129,140,248,0.14)', iconColor: COLORS.indigo, glow: 'rgba(129,140,248,0.14)',
    delta: -2.4, note: '较昨日同时段', invert: true,
  },
]

function renderKpis() {
  const grid = $('#kpiGrid')
  grid.innerHTML = KPI_DEFS.map(k => `
    <div class="kpi-card" data-kpi="${k.id}" tabindex="0" role="button" aria-label="${k.label} ${state.kpi[k.id]}${k.unit}" style="--glow:${k.glow}">
      <div class="kpi-top">
        <span class="kpi-label">${k.label}</span>
        <span class="kpi-icon" style="--icon-bg:${k.iconBg};--icon-color:${k.iconColor}">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${k.icon}</svg>
        </span>
      </div>
      <div class="kpi-value" data-kpi-value="${k.id}">0<span class="unit">${k.unit}</span></div>
      <div class="kpi-foot">
        <span class="delta ${k.delta >= 0 ? 'up' : 'down'}">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
            ${k.delta >= 0 ? '<path d="m7 17 10-10M9 7h8v8"/>' : '<path d="m7 7 10 10M17 9v8H9"/>'}
          </svg>
          ${Math.abs(k.delta)}%
        </span>
        <span class="kpi-note">${k.note}</span>
      </div>
    </div>`).join('')

  grid.querySelectorAll('.kpi-card').forEach(card => {
    card.addEventListener('click', () => {
      const id = card.dataset.kpi
      toast('info', KPI_DEFS.find(k => k.id === id).label, `当前值 ${fmt(state.kpi[id])}，数据每 5 秒自动刷新`)
    })
    card.addEventListener('keydown', e => {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); card.click() }
    })
  })
  updateKpiValues(false)
}

function updateKpiValues(animate = true) {
  const defs = { power: 0, today: 1, month: 0, carbon: 1 }
  KPI_DEFS.forEach(k => {
    const el = $(`[data-kpi-value="${k.id}"]`)
    if (!el) return
    const val = state.kpi[k.id]
    const target = animate ? val : 0
    if (animate) {
      animateNumber(el, target, { duration: 800, decimals: defs[k.id], suffix: '' })
      const unit = el.querySelector('.unit')
      if (unit) unit.textContent = k.unit
    } else {
      el.dataset.value = target
      el.innerHTML = `${target.toFixed(defs[k.id])}<span class="unit">${k.unit}</span>`
    }
  })
}

/* 实时功率小波动 */
function jitterKpis() {
  state.kpi.power = round(state.kpi.power + rand(-22, 22), 1)
  const target = state.kpi.today
  state.kpi.today = round(target + rand(0, 0.4), 1)
  updateKpiValues(true)
}

/* ================= Canvas 图表 ================= */
function setupCanvas(canvas, cssH) {
  const dpr = window.devicePixelRatio || 1
  const rect = canvas.getBoundingClientRect()
  canvas.width = rect.width * dpr
  canvas.height = cssH * dpr
  canvas.style.height = cssH + 'px'
  const ctx = canvas.getContext('2d')
  ctx.scale(dpr, dpr)
  return { ctx, w: rect.width, h: cssH }
}

function drawGrid(ctx, w, h, pad, yMax, ticks = 4) {
  ctx.strokeStyle = 'rgba(148,163,184,0.09)'
  ctx.lineWidth = 1
  ctx.setLineDash([4, 5])
  ctx.font = '10.5px sans-serif'
  ctx.fillStyle = '#5b6b83'
  ctx.textAlign = 'right'
  ctx.textBaseline = 'middle'
  for (let i = 0; i <= ticks; i++) {
    const y = pad.top + (h - pad.top - pad.bottom) * (i / ticks)
    ctx.beginPath()
    ctx.moveTo(pad.left, y)
    ctx.lineTo(w - pad.right, y)
    ctx.stroke()
    ctx.fillText(String(Math.round(yMax * (1 - i / ticks))), pad.left - 9, y)
  }
  ctx.setLineDash([])
}

/* ---- 实时功率折线图 ---- */
function drawLineChart() {
  const canvas = $('#lineChart')
  const wrap = $('#lineWrap')
  const { ctx, w, h } = setupCanvas(canvas, 280)
  const pad = { top: 14, right: 16, bottom: 26, left: 48 }
  const data = state.lineData
  const values = data.map(d => d.v)
  const yMax = Math.max(...values) * 1.12
  const yMin = Math.min(...values) * 0.88
  const span = yMax - yMin || 1
  const iw = w - pad.left - pad.right
  const ih = h - pad.top - pad.bottom

  const x = i => pad.left + (iw * i) / (values.length - 1)
  const y = v => pad.top + ih * (1 - (v - yMin) / span)

  drawGrid(ctx, w, h, pad, yMax)

  /* 渐变填充 */
  const grad = ctx.createLinearGradient(0, pad.top, 0, h - pad.bottom)
  grad.addColorStop(0, 'rgba(56,189,248,0.28)')
  grad.addColorStop(0.55, 'rgba(56,189,248,0.07)')
  grad.addColorStop(1, 'rgba(56,189,248,0)')

  ctx.beginPath()
  ctx.moveTo(x(0), y(values[0]))
  values.forEach((v, i) => ctx.lineTo(x(i), y(v)))
  ctx.lineTo(x(values.length - 1), h - pad.bottom)
  ctx.lineTo(x(0), h - pad.bottom)
  ctx.closePath()
  ctx.fillStyle = grad
  ctx.fill()

  /* 折线 */
  ctx.beginPath()
  ctx.moveTo(x(0), y(values[0]))
  values.forEach((v, i) => ctx.lineTo(x(i), y(v)))
  ctx.strokeStyle = COLORS.accent
  ctx.lineWidth = 2.2
  ctx.lineJoin = 'round'
  ctx.lineCap = 'round'
  ctx.shadowColor = 'rgba(56,189,248,0.55)'
  ctx.shadowBlur = 12
  ctx.stroke()
  ctx.shadowBlur = 0

  /* 末点光晕 */
  const lx = x(values.length - 1), ly = y(values[values.length - 1])
  const halo = ctx.createRadialGradient(lx, ly, 0, lx, ly, 16)
  halo.addColorStop(0, 'rgba(56,189,248,0.5)')
  halo.addColorStop(1, 'rgba(56,189,248,0)')
  ctx.fillStyle = halo
  ctx.beginPath(); ctx.arc(lx, ly, 16, 0, Math.PI * 2); ctx.fill()
  ctx.beginPath(); ctx.arc(lx, ly, 4, 0, Math.PI * 2)
  ctx.fillStyle = '#fff'; ctx.fill()

  /* X 轴时间标签 */
  ctx.fillStyle = '#5b6b83'
  ctx.textAlign = 'center'
  ctx.textBaseline = 'top'
  ctx.font = '10.5px sans-serif'
  const labels = [0, Math.floor(values.length / 2), values.length - 1]
  const fmtT = t => {
    const d = new Date(t)
    const p2 = n => String(n).padStart(2, '0')
    return `${p2(d.getHours())}:${p2(d.getMinutes())}`
  }
  labels.forEach(i => ctx.fillText(fmtT(data[i].t), x(i), h - pad.bottom + 8))

  /* 悬浮提示 */
  const tooltip = $('#lineTooltip')
  let hover = null
  const onMove = e => {
    const rect = wrap.getBoundingClientRect()
    const mx = e.clientX - rect.left
    const idx = Math.round(((mx - pad.left) / iw) * (values.length - 1))
    if (idx < 0 || idx > values.length - 1) { tooltip.classList.remove('show'); hover = null; return }
    hover = idx
    const px = x(idx), py = y(values[idx])
    tooltip.innerHTML = `
      <span class="dot" style="background:${COLORS.accent}"></span>${fmtT(data[idx].t)}<br>
      <b>${fmt(values[idx])} kW</b>`
    tooltip.classList.add('show')
    const tw = tooltip.offsetWidth
    tooltip.style.left = clamp(px - tw / 2, 4, rect.width - tw - 4) + 'px'
    tooltip.style.top = (py - tooltip.offsetHeight - 10) + 'px'
  }
  wrap.onmousemove = onMove
  wrap.onmouseleave = () => { tooltip.classList.remove('show'); hover = null }
}

/* ---- 能源结构环形图 ---- */
function drawDonut() {
  const canvas = $('#donutChart')
  const { ctx, w, h } = setupCanvas(canvas, 210)
  const cx = w / 2, cy = h / 2
  const R = Math.min(w, h) / 2 - 16
  const r = R * 0.62
  const total = DONUT_SRC.reduce((s, d) => s + d.share, 0)
  let angle = -Math.PI / 2

  /* 背景环 */
  ctx.beginPath()
  ctx.arc(cx, cy, (R + r) / 2, 0, Math.PI * 2)
  ctx.strokeStyle = 'rgba(148,163,184,0.08)'
  ctx.lineWidth = R - r
  ctx.stroke()

  /* 数据环 */
  DONUT_SRC.forEach((d, i) => {
    const a0 = angle
    const a1 = angle + (d.share / total) * Math.PI * 2
    angle = a1
    ctx.beginPath()
    ctx.arc(cx, cy, (R + r) / 2, a0 + 0.02, a1 - 0.02)
    ctx.strokeStyle = d.color
    ctx.lineWidth = R - r
    ctx.lineCap = 'round'
    ctx.shadowColor = d.color + '55'
    ctx.shadowBlur = 10
    ctx.stroke()
    ctx.shadowBlur = 0
  })

  /* 中心文字：今日发电总量 */
  const genTotal = DONUT_SRC.reduce((s, d) => s + d.value, 0)
  $('#donutTotal').textContent = genTotal.toFixed(1)

  /* 图例 */
  $('#donutLegend').innerHTML = DONUT_SRC.map(d => `
    <li>
      <span class="dot" style="background:${d.color}"></span>
      <span class="l-name">${d.name}</span>
      <span class="l-val">${d.value} MWh</span>
      <span class="l-pct">${d.share}%</span>
    </li>`).join('')
}

/* ---- 24小时柱状图 ---- */
function drawBarChart() {
  const canvas = $('#barChart')
  const wrap = $('#barWrap')
  const { ctx, w, h } = setupCanvas(canvas, 280)
  const pad = { top: 14, right: 10, bottom: 26, left: 44 }
  const iw = w - pad.left - pad.right
  const ih = h - pad.top - pad.bottom
  const yMax = Math.max(...barData) * 1.15
  const n = barData.length
  const slot = iw / n
  const bw = Math.min(slot * 0.62, 18)
  const hour = new Date().getHours()

  drawGrid(ctx, w, h, pad, yMax, 4)

  barData.forEach((v, i) => {
    const bx = pad.left + slot * i + (slot - bw) / 2
    const bh = (v / yMax) * ih
    const by = pad.top + ih - bh
    const isCur = i === hour
    const grad = ctx.createLinearGradient(0, by, 0, by + bh)
    if (isCur) {
      grad.addColorStop(0, 'rgba(56,189,248,0.95)')
      grad.addColorStop(1, 'rgba(56,189,248,0.25)')
    } else {
      grad.addColorStop(0, 'rgba(148,163,184,0.5)')
      grad.addColorStop(1, 'rgba(148,163,184,0.12)')
    }
    ctx.fillStyle = grad
    ctx.beginPath()
    const rad = Math.min(5, bw / 2)
    ctx.roundRect(bx, by, bw, bh, [rad, rad, 0, 0])
    ctx.fill()
    if (isCur) {
      ctx.shadowColor = 'rgba(56,189,248,0.6)'
      ctx.shadowBlur = 12
      ctx.fill()
      ctx.shadowBlur = 0
      /* 当前小时标签 */
      ctx.fillStyle = COLORS.accent
      ctx.font = '10px sans-serif'
      ctx.textAlign = 'center'
      ctx.textBaseline = 'bottom'
      ctx.fillText('现在', bx + bw / 2, by - 4)
    }
  })

  /* X 轴标签 */
  ctx.fillStyle = '#5b6b83'
  ctx.font = '10px sans-serif'
  ctx.textAlign = 'center'
  ctx.textBaseline = 'top'
  for (let i = 0; i <= n; i += 4) {
    ctx.fillText(String(i).padStart(2, '0') + ':00', pad.left + slot * i, h - pad.bottom + 8)
  }

  /* 悬浮提示 */
  const tooltip = $('#barTooltip')
  const onMove = e => {
    const rect = wrap.getBoundingClientRect()
    const mx = e.clientX - rect.left
    const idx = Math.floor((mx - pad.left) / slot)
    if (idx < 0 || idx >= n) { tooltip.classList.remove('show'); return }
    const bx = pad.left + slot * idx + (slot - bw) / 2
    const bh = (barData[idx] / yMax) * ih
    const by = pad.top + ih - bh
    tooltip.innerHTML = `
      <span class="dot" style="background:${idx === hour ? COLORS.accent : '#64748b'}"></span>${String(idx).padStart(2, '0')}:00 - ${String(idx + 1).padStart(2, '0')}:00<br>
      <b>${barData[idx]} MWh</b>${idx === hour ? ' · 当前时段' : ''}`
    tooltip.classList.add('show')
    const tw = tooltip.offsetWidth
    tooltip.style.left = clamp(bx + bw / 2 - tw / 2, 4, rect.width - tw - 4) + 'px'
    tooltip.style.top = (by - tooltip.offsetHeight - 10) + 'px'
  }
  wrap.onmousemove = onMove
  wrap.onmouseleave = () => tooltip.classList.remove('show')
}

/* ================= 设备状态 ================= */
function renderDevices() {
  const list = $('#deviceList')
  const online = state.devices.filter(d => d.online).length
  $('#deviceCount').textContent = `${online}/${state.devices.length} 在线`

  list.innerHTML = state.devices.map(d => {
    const color = !d.online ? '#64748b' : d.on ? COLORS.green : COLORS.amber
    const pct = d.on ? Math.round(d.load * 100) : 0
    return `
    <div class="device-row" data-id="${d.id}">
      <div class="device-icon" style="--d-bg:${d.on ? 'rgba(52,211,153,0.12)' : 'rgba(148,163,184,0.08)'};--d-color:${color}">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${DEVICE_ICONS[d.type]}</svg>
      </div>
      <div class="device-info">
        <div class="device-name">
          ${d.name}
          ${d.peak ? '<span class="flag peak">峰值</span>' : ''}
          ${!d.online ? '<span class="flag off">离线</span>' : ''}
        </div>
        <div class="device-load">${d.on ? `${fmt(d.load * 100)} kW` : '已停机'} · ${d.online ? '在线' : '离线'}</div>
      </div>
      <div class="device-meter">
        <div class="meter-track"><div class="meter-fill" style="--m-color:${color};width:${pct}%"></div></div>
        <div class="device-pct">${pct}%</div>
      </div>
      <button class="device-toggle ${d.on ? 'on' : ''}" data-id="${d.id}" role="switch" aria-checked="${d.on}" aria-label="切换 ${d.name}"></button>
    </div>`
  }).join('')

  list.querySelectorAll('.device-toggle').forEach(btn => {
    btn.addEventListener('click', () => {
      const dev = state.devices.find(d => d.id === btn.dataset.id)
      if (!dev.online) {
        toast('warning', '设备离线', `${dev.name} 当前离线，无法远程操作`)
        return
      }
      dev.on = !dev.on
      dev.load = dev.on ? rand(0.3, 0.9) : 0
      renderDevices()
      toast(dev.on ? 'success' : 'info', dev.on ? '设备已启动' : '设备已停机', `${dev.name}${dev.on ? `，当前负载 ${fmt(dev.load * 100)} kW` : '，已安全下电'}`)
    })
  })
}

/* ================= 告警中心 ================= */
function renderAlerts() {
  const list = $('#alertList')
  const counts = { all: state.alerts.length, open: 0, acked: 0 }
  state.alerts.forEach(a => { if (a.status !== 'resolved') counts[a.status]++ })

  $$('#alertTabs .tab-count').forEach(el => {
    const f = el.closest('button').dataset.filter
    el.textContent = counts[f]
  })

  const filtered = state.alerts.filter(a => state.alertFilter === 'all' || a.status === state.alertFilter)
  if (!filtered.length) {
    list.innerHTML = `<div class="alert-empty">🎉 当前没有${state.alertFilter === 'all' ? '' : { open: '未处理', acked: '已确认' }[state.alertFilter]}告警</div>`
    return
  }

  list.innerHTML = filtered.map(a => {
    const lv = LEVEL_META[a.level]
    const st = STATUS_META[a.status]
    const time = new Date(a.time)
    const p2 = n => String(n).padStart(2, '0')
    const timeStr = `${p2(time.getMonth() + 1)}-${p2(time.getDate())} ${p2(time.getHours())}:${p2(time.getMinutes())}`
    const actions = a.status === 'open'
      ? `<button class="btn-mini primary" data-act="ack" data-id="${a.id}">确认</button><button class="btn-mini" data-act="resolve" data-id="${a.id}">解决</button>`
      : a.status === 'acked'
        ? `<button class="btn-mini" data-act="resolve" data-id="${a.id}">标记解决</button>`
        : `<button class="btn-mini" disabled>已闭环</button>`
    return `
    <div class="alert-row ${a.level}" data-id="${a.id}">
      <div class="alert-icon">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${lv.icon}</svg>
      </div>
      <div class="alert-body">
        <div class="alert-title">
          <span style="color:${lv.color}">${lv.label}</span> · ${a.title}
        </div>
        <div class="alert-desc">${a.desc}</div>
      </div>
      <div class="alert-meta">
        <span class="badge ${st.cls}">${st.label}</span>
        <span class="alert-time">${timeStr}</span>
      </div>
      <div class="alert-actions">${actions}</div>
    </div>`
  }).join('')

  list.querySelectorAll('[data-act]').forEach(btn => {
    btn.addEventListener('click', () => {
      const a = state.alerts.find(x => x.id === Number(btn.dataset.id))
      if (!a) return
      if (btn.dataset.act === 'ack') {
        a.status = 'acked'
        toast('info', '告警已确认', `「${a.title}」已确认，将跟踪处理进度`)
      } else {
        a.status = 'resolved'
        toast('success', '告警已解决', `「${a.title}」已标记为已解决`)
      }
      renderAlerts()
    })
  })
}

/* ================= 交互绑定 ================= */
function bindInteractions() {
  /* 时间范围切换 */
  $('#rangeSwitch').addEventListener('click', e => {
    const btn = e.target.closest('button[data-range]')
    if (!btn || btn.dataset.range === state.range) return
    state.range = btn.dataset.range
    $$('#rangeSwitch button').forEach(b => b.classList.toggle('active', b === btn))
    btn.classList.add('flash')
    setTimeout(() => btn.classList.remove('flash'), 300)
    state.lineData = buildLineData(state.range)
    $('#lineSub').textContent = { '1H': '近 1 小时负载趋势', '6H': '近 6 小时负载趋势', '24H': '近 24 小时负载趋势' }[state.range]
    drawLineChart()
    toast('info', '视图已切换', `实时功率视图切换至 ${state.range} 粒度`)
  })

  /* 告警筛选 */
  $('#alertTabs').addEventListener('click', e => {
    const btn = e.target.closest('button[data-filter]')
    if (!btn || btn.dataset.filter === state.alertFilter) return
    state.alertFilter = btn.dataset.filter
    $$('#alertTabs button').forEach(b => b.classList.toggle('active', b === btn))
    renderAlerts()
  })

  /* 刷新 */
  $('#refreshBtn').addEventListener('click', () => {
    const btn = $('#refreshBtn')
    btn.classList.add('spinning')
    setTimeout(() => btn.classList.remove('spinning'), 700)
    state.lineData = buildLineData(state.range)
    state.alerts = makeAlerts()
    renderAlerts()
    drawLineChart()
    jitterKpis()
    $('#updatedAt').textContent = new Date().toLocaleTimeString('zh-CN', { hour12: false })
    toast('success', '数据已刷新', `已拉取最新数据（${new Date().toLocaleTimeString('zh-CN', { hour12: false })}）`)
  })

  /* 侧边栏导航高亮 + 移动端抽屉 */
  const closeSidebar = () => {
    $('#sidebar').classList.remove('open')
    $('#backdrop').classList.remove('show')
    $('#menuBtn').setAttribute('aria-expanded', 'false')
  }
  $('#menuBtn').addEventListener('click', () => {
    const open = $('#sidebar').classList.toggle('open')
    $('#backdrop').classList.toggle('show', open)
    $('#menuBtn').setAttribute('aria-expanded', open)
  })
  $('#backdrop').addEventListener('click', closeSidebar)

  $$('.nav-item').forEach(item => {
    item.addEventListener('click', () => {
      $$('.nav-item').forEach(n => n.classList.remove('active'))
      item.classList.add('active')
      const map = { overview: '能源监控总览', generation: '发电监测', consumption: '用电分析', devices: '设备管理', alerts: '告警中心', reports: '报表中心', settings: '系统设置' }
      $('.topbar-title').textContent = map[item.dataset.nav] || '能源监控总览'
      if (item.dataset.nav === 'devices') renderDevices()
      if (item.dataset.nav === 'alerts') renderAlerts()
      if (window.innerWidth <= 900) closeSidebar()
      toast('info', '页面切换', `已切换到「${map[item.dataset.nav]}」`)
    })
  })

  /* 图表自适应 */
  let resizeTimer
  window.addEventListener('resize', () => {
    clearTimeout(resizeTimer)
    resizeTimer = setTimeout(() => {
      drawLineChart()
      drawDonut()
      drawBarChart()
    }, 150)
  })
}

/* ================= 实时模拟 ================= */
function startLive() {
  let last = Date.now()
  setInterval(() => {
    /* 每 5s 追加一个点 */
    const now = Date.now()
    const step = RANGE_STEP[state.range] * 1000
    if (now - last >= step * 0.15) {
      last = now
      const lastV = state.lineData[state.lineData.length - 1].v
      const next = clamp(lastV + rand(-40, 40), 300, 2400)
      state.lineData = [...state.lineData.slice(1), { t: now, v: round(next, 1) }]
      drawLineChart()
    }
    jitterKpis()
    $('#updatedAt').textContent = new Date().toLocaleTimeString('zh-CN', { hour12: false })
  }, 4000)
}

/* ================= 初始化 ================= */
function init() {
  renderKpis()
  updateKpiValues(true)
  renderDevices()
  renderAlerts()
  drawLineChart()
  drawDonut()
  drawBarChart()
  bindInteractions()
  $('#updatedAt').textContent = new Date().toLocaleTimeString('zh-CN', { hour12: false })
  startLive()
  setTimeout(() => toast('info', '欢迎回来', '能源监控中心已就绪，数据每 5 秒自动刷新'), 800)
}

init()
