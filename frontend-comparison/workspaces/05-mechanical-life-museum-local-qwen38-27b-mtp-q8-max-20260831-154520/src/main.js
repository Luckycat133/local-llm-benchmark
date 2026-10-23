// 从未存在过的机械生命博物馆 —— 入口
import * as THREE from 'three';
import './style.css';
import { HallStructure, HALL_DEFS, INTERSTITIAL, mixParams, doorWorld, lerpAngle, ease } from './halls.js';
import { Hall } from './creatures.js';
import { Player } from './player.js';
import { UI } from './ui.js';
import { AudioEngine } from './audio.js';

const app = document.getElementById('app');
const renderer = new THREE.WebGLRenderer({ antialias:true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.1;
app.appendChild(renderer.domElement);

const scene = new THREE.Scene();
const bgColor = new THREE.Color().setHSL(HALL_DEFS[0].params.hue ?? 0.58, 0.3, 0.035);
scene.background = bgColor;
scene.fog = new THREE.FogExp2(bgColor.clone(), 0.03);

const camera = new THREE.PerspectiveCamera(70, innerWidth/innerHeight, 0.1, 220);
const hemi = new THREE.HemisphereLight(0x8899bb, 0x0a0a0c, 0.75);
scene.add(hemi);
const hallLight = new THREE.PointLight(0x99aadd, 60, 90, 1.6);
scene.add(hallLight);

const structure = new HallStructure(scene);
const ui = new UI();
const audio = new AudioEngine();
const player = new Player(camera, renderer.domElement);

// 尘埃粒子（随展厅半径缩放）
const dustN = 380;
const dustPos = new Float32Array(dustN*3);
const dustSeed = new Float32Array(dustN);
for(let i=0;i<dustN;i++){
  dustPos[i*3] = rnd2(-1,1); dustPos[i*3+1] = rnd2(0.1,1); dustPos[i*3+2] = rnd2(-1,1);
  dustSeed[i] = Math.random();
}
function rnd2(a,b){ return a + Math.random()*(b-a); }
const dustGeo = new THREE.BufferGeometry();
dustGeo.setAttribute('position', new THREE.BufferAttribute(dustPos, 3));
const dust = new THREE.Points(dustGeo, new THREE.PointsMaterial({
  color:0xc9a35b, size:0.035, transparent:true, opacity:0.5, blending:THREE.AdditiveBlending, depthWrite:false }));
scene.add(dust);

// 展厅
const halls = HALL_DEFS.map((d,i) => new Hall(scene, i, d, {
  onLog: m => { ui.setNow(clockT); ui.log(m); },
  onEvent: e => { if(e==='death') audio.gong(); if(e==='birth') audio.chime(); },
}, i===0));
let activeIdx = 0;
const lightTarget = new THREE.Color();
const fogTarget = new THREE.Color();
function setActive(i){
  activeIdx = i;
  const def = HALL_DEFS[i];
  for(const h of halls){ h.vis = h.idx===i; h.group.visible = h.vis; }
  lightTarget.setHSL(def.params.hue, 0.55, 0.6);
  fogTarget.setHSL(def.params.hue, 0.3, 0.04);
  ui.hall(i, def);
  ui.hintHide();
}
setActive(0);

// 状态
let entered = false, clockT = 0, doorCd = 0, lastStepT = 0, roll = 0;
let trans = null;

function beginTransition(to){
  if(trans || to===activeIdx || !entered) return;
  trans = { to, t:0, dur:3.6,
    fromParams:{ ...structure.params },
    startPos: player.pos.clone(),
    yaw0: player.yaw, swapped:false };
  ui.warp(HALL_DEFS[to].name, HALL_DEFS[to].en);
  audio.whoosh();
  doorCd = clockT + 2;
}

function updateTransition(dt){
  trans.t = Math.min(1, trans.t + dt/trans.dur);
  const p = trans.t;
  const toDef = HALL_DEFS[trans.to];
  let tp;
  if(p < 0.42) tp = mixParams(trans.fromParams, INTERSTITIAL, ease(p/0.42));
  else if(p < 0.58){
    tp = INTERSTITIAL;
    if(!trans.swapped){ trans.swapped = true; setActive(trans.to); }
  }
  else tp = mixParams(INTERSTITIAL, toDef.params, ease((p-0.58)/0.42));
  structure.setParams(tp);
  // 相机：被吸入中心 → 穿越螺旋井 → 吐出
  const pull = Math.min(1, p*2.6);
  player.pos.lerpVectors(trans.startPos, _center, pull);
  const midY = lerpAngle(trans.yaw0, toDef.params.door, ease(Math.max(0, Math.min(1, (p-0.3)/0.5))));
  player.yaw = midY;
  player.pitch = 0;
  if(p >= 1){
    player.pos.set(0,0,0);
    player.yaw = toDef.params.door;
    trans = null;
  }
}
const _center = new THREE.Vector3(0,0,0);

// 交互
const ray = new THREE.Raycaster();
function nearestCreature(maxD){
  const h = halls[activeIdx];
  let best = null, bd = maxD;
  for(const c of h.creatures){
    if(!c.alive) continue;
    const d = c.group.position.distanceTo(camera.position);
    if(d < bd){ bd = d; best = c; }
  }
  return best;
}
function tryMutate(ndc){
  ray.setFromCamera(ndc, camera);
  const hits = ray.intersectObjects(halls[activeIdx].group.children, true);
  for(const h of hits){
    let o = h.object;
    while(o && !o.userData.creature) o = o.parent;
    if(o && o.userData.creature){
      const c = o.userData.creature;
      if(c.alive){
        const msg = c.mutate();
        ui.setNow(clockT); ui.log(msg);
        halls[activeIdx].ripple(c.group.position.clone());
        audio.blip();
      }
      return;
    }
  }
}
function tryFeed(){
  if(!entered || trans) return;
  const c = nearestCreature(4.2);
  if(c && c.alive){
    c.feed();
    ui.setNow(clockT); ui.log(`投喂 · ${c.name} 能量 +40%`);
    audio.blip();
  }
}
renderer.domElement.addEventListener('click', e => {
  if(!player.locked || !entered || trans) return;
  tryMutate(new THREE.Vector2(0,0));
});
// 触屏轻点 = 触碰
let tapT = 0, tapX = 0, tapY = 0;
renderer.domElement.addEventListener('touchstart', e => {
  const t = e.touches[0];
  tapT = performance.now(); tapX = t.clientX; tapY = t.clientY;
}, {passive:true});
renderer.domElement.addEventListener('touchend', e => {
  if(!entered || trans) return;
  const ch = performance.now() - tapT;
  const t = e.changedTouches[0];
  if(ch < 260 && Math.hypot(t.clientX-tapX, t.clientY-tapY) < 12){
    tryMutate(new THREE.Vector2((t.clientX/innerWidth)*2-1, -(t.clientY/innerHeight)*2+1));
  }
}, {passive:true});

addEventListener('keydown', e => {
  if(!entered) return;
  if(e.code === 'KeyE') tryFeed();
  if(e.code === 'KeyM'){ const m = audio.toggle(); ui.log(m ? '静音' : '声音恢复'); }
  const n = ['Digit1','Digit2','Digit3','Digit4','Digit5'].indexOf(e.code);
  if(n >= 0) beginTransition(n);
});

// 进入
let entryT = 0;
ui.onEnter(() => {
  audio.init();
  entered = true; entryT = performance.now(); clockT = 0;
  ui.hideTitle();
  ui.log('入馆 · 欢迎来到从未存在过的机械生命博物馆');
  renderer.domElement.requestPointerLock?.();
});
ui.onPause(() => { renderer.domElement.requestPointerLock?.(); });
player.onLock = locked => { ui.pause(!locked && entered && !document.getElementById('title').classList.contains('gone')); };

addEventListener('resize', () => {
  camera.aspect = innerWidth/innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
});

// 铭牌
let plateC = null, plateT = 0, lastClock = 0;
function nameplate(dt, t){
  if(!entered){ if(plateC){ plateC=null; ui.plateHide(); } return; }
  const c = nearestCreature(4.6);
  if(c){
    if(plateC !== c){
      plateC = c;
      ui.plateShow(c.info());
      plateT = 0;
    }
    plateT += dt;
    if(plateT > 0.15){ plateT = 0; ui.plateEnergy(Math.round(c.energy*100)); }
  } else if(plateC){ plateC = null; ui.plateHide(); }
}

// 主循环
let last = performance.now();
function loop(now){
  requestAnimationFrame(loop);
  const dt = Math.min(0.05, (now-last)/1000);
  last = now;
  const t = now/1000;
  if(entered) clockT = (now - entryT)/1000;

  if(trans) updateTransition(dt);
  else if(entered){
    const moving = player.update(dt);
    if(moving && clockT - lastStepT > 0.42){ audio.step(); lastStepT = clockT; }
    // 边界与展台碰撞
    const def = HALL_DEFS[activeIdx];
    const r = def.params.radius - 0.8;
    const d = Math.hypot(player.pos.x, player.pos.z);
    if(d > r){ player.pos.x *= r/d; player.pos.z *= r/d; }
    if(halls[activeIdx].pedestalR > 0){
      const dd = Math.hypot(player.pos.x, player.pos.z);
      if(dd > 0 && dd < halls[activeIdx].pedestalR){ player.pos.x *= halls[activeIdx].pedestalR/dd; player.pos.z *= halls[activeIdx].pedestalR/dd; }
    }
    // 门触发
    const dp = doorWorld(def);
    const dist = Math.hypot(player.pos.x-dp.x, player.pos.z-dp.z);
    if(dist < 2.3) ui.hintShow('步入光门 · 空间将连续变形 →');
    else ui.hintHide();
    if(dist < 1.1 && clockT > doorCd) beginTransition((activeIdx+1) % halls.length);
  } else {
    // 标题页：缓慢自动环视
    player.yaw = t*0.05;
    player.update(0);
  }

  const rollT = trans ? Math.sin(trans.t*Math.PI)*Math.PI*0.9 : 0;
  roll += (rollT - roll)*Math.min(1, dt*4);
  structure.update(dt, t, !!trans);
  for(const h of halls) if(h.vis) h.update(dt, t);
  player.apply(camera);
  camera.rotation.z = roll;
  // 靠近观察：镜头微缩
  const near = !trans && nearestCreature(4.6);
  const fovT = near ? 58 : 70;
  camera.fov += (fovT - camera.fov)*Math.min(1, dt*3);
  camera.updateProjectionMatrix();

  // 灯光 / 雾 渐变
  hallLight.color.lerp(lightTarget, Math.min(1, dt*2));
  scene.fog.color.lerp(fogTarget, Math.min(1, dt*2));
  bgColor.lerp(fogTarget, Math.min(1, dt*2));
  hallLight.position.set(0, HALL_DEFS[activeIdx].params.height*0.8, 0);
  hallLight.intensity = 60;
  // 尘埃
  const rad = HALL_DEFS[activeIdx].params.radius * (trans ? 0.4 : 1);
  const arr = dustGeo.attributes.position.array;
  for(let i=0;i<dustN;i++){
    arr[i*3] = dustPos[i*3]*rad;
    arr[i*3+1] = (dustPos[i*3+1] + Math.sin(t*0.3 + dustSeed[i]*9)*0.02) * HALL_DEFS[activeIdx].params.height*0.8;
    arr[i*3+2] = dustPos[i*3+2]*rad;
    dustPos[i*3] += Math.sin(t*0.2 + dustSeed[i]*7)*dt*0.02;
    dustPos[i*3+2] += Math.cos(t*0.17 + dustSeed[i]*5)*dt*0.02;
  }
  dustGeo.attributes.position.needsUpdate = true;

  nameplate(dt, t);
  ui.setNow(clockT);
  if(entered && clockT - lastClock > 0.25){ lastClock = clockT; ui.setClock(clockT); }
  const h = halls[activeIdx];
  ui.setCount(h.creatures.length);
  ui.setGen(Math.max(1, ...h.creatures.map(c=>c.gen)));
  renderer.render(scene, camera);
}
requestAnimationFrame(loop);
