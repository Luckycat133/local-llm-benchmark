// 机械生命：程序化建模 + 呼吸/捕食/繁殖/衰老 状态机。
import * as THREE from 'three';
import * as audio from './audio.js';

const rand = (a, b) => a + Math.random() * (b - a);
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const TAU = Math.PI * 2;

export const SPECIES = {
  lung: {
    key: 'lung', name: '铜肺兽', latin: 'Pulmo ferreus', archetype: 'lung',
    hue: 0.075, size: 1.12, gears: 4, breath: 0.85, lifespan: 160, speed: 1.15,
    diet: 'motes', jaw: false, legs: 4, pop: 7,
    names: ['第七次呼气', '缓慢风箱', '铜肋', '半生之气'],
  },
  mantis: {
    key: 'mantis', name: '齿轮螳', latin: 'Mantis machina', archetype: 'mantis',
    hue: 0.46, size: 0.95, gears: 3, breath: 1.5, lifespan: 115, speed: 2.5,
    diet: 'hunt', jaw: true, legs: 6, pop: 5,
    names: ['第三次伏击', '双颚', '目带油光', '簌簌声'],
  },
  bell: {
    key: 'bell', name: '孢子钟虫', latin: 'Campana spora', archetype: 'bell',
    hue: 0.29, size: 0.72, gears: 2, breath: 1.25, lifespan: 95, speed: 0.75,
    diet: 'motes', jaw: false, legs: 0, pop: 9, breedBonus: 1.7,
    names: ['初鸣', '孢子摇篮曲', '空心', '露齿轮'],
  },
  tortoise: {
    key: 'tortoise', name: '锈甲龟', latin: 'Testudo ferrugo', archetype: 'tortoise',
    hue: 0.09, size: 1.3, gears: 5, breath: 0.4, lifespan: 460, speed: 0.5,
    diet: 'motes', jaw: false, legs: 4, pop: 4,
    names: ['行走的化石', '第40年', '壳上铭文', '晚锈'],
  },
};

const G = {
  sph: new THREE.IcosahedronGeometry(1, 1),
  ball: new THREE.SphereGeometry(1, 14, 10),
  cyl: new THREE.CylinderGeometry(1, 1, 1, 10),
  cone: new THREE.ConeGeometry(1, 1, 8),
  tor: new THREE.TorusGeometry(1, 0.14, 8, 20),
  box: new THREE.BoxGeometry(1, 1, 1),
};
const RUST = new THREE.Color(0x77452a);
const HITMAT = new THREE.MeshBasicMaterial({ transparent: true, opacity: 0, depthWrite: false, colorWrite: false });

let CAT = { A: 0, B: 0, C: 0, D: 0 };

export function defaultGenes(sp) {
  return {
    hue: sp.hue + rand(-0.03, 0.03),
    size: sp.size * rand(0.88, 1.12),
    gears: Math.max(1, sp.gears + Math.round(rand(-1, 1))),
    breath: sp.breath * rand(0.9, 1.1),
    lifespan: sp.lifespan * rand(0.85, 1.2),
    speed: sp.speed * rand(0.9, 1.1),
  };
}

export function mutateGenes(g, strength = 1) {
  return {
    hue: (g.hue + rand(-0.11, 0.11) * strength + 1) % 1,
    size: clamp(g.size * rand(0.78, 1.28) ** strength, 0.4, 1.8),
    gears: clamp(g.gears + Math.round(rand(-1.5, 1.5) * strength), 1, 7),
    breath: clamp(g.breath * rand(0.75, 1.3) ** strength, 0.2, 3.4),
    lifespan: clamp(g.lifespan * rand(0.7, 1.35) ** strength, 40, 700),
    speed: clamp(g.speed * rand(0.75, 1.3) ** strength, 0.2, 4.5),
  };
}

function mesh(geo, mat, sx, sy, sz, x, y, z) {
  const m = new THREE.Mesh(geo, mat);
  m.scale.set(sx, sy, sz);
  m.position.set(x, y, z);
  return m;
}

function buildLeg(mat, darkMat, len = 0.55, thin = 0.1) {
  const pivot = new THREE.Group();
  pivot.add(mesh(G.cyl, darkMat, thin, len, thin, 0, -len / 2, 0));
  const knee = new THREE.Group();
  knee.position.y = -len;
  knee.add(mesh(G.cyl, mat, thin * 0.75, len * 0.9, thin * 0.75, 0, -len * 0.45, 0));
  knee.add(mesh(G.sph, darkMat, thin * 1.3, thin * 1.3, thin * 1.3, 0, -len * 0.9, 0));
  pivot.add(knee);
  return { pivot, knee };
}

