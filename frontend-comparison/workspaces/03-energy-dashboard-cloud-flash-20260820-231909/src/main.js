/**
 * 云闪能源 · 智能监控仪表盘 — 主逻辑
 * 数据模拟 · 实时流式图表 · 交互反馈（Toast / 动画 / 联动筛选）
 */
import './style.css';
import { lineChart, donutChart, sparkline } from './charts.js';

/* ================= 工具函数 ================= */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const rng = (seed) => () => ((seed = (seed * 9301 + 49297) % 233280) / 233280);
const p2 = (n) => String(n).padStart(2, '0');
const fmtClockSec = (d) => `${p2(d.getHours())}:${p2(d.getMinutes())}:${p2(d.getSeconds())}`;

/** 内联 SVG 图标 */
const svgIcon = (inner) =>
  `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${inner}</svg>`;

const ICON = {
  grid: svgIcon('<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/>'),
  cpu: svgIcon('<rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 14h3M1 9h3M1 14h3"/>'),
  bell: svgIcon('<path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/>'),
  chart: svgIcon('<path d="M18 20V10M12 20V4M6 20v-6"/>'),
  sliders: svgIcon('<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6"/>'),
  zap: svgIcon('<polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>'),
  plug: svgIcon('<path d="M12 22v-5M9 8V2M15 8V2"/><path d="M18 8v5a4 4 0 0 1-4 4h-4a4 4 0 0 1-4-4V8Z"/>'),
  sun: svgIcon('<circle cx="12" cy="12" r="5"/><path d="M12 1v2M12 21v2M4.22 4.22l1.42 1.42M18.36 18.36l1.42 1.42M1 12h2M21 12h2M4.22 19.78l1.42-1.42M18.36 5.64l1.42-1.42"/>'),
  battery: svgIcon('<rect x="1" y="6" width="18" height="12" rx="2"/><path d="M23 13v-2"/><path d="M5 10v4M9 10v4"/>'),
  wind: svgIcon('<path d="M9.59 4.59A2 2 0 1 1 11 8H2"/><path d="M12.59 19.41A2 2 0 1 0 14 16H2"/><path d="M17.73 7.73A2.5 2.5 0 1 1 19.5 12H2"/>'),
  snow: svgIcon('<path d="M12 2v20M2 12h20"/><path d="m4.93 4.93 14.14 14.14M19.07 4.93 4.93 19.07"/>'),
  bulb: svgIcon('<path d="M9 18h6"/><path d="M10 22h4"/><path d="M12 2a7 7 0 0 0-4 12.7c.6.5 1 1.4 1 2.3h6c0-.9.4-1.8 1-2.3A7 7 0 0 0 12 2z"/>'),
  check: svgIcon('<polyline points="20 6 9 17 4 12"/>'),
  x: svgIcon('<path d="M18 6 6 18M6 6l12 12"/>'),
  warn: svgIcon('<path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><path d="M12 9v4M12 17h.01"/>'),
  info: svgIcon('<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>'),
  activity: svgIcon('<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/>'),
};

/* ================= Toast 通知 ================= */
const toastsBox = $('#toasts');

function toast(msg, type = 'info', dur = 3200) {
  const t = document.createElement('div');
  t.className = `toast ${type}`;
  const ic = type === 'success' ? ICON.check : type === 'error' ? ICON.x : type === 'warn' ? ICON.warn : ICON.info;
  t.innerHTML = `<span class="t-ic">${ic}</span><span>${msg}</span>`;
  toastsBox.appendChild(t);
  setTimeout(() => {
    t.classList.add('leaving');
    setTimeout(() => t.remove(), 280);
  }, dur);
}

/* ================= 数据配置 ================= */
const MIX = [
  { label: '光伏', src: 'solar', value: 1845, color: '#fbbf24' },
  { label: '风电', src: 'wind', value: 1166, color: '#22d3ee' },
  { label: '电网', src: 'grid', value: 1360, color: '#a78bfa' },
  { label: '储能', src: 'battery', value: 485, color: '#34d399' },
];
const MIX_TOTAL = MIX.reduce((s, m) => s + m.value, 0);

