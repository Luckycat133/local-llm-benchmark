// 展厅结构：参数化不可能空间 —— 所有形态都是连续变量的函数，
// 转场时参数经过“中间不可能构型”插值，空间因此连续折叠变形。
import * as THREE from 'three';

const TAU = Math.PI * 2;
const KEYS = ['radius','height','tilt','twist','pillars','rings','ceiling','ramp','pedestal','door'];
export const mixParams = (a,b,t) => { const o={}; for(const k of KEYS) o[k] = a[k]+(b[k]-a[k])*t; return o; };
export const lerpAngle = (a,b,t) => {
  let d = (b-a) % TAU; if(d > Math.PI) d -= TAU; if(d < -Math.PI) d += TAU;
  return a + d*t;
};
export const doorWorld = def => {
  const d = def.params.door, r = def.params.radius - 1.1;
  return new THREE.Vector3(Math.sin(d)*r, 0, Math.cos(d)*r);
};

export const HALL_DEFS = [
  { name:'中央中庭', en:'THE ATRIUM · 0', cap:9, prey:10,
    spawns:[{s:'atrium',n:1,at:[0,0,0]},{s:'breath',n:4}],
    params:{ hue:0.58, radius:16, height:10, tilt:0.15, twist:0.25, pillars:14, rings:7, ceiling:0, ramp:0, pedestal:1, door:-Math.PI/2 } },
  { name:'呼吸厅', en:'HALL OF BREATH · Ⅰ', cap:12, prey:14,
    spawns:[{s:'breath',n:7}],
    params:{ hue:0.52, radius:13, height:8, tilt:0.24, twist:0.6, pillars:10, rings:6, ceiling:0.1, ramp:1, pedestal:0, door:Math.PI } },
  { name:'捕食厅', en:'HALL OF THE MAW · Ⅱ', cap:12, prey:18,
    spawns:[{s:'pounce',n:6}],
    params:{ hue:0.02, radius:15, height:7, tilt:-0.2, twist:1.0, pillars:16, rings:5, ceiling:0.3, ramp:0, pedestal:0, door:0 } },
  { name:'繁殖厅', en:'HALL OF PROPAGATION · Ⅲ', cap:14, prey:12,
    spawns:[{s:'spawn',n:6}],
    params:{ hue:0.32, radius:12, height:9, tilt:0.32, twist:1.6, pillars:8, rings:8, ceiling:0.45, ramp:1, pedestal:0, door:Math.PI/2 } },
  { name:'衰老厅', en:'HALL OF RUST · Ⅳ', cap:10, prey:8, ageBias:1,
    spawns:[{s:'breath',n:4},{s:'pounce',n:3}],
    params:{ hue:0.06, radius:14, height:12, tilt:0.5, twist:2.4, pillars:12, rings:6, ceiling:0.65, ramp:1, pedestal:0, door:Math.PI } },
];
// 转场中间构型：细长的螺旋井 + 天花倒悬 —— 不可能空间
export const INTERSTITIAL = { hue:0.55, radius:4.2, height:30, tilt:0.8, twist:5.5, pillars:0, rings:14, ceiling:1, ramp:1, pedestal:0, door:0 };

const ease = x => x<0.5 ? 2*x*x : 1-Math.pow(-2*x+2,2)/2;
export { ease };