function buildModel(sp, genes) {
  const group = new THREE.Group();
  const posture = new THREE.Group();
  group.add(posture);
  const hue = genes.hue;
  const plateMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color().setHSL(hue, 0.5, 0.46), metalness: 0.85, roughness: 0.35,
  });
  const darkMat = new THREE.MeshStandardMaterial({
    color: new THREE.Color().setHSL(hue, 0.35, 0.18), metalness: 0.7, roughness: 0.6,
  });
  const coreMat = new THREE.MeshStandardMaterial({
    color: 0x120c06, emissive: new THREE.Color().setHSL((hue + 0.09) % 1, 0.95, 0.6),
    emissiveIntensity: 2, metalness: 0.2, roughness: 0.3,
  });
  const eyeMat = new THREE.MeshStandardMaterial({
    color: 0x0a0a0a, emissive: 0xffe9b0, emissiveIntensity: 1.6,
  });
  const parts = { plateMat, darkMat, coreMat, eyeMat, legs: [], gears: [], jaws: [], vents: [], torso: null, head: null, core: null };

  const A = sp.archetype;
  if (A === 'lung') {
    const thorax = new THREE.Group();
    thorax.add(mesh(G.ball, plateMat, 1.0, 0.8, 1.3, 0, 0, 0));
    for (let i = 0; i < 4; i++) {
      const ring = mesh(G.tor, darkMat, 0.98, 0.98, 0.98, 0, 0, -0.72 + i * 0.48);
      ring.scale.multiplyScalar(1 - Math.abs(i - 1.5) * 0.06);
      thorax.add(ring);
    }
    thorax.add(mesh(G.ball, coreMat, 0.3, 0.3, 0.3, 0, 0.1, 0));
    thorax.position.y = 1.05;
    posture.add(thorax);
    parts.torso = thorax; parts.core = thorax.children[4];
    const head = new THREE.Group();
    head.add(mesh(G.ball, plateMat, 0.34, 0.3, 0.38, 0, 0, 0));
    head.add(mesh(G.cyl, darkMat, 0.07, 0.42, 0.07, -0.14, 0.36, -0.05));
    head.add(mesh(G.cyl, darkMat, 0.07, 0.42, 0.07, 0.14, 0.36, -0.05));
    head.add(mesh(G.sph, eyeMat, 0.06, 0.06, 0.06, -0.16, 0.06, 0.3));
    head.add(mesh(G.sph, eyeMat, 0.06, 0.06, 0.06, 0.16, 0.06, 0.3));
    head.position.set(0, 1.28, 1.28);
    posture.add(head);
    parts.head = head;
    parts.vents.push(new THREE.Vector3(-0.14, 1.95, 1.2), new THREE.Vector3(0.14, 1.95, 1.2));
    for (let i = 0; i < 4; i++) {
      const lx = i < 2 ? -0.72 : 0.72, lz = i % 2 ? 0.62 : -0.62;
      const leg = buildLeg(plateMat, darkMat, 0.5, 0.11);
      leg.pivot.position.set(lx, 0.72, lz);
      posture.add(leg.pivot);
      parts.legs.push({ ...leg, phase: i * 1.7, base: 0 });
    }
  } else if (A === 'mantis') {
    const thorax = new THREE.Group();
    const body = mesh(G.cyl, plateMat, 0.4, 1.7, 0.4, 0, 0, -0.2);
    body.rotation.x = Math.PI / 2;
    thorax.add(body);
    thorax.add(mesh(G.ball, plateMat, 0.5, 0.44, 0.62, 0, 0.05, -1.0));
    thorax.add(mesh(G.ball, coreMat, 0.22, 0.22, 0.22, 0, 0.1, -0.95));
    thorax.position.y = 1.0;
    posture.add(thorax);
    parts.torso = thorax; parts.core = thorax.children[2];
    const neck = mesh(G.cyl, darkMat, 0.09, 0.7, 0.09, 0, 1.32, 0.55);
    neck.rotation.x = 0.7;
    posture.add(neck);
    const head = new THREE.Group();
    head.add(mesh(G.cone, plateMat, 0.26, 0.5, 0.26, 0, 0, 0.1).rotateX(Math.PI / 2));
    head.add(mesh(G.sph, eyeMat, 0.07, 0.07, 0.07, -0.16, 0.1, 0.05));
    head.add(mesh(G.sph, eyeMat, 0.07, 0.07, 0.07, 0.16, 0.1, 0.05));
    const jawU = new THREE.Group(), jawD = new THREE.Group();
    jawU.add(mesh(G.cone, darkMat, 0.09, 0.55, 0.09, 0, 0, 0.24).rotateX(Math.PI / 2 + 0.25));
    jawD.add(mesh(G.cone, darkMat, 0.09, 0.55, 0.09, 0, 0, 0.24).rotateX(Math.PI / 2 - 0.25));
    head.add(jawU, jawD);
    head.position.set(0, 1.62, 0.95);
    posture.add(head);
    parts.head = head; parts.jaws = [jawU, jawD];
    parts.vents.push(new THREE.Vector3(0, 1.3, -1.5));
    for (let i = 0; i < 6; i++) {
      const side = i < 3 ? -1 : 1;
      const leg = buildLeg(plateMat, darkMat, 0.62, 0.055);
      leg.pivot.position.set(side * 0.34, 0.95, 0.5 - (i % 3) * 0.55);
      leg.pivot.rotation.z = side * 0.85;
      posture.add(leg.pivot);
      parts.legs.push({ ...leg, phase: i * 1.05, base: side * 0.85, zAxis: true });
    }
    for (let i = 0; i < 2; i++) {
      const arm = mesh(G.cone, darkMat, 0.07, 0.8, 0.07, (i ? 1 : -1) * 0.3, 1.05, 0.75);
      arm.rotation.set(1.9, 0, (i ? -1 : 1) * 0.3);
      posture.add(arm);
    }
  } else if (A === 'bell') {
    const thorax = new THREE.Group();
    const dome = mesh(G.ball, plateMat, 0.92, 0.72, 0.92, 0, 0.32, 0);
    thorax.add(dome);
    const skirt = new THREE.Mesh(new THREE.CylinderGeometry(0.98, 0.72, 0.42, 12, 1, true), plateMat);
    skirt.material = plateMat; skirt.position.y = -0.12;
    thorax.add(skirt);
    thorax.add(mesh(G.ball, coreMat, 0.3, 0.3, 0.3, 0, -0.05, 0));
    thorax.position.y = 1.15;
    posture.add(thorax);
    parts.torso = thorax; parts.core = thorax.children[2];
    const head = new THREE.Group();
    head.add(mesh(G.sph, eyeMat, 0.09, 0.09, 0.09, 0, 0, 0.55));
    head.position.set(0, 1.35, 0.35);
    posture.add(head);
    parts.head = head;
    parts.vents.push(new THREE.Vector3(0, 2.0, 0));
    for (let i = 0; i < 5; i++) {
      const a = (i / 5) * TAU;
      const cab = mesh(G.cyl, darkMat, 0.035, 0.85, 0.035, Math.cos(a) * 0.55, 0.55, Math.sin(a) * 0.55);
      cab.rotation.z = Math.cos(a) * 0.18;
      cab.rotation.x = -Math.sin(a) * 0.18;
      posture.add(cab);
    }
  } else { // tortoise
    const thorax = new THREE.Group();
    thorax.add(mesh(G.ball, plateMat, 1.28, 0.52, 1.45, 0, 0.3, 0));
    const rim = mesh(G.tor, darkMat, 1.24, 1.4, 1.24, 0, 0.12, 0);
    rim.rotation.x = Math.PI / 2;
    thorax.add(rim);
    thorax.add(mesh(G.ball, coreMat, 0.24, 0.2, 0.24, 0, 0.1, -0.4));
    thorax.position.y = 0.78;
    posture.add(thorax);
    parts.torso = thorax; parts.core = thorax.children[2];
    const head = new THREE.Group();
    head.add(mesh(G.ball, plateMat, 0.26, 0.22, 0.34, 0, 0, 0));
    head.add(mesh(G.sph, eyeMat, 0.055, 0.055, 0.055, -0.13, 0.07, 0.24));
    head.add(mesh(G.sph, eyeMat, 0.055, 0.055, 0.055, 0.13, 0.07, 0.24));
    head.position.set(0, 0.85, 1.5);
    posture.add(head);
    parts.head = head;
    parts.vents.push(new THREE.Vector3(0, 1.35, -0.6));
    const tail = mesh(G.cone, darkMat, 0.1, 0.5, 0.1, 0, 0.7, -1.55);
    tail.rotation.x = -1.9;
    posture.add(tail);
    for (let i = 0; i < 4; i++) {
      const lx = i < 2 ? -0.85 : 0.85, lz = i % 2 ? 0.8 : -0.8;
      const leg = buildLeg(plateMat, darkMat, 0.34, 0.16);
      leg.pivot.position.set(lx, 0.62, lz);
      posture.add(leg.pivot);
      parts.legs.push({ ...leg, phase: i * 1.6, base: 0 });
    }
  }

  // 齿轮：数量由基因决定，侧身/背部旋转
  for (let i = 0; i < genes.gears; i++) {
    const side = i % 2 ? 1 : -1;
    const g = mesh(G.tor, darkMat, 0.26, 0.26, 0.26,
      side * (A === 'bell' ? 0.5 : 0.78), rand(0.7, 1.3), rand(-0.7, 0.7));
    g.rotation.y = Math.PI / 2;
    posture.add(g);
    parts.gears.push({ mesh: g, speed: rand(0.8, 2.2) * (i % 2 ? 1 : -1), axis: 'z' });
    const spoke = mesh(G.box, plateMat, 0.5, 0.06, 0.06, 0, 0, 0);
    g.add(spoke);
  }
  if (A === 'tortoise') {
    for (let i = 0; i < 2; i++) {
      const g = mesh(G.tor, darkMat, 0.3, 0.3, 0.3, rand(-0.5, 0.5), 1.32, rand(-0.6, 0.4));
      g.rotation.x = Math.PI / 2;
      posture.add(g);
      parts.gears.push({ mesh: g, speed: rand(0.4, 1.0), axis: 'y' });
    }
  }

  const hit = new THREE.Mesh(G.sph, HITMAT);
  hit.scale.setScalar(1.25);
  hit.position.y = 1.0;
  group.add(hit);
  parts.hit = hit;

  return { group, parts, posture };
}

