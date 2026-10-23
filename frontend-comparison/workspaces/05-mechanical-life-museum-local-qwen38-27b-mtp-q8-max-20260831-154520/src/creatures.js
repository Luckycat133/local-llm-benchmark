// 机械生物：呼吸 / 捕食 / 繁殖 / 衰老 / 触变 / 死亡散件
import * as THREE from 'three';

const TAU = Math.PI * 2;
const RUST = new THREE.Color(0x8a5a34);
const rnd = (a=1,b) => b===undefined ? Math.random()*a : a + Math.random()*(b-a);

export const SPECIES = {
  atrium: { cn:'摆锤鲸', speed:0.25, life:[220,320], size:1.5, body:'ico',  plates:7, legs:0, ring:1, float:1 },
  breath: { cn:'谐振鲸', speed:0.60, life:[ 90,150], size:1.0, body:'ico',  plates:6, legs:0 },
  pounce: { cn:'裂口蛛', speed:1.80, life:[ 55,105], size:0.75,body:'octa', plates:3, legs:6 },
  spawn:  { cn:'环殖蛞', speed:0.80, life:[120,190], size:0.9, body:'ico',  plates:8, legs:0, ring:1 },
};

const GEO = {
  ico:   new THREE.IcosahedronGeometry(0.55, 1),
  octa:  new THREE.OctahedronGeometry(0.58, 0),
  core:  new THREE.SphereGeometry(0.2, 14, 10),
  plate: new THREE.BoxGeometry(0.46, 0.05, 0.16),
  legA:  new THREE.BoxGeometry(0.07, 0.55, 0.07),
  legB:  new THREE.BoxGeometry(0.055, 0.5, 0.055),
  ring:  new THREE.TorusGeometry(0.85, 0.045, 8, 40),
  shadow:new THREE.CircleGeometry(0.65, 18),
  jaw:   new THREE.ConeGeometry(0.09, 0.3, 6),
};
const MAT_SHADOW = new THREE.MeshBasicMaterial({color:0x000000, transparent:true, opacity:0.35, depthWrite:false});
const ADJ = ['锈肺','齿轮','摆锤','涡旋','霜铜','裂光','沉钟','磁暴','余烬','空鸣'];

