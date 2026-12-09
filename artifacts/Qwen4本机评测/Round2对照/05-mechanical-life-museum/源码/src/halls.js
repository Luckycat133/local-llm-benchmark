// 四座展厅 + 门 + 能量尘 + 不可能空间折叠转场。
import * as THREE from 'three';
import { livingMaterial, portalMaterial, voidSky, labelTexture, glowTexture } from './shaders.js';

let _glowTex = null;
const glowTex = () => (_glowTex ||= glowTexture());
import { Creature, SPECIES, defaultGenes } from './creature.js';
import * as audio from './audio.js';

const ROOM = 44, HALF = ROOM / 2, WALL_H = 11, GATE_W = 4.6, GATE_H = 4.4;
const rand = (a, b) => a + Math.random() * (b - a);

export const HALL_DEFS = {
  A: {
    id: 'A', name: '呼吸回廊厅', sub: 'HALL OF BREATH', species: 'lung', motes: 14, init: 6,
    fog: 0x171009, fogDensity: 0.026, skyTop: 0x2a1c10, skyBottom: 0x0a0705, skyBand: 0xc98f3d,
    light: 0xffb066, accent: 0xffc46b, secondary: 0xd96a3a, drone: 55,
    wall: 0x4a3a28, floor: 0x2e2216,
    gates: [{ side: 'N', to: 'B' }, { side: 'S', to: 'D' }],
  },
  B: {
    id: 'B', name: '捕食深渊', sub: 'PREDATION ABYSS', species: 'mantis', motes: 18, init: 4,
    fog: 0x081012, fogDensity: 0.03, skyTop: 0x0c1a1c, skyBottom: 0x04080a, skyBand: 0x2a8f8a,
    light: 0x66d9c8, accent: 0x59e0c0, secondary: 0xd94f4f, drone: 43,
    wall: 0x24363a, floor: 0x182428,
    gates: [{ side: 'N', to: 'C' }, { side: 'S', to: 'A' }],
  },
  C: {
    id: 'C', name: '繁殖温床', sub: 'THE NURSERY', species: 'bell', motes: 20, init: 7,
    fog: 0x0c1408, fogDensity: 0.024, skyTop: 0x14240e, skyBottom: 0x060a04, skyBand: 0x7ab84a,
    light: 0x9adf6a, accent: 0xbfffd9, secondary: 0xe07ab8, drone: 61,
    wall: 0x2e3c24, floor: 0x202c16,
    gates: [
      { side: 'N', to: 'D' }, { side: 'S', to: 'B' },
      { side: 'E', to: 'C', echo: true }, { side: 'W', to: 'C', echo: true },
    ],
  },
  D: {
    id: 'D', name: '衰老圣所', sub: 'SANCTUARY OF RUST', species: 'tortoise', motes: 6, init: 4,
    fog: 0x141009, fogDensity: 0.032, skyTop: 0x241c10, skyBottom: 0x0a0806, skyBand: 0xb09a6a,
    light: 0xffe0b0, accent: 0xd8c090, secondary: 0x8a6f4d, drone: 49,
    wall: 0x423524, floor: 0x2a2216,
    gates: [{ side: 'N', to: 'A' }, { side: 'S', to: 'C' }],
  },
};

const SIDE = {
  N: { pos: new THREE.Vector3(0, 0, -HALF), inward: new THREE.Vector3(0, 0, 1), rotY: 0 },
  S: { pos: new THREE.Vector3(0, 0, HALF), inward: new THREE.Vector3(0, 0, -1), rotY: Math.PI },
  E: { pos: new THREE.Vector3(HALF, 0, 0), inward: new THREE.Vector3(-1, 0, 0), rotY: -Math.PI / 2 },
  W: { pos: new THREE.Vector3(-HALF, 0, 0), inward: new THREE.Vector3(1, 0, 0), rotY: Math.PI / 2 },
};