let UID = 0;

export class Creature {
  constructor(hall, speciesKey, genes, pos, opts = {}) {
    this.uid = ++UID;
    this.hall = hall;
    this.sp = SPECIES[speciesKey];
    this.genes = genes;
    this.generation = opts.generation || 0;
    this.wear = opts.wear || 0;
    this.energy = opts.energy ?? rand(45, 80);
    this.growth = opts.growth ?? 1;
    this.scaleCur = this.growth;
    this.dead = false;
    this.statue = false;
    this.dying = false;
    this.dieT = 0;
    this.deathCause = '';
    this.state = 'wander';
    this.stateT = rand(1, 4);
    this.target = new THREE.Vector3();
    this.vel = new THREE.Vector3();
    this.facing = rand(0, TAU);
    this.excitement = 0;
    this.breathPhase = rand(0, TAU);
    this.reproCd = rand(8, 26);
    this.lastSteam = 0;
    this.noticed = false;
    this.clickCd = 0;
    this.crumble = 0;

    CAT[hall.def.id] = (CAT[hall.def.id] || 0) + 1;
    const n = CAT[hall.def.id];
    this.catalog = `No.${hall.def.id}-${String(n).padStart(3, '0')}`;
    this.name = this.sp.names[n % this.sp.names.length];

    const { group, parts, posture } = buildModel(this.sp, this.genes);
    this.group = group;
    this.parts = parts;
    this.posture = posture;
    this.baseColor = parts.plateMat.color.clone();
    this.baseEmissive = parts.coreMat.emissive.clone();
    this.hit = parts.hit;
    this.hit.userData.creature = this;
    group.position.set(pos.x, 0, pos.z);
    group.scale.setScalar(this.genes.size * this.scaleCur);
    hall.group.add(group);
  }

