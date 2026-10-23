import './style.css'

// ===== State =====
const state = {
  metrics: {
    totalEnergy: { value: 2847, unit: 'MWh', change: 12.5, dir: 'up' },
    currentPower: { value: 1248, unit: 'MW', change: 3.2, dir: 'up' },
    solarOutput: { value: 386, unit: 'MW', change: 8.7, dir: 'down' },
    gridLoad: { value: 72, unit: '%', change: 1.4, dir: 'up' },
  },
  chartData: [],
  chartPeriod: '24h',
  devices: [
    { name: '风力涡轮机 A-07', detail: '转速 14.2 rpm · 输出 2.4 MW', icon: '🌬️', status: 'online' },
    { name: '太阳能阵列 B-12', detail: '效率 87% · 辐照度 820 W/m²', icon: '☀️', status: 'online' },
    { name: '储能系统 C-03', detail: 'SOC 76% · 充放电 180 MW', icon: '🔋', status: 'online' },
    { name: '燃气轮机 D-09', detail: '负载 62% · 排气温度 485°C', icon: '🔥', status: 'warning' },
    { name: '变电站 E-05', detail: '母线电压 220 kV · 电流 840 A', icon: '⚡', status: 'offline' },
    { name: '水力发电机 F-11', detail: '水头 85m · 流量 12 m³/s', icon: '💧', status: 'online' },
  ],
  alerts: [
    { severity: 'critical', message: '变电站 E-05 断路器跳闸 — 需立即检查', time: '2 分钟前' },
    { severity: 'warning', message: '燃气轮机 D-09 排气温度超出正常范围', time: '15 分钟前' },
    { severity: 'info', message: '太阳能阵列 B-12 日发电量创本月新高', time: '1 小时前' },
    { severity: 'warning', message: '储能系统 C-03 充电速率低于预期', time: '2 小时前' },
    { severity: 'info', message: '风力涡轮机 A-07 完成定期维护', time: '3 小时前' },
  ],
  toastId: 0,
};

// ===== Chart Data Generator =====
function generateChartData(period) {
  const points = period === '24h' ? 24 : period === '7d' ? 7 : 30;
  const data = [];
  const now = Date.now();
  const interval = period === '24h' ? 3600000 : period === '7d' ? 86400000 : 86400000;

  for (let i = points; i >= 0; i--) {
    const t = now - i * interval;
    const base = 800 + Math.sin(i * 0.5) * 200 + Math.sin(i * 0.15) * 150;
    const noise = (Math.random() - 0.5) * 120;
    const val = Math.max(200, Math.round(base + noise));
    data.push({ time: t, value: val });
  }
  return data;
}

