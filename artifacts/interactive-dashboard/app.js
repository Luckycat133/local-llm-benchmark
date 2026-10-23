(() => {
  const data = window.BENCHMARK_DATA;
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
  const fmt = new Intl.NumberFormat("zh-CN", { maximumFractionDigits: 2 });
  const fmtInt = new Intl.NumberFormat("zh-CN", { maximumFractionDigits: 0 });

  const appState = { contextMetric: "decode", task: "ocean", viewport: "desktop" };

  function compactTokens(value) {
    if (value >= 1000) return `${Math.round(value / 1024)}K`;
    return fmtInt.format(value);
  }

  function duration(seconds) {
    if (seconds == null) return "—";
    const min = Math.floor(seconds / 60);
    const sec = Math.round(seconds % 60);
    return `${min}m ${String(sec).padStart(2, "0")}s`;
  }

  function showToast(text) {
    const toast = $("#toast");
    toast.textContent = text;
    toast.classList.add("show");
    window.setTimeout(() => toast.classList.remove("show"), 1800);
  }

  function renderContextChart() {
    const specs = {
      decode: { field: "decode", title: "上下文长度 → Decode", unit: "tokens/s", color: "var(--aqua)", format: v => `${fmt.format(v)} tok/s` },
      prefill: { field: "prefill", title: "上下文长度 → Prefill", unit: "tokens/s", color: "var(--orange)", format: v => `${fmt.format(v)} tok/s` },
      ttft: { field: "ttft", title: "上下文长度 → TTFT", unit: "秒（首 token 等待）", color: "var(--violet)", format: v => v > 120 ? `${fmt.format(v / 60)} 分钟` : `${fmt.format(v)} 秒` },
      swap: { field: "swap", title: "上下文长度 → Swap 峰值", unit: "GiB", color: "var(--red)", format: v => `${fmt.format(v)} GiB` }
    };
    const spec = specs[appState.contextMetric];
    const rows = data.context;
    const width = 1050, height = 390, margin = { top: 30, right: 26, bottom: 50, left: 62 };
    const innerW = width - margin.left - margin.right, innerH = height - margin.top - margin.bottom;
    const maxX = Math.max(...rows.map(d => d.tokens));
    const maxY = Math.max(...rows.map(d => d[spec.field])) * 1.12;
    const x = v => margin.left + (v / maxX) * innerW;
    const y = v => margin.top + innerH - (v / maxY) * innerH;
    const points = rows.map(d => `${x(d.tokens)},${y(d[spec.field])}`).join(" ");
    const area = `${margin.left},${margin.top + innerH} ${points} ${x(rows.at(-1).tokens)},${margin.top + innerH}`;
    const yTicks = Array.from({ length: 5 }, (_, i) => (maxY / 4) * i);
    const xTicks = [0, 65536, 131072, 196608, 262144];
    const uid = `grad-${spec.field}`;
    const svg = `<svg viewBox="0 0 ${width} ${height}" role="img" aria-labelledby="chart-svg-title">
      <title id="chart-svg-title">${spec.title}</title>
      <defs><linearGradient id="${uid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${spec.color}" stop-opacity=".24"/><stop offset="1" stop-color="${spec.color}" stop-opacity="0"/></linearGradient></defs>
      ${yTicks.map(v => `<line class="grid-line" x1="${margin.left}" y1="${y(v)}" x2="${width - margin.right}" y2="${y(v)}"/><text class="tick-label" x="${margin.left - 12}" y="${y(v) + 4}" text-anchor="end">${fmt.format(v)}</text>`).join("")}
      ${xTicks.map(v => `<line class="grid-line" x1="${x(v)}" y1="${margin.top}" x2="${x(v)}" y2="${margin.top + innerH}"/><text class="tick-label" x="${x(v)}" y="${height - 17}" text-anchor="middle">${compactTokens(v)}</text>`).join("")}
      <polygon class="chart-area" style="fill:url(#${uid})" points="${area}"/>
      <polyline class="chart-line" style="stroke:${spec.color}" points="${points}"/>
      ${rows.map((d, i) => `<g class="chart-point" tabindex="0" data-index="${i}"><circle class="point" style="stroke:${spec.color}" cx="${x(d.tokens)}" cy="${y(d[spec.field])}" r="5"/><circle class="point-hit" cx="${x(d.tokens)}" cy="${y(d[spec.field])}" r="18"/></g>`).join("")}
      <g id="chart-tooltip" visibility="hidden"><rect class="tooltip-bg" rx="2" width="174" height="48"/><text class="tooltip-text" x="10" y="18" id="tooltip-line-1"></text><text class="tooltip-text" x="10" y="35" id="tooltip-line-2"></text></g>
    </svg>`;
    $("#context-chart").innerHTML = svg;
    $("#context-chart-title").textContent = spec.title;
    $("#context-unit").textContent = `单位：${spec.unit}`;
    $$(".chart-point", $("#context-chart")).forEach(node => {
      const open = () => {
        const d = rows[Number(node.dataset.index)];
        const cx = x(d.tokens), cy = y(d[spec.field]);
        const tip = $("#chart-tooltip");
        tip.setAttribute("visibility", "visible");
        tip.setAttribute("transform", `translate(${Math.min(width - 205, Math.max(8, cx - 87))},${Math.max(4, cy - 64)})`);
        $("#tooltip-line-1").textContent = `Prompt ${fmtInt.format(d.tokens)} tokens`;
        $("#tooltip-line-2").textContent = spec.format(d[spec.field]);
      };
      node.addEventListener("mouseenter", open);
      node.addEventListener("focus", open);
      node.addEventListener("mouseleave", () => $("#chart-tooltip").setAttribute("visibility", "hidden"));
      node.addEventListener("blur", () => $("#chart-tooltip").setAttribute("visibility", "hidden"));
    });
  }

  function renderContextTable() {
    const table = $("#context-table");
    table.innerHTML = `<thead><tr><th>Prompt tokens</th><th>Prefill tok/s</th><th>Decode tok/s</th><th>TTFT</th><th>Swap 峰值</th><th>最低空闲内存</th></tr></thead><tbody>${data.context.map(d => `<tr><td class="num">${fmtInt.format(d.tokens)}</td><td class="num">${fmt.format(d.prefill)}</td><td class="num">${fmt.format(d.decode)}</td><td class="num">${duration(d.ttft)}</td><td class="num">${fmt.format(d.swap)} GiB</td><td class="num">${d.free}%</td></tr>`).join("")}</tbody>`;
  }

  function renderAgentChart() {
    const max = Math.max(...data.agent.flatMap(d => [d.preview, d.v0731]));
    $("#agent-chart").innerHTML = data.agent.map((d, i) => `<div class="bar-row">
      <div class="bar-label">${d.short}</div>
      <div class="bar-pair">
        <div class="bar-track" title="Preview ${fmt.format(d.preview)} 秒"><div class="bar-fill" style="--w:${d.preview / max * 100}%;--bar-color:var(--aqua);--delay:${i * .06}s"></div></div>
        <div class="bar-track" title="0731 ${fmt.format(d.v0731)} 秒"><div class="bar-fill" style="--w:${d.v0731 / max * 100}%;--bar-color:var(--violet);--delay:${i * .06 + .06}s"></div></div>
      </div>
      <div class="bar-value">${Math.round(d.preview)} / ${Math.round(d.v0731)}s</div>
    </div>`).join("");
  }

  function renderTaskTabs() {
    const tabs = $("#task-tabs");
    tabs.innerHTML = Object.entries(data.frontend).map(([id, task]) => `<button type="button" role="tab" aria-selected="${id === appState.task}" class="${id === appState.task ? "active" : ""}" data-task="${id}">${task.name}</button>`).join("");
    $$('button', tabs).forEach(btn => btn.addEventListener("click", () => { appState.task = btn.dataset.task; renderTaskTabs(); renderComparison(); }));
  }

  function metric(value, suffix = "") { return value == null ? "—" : `${fmt.format(value)}${suffix}`; }
  function renderComparison() {
    const task = data.frontend[appState.task];
    $("#comparison-grid").innerHTML = data.versions.map(version => {
      const item = task.versions[version.id];
      const image = item[appState.viewport];
      const img = image ? `<img src="${image}" alt="${version.name} · ${task.name} · ${appState.viewport === "desktop" ? "桌面" : "手机"}截图" loading="lazy">` : `<div class="missing-shot"><b>∅</b>该视口没有可用归档截图</div>`;
      return `<article class="comparison-card">
        <header><div><h3>${version.name}</h3><p>${task.prompt}</p></div></header>
        <div class="shot-frame ${appState.viewport}" ${image ? `data-image="${image}" data-caption="${version.name} · ${task.name}" tabindex="0" role="button" aria-label="放大查看截图"` : ""}>${img}</div>
        <div class="comparison-meta"><div class="metric-row"><div><small>墙钟时间</small><strong>${duration(item.time)}</strong></div><div><small>输出量</small><strong>${item.output == null ? "—" : compactTokens(item.output)}</strong></div><div><small>视觉分</small><strong>${metric(item.visual, "/10")}</strong></div></div><p>${item.note}</p></div>
      </article>`;
    }).join("");
    $$(".shot-frame[data-image]").forEach(frame => {
      const open = () => openLightbox(frame.dataset.image, frame.dataset.caption);
      frame.addEventListener("click", open); frame.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") open(); });
    });
  }

  function renderScoreChart() {
    const root = $("#visual-score-chart");
    root.innerHTML = Object.values(data.frontend).map(task => {
      const rows = data.versions.map(v => ({ version: v, value: task.versions[v.id].visual })).filter(d => d.value != null);
      return `<div class="score-group"><div class="score-group-title">${task.name}</div><div class="score-lines">${rows.map((row, i) => `<div class="score-line"><label>${row.version.short}</label><div class="bar-track"><div class="bar-fill" style="--w:${row.value * 10}%;--bar-color:${row.version.color};--delay:${i * .06}s"></div></div><span class="bar-value">${fmt.format(row.value)}</span></div>`).join("")}</div></div>`;
    }).join("");
  }

  function renderOutputChart() {
    const entries = [];
    Object.values(data.frontend).forEach(task => data.versions.forEach(v => {
      const item = task.versions[v.id];
      if (item.output != null) entries.push({ label: `${task.name.replace("Three.js ", "").replace("无线耳机", "耳机").replace("能源监控", "能源")} · ${v.short}`, value: item.output, color: v.color });
    }));
    const max = Math.max(...entries.map(d => d.value));
    $("#output-chart").innerHTML = entries.map((d, i) => `<div class="bar-row"><div class="bar-label">${d.label}</div><div class="bar-track"><div class="bar-fill" style="--w:${d.value / max * 100}%;--bar-color:${d.color};--delay:${i * .035}s"></div></div><div class="bar-value">${compactTokens(d.value)}</div></div>`).join("");
  }

  function renderFrontendTable() {
    const rows = [];
    Object.values(data.frontend).forEach(task => data.versions.forEach(v => {
      const d = task.versions[v.id]; rows.push({ task: task.name, version: v.name, time: d.time, output: d.output, functional: d.functional, visual: d.visual });
    }));
    $("#frontend-table").innerHTML = `<thead><tr><th>任务</th><th>版本</th><th>时间</th><th>输出 tokens</th><th>功能</th><th>视觉</th></tr></thead><tbody>${rows.map(r => `<tr><td>${r.task}</td><td>${r.version}</td><td class="num">${duration(r.time)}</td><td class="num">${r.output == null ? "—" : fmtInt.format(r.output)}</td><td class="num">${r.functional == null ? "—" : `${r.functional}%`}</td><td class="num">${r.visual == null ? "—" : `${fmt.format(r.visual)}/10`}</td></tr>`).join("")}</tbody>`;
  }

  function openLightbox(src, caption) {
    $("#lightbox-image").src = src; $("#lightbox-caption").textContent = caption; $("#lightbox").showModal();
  }

  function initInteractions() {
    $$("#context-metric button").forEach(btn => btn.addEventListener("click", () => {
      appState.contextMetric = btn.dataset.metric;
      $$("#context-metric button").forEach(b => b.classList.toggle("active", b === btn));
      renderContextChart();
    }));
    $$("#viewport-toggle button").forEach(btn => btn.addEventListener("click", () => {
      appState.viewport = btn.dataset.view;
      $$("#viewport-toggle button").forEach(b => b.classList.toggle("active", b === btn));
      renderComparison();
    }));
    $("#copy-context-table").addEventListener("click", async () => {
      const csv = ["prompt_tokens,prefill_tps,decode_tps,ttft_s,swap_peak_gib,memory_free_min_pct", ...data.context.map(d => [d.tokens,d.prefill,d.decode,d.ttft,d.swap,d.free].join(","))].join("\n");
      try { await navigator.clipboard.writeText(csv); showToast("CSV 已复制"); } catch { showToast("浏览器未允许复制"); }
    });
    $("#theme-toggle").addEventListener("click", () => {
      const next = document.documentElement.dataset.theme === "light" ? "dark" : "light";
      document.documentElement.dataset.theme = next;
      localStorage.setItem("benchmark-theme", next);
    });
    const saved = localStorage.getItem("benchmark-theme"); if (saved) document.documentElement.dataset.theme = saved;
    $("#lightbox-close").addEventListener("click", () => $("#lightbox").close());
    $("#lightbox").addEventListener("click", e => { if (e.target === $("#lightbox")) $("#lightbox").close(); });
  }

  function initReveal() {
    const observer = new IntersectionObserver(entries => entries.forEach(entry => { if (entry.isIntersecting) { entry.target.classList.add("visible"); observer.unobserve(entry.target); } }), { threshold: .08 });
    $$(".reveal").forEach(el => observer.observe(el));
    const counter = $(".countup"); const target = Number(counter.dataset.value); let start;
    const step = t => { start ??= t; const p = Math.min(1, (t - start) / 1500); counter.textContent = fmtInt.format(Math.round(target * (1 - Math.pow(1 - p, 3)))); if (p < 1) requestAnimationFrame(step); };
    requestAnimationFrame(step);
  }

  renderContextChart(); renderContextTable(); renderAgentChart(); renderTaskTabs(); renderComparison(); renderScoreChart(); renderOutputChart(); renderFrontendTable(); initInteractions(); initReveal();
})();
