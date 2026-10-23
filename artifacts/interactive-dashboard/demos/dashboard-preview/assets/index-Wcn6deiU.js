(function(){let e=document.createElement(`link`).relList;if(e&&e.supports&&e.supports(`modulepreload`))return;for(let e of document.querySelectorAll(`link[rel="modulepreload"]`))n(e);new MutationObserver(e=>{for(let t of e)if(t.type===`childList`)for(let e of t.addedNodes)e.tagName===`LINK`&&e.rel===`modulepreload`&&n(e)}).observe(document,{childList:!0,subtree:!0});function t(e){let t={};return e.integrity&&(t.integrity=e.integrity),e.referrerPolicy&&(t.referrerPolicy=e.referrerPolicy),t.credentials=e.crossOrigin===`use-credentials`?`include`:e.crossOrigin===`anonymous`?`omit`:`same-origin`,t}function n(e){if(e.ep)return;e.ep=!0;let n=t(e);fetch(e.href,n)}})();var e={metrics:{totalEnergy:{value:2847,unit:`MWh`,change:12.5,dir:`up`},currentPower:{value:1248,unit:`MW`,change:3.2,dir:`up`},solarOutput:{value:386,unit:`MW`,change:8.7,dir:`down`},gridLoad:{value:72,unit:`%`,change:1.4,dir:`up`}},chartData:[],chartPeriod:`24h`,devices:[{name:`风力涡轮机 A-07`,detail:`转速 14.2 rpm · 输出 2.4 MW`,icon:`🌬️`,status:`online`},{name:`太阳能阵列 B-12`,detail:`效率 87% · 辐照度 820 W/m²`,icon:`☀️`,status:`online`},{name:`储能系统 C-03`,detail:`SOC 76% · 充放电 180 MW`,icon:`🔋`,status:`online`},{name:`燃气轮机 D-09`,detail:`负载 62% · 排气温度 485°C`,icon:`🔥`,status:`warning`},{name:`变电站 E-05`,detail:`母线电压 220 kV · 电流 840 A`,icon:`⚡`,status:`offline`},{name:`水力发电机 F-11`,detail:`水头 85m · 流量 12 m³/s`,icon:`💧`,status:`online`}],alerts:[{severity:`critical`,message:`变电站 E-05 断路器跳闸 — 需立即检查`,time:`2 分钟前`},{severity:`warning`,message:`燃气轮机 D-09 排气温度超出正常范围`,time:`15 分钟前`},{severity:`info`,message:`太阳能阵列 B-12 日发电量创本月新高`,time:`1 小时前`},{severity:`warning`,message:`储能系统 C-03 充电速率低于预期`,time:`2 小时前`},{severity:`info`,message:`风力涡轮机 A-07 完成定期维护`,time:`3 小时前`}],toastId:0};function t(e){let t=e===`24h`?24:e===`7d`?7:30,n=[],r=Date.now(),i=e===`24h`?36e5:864e5;for(let e=t;e>=0;e--){let t=r-e*i,a=800+Math.sin(e*.5)*200+Math.sin(e*.15)*150,o=(Math.random()-.5)*120,s=Math.max(200,Math.round(a+o));n.push({time:t,value:s})}return n}function n(e,t,n){let r=e.getContext(`2d`),i=window.devicePixelRatio||1,a=e.getBoundingClientRect();e.width=a.width*i,e.height=a.height*i,r.scale(i,i);let o=a.width,s=a.height,c={top:20,bottom:25,left:40,right:16};if(t.length<2)return;let l=t.map(e=>e.value),u=Math.min(...l)*.85,d=Math.max(...l)*1.15,f=d-u||1,p=e=>c.left+e/(t.length-1)*(o-c.left-c.right),m=e=>c.top+(1-(e-u)/f)*(s-c.top-c.bottom);r.clearRect(0,0,o,s),r.strokeStyle=`#141b2b`,r.lineWidth=1;for(let e=0;e<=4;e++){let t=c.top+e/4*(s-c.top-c.bottom);r.beginPath(),r.moveTo(c.left,t),r.lineTo(o-c.right,t),r.stroke();let n=d-e/4*f;r.fillStyle=`#3a4a62`,r.font=`9px system-ui, sans-serif`,r.textAlign=`right`,r.fillText(Math.round(n).toLocaleString(),c.left-6,t+3)}let h=r.createLinearGradient(0,c.top,0,s-c.bottom);h.addColorStop(0,`rgba(0, 212, 255, 0.25)`),h.addColorStop(.5,`rgba(0, 212, 255, 0.08)`),h.addColorStop(1,`rgba(0, 212, 255, 0)`),r.beginPath(),r.moveTo(p(0),s-c.bottom);for(let e=0;e<t.length;e++)r.lineTo(p(e),m(t[e].value));r.lineTo(p(t.length-1),s-c.bottom),r.closePath(),r.fillStyle=h,r.fill(),r.beginPath();for(let e=0;e<t.length;e++){let n=p(e),i=m(t[e].value);e===0?r.moveTo(n,i):r.lineTo(n,i)}r.strokeStyle=`#00d4ff`,r.lineWidth=2.5,r.lineJoin=`round`,r.lineCap=`round`,r.stroke(),r.shadowColor=`rgba(0, 212, 255, 0.3)`,r.shadowBlur=8,r.beginPath();for(let e=0;e<t.length;e++){let n=p(e),i=m(t[e].value);e===0?r.moveTo(n,i):r.lineTo(n,i)}r.strokeStyle=`rgba(0, 212, 255, 0.15)`,r.lineWidth=6,r.stroke(),r.shadowBlur=0;let g=p(t.length-1),_=m(t[t.length-1].value);r.beginPath(),r.arc(g,_,4,0,Math.PI*2),r.fillStyle=`#00d4ff`,r.fill(),r.beginPath(),r.arc(g,_,6,0,Math.PI*2),r.strokeStyle=`rgba(0, 212, 255, 0.3)`,r.lineWidth=2,r.stroke();let v=n===`24h`?6:7,y=Math.max(1,Math.floor((t.length-1)/v));r.fillStyle=`#3a4a62`,r.font=`9px system-ui, sans-serif`,r.textAlign=`center`;for(let e=0;e<t.length;e+=y){let i=new Date(t[e].time),a=n===`24h`?`${i.getHours().toString().padStart(2,`0`)}:00`:`${i.getMonth()+1}/${i.getDate()}`;r.fillText(a,p(e),s-4)}r.save(),r.fillStyle=`#3a4a62`,r.font=`9px system-ui, sans-serif`,r.textAlign=`center`,r.translate(10,s/2),r.rotate(-Math.PI/2),r.fillText(`功率 (MW)`,0,0),r.restore()}function r(){let t=document.getElementById(`metrics-grid`);t.innerHTML=[{key:`totalEnergy`,label:`总发电量`,icon:`⚡`,cls:`energy`},{key:`currentPower`,label:`当前功率`,icon:`📊`,cls:`power`},{key:`solarOutput`,label:`太阳能输出`,icon:`☀️`,cls:`solar`},{key:`gridLoad`,label:`电网负载`,icon:`🔌`,cls:`grid`}].map(t=>{let n=e.metrics[t.key],r=n.dir===`up`?`↑`:`↓`;return`
      <div class="metric-card ${t.cls}" data-metric="${t.key}" tabindex="0" role="button" aria-label="${t.label}: ${n.value}${n.unit}">
        <div class="metric-header">
          <span class="metric-label">${t.label}</span>
          <span class="metric-icon">${t.icon}</span>
        </div>
        <div class="metric-value">
          ${n.value.toLocaleString()}<span class="unit">${n.unit}</span>
        </div>
        <span class="metric-change ${n.dir}">${r} ${Math.abs(n.change)}%</span>
      </div>
    `}).join(``),t.querySelectorAll(`.metric-card`).forEach(e=>{e.addEventListener(`click`,()=>{c(`📊`,`${e.querySelector(`.metric-label`).textContent}: ${e.querySelector(`.metric-value`).textContent.trim()}`)})})}function i(){let t=document.getElementById(`device-list`);t.innerHTML=e.devices.map(e=>`
    <div class="device-item" data-device="${e.name}" tabindex="0" role="button">
      <div class="device-icon ${e.status}">${e.icon}</div>
      <div class="device-info">
        <div class="device-name">${e.name}</div>
        <div class="device-detail">${e.detail}</div>
      </div>
      <div class="device-status">
        <span class="dot ${e.status}"></span>
        <span class="label ${e.status}">${e.status===`online`?`在线`:e.status===`offline`?`离线`:`告警`}</span>
      </div>
    </div>
  `).join(``),t.querySelectorAll(`.device-item`).forEach(e=>{e.addEventListener(`click`,()=>{let t=e.dataset.device;c(`🔧`,`已选择设备: ${t}`)})})}function a(){let t=document.getElementById(`alert-list`);t.innerHTML=e.alerts.map((e,t)=>`
    <div class="alert-item" data-index="${t}" tabindex="0" role="button">
      <div class="alert-severity ${e.severity}"></div>
      <div class="alert-content">
        <div class="alert-message">${e.message}</div>
        <div class="alert-time">${e.time}</div>
      </div>
      <span class="alert-action" data-dismiss="${t}" aria-label="关闭告警">✕</span>
    </div>
  `).join(``),t.querySelectorAll(`.alert-item`).forEach(t=>{t.addEventListener(`click`,n=>{if(n.target.dataset.dismiss!==void 0){let t=parseInt(n.target.dataset.dismiss),r=e.alerts[t].message;e.alerts.splice(t,1),a(),c(`✅`,`已关闭告警: ${r.substring(0,20)}...`);return}let r=parseInt(t.dataset.index);c(`🔔`,e.alerts[r].message)})})}function o(){let r=document.getElementById(`chart-container`),i=r.querySelector(`canvas`);r.querySelector(`.chart-tooltip`);let a;i?a=i:(a=document.createElement(`canvas`),r.appendChild(a)),e.chartData.length===0&&(e.chartData=t(e.chartPeriod)),n(a,e.chartData,e.chartPeriod),document.querySelectorAll(`.chart-btn`).forEach(t=>{t.classList.toggle(`active`,t.dataset.period===e.chartPeriod)})}function s(){let e=document.getElementById(`status-bar-time`);e&&(e.textContent=new Date().toLocaleString(`zh-CN`,{hour12:!1}))}function c(t,n){let r=document.getElementById(`toast-container`),i=++e.toastId,a=document.createElement(`div`);a.className=`toast`,a.id=`toast-${i}`,a.innerHTML=`<span class="toast-icon">${t}</span><span>${n}</span>`,r.appendChild(a),setTimeout(()=>{a.classList.add(`out`),setTimeout(()=>a.remove(),300)},3e3)}function l(){Object.keys(e.metrics).forEach(t=>{let n=e.metrics[t],r=(Math.random()-.45)*(t===`gridLoad`?1.5:15);n.value=Math.max(0,Math.round((n.value+r)*10)/10),Math.random()<.05&&(n.dir=n.dir===`up`?`down`:`up`,n.change=Math.round(Math.random()*15*10)/10)}),r();let t=(e.chartData[e.chartData.length-1]?.time||Date.now())+(e.chartPeriod===`24h`?36e5:864e5)/24,n=800+Math.sin(t*1e-5)*200+Math.sin(t*3e-6)*150,i=(Math.random()-.5)*100,l=Math.max(200,Math.round(n+i));e.chartData.push({time:t,value:l});let u=e.chartPeriod===`24h`?48:60;if(e.chartData.length>u&&(e.chartData=e.chartData.slice(-u)),o(),s(),Math.random()<.08){let t=[{severity:`warning`,message:`检测到电网频率波动 — 正在自动调节`,time:`刚刚`},{severity:`info`,message:`风力涡轮机 A-07 输出功率 ${(200+Math.random()*300).toFixed(0)} kW`,time:`刚刚`},{severity:`warning`,message:`环境温度升高 — 冷却系统负载 ${(60+Math.random()*30).toFixed(0)}%`,time:`刚刚`}],n=t[Math.floor(Math.random()*t.length)];e.alerts.unshift(n),e.alerts.length>8&&e.alerts.pop(),a(),c(`🔔`,`新告警: ${n.message}`)}}function u(){let e=document.getElementById(`hamburger`),t=document.getElementById(`sidebar`),n=document.getElementById(`sidebar-overlay`);function r(r){t.classList.toggle(`open`,r),e.classList.toggle(`open`,r),n.classList.toggle(`show`,r),document.body.style.overflow=r?`hidden`:``}e.addEventListener(`click`,()=>{r(!t.classList.contains(`open`))}),n.addEventListener(`click`,()=>r(!1)),document.querySelectorAll(`.nav-item`).forEach(e=>{e.addEventListener(`click`,()=>{document.querySelectorAll(`.nav-item`).forEach(e=>e.classList.remove(`active`)),e.classList.add(`active`),c(`📍`,`导航到: ${e.querySelector(`span:last-child`).textContent}`),r(!1)})})}function d(){document.querySelectorAll(`.chart-btn`).forEach(n=>{n.addEventListener(`click`,()=>{let r=n.dataset.period;r!==e.chartPeriod&&(e.chartPeriod=r,e.chartData=t(r),o(),c(`📈`,`切换至 ${r===`24h`?`24小时`:r===`7d`?`7天`:`30天`} 视图`))})})}var f;function p(){clearTimeout(f),f=setTimeout(()=>{o()},200)}function m(){let t=document.getElementById(`app`);t.innerHTML=`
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
              <span class="section-badge">${e.devices.filter(e=>e.status===`online`).length} 在线</span>
            </div>
            <div class="device-list" id="device-list"></div>
          </div>

          <!-- Alerts -->
          <div class="alert-section">
            <div class="section-header">
              <span class="section-title">🔔 告警列表</span>
              <span class="section-badge" style="background:rgba(239,68,68,0.1);color:#ef4444">${e.alerts.filter(e=>e.severity===`critical`).length} 紧急</span>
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
            <span>⚡ 总设备: ${e.devices.length}</span>
            <span>🔔 活跃告警: ${e.alerts.length}</span>
          </div>
        </div>
      </main>
    </div>

    <!-- Toast Container -->
    <div class="toast-container" id="toast-container"></div>
  `}function h(){m(),e.chartData=t(e.chartPeriod),r(),o(),i(),a(),s(),u(),d(),window.addEventListener(`resize`,p),setInterval(l,3e3),setTimeout(()=>{c(`👋`,`欢迎使用能源监控系统 · 数据实时更新中`)},500)}document.addEventListener(`DOMContentLoaded`,h);