// ===== Draw Chart =====
function drawChart(canvas, data, period) {
  const ctx = canvas.getContext('2d');
  const dpr = window.devicePixelRatio || 1;
  const rect = canvas.getBoundingClientRect();
  canvas.width = rect.width * dpr;
  canvas.height = rect.height * dpr;
  ctx.scale(dpr, dpr);

  const W = rect.width;
  const H = rect.height;
  const pad = { top: 20, bottom: 25, left: 40, right: 16 };

  if (data.length < 2) return;

  const values = data.map(d => d.value);
  const minV = Math.min(...values) * 0.85;
  const maxV = Math.max(...values) * 1.15;
  const range = maxV - minV || 1;

  const toX = (i) => pad.left + (i / (data.length - 1)) * (W - pad.left - pad.right);
  const toY = (v) => pad.top + (1 - (v - minV) / range) * (H - pad.top - pad.bottom);

  // Grid lines
  ctx.clearRect(0, 0, W, H);
  ctx.strokeStyle = '#141b2b';
  ctx.lineWidth = 1;
  for (let i = 0; i <= 4; i++) {
    const y = pad.top + (i / 4) * (H - pad.top - pad.bottom);
    ctx.beginPath();
    ctx.moveTo(pad.left, y);
    ctx.lineTo(W - pad.right, y);
    ctx.stroke();
    // Label
    const v = maxV - (i / 4) * range;
    ctx.fillStyle = '#3a4a62';
    ctx.font = '9px system-ui, sans-serif';
    ctx.textAlign = 'right';
    ctx.fillText(Math.round(v).toLocaleString(), pad.left - 6, y + 3);
  }

  // Gradient fill
  const grad = ctx.createLinearGradient(0, pad.top, 0, H - pad.bottom);
  grad.addColorStop(0, 'rgba(0, 212, 255, 0.25)');
  grad.addColorStop(0.5, 'rgba(0, 212, 255, 0.08)');
  grad.addColorStop(1, 'rgba(0, 212, 255, 0)');
  ctx.beginPath();
  ctx.moveTo(toX(0), H - pad.bottom);
  for (let i = 0; i < data.length; i++) {
    ctx.lineTo(toX(i), toY(data[i].value));
  }
  ctx.lineTo(toX(data.length - 1), H - pad.bottom);
  ctx.closePath();
  ctx.fillStyle = grad;
  ctx.fill();

  // Line
  ctx.beginPath();
  for (let i = 0; i < data.length; i++) {
    const x = toX(i);
    const y = toY(data[i].value);
    if (i === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  }
  ctx.strokeStyle = '#00d4ff';
  ctx.lineWidth = 2.5;
  ctx.lineJoin = 'round';
  ctx.lineCap = 'round';
  ctx.stroke();

  // Glow
  ctx.shadowColor = 'rgba(0, 212, 255, 0.3)';
  ctx.shadowBlur = 8;
  ctx.beginPath();
  for (let i = 0; i < data.length; i++) {
    const x = toX(i);
    const y = toY(data[i].value);
    if (i === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  }
  ctx.strokeStyle = 'rgba(0, 212, 255, 0.15)';
  ctx.lineWidth = 6;
  ctx.stroke();
  ctx.shadowBlur = 0;

  // Dots on last point
  const lastX = toX(data.length - 1);
  const lastY = toY(data[data.length - 1].value);
  ctx.beginPath();
  ctx.arc(lastX, lastY, 4, 0, Math.PI * 2);
  ctx.fillStyle = '#00d4ff';
  ctx.fill();
  ctx.beginPath();
  ctx.arc(lastX, lastY, 6, 0, Math.PI * 2);
  ctx.strokeStyle = 'rgba(0, 212, 255, 0.3)';
  ctx.lineWidth = 2;
  ctx.stroke();

  // X-axis labels
  const labelCount = period === '24h' ? 6 : 7;
  const step = Math.max(1, Math.floor((data.length - 1) / labelCount));
  ctx.fillStyle = '#3a4a62';
  ctx.font = '9px system-ui, sans-serif';
  ctx.textAlign = 'center';
  for (let i = 0; i < data.length; i += step) {
    const d = new Date(data[i].time);
    const label = period === '24h'
      ? `${d.getHours().toString().padStart(2, '0')}:00`
      : `${d.getMonth() + 1}/${d.getDate()}`;
    ctx.fillText(label, toX(i), H - 4);
  }

  // Y-axis label
  ctx.save();
  ctx.fillStyle = '#3a4a62';
  ctx.font = '9px system-ui, sans-serif';
  ctx.textAlign = 'center';
  ctx.translate(10, H / 2);
  ctx.rotate(-Math.PI / 2);
  ctx.fillText('功率 (MW)', 0, 0);
  ctx.restore();
}

// ===== Render Functions =====
function renderMetrics() {
  const grid = document.getElementById('metrics-grid');
  const cards = [
    { key: 'totalEnergy', label: '总发电量', icon: '⚡', cls: 'energy' },
    { key: 'currentPower', label: '当前功率', icon: '📊', cls: 'power' },
    { key: 'solarOutput', label: '太阳能输出', icon: '☀️', cls: 'solar' },
    { key: 'gridLoad', label: '电网负载', icon: '🔌', cls: 'grid' },
  ];

  grid.innerHTML = cards.map(c => {
    const m = state.metrics[c.key];
    const arrow = m.dir === 'up' ? '↑' : '↓';
    return `
      <div class="metric-card ${c.cls}" data-metric="${c.key}" tabindex="0" role="button" aria-label="${c.label}: ${m.value}${m.unit}">
        <div class="metric-header">
          <span class="metric-label">${c.label}</span>
          <span class="metric-icon">${c.icon}</span>
        </div>
        <div class="metric-value">
          ${m.value.toLocaleString()}<span class="unit">${m.unit}</span>
        </div>
        <span class="metric-change ${m.dir}">${arrow} ${Math.abs(m.change)}%</span>
      </div>
    `;
  }).join('');

  // Click feedback
  grid.querySelectorAll('.metric-card').forEach(el => {
    el.addEventListener('click', () => {
      showToast('📊', `${el.querySelector('.metric-label').textContent}: ${el.querySelector('.metric-value').textContent.trim()}`);
    });
  });
}

function renderDevices() {
  const list = document.getElementById('device-list');
  list.innerHTML = state.devices.map(d => `
    <div class="device-item" data-device="${d.name}" tabindex="0" role="button">
      <div class="device-icon ${d.status}">${d.icon}</div>
      <div class="device-info">
        <div class="device-name">${d.name}</div>
        <div class="device-detail">${d.detail}</div>
      </div>
      <div class="device-status">
        <span class="dot ${d.status}"></span>
        <span class="label ${d.status}">${d.status === 'online' ? '在线' : d.status === 'offline' ? '离线' : '告警'}</span>
      </div>
    </div>
  `).join('');

  list.querySelectorAll('.device-item').forEach(el => {
    el.addEventListener('click', () => {
      const name = el.dataset.device;
      showToast('🔧', `已选择设备: ${name}`);
    });
  });
}

function renderAlerts() {
  const list = document.getElementById('alert-list');
  list.innerHTML = state.alerts.map((a, i) => `
    <div class="alert-item" data-index="${i}" tabindex="0" role="button">
      <div class="alert-severity ${a.severity}"></div>
      <div class="alert-content">
        <div class="alert-message">${a.message}</div>
        <div class="alert-time">${a.time}</div>
      </div>
      <span class="alert-action" data-dismiss="${i}" aria-label="关闭告警">✕</span>
    </div>
  `).join('');

  list.querySelectorAll('.alert-item').forEach(el => {
    el.addEventListener('click', (e) => {
      if (e.target.dataset.dismiss !== undefined) {
        const idx = parseInt(e.target.dataset.dismiss);
        const msg = state.alerts[idx].message;
        state.alerts.splice(idx, 1);
        renderAlerts();
        showToast('✅', `已关闭告警: ${msg.substring(0, 20)}...`);
        return;
      }
      const idx = parseInt(el.dataset.index);
      showToast('🔔', state.alerts[idx].message);
    });
  });
}

function renderChart() {
  const container = document.getElementById('chart-container');
  const existingCanvas = container.querySelector('canvas');
  const existingTooltip = container.querySelector('.chart-tooltip');

  let canvas;
  if (existingCanvas) {
    canvas = existingCanvas;
  } else {
    canvas = document.createElement('canvas');
    container.appendChild(canvas);
  }

  // Ensure data
  if (state.chartData.length === 0) {
    state.chartData = generateChartData(state.chartPeriod);
  }

  drawChart(canvas, state.chartData, state.chartPeriod);

  // Update active button
  document.querySelectorAll('.chart-btn').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.period === state.chartPeriod);
  });
}