const DEVICES = [
  { id: 'D-001', name: '光伏逆变器 #1', type: '逆变器', loc: 'A 区 · 屋顶', src: 'solar', icon: 'sun', power: 128.4, load: 78, status: 'running', extra: '388.2 V' },
  { id: 'D-002', name: '储能电池组 B-2', type: '储能', loc: 'B 区 · 储能站', src: 'battery', icon: 'battery', power: 56.2, load: 45, status: 'running', extra: 'SOC 68%' },
  { id: 'D-003', name: '风力发电机 W-3', type: '风机', loc: 'C 区 · 风场', src: 'wind', icon: 'wind', power: 0, load: 0, status: 'standby', extra: '风速 3.2 m/s' },
  { id: 'D-004', name: '充电桩集群（12 桩）', type: '充电', loc: 'D 区 · 停车场', src: 'grid', icon: 'plug', power: 86.5, load: 62, status: 'running', extra: '4 桩使用中' },
  { id: 'D-005', name: '中央空调主机', type: '暖通', loc: 'A 区 · 机房', src: 'grid', icon: 'snow', power: 142.1, load: 94, status: 'warning', extra: '温度 46°C' },
  { id: 'D-006', name: '园区照明系统', type: '照明', loc: '全域 · 智慧灯杆', src: 'grid', icon: 'bulb', power: 0, load: 0, status: 'offline', extra: '通信中断' },
];

const STATUS_TEXT = { running: '运行中', standby: '待机', warning: '告警', offline: '离线' };

let alertSeq = 8821;
const ALERTS = [
  { id: 'AL-8821', level: 'critical', title: '中央空调主机负载超限（94%），建议立即降载', device: '中央空调主机', time: '10 分钟前', handled: false },
  { id: 'AL-8820', level: 'warning', title: '风力发电机 W-3 风速波动异常，已自动切入待机', device: '风力发电机 W-3', time: '26 分钟前', handled: false },
  { id: 'AL-8819', level: 'info', title: '储能电池组 B-2 已完成夜间谷时充电', device: '储能电池组 B-2', time: '1 小时前', handled: false },
  { id: 'AL-8818', level: 'warning', title: 'D 区充电桩 06 号直流输出电流偏高', device: '充电桩集群', time: '2 小时前', handled: true },
  { id: 'AL-8817', level: 'info', title: '光伏逆变器 #1 单日发电量突破 1,000 kWh', device: '光伏逆变器 #1', time: '3 小时前', handled: true },
  { id: 'AL-8816', level: 'critical', title: 'A 区配电柜温度偏高（82°C），已通知值班人员', device: 'A 区配电柜', time: '5 小时前', handled: true },
];
const LEVEL_TEXT = { critical: '严重', warning: '警告', info: '提示' };

const ALERT_POOL = [
  { level: 'warning', title: '光伏逆变器 #1 输出功率波动增大（±12%）', device: '光伏逆变器 #1' },
  { level: 'info', title: '储能电池组 B-2 已切换至放电模式', device: '储能电池组 B-2' },
  { level: 'critical', title: 'D 区配电箱 03 号回路电压跌落至 196V', device: 'D 区配电箱' },
  { level: 'warning', title: 'C 区风速下降，风机进入待机模式', device: '风力发电机 W-3' },
  { level: 'info', title: '充电桩集群 06 号桩充电完成，费用已结算', device: '充电桩集群' },
];

/* ================= 图表周期配置 ================= */
const PERIODS = {
  realtime: { label: '实时', n: 40, stepMs: 2000, seed: 11, base: 320, amp: 55, wave: 0.16, phase: 0.5, desc: '园区总负荷 · 单位 kW · 每点 2 秒', fmtX: (d) => fmtClockSec(d) },
  '1h': { label: '1 小时', n: 60, stepMs: 60000, seed: 22, base: 330, amp: 48, wave: 0.28, phase: 1.2, desc: '近 1 小时总负荷 · 每点 1 分钟', fmtX: (d) => `${p2(d.getHours())}:${p2(d.getMinutes())}` },
  '24h': { label: '24 小时', n: 96, stepMs: 900000, seed: 33, base: 300, amp: 95, wave: 0.42, phase: 0.9, desc: '近 24 小时总负荷 · 每点 15 分钟', fmtX: (d) => `${p2(d.getHours())}:${p2(d.getMinutes())}` },
  '7d': { label: '7 天', n: 112, stepMs: 5400000, seed: 44, base: 320, amp: 60, wave: 0.12, phase: 2.4, desc: '近 7 天总负荷 · 每点 90 分钟', fmtX: (d) => `${d.getMonth() + 1}/${d.getDate()}` },
};