// 带齿与辐条的齿轮环——自转时肉眼可见。
function gearRing(radius, tube, mat, toothMat, teeth = 12) {
  const g = new THREE.Group();
  g.add(new THREE.Mesh(new THREE.TorusGeometry(radius, tube, 8, 36), mat));
  const tg = new THREE.BoxGeometry(radius * 0.22, tube * 2.6, tube * 2.6);
  for (let i = 0; i < teeth; i++) {
    const a = (i / teeth) * Math.PI * 2;
    const m = new THREE.Mesh(tg, toothMat || mat);
    m.position.set(Math.cos(a) * radius, Math.sin(a) * radius, 0);
    m.rotation.z = a;
    g.add(m);
  }
  for (let i = 0; i < 3; i++) {
    const s = new THREE.Mesh(new THREE.BoxGeometry(radius * 2, tube * 0.9, tube * 0.9), mat);
    s.rotation.z = (i / 3) * Math.PI;
    g.add(s);
  }
  return g;
}

class Motes {
  constructor(hall, count) {
    this.hall = hall;
    this.items = [];
    const geo = new THREE.IcosahedronGeometry(0.1, 0);
    const mat = new THREE.MeshStandardMaterial({
      color: 0x110c06, emissive: new THREE.Color(hall.def.accent), emissiveIntensity: 3.2,
    });
    const spr = new THREE.SpriteMaterial({
      map: glowTex(), color: hall.def.accent, transparent: true, opacity: 0.55,
      blending: THREE.AdditiveBlending, depthWrite: false,
    });
    this.group = new THREE.Group();
    hall.group.add(this.group);
    const B = HALF - 5;
    for (let i = 0; i < count; i++) {
      const mesh = new THREE.Mesh(geo, mat);
      const sprite = new THREE.Sprite(spr);
      sprite.scale.setScalar(0.7);
      mesh.add(sprite);
      this.group.add(mesh);
      this.items.push({
        mesh, alive: true, respawnT: 0,
        home: new THREE.Vector3(rand(-B, B), 0, rand(-B, B)),
        phase: rand(0, Math.PI * 2),
      });
    }
  }
  update(dt, t) {
    const B = HALF - 4;
    for (const m of this.items) {
      if (!m.alive) {
        m.respawnT -= dt;
        if (m.respawnT <= 0) {
          m.alive = true; m.mesh.visible = true;
          m.home.set(rand(-B, B), 0, rand(-B, B));
        }
        continue;
      }
      const p = m.mesh.position;
      p.x = m.home.x + Math.sin(t * 0.31 + m.phase) * 2.4;
      p.z = m.home.z + Math.cos(t * 0.24 + m.phase * 1.7) * 2.4;
      p.y = 1.25 + Math.sin(t * 1.3 + m.phase) * 0.55;
      m.mesh.rotation.y += dt * 1.4;
      m.mesh.rotation.x += dt * 0.9;
    }
  }
  nearest(pos, range) {
    let best = null, bd = range * range;
    for (const m of this.items) {
      if (!m.alive) continue;
      const d = m.mesh.position.distanceToSquared(pos);
      if (d < bd) { bd = d; best = m; }
    }
    return best;
  }
  consume(m) {
    m.alive = false; m.mesh.visible = false; m.respawnT = rand(6, 14);
  }
  count() { return this.items.reduce((n, m) => n + (m.alive ? 1 : 0), 0); }
}

export class Hall {
  constructor(def, museum) {
    this.def = def;
    this.museum = museum;
    this.ui = museum.ui;
    this.fx = museum.fx;
    this.silent = false;
    this.half = HALF;
    this.group = new THREE.Group();
    this.creatures = [];
    this.gates = [];
    this.spinners = [];
    this.steamVents = [];
    this.pods = [];
    this.immigrantT = 0;
    this.foldPulse = 0;
    this.foldCd = rand(12, 24);
    this.steamCd = rand(1, 3);
    this.dustCd = 0;
    this.unfoldT = 1;
    this.buildRoom();
    this.buildGates();
    this.buildLights();
    this.buildDecor();
    this.motes = new Motes(this, def.motes);
    this.spawnInitial();
  }

  say(msg) { if (!this.silent) this.ui.toast(msg); }
  burst(x, y, z, n, color, speed) { if (!this.silent) this.fx.burst(x, y, z, n, color, speed); }

  buildRoom() {
    const d = this.def;
    const wallMat = livingMaterial(d.wall, { ripple: 0.085, freq: 0.3, metalness: 0.35, roughness: 0.7 });
    const floorMat = livingMaterial(d.floor, { ripple: 0.055, freq: 0.42, metalness: 0.3, roughness: 0.72 });
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(ROOM, ROOM, 24, 24), floorMat);
    floor.rotation.x = -Math.PI / 2;
    this.group.add(floor);
    const ceilMat = new THREE.MeshStandardMaterial({ color: d.floor, metalness: 0.4, roughness: 0.8, side: THREE.DoubleSide });
    const ceil = new THREE.Mesh(new THREE.PlaneGeometry(ROOM, ROOM, 8, 8), ceilMat);
    ceil.rotation.x = Math.PI / 2;
    ceil.position.y = WALL_H;
    this.group.add(ceil);

