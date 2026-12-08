import './style.css'

/* ============================================================
   AURIS ONE — 落地页逻辑
   数据 → 模板 → 交互（配色切换 / 滚动动效 / 购买流程）
   ============================================================ */

const $ = (sel, root = document) => root.querySelector(sel)
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)]
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches

/* ---------- 配色方案 ---------- */

const SCHEMES = [
  {
    id: 'obsidian',
    name: '曜石黑',
    en: 'Obsidian',
    desc: '沉稳曜黑，哑光金属质感，低调中暗藏锋芒。',
    vars: {
      '--bud-a': '#4a4e59',
      '--bud-b': '#16171c',
      '--bud-tip': '#0b0c10',
      '--accent': '#7cc4ff',
      '--accent-hi': '#b9e0ff',
      '--accent-rgb': '124, 196, 255',
    },
  },
  {
    id: 'pearl',
    name: '月光白',
    en: 'Moonlight',
    desc: '温润月白，如釉面般纯净通透，衬托香槟金光泽。',
    vars: {
      '--bud-a': '#fdfdfb',
      '--bud-b': '#d5d2ca',
      '--bud-tip': '#b9b6ae',
      '--accent': '#e9b968',
      '--accent-hi': '#ffdda6',
      '--accent-rgb': '233, 185, 104',
    },
  },
  {
    id: 'alpine',
    name: '远峰蓝',
    en: 'Alpine',
    desc: '晨峰初雪后的天空之色，清澈、辽阔而冷静。',
    vars: {
      '--bud-a': '#7aa3cf',
      '--bud-b': '#2c4a66',
      '--bud-tip': '#182c40',
      '--accent': '#67e3ff',
      '--accent-hi': '#b3f2ff',
      '--accent-rgb': '103, 227, 255',
    },
  },
  {
    id: 'dusk',
    name: '暮光紫',
    en: 'Dusk',
    desc: '暮色渐层的神秘紫调，浪漫且不失高级感。',
    vars: {
      '--bud-a': '#a493cf',
      '--bud-b': '#453963',
      '--bud-tip': '#251d3a',
      '--accent': '#c9a6ff',
      '--accent-hi': '#e6d6ff',
      '--accent-rgb': '201, 166, 255',
    },
  },
]

/* ---------- 购买版本 ---------- */

const BUNDLES = [
  {
    id: 'standard',
    name: '标准版',
    price: 1299,
    was: 1499,
    items: 'AURIS ONE 耳机 ×2 · 充电盒 · Type-C 充电线 · 说明书',
  },
  {
    id: 'plus',
    name: '全能套装',
    price: 1599,
    was: 1898,
    items: '标准版全部内容 + Qi 无线充电板 + 三对替换耳塞 + 旅行硬壳收纳盒',
    rec: '推荐',
  },
]

/* ---------- 图标 ---------- */

const ICONS = {
  anc:
    '<circle cx="5" cy="12" r="1.6"/><path d="M10 8.5a6 6 0 0 1 0 7"/><path d="M14 5.5a10.5 10.5 0 0 1 0 13"/><path d="M18 2.8a15 15 0 0 1 0 18.4"/>',
  battery:
    '<rect x="2.5" y="7" width="16" height="10" rx="3"/><path d="M21.5 10.5v3"/><path d="M11.2 9 9 12h3.4L10.2 15"/>',
  music:
    '<path d="M9 17.5V6.2l10-2v11.3"/><circle cx="6.8" cy="17.5" r="2.3"/><circle cx="16.8" cy="15.5" r="2.3"/>',
  bluetooth: '<path d="M7 7.2 17 17l-5 4V3l5 4L7 16.8"/>',
  orbit:
    '<circle cx="12" cy="12" r="3"/><ellipse cx="12" cy="12" rx="9.5" ry="4.2" transform="rotate(-24 12 12)"/>',
  drop:
    '<path d="M12 3.4s6.2 6.4 6.2 10.6a6.2 6.2 0 0 1-12.4 0C5.8 9.8 12 3.4 12 3.4Z"/><path d="M9.3 14.2a2.7 2.7 0 0 0 2.7 2.7"/>',
  check: '<path d="M4.5 12.5 9.5 17.5 19.5 6.5"/>',
  chevron: '<path d="m6 9 6 6 6-6"/>',
}