  get label() {
    const st = this.statue ? '标本' : this.dying ? '临终' : ['游荡', '停驻', '觅食', '捕猎', '受惊', '衰老'][
      { wander: 0, idle: 1, graze: 2, hunt: 3, flinch: 4, dying: 5 }[this.state] ?? 0];
    return `${this.sp.name} 「${this.name}」 ${this.catalog}`;
  }

  aliveCount() { return this.hall.aliveCount(); }

  // force=true：人工干预（喂食/催殖/离厅被动生态）门槛降为能量 40；自然繁殖需 68。
  canReproduce(force = false) {
    if (this.dead || this.dying || this.statue) return false;
    if (this.growth < 0.95 || this.reproCd > 0) return false;
    const cap = this.sp.pop * (this.hall.def.id === 'C' ? 1.4 : 1);
    if (this.hall.aliveCount() >= cap) return false;
    return force ? this.energy >= 40 : this.energy >= 68;
  }

  reproduce(force = false, passive = false) {
    if (!this.canReproduce(force)) return false;
    const childGenes = mutateGenes(this.genes, 0.45);
    const off = new THREE.Vector3(rand(-1, 1), 0, rand(-1, 1)).multiplyScalar(1.2);
    const child = new Creature(this.hall, this.sp.key, childGenes,
      this.group.position.clone().add(off), { growth: 0.3, generation: this.generation + 1, wear: 0, energy: 55 });
    child.facing = this.facing + Math.PI;
    this.hall.creatures.push(child);
    this.energy -= 45;
    this.reproCd = 30 / (this.sp.breedBonus || 1);
    this.hall.burst(this.group.position.x, 1.2, this.group.position.z, 20, 0xbfffd9, 2.6);
    if (!this.hall.silent) audio.chime();
    this.hall.say(`一只${this.sp.name}裂开了腹甲——第 ${child.generation + 1} 代幼体滚落出来，湿漉漉的齿轮还在空转。`);
    this.hall.ui.event('birth', {
      hall: this.hall.def.id, parent: this.catalog, child: child.catalog,
      generation: child.generation + 1, manual: !!force && !passive,
      alive: this.hall.aliveCount(),
    });
    return true;
  }