    const gatesBySide = {};
    for (const g of d.gates) (gatesBySide[g.side] ||= []).push(g);

    const panel = (len, h, x, y, z, ry, mat) => {
      const m = new THREE.Mesh(new THREE.BoxGeometry(len, h, 0.6), mat || wallMat);
      m.position.set(x, y, z);
      m.rotation.y = ry;
      this.group.add(m);
      return m;
    };
    for (const side of ['N', 'S', 'E', 'W']) {
      const S = SIDE[side];
      const horizontal = side === 'N' || side === 'S';
      const rz = horizontal ? 0 : Math.PI / 2;
      const gs = gatesBySide[side] || [];
      if (gs.length === 0) {
        panel(ROOM, WALL_H, S.pos.x, WALL_H / 2, S.pos.z, rz);
      } else {
        const panelW = (ROOM - GATE_W) / 2;
        const off = GATE_W / 2 + panelW / 2;
        const cx = horizontal ? off : 0, cz = horizontal ? 0 : off;
        for (const s of [-1, 1]) {
          panel(panelW, WALL_H, horizontal ? s * cx : S.pos.x, WALL_H / 2, horizontal ? S.pos.z : s * cz, rz);
        }
        panel(GATE_W, WALL_H - GATE_H, S.pos.x, GATE_H + (WALL_H - GATE_H) / 2, S.pos.z, rz);
      }
    }

