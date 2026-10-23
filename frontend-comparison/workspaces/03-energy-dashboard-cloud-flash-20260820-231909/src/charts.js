/**
 * charts.js — 轻量级 SVG 图表库（零依赖）
 * 提供：lineChart（可流式更新的折线面积图）、donutChart（环形图）、sparkline（迷你走势线）
 */

const NS = 'http://www.w3.org/2000/svg';

function el(tag, attrs = {}, parent) {
  const node = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v != null) node.setAttribute(k, v);
  }
  if (parent) parent.appendChild(node);
  return node;
}

/** 生成 0 → max 的“友好”刻度（1/2/5 × 10ⁿ） */
function niceTicks(max, count = 4) {
  const span = Math.max(max, 1);
  const step = Math.pow(10, Math.floor(Math.log10(span / count)));
  const err = span / count / step;
  const mult = err >= 7.5 ? 10 : err >= 3.5 ? 5 : err >= 1.5 ? 2 : 1;
  const s = step * mult;
  const ticks = [];
  for (let v = 0; v <= span + 1e-9 && ticks.length < 12; v += s) ticks.push(v);
  return ticks.length ? ticks : [0, 1];
}

/** 将数组重采样到目标长度（用于不同周期数据间的过渡动画） */
function resample(arr, n) {
  if (arr.length === n) return arr.slice();
  if (n < 2 || arr.length < 2) return arr.slice(0, n);
  const out = [];
  for (let i = 0; i < n; i++) {
    const p = ((arr.length - 1) * i) / (n - 1);
    const a = Math.floor(p);
    const b = Math.min(a + 1, arr.length - 1);
    const f = p - a;
    out.push(arr[a] + (arr[b] - arr[a]) * f);
  }
  return out;
}

/* ============================================================
   lineChart — 折线面积图
   ============================================================ */