function icon(name, size = 20, strokeWidth = 1.7) {
  return `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="${strokeWidth}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name]}</svg>`
}

/* ---------- 产品渲染图（纯 SVG，颜色随 CSS 变量切换） ---------- */

function budSVG(uid, opts = {}) {
  const id = (n) => `bud-${uid}-${n}`
  const aria = opts.decorative
    ? 'aria-hidden="true"'
    : 'role="img" aria-label="AURIS ONE 真无线降噪耳机渲染图"'
  return `<svg class="bud-svg" viewBox="0 0 560 600" ${aria}>
    <defs>
      <linearGradient id="${id('body')}" x1="0" y1="0" x2="0.7" y2="1">
        <stop offset="0" style="stop-color:var(--bud-a)"/>
        <stop offset="1" style="stop-color:var(--bud-b)"/>
      </linearGradient>
      <linearGradient id="${id('stem')}" x1="0" y1="0" x2="1" y2="0.3">
        <stop offset="0" style="stop-color:var(--bud-a)"/>
        <stop offset="0.55" style="stop-color:var(--bud-b)"/>
        <stop offset="1" style="stop-color:var(--bud-tip)"/>
      </linearGradient>
      <radialGradient id="${id('tip')}" cx="0.35" cy="0.3" r="1.1">
        <stop offset="0" style="stop-color:var(--bud-tip)"/>
        <stop offset="1" style="stop-color:var(--bud-b)"/>
      </radialGradient>
      <radialGradient id="${id('glow')}" cx="0.5" cy="0.5" r="0.5">
        <stop offset="0" style="stop-color:var(--accent);stop-opacity:.5"/>
        <stop offset="0.55" style="stop-color:var(--accent);stop-opacity:.14"/>
        <stop offset="1" style="stop-color:var(--accent);stop-opacity:0"/>
      </radialGradient>
      <radialGradient id="${id('shadow')}" cx="0.5" cy="0.5" r="0.5">
        <stop offset="0" stop-color="#000" stop-opacity="0.5"/>
        <stop offset="1" stop-color="#000" stop-opacity="0"/>
      </radialGradient>
      <linearGradient id="${id('case')}" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#35383f"/>
        <stop offset="0.5" stop-color="#1c1e24"/>
        <stop offset="1" stop-color="#0d0e12"/>
      </linearGradient>
    </defs>

    <ellipse cx="280" cy="300" rx="262" ry="252" fill="url(#${id('glow')})"/>

    <g>
      <ellipse cx="280" cy="568" rx="185" ry="24" fill="url(#${id('shadow')})"/>
      <rect x="150" y="400" width="260" height="150" rx="54" fill="url(#${id('case')})" stroke="rgba(255,255,255,0.09)" stroke-width="1.5"/>
      <path d="M154 452 H406" stroke="rgba(0,0,0,0.55)" stroke-width="2.5" fill="none"/>
      <path d="M154 455.5 H406" stroke="rgba(255,255,255,0.06)" stroke-width="1" fill="none"/>
      <ellipse cx="280" cy="415" rx="104" ry="9" fill="rgba(255,255,255,0.05)"/>
      <circle class="led" cx="280" cy="516" r="5" style="fill:var(--accent)"/>
    </g>

    <g class="float-a">
      <g transform="translate(203 206) rotate(-14)">
        <rect x="-19" y="24" width="38" height="132" rx="19" fill="url(#${id('stem')})"/>
        <ellipse cx="0" cy="0" rx="57" ry="65" fill="url(#${id('body')})"/>
        <ellipse cx="23" cy="-30" rx="27" ry="22" transform="rotate(22 23 -30)" fill="url(#${id('tip')})"/>
        <path d="M-38 -18 a45 50 0 0 1 26 -35" fill="none" stroke="rgba(255,255,255,0.5)" stroke-width="6" stroke-linecap="round"/>
        <ellipse cx="-16" cy="-38" rx="12" ry="7" transform="rotate(-28 -16 -38)" fill="rgba(255,255,255,0.22)"/>
        <rect x="-9" y="102" width="18" height="3.5" rx="1.75" fill="rgba(255,255,255,0.25)"/>
        <circle cx="0" cy="140" r="5.5" style="fill:var(--accent)" opacity="0.9"/>
      </g>
    </g>

    <g class="float-b">
      <g transform="translate(362 234) rotate(13)">
        <rect x="-19" y="24" width="38" height="132" rx="19" fill="url(#${id('stem')})"/>
        <ellipse cx="0" cy="0" rx="57" ry="65" fill="url(#${id('body')})"/>
        <ellipse cx="-23" cy="-30" rx="27" ry="22" transform="rotate(-22 -23 -30)" fill="url(#${id('tip')})"/>
        <path d="M38 -18 a45 50 0 0 0 -26 -35" fill="none" stroke="rgba(255,255,255,0.5)" stroke-width="6" stroke-linecap="round"/>
        <ellipse cx="16" cy="-38" rx="12" ry="7" transform="rotate(28 16 -38)" fill="rgba(255,255,255,0.22)"/>
        <rect x="-9" y="102" width="18" height="3.5" rx="1.75" fill="rgba(255,255,255,0.25)"/>
        <circle cx="0" cy="140" r="5.5" style="fill:var(--accent)" opacity="0.9"/>
      </g>
    </g>
  </svg>`
}

