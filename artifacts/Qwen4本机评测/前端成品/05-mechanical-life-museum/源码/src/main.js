// 主入口：渲染器、第一人称控制、注视交互、主循环。
import './style.css';
import * as THREE from 'three';
import { PointerLockControls } from 'three/addons/controls/PointerLockControls.js';
import { Museum } from './halls.js';
import { UI } from './ui.js';
import { Particles } from './fx.js';
import { timeUniform } from './shaders.js';
import * as audio from './audio.js';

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
const museum = new Museum(scene, fx, ui, controls);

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

const keys = {};
window.addEventListener('keydown', (e) => {
  keys[e.code] = true;
  if (e.code === 'KeyH') ui.toggleHelp();
  if (e.code === 'KeyM') {
    const m = audio.toggleMute();
    ui.toast(m ? '已静音。机械生命们仍在无声地呼吸。' : '声音回来了。齿轮与蒸汽重新可见。');
  }
  if (!controls.isLocked || museum.trans) return;
  if (e.code === 'KeyF' && focused) focused.feed();
  if (e.code === 'KeyG' && focused) focused.mutate();
  if (e.code === 'KeyR' && focused) tryBreed(focused);
  if (e.code === 'KeyT' && focused) focused.hastenAge(0.12);
});
window.addEventListener('keyup', (e) => { keys[e.code] = false; });

function tryBreed(c) {
  if (c.statue || c.dying) { ui.toast('你无法催育一件已经结束的作品。'); return; }
  if (c.growth < 0.95) { ui.toast('它还未成年——幼体的齿轮没有咬合齐全。'); return; }
  if (c.reproCd > 0) { ui.toast('它的腹甲刚刚合拢。再等一会儿。'); return; }
  if (museum.current.aliveCount() >= c.sp.pop * 1.4) { ui.toast('展厅的栖架已满。新的生命无处破壳。'); return; }
  if (c.energy < 40) { ui.toast('能量不足以分裂腹甲。试试按 F 投喂。'); return; }
  c.reproduce();
}

renderer.domElement.addEventListener('mousedown', () => {
  if (!controls.isLocked || museum.trans) return;
  if (focused) {
    const dir = camera.getWorldDirection(new THREE.Vector3());
    focused.poke(dir, focusPoint);
    if (focusPoint) fx.sparks(focusPoint.x, focusPoint.y, focusPoint.z, 8, 0xffc46b);
  }
});

controls.addEventListener('lock', () => {
  started = true;
  audio.initAudio();
  ui.el.intro.classList.add('hidden');
  ui.el.pause.classList.add('hidden');
});

// 调试：?peek 直接展示厅内场景（跳过入馆遮罩，用于无头验证）
if (new URLSearchParams(location.search).has('peek')) {
  ui.el.intro.classList.add('hidden');
  ui.el.intro.style.display = 'none';
  const peekHall = new URLSearchParams(location.search).get('hall');
  if (peekHall && museum.halls[peekHall]) {
    const h = museum.halls[peekHall];
    museum.scene.remove(museum.current.group);
    museum.current = h;
    museum.scene.add(h.group);
    museum.applyAtmos(h);
  }
  camera.position.set(0, 1.7, 14);
}

ui.el.enterBtn.addEventListener('click', () => { audio.initAudio(); controls.lock(); });
ui.el.resumeBtn.addEventListener('click', () => { audio.initAudio(); controls.lock(); });
ui.el.pause.addEventListener('click', (e) => {
  if (e.target === ui.el.pause) { audio.initAudio(); controls.lock(); }
});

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

  // 离馆（Esc）且不在折叠转场中 → 暂停面板
  if (started && !controls.isLocked && !museum.trans) ui.el.pause.classList.remove('hidden');

  if (controls.isLocked && !museum.trans) {
    camera.getWorldDirection(fwd);
    fwd.y = 0; fwd.normalize();
    rightV.crossVectors(fwd, camera.up).normalize();
    wish.set(0, 0, 0);
    if (keys.KeyW) wish.add(fwd);
    if (keys.KeyS) wish.sub(fwd);
    if (keys.KeyD) wish.add(rightV);
    if (keys.KeyA) wish.sub(rightV);
    const speed = (keys.ShiftLeft || keys.ShiftRight) ? 9 : 5;
    if (wish.lengthSq() > 0) wish.normalize().multiplyScalar(speed);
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

// 调试钩子（无头验证与排错用）
window.__dbg = { museum, camera, controls, ui, fx };

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

animate();