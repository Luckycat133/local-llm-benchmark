// 第一人称玩家：指针锁定 + WASD + 头部摆动 + 触屏环视
import * as THREE from 'three';

export class Player {
  constructor(camera, dom){
    this.cam = camera; this.dom = dom;
    this.pos = new THREE.Vector3(0,0,0);
    this.yaw = 0; this.pitch = 0;
    this.keys = {};
    this.bob = 0; this.speed = 4.2;
    this.locked = false;
    this.onLock = null;
    addEventListener('keydown', e => {
      this.keys[e.code] = true;
      if(['KeyW','KeyA','KeyS','KeyD','ArrowUp','ArrowDown','ArrowLeft','ArrowRight'].includes(e.code)) e.preventDefault();
    });
    addEventListener('keyup', e => { this.keys[e.code] = false; });
    dom.addEventListener('click', () => { if(!this.locked) dom.requestPointerLock?.(); });
    document.addEventListener('pointerlockchange', () => {
      this.locked = document.pointerLockElement === dom;
      this.onLock?.(this.locked);
    });
    addEventListener('mousemove', e => {
      if(!this.locked) return;
      this.yaw -= e.movementX * 0.0022;
      this.pitch -= e.movementY * 0.0022;
      this.pitch = Math.max(-1.45, Math.min(1.45, this.pitch));
    });
    // 触屏拖动环视
    let last = null;
    dom.addEventListener('touchstart', e => {
      if(e.touches.length===1) last = [e.touches[0].clientX, e.touches[0].clientY];
    }, {passive:true});
    dom.addEventListener('touchmove', e => {
      if(e.touches.length===1 && last){
        const t = e.touches[0];
        this.yaw -= (t.clientX-last[0]) * 0.005;
        this.pitch -= (t.clientY-last[1]) * 0.005;
        this.pitch = Math.max(-1.45, Math.min(1.45, this.pitch));
        last = [t.clientX, t.clientY];
      }
    }, {passive:true});
    dom.addEventListener('touchend', () => { last = null; });
  }
  // 返回是否移动
  update(dt){
    const f = (this.keys.KeyW||this.keys.ArrowUp?1:0) - (this.keys.KeyS||this.keys.ArrowDown?1:0);
    const s = (this.keys.KeyD||this.keys.ArrowRight?1:0) - (this.keys.KeyA||this.keys.ArrowLeft?1:0);
    const run = (this.keys.ShiftLeft||this.keys.ShiftRight) ? 1.7 : 1;
    const sp = this.speed * run;
    const sin = Math.sin(this.yaw), cos = Math.cos(this.yaw);
    // 相机前向 = (-sin, -cos)，右向 = (cos, -sin)
    let vx = (-sin)*f + cos*s, vz = (-cos)*f + (-sin)*s;
    const l = Math.hypot(vx, vz);
    if(l > 0){
      vx/=l; vz/=l;
      this.pos.x += vx*sp*dt; this.pos.z += vz*sp*dt;
      this.bob += dt*sp*1.55;
    }
    return l > 0;
  }
  apply(camera){
    const bobY = this.bob > 1 ? Math.sin(this.bob*2) * 0.045 : 0;
    camera.position.set(this.pos.x, 1.7 + bobY, this.pos.z);
    camera.rotation.order = 'YXZ';
    camera.rotation.set(this.pitch, this.yaw, 0);
  }
}
