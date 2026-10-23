import './style.css'

const COLOR_NAMES = {
  black: '曜石黑',
  silver: '月光银',
  blue: '深海蓝',
  pink: '暮霞粉',
}
const PRICE_PER_UNIT = 2299

/* ---------- 配色切换 ---------- */
const THEMES = ['black', 'silver', 'blue', 'pink']
let currentColor = 'black'

const colorButtons = document.querySelectorAll('[data-color]')

function applyColor(color) {
  currentColor = color
  document.documentElement.classList.remove(...THEMES.map((t) => `theme-${t}`))
  document.documentElement.classList.add(`theme-${color}`)
  // 高亮所有对应的色块
  colorButtons.forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.color === color)
    if (btn.classList.contains('buy-swatch')) {
      btn.setAttribute('aria-checked', btn.dataset.color === color ? 'true' : 'false')
    }
  })
  const label = document.getElementById('selectedColor')
  if (label) label.textContent = COLOR_NAMES[color]
  // 主题色微调：让页面氛围跟随机身颜色（仅在蓝色/粉色启用彩色氛围）
  const accent =
    color === 'blue' ? '#7aa2ff'
    : color === 'pink' ? '#e59bb0'
    : color === 'silver' ? '#a8b2c2'
    : '#8a91a5'
  document.documentElement.style.setProperty('--accent', accent)
}

colorButtons.forEach((btn) => {
  btn.addEventListener('click', () => applyColor(btn.dataset.color))
})

applyColor('black')

/* ---------- 滚动入场动效 ---------- */
const revealEls = document.querySelectorAll('.reveal')
const io = new IntersectionObserver(
  (entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        entry.target.classList.add('in-view')
        io.unobserve(entry.target) // 只播放一次
      }
    })
  },
  { threshold: 0.15, rootMargin: '0px 0px -8% 0px' }
)
revealEls.forEach((el, i) => {
  // 网格内的元素做轻微交错
  if (el.matches('.features__grid .reveal, .gallery__row .reveal')) {
    el.style.setProperty('--d', `${(i % 3) * 0.08}s`)
  }
  io.observe(el)
})

/* ---------- 导航滚动状态 ---------- */
const nav = document.getElementById('nav')
const onScroll = () => nav.classList.toggle('scrolled', window.scrollY > 24)
window.addEventListener('scroll', onScroll, { passive: true })
onScroll()

/* ---------- 移动端菜单 ---------- */
const burger = document.getElementById('burger')
const mobileMenu = document.getElementById('mobileMenu')
let menuOpen = false

function setMenu(open) {
  menuOpen = open
  burger.classList.toggle('open', open)
  burger.setAttribute('aria-expanded', String(open))
  burger.setAttribute('aria-label', open ? '关闭菜单' : '打开菜单')
  mobileMenu.hidden = !open
}
burger.addEventListener('click', () => setMenu(!menuOpen))
mobileMenu.querySelectorAll('a').forEach((a) => a.addEventListener('click', () => setMenu(false)))

/* ---------- 购买区域：数量与价格 ---------- */
const qtyValue = document.getElementById('qtyValue')
const totalPrice = document.getElementById('totalPrice')
let qty = 1

const fmt = (n) => '¥' + (n * PRICE_PER_UNIT).toLocaleString('zh-CN')

function renderQty() {
  qtyValue.textContent = qty
  totalPrice.textContent = fmt(qty)
}
document.getElementById('qtyMinus').addEventListener('click', () => {
  if (qty > 1) { qty -= 1; renderQty() }
})
document.getElementById('qtyPlus').addEventListener('click', () => {
  if (qty < 10) { qty += 1; renderQty() }
})

/* ---------- 加入购物车 ---------- */
const toast = document.getElementById('toast')
let toastTimer
document.getElementById('buyNow').addEventListener('click', () => {
  toast.textContent = `已加入购物车 · ${COLOR_NAMES[currentColor]} × ${qty}`
  toast.classList.add('show')
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => toast.classList.remove('show'), 2400)
})

/* ---------- 键盘可达性：色块组方向键切换 ---------- */
const swatchGroups = document.querySelectorAll('.nav__switcher, .buy__swatches')
swatchGroups.forEach((group) => {
  group.addEventListener('keydown', (e) => {
    const buttons = [...group.querySelectorAll('[data-color]')]
    const idx = buttons.indexOf(document.activeElement)
    if (idx === -1) return
    let next = null
    if (e.key === 'ArrowRight') next = buttons[(idx + 1) % buttons.length]
    else if (e.key === 'ArrowLeft') next = buttons[(idx - 1 + buttons.length) % buttons.length]
    if (next) { e.preventDefault(); next.focus(); next.click() }
  })
})