function makeSeries(key) {
  const cfg = PERIODS[key];
  const rand = rng(cfg.seed);
  const now = Date.now();
  const data = [];
  for (let i = 0; i < cfg.n; i++) {
    const v = cfg.base + Math.sin(i * cfg.wave + cfg.phase) * cfg.amp + (rand() - 0.5) * cfg.amp * 0.85;
    data.push(clamp(v, 90, 520));
  }
  const labels = [];
  for (let i = 0; i < cfg.n; i++) {
    labels.push(cfg.fmtX(new Date(now - (cfg.n - 1 - i) * cfg.stepMs)));
  }
  return { data, labels };
}

/* ================= KPI 指标卡 ================= */
const KPI_CONFIG = [
  { key: 'power', label: '当前总功率', unit: 'kW', ic: 'zap', color: '#22d3ee', trend: 'up', delta: '4.2%', hint: '较昨日同时段', fmt: (v) => v.toFixed(1), sparkSeed: 7 },
  { key: 'energy', label: '今日累计用电', unit: 'kWh', ic: 'plug', color: '#a78bfa', trend: 'down', delta: '2.8%', hint: '较昨日累计', fmt: (v) => Math.round(v).toLocaleString('zh-CN'), sparkSeed: 8 },
  { key: 'solar', label: '光伏发电量', unit: 'kWh', ic: 'sun', color: '#fbbf24', trend: 'up', delta: '12.6%', hint: '较昨日同时段', fmt: (v) => Math.round(v).toLocaleString('zh-CN'), sparkSeed: 9 },
  { key: 'online', label: '设备在线率', unit: '%', ic: 'cpu', color: '#34d399', trend: 'up', delta: '0.5%', hint: '5 / 6 台在线', fmt: (v) => v.toFixed(1), sparkSeed: 10 },
];

const kpiValues = { power: 0, energy: 2847, solar: 1024, online: 96.8 };
const kpiEls = {};
const kpiSparks = {};

function genSparks(key, base, amp) {
  const rand = rng(KPI_CONFIG.find((k) => k.key === key).sparkSeed * 31);
  const rising = key === 'energy' ? 9 : key === 'solar' ? 7 : 0;
  return Array.from({ length: 28 }, (_, i) => base + i * rising + (rand() - 0.5) * amp);
}

function tweenNum(el, to, fmt, dur = 700) {
  const from = Number(el.dataset.val || 0);
  el.dataset.val = to;
  const t0 = performance.now();
  cancelAnimationFrame(el._raf);
  const step = (t) => {
    const p = Math.min(1, (t - t0) / dur);
    const e = 1 - Math.pow(1 - p, 3);
    el.textContent = fmt(from + (to - from) * e);
    if (p < 1) el._raf = requestAnimationFrame(step);
  };
  el._raf = requestAnimationFrame(step);
}

function renderKpis() {
  const grid = $('#kpiGrid');
  grid.innerHTML = KPI_CONFIG.map((k) => `
    <article class="card kpi" style="--accent:${k.color}" tabindex="0" aria-label="${k.label}：${k.fmt(kpiValues[k.key])} ${k.unit}">
      <div class="kpi-top">
        <span class="kpi-ic" style="--accent:${k.color}">${ICON[k.ic]}</span>
        <span class="trend ${k.trend}">${k.trend === 'up' ? '▲' : '▼'} ${k.delta}</span>
      </div>
      <div class="kpi-val"><span class="num">0</span><span class="unit">${k.unit}</span></div>
      <div class="kpi-label">${k.label}<span class="delta-hint"> · ${k.hint}</span></div>
      <div class="kpi-spark" data-key="${k.key}"></div>
    </article>`).join('');

  KPI_CONFIG.forEach((k) => {
    const card = grid.querySelector(`[data-key="${k.key}"]`).closest('.kpi');
    kpiEls[k.key] = { num: card.querySelector('.num') };
    kpiSparks[k.key] = genSparks(k.key, { power: 330, energy: 2680, solar: 900, online: 96.8 }[k.key], { power: 60, energy: 60, solar: 50, online: 0.9 }[k.key]);
    sparkline(card.querySelector('.kpi-spark'), kpiSparks[k.key], k.color);
    tweenNum(kpiEls[k.key].num, kpiValues[k.key], k.fmt, 1100);
  });
}

