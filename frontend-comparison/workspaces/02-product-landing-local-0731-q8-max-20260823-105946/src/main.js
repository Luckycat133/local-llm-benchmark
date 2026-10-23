import './style.css'

/* ================================================================
   Aura One — 交互逻辑
   ================================================================ */

const $ = (sel, ctx = document) => ctx.querySelector(sel)
const $$ = (sel, ctx = document) => [...ctx.querySelectorAll(sel)]

const prefersReduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches

/* ---------- 主题 / 颜色切换 ---------- */
const COLORS = {
  obsidian: { name: '曜石黑', dot: '#1b1c22' },
  silver: { name: '月光银', dot: '#c8ccd4' },
  aurora: { name: '极光蓝', dot: '#2d6cdf' },
  rose: { name: '玫瑰金', dot: '#c98d9f' },
}

let currentColor = 'obsidian'
try {
  currentColor = localStorage.getItem('aura-color') || 'obsidian'
} catch (e) { /* 隐私模式下忽略 */ }

function applyColor(color) {
  currentColor = color
  document.documentElement.dataset.theme = color
  try { localStorage.setItem('aura-color', color) } catch (e) { /* ignore */ }

  // 同步所有色板按钮与颜色名称
  $$('.swatch').forEach((s) => {
    const active = s.dataset.color === color
    s.classList.toggle('active', active)
    s.setAttribute('aria-pressed', String(active))
    s.style.setProperty('--pc', COLORS[color].dot)
  })
  $$('[data-color-name]').forEach((el) => { el.textContent = COLORS[color].name })

  // 刷新耳机 SVG 内联变量，使主体颜色随主题切换
  transitionHeadphones()
}

// 点击色板
$$('.swatch').forEach((s) => {
  s.addEventListener('click', () => applyColor(s.dataset.color))
})

// 耳机主体颜色过渡（SVG 渐变跟随 CSS 变量）
function transitionHeadphones() {
  const style = getComputedStyle(document.documentElement)
  const props = ['--pc', '--pc-light', '--pc-dark', '--pc-deep', '--pc-deepest']
  const set = props.map((p) => `${p}:${style.getPropertyValue(p).trim()}`).join(';')
  $$('.product-svg').forEach((svg) => { svg.style.cssText = set })
}
transitionHeadphones()

// 首次加载时应用
applyColor(currentColor)

/* ---------- 导航栏滚动状态 + 阅读进度 ---------- */
const nav = $('#nav')
const progress = $('#progress')

function onScroll() {
  const y = window.scrollY
  nav.classList.toggle('scrolled', y > 10)

  const doc = document.documentElement
  const max = doc.scrollHeight - window.innerHeight
  progress.style.width = max > 0 ? `${(y / max) * 100}%` : '0%'
}
window.addEventListener('scroll', onScroll, { passive: true })
onScroll()

/* ---------- 移动端菜单 ---------- */
const burger = $('#burger')
const navLinks = $('#navLinks')

function closeMenu() {
  burger.classList.remove('open')
  navLinks.classList.remove('open')
  burger.setAttribute('aria-expanded', 'false')
}
burger.addEventListener('click', () => {
  const open = navLinks.classList.toggle('open')
  burger.classList.toggle('open', open)
  burger.setAttribute('aria-expanded', String(open))
})
navLinks.querySelectorAll('a').forEach((a) => a.addEventListener('click', closeMenu))

/* ---------- 滚动显现动效 ---------- */
const revealEls = $$('.reveal, .reveal-left, .reveal-right, .reveal-scale')

if (prefersReduced || !('IntersectionObserver' in window)) {
  revealEls.forEach((el) => el.classList.add('in-view'))
} else {
  const io = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add('in-view')
          io.unobserve(entry.target)
        }
      })
    },
    { threshold: 0.12, rootMargin: '0px 0px -6% 0px' }
  )
  revealEls.forEach((el) => io.observe(el))
}

/* ---------- 数字滚动 ---------- */
const counters = $$('[data-count]')

if (prefersReduced || !('IntersectionObserver' in window)) {
  counters.forEach((c) => { c.textContent = c.dataset.count })
} else {
  const counterIO = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return
        const el = entry.target
        const target = parseInt(el.dataset.count, 10)
        const duration = 1400
        const start = performance.now()
        const tick = (now) => {
          const p = Math.min((now - start) / duration, 1)
          const eased = 1 - Math.pow(1 - p, 3)
          el.textContent = Math.round(target * eased)
          if (p < 1) requestAnimationFrame(tick)
        }
        requestAnimationFrame(tick)
        counterIO.unobserve(el)
      })
    },
    { threshold: 0.6 }
  )
  counters.forEach((c) => counterIO.observe(c))
}

/* ---------- 移动端购买栏（滑过购买区后显示；桌面端由 CSS 隐藏） ---------- */
const buySection = $('#buy')
const mobileBuy = $('#mobileBuy')

if (buySection && mobileBuy && 'IntersectionObserver' in window) {
  const buyIO = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        mobileBuy.classList.toggle('show', entry.isIntersecting)
        mobileBuy.setAttribute('aria-hidden', String(!entry.isIntersecting))
      })
    },
    { threshold: 0.08 }
  )
  buyIO.observe(buySection)
}

/* ---------- Toast 提示 ---------- */
const toast = $('#toast')
let toastTimer

function showToast(msg) {
  toast.textContent = msg
  toast.classList.add('show')
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => toast.classList.remove('show'), 2200)
}

$$('[data-add-cart]').forEach((btn) => {
  btn.addEventListener('click', () => showToast(`✓ 已加入购物车 · ${COLORS[currentColor].name}`))
})
$$('[data-buy-now]').forEach((btn) => {
  btn.addEventListener('click', () => showToast('✓ 订单已创建，即将跳转结算…'))
})

/* ---------- 订阅表单 ---------- */
const form = $('#newsletterForm')
if (form) {
  form.addEventListener('submit', (e) => {
    e.preventDefault()
    const input = form.querySelector('input')
    const success = $('#nlSuccess')
    if (!input.value || !input.checkValidity()) return
    success.hidden = false
    input.value = ''
    showToast('✓ 订阅成功')
    setTimeout(() => { success.hidden = true }, 4000)
  })
}

/* ---------- 动态生成均衡器音柱（避免重复手写） ---------- */
const eq = $('#eq')
if (eq) {
  for (let i = 0; i < 7; i++) eq.appendChild(document.createElement('i'))
}

/* ---------- 平滑锚点（支持 CSS scroll-behavior 兜底） ---------- */
$$('a[href^="#"]').forEach((a) => {
  a.addEventListener('click', (e) => {
    const id = a.getAttribute('href')
    if (id.length < 2) return
    const target = $(id)
    if (!target) return
    e.preventDefault()
    const navH = nav.offsetHeight
    const top = target.getBoundingClientRect().top + window.scrollY - navH + 2
    window.scrollTo({ top, behavior: prefersReduced ? 'auto' : 'smooth' })
  })
})
