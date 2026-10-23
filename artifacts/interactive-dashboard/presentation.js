(() => {
  const data = window.BENCHMARK_DATA;
  const flow = [
    '能力边界', '先说结论', '为什么本地化', '开放权重生态',
    '本地部署工程', '为什么选择 Q8', '下载 0731', 'Claude Code + crouter',
    '一次真实 Agent 运行', '评测方法', '长上下文速度', '输入边界',
    '社区设备实测', '社区的 DSpark 说法', 'DSpark 为什么挑设备',
    '五道编程题', '三项目成品', '九份成品评分', 'API Token 成本',
    '本地成本与碳排', '产业意义', '本地、云端还是混合', '视频结论'
  ];
  const deck = document.querySelector('#deck');
  const sceneByName = new Map([...document.querySelectorAll('.scene')].map(scene => [scene.dataset.name, scene]));
  flow.forEach(name => {
    const scene = sceneByName.get(name);
    if (scene) deck.appendChild(scene);
  });
  const scenes = [...document.querySelectorAll('.scene')];
  const fmt = new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 2 });
  const fmtInt = new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 0 });
  let index = Math.max(0, Math.min(scenes.length - 1, Number(new URLSearchParams(location.search).get('scene') || 1) - 1));
  let task = 'ocean';
  let metric = 'prefill';
  let wheelLock = false;

  const $ = (s, root = document) => root.querySelector(s);
  const $$ = (s, root = document) => [...root.querySelectorAll(s)];
  const duration = seconds => seconds == null ? '—' : `${Math.floor(seconds / 60)}m${String(Math.round(seconds % 60)).padStart(2, '0')}s`;
  const compact = value => value == null ? '—' : value >= 1000 ? `${Math.round(value / 1024)}K` : fmtInt.format(value);

  scenes.forEach((scene, i) => {
    if (i === 0) return;
    const label = scene.querySelector('.scene-title > p, .closing-head > p:first-child');
    if (!label) return;
    const title = label.textContent.replace(/^\d+\s*\/\s*/, '');
    label.textContent = `${String(i).padStart(2, '0')} / ${title}`;
  });

  function showScene(next, push = true) {
    index = Math.max(0, Math.min(scenes.length - 1, next));
    $('#deck').style.transform = `translateX(-${index * 100}vw)`;
    scenes.forEach((scene, i) => scene.classList.toggle('active', i === index));
    const scene = scenes[index];
    $('#scene-current').textContent = String(index + 1).padStart(2, '0');
    $('#scene-total').textContent = String(scenes.length).padStart(2, '0');
    $('#scene-kicker').textContent = scene.dataset.kicker;
    $('#scene-name').textContent = scene.dataset.name;
    $('#progress-bar').style.width = `${(index + 1) / scenes.length * 100}%`;
    $('#prev-scene').disabled = index === 0;
    $('#next-scene').disabled = index === scenes.length - 1;
    if (push) history.replaceState(null, '', `${location.pathname}?scene=${index + 1}`);
    replay();
  }

  function replay() {
    const scene = scenes[index];
    scene.classList.add('replay');
    void scene.offsetWidth;
    scene.classList.remove('replay');
  }

  function renderContext() {
    const specs = {
      prefill: { field: 'prefill', color: '#ff9d68', drop: '−84%', explain: 'Prefill：262.55 → 40.90 tok/s', unit: 'tok/s' },
      decode: { field: 'decode', color: '#52d8bf', drop: '−32%', explain: 'Decode：19.61 → 13.41 tok/s', unit: 'tok/s' },
      ttft: { field: 'ttft', color: '#a697ff', drop: '104 min', explain: '256K 首 token 等待：6,266.85 秒', unit: '秒' },
      swap: { field: 'swap', color: '#ff6f72', drop: '11.70 GiB', explain: '128K 后 Swap 开始明显增长', unit: 'GiB' }
    };
    const spec = specs[metric], rows = data.context;
    const w = 1040, h = 520, m = { top: 34, right: 24, bottom: 58, left: 68 };
    const iw = w - m.left - m.right, ih = h - m.top - m.bottom;
    const maxX = 262144, maxY = Math.max(...rows.map(d => d[spec.field])) * 1.12;
    const x = v => m.left + v / maxX * iw, y = v => m.top + ih - v / maxY * ih;
    const pts = rows.map(d => `${x(d.tokens)},${y(d[spec.field])}`).join(' ');
    const area = `${m.left},${m.top + ih} ${pts} ${x(rows.at(-1).tokens)},${m.top + ih}`;
    const xTicks = [0,65536,131072,196608,262144];
    const yTicks = [0,.25,.5,.75,1].map(v => v * maxY);
    $('#present-context-chart').innerHTML = `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="上下文长度与${metric}曲线"><defs><linearGradient id="presentGradient" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${spec.color}" stop-opacity=".28"/><stop offset="1" stop-color="${spec.color}" stop-opacity="0"/></linearGradient></defs>${yTicks.map(v=>`<line class="p-grid" x1="${m.left}" y1="${y(v)}" x2="${w-m.right}" y2="${y(v)}"/><text class="p-tick" x="${m.left-12}" y="${y(v)+4}" text-anchor="end">${fmt.format(v)}</text>`).join('')}${xTicks.map(v=>`<line class="p-grid" x1="${x(v)}" y1="${m.top}" x2="${x(v)}" y2="${m.top+ih}"/><text class="p-tick" x="${x(v)}" y="${h-18}" text-anchor="middle">${v ? `${v/1024}K` : '0'}</text>`).join('')}<polygon class="p-area" points="${area}"/><polyline class="p-line" style="stroke:${spec.color}" points="${pts}"/>${rows.map(d=>`<circle class="p-point" style="stroke:${spec.color}" cx="${x(d.tokens)}" cy="${y(d[spec.field])}" r="5"/>`).join('')}<text class="p-tick" x="${w-m.right}" y="${m.top-10}" text-anchor="end">${spec.unit}</text></svg>`;
    $('#context-drop').textContent = spec.drop;
    $('#context-drop').style.color = spec.color;
    $('#context-explain').textContent = spec.explain;
  }

  function renderAgent() {
    const max = Math.max(...data.agent.flatMap(d => [d.preview, d.v0731]));
    $('#present-agent-chart').innerHTML = data.agent.map((d,i)=>`<div class="a-row"><div class="a-label"><b>0${i+1}</b><div><strong>${d.task}</strong><span>${d.why}</span></div></div><div class="a-pair"><div class="a-track"><div class="a-fill" style="--bar:var(--aqua);--w:${d.preview/max*100}%;animation-delay:${i*.05}s"></div></div><div class="a-track"><div class="a-fill" style="--bar:var(--violet);--w:${d.v0731/max*100}%;animation-delay:${i*.05+.05}s"></div></div></div><div class="a-value"><span>Preview ${Math.round(d.preview)}s</span><b>0731 ${Math.round(d.v0731)}s</b></div></div>`).join('');
  }

  function renderTaskTabs() {
    $('#present-task-tabs').innerHTML = Object.entries(data.frontend).map(([id,item])=>`<button class="${id===task?'active':''}" data-task="${id}" type="button">${item.name}</button>`).join('');
    $$('#present-task-tabs button').forEach(button=>button.addEventListener('click',()=>{task=button.dataset.task;renderTaskTabs();renderComparison();}));
  }

  function renderComparison() {
    const item = data.frontend[task];
    $('#present-comparison').innerHTML = data.versions.map(version=>{
      const v = item.versions[version.id];
      return `<article class="p-card"><header><h3>${version.name}</h3></header><div class="p-shot">${v.desktop?`<img src="${v.desktop}" alt="${version.name} ${item.name}" loading="eager">`:`<div class="p-missing"><b>∅</b>暂无成品图</div>`}</div><div class="p-meta"><div><small>完成时间</small><strong>${duration(v.time)}</strong></div><div><small>视觉评分</small><strong>${v.visual == null ? '—' : `${fmt.format(v.visual)}/10`}</strong></div><div><small>功能规则</small><strong>${v.functional == null ? '—' : `${v.functional}%`}</strong></div></div><div class="p-card-foot"><p class="p-note">${v.note}</p><a class="demo-link" href="${v.demo}">进入真实网页 →</a></div></article>`;
    }).join('');
  }

  function renderQuality() {
    $('#present-quality-chart').innerHTML = Object.values(data.frontend).map((item,g)=>{const rows=data.versions.map(v=>({v,value:item.versions[v.id].visual}));return `<div class="q-group"><h3>${item.name}</h3>${rows.map((row,i)=>`<div class="q-row"><label>${row.v.short}</label><div class="q-track"><div class="q-fill" style="--bar:${row.v.color};--w:${row.value*10}%;animation-delay:${(g*3+i)*.04}s"></div></div><b>${fmt.format(row.value)}<small>/10</small></b></div>`).join('')}</div>`}).join('');
  }

  function renderCosts() {
    $('#present-cost-table').innerHTML = `<div class="token-table">${data.aggregateCosts.map((row,i)=>`<article style="--accent:${data.versions[i].color}"><header><h3>${row.name}</h3><span>${row.scope}</span></header><dl><div><dt>未命中输入</dt><dd>${fmtInt.format(row.miss)}</dd></div><div><dt>缓存命中输入</dt><dd>${fmtInt.format(row.hit)}</dd></div><div><dt>输出 Token</dt><dd>${fmtInt.format(row.output)}</dd></div><div><dt>全部 Token</dt><dd>${fmtInt.format(row.total)}</dd></div></dl><div class="unit-cost"><small>${row.actualLabel}</small><strong>¥${row.actualCost.toFixed(row.id==='cloud'?2:4)}</strong><span>按本次 API 单价折算：¥${row.apiEquivalent.toFixed(4)}</span></div></article>`).join('')}</div><p class="cost-proof">本次账单按缓存命中 ¥0.05/百万、未命中 ¥1.5/百万、输出 ¥4.5/百万计算：¥3.1236379，账户按分显示 ¥3.12。<a href="${data.pricing.officialUrl}">DeepSeek 官方定价 ↗</a></p>`;
  }

  function renderEconomics() {
    const price = Number($('#eco-price').value);
    const years = Number($('#eco-years').value);
    const share = Number($('#eco-share').value) / 100;
    const hours = Number($('#eco-hours').value);
    const annualDepreciation = price / years * share;
    const hourlyDepreciation = hours ? annualDepreciation / hours : 0;
    const cloud = data.aggregateCosts.find(row => row.id === 'cloud');
    const preview = data.aggregateCosts.find(row => row.id === 'preview');
    const projectBundleHours = preview.runtimeSeconds / 3600;
    const bundleDepreciation = projectBundleHours * hourlyDepreciation;
    const bundleSavingsBeforeDepreciation = Math.max(0, cloud.apiEquivalent - preview.actualCost);
    const bundlesToBreakEven = bundleSavingsBeforeDepreciation > 0 ? annualDepreciation / bundleSavingsBeforeDepreciation : Infinity;
    const nonUseCarbonKg = data.economics.appleLifecycleCarbonKg * data.economics.appleNonUseSharePct / 100;
    const embodiedPerAiHourGrams = hours ? nonUseCarbonKg * 1000 / years * share / hours : 0;
    const operationalCarbonGrams = preview.energyWh / 1000 * data.electricity.gridCarbonKgPerKWh * 1000;
    const allocatedEmbodiedGrams = embodiedPerAiHourGrams * projectBundleHours;

    $('#eco-price-label').textContent = `¥${fmtInt.format(price)}`;
    $('#eco-years-label').textContent = `${years} 年`;
    $('#eco-share-label').textContent = `${Math.round(share * 100)}%`;
    $('#eco-hours-label').textContent = `${fmtInt.format(hours)} 小时/年`;
    $('#economic-results').innerHTML = `<article><small>AI 年折旧</small><strong>¥${annualDepreciation.toFixed(2)}</strong><span>设备计价 ÷ 年限 × AI 归因比例</span></article><article><small>AI 每小时折旧</small><strong>¥${hourlyDepreciation.toFixed(2)}</strong><span>再除以每年 AI 使用小时</span></article><article><small>Preview 三题总成本</small><strong>¥${(bundleDepreciation + preview.actualCost).toFixed(2)}</strong><span>折旧 ¥${bundleDepreciation.toFixed(2)} + 电费 ¥${preview.actualCost.toFixed(4)}</span></article><article><small>按本次 API 费用回本门槛</small><strong>${Number.isFinite(bundlesToBreakEven)?fmtInt.format(bundlesToBreakEven):'不成立'}</strong><span>组三题包/年；已扣本地电费</span></article>`;
    $('#carbon-strip').innerHTML = `<b>本地运行碳排</b><span>Preview 三题用电 ${preview.energyWh.toFixed(3)}Wh × 南方区域 ${data.electricity.gridCarbonKgPerKWh}kgCO₂/kWh = <strong>${fmt.format(operationalCarbonGrams)}g CO₂</strong></span><span>按当前情景分摊设备非使用阶段约 <strong>${fmt.format(allocatedEmbodiedGrams)}g CO₂</strong></span>`;
  }

  function toggleFullscreen(){ if(!document.fullscreenElement) document.documentElement.requestFullscreen?.(); else document.exitFullscreen?.(); }
  async function copyCommand(button) {
    const value = button.dataset.copy || '';
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(value);
      } else {
        const input = document.createElement('textarea');
        input.value = value;
        input.setAttribute('readonly', '');
        input.style.cssText = 'position:fixed;opacity:0;pointer-events:none';
        document.body.appendChild(input);
        input.select();
        document.execCommand('copy');
        input.remove();
      }
      const original = button.textContent;
      button.textContent = '已复制 ✓';
      button.classList.add('copied');
      setTimeout(() => { button.textContent = original; button.classList.remove('copied'); }, 1500);
    } catch (_) {
      button.textContent = '请手动复制';
      setTimeout(() => { button.textContent = '复制'; }, 1500);
    }
  }
  function keyHandler(event){
    if (event.target.closest?.('button, a') && [' ', 'Enter'].includes(event.key)) return;
    if(['ArrowRight','PageDown',' '].includes(event.key)){event.preventDefault();showScene(index+1)}
    else if(['ArrowLeft','PageUp'].includes(event.key)){event.preventDefault();showScene(index-1)}
    else if(event.key==='Home')showScene(0); else if(event.key==='End')showScene(scenes.length-1);
    else if(event.key.toLowerCase()==='f')toggleFullscreen();
    else if(event.key.toLowerCase()==='h')document.body.classList.toggle('hide-chrome');
    else if(event.key.toLowerCase()==='g')document.body.classList.toggle('show-guide');
    else if(event.key.toLowerCase()==='r')replay();
  }

  $('#prev-scene').addEventListener('click',()=>showScene(index-1));
  $('#next-scene').addEventListener('click',()=>showScene(index+1));
  $('#fullscreen').addEventListener('click',toggleFullscreen);
  $$('.copy-command').forEach(button => button.addEventListener('click', () => copyCommand(button)));
  document.addEventListener('keydown',keyHandler);
  document.addEventListener('wheel',event=>{if(wheelLock||Math.abs(event.deltaY)<30)return;wheelLock=true;showScene(index+(event.deltaY>0?1:-1));setTimeout(()=>wheelLock=false,850)},{passive:true});
  $$('#present-metric-switch button').forEach(button=>button.addEventListener('click',()=>{metric=button.dataset.metric;$$('#present-metric-switch button').forEach(b=>b.classList.toggle('active',b===button));renderContext();replay();}));

  deck.style.transition = 'none';
  renderContext();renderAgent();renderTaskTabs();renderComparison();renderQuality();showScene(index,false);
  requestAnimationFrame(() => requestAnimationFrame(() => { deck.style.transition = ''; }));
})();