function renderStatusBar() {
  const el = document.getElementById('status-bar-time');
  if (el) {
    const now = new Date();
    el.textContent = now.toLocaleString('zh-CN', { hour12: false });
  }
}

// ===== Toast =====
function showToast(icon, message) {
  const container = document.getElementById('toast-container');
  const id = ++state.toastId;
  const toast = document.createElement('div');
  toast.className = 'toast';
  toast.id = `toast-${id}`;
  toast.innerHTML = `<span class="toast-icon">${icon}</span><span>${message}</span>`;
  container.appendChild(toast);

  setTimeout(() => {
    toast.classList.add('out');
    setTimeout(() => toast.remove(), 300);
  }, 3000);
}

// ===== Real-time Updates =====
function simulateRealtime() {
  // Update metrics with small random changes
  Object.keys(state.metrics).forEach(key => {
    const m = state.metrics[key];
    const delta = (Math.random() - 0.45) * (key === 'gridLoad' ? 1.5 : 15);
    m.value = Math.max(0, Math.round((m.value + delta) * 10) / 10);
    // Randomly flip direction
    if (Math.random() < 0.05) {
      m.dir = m.dir === 'up' ? 'down' : 'up';
      m.change = Math.round(Math.random() * 15 * 10) / 10;
    }
  });
  renderMetrics();

  // Add new chart data point
  const lastTime = state.chartData[state.chartData.length - 1]?.time || Date.now();
  const interval = state.chartPeriod === '24h' ? 3600000 : 86400000;
  const newTime = lastTime + interval / 24; // Simulate faster updates
  const base = 800 + Math.sin(newTime * 0.00001) * 200 + Math.sin(newTime * 0.000003) * 150;
  const noise = (Math.random() - 0.5) * 100;
  const newVal = Math.max(200, Math.round(base + noise));
  state.chartData.push({ time: newTime, value: newVal });

  // Keep window size
  const maxPoints = state.chartPeriod === '24h' ? 48 : 60;
  if (state.chartData.length > maxPoints) {
    state.chartData = state.chartData.slice(-maxPoints);
  }

  renderChart();
  renderStatusBar();

  // Random alert simulation
  if (Math.random() < 0.08) {
    const alerts = [
      { severity: 'warning', message: '检测到电网频率波动 — 正在自动调节', time: '刚刚' },
      { severity: 'info', message: `风力涡轮机 A-07 输出功率 ${(200 + Math.random() * 300).toFixed(0)} kW`, time: '刚刚' },
      { severity: 'warning', message: `环境温度升高 — 冷却系统负载 ${(60 + Math.random() * 30).toFixed(0)}%`, time: '刚刚' },
    ];
    const alert = alerts[Math.floor(Math.random() * alerts.length)];
    state.alerts.unshift(alert);
    if (state.alerts.length > 8) state.alerts.pop();
    renderAlerts();
    showToast('🔔', `新告警: ${alert.message}`);
  }
}

