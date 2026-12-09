// 主入口：渲染器、第一人称控制（键鼠 + 触屏）、注视交互、主循环。
import './style.css';
import * as THREE from 'three';
import { PointerLockControls } from 'three/addons/controls/PointerLockControls.js';
import { Museum } from './halls.js';
import { UI } from './ui.js';
import { Particles } from './fx.js';
import { timeUniform } from './shaders.js';
import { TouchControls } from './touch.js';
import * as audio from './audio.js';

const params = new URLSearchParams(location.search);
const app = document.getElementById('app');
const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.4;
app.appendChild(renderer.domElement);

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(72, window.innerWidth / window.innerHeight, 0.1, 400);
camera.position.set(0, 1.7, 10);

const ui = new UI();
const fx = new Particles(scene);
const controls = new PointerLockControls(camera, renderer.domElement);
// 自行接管指针锁定事件：锁定时静默降级为拖拽控制，不打报错日志。
controls.disconnect();
const museum = new Museum(scene, fx, ui, controls);

// 触摸设备（或 ?touch 强制）使用触屏控件；否则键鼠 + 指针锁定。
const isTouchDevice = params.has('touch') ||
  matchMedia('(pointer: coarse)').matches ||
  'ontouchstart' in window ||
  (navigator.maxTouchPoints || 0) > 0;
if (isTouchDevice) {
  ui.setTouchMode(true);
  const hint = document.getElementById('enterHint');
  if (hint) hint.textContent = '建议佩戴耳机 · 建议横屏参观 · 触屏：左半屏拖动=移动，右半屏拖动=环视，轻触=触碰';
}

const touch = new TouchControls(camera, renderer.domElement, {
  canAct: () => activeNow() && !museum.trans,
  canLook: () => !museum.trans,
  onPoke: () => actPoke(),
  onAction: (name) => actButton(name),
});

// 注视光环
const ring = new THREE.Mesh(
  new THREE.RingGeometry(1.0, 1.12, 40),
  new THREE.MeshBasicMaterial({ color: 0xffd98a, transparent: true, opacity: 0.7, side: THREE.DoubleSide, depthWrite: false })
);
ring.rotation.x = -Math.PI / 2;
ring.visible = false;
scene.add(ring);

const raycaster = new THREE.Raycaster();
raycaster.far = 12;
let focused = null, focusPoint = null, frame = 0, started = false;

// —— 统一的「参观进行中」判定：指针锁定 或 触屏控件已激活（且未暂停） ——
const activeNow = () => controls.isLocked || (touch.active && !touch.paused);

const keys = {};
window.addEventListener('keydown', (e) => {
  keys[e.code] = true;
  if (e.code === 'KeyH') ui.toggleHelp();
  if (e.code === 'KeyM') {
    const m = audio.toggleMute();
    ui.toast(m ? '已静音。机械生命们仍在无声地呼吸。' : '声音回来了。齿轮与蒸汽重新可见。');
  }
  if (!activeNow() || museum.trans) return;
  if (e.code === 'KeyF') actFeed();
  if (e.code === 'KeyG') actMutate();
  if (e.code === 'KeyR') actBreed();
  if (e.code === 'KeyT') actErode();
});
window.addEventListener('keyup', (e) => { keys[e.code] = false; });

// —— 互动动作：键盘、鼠标、触屏按钮共用同一条链路 ——
function actPoke() {
  if (!activeNow() || museum.trans) return;
  if (!focused) { ui.toast('准星没有落在任何机械生命上。走近些，让光环套住它。'); return; }
  const dir = camera.getWorldDirection(new THREE.Vector3());
  focused.poke(dir, focusPoint);
  if (focusPoint) fx.sparks(focusPoint.x, focusPoint.y, focusPoint.z, 8, 0xffc46b);
}

function needFocused() {
  if (museum.trans || !activeNow()) return false;
  if (!focused) { ui.toast('准星没有落在任何机械生命上。走近些，让光环套住它。'); return false; }
  return true;
}
function actFeed() { if (needFocused()) focused.feed(); }
function actMutate() { if (needFocused()) focused.mutate(); }
function actErode() { if (needFocused()) focused.hastenAge(0.12); }
function actBreed() { if (needFocused()) tryBreed(focused); }