export class MechCreature {
  constructor(def, pos, opts={}){
    this.def = def;
    this.speciesKey = opts.species || def.species;
    this.spec = SPECIES[this.speciesKey];
    this.hue = def.params.hue + rnd(-0.04,0.04);
    if(opts.hueShift) this.hue = (this.hue + opts.hueShift + 1) % 1;
    this.gen = opts.gen || 1;
    this.size = this.spec.size * (opts.sizeMul || 1);
    this.lifespan = this.spec.life[0] + rnd(0,1)*(this.spec.life[1]-this.spec.life[0]);
    this.age = opts.age || 0;
    if(def.ageBias && !opts.noAgeBias) this.age = this.lifespan * rnd(0.35, 0.7);
    this.energy = 0.5;
    this.speedMul = rnd(0.85,1.15);
    this.alive = true;
    this.phase = rnd(TAU);
    this.pulse = 1;
    this.name = `${this.spec.cn} ${String((rnd(900)+100)|0)}「${ADJ[(rnd(ADJ.length))|0]}」`;

    this.pos = pos.clone();
    this.vel = new THREE.Vector3();
    this.group = new THREE.Group();
    this.group.position.copy(this.pos);
    this.group.userData.creature = this;

    this.bodyMat = new THREE.MeshStandardMaterial({
      color: new THREE.Color().setHSL(this.hue, 0.5, 0.5), metalness:0.85, roughness:0.32 });
    this.baseColor = this.bodyMat.color.clone();
    this.coreMat = new THREE.MeshStandardMaterial({
      color:0x111111,
      emissive: new THREE.Color().setHSL(this.hue, 0.9, 0.55),
      emissiveIntensity:1.2, metalness:0.2, roughness:0.4 });

    this.body = new THREE.Mesh(GEO[this.spec.body], this.bodyMat);
    this.core = new THREE.Mesh(GEO.core, this.coreMat);
    this.body.add(this.core);
    this.group.add(this.body);

    this.plateCount = Math.max(3, this.spec.plates + (opts.sizeMul<1 ? -2 : 0));
    this.plates = [];
    this.rebuildPlates();

    if(this.spec.ring){
      this.ringM = new THREE.Mesh(GEO.ring, this.coreMat);
      this.ringM.rotation.x = Math.PI/2;
      this.body.add(this.ringM);
    }
    this.legs = [];
    if(this.spec.legs){
      for(let i=0;i<this.spec.legs;i++){
        const g = new THREE.Group();
        const a = i/this.spec.legs*TAU;
        g.position.set(Math.sin(a)*0.3, -0.15, Math.cos(a)*0.3);
        g.rotation.y = a;
        const up = new THREE.Mesh(GEO.legA, this.bodyMat); up.position.y = -0.25;
        const lo = new THREE.Mesh(GEO.legB, this.bodyMat); lo.position.set(0, -0.5, 0.02);
        up.add(lo); g.add(up);
        this.legs.push({g, up, lo});
        this.group.add(g);
      }
    }
    if(this.spec.body==='octa'){
      for(const sx of [0.09,-0.09]){
        const j = new THREE.Mesh(GEO.jaw, this.bodyMat);
        j.rotation.x = Math.PI/2; j.position.set(sx, 0, 0.55);
        this.body.add(j);
      }
    }
    const sh = new THREE.Mesh(GEO.shadow, MAT_SHADOW);
    sh.rotation.x = -Math.PI/2;
    sh.position.y = this.spec.float ? -2.3 : -1.12;
    this.group.add(sh);
    this.group.scale.setScalar(this.size);
    def.group.add(this.group);
  }
  rebuildPlates(){
    for(const pl of this.plates) this.body.remove(pl.m);
    this.plates = [];
    for(let i=0;i<this.plateCount;i++){
      const p = new THREE.Mesh(GEO.plate, this.bodyMat);
      const a = i/this.plateCount*TAU;
      p.position.set(Math.sin(a)*0.52, rnd(-0.2,0.2), Math.cos(a)*0.52);
      p.rotation.y = a;
      p.rotation.x = rnd(-0.3,0.3);
      p.scale.setScalar(rnd(0.8,1.2));
      this.plates.push({m:p, baseX:p.rotation.x});
      this.body.add(p);
    }
  }
  info(){
    const af = this.age/this.lifespan;
    const status = af<0.15 ? '幼体' : af<0.7 ? '成体' : '暮年';
    return { name:this.name, status, age:Math.floor(this.age), gen:this.gen,
      energy:Math.round(this.energy*100), size:(this.size/this.spec.size).toFixed(2) };
  }
  feed(){ this.energy = Math.min(1, this.energy+0.4); this.pulse = 1.25; }
  mutate(){
    const dh = rnd(-0.18,0.18);
    this.hue = (this.hue + dh + 1) % 1;
    this.baseColor.setHSL(this.hue, 0.45 + 0.2*Math.random(), 0.42 + 0.15*Math.random());
    this.size = Math.min(1.8, Math.max(0.45, this.size * rnd(0.85,1.3)));
    this.speedMul = Math.min(2, Math.max(0.4, this.speedMul * rnd(0.8,1.35)));
    if(Math.random() < 0.6) this.plateCount = Math.max(2, Math.min(10, this.plateCount + (Math.random()<0.5?-1:1)));
    this.rebuildPlates();
    this.pulse = 1.4;
    return `触变 · ${this.name}：色相${dh>=0?'+':''}${Math.round(dh*360)}°，体型 ×${(this.size/this.spec.size).toFixed(2)}`;
  }
  die(hall){ this.alive = false; hall.onDeath(this); }