export function lineChart(container, opts = {}) {
  const {
    color = '#22d3ee',
    data = [],
    labels = [],
    height = 264,
    formatY = (v) => Math.round(v),
    formatX = (x) => x,
  } = opts;

  const PAD = { t: 16, r: 12, b: 28, l: 44 };
  let series = data.slice();
  let xs = labels.slice();
  let width = 0;
  let animId = 0;

  const svg = el('svg', { class: 'lc-svg' });
  const defs = el('defs', {}, svg);
  const gradId = 'lcg' + Math.random().toString(36).slice(2, 9);
  const grad = el('linearGradient', { id: gradId, x1: 0, y1: 0, x2: 0, y2: 1 }, defs);
  el('stop', { offset: '0%', 'stop-color': color, 'stop-opacity': 0.34 }, grad);
  el('stop', { offset: '100%', 'stop-color': color, 'stop-opacity': 0 }, grad);

  const gGrid = el('g', { class: 'lc-grid' }, svg);
  const gArea = el('g', {}, svg);
  const gLine = el('g', {}, svg);
  const gAx = el('g', { class: 'lc-ax' }, svg);
  const gHover = el('g', { class: 'lc-hover', display: 'none' }, svg);
  const hLine = el('line', { y1: PAD.t, class: 'lc-xhair' }, gHover);
  const hDot = el('circle', { r: 4, class: 'lc-dot' }, gHover);
  const overlay = el('rect', { y: 0, fill: 'transparent', class: 'lc-overlay' }, svg);

  const tip = document.createElement('div');
  tip.className = 'chart-tip';
  tip.innerHTML = '<div class="tip-t"></div><div class="tip-v"></div>';
  container.appendChild(svg);
  container.appendChild(tip);

  function yMax() {
    return niceTicks(Math.max(...series, 1) * 1.12).pop() || 1;
  }
  function X(i) {
    return PAD.l + ((width - PAD.l - PAD.r) * i) / Math.max(1, series.length - 1);
  }
  function Y(v) {
    return PAD.t + (height - PAD.t - PAD.b) * (1 - v / yMax());
  }

  function draw() {
    if (!width) return;
    svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
    svg.setAttribute('width', width);
    svg.setAttribute('height', height);
    overlay.setAttribute('width', width);
    overlay.setAttribute('height', height);

    const yMaxV = yMax();
    gGrid.innerHTML = '';
    gAx.innerHTML = '';
    niceTicks(yMaxV).forEach((t) => {
      el('line', { x1: PAD.l, x2: width - PAD.r, y1: Y(t), y2: Y(t), class: 'lc-gridline' }, gGrid);
      const txt = el('text', { x: PAD.l - 8, y: Y(t) + 4, 'text-anchor': 'end', class: 'lc-ylab' }, gAx);
      txt.textContent = formatY(t);
    });
    const n = xs.length;
    const idxs = [0, Math.floor((n - 1) / 2), n - 1];
    idxs.forEach((i, k) => {
      if (!xs[i]) return;
      const txt = el('text', {
        x: X(i), y: height - 7, class: 'lc-xlab',
        'text-anchor': k === 0 ? 'start' : k === idxs.length - 1 ? 'end' : 'middle',
      }, gAx);
      txt.textContent = formatX(xs[i]);
    });

    const dLine = series.map((v, i) => `${i ? 'L' : 'M'}${X(i).toFixed(1)} ${Y(v).toFixed(1)}`).join('');
    const dArea = dLine + `L${X(n - 1).toFixed(1)} ${Y(0)} L${PAD.l} ${Y(0)}Z`;
    gArea.innerHTML = '';
    el('path', { d: dArea, fill: `url(#${gradId})`, class: 'lc-area' }, gArea);
    gLine.innerHTML = '';
    const line = el('path', {
      d: dLine, fill: 'none', stroke: color, 'stroke-width': 2.2,
      'stroke-linecap': 'round', 'stroke-linejoin': 'round', class: 'lc-line',
    }, gLine);
    // 实时模式下的“发光尾点”
    if (series.length > 1) {
      const last = el('circle', {
        cx: X(series.length - 1), cy: Y(series[series.length - 1]), r: 3.5, fill: color,
        stroke: '#0e1526', 'stroke-width': 2, class: 'lc-tail',
      }, gLine);
      last.style.filter = `drop-shadow(0 0 5px ${color})`;
    }
  }

  function showTip(idx, cx, cy) {
    const yMaxV = yMax();
    const cy2 = PAD.t + (height - PAD.t - PAD.b) * (1 - series[idx] / yMaxV);
    const cx2 = X(idx);
    hLine.setAttribute('x1', cx2);
    hLine.setAttribute('x2', cx2);
    hLine.setAttribute('y2', height - PAD.b);
    hDot.setAttribute('cx', cx2);
    hDot.setAttribute('cy', cy2);
    gHover.style.display = '';
    tip.querySelector('.tip-t').textContent = String(formatX(xs[idx]));
    tip.querySelector('.tip-v').textContent = `${series[idx].toFixed(1)} kW`;
    tip.style.display = 'block';
    const tipW = tip.offsetWidth;
    const left = Math.max(6, Math.min(width - tipW - 6, cx2 - tipW / 2));
    const top = Math.max(4, cy2 - tip.offsetHeight - 12);
    tip.style.left = left + 'px';
    tip.style.top = top + 'px';
    void cx;
  }

  function handleMove(e) {
    const rect = svg.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const innerW = width - PAD.l - PAD.r;
    if (innerW <= 0) return;
    const idx = Math.round(((x - PAD.l) / innerW) * (series.length - 1));
    if (idx < 0 || idx >= series.length || !xs[idx]) {
      gHover.style.display = 'none';
      tip.style.display = 'none';
      return;
    }
    showTip(idx);
  }

  overlay.addEventListener('mousemove', handleMove);
  overlay.addEventListener('mouseleave', () => {
    gHover.style.display = 'none';
    tip.style.display = 'none';
  });

  const ro = new ResizeObserver(() => {
    width = container.clientWidth;
    draw();
  });
  ro.observe(container);

  return {
    /** 平滑过渡到新数据（长度可不同，自动重采样） */
    setData(next, nextLabels, duration = 480) {
      const from = series.length ? resample(series, next.length) : next.slice();
      const start = performance.now();
      cancelAnimationFrame(animId);
      xs = nextLabels.slice();
      const step = (t) => {
        const p = Math.min(1, (t - start) / duration);
        const e = 1 - Math.pow(1 - p, 3); // easeOutCubic
        series = from.map((v, i) => v + (next[i] - v) * e);
        draw();
        if (p < 1) animId = requestAnimationFrame(step);
      };
      animId = requestAnimationFrame(step);
    },
    /** 实时模式：滑动窗口推送一个新点 */
    pushPoint(value, label) {
      series.push(value);
      xs.push(label);
      if (series.length > 60) { series.shift(); xs.shift(); }
      draw();
    },
    getSeries() { return series.slice(); },
    destroy() {
      ro.disconnect();
      cancelAnimationFrame(animId);
      container.innerHTML = '';
    },
  };
}