    // 地面徽记 + 通向各门的辉光脉线
    const emblem = new THREE.Mesh(
      new THREE.TorusGeometry(3.2, 0.07, 8, 48),
      new THREE.MeshStandardMaterial({ color: 0x0a0806, emissive: new THREE.Color(d.accent), emissiveIntensity: 0.9 })
    );
    emblem.rotation.x = -Math.PI / 2;
    emblem.position.y = 0.03;
    this.group.add(emblem);
    this.spinners.push({ obj: emblem, axis: 'z', speed: 0.05 });
    const veinMat = new THREE.MeshStandardMaterial({ color: 0x0a0806, emissive: new THREE.Color(d.accent), emissiveIntensity: 0.55 });
    for (const g of d.gates) {
      const S = SIDE[g.side];
      const len = HALF - 1;
      const vein = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.02, len), veinMat);
      vein.position.set(S.pos.x / 2, 0.035, S.pos.z / 2);
      vein.rotation.y = Math.atan2(S.pos.x, S.pos.z);
      this.group.add(vein);
    }
  }

  buildGates() {
    const d = this.def;
    for (const gd of d.gates) {
      const S = SIDE[gd.side];
      const g = new THREE.Group();
      g.position.copy(S.pos);
      g.rotation.y = { N: 0, S: Math.PI, E: -Math.PI / 2, W: Math.PI / 2 }[gd.side];
      // 环与门面（局部坐标：门面向 +z，即朝向 inward 方向需再转）
      const ring = new THREE.Mesh(
        new THREE.TorusGeometry(GATE_W / 2 * 0.92, 0.17, 10, 36),
        new THREE.MeshStandardMaterial({ color: 0x1a140e, emissive: new THREE.Color(d.accent), emissiveIntensity: 0.7, metalness: 0.8, roughness: 0.35 })
      );
      ring.position.set(0, GATE_H / 2, 0);
      g.add(ring);
      // 门洞背板：门缝后不是虚空，而是一段更深的黑暗
      const backing = new THREE.Mesh(
        new THREE.PlaneGeometry(GATE_W + 0.4, GATE_H + 0.3),
        new THREE.MeshBasicMaterial({ color: 0x030201 })
      );
      backing.position.set(0, GATE_H / 2, -0.5);
      g.add(backing);
      const pm = portalMaterial(d.accent, d.secondary);
      const portal = new THREE.Mesh(new THREE.CircleGeometry(GATE_W / 2 * 0.97, 36), pm);
      portal.position.set(0, GATE_H / 2, 0.02);
      g.add(portal);
      for (const s of [-1, 1]) {
        const jamb = new THREE.Mesh(
          new THREE.SphereGeometry(0.14, 10, 8),
          new THREE.MeshStandardMaterial({ color: 0x0a0806, emissive: new THREE.Color(d.secondary), emissiveIntensity: 2.4 })
        );
        jamb.position.set(s * (GATE_W / 2 + 0.25), GATE_H / 2, 0);
        g.add(jamb);
      }
      const dest = gd.echo ? { name: '回声之门', sub: 'ECHO · 通往你自己的另一侧' } : HALL_DEFS[gd.to];
      const label = new THREE.Mesh(
        new THREE.PlaneGeometry(4.2, 1.05),
        new THREE.MeshBasicMaterial({ map: labelTexture(dest.name, dest.sub), transparent: true, depthWrite: false })
      );
      label.position.set(0, GATE_H + 1.15, 0.35);
      g.add(label);
      this.group.add(g);
      this.gates.push({
        pos: S.pos.clone(), inward: S.inward.clone(), to: gd.to, echo: !!gd.echo,
        side: gd.side, portalMat: pm, ring, group: g, destName: dest.name,
      });
      this.spinners.push({ obj: ring, axis: 'z', speed: 0.25 });
    }
  }

  buildLights() {
    const d = this.def;
    this.group.add(new THREE.AmbientLight(0x2a2018, 1.0));
    this.group.add(new THREE.HemisphereLight(d.skyTop, d.floor, 0.95));
    const c = new THREE.PointLight(d.light, 170, 60, 1.6);
    c.position.set(0, 7.5, 0);
    this.group.add(c);
    for (const s of [-1, 1]) {
      const a = new THREE.PointLight(d.secondary, 50, 30, 1.8);
      a.position.set(s * 13, 2.6, s * -13);
      this.group.add(a);
    }
  }

  buildDecor() {
    const d = this.def;
    const dark = new THREE.MeshStandardMaterial({ color: d.wall, metalness: 0.7, roughness: 0.5 });
    const glow = new THREE.MeshStandardMaterial({ color: 0x0a0806, emissive: new THREE.Color(d.accent), emissiveIntensity: 1.4 });

    // 天花齿轮环（所有厅共有）
    const ring = gearRing(6.5, 0.22, dark, dark, 16);
    ring.rotation.x = Math.PI / 2;
    ring.position.y = WALL_H - 1.2;
    this.group.add(ring);
    this.spinners.push({ obj: ring, axis: 'z', speed: 0.08 });

    if (d.id === 'A') {
      for (let i = 0; i < 6; i++) {
        const a = (i / 6) * Math.PI * 2 + 0.4;
        const x = Math.cos(a) * (HALF - 2.5), z = Math.sin(a) * (HALF - 2.5);
        const pipe = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.28, WALL_H, 10), dark);
        pipe.position.set(x, WALL_H / 2, z);
        this.group.add(pipe);
        const valve = gearRing(0.5, 0.09, dark, glow, 8);
        valve.position.set(x * 0.96, 2.2, z * 0.96);
        valve.rotation.y = -a;
        this.group.add(valve);
        this.spinners.push({ obj: valve, axis: 'z', speed: 0.4 });
        this.steamVents.push(new THREE.Vector3(x * 0.92, 3.4, z * 0.92));
      }
    } else if (d.id === 'B') {
      for (let i = 0; i < 11; i++) {
        const a = rand(0, Math.PI * 2), r = rand(7, HALF - 3);
        const h = rand(1.8, 5.2);
        const spike = new THREE.Mesh(new THREE.ConeGeometry(rand(0.4, 0.9), h, 6), dark);
        spike.position.set(Math.cos(a) * r, h / 2, Math.sin(a) * r);
        spike.rotation.z = rand(-0.15, 0.15);
        this.group.add(spike);
      }
      for (let i = 0; i < 5; i++) {
        const a = rand(0, Math.PI * 2), r = rand(6, HALF - 4);
        const h = rand(2, 4.5);
        const spike = new THREE.Mesh(new THREE.ConeGeometry(rand(0.3, 0.7), h, 6), dark);
        spike.position.set(Math.cos(a) * r, WALL_H - h / 2, Math.sin(a) * r);
        spike.rotation.x = Math.PI;
        this.group.add(spike);
      }
      for (const s of [-1, 1]) {
        const fr = gearRing(2.2, 0.12, glow, glow, 14);
        fr.position.set(s * 10, 4.5, s * -10);
        this.group.add(fr);
        this.spinners.push({ obj: fr, axis: 'z', speed: s * 0.6 });
      }
    } else if (d.id === 'C') {
      for (let i = 0; i < 8; i++) {
        const a = (i / 8) * Math.PI * 2 + 0.3;
        const r = rand(8, HALF - 5);
        const pod = new THREE.Group();
        pod.position.set(Math.cos(a) * r, WALL_H, Math.sin(a) * r);
        const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 2.6, 6), dark);
        stem.position.y = -1.3;
        pod.add(stem);
        const sac = new THREE.Mesh(new THREE.SphereGeometry(0.55, 12, 10), new THREE.MeshStandardMaterial({
          color: d.wall, emissive: new THREE.Color(d.secondary), emissiveIntensity: 0.5, metalness: 0.3, roughness: 0.4,
        }));
        sac.position.y = -2.9;
        sac.scale.y = 1.25;
        pod.add(sac);
        this.group.add(pod);
        this.pods.push({ obj: pod, phase: rand(0, Math.PI * 2) });
      }
      // 不可能建筑：双向螺旋阶梯
      const col = new THREE.Mesh(new THREE.CylinderGeometry(0.7, 0.9, WALL_H, 10), dark);
      col.position.y = WALL_H / 2;
      this.group.add(col);
      for (const dir of [1, -1]) {
        const stair = new THREE.Group();
        stair.position.y = dir > 0 ? 0.4 : WALL_H - 0.4;
        for (let i = 0; i < 22; i++) {
          const step = new THREE.Mesh(new THREE.BoxGeometry(1.5, 0.14, 0.62), dark);
          const ang = i * 0.52 * dir;
          step.position.set(Math.cos(ang) * 2.1, dir * i * 0.42, Math.sin(ang) * 2.1);
          step.rotation.y = -ang;
          stair.add(step);
        }
        this.group.add(stair);
        this.spinners.push({ obj: stair, axis: 'y', speed: dir * 0.12 });
      }
    } else {
      for (let i = 0; i < 8; i++) {
        const a = (i / 8) * Math.PI * 2 + Math.PI / 8;
        const x = Math.cos(a) * 15, z = Math.sin(a) * 15;
        const colu = new THREE.Mesh(new THREE.CylinderGeometry(0.55, 0.65, WALL_H, 12), dark);
        colu.position.set(x, WALL_H / 2, z);
        this.group.add(colu);
        const cap = new THREE.Mesh(new THREE.BoxGeometry(1.7, 0.5, 1.7), dark);
        cap.position.set(x, WALL_H - 0.6, z);
        this.group.add(cap);
        const flame = new THREE.Mesh(new THREE.SphereGeometry(0.16, 10, 8), glow);
        flame.position.set(x * 0.88, 3.4, z * 0.88);
        this.group.add(flame);
      }
    }
  }

  spawnInitial() {
    const d = this.def;
    const B = HALF - 6;
    for (let i = 0; i < d.init; i++) {
      const c = new Creature(this, d.species, defaultGenes(SPECIES[d.species]),
        new THREE.Vector3(rand(-B, B), 0, rand(-B, B)),
        { wear: rand(0, 0.18), energy: rand(50, 85) });
      c.pickWanderTarget();
      this.creatures.push(c);
    }
    if (d.id === 'B') {
      // 深渊的食谱：开馆即放养两具第 2 代幼体，捕食链从第一秒就在工作。
      for (let i = 0; i < 2; i++) {
        const c = new Creature(this, d.species, defaultGenes(SPECIES[d.species]),
          new THREE.Vector3(rand(-7, 7), 0, rand(-7, 7)),
          { wear: 0, energy: rand(60, 80), generation: 1, growth: 0.4 });
        c.pickWanderTarget();
        this.creatures.push(c);
      }
    }
    if (d.id === 'D') {
      for (let i = 0; i < 2; i++) {
        const c = new Creature(this, d.species, defaultGenes(SPECIES[d.species]),
          new THREE.Vector3(rand(-8, 8), 0, rand(-8, 8)), { wear: 1, energy: 0, generation: 3 + i });
        c.wear = 1; c.dead = true; c.statue = true;
        c.parts.coreMat.emissiveIntensity = 0.12;
        c.posture.rotation.z = 0.4; c.posture.rotation.x = 0.18;
        c.group.position.y = -0.4;
        this.creatures.push(c);
      }
    }
  }

  aliveCount() {
    return this.creatures.reduce((n, c) => n + (!c.statue && !c.dying && c.crumble <= 0 ? 1 : 0), 0);
  }

  nearestMote(pos, range) { return this.motes.nearest(pos, range); }
  consumeMote(m) { this.motes.consume(m); }

  nearestJuvenile(pos, range, self) {
    let best = null, bd = range * range;
    for (const c of this.creatures) {
      if (c === self || c.statue || c.dying || c.crumble > 0) continue;
      if (c.generation === 0 && c.growth >= 0.95 && c.wear < 0.7) continue;
      const d = c.group.position.distanceToSquared(pos);
      if (d < bd) { bd = d; best = c; }
    }
    return best;
  }

  onDeath(c) {
    const msg = c.deathCause === 'devoured'
      ? `一只${c.sp.name}停止了呼吸。捕食记录在展签上多了一行小字。`
      : c.deathCause === 'erosion'
        ? `「${c.name}」在时光侵蚀中停住了。齿轮最后一次空转，然后静止。`
        : `一只${c.sp.name}「${c.name}」安静地老死了。博物馆把它收进馆藏。`;
    this.say(msg);
    const statues = this.creatures.filter(x => x.statue);
    if (statues.length > 7) {
      statues[0].crumbleAway();
      this.say('一件老旧标本被移出馆藏。碎屑被扫进了展厅的褶皱里。');
    }
  }

  decor(dt, t, playerPos) {
    for (const s of this.spinners) {
      if (s.speed) s.obj.rotation[s.axis] += s.speed * dt;
    }
    for (const p of this.pods) {
      p.obj.rotation.z = Math.sin(t * 0.7 + p.phase) * 0.12;
      p.obj.rotation.x = Math.cos(t * 0.55 + p.phase) * 0.1;
    }
    const d = this.def;
    if (d.id === 'A' && this.steamVents.length) {
      this.steamCd -= dt;
      if (this.steamCd <= 0) {
        this.steamCd = rand(1.4, 3.2);
        const v = this.steamVents[Math.floor(Math.random() * this.steamVents.length)];
        this.fx.steam(v.x, v.y, v.z, 5, [0.72, 0.62, 0.5]);
        if (playerPos && playerPos.distanceTo(v) < 16) audio.hiss(0.7);
      }
    }
    if (d.id === 'D') {
      this.dustCd -= dt;
      if (this.dustCd <= 0) {
        this.dustCd = 0.3;
        this.fx.rustDust(rand(-15, 15), WALL_H - 2, rand(-15, 15), 2);
      }
    }
  }

  update(dt, t, playerPos) {
    this.motes.update(dt, t);
    for (let i = this.creatures.length - 1; i >= 0; i--) {
      const c = this.creatures[i];
      if (c.crumble > 0) {
        if (c.updateCrumble(dt)) this.creatures.splice(i, 1);
        continue;
      }
      c.update(dt, t, playerPos);
    }
    if (this.aliveCount() < 3) {
      this.immigrantT += dt;
      if (this.immigrantT > 16) {
        this.immigrantT = 0;
        const B = HALF - 8;
        const c = new Creature(this, this.def.species, defaultGenes(SPECIES[this.def.species]),
          new THREE.Vector3(rand(-B, B), 0, rand(-B, B)), { wear: rand(0, 0.2), energy: rand(60, 85) });
        c.pickWanderTarget();
        this.creatures.push(c);
        this.say(`新标本入馆：一只${SPECIES[this.def.species].name}。它对这里还很陌生，齿轮带着一路旅途的杂音。`);
      }
    } else this.immigrantT = 0;

    this.decor(dt, t, playerPos);

    // 展厅自身的折叠脉冲：博物馆偶尔深呼吸
    this.foldCd -= dt;
    if (this.foldCd <= 0) {
      this.foldCd = rand(20, 34);
      this.foldPulse = 1;
      audio.foldRumble();
      this.say('博物馆折叠了一下。天花板低了一寸，墙壁互相靠近又分开——空间记起了自己的折痕。');
      this.ui.event('fold', { hall: this.def.id });
    }
    let sy = 1;
    if (this.foldPulse > 0) {
      this.foldPulse = Math.max(0, this.foldPulse - dt * 0.7);
      const env = Math.sin((1 - this.foldPulse) * Math.PI);
      sy = 1 - 0.035 * env;
    }
    if (this.unfoldT < 1) {
      this.unfoldT = Math.min(1, this.unfoldT + dt * 1.6);
      const e = 1 - Math.pow(1 - this.unfoldT, 3);
      sy *= 0.6 + 0.4 * e;
      this.group.rotation.y = (1 - e) * 0.1;
      if (this.unfoldT >= 1) this.group.rotation.y = 0;
    }
    this.group.scale.y = sy;

    // 门环能量：玩家靠近时漩涡增亮
    for (const g of this.gates) {
      const dx = playerPos.x - g.pos.x, dz = playerPos.z - g.pos.z;
      const near = dx * dx + dz * dz < 36;
      const u = g.portalMat.uniforms.uPower;
      u.value += ((near ? 1.8 : 1) - u.value) * Math.min(1, dt * 4);
    }
  }

  passiveTick(dt) {
    for (const c of this.creatures) {
      if (c.statue || c.dying || c.crumble > 0) continue;
      c.wear += (dt / c.genes.lifespan) * 0.5;
      if (c.wear >= 1) {
        c.wear = 1; c.dead = true; c.statue = true; c.deathCause = 'natural';
        c.parts.coreMat.emissiveIntensity = 0.12;
        c.posture.rotation.z = 0.35;
        this.ui.event('death', {
          hall: this.def.id, catalog: c.catalog, cause: 'natural',
          generation: c.generation + 1, passive: true,
        });
        continue;
      }
      if (c.growth < 1) {
        c.growth = Math.min(1, c.growth + dt * 0.045);
        c.group.scale.setScalar(c.genes.size * c.growth);
      }
      c.reproCd -= dt;
      // 离厅的展厅仍在暗中繁殖：用人工门槛（能量 40），否则能量只减不增，被动生态会停摆。
      if (c.canReproduce(true) && Math.random() < 0.3) c.reproduce(true, true);
    }
    if (this.aliveCount() < 3) {
      this.immigrantT += dt;
      if (this.immigrantT > 40) {
        this.immigrantT = 0;
        const B = HALF - 8;
        const c = new Creature(this, this.def.species, defaultGenes(SPECIES[this.def.species]),
          new THREE.Vector3(rand(-B, B), 0, rand(-B, B)), { wear: rand(0, 0.2), energy: rand(60, 85), growth: 1 });
        this.creatures.push(c);
      }
    }
    const statues = this.creatures.filter(x => x.statue);
    if (statues.length > 7) statues[0].crumbleAway();
  }
}