/* ---------- 内容数据 ---------- */

const FEATURES = [
  {
    icon: 'anc',
    title: '-50dB 自适应降噪',
    desc: '双馈六麦克风阵列每秒 500 次环境采样，智能匹配降噪深度，通勤、飞行一键入静。',
    metric: '最高 -50 dB',
  },
  {
    icon: 'battery',
    title: '48 小时超长续航',
    desc: '单次聆听 10 小时，搭配充电盒畅听 48 小时；快充 10 分钟，即可再听 4 小时。',
    metric: '10min = 4h',
  },
  {
    icon: 'music',
    title: 'Hi-Res 金标音质',
    desc: '11mm 镀铍振膜搭配 LDAC 高清传输，解析力直达录音室级别，细节纤毫毕现。',
    metric: 'LDAC · 990kbps',
  },
  {
    icon: 'bluetooth',
    title: '蓝牙 5.4 低延迟',
    desc: '双设备同时连接、无缝切换；游戏模式延迟低至 55ms，声画完全同步。',
    metric: '55ms 游戏模式',
  },
  {
    icon: 'orbit',
    title: '空间音频 · 头部追踪',
    desc: '动态头部追踪渲染影院级三维声场，转头之间，舞台始终在正前方。',
    metric: '360° 环绕声场',
  },
  {
    icon: 'drop',
    title: 'IP55 防尘防水',
    desc: '无惧汗水与雨水侵蚀，运动通勤全天候陪伴；同时支持 Qi 无线充电。',
    metric: 'IP55 · Qi 充电',
  },
]

const SPECS = [
  ['发声单元', '11mm 镀铍振膜动圈'],
  ['主动降噪', '最高 -50dB 自适应 ANC'],
  ['单次续航', '10 小时（开启降噪 8 小时）'],
  ['综合续航', '48 小时（含充电盒）'],
  ['快速充电', '充电 10 分钟，聆听 4 小时'],
  ['无线充电', '支持 Qi 协议'],
  ['蓝牙版本', '5.4 · 双设备同时连接'],
  ['音频编码', 'LDAC / AAC / SBC'],
  ['游戏延迟', '低至 55ms'],
  ['防护等级', 'IP55 防尘防水'],
  ['麦克风', '6 麦克风阵列 + 骨声纹'],
  ['重量', '单耳 4.7g · 充电盒 41g'],
]

const MARQUEE_ITEMS = [
  'Hi-Res 金标认证',
  '蓝牙 5.4',
  'LDAC 高清传输',
  '-50dB 自适应降噪',
  '48 小时续航',
  'IP55 防尘防水',
  '空间音频 · 头部追踪',
  'Qi 无线充电',
]

const MODE_DB = {
  深度: '-50.4 dB',
  自适应: '-47.2 dB',
  通透: '环境声 +3dB',
  办公: '-38.6 dB',
}

/* ---------- 模板片段 ---------- */

const fmt = (n) => '¥' + n.toLocaleString('zh-CN')

const varsStyle = (s) =>
  Object.entries(s.vars)
    .map(([k, v]) => `${k}:${v}`)
    .join(';')

