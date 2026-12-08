// HUD：展签、提示、折叠转场遮罩、帮助面板。
export class UI {
  constructor() {
    const $ = (id) => document.getElementById(id);
    this.el = {
      crosshair: $('crosshair'), hallName: $('hallName'), hallSub: $('hallSub'),
      hallStats: $('hallStats'), toast: $('toast'), plaque: $('plaque'),
      pName: $('pName'), pLatin: $('pLatin'), pInfo: $('pInfo'),
      pEnergy: $('pEnergy'), pAge: $('pAge'), help: $('help'), fold: $('fold'),
      intro: $('intro'), pause: $('pause'), enterBtn: $('enterBtn'), resumeBtn: $('resumeBtn'),
    };
    this._toastT = 0;
    this._stateMap = { wander: '游荡', idle: '停驻', graze: '觅食', hunt: '捕猎', flinch: '被你的触碰惊动' };

    // 八片扇形折板：转场时从中心折拢，遮住换厅的一瞬。
    this.panels = [];
    for (let i = 0; i < 8; i++) {
      const p = document.createElement('div');
      p.className = 'panel';
      const a0 = (i / 8) * Math.PI * 2 - Math.PI / 2 - 0.03;
      const a1 = ((i + 1) / 8) * Math.PI * 2 - Math.PI / 2 + 0.03;
      const R = 78;
      const pt = (a) => `${(50 + R * Math.cos(a)).toFixed(2)}% ${(50 + R * Math.sin(a)).toFixed(2)}%`;
      p.style.clipPath = `polygon(50% 50%, ${pt(a0)}, ${pt(a1)})`;
      this.el.fold.appendChild(p);
      this.panels.push(p);
    }
  }

  foldClose() {
    this.panels.forEach((p, i) => { p.style.transitionDelay = `${i * 30}ms`; });
    this.el.fold.classList.add('closing');
  }

  foldOpen() {
    this.panels.forEach((p, i) => { p.style.transitionDelay = `${(7 - i) * 30}ms`; });
    this.el.fold.classList.remove('closing');
  }

  toast(msg, ms = 4600) {
    this.el.toast.textContent = msg;
    this.el.toast.classList.add('show');
    clearTimeout(this._toastT);
    this._toastT = setTimeout(() => this.el.toast.classList.remove('show'), ms);
  }

  setHall(def) {
    this.el.hallName.textContent = def.name;
    this.el.hallSub.textContent = def.sub;
  }

  setStats(s) {
    this.el.hallStats.innerHTML =
      `活体 ${s.alive} · 标本 ${s.statues} · 能量尘 ${s.motes}<br/>本厅正在缓慢折叠变形，请勿站在折痕里。`;
  }

  showPlaque(c) {
    if (!c) {
      this.el.plaque.classList.remove('show');
      this.el.crosshair.classList.remove('hot');
      return;
    }
    this.el.crosshair.classList.add('hot');
    this.el.plaque.classList.add('show');
    this.updatePlaque(c);
  }

  updatePlaque(c) {
    const state = c.statue ? '静静展出（已故）'
      : c.dying ? '临终——齿轮正在松开'
        : (this._stateMap[c.state] || '游荡') + (c.wear > 0.7 ? ' · 严重衰老' : '');
    this.el.pName.textContent = c.statue ? `${c.sp.name}（标本）` : c.label;
    this.el.pLatin.textContent = `${c.sp.latin} · 第 ${c.generation + 1} 代 · ${c.catalog}`;
    this.el.pInfo.textContent =
      `年龄 ${Math.round(Math.min(1, c.wear) * 100)}% · 能量 ${Math.round(c.energy)} · ${state}` +
      (c.growth < 1 ? ' · 幼体（齿轮尚未长齐）' : '');
    this.el.pEnergy.style.width = `${Math.round(Math.min(1, c.energy / 100) * 100)}%`;
    this.el.pAge.style.width = `${Math.round(Math.min(1, c.wear) * 100)}%`;
  }

  toggleHelp() {
    this.el.help.classList.toggle('show');
  }
}