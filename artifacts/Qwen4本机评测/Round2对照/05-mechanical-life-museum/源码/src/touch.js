// 触屏控制：左半屏虚拟摇杆移动，右半屏拖动环视，轻触=触碰互动，
// 右侧按钮列执行 触碰/喂食/改刻/催殖/侵蚀，右上角 帮助/暂停。
// 同一套控件也用作桌面端指针锁定失败时的兜底（鼠标拖拽环视 + 点击触碰 + 按钮）。
import * as THREE from 'three';

const LOOK_SENS = 0.0045;   // 弧度 / 像素
const JOY_R = 56;           // 摇杆半径（px）
const JOY_ZONE = 0.45;      // 屏幕左侧 45% 宽度为摇杆区
const TAP_MOVE = 14;        // 轻触判定：累计位移阈值（px）
const TAP_TIME = 320;       // 轻触判定：时长的阈值（ms）
const PITCH_LIM = 1.5;      // 俯仰限制（约 ±86°）

export class TouchControls {
  constructor(camera, dom, opts = {}) {
    this.camera = camera;
    this.dom = dom;
    this.onPoke = opts.onPoke || (() => {});
    this.onAction = opts.onAction || (() => {});
    this.canAct = opts.canAct || (() => true);   // 当前是否可互动（已入馆、非转场、非暂停）
    this.canLook = opts.canLook || (() => true); // 当前是否可环视（非转场）
    this.active = false;
    this.paused = false;
    this.move = { x: 0, y: 0 };                  // x: 右+，y: 前+（摇杆归一化向量）
    this.yaw = 0;
    this.pitch = 0;
    this._joyId = null;
    this._joyOrigin = { x: 0, y: 0 };
    this._lookId = null;
    this._lookLast = { x: 0, y: 0 };
    this._lookStart = { x: 0, y: 0, t: 0 };
    this._lookMoved = 0;
    this._euler = new THREE.Euler(0, 0, 0, 'YXZ');
    this._buildUI();
    this._bind();
  }

  _buildUI() {
    const root = document.createElement('div');
    root.id = 'touchUI';
    root.innerHTML = `
      <div id="joyBase"><div id="joyKnob"></div></div>
      <div id="touchBtns">
        <button class="tbtn" data-act="poke" type="button" aria-label="触碰">触</button>
        <button class="tbtn" data-act="feed" type="button" aria-label="注入能量尘">食</button>
        <button class="tbtn" data-act="mutate" type="button" aria-label="基因改刻">刻</button>
        <button class="tbtn" data-act="breed" type="button" aria-label="催化繁殖">殖</button>
        <button class="tbtn" data-act="erode" type="button" aria-label="时光侵蚀">蚀</button>
      </div>
      <div id="touchTop">
        <button class="tbtn small" data-act="help" type="button" aria-label="帮助面板">?</button>
        <button class="tbtn small" data-act="pause" type="button" aria-label="暂停参观">‖</button>
      </div>`;
    document.body.appendChild(root);
    this.root = root;
    this.joyBase = root.querySelector('#joyBase');
    this.joyKnob = root.querySelector('#joyKnob');

    root.querySelectorAll('button').forEach((b) => {
      const act = b.dataset.act;
      // pointerdown 即时触发；preventDefault 抑制触摸后续的合成 click，避免双触发。
      b.addEventListener('pointerdown', (e) => {
        e.preventDefault();
        e.stopPropagation();
        if (b.setPointerCapture) { try { b.setPointerCapture(e.pointerId); } catch (_) { /* 忽略 */ } }
        b.classList.add('pressed');
        if (navigator.vibrate) { try { navigator.vibrate(8); } catch (_) { /* 忽略 */ } }
        this.onAction(act);
      });
      const off = () => b.classList.remove('pressed');
      b.addEventListener('pointerup', off);
      b.addEventListener('pointercancel', off);
      b.addEventListener('pointerleave', off);
    });
  }

  _bind() {
    const d = this.dom;
    d.addEventListener('pointerdown', (e) => this._pointerDown(e));
    d.addEventListener('pointermove', (e) => this._pointerMove(e));
    d.addEventListener('pointerup', (e) => this._pointerUp(e));
    d.addEventListener('pointercancel', (e) => this._pointerUp(e));
    d.addEventListener('contextmenu', (e) => e.preventDefault());
  }