// ===== Sidebar Navigation =====
function initSidebar() {
  const hamburger = document.getElementById('hamburger');
  const sidebar = document.getElementById('sidebar');
  const overlay = document.getElementById('sidebar-overlay');

  function toggleSidebar(open) {
    sidebar.classList.toggle('open', open);
    hamburger.classList.toggle('open', open);
    overlay.classList.toggle('show', open);
    document.body.style.overflow = open ? 'hidden' : '';
  }

  hamburger.addEventListener('click', () => {
    toggleSidebar(!sidebar.classList.contains('open'));
  });

  overlay.addEventListener('click', () => toggleSidebar(false));

  // Nav items interaction
  document.querySelectorAll('.nav-item').forEach(item => {
    item.addEventListener('click', () => {
      document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
      item.classList.add('active');
      showToast('📍', `导航到: ${item.querySelector('span:last-child').textContent}`);
      toggleSidebar(false);
    });
  });
}

// ===== Chart Controls =====
function initChartControls() {
  document.querySelectorAll('.chart-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      const period = btn.dataset.period;
      if (period === state.chartPeriod) return;
      state.chartPeriod = period;
      state.chartData = generateChartData(period);
      renderChart();
      showToast('📈', `切换至 ${period === '24h' ? '24小时' : period === '7d' ? '7天' : '30天'} 视图`);
    });
  });
}

// ===== Window Resize =====
let resizeTimer;
function handleResize() {
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(() => {
    renderChart();
  }, 200);
}

