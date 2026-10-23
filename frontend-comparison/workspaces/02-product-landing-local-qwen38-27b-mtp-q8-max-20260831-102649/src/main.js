import './style.css'

const $ = (s, el = document) => el.querySelector(s)
const $$ = (s, el = document) => [...el.querySelectorAll(s)]
const prefersReduced = matchMedia('(prefers-reduced-motion: reduce)').matches

/* ================= 配色数据 ================= */
const VARIANTS = [
  {
    id: 'obsidian',
    name: '曜石黑',
    tag: '哑光深空',
    desc: '深邃哑光涂层，低调而克制，是多数人的第一选择。',
    check: '#f5f5fa',
    vars: {
      '--accent': '#7fa8ff',
      '--accent-2': '#5d7ce8',
      '--accent-ink': '#0a1220',
      '--glow': 'rgba(127, 168, 255, 0.34)',
      '--hp-cup-hi': '#3b3b47',
      '--hp-cup-main': '#232330',
      '--hp-cup-lo': '#0f0f16',
      '--hp-band-hi': '#33333e',
      '--hp-band-lo': '#1a1a22',
      '--hp-pad-hi': '#26262e',
      '--hp-pad-lo': '#0b0b10',
      '--hp-plate': '#15151d',
      '--hp-cushion': '#101017',
    },
  },
  {
    id: 'moonstone',
    name: '月岩白',
    tag: '暖调陶瓷',
    desc: '暖调陶瓷白，如月光落在岩石上，干净而温润。',
    check: '#2a2118',
    vars: {
      '--accent': '#ffb45e',
      '--accent-2': '#ef8f3c',
      '--accent-ink': '#2b1602',
      '--glow': 'rgba(255, 176, 94, 0.35)',
      '--hp-cup-hi': '#ffffff',
      '--hp-cup-main': '#e9e6de',
      '--hp-cup-lo': '#c3beb0',
      '--hp-band-hi': '#f4f1ea',
      '--hp-band-lo': '#d7d2c4',
      '--hp-pad-hi': '#f0ede6',
      '--hp-pad-lo': '#cec9bb',
      '--hp-plate': '#ddd8cc',
      '--hp-cushion': '#cfc9bb',
    },
  },
  {
    id: 'violet',
    name: '暮光紫',
    tag: '渐变夜幕',
    desc: '暮色般的紫调，随光线流转出深空的渐变层次。',
    check: '#f5f0ff',
    vars: {
      '--accent': '#b18cff',
      '--accent-2': '#8a63f0',
      '--accent-ink': '#150a2e',
      '--glow': 'rgba(160, 120, 255, 0.4)',
      '--hp-cup-hi': '#6a5b95',
      '--hp-cup-main': '#4b3f70',
      '--hp-cup-lo': '#2c2447',
      '--hp-band-hi': '#5c4f85',
      '--hp-band-lo': '#372e55',
      '--hp-pad-hi': '#514579',
      '--hp-pad-lo': '#251d3d',
      '--hp-plate': '#372f56',
      '--hp-cushion': '#2a2244',
    },
  },
  {
    id: 'glacier',
    name: '冰川蓝',
    tag: '极地晨光',
    desc: '极地冰川的蓝，冷静清澈，自带一份疏离的高级感。',
    check: '#06222e',
    vars: {
      '--accent': '#6fd8ff',
      '--accent-2': '#3fb0e8',
      '--accent-ink': '#03222f',
      '--glow': 'rgba(110, 210, 255, 0.4)',
      '--hp-cup-hi': '#4c7396',
      '--hp-cup-main': '#33516f',
      '--hp-cup-lo': '#1d344c',
      '--hp-band-hi': '#42658a',
      '--hp-band-lo': '#24405c',
      '--hp-pad-hi': '#3a5876',
      '--hp-pad-lo': '#1a2f46',
      '--hp-plate': '#28415c',
      '--hp-cushion': '#1e3550',
    },
  },
]

const state = { color: 0, qty: 1, cart: 0 }