function tryBreed(c) {
  if (c.statue || c.dying) { ui.toast('你无法催育一件已经结束的作品。'); return; }
  if (c.growth < 0.95) { ui.toast('它还未成年——幼体的齿轮没有咬合齐全。'); return; }
  if (c.reproCd > 0) { ui.toast('它的腹甲刚刚合拢。再等一会儿。'); return; }
  const cap = c.sp.pop * (museum.current.def.id === 'C' ? 1.4 : 1);
  if (museum.current.aliveCount() >= cap) { ui.toast('展厅的栖架已满。新的生命无处破壳。'); return; }
  if (c.energy < 40) { ui.toast('能量不足以分裂腹甲。试试按 F 投喂。'); return; }
  const before = museum.current.aliveCount();
  // force=true：人工催殖的能量门槛为 40（与上面守卫一致；自然繁殖仍需 68）。
  const ok = c.reproduce(true);
  if (!ok) ui.toast('腹甲没能裂开——它还需要一点能量或时间。');
  else ui.event('breed-manual', { hall: museum.current.def.id, parent: c.catalog, before, after: museum.current.aliveCount() });
}

function actButton(name) {
  audio.initAudio(); // 任何触屏交互都顺带恢复被挂起的音频上下文
  switch (name) {
    case 'help': ui.toggleHelp(); return;
    case 'pause':
      if (!activeNow() || museum.trans || touch.paused) return;
      touch.setPaused(true);
      ui.showPause();
      ui.event('pause', { hall: museum.current.def.id });
      return;
    case 'poke': actPoke(); return;
    case 'feed': actFeed(); return;
    case 'mutate': actMutate(); return;
    case 'breed': actBreed(); return;
    case 'erode': actErode(); return;
  }
}

renderer.domElement.addEventListener('mousedown', () => {
  if (!controls.isLocked || museum.trans) return;
  actPoke();
});

// —— 指针锁定：自行管理状态；失败时静默切换到触屏式拖拽控制 ——
const _lookEuler = new THREE.Euler(0, 0, 0, 'YXZ');
let lockTimer = 0, everLocked = false;

document.addEventListener('mousemove', (e) => {
  if (!controls.isLocked || museum.trans) return;
  _lookEuler.setFromQuaternion(camera.quaternion, 'YXZ');
  _lookEuler.y -= e.movementX * 0.002;
  _lookEuler.x -= e.movementY * 0.002;
  _lookEuler.x = Math.max(-1.55, Math.min(1.55, _lookEuler.x));
  camera.quaternion.setFromEuler(_lookEuler);
});

document.addEventListener('pointerlockchange', () => {
  controls.isLocked = document.pointerLockElement === renderer.domElement;
  if (controls.isLocked) {
    everLocked = true;
    clearTimeout(lockTimer);
    onEnter();
  } else if (started && !touch.active && !museum.trans) {
    ui.showPause();
  }
});

document.addEventListener('pointerlockerror', () => {
  // 指针锁定被拒绝：从未锁定成功过 → 环境不支持（iframe/权限/无头），静默降级为拖拽控制；
  // 曾经锁定成功过 → 多半是 Esc 退出后的浏览器冷却期，提示重试而不切换模式。
  if (controls.isLocked || touch.active) return;
  if (everLocked) ui.toast('浏览器暂时收紧了指针锁定——稍等片刻，再点一次「继续」。');
  else enterTouchMode(true);
});

function onEnter() {
  started = true;
  audio.initAudio();
  ui.el.intro.classList.add('hidden');
  ui.el.pause.classList.add('hidden');
}

function enterTouchMode(fallback = false) {
  clearTimeout(lockTimer);
  if (!touch.active) {
    touch.enable();
    ui.setTouchMode(true);
    ui.toast(fallback
      ? '指针锁定不可用——已切换为拖拽环视 + 屏幕摇杆，右侧按钮负责互动。'
      : '左半屏拖动＝移动，右半屏拖动＝环视，轻触＝触碰；右侧按钮：食 / 刻 / 殖 / 蚀。', 7000);
  }
  onEnter();
}