function updateKpi(key, to) {
  kpiValues[key] = to;
  const k = KPI_CONFIG.find((x) => x.key === key);
  tweenNum(kpiEls[key].num, to, k.fmt, 650);
}

/* ================= 主功率图表 ================= */
const mainChartEl = $('#mainChart');
const chart = lineChart(mainChartEl, {
  height: 268, color: '#22d3ee', formatY: (v) => Math.round(v),
});

const state = { period: 'realtime', live: true };
const seriesCache = {};
let realtimeData = null;

function applyPeriod(key, animate = true) {
  state.period = key;
  $$('#periodTabs .tab').forEach((t) => t.classList.toggle('active', t.dataset.period === key));
  const { data, labels } = seriesCache[key];
  if (animate) chart.setData(data, labels);
  else chart.setData(data, labels, 1);
  $('#chartSub').textContent = PERIODS[key].desc;
  updateChartFoot();
}

function updateChartFoot() {
  const s = chart.getSeries();
  if (!s.length) return;
  const peak = Math.max(...s).toFixed(1);
  const valley = Math.min(...s).toFixed(1);
  const avg = (s.reduce((a, b) => a + b, 0) / s.length).toFixed(1);
  $('#chartFoot').textContent = `峰值 ${peak} kW · 谷值 ${valley} kW · 均值 ${avg} kW`;
}

/* 实时数据流 */
let lastInjectedTick = 0;
function tickRealtime() {
  if (state.period !== 'realtime' || !state.live) return;
  const cur = realtimeData.data;
  const last = cur[cur.length - 1];
  const next = clamp(last + (Math.random() - 0.5) * 34 + Math.sin(Date.now() / 9000) * 7, 180, 520);
  cur.push(next);
  cur.shift();
  realtimeData.labels.push(fmtClockSec(new Date()));
  realtimeData.labels.shift();
  chart.pushPoint(next, realtimeData.labels[realtimeData.labels.length - 1]);
  updateKpi('power', next);
  kpiSparks.power = [...kpiSparks.power.slice(1), next];
  sparkline($('#kpiGrid .kpi-spark[data-key="power"]'), kpiSparks.power, '#22d3ee');
  updateChartFoot();
}

/* 周期切换 */
$('#periodTabs').addEventListener('click', (e) => {
  const tab = e.target.closest('.tab');
  if (!tab || tab.dataset.period === state.period) return;
  applyPeriod(tab.dataset.period);
});

/* LIVE 暂停 / 恢复 */
const liveToggle = $('#liveToggle');
liveToggle.addEventListener('click', () => {
  state.live = !state.live;
  liveToggle.classList.toggle('paused', !state.live);
  $('#liveTxt').textContent = state.live ? 'LIVE 实时' : '已暂停';
  toast(state.live ? '实时数据流已恢复，每 2 秒自动刷新' : '实时数据流已暂停，图表保持当前画面', 'info');
});

/* ================= 能源构成环形图 ================= */
const donutEl = $('#donut');
donutChart(donutEl, { segments: MIX, size: 190, thickness: 24, onSelect: selectMix });

let deviceSrcFilter = null;

function selectMix(i) {
  const seg = MIX[i];
  deviceSrcFilter = deviceSrcFilter === seg.src ? null : seg.src;
  applyMixFilter();
}

function applyMixFilter() {
  const active = deviceSrcFilter;
  $$('.legend-item').forEach((li) => li.classList.toggle('is-active', li.dataset.src === active));
  const seg = MIX.find((m) => m.src === active);
  $('#donutSub').textContent = active
    ? `今日总供应 ${MIX_TOTAL.toLocaleString('zh-CN')} kWh · 已按「${seg.label}」筛选设备`
    : `今日总供应 ${MIX_TOTAL.toLocaleString('zh-CN')} kWh`;
  renderDevices();
  if (active) toast(`已按「${seg.label}」能源类型筛选设备`, 'info');
  else toast('已清除能源类型筛选', 'success');
}

/* 点击环形图空白处 = 重置筛选 */
donutEl.addEventListener('click', (e) => {
  if (e.target === donutEl.querySelector('svg') && deviceSrcFilter) applyMixFilter();
});