export class HallStructure {
  constructor(scene){
    this.scene = scene;
    this.g = new THREE.Group();
    scene.add(this.g);
    this.params = { ...HALL_DEFS[0].params };
    this.twistSpin = 0;

    const wallMat = new THREE.MeshStandardMaterial({ color:0x2b2620, metalness:0.9, roughness:0.42, side:THREE.DoubleSide });
    this.wallMat = wallMat;
    const stripMat = new THREE.MeshStandardMaterial({ color:0x111111, emissive:0xc9a35b, emissiveIntensity:0.9, metalness:0.4, roughness:0.5 });
    this.stripMat = stripMat;

    // 地板
    this.floor = new THREE.Mesh(
      new THREE.CircleGeometry(1, 48).rotateX(-Math.PI/2),
      new THREE.MeshStandardMaterial({ color:0x15130f, metalness:0.7, roughness:0.6, side:THREE.DoubleSide }));
    this.g.add(this.floor);

    // 发光环
    this.rings = [];
    const ringGeo = new THREE.RingGeometry(0.965, 1, 64).rotateX(-Math.PI/2);
    for(let i=0;i<14;i++){
      const m = new THREE.Mesh(ringGeo, new THREE.MeshBasicMaterial({ color:0xc9a35b, transparent:true, opacity:0.3, side:THREE.DoubleSide }));
      m.position.y = 0.02 + i*0.001;
      this.g.add(m); this.rings.push(m);
    }
    // 墙板（24 块，带光带与踢脚）
    this.panels = [];
    const panelGeo = new THREE.PlaneGeometry(1,1);
    const stripGeo = new THREE.BoxGeometry(1,0.08,0.06);
    const baseGeo = new THREE.BoxGeometry(1,0.5,0.12);
    for(let i=0;i<24;i++){
      const piv = new THREE.Group();
      const pl = new THREE.Mesh(panelGeo, wallMat);
      const st = new THREE.Mesh(stripGeo, stripMat);
      const bs = new THREE.Mesh(baseGeo, wallMat);
      piv.add(pl); piv.add(st); piv.add(bs);
      this.g.add(piv);
      this.panels.push({piv, pl, st, bs});
    }
    // 立柱
    this.pillars = [];
    const pilGeo = new THREE.BoxGeometry(1,1,1);
    for(let i=0;i<16;i++){
      const m = new THREE.Mesh(pilGeo, wallMat);
      this.g.add(m); this.pillars.push(m);
    }
    // 天花（双环，可倒悬入地）
    const ceilGeo = new THREE.TorusGeometry(1, 0.14, 8, 48).rotateX(Math.PI/2);
    this.ceil1 = new THREE.Mesh(ceilGeo, wallMat);
    this.ceil2 = new THREE.Mesh(ceilGeo, stripMat);
    this.g.add(this.ceil1, this.ceil2);
    // 螺旋不可能坡道
    this.rampG = new THREE.Group();
    this.rampSteps = [];
    const stepGeo = new THREE.BoxGeometry(1.7, 0.16, 0.9);
    const stepMat = new THREE.MeshStandardMaterial({ color:0x2b2620, metalness:0.85, roughness:0.4, emissive:0x6a5426, emissiveIntensity:0.25 });
    for(let i=0;i<14;i++){
      const m = new THREE.Mesh(stepGeo, stepMat);
      this.rampG.add(m); this.rampSteps.push(m);
    }
    this.g.add(this.rampG);
    // 中央展台
    this.pedestal = new THREE.Mesh(
      new THREE.CylinderGeometry(1,1.25,0.5,28),
      new THREE.MeshStandardMaterial({ color:0x3a3128, metalness:0.9, roughness:0.35 }));
    this.g.add(this.pedestal);
    // 变形之门（门框 + 光膜 + 立柱）
    this.doorG = new THREE.Group();
    const frame = new THREE.Mesh(new THREE.TorusGeometry(1.5, 0.12, 10, 48),
      new THREE.MeshStandardMaterial({ color:0x4a3d26, metalness:0.95, roughness:0.3, emissive:0xc9a35b, emissiveIntensity:0.5 }));
    const film = new THREE.Mesh(new THREE.CircleGeometry(1.42, 48),
      new THREE.MeshBasicMaterial({ color:0xc9a35b, transparent:true, opacity:0.25, side:THREE.DoubleSide, blending:THREE.AdditiveBlending, depthWrite:false }));
    this.doorFilm = film;
    const post = new THREE.Mesh(new THREE.BoxGeometry(0.25,4.4,0.25), wallMat);
    const post2 = post.clone();
    this.doorG.add(frame, film, post, post2);
    this.doorPost = post; this.doorPost2 = post2;
    this.g.add(this.doorG);
  }
  setParams(p){ for(const k of KEYS) this.params[k] = p[k]; }
  update(dt, time, spinning){
    const p = this.params;
    this.twistSpin += spinning ? dt*2.4 : 0;
    this.twistSpin *= Math.pow(0.05, dt);
    this.g.rotation.y = time*0.015 + this.twistSpin*0.6;

    // 地板与环
    this.floor.scale.setScalar(p.radius);
    for(let i=0;i<14;i++){
      const k = i + 1;
      const vis = Math.max(0, Math.min(1, p.rings - i));
      const r = this.rings[i];
      r.scale.setScalar(Math.max(0.001, (k / Math.max(1, p.rings)) * p.radius * 0.96));
      r.material.opacity = 0.3*vis + 0.05;
    }
    // 墙板：螺旋偏移 + 交替内倾 = 不可能之环
    const N = 24, r = p.radius, h = p.height;
    for(let i=0;i<N;i++){
      const base = i/N*TAU;
      const a = base + p.twist*(i/N)*1.7;
      const w = (TAU*r/N)*1.3;
      const P = this.panels[i];
      P.piv.position.set(Math.sin(a)*r, 0, Math.cos(a)*r);
      P.piv.rotation.y = a;
      P.piv.rotation.z = p.tilt*(i%2?1:-1)*0.55;
      P.pl.scale.set(w, h, 1);
      P.pl.position.y = h/2;
      P.st.scale.set(w, 0.08, 0.06);
      P.st.position.set(0, h*0.96, 0.07);
      P.bs.scale.set(w, 0.5, 0.12);
      P.bs.position.set(0, 0.25, 0.07);
    }
    // 立柱
    for(let i=0;i<16;i++){
      const k = Math.max(0, Math.min(1, p.pillars - i));
      const a = i/16*TAU + 0.19;
      const m = this.pillars[i];
      m.position.set(Math.sin(a)*r*0.82, Math.max(0.001, h*0.75*k)/2, Math.cos(a)*r*0.82);
      m.scale.set(0.45*Math.max(0.001,k), Math.max(0.001, h*0.75*k), 0.45*Math.max(0.001,k));
    }
    // 天花倒悬
    const cy = h*(1 - p.ceiling*1.55);
    this.ceil1.position.y = cy;
    this.ceil1.scale.setScalar(Math.max(0.001, r*0.92));
    this.ceil2.position.y = cy*0.985;
    this.ceil2.scale.setScalar(Math.max(0.001, r*0.55));
    // 螺旋坡道
    this.rampG.scale.setScalar(Math.max(0.0001, p.ramp));
    const R = Math.max(0.001, r*0.45);
    for(let i=0;i<14;i++){
      const a = i/14*2.6*TAU;
      const m = this.rampSteps[i];
      m.position.set(Math.sin(a)*R, (i/14)*h*0.72, Math.cos(a)*R);
      m.rotation.y = -a;
    }
    // 展台
    const pd = p.pedestal;
    this.pedestal.scale.set(2.5*Math.max(0.001,pd), Math.max(0.001,pd), 2.5*Math.max(0.001,pd));
    this.pedestal.position.y = 0.25*pd;
    // 门
    const d = p.door, dr = Math.max(0.001, r - 0.4);
    this.doorG.position.set(Math.sin(d)*dr, 0, Math.cos(d)*dr);
    this.doorG.rotation.y = d + Math.PI;
    this.doorFilm.material.opacity = 0.18 + 0.12*Math.sin(time*2.2);
  }
}
