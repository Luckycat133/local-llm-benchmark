// 无头冒烟测试:stub 掉 DOM/Canvas,跑完整生命周期
const grad = { addColorStop() {} };
const ctxStub = () => new Proxy({}, {
  get(t, k) {
    if (k === 'createRadialGradient' || k === 'createLinearGradient') return () => grad;
    if (k === 'measureText') return () => ({ width: 0 });
    return typeof k === 'string' ? ((t[k] !== undefined) ? t[k] : () => {}) : undefined;
  },
  set(t, k, v) { t[k] = v; return true; },
});
const canvasStub = () => ({
  width: 0, height: 0, style: {},
  getContext: () => ctxStub(),
});
const elStub = extra => Object.assign({
  addEventListener() {}, textContent: '', value: '50',
  children: [], prepend(li) { this.children.unshift(li); },
  removeChild() { this.children.pop(); }, get lastChild() { return this.children[this.children.length-1]; }, dataset: {},
}, extra);

globalThis.window = { innerWidth: 1280, innerHeight: 800, devicePixelRatio: 1, addEventListener() {} };
globalThis.document = {
  createElement: tag => (tag === 'canvas' ? canvasStub() : elStub()),
  getElementById: () => elStub(),
  querySelectorAll: () => [],
};
globalThis.performance = { now: () => Date.now() };
globalThis.requestAnimationFrame = () => {};

const { Lab } = await import('../src/engine.js');
const logEl = elStub();
const stats = { pop: elStub(), adult: elStub(), egg: elStub(), gen: elStub(), learn: elStub() };
const lab = new Lab(canvasStub(), logEl, stats);

console.log('初始个体:', lab.orgs.length);
// 快进:让蛋孵化 → 幼体学习 → 成体 → 分裂
for (let i = 0; i < 4000; i++) {
  lab.update(1 / 60);
  if (i === 300) { // 加速孵化
    for (const o of lab.orgs) if (o.stage === 'egg') o.eggT = o.eggTime;
  }
  if (i === 1200) { // 加速学会游动
    for (const o of lab.orgs) if (o.stage === 'larva') o.learning = 0.999;
  }
  if (i === 1500) { // 触发分裂
    for (const o of lab.orgs) if (o.stage === 'adult') { o.energy = 0.93; o.age = 40; }
  }
  if (i === 2200) lab.pulse(640, 400);          // 手动声脉冲
  if (i === 2600) lab.hatch(200, 200);
  if (i === 3000) console.log('中期种群(默认参数):', lab.orgs.length, '成体:', lab.orgs.filter(o=>o.stage==='adult').length, '最低能量:', lab.orgs.length?Math.min(...lab.orgs.map(o=>o.energy)).toFixed(2):'-');          // 新孵化
  if (i === 3200) {                             // 逼死一个
    const a = lab.orgs.find(o => o.stage === 'adult'); if (a) a.energy = 0.001;
  }
  if (i === 3800) console.log('日志:', logEl.children.slice(0,6).map(l=>l.innerHTML).join(' | '));
  if (i === 3900) lab.clearAll();
}
console.log('4000 帧后个体数:', lab.orgs.length);
console.log('stats:', stats.pop.textContent, stats.adult.textContent, stats.egg.textContent, stats.gen.textContent, stats.learn.textContent);
console.log('日志条数:', logEl.children.length);
console.log(logEl.children.slice(0, 4).map(l => l.textContent).join(' | '));
// 边界:暂停 + 极端参数
lab.paused = true; lab.update(0.016);
lab.env = { light: 0, temp: 1, gravity: 1, sound: 1, time: 1 };
lab.paused = false;
for (let i = 0; i < 600; i++) lab.update(1 / 60);
lab.env = { light: 1, temp: 0, gravity: 0, sound: 0, time: 0 };
for (let i = 0; i < 600; i++) lab.update(1 / 60);
console.log('极端参数后存活:', lab.orgs.length, '— 冒烟测试通过 ✔');