/* 图例（同步筛选） */
const legendEl = $('#donutLegend');
legendEl.innerHTML = MIX.map((m, i) => `
  <li class="legend-item" data-src="${m.src}" style="--c:${m.color}" tabindex="0" role="button" aria-label="按${m.label}筛选设备">
    <span class="dot"></span>${m.label}
    <b>${m.value.toLocaleString('zh-CN')}</b><i>${Math.round((m.value / MIX_TOTAL) * 100)}%</i>
  </li>`).join('');
legendEl.addEventListener('click', (e) => {
  const li = e.target.closest('.legend-item');
  if (li) selectMix(MIX.findIndex((m) => m.src === li.dataset.src));
});
legendEl.addEventListener('keydown', (e) => {
  const li = e.target.closest('.legend-item');
  if (li && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); selectMix(MIX.findIndex((m) => m.src === li.dataset.src)); }
});
$('#donutReset').addEventListener('click', () => {
  if (!deviceSrcFilter) return;
  deviceSrcFilter = null;
  applyMixFilter();
});

/* ================= 设备列表 ================= */
const deviceList = $('#deviceList');
const deviceSub = $('#deviceSub');
const deviceStats = $('#deviceStats');
let searchQuery = '';

const loadClass = (v) => (v >= 85 ? 'high' : v >= 60 ? 'mid' : '');

function renderDevices() {
  const matched = DEVICES.filter((d) => {
    const hitSrc = !deviceSrcFilter || d.src === deviceSrcFilter;
    const hitSearch = !searchQuery || `${d.name}${d.loc}${d.type}`.toLowerCase().includes(searchQuery.toLowerCase());
    return hitSrc && hitSearch;
  });
  const hidden = new Set(DEVICES.filter((d) => !matched.includes(d)).map((d) => d.id));
  deviceList.innerHTML = matched.map((d) => {
    const running = d.status === 'running';
    return `
    <li class="device ${hidden.has(d.id) ? 'hidden' : ''}" data-id="${d.id}" data-status="${d.status}" data-src="${d.src}">
      <div class="d-ic">${ICON[d.icon]}</div>
      <div class="d-main">
        <div class="d-name">${d.name}<span class="pill ${d.status}">${STATUS_TEXT[d.status]}</span></div>
        <div class="d-meta">${d.loc} · ${d.extra}</div>
      </div>
      <div class="d-power">${d.power ? `<b>${d.power.toFixed(1)}</b>kW` : '<b>—</b>'}</div>
      <div class="d-load">
        <div class="bar"><i class="${loadClass(d.load)}" style="width:${d.load}%"></i></div><span>${d.status === 'standby' || d.status === 'offline' ? '—' : d.load + '%'}</span>
      </div>
      <label class="switch" aria-label="启停 ${d.name}">
        <input type="checkbox" ${running ? 'checked' : ''} data-id="${d.id}" ${d.status === 'offline' ? 'disabled' : ''} />
        <span class="track"></span>
      </label>
    </li>`;
  }).join('');

  const running = DEVICES.filter((d) => d.status === 'running').length;
  const warning = DEVICES.filter((d) => d.status === 'warning').length;
  const offline = DEVICES.filter((d) => d.status === 'offline').length;
  deviceStats.innerHTML = `
    <span class="stat-dot" style="background:var(--emerald)" title="${running} 台运行"></span>
    <span class="stat-dot" style="background:var(--amber)" title="${DEVICES.filter(d => d.status === 'standby').length} 台待机"></span>
    <span class="stat-dot" style="background:var(--rose)" title="${warning} 台告警"></span>
    <span class="stat-dot" style="background:var(--text-3)" title="${offline} 台离线"></span>`;

  if (deviceSrcFilter) {
    const seg = MIX.find((m) => m.src === deviceSrcFilter);
    deviceSub.textContent = `已按「${seg.label}」筛选 · ${matched.length} / ${DEVICES.length} 台`;
  } else if (searchQuery) {
    deviceSub.textContent = `搜索「${searchQuery}」· 匹配 ${matched.length} 台`;
  } else {
    deviceSub.textContent = `共 ${DEVICES.length} 台设备 · ${running} 台运行中`;
  }
  $('#deviceBadge').textContent = DEVICES.length;
}

