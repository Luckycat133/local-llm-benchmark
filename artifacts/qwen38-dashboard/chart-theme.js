// Shared ECharts palette, axis/tooltip/series builders, and lazy tab chart registry
(function (global) {
  'use strict';

  const PALETTE = {
    Bonsai: '#5d4a99',
    Q2: '#8a77b8',
    'Q4 OptiQ': '#8057ce',
    'Q8 MLX': '#c04ba2',
    Studio: '#3b82f6',
    Mini: '#00d2c4',
    bg: 'transparent',
    text: '#95a0c6',
    textBright: '#f0f3fc',
    border: '#2e3553',
    tooltipBg: '#1c2033',
    grid: '#232840',
    accentCyan: '#00d2c4',
    accentPurple: '#8057ce',
    accentAmber: '#f59e0b',
    accentRose: '#f43f5e',
    accentGreen: '#10b981',
    accentBlue: '#3b82f6',
    slate: '#647099',
    slateDark: '#5d6896'
  };

  function makeGrid(overrides) {
    return Object.assign(
      { top: 50, right: 35, bottom: 50, left: 65, containLabel: true },
      overrides || {}
    );
  }

  function makeTooltip(trigger, extra) {
    const base = {
      trigger: trigger || 'axis',
      backgroundColor: PALETTE.tooltipBg,
      borderColor: PALETTE.border,
      textStyle: { color: PALETTE.textBright }
    };
    return Object.assign(base, extra || {});
  }

  function unitAxisTooltip(headerPrefix, unitSuffix, digits) {
    const d = digits === undefined ? 1 : digits;
    return makeTooltip('axis', {
      formatter: params => {
        let res = `<strong>${headerPrefix}: ${params[0].name}</strong><br/>`;
        params.forEach(p => {
          const valText =
            p.value !== null && p.value !== undefined && !Number.isNaN(Number(p.value))
              ? `${Number(p.value).toFixed(d)}${unitSuffix}`
              : 'N/A';
          res += `<span style="color:${p.color}">●</span> ${p.seriesName}: <b>${valText}</b><br/>`;
        });
        return res;
      }
    });
  }

  function makeLegend(names, top) {
    return {
      data: names,
      textStyle: { color: PALETTE.text },
      top: top === undefined ? 10 : top
    };
  }

  function categoryAxis(labels, fontSize) {
    return {
      type: 'category',
      data: labels,
      axisLine: { lineStyle: { color: PALETTE.border } },
      axisLabel: { color: PALETTE.text, fontSize: fontSize || 13 }
    };
  }

  function valueAxis(name, extra) {
    const base = {
      type: 'value',
      splitLine: { lineStyle: { color: PALETTE.grid } },
      axisLabel: { color: PALETTE.text }
    };
    if (name) {
      base.name = name;
      base.nameTextStyle = { color: PALETTE.text, padding: [0, 0, 10, 0] };
    }
    return Object.assign(base, extra || {});
  }

  function lineSeries(name, values, color, extra) {
    return Object.assign(
      {
        name,
        type: 'line',
        data: values,
        smooth: true,
        lineStyle: { width: 3.5, color },
        itemStyle: { color }
      },
      extra || {}
    );
  }

  function barSeries(name, values, color, extra) {
    const cfg = Object.assign(
      {
        type: 'bar',
        data: values,
        itemStyle: { color }
      },
      extra || {}
    );
    if (name !== null && name !== undefined) {
      cfg.name = name;
    }
    return cfg;
  }

  function toPercent(raw, digits) {
    const n = Number(raw);
    const pct = n <= 1 ? n * 100 : n;
    return digits === undefined ? pct : Number(pct.toFixed(digits));
  }

  function sortByPromptTokens(rows) {
    return [...(rows || [])].sort(
      (a, b) => Number(a.actual_prompt_tokens || a.target || 0) - Number(b.actual_prompt_tokens || b.target || 0)
    );
  }

  function formatContextLabel(tokens) {
    const n = Number(tokens);
    return Number.isFinite(n) && n >= 1024 ? `${Math.round(n / 1024)}K` : String(tokens);
  }

  function createChartRegistry(echartsApi) {
    const chartConfigs = [];
    const chartInstances = new Map();

    function registerChart(domId, option) {
      chartConfigs.push({ domId, option });
      return option;
    }

    function initVisibleCharts() {
      chartConfigs.forEach(({ domId, option }) => {
        const el = document.getElementById(domId);
        if (!el) return;
        if (el.offsetParent !== null) {
          let chart = chartInstances.get(domId);
          if (!chart) {
            chart = echartsApi.init(el);
            chart.setOption(option);
            chartInstances.set(domId, chart);
          } else {
            chart.resize();
          }
        }
      });
    }

    function resizeAll() {
      chartInstances.forEach(c => c.resize());
    }

    function bindTabs() {
      window.addEventListener('resize', resizeAll);
      const tabs = document.querySelectorAll('.nav-tab');
      const sections = document.querySelectorAll('.tab-section');
      tabs.forEach(tab => {
        tab.addEventListener('click', () => {
          tabs.forEach(t => t.classList.remove('active'));
          sections.forEach(s => {
            s.style.display = 'none';
          });
          tab.classList.add('active');
          const targetSec = document.getElementById(tab.dataset.target);
          if (targetSec) {
            targetSec.style.display = 'block';
            requestAnimationFrame(() => {
              initVisibleCharts();
              setTimeout(resizeAll, 60);
            });
          }
        });
      });
    }

    return {
      chartConfigs,
      chartInstances,
      registerChart,
      initVisibleCharts,
      resizeAll,
      bindTabs
    };
  }

  global.QwenChartTheme = {
    PALETTE,
    makeGrid,
    makeTooltip,
    unitAxisTooltip,
    makeLegend,
    categoryAxis,
    valueAxis,
    lineSeries,
    barSeries,
    toPercent,
    sortByPromptTokens,
    formatContextLabel,
    createChartRegistry
  };
})(typeof window !== 'undefined' ? window : globalThis);