  poke(dir, point) {
    if (this.statue || this.dying) {
      audio.clank(0.35);
      this.hall.say('标本沉默。你的指尖只碰到一层温热的锈。');
      this.hall.ui.event('poke', { hall: this.hall.def.id, catalog: this.catalog, statue: true, refused: true });
      return;
    }
    this.state = 'flinch';
    this.stateT = 0.75;
    this.flinchDir = (dir || new THREE.Vector3(0, 0, -1)).clone();
    this.excitement = 1;
    this.vel.addScaledVector(this.flinchDir, -2.4);
    audio.clank(1);
    const lines = [
      '它颤抖了一下，齿轮咬合声骤然收紧。',
      '你触到温热的金属。它的呼吸乱了一拍。',
      '它转过来了——光圈收缩，正在打量你。',
      '一阵细小的电麻顺着你的指尖爬回去。',
    ];
    this.hall.say(lines[Math.floor(Math.random() * lines.length)]);
    this.hall.ui.event('poke', { hall: this.hall.def.id, catalog: this.catalog, statue: !!this.statue });
  }

  feed() {
    if (this.dead || this.dying || this.statue) { this.hall.say('能量尘落在标本壳上，滑进了锈缝里。'); return false; }
    this.energy = Math.min(100, this.energy + 35);
    this.excitement = Math.max(this.excitement, 0.8);
    const p = this.group.position;
    this.hall.burst(p.x, 1.3 * this.genes.size, p.z, 16, 0xffe2a0, 2.2);
    audio.chime();
    this.hall.say('你注入了一枚能量尘。它的齿轮转快了些，锈色似乎退了一度。');
    this.hall.ui.event('feed', { hall: this.hall.def.id, catalog: this.catalog, energy: Math.round(this.energy) });
    return true;
  }

  mutate() {
    if (this.dead || this.dying || this.statue) { this.hall.say('你无法改刻一件已经结束的作品。'); return false; }
    const old = { ...this.genes };
    this.genes = mutateGenes(this.genes, 1);
    // 应用：体型 / 颜色 / 齿轮数 / 呼吸
    const g = this.genes;
    this.parts.plateMat.color.setHSL(g.hue, 0.5, 0.46);
    this.baseColor.copy(this.parts.plateMat.color);
    this.parts.coreMat.emissive.setHSL((g.hue + 0.09) % 1, 0.95, 0.6);
    if (g.gears !== old.gears) this.rebuildGears();
    const p = this.group.position;
    this.hall.burst(p.x, 1.4, p.z, 22, 0xd8b0ff, 3);
    audio.zap();
    const ds = ((g.size / old.size - 1) * 100).toFixed(0);
    this.hall.say(`基因改刻完成：体型${ds >= 0 ? '+' : ''}${ds}%，齿轮 ${g.gears} 枚，呼吸${g.breath > old.breath ? '更急促' : '更缓慢'}。`);
    this.hall.ui.event('mutate', {
      hall: this.hall.def.id, catalog: this.catalog,
      sizeDelta: +(g.size / old.size).toFixed(3), gears: g.gears, gearCount: this.parts.gears.length,
    });
    return true;
  }