const swatchesHTML = SCHEMES.map(
  (s) =>
    `<button type="button" class="swatch" data-scheme="${s.id}" style="--sw-a:${s.vars['--bud-a']};--sw-b:${s.vars['--bud-b']}" aria-label="切换配色：${s.name}" title="${s.name}"></button>`
).join('')

const colorCardsHTML = SCHEMES.map(
  (s) => `<button type="button" class="color-card reveal" data-scheme="${s.id}" style="${varsStyle(s)}" aria-label="选择配色：${s.name}">
      <span class="check">${icon('check', 14, 2.6)}</span>
      <span class="art">${budSVG('card-' + s.id, { decorative: true })}</span>
      <span class="cname">${s.name}</span>
      <span class="cen">${s.en}</span>
    </button>`
).join('')

const bundlesHTML = BUNDLES.map(
  (b, i) => `<label class="bundle${i === 0 ? ' selected' : ''}" data-bundle="${b.id}">
      ${b.rec ? `<span class="rec">${b.rec}</span>` : ''}
      <input type="radio" name="bundle" value="${b.id}"${i === 0 ? ' checked' : ''}/>
      <span class="bundle-top"><b>${b.name}</b><span class="bundle-price">${fmt(b.price)}</span></span>
      <span class="bundle-items">${b.items}</span>
      <span class="bundle-was">原价 ${fmt(b.was)}</span>
    </label>`
).join('')

const featuresHTML = FEATURES.map(
  (f) => `<article class="feature-card reveal">
      <div class="feature-icon">${icon(f.icon, 24)}</div>
      <h3>${f.title}</h3>
      <p>${f.desc}</p>
      <span class="metric">${f.metric}</span>
    </article>`
).join('')

const specsHTML = SPECS.map(
  ([k, v]) => `<div class="spec"><span class="spec-k">${k}</span><span class="spec-v">${v}</span></div>`
).join('')

const marqueeItemsHTML = MARQUEE_ITEMS.map((t) => `<span>${t}<i>✦</i></span>`).join('')

/* ---------- 页面结构 ---------- */