function enterVisit() {
  audio.initAudio();
  if (isTouchDevice || !renderer.domElement.requestPointerLock) {
    enterTouchMode(false);
  } else {
    controls.lock();
    clearTimeout(lockTimer);
    // 900ms 内没有收到锁定确认（浏览器静默拒绝）→ 兜底降级；曾锁定成功过则等待重试
    lockTimer = setTimeout(() => {
      if (!controls.isLocked && !touch.active && !everLocked) enterTouchMode(true);
    }, 900);
  }
}

function resumeVisit() {
  audio.initAudio();
  if (touch.active) {
    ui.el.pause.classList.add('hidden');
    touch.setPaused(false);
    return;
  }
  if (renderer.domElement.requestPointerLock) controls.lock();
  else enterTouchMode(true);
}

ui.el.enterBtn.addEventListener('click', enterVisit);
ui.el.resumeBtn.addEventListener('click', () => {
  if (ui.pauseJustShown()) return; // 同一次触摸的合成 click，不当作「继续」
  resumeVisit();
});
ui.el.pause.addEventListener('click', (e) => {
  if (e.target === ui.el.pause && !ui.pauseJustShown()) resumeVisit();
});

// 调试：?peek 直接展示厅内场景（跳过入馆遮罩，用于无头验证）；?touch 直接进入触屏可控状态。
if (params.has('peek')) {
  ui.el.intro.classList.add('hidden');
  ui.el.intro.style.display = 'none';
  const peekHall = params.get('hall');
  if (peekHall && museum.halls[peekHall]) museum.setHall(peekHall);
  camera.position.set(0, 1.7, 14);
}
if (params.has('touch')) {
  touch.enable();
  ui.setTouchMode(true);
  started = true;
  ui.el.intro.classList.add('hidden');
  ui.el.intro.style.display = 'none';
}

const vel = new THREE.Vector3();
const fwd = new THREE.Vector3(), rightV = new THREE.Vector3(), wish = new THREE.Vector3();
const clock = new THREE.Clock();
let statAcc = 0;

function setFocus(c, point) {
  focused = c || null;
  focusPoint = point || null;
  ui.showPlaque(focused);
  if (!focused) ring.visible = false;
}

function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(0.05, clock.getDelta());
  const t = clock.elapsedTime;
  timeUniform.value = t;

  // 离馆（Esc）且不在折叠转场中 → 暂停面板（触屏模式由暂停按钮管理）
  if (started && !controls.isLocked && !touch.active && !museum.trans && !ui.pauseJustShown()) ui.showPause();

  if (activeNow() && !museum.trans) {
    camera.getWorldDirection(fwd);
    fwd.y = 0; fwd.normalize();
    rightV.crossVectors(fwd, camera.up).normalize();
    wish.set(0, 0, 0);
    if (keys.KeyW) wish.add(fwd);
    if (keys.KeyS) wish.sub(fwd);
    if (keys.KeyD) wish.add(rightV);
    if (keys.KeyA) wish.sub(rightV);
    if (touch.active) {
      wish.addScaledVector(fwd, touch.move.y);
      wish.addScaledVector(rightV, touch.move.x);
    }
    const mag = Math.min(1, wish.length());
    const speed = (keys.ShiftLeft || keys.ShiftRight) ? 9 : 5;
    if (mag > 0.01) wish.normalize().multiplyScalar(speed * mag);
    else wish.set(0, 0, 0);
    vel.lerp(wish, 1 - Math.pow(0.0001, dt));
    camera.position.addScaledVector(vel, dt);
    camera.position.y = 1.7;

    const gate = museum.checkGate(camera.position);
    if (gate) {
      vel.set(0, 0, 0);
      museum.startTransition(gate, camera);
    } else {
      const B = museum.current.half - 0.9;
      camera.position.x = THREE.MathUtils.clamp(camera.position.x, -B, B);
      camera.position.z = THREE.MathUtils.clamp(camera.position.z, -B, B);
    }
  }

  museum.update(dt, t, camera, camera.position);

  // 注视检测（每 3 帧一次）
  if (++frame % 3 === 0) {
    if (museum.trans) setFocus(null);
    else {
      raycaster.setFromCamera({ x: 0, y: 0 }, camera);
      const hits = raycaster.intersectObjects(museum.hitboxes(), false);
      if (hits.length) setFocus(hits[0].object.userData.creature, hits[0].point);
      else setFocus(null);
    }
  }
  if (focused && !focused.statue) {
    ring.visible = true;
    ring.position.set(focused.group.position.x, 0.06, focused.group.position.z);
    ring.scale.setScalar(Math.max(0.5, focused.group.scale.x));
    ring.material.opacity = 0.45 + 0.3 * Math.sin(t * 4);
  } else if (focused && focused.statue) {
    ring.visible = true;
    ring.position.set(focused.group.position.x, 0.06, focused.group.position.z);
    ring.scale.setScalar(Math.max(0.5, focused.group.scale.x));
    ring.material.opacity = 0.2;
  } else {
    ring.visible = false;
  }
  if (focused && frame % 12 === 0) ui.updatePlaque(focused);

  statAcc += dt;
  if (statAcc > 0.5) {
    statAcc = 0;
    const h = museum.current;
    ui.setStats({
      alive: h.aliveCount(),
      statues: h.creatures.reduce((n, c) => n + (c.statue ? 1 : 0), 0),
      motes: h.motes.count(),
    });
  }

  renderer.render(scene, camera);
}