/* ================= 耳机 SVG ================= */
function hpSVG(u) {
  return `
<svg viewBox="40 128 440 424" role="img" aria-label="AURA X1 无线头戴耳机">
  <defs>
    <linearGradient id="hpb${u}" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" class="hp-stop" style="stop-color:var(--hp-band-hi)"/>
      <stop offset="1" class="hp-stop" style="stop-color:var(--hp-band-lo)"/>
    </linearGradient>
    <radialGradient id="hpc${u}" cx="0.34" cy="0.28" r="0.95">
      <stop offset="0" class="hp-stop" style="stop-color:var(--hp-cup-hi)"/>
      <stop offset="0.55" class="hp-stop" style="stop-color:var(--hp-cup-main)"/>
      <stop offset="1" class="hp-stop" style="stop-color:var(--hp-cup-lo)"/>
    </radialGradient>
    <radialGradient id="hpp${u}" cx="0.4" cy="0.32" r="1">
      <stop offset="0" class="hp-stop" style="stop-color:var(--hp-pad-hi)"/>
      <stop offset="1" class="hp-stop" style="stop-color:var(--hp-pad-lo)"/>
    </radialGradient>
    <radialGradient id="hps${u}" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0" stop-color="rgba(0,0,0,0.4)"/>
      <stop offset="1" stop-color="rgba(0,0,0,0)"/>
    </radialGradient>
  </defs>

  <ellipse cx="260" cy="514" rx="185" ry="26" fill="url(#hps${u})"/>

  <path d="M118 310 C118 116 402 116 402 310" fill="none" stroke="url(#hpb${u})" stroke-width="44" stroke-linecap="round"/>
  <path class="hp-cushion-line" d="M146 306 C146 148 374 148 374 306" fill="none" stroke="var(--hp-cushion)" stroke-width="20" stroke-linecap="round" opacity="0.9"/>
  <path d="M128 292 C128 128 392 128 392 292" fill="none" stroke="rgba(255,255,255,0.13)" stroke-width="5" stroke-linecap="round" opacity="0.55"/>

  <rect x="97" y="290" width="42" height="84" rx="17" fill="url(#hpb${u})"/>
  <rect x="381" y="290" width="42" height="84" rx="17" fill="url(#hpb${u})"/>
  <line class="hp-notch" x1="106" y1="308" x2="130" y2="308"/>
  <line class="hp-notch" x1="390" y1="308" x2="414" y2="308"/>

  <g>
    <ellipse cx="118" cy="408" rx="68" ry="88" fill="url(#hpc${u})"/>
    <ellipse class="hp-edge" cx="118" cy="408" rx="68" ry="88" fill="none" stroke-width="1.5"/>
    <ellipse cx="118" cy="408" rx="48" ry="66" fill="url(#hpp${u})"/>
    <ellipse class="hp-plate" cx="118" cy="408" rx="30" ry="45" fill="var(--hp-plate)"/>
  </g>
  <g>
    <ellipse cx="402" cy="408" rx="68" ry="88" fill="url(#hpc${u})"/>
    <ellipse class="hp-edge" cx="402" cy="408" rx="68" ry="88" fill="none" stroke-width="1.5"/>
    <ellipse cx="402" cy="408" rx="48" ry="66" fill="url(#hpp${u})"/>
    <ellipse class="hp-plate" cx="402" cy="408" rx="30" ry="45" fill="var(--hp-plate)"/>
    <circle class="hp-led" cx="402" cy="440" r="4"/>
    <text class="hp-brand" x="402" y="404" text-anchor="middle">AURA</text>
  </g>
</svg>`
}

let uid = 0
$$('.hp-slot').forEach((el) => {
  el.innerHTML = hpSVG(++uid)
})

/* ================= 配色切换 ================= */
const colorName = $('#colorName')
const colorDesc = $('#colorDesc')
const buyColorName = $('#buyColorName')
const metaTheme = $('meta[name="theme-color"]')

function applyVariant(i) {
  state.color = i
  const v = VARIANTS[i]
  const root = document.documentElement
  for (const [k, val] of Object.entries(v.vars)) root.style.setProperty(k, val)
  $$('.swatch').forEach((s) => {
    const on = +s.dataset.i === i
    s.classList.toggle('active', on)
    s.setAttribute('aria-checked', String(on))
  })
  colorName.textContent = v.name
  colorName.setAttribute('data-tag', v.tag)
  colorDesc.textContent = v.desc
  buyColorName.textContent = v.name
}

function buildSwatches(rootEl) {
  VARIANTS.forEach((v, i) => {
    const b = document.createElement('button')
    b.type = 'button'
    b.className = 'swatch'
    b.dataset.i = String(i)
    b.setAttribute('role', 'radio')
    b.setAttribute('aria-label', `${v.name}配色`)
    b.title = v.name
    b.style.background = `linear-gradient(135deg, ${v.vars['--hp-cup-hi']}, ${v.vars['--hp-cup-main']} 55%, ${v.vars['--hp-cup-lo']})`
    b.style.setProperty('--check', v.check)
    b.addEventListener('click', () => applyVariant(i))
    rootEl.appendChild(b)
  })
}

buildSwatches($('#swatchesColor'))
buildSwatches($('#swatchesBuy'))
applyVariant(0)

/* ================= 深浅色主题 ================= */
const themeBtn = $('#themeBtn')

function setTheme(t) {
  document.documentElement.dataset.theme = t
  themeBtn.setAttribute('aria-pressed', String(t === 'light'))
  try {
    localStorage.setItem('aura-theme', t)
    metaTheme.setAttribute('content', t === 'light' ? '#f4f3ef' : '#08080d')
  } catch {}
}