  rebuildGears() {
    const want = this.genes.gears;
    const cur = this.parts.gears.length;
    for (let i = cur; i < want; i++) {
      const side = i % 2 ? 1 : -1;
      const g = new THREE.Mesh(G.tor, this.parts.darkMat);
      g.scale.setScalar(0.26);
      g.position.set(side * 0.78, rand(0.7, 1.3), rand(-0.7, 0.7));
      g.rotation.y = Math.PI / 2;
      g.add(new THREE.Mesh(G.box, this.parts.plateMat));
      g.children[0].scale.set(0.5, 0.06, 0.06);
      this.posture.add(g);
      this.parts.gears.push({ mesh: g, speed: rand(0.8, 2.2) * (i % 2 ? 1 : -1), axis: 'z' });
    }
    for (let i = cur - 1; i >= want; i--) {
      const gear = this.parts.gears[i];
      this.posture.remove(gear.mesh);
      this.parts.gears.splice(i, 1);
    }
  }

  hastenAge(amount = 0.12) {
    if (this.dead || this.dying || this.statue) { this.hall.say('时间对标本无效——它已经走完了。'); return false; }
    this.wear += amount;
    const p = this.group.position;
    this.hall.fx.rustDust(p.x, 1.2, p.z, 16);
    audio.hiss(0.8);
    this.hall.ui.event('erode', {
      hall: this.hall.def.id, catalog: this.catalog,
      wear: +this.wear.toFixed(3), amount, killed: this.wear >= 1,
    });
    if (this.wear >= 1) { this.wear = 1; this.beginDeath('erosion'); }
    else this.hall.say('时间粉尘落在它背上。锈蚀沿着接缝蔓延开来。');
    return true;
  }

  beginDeath(cause) {
    if (this.dying || this.dead) return;
    this.dying = true;
    this.deathCause = cause;
    this.dieT = 0;
    this.state = 'dying';
    audio.thud();
  }

  kill(cause) {
    if (this.dying || this.dead) return;
    const p = this.group.position;
    this.hall.burst(p.x, 1.0, p.z, 26, 0xff9a5a, 4);
    this.beginDeath(cause);
  }

  finishDeath() {
    this.dying = false;
    this.dead = true;
    this.statue = true;
    this.parts.coreMat.emissiveIntensity = 0.12;
    this.hall.ui.event('death', {
      hall: this.hall.def.id, catalog: this.catalog, cause: this.deathCause,
      generation: this.generation + 1, wore: +this.wear.toFixed(3),
    });
    this.hall.onDeath(this);
  }