  update(dt, t, hall){
    if(!this.alive) return;
    this.age += dt;
    const ageFrac = Math.min(1, this.age/this.lifespan);
    if(this.age >= this.lifespan){ this.die(hall); return; }
    this.energy = Math.max(0, this.energy - dt*(0.012 + 0.01*ageFrac));
    this.pulse += (1-this.pulse)*Math.min(1, dt*3);

    // ---- 呼吸 ----
    const br = Math.sin(t*(1.1 + this.spec.speed)*(1-0.4*ageFrac) + this.phase);
    this.body.scale.set(1+0.06*br, 1+0.09*br, 1+0.06*br);
    this.coreMat.emissiveIntensity = (0.5 + 0.9*(0.5+0.5*br)) * (1-0.6*ageFrac);
    for(let i=0;i<this.plates.length;i++){
      const pl = this.plates[i];
      const open = 0.25 + 0.35*(0.5+0.5*br);
      pl.m.rotation.x = pl.baseX + (i%2? open : -open)*0.45;
    }
    if(this.ringM){
      const rs = 1 + 0.12*this.energy + 0.08*br;
      this.ringM.scale.setScalar(rs);
    }
    // ---- 衰老外观 ----
    this.bodyMat.color.copy(this.baseColor).lerp(RUST, ageFrac*0.75);
    this.bodyMat.roughness = 0.3 + ageFrac*0.4;
    this.group.scale.setScalar(this.size * (1-0.15*ageFrac) * this.pulse);

    if(this.spec.float){
      // 中庭巨鲸：悬浮、缓旋、不捕食
      this.group.rotation.y += dt*0.15;
      this.group.position.y = 2.4 + Math.sin(t*0.4 + this.phase)*0.15;
      return;
    }
    // ---- 捕食 / 游荡 ----
    const sp = this.spec.speed * this.speedMul * (1-0.55*ageFrac);
    let target = null, best = 9;
    for(const pr of hall.prey){
      const d = pr.mesh.position.distanceTo(this.pos);
      if(d < best){ best = d; target = pr; }
    }
    const tmp = new THREE.Vector3();
    if(target){
      tmp.subVectors(target.mesh.position, this.pos).normalize();
      this.vel.addScaledVector(tmp, dt*2.4*sp);
    } else {
      const wa = t*0.3 + this.phase*7;
      this.vel.addScaledVector(tmp.set(Math.cos(wa)*0.4, 0, Math.sin(wa*0.8)*0.4), dt*sp*0.5);
    }
    this.vel.multiplyScalar(1 - Math.min(1, dt*1.6));
    if(this.vel.length() > sp) this.vel.setLength(sp);
    this.pos.addScaledVector(this.vel, dt);
    const r = hall.radius - 1.2;
    const d2 = Math.hypot(this.pos.x, this.pos.z);
    if(d2 > r){ this.pos.x *= r/d2; this.pos.z *= r/d2; this.vel.multiplyScalar(-0.3); }
    if(hall.pedestalR > 0){
      const dd = Math.hypot(this.pos.x, this.pos.z);
      if(dd < hall.pedestalR){ this.pos.x *= hall.pedestalR/dd; this.pos.z *= hall.pedestalR/dd; }
    }
    this.group.position.x = this.pos.x;
    this.group.position.z = this.pos.z;
    if(this.vel.lengthSq() > 0.01){
      const ty = Math.atan2(this.vel.x, this.vel.z);
      let dy = ty - this.group.rotation.y;
      dy = Math.atan2(Math.sin(dy), Math.cos(dy));
      this.group.rotation.y += dy*Math.min(1, dt*4);
    }
    // 腿部摆动
    const stepAmt = Math.min(1, this.vel.length()/Math.max(0.001, sp));
    for(let i=0;i<this.legs.length;i++){
      const L = this.legs[i];
      const sw = Math.sin(t*6*this.speedMul + i*Math.PI/3)*0.7*stepAmt;
      L.up.rotation.x = sw*0.6;
      L.lo.rotation.x = -sw*0.9 + 0.35;
    }
    // 暮年震颤
    if(ageFrac > 0.6){
      const j = (ageFrac-0.6)*0.06;
      this.group.rotation.x = rnd(-j,j);
      this.group.rotation.z = rnd(-j,j);
    } else {
      this.group.rotation.x *= 0.9; this.group.rotation.z *= 0.9;
    }
    // ---- 吞食 ----
    if(target && best < 0.9){
      target.eaten();
      this.energy = Math.min(1, this.energy + 0.25);
      this.pulse = 1.18;
    }
    // ---- 繁殖 ----
    if(this.energy > 0.92 && this.gen < 4 && hall.creatures.length < hall.cap && Math.random() < dt*0.3){
      const baby = hall.spawnCreature({species:this.speciesKey, gen:this.gen+1, sizeMul:0.62, pos:this.pos, hueShift:rnd(-0.06,0.06)});
      if(baby){
        this.energy = 0.4; this.pulse = 1.3;
        hall.onLog(`繁殖 · ${this.name} 分裂出第 ${baby.gen} 代幼体`);
        hall.onEvent('birth');
      }
    }
  }
}

export class Prey {
  constructor(hall){
    this.hall = hall;
    this.mat = new THREE.MeshStandardMaterial({
      color:0x0a1a12, emissive:new THREE.Color().setHSL(0.36, 0.9, 0.6), emissiveIntensity:1.6 });
    this.mesh = new THREE.Mesh(new THREE.TetrahedronGeometry(0.09), this.mat);
    this.spin = rnd(1,3); this.pop = 0;
    hall.group.add(this.mesh);
    this.respawn();
  }
  respawn(){
    const a = rnd(TAU), rad = this.hall.radius*rnd(0.15, 0.85);
    this.mesh.position.set(Math.sin(a)*rad, rnd(0.5,3.2), Math.cos(a)*rad);
    this.phase = rnd(TAU);
    this.mesh.scale.setScalar(1);
  }
  eaten(){ this.respawn(); this.pop = 1; }
  update(dt, t){
    this.mesh.rotation.y += dt*this.spin;
    this.mesh.rotation.x += dt*this.spin*0.7;
    this.mesh.position.y += Math.sin(t*1.3 + this.phase)*dt*0.3;
    this.pop *= Math.pow(0.01, dt);
    this.mesh.scale.setScalar(1 + this.pop*1.6);
  }
}

const _wp = new THREE.Vector3(), _wq = new THREE.Quaternion(), _ws = new THREE.Vector3();