  // 从相机当前姿态重建 yaw/pitch（转场、warp 或每次开始拖拽后调用，避免视角跳变）。
  sync() {
    this._euler.setFromQuaternion(this.camera.quaternion, 'YXZ');
    this.yaw = this._euler.y;
    this.pitch = this._euler.x;
  }

  enable() {
    if (this.active) return;
    this.active = true;
    this.paused = false;
    this.root.style.display = 'block';
    this.sync();
  }

  disable() {
    this.active = false;
    this.paused = false;
    this.move.x = this.move.y = 0;
    this._resetJoy();
    this._lookId = null;
    this.root.style.display = 'none';
  }

  setPaused(p) {
    this.paused = !!p;
    if (p) {
      this.move.x = this.move.y = 0;
      this._resetJoy();
      this._lookId = null;
    }
  }

  _resetJoy() {
    this._joyId = null;
    this.joyBase.style.display = 'none';
  }

  _applyLook() {
    this._euler.set(this.pitch, this.yaw, 0, 'YXZ');
    this.camera.quaternion.setFromEuler(this._euler);
  }

  _pointerDown(e) {
    if (!this.active || this.paused) return;
    if (e.pointerType === 'mouse') {
      if (e.button !== 0) return;
      this._lookId = 'mouse';
      this.sync();
      this._lookLast = { x: e.clientX, y: e.clientY };
      this._lookStart = { x: e.clientX, y: e.clientY, t: performance.now() };
      this._lookMoved = 0;
      return;
    }
    // 触摸 / 手写笔：左区=摇杆，右区=环视（快速轻触=触碰）
    if (this._joyId === null && e.clientX < window.innerWidth * JOY_ZONE) {
      this._joyId = e.pointerId;
      this._joyOrigin = { x: e.clientX, y: e.clientY };
      this.joyBase.style.display = 'block';
      this.joyBase.style.left = `${e.clientX}px`;
      this.joyBase.style.top = `${e.clientY}px`;
      this.joyKnob.style.transform = 'translate(0px, 0px)';
    } else if (this._lookId === null) {
      this._lookId = e.pointerId;
      this.sync();
      this._lookLast = { x: e.clientX, y: e.clientY };
      this._lookStart = { x: e.clientX, y: e.clientY, t: performance.now() };
      this._lookMoved = 0;
    }
    if (this.dom.setPointerCapture) {
      try { this.dom.setPointerCapture(e.pointerId); } catch (_) { /* 忽略 */ }
    }
    e.preventDefault();
  }

  _pointerMove(e) {
    if (!this.active || this.paused) return;
    if (e.pointerId === this._joyId) {
      let dx = e.clientX - this._joyOrigin.x;
      let dy = e.clientY - this._joyOrigin.y;
      const len = Math.hypot(dx, dy);
      if (len > JOY_R) { dx = (dx / len) * JOY_R; dy = (dy / len) * JOY_R; }
      this.joyKnob.style.transform = `translate(${dx.toFixed(1)}px, ${dy.toFixed(1)}px)`;
      this.move.x = dx / JOY_R;
      this.move.y = -dy / JOY_R; // 上推 = 前进
    } else if (e.pointerId === this._lookId && this.canLook()) {
      const dx = e.clientX - this._lookLast.x;
      const dy = e.clientY - this._lookLast.y;
      this._lookMoved += Math.abs(dx) + Math.abs(dy);
      this._lookLast = { x: e.clientX, y: e.clientY };
      this.yaw -= dx * LOOK_SENS;
      this.pitch -= dy * LOOK_SENS;
      this.pitch = Math.max(-PITCH_LIM, Math.min(PITCH_LIM, this.pitch));
      this._applyLook();
    }
  }

  _pointerUp(e) {
    if (e.pointerId === this._joyId) {
      this.move.x = this.move.y = 0;
      this._resetJoy();
    }
    if (e.pointerId === this._lookId) {
      // 快速且几乎无位移的轻触 = 触碰互动
      const dt = performance.now() - this._lookStart.t;
      if (dt < TAP_TIME && this._lookMoved < TAP_MOVE && this.canAct()) this.onPoke();
      this._lookId = null;
    }
  }
}