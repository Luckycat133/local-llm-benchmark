import { stageFor } from './city.js'

const $ = (id) => document.getElementById(id)

function formatClock(h) {
  const hh = Math.floor(h) % 24
  const mm = Math.floor((h - Math.floor(h)) * 60)
  return `${String(hh).padStart(2, '0')}:${String(mm).padStart(2, '0')}`
}

/**
 * Binds DOM controls to the shared state object.
 * actions: { setWeather(name) }
 */
export function bindUI(state, actions) {
  const speedRange = $('speed-range')
  const speedVal = $('speed-val')
  const speedPresets = $('speed-presets')
  const dayRange = $('day-range')
  const dayAuto = $('day-auto')
  const clockVal = $('clock-val')
  const weatherRow = $('weather-row')
  const autorotate = $('autorotate')
  const replay = $('replay')
  const panel = $('panel')
  const panelToggle = $('panel-toggle')
  const stageName = $('stage-name')
  const stageFill = $('stage-fill')
  const stageSub = $('stage-sub')

  function setSpeed(v) {
    state.timeScale = v
    speedRange.value = String(v)
    speedVal.textContent = v === 0 ? '⏸ 暂停' : `×${v}`
    for (const b of speedPresets.querySelectorAll('button')) {
      b.classList.toggle('active', Number(b.dataset.speed) === v)
    }
  }

  speedPresets.addEventListener('click', (e) => {
    const b = e.target.closest('button[data-speed]')
    if (b) setSpeed(Number(b.dataset.speed))
  })
  speedRange.addEventListener('input', () => setSpeed(Number(speedRange.value)))

  dayRange.addEventListener('input', () => {
    state.dayHours = Number(dayRange.value)
    state.dayAuto = false
    dayAuto.checked = false
  })
  dayAuto.addEventListener('change', () => { state.dayAuto = dayAuto.checked })

  weatherRow.addEventListener('click', (e) => {
    const b = e.target.closest('button[data-weather]')
    if (!b) return
    for (const btn of weatherRow.querySelectorAll('button')) btn.classList.remove('active')
    b.classList.add('active')
    actions.setWeather(b.dataset.weather)
  })

  autorotate.addEventListener('change', () => { state.autoRotate = autorotate.checked })

  replay.addEventListener('click', () => {
    state.growth = 0
    replay.textContent = '↺ 生长中…'
    setTimeout(() => { replay.textContent = '↺ 从荒地重新生长' }, 1200)
  })

  panelToggle.addEventListener('click', () => {
    panel.classList.toggle('collapsed')
    panelToggle.textContent = panel.classList.contains('collapsed') ? '＋' : '—'
  })

  setSpeed(state.timeScale)
  dayAuto.checked = state.dayAuto

  let lastStage = ''
  function updateHUD() {
    const g = state.growth
    stageFill.style.width = `${(g * 100).toFixed(1)}%`
    stageSub.textContent = `城市生长 ${(g * 100).toFixed(0)}%`
    const name = stageFor(g)
    if (name !== lastStage) { stageName.textContent = name; lastStage = name }
    if (state.dayAuto) {
      dayRange.value = String(state.dayHours)
    }
    clockVal.textContent = formatClock(state.dayHours)
  }

  return { updateHUD }
}