export class Hall {
  constructor(scene, idx, def, hooks, visible){
    this.idx = idx; this.def = def;
    this.group = new THREE.Group();
    this.group.visible = visible;
    scene.add(this.group);
    this.vis = visible;
    this.radius = def.params.radius;
    this.cap = def.cap;
    this.pedestalR = def.params.pedestal ? 2.7 : 0;
    this.creatures = []; this.prey = []; this.fx = []; this.ripples = [];
    this.respawnIn = 0;
    this.onLog = hooks.onLog; this.onEvent = hooks.onEvent;
    for(const sp of def.spawns)
      for(let i=0;i<sp.n;i++)
        this.spawnCreature({species:sp.s, pos: sp.at ? new THREE.Vector3(...sp.at) : null});
    for(let i=0;i<def.prey;i++) this.prey.push(new Prey(this));
  }
  spawnCreature(opts={}){
    if(this.creatures.length >= this.cap) return null;
    const def = this.def;
    let pos;
    if(opts.pos) pos = opts.pos.clone().add(new THREE.Vector3(rnd(-1.2,1.2), 0, rnd(-1.2,1.2)));
    else {
      const a = rnd(TAU), rad = this.radius*rnd(0.25, 0.8);
      pos = new THREE.Vector3(Math.sin(a)*rad, 0, Math.cos(a)*rad);
    }
    pos.y = SPECIES[opts.species || def.species].float ? 2.4 : 1.15;
    const c = new MechCreature({params:def.params, ageBias:def.ageBias, group:this.group}, pos, opts);
    this.creatures.push(c);
    return c;
  }
  onDeath(c){
    // 收集世界变换 → 散件
    const meshes = [];
    c.group.traverse(o => { if(o.isMesh) meshes.push(o); });
    for(const o of meshes){
      o.getWorldPosition(_wp); o.getWorldQuaternion(_wq); o.getWorldScale(_ws);
      const mat = o.material.clone(); mat.transparent = true;
      const m = new THREE.Mesh(o.geometry, mat);
      m.position.copy(_wp); m.quaternion.copy(_wq); m.scale.copy(_ws);
      this.group.add(m);
      this.fx.push({ mesh:m, t:0,
        vel:new THREE.Vector3(rnd(-2.2,2.2), rnd(0.6,2.8), rnd(-2.2,2.2)),
        av:new THREE.Vector3(rnd(-4,4), rnd(-4,4), rnd(-4,4)) });
    }
    this.group.remove(c.group);
    this.creatures.splice(this.creatures.indexOf(c), 1);
    this.respawnIn = 8;
    this.onLog(`归档 · ${c.name} 停止运转，零件散落展台`);
    this.onEvent('death');
  }
  ripple(pos){
    const m = new THREE.Mesh(
      new THREE.TorusGeometry(0.4, 0.02, 6, 32),
      new THREE.MeshBasicMaterial({color:0xc9a35b, transparent:true, opacity:0.9, side:THREE.DoubleSide}));
    m.position.copy(pos); m.rotation.x = Math.PI/2;
    this.group.add(m);
    this.ripples.push({mesh:m, t:0});
  }
  update(dt, t){
    if(!this.vis) return;
    for(const c of this.creatures) c.update(dt, t, this);
    for(const p of this.prey) p.update(dt, t);
    for(let i=this.fx.length-1;i>=0;i--){
      const f = this.fx[i]; f.t += dt;
      f.mesh.position.addScaledVector(f.vel, dt);
      f.vel.y -= 3.5*dt;
      f.mesh.rotation.x += f.av.x*dt; f.mesh.rotation.y += f.av.y*dt; f.mesh.rotation.z += f.av.z*dt;
      if(f.mesh.position.y < 0.06){ f.mesh.position.y = 0.06; f.vel.y *= -0.3; f.vel.x *= 0.8; f.vel.z *= 0.8; }
      const o = 1 - Math.max(0, (f.t-1.4)/1.4);
      if(o <= 0){ this.group.remove(f.mesh); f.mesh.material.dispose(); this.fx.splice(i,1); }
      else f.mesh.material.opacity = o;
    }
    for(let i=this.ripples.length-1;i>=0;i--){
      const r = this.ripples[i]; r.t += dt;
      r.mesh.scale.setScalar(1 + r.t*5);
      r.mesh.material.opacity = Math.max(0, 0.9 - r.t*1.6);
      if(r.t > 0.7){ this.group.remove(r.mesh); r.mesh.geometry.dispose(); r.mesh.material.dispose(); this.ripples.splice(i,1); }
    }
    if(this.respawnIn > 0){
      this.respawnIn -= dt;
      if(this.respawnIn <= 0){
        const pool = this.def.spawns.map(x=>x.s);
        const c = this.spawnCreature({species: pool[(Math.random()*pool.length)|0]});
        if(c) this.onLog(`归档 · 馆方补充新个体（第 1 代）`);
      }
    }
  }
}