export class Museum {
  constructor(scene, fx, ui, controls) {
    this.scene = scene; this.fx = fx; this.ui = ui; this.controls = controls;
    this.sky = voidSky();
    scene.add(this.sky);
    this.halls = {};
    for (const key of ['A', 'B', 'C', 'D']) this.halls[key] = new Hall(HALL_DEFS[key], this);
    this.current = this.halls.A;
    scene.add(this.current.group);
    this.applyAtmos(this.current);
    this.trans = null;
    this.passiveAcc = 0;
  }

  applyAtmos(hall) {
    const d = hall.def;
    this.scene.fog = new THREE.FogExp2(d.fog, d.fogDensity);
    const su = this.sky.material.uniforms;
    su.uTop.value.set(d.skyTop);
    su.uBottom.value.set(d.skyBottom);
    su.uBand.value.set(d.skyBand);
    audio.setHallTone(d.drone);
    this.ui.setHall(d);
  }

  // 直接换厅（转场中点 / ?peek / 调试钩子共用）。echo 时 to === current 也允许重播展开动画。
  setHall(id) {
    const h = this.halls[id];
    if (!h) return this.current;
    this.scene.remove(this.current.group);
    this.current = h;
    this.scene.add(h.group);
    h.unfoldT = 0;
    this.applyAtmos(h);
    return h;
  }

