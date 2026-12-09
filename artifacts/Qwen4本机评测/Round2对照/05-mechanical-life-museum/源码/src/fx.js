// 全局粒子池：蒸汽、火花、锈蚀粉尘、能量爆裂共用一个 Points 系统。
import * as THREE from 'three';

const MAX = 520;

export class Particles {
  constructor(scene) {
    this.pos = new Float32Array(MAX * 3);
    this.col = new Float32Array(MAX * 3);
    this.vel = new Float32Array(MAX * 3);
    this.base = new Float32Array(MAX * 3);
    this.life = new Float32Array(MAX);
    this.maxLife = new Float32Array(MAX);
    this.grav = new Float32Array(MAX);
    this.drag = new Float32Array(MAX);
    this.cursor = 0;
    for (let i = 0; i < MAX; i++) this.pos[i * 3 + 1] = -999;

    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(this.pos, 3));
    geo.setAttribute('color', new THREE.BufferAttribute(this.col, 3));
    const mat = new THREE.PointsMaterial({
      size: 0.14, vertexColors: true, transparent: true,
      blending: THREE.AdditiveBlending, depthWrite: false, sizeAttenuation: true,
    });
    this.points = new THREE.Points(geo, mat);
    this.points.frustumCulled = false;
    scene.add(this.points);
    this._tmp = new THREE.Color();
  }

  _spawn(x, y, z, vx, vy, vz, r, g, b, life, grav, drag) {
    const i = this.cursor;
    this.cursor = (this.cursor + 1) % MAX;
    const i3 = i * 3;
    this.pos[i3] = x; this.pos[i3 + 1] = y; this.pos[i3 + 2] = z;
    this.vel[i3] = vx; this.vel[i3 + 1] = vy; this.vel[i3 + 2] = vz;
    this.base[i3] = r; this.base[i3 + 1] = g; this.base[i3 + 2] = b;
    this.col[i3] = r; this.col[i3 + 1] = g; this.col[i3 + 2] = b;
    this.life[i] = life; this.maxLife[i] = life;
    this.grav[i] = grav; this.drag[i] = drag;
  }

  steam(x, y, z, n = 4, tint = [0.75, 0.72, 0.68]) {
    for (let k = 0; k < n; k++) {
      this._spawn(
        x + (Math.random() - 0.5) * 0.2, y, z + (Math.random() - 0.5) * 0.2,
        (Math.random() - 0.5) * 0.25, 0.5 + Math.random() * 0.5, (Math.random() - 0.5) * 0.25,
        tint[0], tint[1], tint[2], 1.6 + Math.random() * 1.4, -0.06, 0.6);
    }
  }

  sparks(x, y, z, n = 10, color = 0xffc46b) {
    this._tmp.set(color);
    for (let k = 0; k < n; k++) {
      const a = Math.random() * Math.PI * 2, e = Math.random() * Math.PI - Math.PI / 2;
      const s = 1.5 + Math.random() * 3;
      this._spawn(x, y, z,
        Math.cos(a) * Math.cos(e) * s, Math.sin(e) * s + 1.2, Math.sin(a) * Math.cos(e) * s,
        this._tmp.r, this._tmp.g, this._tmp.b, 0.4 + Math.random() * 0.5, -6, 1.2);
    }
  }

  burst(x, y, z, n = 24, color = 0x9fd8ff, speed = 3.5) {
    this._tmp.set(color);
    for (let k = 0; k < n; k++) {
      const a = Math.random() * Math.PI * 2, e = (Math.random() - 0.5) * Math.PI;
      const s = speed * (0.4 + Math.random());
      this._spawn(x, y, z,
        Math.cos(a) * Math.cos(e) * s, Math.sin(e) * s + 0.8, Math.sin(a) * Math.cos(e) * s,
        this._tmp.r, this._tmp.g, this._tmp.b, 0.7 + Math.random() * 0.8, -2.2, 1.6);
    }
  }

  rustDust(x, y, z, n = 12) {
    for (let k = 0; k < n; k++) {
      this._spawn(
        x + (Math.random() - 0.5) * 0.6, y + Math.random() * 0.8, z + (Math.random() - 0.5) * 0.6,
        (Math.random() - 0.5) * 0.3, -0.15 - Math.random() * 0.3, (Math.random() - 0.5) * 0.3,
        0.55, 0.3, 0.16, 1.8 + Math.random() * 1.6, -0.35, 0.4);
    }
  }

  clear() {
    for (let i = 0; i < MAX; i++) { this.life[i] = 0; this.pos[i * 3 + 1] = -999; }
    this.points.geometry.attributes.position.needsUpdate = true;
  }

  update(dt) {
    for (let i = 0; i < MAX; i++) {
      if (this.life[i] <= 0) continue;
      this.life[i] -= dt;
      const i3 = i * 3;
      if (this.life[i] <= 0) {
        this.pos[i3 + 1] = -999;
        this.col[i3] = this.col[i3 + 1] = this.col[i3 + 2] = 0;
        continue;
      }
      const d = 1 - this.drag[i] * dt;
      this.vel[i3] *= d; this.vel[i3 + 1] *= d; this.vel[i3 + 2] *= d;
      this.vel[i3 + 1] += this.grav[i] * dt;
      this.pos[i3] += this.vel[i3] * dt;
      this.pos[i3 + 1] += this.vel[i3 + 1] * dt;
      this.pos[i3 + 2] += this.vel[i3 + 2] * dt;
      const f = Math.max(0, this.life[i] / this.maxLife[i]);
      const fade = f * f;
      this.col[i3] = this.base[i3] * fade;
      this.col[i3 + 1] = this.base[i3 + 1] * fade;
      this.col[i3 + 2] = this.base[i3 + 2] * fade;
    }
    this.points.geometry.attributes.position.needsUpdate = true;
    this.points.geometry.attributes.color.needsUpdate = true;
  }
}