/* 设备启停开关 */
deviceList.addEventListener('change', (e) => {
  const input = e.target.closest('input[type="checkbox"]');
  if (!input) return;
  const d = DEVICES.find((x) => x.id === input.dataset.id);
  if (!d || d.status === 'offline') return;
  const on = input.checked;
  d.status = on ? 'running' : 'standby';
  renderDevices();
  toast(on ? `「${d.name}」已启动，输出正常` : `「${d.name}」已转入待机模式`, on ? 'success' : 'warn');
});

/* 搜索设备 */
const searchInput = $('#searchInput');
let searchTimer = null;
searchInput.addEventListener('input', () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    searchQuery = searchInput.value.trim();
    renderDevices();
  }, 120);
});

/* 键盘快捷键：/ 聚焦搜索，Esc 清空 */
window.addEventListener('keydown', (e) => {
  const typing = /^(INPUT|TEXTAREA)$/.test(document.activeElement.tagName);
  if (e.key === '/' && !typing) {
    e.preventDefault();
    searchInput.focus();
  }
  if (e.key === 'Escape' && document.activeElement === searchInput) {
    searchInput.value = '';
    searchQuery = '';
    renderDevices();
    searchInput.blur();
  }
});

/* ================= 告警列表 ================= */
const alertList = $('#alertList');
const alertSub = $('#alertSub');
let alertFilter = 'all';

function unhandledCount() {
  return ALERTS.filter((a) => !a.handled).length;
}

function updateAlertBadge() {
  const n = unhandledCount();
  const badge = $('#alertBadge');
  badge.textContent = n;
  badge.className = 'nav-badge ' + (n === 0 ? '' : 'danger');
  $('#bnAlertBadge').textContent = n;
  $('#bnAlertBadge').style.display = n ? 'grid' : 'none';
  alertSub.textContent = n ? `${n} 条待处理` : '全部已处理 ✓';
}

function renderAlerts() {
  alertList.innerHTML = ALERTS.map((a) => {
    const show = alertFilter === 'all' || a.level === alertFilter;
    return `
    <li class="alert level-${a.level} ${show ? '' : 'hidden'} ${a.handled ? 'handled' : ''} ${a._new ? 'flash' : ''}" data-id="${a.id}">
      <span class="a-ic">${a.level === 'critical' ? ICON.warn : a.level === 'warning' ? ICON.info : ICON.bell}</span>
      <div class="a-main">
        <div class="a-title">${a.title}</div>
        <div class="a-meta">${a.id} · ${a.time} · ${a.device}</div>
      </div>
      <div class="a-side">
        <span class="pill ${a.handled ? 'handled' : a.level}">${a.handled ? '已确认' : LEVEL_TEXT[a.level]}</span>
        <button class="mini-btn ${a.handled ? 'done' : ''}" data-action="confirm" ${a.handled ? 'disabled' : ''}>${a.handled ? '✓ 已确认' : '确认'}</button>
      </div>
    </li>`;
  }).join('');
  ALERTS.forEach((a) => {
    if (a._new) setTimeout(() => { a._new = false; }, 1100);
  });
  updateAlertBadge();
}

/* 确认告警 */
alertList.addEventListener('click', (e) => {
  const btn = e.target.closest('[data-action="confirm"]');
  if (!btn || btn.disabled) return;
  const a = ALERTS.find((x) => x.id === btn.closest('.alert').dataset.id);
  if (!a) return;
  a.handled = true;
  renderAlerts();
  toast(`告警 ${a.id} 已确认，已同步至运维工单`, 'success');
});

/* 告警级别筛选 */
$('#alertFilters').addEventListener('click', (e) => {
  const chip = e.target.closest('.chip');
  if (!chip) return;
  alertFilter = chip.dataset.level;
  $$('#alertFilters .chip').forEach((c) => c.classList.toggle('active', c === chip));
  renderAlerts();
});

/* 自动注入新告警（模拟实时告警流） */
let lastPoolIdx = -1;
function injectAlert() {
  let i;
  do { i = Math.floor(Math.random() * ALERT_POOL.length); } while (i === lastPoolIdx && ALERT_POOL.length > 1);
  lastPoolIdx = i;
  const item = ALERT_POOL[i];
  const a = {
    id: 'AL-' + (++alertSeq),
    level: item.level, title: item.title, device: item.device,
    time: '刚刚', handled: false, _new: true,
  };
  ALERTS.unshift(a);
  if (ALERTS.length > 8) ALERTS.pop();
  renderAlerts();
  toast(`新告警：${a.title}`, a.level === 'critical' ? 'error' : a.level === 'warning' ? 'warn' : 'info');
}