document.querySelector('#app').innerHTML = `
<header class="site-header" id="siteHeader">
  <div class="progress-bar" id="progressBar"></div>
  <div class="container nav-wrap">
    <a href="#top" class="logo" aria-label="AURIS ONE 首页">AURIS<b>ONE</b></a>
    <nav class="main-nav" id="mainNav" aria-label="主导航">
      <a href="#features">产品亮点</a>
      <a href="#anc">降噪科技</a>
      <a href="#colors">配色</a>
      <a href="#specs">规格</a>
    </nav>
    <div class="nav-actions">
      <a href="#buy" class="btn btn-primary btn-sm nav-cta">立即购买</a>
      <button type="button" class="burger" id="burger" aria-label="打开菜单" aria-expanded="false" aria-controls="mainNav">
        <span></span><span></span><span></span>
      </button>
    </div>
  </div>
</header>

<main id="top">
  <!-- Hero -->
  <section class="hero">
    <div class="container hero-grid">
      <div class="hero-copy">
        <p class="eyebrow">AURIS ONE · 旗舰真无线降噪耳机</p>
        <h1 class="hero-title">
          <span class="line">静界之上，</span>
          <span class="line grad-text">声临其境。</span>
        </h1>
        <p class="hero-sub">-50dB 自适应主动降噪、48 小时超长续航、Hi-Res 金标音质。AURIS ONE 将录音室级声场装进耳廓——世界再吵，你也自成一界。</p>
        <div class="hero-price-hint">
          <b>首发价 ¥1,299 起</b>
          <span class="save-pill">限时立省 ¥200</span>
        </div>
        <div class="hero-ctas">
          <a class="btn btn-primary" href="#buy">立即购买</a>
          <a class="btn btn-ghost" href="#features">探索亮点</a>
        </div>
        <div class="scheme-picker">
          <span class="picker-label">配色 · <b data-scheme-name>曜石黑</b></span>
          <div class="swatches">${swatchesHTML}</div>
        </div>
      </div>
      <div class="hero-visual" id="heroVisual">
        ${budSVG('hero')}
        <span class="chip chip-1"><span class="dot"></span><b>-50dB</b>&nbsp;深度降噪</span>
        <span class="chip chip-2"><span class="dot"></span><b>48h</b>&nbsp;超长续航</span>
      </div>
    </div>
    <div class="scroll-hint" aria-hidden="true">SCROLL${icon('chevron', 18)}</div>
  </section>

  <!-- 跑马灯 -->
  <div class="marquee" aria-hidden="true">
    <div class="marquee-track">
      ${marqueeItemsHTML}${marqueeItemsHTML}
    </div>
  </div>

  <!-- 产品亮点 -->
  <section class="section" id="features">
    <div class="container">
      <div class="section-head center reveal">
        <p class="eyebrow">产品亮点</p>
        <h2 class="section-title">六大旗舰体验，一次到位</h2>
        <p class="section-sub">从降噪、音质到续航与防护，AURIS ONE 在每一个维度都不妥协。</p>
      </div>
      <div class="features-grid" data-stagger>${featuresHTML}</div>
    </div>
  </section>

  <!-- 降噪科技 -->
  <section class="section" id="anc">
    <div class="container split">
      <div class="split-copy reveal">
        <p class="eyebrow">降噪科技</p>
        <h2 class="section-title">把世界调成静音，<br/>只留下音乐。</h2>
        <p>双馈六麦克风阵列实时监测环境噪声，自适应算法每秒调节 500 次，降噪深度最高 -50dB。四种场景模式一键切换——从地铁轰鸣到高原风声，都能还你一片纯净声场。</p>
        <div class="stat-chips">
          <span class="stat-chip"><b>-50dB</b><span>降噪深度</span></span>
          <span class="stat-chip"><b>6 麦克风</b><span>阵列拾音</span></span>
          <span class="stat-chip"><b>0.3s</b><span>模式切换</span></span>
        </div>
        <div class="anc-modes" id="ancModes" role="group" aria-label="降噪模式">
          <button type="button" class="mode-tag" data-mode="深度">深度降噪</button>
          <button type="button" class="mode-tag on" data-mode="自适应">自适应</button>
          <button type="button" class="mode-tag" data-mode="通透">通透模式</button>
          <button type="button" class="mode-tag" data-mode="办公">办公模式</button>
        </div>
      </div>
      <div class="split-media reveal">
        <div class="eq-panel">
          <div class="eq-head">
            <span class="live"><i></i>环境噪声实时抑制中</span>
            <span class="db" id="dbLabel">${MODE_DB['自适应']}</span>
          </div>
          <div class="eq" id="eqBars" aria-hidden="true"></div>
          <div class="eq-foot"><span>20Hz</span><span>1kHz</span><span>20kHz</span></div>
        </div>
      </div>
    </div>
  </section>

  <!-- 持久续航 -->
  <section class="section" id="battery">
    <div class="container split flip">
      <div class="split-copy reveal">
        <p class="eyebrow">持久续航</p>
        <h2 class="section-title">一次充电，<br/>聆听一整周。</h2>
        <p>620mAh 充电盒可为 AURIS ONE 提供三次满充：单次佩戴聆听 10 小时，综合续航长达 48 小时。支持 Qi 无线充电与快充协议——出门前插上 10 分钟，就能再听 4 小时。</p>
        <div class="stat-chips">
          <span class="stat-chip"><b>620mAh</b><span>充电盒电池</span></span>
          <span class="stat-chip"><b>Qi</b><span>无线充电</span></span>
          <span class="stat-chip"><b>Type-C</b><span>快充接口</span></span>
        </div>
      </div>
      <div class="split-media battery-media reveal">
        <div class="ring-wrap">
          <svg viewBox="0 0 200 200" aria-hidden="true">
            <circle class="ring-bg" cx="100" cy="100" r="84"/>
            <circle class="ring-fg" cx="100" cy="100" r="84"/>
          </svg>
          <div class="ring-center">
            <b><span data-count="48">0</span><em>h</em></b>
            <span>综合续航</span>
          </div>
        </div>
        <div class="battery-stats">
          <div class="battery-stat"><b><span data-count="10">0</span><em>h</em></b><span>单次续航</span></div>
          <div class="battery-stat"><b><span data-count="10">0</span><em>min</em></b><span>快充时长</span></div>
          <div class="battery-stat"><b><span data-count="4">0</span><em>h</em></b><span>快充可听</span></div>
        </div>
      </div>
    </div>
  </section>

  <!-- 配色 -->
  <section class="section colors-section" id="colors">
    <div class="container">
      <div class="section-head center reveal">
        <p class="eyebrow">个性配色</p>
        <h2 class="section-title">四种配色，各有气场</h2>
        <p class="section-sub">点选任意配色，全站实时同步预览——包括上方产品渲染与下方购买区。</p>
      </div>
      <p class="scheme-current reveal">当前配色 · <b data-scheme-name>曜石黑</b> —— <span data-scheme-desc>${SCHEMES[0].desc}</span></p>
      <div class="color-grid" data-stagger>${colorCardsHTML}</div>
    </div>
  </section>

  <!-- 规格 -->
  <section class="section" id="specs">
    <div class="container">
      <div class="section-head center reveal">
        <p class="eyebrow">技术规格</p>
        <h2 class="section-title">参数，同样漂亮</h2>
      </div>
      <div class="specs reveal">
        ${specsHTML}
        <p class="spec-note">* 续航与降噪数据来自 AURIS 声学实验室，实际表现可能因使用环境略有差异。</p>
      </div>
    </div>
  </section>

  <!-- 购买 -->
  <section class="section buy-section" id="buy">
    <div class="container">
      <div class="section-head center reveal">
        <p class="eyebrow">立即拥有</p>
        <h2 class="section-title">把 AURIS ONE 带回家</h2>
        <p class="section-sub">官方直营 · 现货速发 · 首发限时优惠</p>
      </div>
      <div class="buy-card reveal">
        <div class="buy-visual">
          ${budSVG('buy')}
          <span class="visual-tag">当前配色 · <b data-scheme-name>曜石黑</b></span>
          <div class="swatches">${swatchesHTML}</div>
        </div>
        <div class="buy-info">
          <h3>AURIS ONE 真无线降噪耳机</h3>
          <div class="price-row">
            <span class="price" id="unitPrice">${fmt(BUNDLES[0].price)}</span>
            <span class="price-was" id="unitWas">${fmt(BUNDLES[0].was)}</span>
            <span class="badge-save" id="saveBadge">限时省 ¥200</span>
          </div>
          <p class="launch-note">首发限时优惠 · 12 月 12 日截止 · 支持 12 期分期免息</p>
          <div class="bundles" role="radiogroup" aria-label="选择版本">${bundlesHTML}</div>
          <div class="buy-row">
            <div class="qty" aria-label="购买数量">
              <button type="button" id="qtyMinus" aria-label="减少数量">−</button>
              <output id="qtyValue" aria-live="polite">1</output>
              <button type="button" id="qtyPlus" aria-label="增加数量">＋</button>
            </div>
            <div class="total-row">
              <span class="label">合计</span>
              <strong id="totalPrice">${fmt(BUNDLES[0].price)}</strong>
              <s id="totalWas">${fmt(BUNDLES[0].was)}</s>
            </div>
          </div>
          <div class="buy-actions">
            <button type="button" class="btn btn-primary btn-lg" id="buyBtn">立即购买</button>
            <button type="button" class="btn btn-ghost btn-lg" id="cartBtn">加入购物车</button>
          </div>
          <div class="trust-row">
            <span class="trust-item">${icon('check', 16, 2.2)}顺丰次日达</span>
            <span class="trust-item">${icon('check', 16, 2.2)}30 天无理由退货</span>
            <span class="trust-item">${icon('check', 16, 2.2)}2 年只换不修</span>
            <span class="trust-item">${icon('check', 16, 2.2)}官方正品保障</span>
          </div>
        </div>
      </div>
    </div>
  </section>
</main>

<footer class="site-footer">
  <div class="container">
    <div class="footer-grid">
      <div class="footer-brand">
        <a href="#top" class="logo">AURIS<b>ONE</b></a>
        <p>AURIS 声学实验室出品。我们相信，好的声音不该被喧嚣打扰——为热爱音乐的人，造一副安静的耳机。</p>
      </div>
      <div class="footer-col">
        <h4>产品</h4>
        <a href="#features">产品亮点</a>
        <a href="#colors">个性配色</a>
        <a href="#specs">技术规格</a>
        <a href="#buy">立即购买</a>
      </div>
      <div class="footer-col">
        <h4>支持</h4>
        <a href="#">使用指南</a>
        <a href="#">保修政策</a>
        <a href="#">固件更新</a>
        <a href="#">联系客服</a>
      </div>
      <div class="footer-col">
        <h4>公司</h4>
        <a href="#">关于 AURIS</a>
        <a href="#">新闻中心</a>
        <a href="#">加入我们</a>
        <a href="#">线下门店</a>
      </div>
    </div>
    <div class="footer-bottom">
      <span>© 2026 AURIS Acoustics. 保留所有权利。</span>
      <span class="legal"><a href="#">隐私政策</a><a href="#">服务条款</a><a href="#">Cookie 设置</a></span>
    </div>
  </div>
</footer>

<div class="toast" id="toast" role="status" aria-live="polite">
  <span class="toast-icon">✓</span>
  <span id="toastMsg"></span>
</div>
`