  update(dt, t, playerPos) {
    if (this.crumble > 0) return;
    if (this.statue) {
      this.parts.coreMat.emissiveIntensity = 0.1 + 0.05 * Math.sin(t * 0.8 + this.uid);
      return;
    }
    if (this.dying) {
      this.dieT += dt;
      const k = clamp(this.dieT / 2.6, 0, 1);
      this.group.position.y = -k * 0.55;
      this.posture.rotation.z = k * 0.5;
      this.posture.rotation.x = k * 0.22;
      this.parts.coreMat.emissiveIntensity = 2 * (1 - k);
      for (const leg of this.parts.legs) leg.pivot.rotation.x = leg.base + k * 1.2;
      if (k >= 1) this.finishDeath();
      return;
    }

    // —— 衰老与能量消耗 ——
    this.wear += dt / this.genes.lifespan;
    this.energy = Math.max(0, this.energy - dt * 0.3);
    if (this.wear >= 1) { this.wear = 1; this.beginDeath('natural'); return; }
    const w = this.wear;

    // —— 生长（幼体） ——
    if (this.growth < 1) {
      this.growth = Math.min(1, this.growth + dt * 0.045);
      this.group.scale.setScalar(this.genes.size * this.growth);
    }

    this.reproCd -= dt;
    this.excitement = Math.max(0, this.excitement - dt * 0.35);
    this.clickCd -= dt;

    // —— 感知 ——
    const pos = this.group.position;
    const distPlayer = playerPos ? pos.distanceTo(playerPos) : 99;
    if (distPlayer < 4.2 && !this.noticed) {
      this.noticed = true;
      this.excitement = Math.max(this.excitement, 0.55);
      if (this.clickCd <= 0) { audio.clank(0.3); this.clickCd = 6; }
      if (Math.random() < 0.5) this.hall.say(`它注意到了你。${this.sp.name}「${this.name}」的光圈缩成了一条缝。`);
    } else if (distPlayer > 7) this.noticed = false;

    let mote = null, prey = null;
    if (this.state !== 'flinch') {
      mote = this.hall.nearestMote(pos, this.sp.diet === 'hunt' ? 15 : 9);
      if (this.sp.diet === 'hunt') {
        prey = this.hall.nearestJuvenile(pos, 11, this);
      }
    }

    // —— 状态机 ——
    this.stateT -= dt;
    switch (this.state) {
      case 'idle':
        if (this.stateT <= 0) {
          if (this.canReproduce()) { this.reproduce(); this.state = 'idle'; this.stateT = rand(3, 7); break; }
          this.pickWanderTarget();
          this.state = 'wander';
        }
        break;
      case 'wander': {
        // 掠食者看见幼体/老弱就难以忍住——猎物优先于能量尘
        if (this.sp.diet === 'hunt' && prey && this.energy < 72) { this.state = 'hunt'; break; }
        if (this.energy < 62 && mote) { this.state = 'graze'; break; }
        if (this.sp.diet === 'hunt' && this.energy < 58 && mote) { this.state = 'hunt'; break; }
        if (pos.distanceTo(this.target) < 1.2 || this.stateT <= 0) {
          this.state = 'idle'; this.stateT = rand(2, 6);
        }
        break;
      }
      case 'graze': {
        if (!mote) { this.state = 'wander'; break; }
        this.target.copy(mote.mesh.position);
        if (pos.distanceTo(this.target) < 0.9) {
          this.hall.consumeMote(mote);
          this.energy = Math.min(100, this.energy + 26);
          this.hall.burst(this.target.x, this.target.y, this.target.z, 8, 0xffe2a0, 1.6);
          this.state = 'idle'; this.stateT = rand(1.5, 4);
        }
        break;
      }
      case 'hunt': {
        let tgt = null, isPrey = false;
        const preyCloser = prey && mote && pos.distanceTo(prey.group.position) < pos.distanceTo(mote.mesh.position);
        if (prey && (!mote || preyCloser || this.energy < 40)) { tgt = prey.group.position; isPrey = true; }
        else if (mote) tgt = mote.mesh.position;
        if (!tgt) { this.state = 'wander'; break; }
        this.target.copy(tgt);
        if (pos.distanceTo(this.target) < (isPrey ? 1.5 : 0.9)) {
          if (isPrey) {
            const victim = prey;
            victim.kill('devoured');
            this.energy = Math.min(100, this.energy + 48);
            audio.thud();
            this.hall.burst(this.target.x, 1.1, this.target.z, 18, 0xff6a4a, 3.4);
            this.hall.say('齿轮螳张开了颚。一只幼体成了能量尘的零食——博物馆记录了一次捕食。');
            this.hall.ui.event('predation', {
              hall: this.hall.def.id, predator: this.catalog, victim: victim.catalog,
              victimGeneration: victim.generation + 1,
            });
          } else {
            this.hall.consumeMote(mote);
            this.energy = Math.min(100, this.energy + 26);
          }
          this.excitement = 1;
          this.state = 'idle'; this.stateT = rand(2, 5);
        }
        break;
      }
      case 'flinch':
        if (this.stateT <= 0) { this.pickWanderTarget(); this.state = 'wander'; }
        break;
    }

    // —— 移动 ——
    const speedBase = this.genes.speed * (1 - 0.62 * w) * (this.growth < 1 ? 0.7 : 1) *
      (0.5 + 0.5 * Math.min(1, this.energy / 40));
    let moving = false;
    if (this.state === 'wander' || this.state === 'graze' || this.state === 'hunt') {
      const dir = new THREE.Vector3().subVectors(this.target, pos);
      dir.y = 0;
      const d = dir.length();
      if (d > 0.3) {
        dir.normalize();
        const sp = speedBase * (this.state === 'hunt' ? 1.85 : this.state === 'graze' ? 1.25 : 1) * (1 + this.excitement * 0.3);
        this.vel.lerp(dir.multiplyScalar(sp), 1 - Math.pow(0.001, dt));
        moving = true;
        const wantYaw = Math.atan2(dir.x, dir.z);
        let dy = wantYaw - this.facing;
        while (dy > Math.PI) dy -= TAU;
        while (dy < -Math.PI) dy += TAU;
        this.facing += dy * Math.min(1, dt * 6);
      }
    } else if (this.state === 'flinch') {
      this.vel.multiplyScalar(1 - Math.min(1, dt * 5));
    } else {
      this.vel.multiplyScalar(1 - Math.min(1, dt * 8));
    }
    pos.addScaledVector(this.vel, dt);
    const B = this.hall.half - 2.6;
    pos.x = clamp(pos.x, -B, B);
    pos.z = clamp(pos.z, -B, B);
    this.group.rotation.y = this.facing;

    // —— 呼吸 ——
    const breathRate = this.genes.breath * (1 + this.excitement * 0.9) * (1 - 0.35 * w);
    const prevPhase = this.breathPhase;
    this.breathPhase += dt * breathRate * TAU * 0.5;
    const s = Math.sin(this.breathPhase);
    const amp = 0.14 * (1 + this.excitement * 0.5) * (this.sp.archetype === 'lung' ? 1.5 : 1);
    if (this.parts.torso) {
      this.parts.torso.scale.set(1 + s * amp, 1 - s * amp * 0.55, 1 + s * amp * 0.8);
    }
    if (Math.floor(prevPhase / Math.PI) !== Math.floor(this.breathPhase / Math.PI) && t - this.lastSteam > 1.2) {
      this.lastSteam = t;
      for (const v of this.parts.vents) {
        const wp = v.clone();
        this.group.localToWorld(wp);
        this.hall.fx.steam(wp.x, wp.y, wp.z, 3, [0.7, 0.66, 0.6]);
      }
      if (distPlayer < 14 && Math.random() < 0.5) audio.hiss(0.5);
    }

    // —— 步态 / 齿轮 / 颚 ——
    const gait = moving ? Math.min(1, this.vel.length() / 1.5) : 0;
    const legSpeed = (2 + gait * 8) * (1 - 0.5 * w);
    for (const leg of this.parts.legs) {
      const sw = Math.sin(this.breathPhase * legSpeed * 0.25 + leg.phase) * 0.55 * gait;
      leg.pivot.rotation.x = (leg.zAxis ? 0 : sw) + w * 0.45;
      if (leg.zAxis) leg.pivot.rotation.z = leg.base + sw * 0.3;
      leg.knee.rotation.x = Math.max(0, -sw) * 0.7 + w * 0.5;
    }
    const gearMul = (1 - 0.72 * w) * (1 + this.excitement);
    for (const gear of this.parts.gears) gear.mesh.rotation[gear.axis] += gear.speed * gearMul * dt;
    if (this.parts.jaws.length) {
      const open = this.state === 'hunt' ? 0.5 + 0.3 * Math.sin(t * 9) : this.excitement * 0.4;
      this.parts.jaws[0].rotation.x = -open * 0.5;
      this.parts.jaws[1].rotation.x = open * 0.5;
    }

    // —— 头部朝向（猎物 / 玩家） ——
    if (this.parts.head) {
      let look = null;
      if (distPlayer < 5) look = playerPos;
      else if (mote) look = mote.mesh.position;
      if (look) {
        const dx = look.x - pos.x, dz = look.z - pos.z;
        let ry = Math.atan2(dx, dz) - this.facing;
        while (ry > Math.PI) ry -= TAU;
        while (ry < -Math.PI) ry += TAU;
        ry = clamp(ry, -0.7, 0.7);
        this.parts.head.rotation.y += (ry - this.parts.head.rotation.y) * Math.min(1, dt * 5);
      } else {
        this.parts.head.rotation.y *= 1 - Math.min(1, dt * 2);
      }
    }

    // —— 衰老外观 ——
    this.parts.plateMat.color.copy(this.baseColor).lerp(RUST, w * 0.85);
    this.parts.plateMat.roughness = 0.35 + 0.5 * w;
    this.parts.plateMat.metalness = 0.85 - 0.55 * w;
    this.parts.coreMat.emissiveIntensity =
      (1.7 + 0.5 * Math.sin(t * 2.4 + this.uid)) * (1 - 0.72 * w) * (1 + this.excitement * 0.5);
    this.posture.rotation.x = 0.1 * w + (this.state === 'flinch' ? Math.sin(t * 40) * 0.06 : 0);
    if (this.sp.archetype === 'bell') {
      this.group.position.y = 0.12 + Math.sin(t * 1.8 + this.uid) * 0.09;
    }
  }

  pickWanderTarget() {
    const B = this.hall.half - 4;
    this.target.set(rand(-B, B), 0, rand(-B, B));
    this.stateT = rand(6, 14);
  }

  crumbleAway() {
    this.crumble = 0.001;
  }

  updateCrumble(dt) {
    if (this.crumble <= 0 || this.crumble >= 1) return false;
    this.crumble += dt * 0.4;
    const k = this.crumble;
    this.group.scale.multiplyScalar(1 - dt * 0.5);
    this.group.position.y -= dt * 0.25;
    this.posture.rotation.z += dt * 0.8;
    if (k >= 1) {
      this.hall.group.remove(this.group);
      this.parts.plateMat.dispose(); this.parts.darkMat.dispose(); this.parts.coreMat.dispose();
      return true;
    }
    return false;
  }
}