  hitboxes() {
    const out = [];
    for (const c of this.current.creatures) if (c.crumble <= 0) out.push(c.hit);
    return out;
  }

  checkGate(p) {
    for (const g of this.current.gates) {
      const dx = p.x - g.pos.x, dz = p.z - g.pos.z;
      if (dx * dx + dz * dz < 1.7 * 1.7) return g;
    }
    return null;
  }

  startTransition(gate, camera) {
    const to = this.halls[gate.to];
    let entryGate;
    if (gate.echo) entryGate = to.gates.find(g => g.echo && g !== gate);
    else entryGate = to.gates.find(g => !g.echo && g.to === this.current.def.id);
    const tr = {
      t: 0, dur: 1.9, gate, to, swapped: false,
      p0: camera.position.clone(),
      front: gate.pos.clone().addScaledVector(gate.inward, -1.8).setY(1.7),
      through: gate.pos.clone().addScaledVector(gate.inward, 0.9).setY(1.7),
      entryGate,
      entry: entryGate.pos.clone().addScaledVector(entryGate.inward, 3.6).setY(1.7),
    };
    tr.postFrom = entryGate.pos.clone().addScaledVector(entryGate.inward, 1.1).setY(1.7);
    this.trans = tr;
    this.controls.enabled = false;
    audio.portalSweep(1.9);
    this.ui.foldClose();
  }