/* ============================================================
   donutChart — 环形图（可悬停、可点击）
   ============================================================ */
export function donutChart(container, opts = {}) {
  const { segments = [], size = 190, thickness = 24, onSelect = null } = opts;
  const total = segments.reduce((s, x) => s + x.value, 0) || 1;
  const R = (size - thickness) / 2;
  const C = size / 2;
  const CIRC = 2 * Math.PI * R;

  const svg = el('svg', { viewBox: `0 0 ${size} ${size}`, width: size, height: size, class: 'dc-svg' });
  const g = el('g', { transform: `rotate(-90 ${C} ${C})` }, svg);
  const circles = [];

  let acc = 0;
  const offsets = segments.map((seg) => {
    const off = acc;
    acc += seg.value / total;
    return off;
  });

  segments.forEach((seg, i) => {
    const frac = seg.value / total;
    const c = el('circle', {
      cx: C, cy: C, r: R, fill: 'none',
      stroke: seg.color, 'stroke-width': thickness,
      'stroke-linecap': 'butt',
      'stroke-dasharray': `${frac * CIRC} ${CIRC}`,
      'stroke-dashoffset': -offsets[i] * CIRC,
      class: 'dc-seg', 'data-i': i,
    }, g);
    c.addEventListener('mouseenter', () => {
      c.classList.add('hover');
      centerVal.textContent = Math.round(seg.value).toLocaleString('zh-CN');
      centerLabel.textContent = `${seg.label} · ${Math.round((seg.value / total) * 100)}%`;
    });
    c.addEventListener('mouseleave', () => {
      c.classList.remove('hover');
      setCenterDefault();
    });
    c.addEventListener('click', () => onSelect && onSelect(i));
    circles.push(c);
  });
  container.appendChild(svg);

  // 中央信息
  const center = document.createElement('div');
  center.className = 'dc-center';
  const centerVal = document.createElement('div');
  centerVal.className = 'dc-total';
  const centerLabel = document.createElement('div');
  centerLabel.className = 'dc-sublabel';
  center.appendChild(centerVal);
  center.appendChild(centerLabel);
  container.appendChild(center);

  function setCenterDefault() {
    centerVal.textContent = Math.round(total).toLocaleString('zh-CN');
    centerLabel.textContent = '今日总供应 kWh';
  }
  setCenterDefault();

  // 入场动画：所有扇区从 12 点方向同步扫出
  const t0 = performance.now();
  (function anim(t) {
    const p = Math.min(1, (t - t0) / 850);
    const e = 1 - Math.pow(1 - p, 3);
    circles.forEach((c, i) => {
      const frac = segments[i].value / total;
      c.setAttribute('stroke-dasharray', `${frac * CIRC * e} ${CIRC}`);
      c.setAttribute('stroke-dashoffset', -offsets[i] * CIRC * e);
    });
    if (p < 1) requestAnimationFrame(anim);
  })(performance.now());

  return { total };
}

/* ============================================================
   sparkline — 迷你走势线
   ============================================================ */
export function sparkline(container, data, color = '#22d3ee', h = 34) {
  const w = 100;
  const pad = 2;
  let points = data;

  function render() {
    container.innerHTML = '';
    const max = Math.max(...points, 0.001);
    const min = Math.min(...points, 0);
    const span = max - min || 1;
    const coords = points.map((v, i) => {
      const x = pad + (i * (w - pad * 2)) / Math.max(1, points.length - 1);
      const y = pad + (1 - (v - min) / span) * (h - pad * 2);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    });
    const svg = el('svg', {
      viewBox: `0 0 ${w} ${h}`, width: '100%', height: h,
      preserveAspectRatio: 'none', class: 'spark', 'aria-hidden': 'true',
    });
    el('polyline', {
      points: coords.join(' '), fill: 'none', stroke: color,
      'stroke-width': 2, 'stroke-linecap': 'round', 'stroke-linejoin': 'round',
    }, svg);
    container.appendChild(svg);
  }

  render();

  return {
    setData(next) { points = next; render(); },
  };
}