// 调试钩子（无头验证与排错用）：snapshot/events 核对行为是否真的发生，actOn 可编程互动。
function actOn(c, name, amount) {
  if (!c) return { ok: false, why: 'no-creature' };
  const info = { catalog: c.catalog, hall: c.hall.def.id };
  switch (name) {
    case 'poke':
      c.poke(camera.getWorldDirection(new THREE.Vector3()), focusPoint);
      return { ok: true, ...info };
    case 'feed':
      c.feed();
      return { ok: true, ...info, energy: Math.round(c.energy) };
    case 'mutate':
      c.mutate();
      return { ok: true, ...info, gears: c.genes.gears, size: +c.genes.size.toFixed(3) };
    case 'erode':
      c.hastenAge(amount ?? 0.12);
      return { ok: true, ...info, wear: +c.wear.toFixed(3) };
    case 'breed': {
      const before = c.hall.aliveCount();
      const made = c.reproduce(true);
      return { ok: made, ...info, before, after: c.hall.aliveCount() };
    }
    default:
      return { ok: false, why: 'unknown-action' };
  }
}

window.__dbg = {
  museum, camera, controls, ui, fx, touch, renderer, scene,
  isTouchDevice,
  get started() { return started; },
  get focused() { return focused; },
  get active() { return activeNow(); },
  events: () => ui.log.slice(),
  snapshot: () => {
    const h = museum.current;
    return {
      hall: h.def.id,
      trans: !!museum.trans,
      locked: controls.isLocked,
      touchActive: touch.active,
      touchPaused: touch.paused,
      started,
      active: activeNow(),
      focused: focused ? focused.catalog : null,
      alive: h.aliveCount(),
      statues: h.creatures.reduce((n, c) => n + (c.statue ? 1 : 0), 0),
      motes: h.motes.count(),
      camera: { x: +camera.position.x.toFixed(2), y: +camera.position.y.toFixed(2), z: +camera.position.z.toFixed(2) },
      creatures: h.creatures.map((c) => ({
        uid: c.uid, catalog: c.catalog, species: c.sp.key, gen: c.generation + 1,
        growth: +c.growth.toFixed(2), wear: +c.wear.toFixed(3), energy: Math.round(c.energy),
        state: c.state, statue: c.statue, dying: c.dying, crumbling: c.crumble > 0,
        pos: [+c.group.position.x.toFixed(1), +c.group.position.z.toFixed(1)],
      })),
    };
  },
  start: () => enterTouchMode(true),
  act: (name, amount) => actOn(focused, name, amount),
  actOn: (creature, name, amount) => actOn(creature, name, amount),
  // 返回纯数据（不可返回 Hall 对象——调试通道无法序列化场景图）
  setHall: (id) => ({ ok: !!museum.setHall(id), hall: museum.current.def.id }),
  warp: (x, z, yaw, pitch) => {
    camera.position.set(x, 1.7, z);
    if (yaw !== undefined && yaw !== null) {
      camera.quaternion.setFromEuler(new THREE.Euler(pitch || 0, yaw, 0, 'YXZ'));
      touch.sync();
    }
  },
};

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

animate();