/* ============================================================
   交互逻辑
   ============================================================ */

/* ---------- Toast ---------- */

const toast = $('#toast')
const toastMsg = $('#toastMsg')
let toastTimer

function showToast(msg) {
  toastMsg.textContent = msg
  toast.classList.add('show')
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => toast.classList.remove('show'), 3200)
}

/* ---------- 配色切换（全站同步） ---------- */

let currentScheme = SCHEMES[0]

function applyScheme(id, { announce = false } = {}) {
  const s = SCHEMES.find((x) => x.id === id) || SCHEMES[0]
  currentScheme = s
  const rootStyle = document.documentElement.style
  for (const [k, v] of Object.entries(s.vars)) rootStyle.setProperty(k, v)
  $$('[data-scheme]').forEach((el) =>
    el.classList.toggle('active', el.dataset.scheme === s.id)
  )
  $$('[data-scheme-name]').forEach((el) => (el.textContent = s.name))
  $$('[data-scheme-desc]').forEach((el) => (el.textContent = s.desc))
  if (announce) showToast(`已切换配色：${s.name} · ${s.en}`)
}

document.addEventListener('click', (e) => {
  const trigger = e.target.closest('[data-scheme]')
  if (!trigger) return
  applyScheme(trigger.dataset.scheme, {
    announce: trigger.classList.contains('color-card'),
  })
})

