// 界面绑定:滑杆 / 预设 / 按钮 / 声纹
const WORDS = {
  light: ['极暗', '微光', '和煦', '明亮', '刺目'],
  temp: ['深寒', '寒冷', '温和', '温热', '灼热'],
  gravity: ['失重', '微重力', '标准', '强引力', '致密'],
  sound: ['寂静', '低鸣', '律动', '强音', '轰鸣'],
  time: ['凝滞', '缓慢', '常速', '疾速', '瞬逝'],
};
const PRESETS = {
  nebula: { light: 22, temp: 30, gravity: 14, sound: 55, time: 45 },
  deepsea: { light: 34, temp: 44, gravity: 58, sound: 28, time: 62 },
  magma: { light: 82, temp: 92, gravity: 68, sound: 58, time: 88 },
  aurora: { light: 58, temp: 34, gravity: 18, sound: 78, time: 78 },
};

let actx = null, master = null, osc1 = null, osc2 = null, audioOn = false;

function audioTick(lab) {
  if (!actx) return;
  const t = actx.currentTime;
  const on = audioOn ? 1 : 0;
  master.gain.setTargetAtTime(on * (0.012 + lab.env.sound * 0.05), t, 0.1);
  const f = 55 + lab.env.temp * 230;
  osc1.frequency.setTargetAtTime(f, t, 0.25);
  osc2.frequency.setTargetAtTime(f * 1.5 + 3, t, 0.25);
}

function ensureAudio() {
  if (actx) return;
  actx = new (window.AudioContext || window.webkitAudioContext)();
  master = actx.createGain();
  master.gain.value = 0;
  master.connect(actx.destination);
  osc1 = actx.createOscillator(); osc1.type = 'sine';
  osc2 = actx.createOscillator(); osc2.type = 'triangle';
  const g2 = actx.createGain(); g2.gain.value = 0.35;
  osc1.connect(master);
  osc2.connect(g2); g2.connect(master);
  osc1.start(); osc2.start();
}

export function setupUI(lab, canvas) {
  const keys = ['light', 'temp', 'gravity', 'sound', 'time'];
  const sliders = {}, vals = {};
  const apply = k => {
    const v = +sliders[k].value;
    lab.env[k] = v / 100;
    vals[k].textContent = WORDS[k][Math.min(4, Math.floor(v / 100 * 4.999))];
  };
  for (const k of keys) {
    sliders[k] = document.getElementById('sl-' + k);
    vals[k] = document.getElementById('val-' + k);
    sliders[k].addEventListener('input', () => apply(k));
    apply(k);
  }

  for (const chip of document.querySelectorAll('.chip')) {
    chip.addEventListener('click', () => {
      const p = PRESETS[chip.dataset.p];
      for (const k of keys) { sliders[k].value = p[k]; apply(k); }
      lab.log(`舱体切换至预设 · <b>${chip.textContent}</b>`);
    });
  }

  const btnHatch = document.getElementById('btn-hatch');
  btnHatch.addEventListener('click', () => {
    if (lab.orgs.filter(o => o.stage === 'egg').length >= 6) {
      lab.log('细胞室已满,等待孵化完成');
      return;
    }
    lab.hatch();
  });
  document.getElementById('btn-clear').addEventListener('click', () => lab.clearAll());
  const btnPause = document.getElementById('btn-pause');
  btnPause.addEventListener('click', () => {
    lab.paused = !lab.paused;
    btnPause.textContent = lab.paused ? '继续' : '暂停';
    lab.log(lab.paused ? '时间冻结,生命悬停' : '时间恢复流动');
  });
  const btnAudio = document.getElementById('btn-audio');
  btnAudio.addEventListener('click', () => {
    ensureAudio();
    audioOn = !audioOn;
    actx.resume();
    btnAudio.textContent = '声纹:' + (audioOn ? '开' : '关');
  });

  canvas.addEventListener('pointerdown', ev => {
    lab.pulse(ev.clientX, ev.clientY);
  });

  (function tick() {
    audioTick(lab);
    requestAnimationFrame(tick);
  })();
}