// ===== Build DOM =====
function buildApp() {
  const app = document.getElementById('app');
  app.innerHTML = `
    <div class="app-shell">
      <!-- Sidebar -->
      <aside class="sidebar" id="sidebar">
        <div class="sidebar-header">
          <div class="sidebar-logo">⚡</div>
          <span class="sidebar-title">EnergyMonitor</span>
        </div>
        <nav class="sidebar-nav">
          <a class="nav-item active" href="#">
            <span class="nav-icon">📊</span>
            <span>总览仪表盘</span>
          </a>
          <a class="nav-item" href="#">
            <span class="nav-icon">📈</span>
            <span>发电分析</span>
          </a>
          <a class="nav-item" href="#">
            <span class="nav-icon">🔋</span>
            <span>储能管理</span>
          </a>
          <a class="nav-item" href="#">
            <span class="nav-icon">🏭</span>
            <span>设备列表</span>
          </a>
          <a class="nav-item" href="#">
            <span class="nav-icon">🔔</span>
            <span>告警中心</span>
          </a>
          <a class="nav-item" href="#">
            <span class="nav-icon">⚙️</span>
            <span>系统设置</span>
          </a>
        </nav>
        <div class="sidebar-footer">v2.4.1 · 系统运行正常</div>
      </aside>

      <!-- Overlay -->
      <div class="sidebar-overlay" id="sidebar-overlay"></div>

      <!-- Main -->
      <main class="main-content">
        <!-- Top Bar -->
        <div class="top-bar">
          <div class="top-bar-left">
            <button class="hamburger" id="hamburger" aria-label="切换菜单">
              <span class="hamburger-bar"></span>
              <span class="hamburger-bar"></span>
              <span class="hamburger-bar"></span>
            </button>
            <h1>⚡ 能源监控仪表盘</h1>
          </div>
          <div class="top-bar-right">
            <span class="status-dot"></span>
            <span class="status-text">系统在线 · 数据实时更新</span>
          </div>
        </div>

        <!-- Metrics -->
        <div class="metrics-grid" id="metrics-grid"></div>

        <!-- Chart -->
        <div class="chart-section">
          <div class="chart-header">
            <span class="chart-title">📈 功率输出趋势</span>
            <div class="chart-controls">
              <button class="chart-btn active" data-period="24h">24H</button>
              <button class="chart-btn" data-period="7d">7D</button>
              <button class="chart-btn" data-period="30d">30D</button>
            </div>
          </div>
          <div class="chart-container" id="chart-container"></div>
        </div>

        <!-- Bottom Grid -->
        <div class="bottom-grid">
          <!-- Devices -->
          <div class="device-section">
            <div class="section-header">
              <span class="section-title">🔧 设备状态</span>
              <span class="section-badge">${state.devices.filter(d => d.status === 'online').length} 在线</span>
            </div>
            <div class="device-list" id="device-list"></div>
          </div>

          <!-- Alerts -->
          <div class="alert-section">
            <div class="section-header">
              <span class="section-title">🔔 告警列表</span>
              <span class="section-badge" style="background:rgba(239,68,68,0.1);color:#ef4444">${state.alerts.filter(a => a.severity === 'critical').length} 紧急</span>
            </div>
            <div class="alert-list" id="alert-list"></div>
          </div>
        </div>

        <!-- Status Bar -->
        <div class="status-bar">
          <div class="status-bar-left">
            <span>🔄 最后更新: <span id="status-bar-time"></span></span>
            <span>📡 数据源: SCADA · IoT Hub</span>
          </div>
          <div class="status-bar-right">
            <span>⚡ 总设备: ${state.devices.length}</span>
            <span>🔔 活跃告警: ${state.alerts.length}</span>
          </div>
        </div>
      </main>
    </div>

    <!-- Toast Container -->
    <div class="toast-container" id="toast-container"></div>
  `;
}

// ===== Init =====
function init() {
  buildApp();
  state.chartData = generateChartData(state.chartPeriod);
  renderMetrics();
  renderChart();
  renderDevices();
  renderAlerts();
  renderStatusBar();
  initSidebar();
  initChartControls();
  window.addEventListener('resize', handleResize);

  // Real-time update every 3 seconds
  setInterval(simulateRealtime, 3000);

  // Welcome toast
  setTimeout(() => {
    showToast('👋', '欢迎使用能源监控系统 · 数据实时更新中');
  }, 500);
}

document.addEventListener('DOMContentLoaded', init);