/* ---------- 购买区逻辑 ---------- */

let qty = 1
let bundleId = BUNDLES[0].id

function updatePurchase() {
  const b = BUNDLES.find((x) => x.id === bundleId)
  $('#qtyValue').textContent = qty
  $('#unitPrice').textContent = fmt(b.price)
  $('#unitWas').textContent = fmt(b.was)
  $('#saveBadge').textContent = `限时省 ${fmt(b.was - b.price)}`
  $('#totalPrice').textContent = fmt(b.price * qty)
  $('#totalWas').textContent = fmt(b.was * qty)
  $$('.bundle').forEach((el) =>
    el.classList.toggle('selected', el.dataset.bundle === bundleId)
  )
}

$$('.bundle input').forEach((input) =>
  input.addEventListener('change', () => {
    bundleId = input.value
    updatePurchase()
  })
)

$('#qtyMinus').addEventListener('click', () => {
  if (qty > 1) {
    qty--
    updatePurchase()
  }
})

$('#qtyPlus').addEventListener('click', () => {
  if (qty < 9) {
    qty++
    updatePurchase()
  } else {
    showToast('单笔订单最多购买 9 件')
  }
})

$('#buyBtn').addEventListener('click', () => {
  const b = BUNDLES.find((x) => x.id === bundleId)
  showToast(
    `订单已锁定：AURIS ONE · ${currentScheme.name} · ${b.name} ×${qty}，合计 ${fmt(b.price * qty)}`
  )
})

$('#cartBtn').addEventListener('click', () => {
  showToast('已加入购物车，结算时自动应用首发优惠')
})

/* ---------- 导航：滚动状态 / 进度条 / 视差 ---------- */

const header = $('#siteHeader')
const burger = $('#burger')
const progressBar = $('#progressBar')
const heroVisual = $('#heroVisual')

burger.addEventListener('click', () => {
  const open = header.classList.toggle('nav-open')
  burger.setAttribute('aria-expanded', String(open))
  burger.setAttribute('aria-label', open ? '关闭菜单' : '打开菜单')
})