try {
  const stored = localStorage.getItem('aura-theme')
  const urlTheme = new URLSearchParams(location.search).get('theme')
  if (urlTheme === 'light' || urlTheme === 'dark') setTheme(urlTheme)
  else if (stored === 'light') setTheme('light')
} catch {}

themeBtn.addEventListener('click', () => {
  setTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark')
})

/* ================= 滚动：导航 / 视差 ================= */
const nav = $('#nav')
const hpParallax = $('#hpParallax')
let ticking = false

function onScroll() {
  const y = window.scrollY
  nav.classList.toggle('scrolled', y > 24)
  if (!prefersReduced && hpParallax) {
    const h = window.innerHeight
    if (y < h * 1.3) {
      hpParallax.style.transform = `translate3d(0, ${Math.min(y * 0.16, 150)}px, 0)`
    }
  }
  ticking = false
}

window.addEventListener('scroll', () => {
  if (!ticking) {
    ticking = true
    requestAnimationFrame(onScroll)
  }
}, { passive: true })
onScroll()

/* ================= 滚动入场动画 ================= */
const revealEls = $$('.reveal')

if (prefersReduced || !('IntersectionObserver' in window)) {
  revealEls.forEach((el) => el.classList.add('in'))
} else {
  const io = new IntersectionObserver(
    (entries) => {
      entries.forEach((en) => {
        if (en.isIntersecting) {
          en.target.classList.add('in')
          io.unobserve(en.target)
        }
      })
    },
    { threshold: 0.16, rootMargin: '0px 0px -7% 0px' }
  )
  revealEls.forEach((el) => io.observe(el))
}

/* ================= 数字滚动 ================= */
function runCount(el) {
  const target = parseFloat(el.dataset.count)
  const dec = parseInt(el.dataset.decimals || '0', 10)
  const pre = el.dataset.prefix || ''
  const suf = el.dataset.suffix || ''
  if (prefersReduced) {
    el.textContent = pre + target.toFixed(dec) + suf
    return
  }
  const dur = 1500
  const t0 = performance.now()
  function tick(t) {
    const p = Math.min((t - t0) / dur, 1)
    const e = 1 - Math.pow(1 - p, 3)
    el.textContent = pre + (target * e).toFixed(dec) + suf
    if (p < 1) requestAnimationFrame(tick)
  }
  requestAnimationFrame(tick)
}

const counters = $$('[data-count]')
if ('IntersectionObserver' in window && !prefersReduced) {
  const io2 = new IntersectionObserver(
    (entries) => {
      entries.forEach((en) => {
        if (en.isIntersecting) {
          runCount(en.target)
          io2.unobserve(en.target)
        }
      })
    },
    { threshold: 0.5 }
  )
  counters.forEach((el) => io2.observe(el))
}

/* ================= 购买区 ================= */
const toastEl = $('#toast')
let toastTimer

function toast(msg) {
  toastEl.textContent = msg
  toastEl.classList.add('show')
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => toastEl.classList.remove('show'), 2800)
}

const qtyVal = $('#qtyVal')
function setQty(n) {
  state.qty = Math.max(1, Math.min(9, n))
  qtyVal.textContent = state.qty
}

$('#qtyMinus').addEventListener('click', () => setQty(state.qty - 1))
$('#qtyPlus').addEventListener('click', () => setQty(state.qty + 1))

const cartPill = $('#cartPill')
const cartBadge = $('#cartBadge')

function bumpPill() {
  cartPill.hidden = false
  cartPill.classList.remove('bump')
  void cartPill.offsetWidth
  cartPill.classList.add('bump')
}

$('#addCart').addEventListener('click', () => {
  state.cart += state.qty
  cartBadge.textContent = state.cart
  bumpPill()
  toast(`已加入购物袋 · ${VARIANTS[state.color].name} × ${state.qty}`)
})

$('#buyNow').addEventListener('click', () => {
  toast(`已为你锁定 ${VARIANTS[state.color].name} × ${state.qty}，即将前往结算（演示）`)
})

/* ================= 移动端菜单 ================= */
const burger = $('#burger')
const mobileMenu = $('#mobileMenu')

function setMenu(open) {
  document.body.classList.toggle('menu-open', open)
  burger.setAttribute('aria-expanded', String(open))
  mobileMenu.setAttribute('aria-hidden', String(!open))
  document.body.style.overflow = open ? 'hidden' : ''
}

burger.addEventListener('click', () => setMenu(!document.body.classList.contains('menu-open')))
$$('#mobileMenu a').forEach((a) => a.addEventListener('click', () => setMenu(false)))
window.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && document.body.classList.contains('menu-open')) setMenu(false)
})