/* ================= 导航 ================= */
const PAGES = [
  { key: 'overview', label: '总览', icon: 'grid' },
  { key: 'devices', label: '设备管理', icon: 'cpu', badge: 'device' },
  { key: 'alerts', label: '告警中心', icon: 'bell', badge: 'alert' },
  { key: 'reports', label: '报表分析', icon: 'chart' },
  { key: 'settings', label: '系统设置', icon: 'sliders' },
];

function renderNav() {
  $('#navDesktop').innerHTML = PAGES.map((p) => `
    <button class="nav-item ${p.key === 'overview' ? 'is-active' : ''}" data-page="${p.key}">
      ${ICON[p.icon]}<span>${p.label}</span>
      ${p.badge === 'alert' ? `<span class="nav-badge" id="alertBadge"></span>` : p.badge === 'device' ? `<span class="nav-badge" id="deviceBadge">${DEVICES.length}</span>` : ''}
    </button>`).join('');

  $('#bottomNav').innerHTML = PAGES.map((p) => `
    <button class="bn-item ${p.key === 'overview' ? 'is-active' : ''}" data-page="${p.key}">
      ${ICON[p.icon]}<span>${p.label}</span>
      ${p.badge === 'alert' ? `<span class="bn-badge" id="bnAlertBadge"></span>` : ''}
    </button>`).join('');
}

document.addEventListener('click', (e) => {
  const item = e.target.closest('.nav-item, .bn-item');
  if (!item) return;
  const key = item.dataset.page;
  if (key === 'overview') return;
  $$('.nav-item, .bn-item').forEach((n) => n.classList.toggle('is-active', n.dataset.page === key));
  const label = PAGES.find((p) => p.key === key).label;
  toast(`「${label}」为演示入口，当前聚焦能源监控总览`, 'info');
});

/* ================= 刷新按钮 ================= */
$('#refreshBtn').addEventListener('click', function () {
  this.classList.add('spinning');
  setTimeout(() => this.classList.remove('spinning'), 720);
  setTimeout(() => {
    updateKpi('energy', kpiValues.energy + 1.2 + Math.random() * 2.6);
    updateKpi('solar', kpiValues.solar + 0.8 + Math.random() * 1.8);
    updateKpi('online', clamp(kpiValues.online + (Math.random() - 0.45) * 0.4, 94, 99));
    const k1 = KPI_CONFIG.find((k) => k.key === 'energy');
    const k2 = KPI_CONFIG.find((k) => k.key === 'solar');
    kpiSparks.energy = [...kpiSparks.energy.slice(1), kpiValues.energy];
    kpiSparks.solar = [...kpiSparks.solar.slice(1), kpiValues.solar];
    sparkline($('#kpiGrid .kpi-spark[data-key="energy"]'), kpiSparks.energy, k1.color);
    sparkline($('#kpiGrid .kpi-spark[data-key="solar"]'), kpiSparks.solar, k2.color);
    toast(`数据已同步更新 · ${fmtClockSec(new Date())}`, 'success');
  }, 260);
});

/* ================= 时钟 ================= */
function tickClock() {
  const d = new Date();
  $('#clockTime').textContent = fmtClockSec(d);
  $('#clockDate').textContent = `${d.getFullYear()}/${p2(d.getMonth() + 1)}/${p2(d.getDate())} · 周${'日一二三四五六'[d.getDay()]}`;
}

/* ================= 初始化 ================= */
function init() {
  // 预生成各周期数据（功率 KPI 需要实时序列末值）
  Object.keys(PERIODS).forEach((key) => { seriesCache[key] = makeSeries(key); });
  realtimeData = seriesCache.realtime;
  kpiValues.power = realtimeData.data[realtimeData.data.length - 1];

  renderNav();
  renderKpis();
  tickClock();

  chart.setData(realtimeData.data, realtimeData.labels, 1);
  $('#chartSub').textContent = PERIODS.realtime.desc;
  updateChartFoot();

  renderDevices();
  renderAlerts();

  // 定时器
  setInterval(tickClock, 1000);
  setInterval(tickRealtime, 2000);
  setInterval(injectAlert, 26000);
  setTimeout(() => injectAlert(), 9000); // 首条“新告警”演示
}

init();