$$('#mainNav a').forEach((a) =>
  a.addEventListener('click', () => {
    header.classList.remove('nav-open')
    burger.setAttribute('aria-expanded', 'false')
    burger.setAttribute('aria-label', '打开菜单')
  })
)

let ticking = false

function onScroll() {
  const y = window.scrollY
  header.classList.toggle('scrolled', y > 24)
  const max = document.documentElement.scrollHeight - window.innerHeight
  progressBar.style.width = (max > 0 ? (y / max) * 100 : 0) + '%'
  if (!reducedMotion && heroVisual && y < window.innerHeight * 1.2) {
    heroVisual.style.transform = `translateY(${y * 0.1}px)`
  }
  ticking = false
}

window.addEventListener(
  'scroll',
  () => {
    if (!ticking) {
      ticking = true
      requestAnimationFrame(onScroll)
    }
  },
  { passive: true }
)

/* ---------- 滚动显现 + 数字动画 ---------- */

function animateCount(el) {
  const target = parseFloat(el.dataset.count)
  const dec = parseInt(el.dataset.decimals || '0', 10)
  if (reducedMotion) {
    el.textContent = target.toFixed(dec)
    return
  }
  const dur = 1600
  const t0 = performance.now()
  const tick = (now) => {
    const p = Math.min(1, (now - t0) / dur)
    const eased = 1 - Math.pow(1 - p, 3)
    el.textContent = (target * eased).toFixed(dec)
    if (p < 1) requestAnimationFrame(tick)
  }
  requestAnimationFrame(tick)
}

const revealIO = new IntersectionObserver(
  (entries) => {
    for (const en of entries) {
      if (!en.isIntersecting) continue
      en.target.classList.add('in')
      $$('[data-count]', en.target).forEach((c) => {
        if (c.dataset.done) return
        c.dataset.done = '1'
        animateCount(c)
      })
      revealIO.unobserve(en.target)
    }
  },
  { threshold: 0.15, rootMargin: '0px 0px -40px 0px' }
)

$$('.reveal').forEach((el) => revealIO.observe(el))

/* 同组元素错峰显现 */
$$('[data-stagger]').forEach((group) => {
  [...group.children].forEach((child, i) => {
    child.style.transitionDelay = `${Math.min(i, 6) * 70}ms`
  })
})

/* ---------- 导航高亮（scrollspy） ---------- */

const navLinks = $$('#mainNav a[href^="#"]')
const spyTargets = navLinks
  .map((a) => $(a.getAttribute('href')))
  .filter(Boolean)

const spyIO = new IntersectionObserver(
  (entries) => {
    entries.forEach((en) => {
      if (!en.isIntersecting) return
      navLinks.forEach((a) =>
        a.classList.toggle('active', a.getAttribute('href') === '#' + en.target.id)
      )
    })
  },
  { rootMargin: '-40% 0px -55% 0px' }
)

spyTargets.forEach((t) => spyIO.observe(t))

/* ---------- 降噪均衡器动画 ---------- */

const eqBars = $('#eqBars')
if (eqBars) {
  const bars = []
  for (let i = 0; i < 30; i++) {
    const h = (0.25 + Math.random() * 0.75).toFixed(2)
    const d = (Math.random() * 1.4).toFixed(2)
    const dur = (0.8 + Math.random() * 0.9).toFixed(2)
    bars.push(`<span style="--h:${h};--d:${d}s;--dur:${dur}s"></span>`)
  }
  eqBars.innerHTML = bars.join('')
}

/* 降噪模式切换 */
$$('#ancModes .mode-tag').forEach((btn) =>
  btn.addEventListener('click', () => {
    $$('#ancModes .mode-tag').forEach((b) => b.classList.toggle('on', b === btn))
    $('#dbLabel').textContent = MODE_DB[btn.dataset.mode]
  })
)

/* ---------- 初始化 ---------- */

/* 支持通过 ?scheme=xxx 分享指定配色 */
const urlScheme = new URLSearchParams(location.search).get('scheme')
const initialScheme =
  urlScheme && SCHEMES.some((s) => s.id === urlScheme) ? urlScheme : SCHEMES[0].id

applyScheme(initialScheme)
updatePurchase()
onScroll()