  doSwap() {
    const tr = this.trans;
    const from = this.current.def.id;
    this.setHall(tr.to.def.id);
    this.fx.clear();
    tr.swapped = true;
    this.ui.foldOpen();
    this.ui.event('hall', { from, to: tr.to.def.id, echo: tr.gate.echo });
    if (tr.gate.echo) {
      this.ui.toast('你穿过了自己。回声之门的另一侧站着另一个你，你们礼貌地点了点头，各自继续参观。');
    } else {
      this.ui.toast(`你走进了${this.current.def.name}。身后的门合拢时，你听见空间折叠的声音。`);
    }
  }

  updateTrans(dt, camera) {
    const tr = this.trans;
    tr.t += dt;
    const k = Math.min(1, tr.t / tr.dur);
    camera.fov = 72 + Math.sin(k * Math.PI) * 16;
    camera.updateProjectionMatrix();
    const up = new THREE.Vector3(0, 1, 0);
    const look = new THREE.Vector3();
    const m = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    const roll = new THREE.Quaternion();
    const zAxis = new THREE.Vector3(0, 0, 1);

    if (!tr.swapped) {
      let u, pos;
      if (k < 0.42) {
        u = k / 0.42; u = u * u * (3 - 2 * u);
        pos = new THREE.Vector3().lerpVectors(tr.p0, tr.front, u);
      } else {
        u = (k - 0.42) / 0.08;
        pos = new THREE.Vector3().lerpVectors(tr.front, tr.through, Math.min(1, u));
      }
      camera.position.copy(pos);
      look.copy(tr.gate.pos).setY(1.9);
      m.lookAt(camera.position, look, up);
      q.setFromRotationMatrix(m);
      roll.setFromAxisAngle(zAxis, Math.sin(k * Math.PI * 3) * 0.05);
      q.multiply(roll);
      camera.quaternion.copy(q);
      if (k >= 0.5) this.doSwap();
    } else {
      const u = Math.min(1, (k - 0.5) / 0.4);
      const e = u * u * (3 - 2 * u);
      camera.position.lerpVectors(tr.postFrom, tr.entry, e);
      look.copy(camera.position).add(tr.entryGate.inward);
      m.lookAt(camera.position, look, up);
      q.setFromRotationMatrix(m);
      roll.setFromAxisAngle(zAxis, Math.sin(k * Math.PI * 2) * 0.05 * (1 - k));
      q.multiply(roll);
      camera.quaternion.copy(q);
      if (k >= 1) {
        this.trans = null;
        camera.fov = 72;
        camera.updateProjectionMatrix();
        this.controls.enabled = true;
      }
    }
  }

  update(dt, t, camera, playerPos) {
    if (this.trans) {
      this.updateTrans(dt, camera);
      this.current.decor(dt, t, playerPos);
      return;
    }
    this.current.update(dt, t, playerPos);
    this.passiveAcc += dt;
    if (this.passiveAcc >= 2) {
      for (const key of ['A', 'B', 'C', 'D']) {
        const h = this.halls[key];
        if (h === this.current) continue;
        h.silent = true;
        h.passiveTick(this.passiveAcc);
        h.silent = false;
      }
      this.passiveAcc = 0;
    }
  }
}