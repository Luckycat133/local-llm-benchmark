// Qwen 3.8 27B Interactive Benchmark Charts Engine (ECharts powered)
document.addEventListener('DOMContentLoaded', () => {
  const data = window.QWEN_DATA;
  if (!data) {
    console.error("QWEN_DATA not loaded!");
    return;
  }

  // Common Theme & Palette for ECharts
  const PALETTE = {
    Bonsai: '#5d4a99',
    Q2: '#8a77b8',
    'Q4 OptiQ': '#8057ce',
    'Q8 MLX': '#c04ba2',
    Studio: '#3b82f6',
    Mini: '#00d2c4',
    bg: 'transparent',
    text: '#95a0c6',
    grid: '#232840',
    accentCyan: '#00d2c4',
    accentPurple: '#8057ce',
    accentAmber: '#f59e0b',
    accentRose: '#f43f5e'
  };

  const commonGrid = {
    top: 50,
    right: 35,
    bottom: 50,
    left: 65,
    containLabel: true
  };

  const chartConfigs = [];
  const chartInstances = new Map();

  function registerChart(domId, option) {
    chartConfigs.push({ domId, option });
    return null;
  }

  function initVisibleCharts() {
    chartConfigs.forEach(({ domId, option }) => {
      const el = document.getElementById(domId);
      if (!el) return;
      if (el.offsetParent !== null) {
        let chart = chartInstances.get(domId);
        if (!chart) {
          chart = echarts.init(el);
          chart.setOption(option);
          chartInstances.set(domId, chart);
        } else {
          chart.resize();
        }
      }
    });
  }

  // Window resize handler
  window.addEventListener('resize', () => {
    chartInstances.forEach(c => c.resize());
  });

  // Tab navigation switching
  const tabs = document.querySelectorAll('.nav-tab');
  const sections = document.querySelectorAll('.tab-section');
  tabs.forEach(tab => {
    tab.addEventListener('click', () => {
      tabs.forEach(t => t.classList.remove('active'));
      sections.forEach(s => s.style.display = 'none');
      tab.classList.add('active');
      const targetId = tab.dataset.target;
      const targetSec = document.getElementById(targetId);
      if (targetSec) {
        targetSec.style.display = 'block';
        requestAnimationFrame(() => {
          initVisibleCharts();
          setTimeout(() => {
            chartInstances.forEach(c => c.resize());
          }, 60);
        });
      }
    });
  });

  // -------------------------------------------------------------
  // TAB 1: QUANTIZATION COMPARISON CHARTS
  // -------------------------------------------------------------
  
  // 1.1 Input Processing Speed (Prefill)
  const speedRecords = data.chart_json.speed;
  const models = ['Bonsai', 'Q2', 'Q4 OptiQ', 'Q8 MLX'];
  const xContexts = [8192, 16384, 32768, 65536];
  const xLabels = ['8K', '16K', '32K', '64K'];

  function buildSeries(metricKey) {
    return models.map(m => {
      const records = speedRecords.filter(r => r.display_model === m);
      const valMap = {};
      records.forEach(r => valMap[r.actual_prompt_tokens] = r[metricKey]);
      const seriesData = xContexts.map(x => {
        const rec = records.find(r => r.actual_prompt_tokens === x);
        const val = valMap[x] !== undefined ? valMap[x] : null;
        return {
          value: val,
          itemStyle: {
            color: PALETTE[m],
            borderColor: PALETTE[m],
            borderWidth: 2,
            opacity: (rec && !rec.independently_valid_output) ? 0.4 : 1
          }
        };
      });

      return {
        name: m,
        type: 'line',
        data: seriesData,
        smooth: 0.15,
        symbolSize: 10,
        lineStyle: {
          width: 3.5,
          type: m === 'Q2' ? 'dashed' : 'solid',
          color: PALETTE[m]
        },
        itemStyle: { color: PALETTE[m] }
      };
    });
  }

  // 1.1 Prefill Speed Chart
  registerChart('chart-quant-prefill', {
    tooltip: {
      trigger: 'axis',
      backgroundColor: '#1c2033',
      borderColor: '#2e3553',
      textStyle: { color: '#f0f3fc' },
      formatter: params => {
        let res = `<strong>上下文长度: ${params[0].name}</strong><br/>`;
        params.forEach(p => {
          res += `<span style="color:${p.color}">●</span> ${p.seriesName}: <b>${p.value !== null ? p.value.toFixed(1) + ' tok/s' : 'N/A'}</b><br/>`;
        });
        return res;
      }
    },
    legend: {
      data: models,
      textStyle: { color: '#95a0c6' },
      top: 10
    },
    grid: commonGrid,
    xAxis: {
      type: 'category',
      data: xLabels,
      axisLine: { lineStyle: { color: '#2e3553' } },
      axisLabel: { color: '#95a0c6', fontSize: 13 }
    },
    yAxis: {
      type: 'value',
      name: 'token / 秒 (越高越好)',
      nameTextStyle: { color: '#95a0c6', padding: [0, 0, 10, 0] },
      splitLine: { lineStyle: { color: PALETTE.grid } },
      axisLabel: { color: '#95a0c6' },
      min: 120,
      max: 320
    },
    series: buildSeries('prefill_tok_s')
  });

  // 1.2 Decode Speed Chart
  registerChart('chart-quant-decode', {
    tooltip: {
      trigger: 'axis',
      backgroundColor: '#1c2033',
      borderColor: '#2e3553',
      textStyle: { color: '#f0f3fc' },
      formatter: params => {
        let res = `<strong>上下文长度: ${params[0].name}</strong><br/>`;
        params.forEach(p => {
          res += `<span style="color:${p.color}">●</span> ${p.seriesName}: <b>${p.value !== null ? p.value.toFixed(1) + ' tok/s' : 'N/A'}</b><br/>`;
        });
        return res;
      }
    },
    legend: {
      data: models,
      textStyle: { color: '#95a0c6' },
      top: 10
    },
    grid: commonGrid,
    xAxis: {
      type: 'category',
      data: xLabels,
      axisLine: { lineStyle: { color: '#2e3553' } },
      axisLabel: { color: '#95a0c6', fontSize: 13 }
    },
    yAxis: {
      type: 'value',
      name: 'token / 秒 (越高越好)',
      nameTextStyle: { color: '#95a0c6', padding: [0, 0, 10, 0] },
      splitLine: { lineStyle: { color: PALETTE.grid } },
      axisLabel: { color: '#95a0c6' },
      min: 10,
      max: 40
    },
    series: buildSeries('decode_tok_s')
  });

  // 1.3 TTFT Latency Chart
  registerChart('chart-quant-ttft', {
    tooltip: {
      trigger: 'axis',
      backgroundColor: '#1c2033',
      borderColor: '#2e3553',
      textStyle: { color: '#f0f3fc' },
      formatter: params => {
        let res = `<strong>上下文长度: ${params[0].name}</strong><br/>`;
        params.forEach(p => {
          res += `<span style="color:${p.color}">●</span> ${p.seriesName}: <b>${p.value !== null ? p.value.toFixed(1) + ' 秒' : 'N/A'}</b><br/>`;
        });
        return res;
      }
    },
    legend: {
      data: models,
      textStyle: { color: '#95a0c6' },
      top: 10
    },
    grid: commonGrid,
    xAxis: {
      type: 'category',
      data: xLabels,
      axisLine: { lineStyle: { color: '#2e3553' } },
      axisLabel: { color: '#95a0c6', fontSize: 13 }
    },
    yAxis: {
      type: 'value',
      name: '首字延迟 / 秒 (越低越好)',
      nameTextStyle: { color: '#95a0c6', padding: [0, 0, 10, 0] },
      splitLine: { lineStyle: { color: PALETTE.grid } },
      axisLabel: { color: '#95a0c6' },
      min: 0,
      max: 500
    },
    series: buildSeries('ttft_seconds')
  });

  // 1.4 Output Integrity & Short Tasks Diagnostics (Heatmap/Bar)
  const diagData = data.chart_json.diagnostics || [];
  registerChart('chart-quant-diagnostics', {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      backgroundColor: '#1c2033',
      borderColor: '#2e3553',
      textStyle: { color: '#f0f3fc' }
    },
    legend: {
      data: ['成功通过 (128行完整)', '格式遗漏/截断', '计算或格式崩溃'],
      textStyle: { color: '#95a0c6' },
      top: 10
    },
    grid: commonGrid,
    xAxis: {
      type: 'category',
      data: ['Bonsai 2-bit', 'Q2', 'Q4 OptiQ', 'Q8 MLX'],
      axisLine: { lineStyle: { color: '#2e3553' } },
      axisLabel: { color: '#95a0c6', fontSize: 13 }
    },
    yAxis: {
      type: 'value',
      name: '测试点通过数 (满分4档)',
      splitLine: { lineStyle: { color: PALETTE.grid } },
      axisLabel: { color: '#95a0c6' },
      max: 4
    },
    series: [
      {
        name: '成功通过 (128行完整)',
        type: 'bar',
        stack: 'total',
        data: [2, 0, 4, 4],
        itemStyle: { color: '#10b981' }
      },
      {
        name: '格式遗漏/截断',
        type: 'bar',
        stack: 'total',
        data: [2, 0, 0, 0],
        itemStyle: { color: '#f59e0b' }
      },
      {
        name: '计算或格式崩溃',
        type: 'bar',
        stack: 'total',
        data: [0, 4, 0, 0],
        itemStyle: { color: '#f43f5e' }
      }
    ]
  });

  // 1.5 MTP Test Status (4 Models)
  registerChart('chart-mtp-status', {
    tooltip: {
      trigger: 'item',
      backgroundColor: '#1c2033',
      borderColor: '#2e3553',
      textStyle: { color: '#f0f3fc' },
      formatter: '{b}: <b>{c}%</b> 接受率'
    },
    grid: commonGrid,
    xAxis: {
      type: 'category',
      data: ['Q4 OptiQ (MTP)', 'Q8 MLX (MTP)'],
      axisLine: { lineStyle: { color: '#2e3553' } },
      axisLabel: { color: '#95a0c6', fontSize: 13 }
    },
    yAxis: {
      type: 'value',
      name: '草稿接受率 (%)',
      max: 100,
      splitLine: { lineStyle: { color: PALETTE.grid } },
      axisLabel: { color: '#95a0c6' }
    },
    series: [
      {
        type: 'bar',
        barWidth: '40%',
        data: [
          { value: 46.9, itemStyle: { color: '#8057ce' } },
          { value: 49.8, itemStyle: { color: '#c04ba2' } }
        ],
        label: {
          show: true,
          position: 'top',
          color: '#fff',
          formatter: '{c}% (收益不足/变慢)'
        }
      }
    ]
  });

  // 1.6 DFlash Cross-Quantization Speedup
  const dflashCross = data.dflash_cross || [];
  registerChart('chart-dflash-cross-speed', {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      backgroundColor: '#1c2033',
      borderColor: '#2e3553',
      textStyle: { color: '#f0f3fc' }
    },
    legend: {
      data: ['原生生成速度 (AR)', 'DFlash 投机生成速度'],
      textStyle: { color: '#95a0c6' },
      top: 10
    },
    grid: commonGrid,
    xAxis: {
      type: 'category',
      data: dflashCross.map(r => r.model),
      axisLine: { lineStyle: { color: '#2e3553' } },
      axisLabel: { color: '#95a0c6', fontSize: 13 }
    },
    yAxis: {
      type: 'value',
      name: 'token / 秒',
      splitLine: { lineStyle: { color: PALETTE.grid } },
      axisLabel: { color: '#95a0c6' }
    },
    series: [
      {
        name: '原生生成速度 (AR)',
        type: 'bar',
        data: dflashCross.map(r => parseFloat(r.ar_decode_tok_s)),
        itemStyle: { color: '#647099' }
      },
      {
        name: 'DFlash 投机生成速度',
        type: 'bar',
        data: dflashCross.map(r => parseFloat(r.dflash_decode_tok_s)),
        itemStyle: { color: '#00d2c4' }
      }
    ]
  });

  // 1.7 DFlash Cross-Quantization Acceptance Rate
  registerChart('chart-dflash-cross-acc', {
    tooltip: {
      trigger: 'item',
      backgroundColor: '#1c2033',
      borderColor: '#2e3553',
      textStyle: { color: '#f0f3fc' },
      formatter: '{b}: <b>{c}%</b> 接受率'
    },
    grid: commonGrid,
    xAxis: {
      type: 'category',
      data: dflashCross.map(r => r.model),
      axisLine: { lineStyle: { color: '#2e3553' } },
      axisLabel: { color: '#95a0c6', fontSize: 13 }
    },
    yAxis: {
      type: 'value',
      name: '草稿接受率 (%)',
      max: 100,
      splitLine: { lineStyle: { color: PALETTE.grid } },
      axisLabel: { color: '#95a0c6' }
    },
    series: [
      {
        type: 'bar',
        barWidth: '45%',
        data: dflashCross.map(r => {
          const raw = parseFloat(r.acceptance_rate);
          const acc = raw <= 1 ? raw * 100 : raw;
          return {
            value: parseFloat(acc.toFixed(1)),
            itemStyle: { color: acc > 70 ? '#10b981' : (acc > 50 ? '#f59e0b' : '#f43f5e') }
          };
        }),
        label: {
          show: true,
          position: 'top',
          color: '#fff',
          formatter: '{c}%'
        }
      }
    ]
  });

  // -------------------------------------------------------------
  // TAB 2: HARDWARE SPLIT (MAC STUDIO VS MAC MINI M5 PRO)
  // -------------------------------------------------------------

  // 2.1 Prefill Speed Across Hardware
  registerChart('chart-hw-prefill', {
    tooltip: {
      trigger: 'axis',
      backgroundColor: '#1c2033',
      borderColor: '#2e3553',
      textStyle: { color: '#f0f3fc' }
    },
    legend: {
      data: ['Mac mini M5 Pro (B512)', 'Mac Studio M2 Ultra (Q4, B256)', 'Mac Studio M2 Ultra (Q8, B256)'],
      textStyle: { color: '#95a0c6' },
      top: 10
    },
    grid: {
      top: 75,
      right: 35,
      bottom: 50,
      left: 65,
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: ['8K', '32K', '64K', '128K', '192K', '256K (极限)'],
      axisLine: { lineStyle: { color: '#2e3553' } },
      axisLabel: { color: '#95a0c6', fontSize: 13 }
    },
    yAxis: {
      type: 'value',
      name: 'Prefill 吞吐 (token/s)',
      splitLine: { lineStyle: { color: PALETTE.grid } },
      axisLabel: { color: '#95a0c6' }
    },
    series: [
      {
        name: 'Mac mini M5 Pro (B512)',
        type: 'line',
        data: [363.4, 287.3, 231.2, 171.7, 133.8, 126.8],
        smooth: true,
        symbolSize: 10,
        lineStyle: { width: 4, color: '#00d2c4' },
        itemStyle: { color: '#00d2c4' },
        markPoint: {
          data: [
            { type: 'max', name: '最高吞吐', label: { formatter: '363.4\n(+68.4%)' } }
          ]
        }
      },
      {
        name: 'Mac Studio M2 Ultra (Q4, B256)',
        type: 'line',
        data: [215.8, 224.4, 168.7, null, null, null],
        smooth: true,
        symbolSize: 8,
        lineStyle: { width: 3, type: 'dashed', color: '#8057ce' },
        itemStyle: { color: '#8057ce' }
      },
      {
        name: 'Mac Studio M2 Ultra (Q8, B256)',
        type: 'line',
        data: [252.1, 217.8, 186.9, null, null, null],
        smooth: true,
        symbolSize: 8,
        lineStyle: { width: 3, type: 'dashed', color: '#c04ba2' },
        itemStyle: { color: '#c04ba2' }
      }
    ]
  });

  // 2.2 Decode Speed Across Hardware
  registerChart('chart-hw-decode', {
    tooltip: {
      trigger: 'axis',
      backgroundColor: '#1c2033',
      borderColor: '#2e3553',
      textStyle: { color: '#f0f3fc' }
    },
    legend: {
      data: ['Mac mini M5 Pro (Q4 DFlash)', 'Mac Studio M2 Ultra (Q4 原生)', 'Mac Studio M2 Ultra (Q8 DFlash)'],
      textStyle: { color: '#95a0c6' },
      top: 10
    },
    grid: {
      top: 75,
      right: 35,
      bottom: 50,
      left: 65,
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: ['8K', '32K', '64K', '128K', '192K', '256K (极限)'],
      axisLine: { lineStyle: { color: '#2e3553' } },
      axisLabel: { color: '#95a0c6', fontSize: 13 }
    },
    yAxis: {
      type: 'value',
      name: 'Decode 速度 (token/s)',
      splitLine: { lineStyle: { color: PALETTE.grid } },
      axisLabel: { color: '#95a0c6' }
    },
    series: [
      {
        name: 'Mac mini M5 Pro (Q4 DFlash)',
        type: 'line',
        data: [30.87, 19.13, 16.11, 12.49, 10.16, 8.12],
        smooth: true,
        symbolSize: 10,
        lineStyle: { width: 4, color: '#00d2c4' },
        itemStyle: { color: '#00d2c4' }
      },
      {
        name: 'Mac Studio M2 Ultra (Q4 原生)',
        type: 'line',
        data: [12.89, 21.78, 15.24, null, null, null],
        smooth: true,
        symbolSize: 8,
        lineStyle: { width: 3, type: 'dashed', color: '#8057ce' },
        itemStyle: { color: '#8057ce' }
      },
      {
        name: 'Mac Studio M2 Ultra (Q8 DFlash)',
        type: 'line',
        data: [41.36, 33.78, 26.70, null, null, null],
        smooth: true,
        symbolSize: 8,
        lineStyle: { width: 3, type: 'dashed', color: '#c04ba2' },
        itemStyle: { color: '#c04ba2' }
      }
    ]
  });

  // 2.3 Mac mini Ultra-Long Context TTFT: Cold vs KV Cache
  registerChart('chart-hw-kv-acceleration', {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      backgroundColor: '#1c2033',
      borderColor: '#2e3553',
      textStyle: { color: '#f0f3fc' },
      formatter: params => {
        let res = `<strong>上下文档位: ${params[0].name}</strong><br/>`;
        params.forEach(p => {
          res += `<span style="color:${p.color}">●</span> ${p.seriesName}: <b>${p.value} 秒</b><br/>`;
        });
        return res;
      }
    },
    legend: {
      data: ['冷启动耗时 (无KV缓存预填)', '热缓存多轮等待 (KV缓存命中>98.7%)'],
      textStyle: { color: '#95a0c6' },
      top: 10
    },
    grid: commonGrid,
    xAxis: {
      type: 'category',
      data: ['128K 档位', '192K 档位', '256K 极限档位'],
      axisLine: { lineStyle: { color: '#2e3553' } },
      axisLabel: { color: '#95a0c6', fontSize: 13 }
    },
    yAxis: {
      type: 'log',
      name: '首字延迟 / 秒 (对数坐标)',
      splitLine: { lineStyle: { color: PALETTE.grid } },
      axisLabel: { color: '#95a0c6' }
    },
    series: [
      {
        name: '冷启动耗时 (无KV缓存预填)',
        type: 'bar',
        data: [763, 1469, 1698],
        itemStyle: { color: '#f43f5e' },
        label: {
          show: true,
          position: 'top',
          color: '#f43f5e',
          formatter: '{c}s (~28.3m)'
        }
      },
      {
        name: '热缓存多轮等待 (KV缓存命中>98.7%)',
        type: 'bar',
        data: [11.81, 17.10, 20.97],
        itemStyle: { color: '#10b981' },
        label: {
          show: true,
          position: 'top',
          color: '#10b981',
          formatter: '{c}s (加速400x)'
        }
      }
    ]
  });

  // -------------------------------------------------------------
  // TAB 3: Q8 COMPREHENSIVE SUITE
  // -------------------------------------------------------------

  // 3.1 Q8 Common Context Speed (Prefill & Decode)
  const q8Speed = data.q8_speed || [];
  registerChart('chart-q8-speed', {
    tooltip: {
      trigger: 'axis',
      backgroundColor: '#1c2033',
      borderColor: '#2e3553',
      textStyle: { color: '#f0f3fc' }
    },
    legend: {
      data: ['Prefill 速度 (tok/s)', 'Decode 速度 (tok/s)', '首 Token 延迟 (s)'],
      textStyle: { color: '#95a0c6' },
      top: 10
    },
    grid: {
      top: 75,
      right: 60,
      bottom: 50,
      left: 65,
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: ['8K', '16K', '32K', '64K'],
      axisLine: { lineStyle: { color: '#2e3553' } },
      axisLabel: { color: '#95a0c6', fontSize: 13 }
    },
    yAxis: [
      {
        type: 'value',
        name: '速度 (tok/s)',
        splitLine: { lineStyle: { color: PALETTE.grid } },
        axisLabel: { color: '#95a0c6' }
      },
      {
        type: 'value',
        name: '延迟 (秒)',
        splitLine: { show: false },
        axisLabel: { color: '#95a0c6' }
      }
    ],
    series: [
      {
        name: 'Prefill 速度 (tok/s)',
        type: 'line',
        data: q8Speed.map(r => parseFloat(r.prefill_tok_s)),
        smooth: true,
        lineStyle: { width: 3.5, color: '#8057ce' },
        itemStyle: { color: '#8057ce' }
      },
      {
        name: 'Decode 速度 (tok/s)',
        type: 'line',
        data: q8Speed.map(r => parseFloat(r.decode_tok_s)),
        smooth: true,
        lineStyle: { width: 3.5, color: '#00d2c4' },
        itemStyle: { color: '#00d2c4' }
      },
      {
        name: '首 Token 延迟 (s)',
        type: 'line',
        yAxisIndex: 1,
        data: q8Speed.map(r => parseFloat(r.ttft_seconds)),
        smooth: true,
        lineStyle: { width: 3, type: 'dashed', color: '#f59e0b' },
        itemStyle: { color: '#f59e0b' }
      }
    ]
  });

  // 3.2 Q8 Context Throughput (Long-Context Scaling)
  registerChart('chart-q8-throughput', {
    tooltip: {
      trigger: 'axis',
      backgroundColor: '#1c2033',
      borderColor: '#2e3553',
      textStyle: { color: '#f0f3fc' }
    },
    grid: commonGrid,
    xAxis: {
      type: 'category',
      data: ['8K', '16K', '32K', '64K'],
      axisLine: { lineStyle: { color: '#2e3553' } },
      axisLabel: { color: '#95a0c6', fontSize: 13 }
    },
    yAxis: {
      type: 'value',
      name: '吞吐衰减 (8K=100%)',
      axisLabel: { formatter: '{value}%', color: '#95a0c6' },
      splitLine: { lineStyle: { color: PALETTE.grid } }
    },
    series: [
      {
        name: 'Prefill 相对吞吐',
        type: 'line',
        data: [100, 96.1, 91.0, 66.6],
        smooth: true,
        lineStyle: { width: 3.5, color: '#8057ce' },
        itemStyle: { color: '#8057ce' }
      },
      {
        name: 'Decode 相对吞吐',
        type: 'line',
        data: [100, 95.7, 93.0, 78.4],
        smooth: true,
        lineStyle: { width: 3.5, color: '#00d2c4' },
        itemStyle: { color: '#00d2c4' }
      }
    ]
  });

  // 3.3 Q8 TTFT Latency Curve
  registerChart('chart-q8-ttft', {
    tooltip: {
      trigger: 'axis',
      backgroundColor: '#1c2033',
      borderColor: '#2e3553',
      textStyle: { color: '#f0f3fc' }
    },
    grid: commonGrid,
    xAxis: {
      type: 'category',
      data: ['8K', '16K', '32K', '64K'],
      axisLine: { lineStyle: { color: '#2e3553' } },
      axisLabel: { color: '#95a0c6', fontSize: 13 }
    },
    yAxis: {
      type: 'value',
      name: '首字等待时间 (秒)',
      splitLine: { lineStyle: { color: PALETTE.grid } },
      axisLabel: { color: '#95a0c6' }
    },
    series: [
      {
        name: '冷输入首 Token 延迟',
        type: 'line',
        data: [33.5, 69.7, 147.1, 402.1],
        smooth: true,
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(245, 158, 11, 0.4)' },
            { offset: 1, color: 'rgba(245, 158, 11, 0.02)' }
          ])
        },
        lineStyle: { width: 3.5, color: '#f59e0b' },
        itemStyle: { color: '#f59e0b' }
      }
    ]
  });

  // 3.4 YaRN Long Context Quality Score
  const yarnRows = data.yarn_quality || [];
  registerChart('chart-q8-yarn', {
    tooltip: {
      trigger: 'axis',
      backgroundColor: '#1c2033',
      borderColor: '#2e3553',
      textStyle: { color: '#f0f3fc' },
      formatter: params => {
        let res = `<strong>上下文档位: ${params[0].name}</strong><br/>`;
        params.forEach(p => {
          res += `<span style="color:${p.color}">●</span> ${p.seriesName}: <b>${p.value} 分</b><br/>`;
        });
        return res;
      }
    },
    legend: {
      data: ['长文本召回总体评分', '前部召回率', '中部召回率', '后部召回率'],
      textStyle: { color: '#95a0c6' },
      top: 10
    },
    grid: {
      top: 75,
      right: 35,
      bottom: 50,
      left: 65,
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: yarnRows.map(r => r.length + ' (' + (r.profile === 'yarn2' ? 'YaRN-2' : 'Native') + ')'),
      axisLine: { lineStyle: { color: '#2e3553' } },
      axisLabel: { color: '#95a0c6', fontSize: 12 }
    },
    yAxis: {
      type: 'value',
      name: '综合评分 / 准确率 (%)',
      max: 100,
      splitLine: { lineStyle: { color: PALETTE.grid } },
      axisLabel: { color: '#95a0c6' }
    },
    series: [
      {
        name: '长文本召回总体评分',
        type: 'line',
        data: yarnRows.map(r => parseFloat(r.overall_score)),
        lineStyle: { width: 4, color: '#10b981' },
        itemStyle: { color: '#10b981' }
      },
      {
        name: '前部召回率',
        type: 'bar',
        data: yarnRows.map(r => parseFloat(r.beginning_percent)),
        itemStyle: { color: 'rgba(59, 130, 246, 0.7)' }
      },
      {
        name: '中部召回率',
        type: 'bar',
        data: yarnRows.map(r => parseFloat(r.middle_percent)),
        itemStyle: { color: 'rgba(128, 87, 206, 0.7)' }
      },
      {
        name: '后部召回率',
        type: 'bar',
        data: yarnRows.map(r => parseFloat(r.end_percent)),
        itemStyle: { color: 'rgba(244, 63, 94, 0.7)' }
      }
    ]
  });

  // 3.5 Q8 MTP Switch Pair (Bar comparison)
  registerChart('chart-q8-mtp-pair', {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      backgroundColor: '#1c2033',
      borderColor: '#2e3553',
      textStyle: { color: '#f0f3fc' }
    },
    legend: {
      data: ['MTP OFF (默认关)', 'MTP ON (开启)'],
      textStyle: { color: '#95a0c6' },
      top: 10
    },
    grid: commonGrid,
    xAxis: {
      type: 'category',
      data: ['Decode 生成速度 (tok/s)', '总整次耗时 (秒)'],
      axisLine: { lineStyle: { color: '#2e3553' } },
      axisLabel: { color: '#95a0c6', fontSize: 13 }
    },
    yAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: PALETTE.grid } },
      axisLabel: { color: '#95a0c6' }
    },
    series: [
      {
        name: 'MTP OFF (默认关)',
        type: 'bar',
        data: [18.34, 108.81],
        itemStyle: { color: '#00d2c4' }
      },
      {
        name: 'MTP ON (开启)',
        type: 'bar',
        data: [16.03, 121.97],
        itemStyle: { color: '#f43f5e' }
      }
    ]
  });

  // 3.6 Q8 DFlash Long-Context Speedup
  const q8Dflash = data.q8_dflash || [];
  registerChart('chart-q8-dflash-long', {
    tooltip: {
      trigger: 'axis',
      backgroundColor: '#1c2033',
      borderColor: '#2e3553',
      textStyle: { color: '#f0f3fc' }
    },
    legend: {
      data: ['原生 Decode 速度', 'DFlash 投机生成速度', '草稿接受率 (%)'],
      textStyle: { color: '#95a0c6' },
      top: 10
    },
    grid: {
      top: 75,
      right: 60,
      bottom: 50,
      left: 65,
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: q8Dflash.map(r => r.target),
      axisLine: { lineStyle: { color: '#2e3553' } },
      axisLabel: { color: '#95a0c6', fontSize: 13 }
    },
    yAxis: [
      {
        type: 'value',
        name: 'token / 秒',
        splitLine: { lineStyle: { color: PALETTE.grid } },
        axisLabel: { color: '#95a0c6' }
      },
      {
        type: 'value',
        name: '接受率 (%)',
        max: 100,
        splitLine: { show: false },
        axisLabel: { color: '#95a0c6' }
      }
    ],
    series: [
      {
        name: '原生 Decode 速度',
        type: 'bar',
        data: q8Dflash.map(r => parseFloat(r.ar_decode_tok_s)),
        itemStyle: { color: '#647099' }
      },
      {
        name: 'DFlash 投机生成速度',
        type: 'bar',
        data: q8Dflash.map(r => parseFloat(r.dflash_decode_tok_s)),
        itemStyle: { color: '#00d2c4' }
      },
      {
        name: '草稿接受率 (%)',
        type: 'line',
        yAxisIndex: 1,
        data: q8Dflash.map(r => {
          const raw = parseFloat(r.acceptance_rate);
          return parseFloat((raw <= 1 ? raw * 100 : raw).toFixed(1));
        }),
        lineStyle: { width: 3.5, color: '#f59e0b' },
        itemStyle: { color: '#f59e0b' }
      }
    ]
  });

  // 3.7 Q8 DFlash Data Table (Memory Overhead & Speedup)
  registerChart('chart-q8-dflash-mem', {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      backgroundColor: '#1c2033',
      borderColor: '#2e3553',
      textStyle: { color: '#f0f3fc' }
    },
    legend: {
      data: ['原生峰值内存 (GiB)', 'DFlash 峰值内存 (GiB)', '额外内存开销 (GiB)'],
      textStyle: { color: '#95a0c6' },
      top: 10
    },
    grid: commonGrid,
    xAxis: {
      type: 'category',
      data: q8Dflash.map(r => r.target),
      axisLine: { lineStyle: { color: '#2e3553' } },
      axisLabel: { color: '#95a0c6', fontSize: 13 }
    },
    yAxis: {
      type: 'value',
      name: 'MLX 峰值内存 / GiB',
      splitLine: { lineStyle: { color: PALETTE.grid } },
      axisLabel: { color: '#95a0c6' }
    },
    series: [
      {
        name: '原生峰值内存 (GiB)',
        type: 'bar',
        data: q8Dflash.map(r => parseFloat(r.ar_peak_memory_gb)),
        itemStyle: { color: '#5d6896' }
      },
      {
        name: 'DFlash 峰值内存 (GiB)',
        type: 'bar',
        data: q8Dflash.map(r => parseFloat(r.dflash_peak_memory_gb)),
        itemStyle: { color: '#8057ce' }
      },
      {
        name: '额外内存开销 (GiB)',
        type: 'line',
        data: q8Dflash.map(r => (parseFloat(r.dflash_peak_memory_gb) - parseFloat(r.ar_peak_memory_gb)).toFixed(2)),
        lineStyle: { width: 3, color: '#f43f5e' },
        itemStyle: { color: '#f43f5e' }
      }
    ]
  });

  // 3.8 Multimodal Overview (Basic & Hard)
  const mmRows = data.multimodal || [];
  const hardMmRows = data.hard_multimodal || [];
  registerChart('chart-q8-multimodal', {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      backgroundColor: '#1c2033',
      borderColor: '#2e3553',
      textStyle: { color: '#f0f3fc' }
    },
    legend: {
      data: ['基础多模态得分', '高难时序/遮挡得分'],
      textStyle: { color: '#95a0c6' },
      top: 10
    },
    grid: {
      top: 75,
      right: 35,
      bottom: 50,
      left: 65,
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: mmRows.map((r, i) => `${r.title} / ${hardMmRows[i] ? hardMmRows[i].title : ''}`),
      axisLine: { lineStyle: { color: '#2e3553' } },
      axisLabel: { color: '#95a0c6', fontSize: 12 }
    },
    yAxis: {
      type: 'value',
      name: '测试得分 (满分100)',
      max: 100,
      splitLine: { lineStyle: { color: PALETTE.grid } },
      axisLabel: { color: '#95a0c6' }
    },
    series: [
      {
        name: '基础多模态得分',
        type: 'bar',
        data: mmRows.map(r => {
          const raw = parseFloat(r.score);
          return parseFloat((raw <= 1 ? raw * 100 : raw).toFixed(0));
        }),
        itemStyle: { color: '#10b981' },
        label: { show: true, position: 'top', color: '#fff', formatter: '{c}分' }
      },
      {
        name: '高难时序/遮挡得分',
        type: 'bar',
        data: hardMmRows.map(r => {
          const raw = parseFloat(r.score);
          return parseFloat((raw <= 1 ? raw * 100 : raw).toFixed(0));
        }),
        itemStyle: { color: '#f59e0b' },
        label: { show: true, position: 'top', color: '#fff', formatter: '{c}分' }
      }
    ]
  });

  // 3.9 Native Video Understanding (video_url direct transport)
  const videoRows = data.native_video || [];
  registerChart('chart-q8-video', {
    tooltip: {
      trigger: 'item',
      backgroundColor: '#1c2033',
      borderColor: '#2e3553',
      textStyle: { color: '#f0f3fc' }
    },
    grid: {
      top: 60,
      right: 35,
      bottom: 50,
      left: 65,
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: videoRows.map(r => r.title),
      axisLine: { lineStyle: { color: '#2e3553' } },
      axisLabel: { color: '#95a0c6', fontSize: 13 }
    },
    yAxis: {
      type: 'value',
      name: '理解得分 (满分100)',
      max: 100,
      splitLine: { lineStyle: { color: PALETTE.grid } },
      axisLabel: { color: '#95a0c6' }
    },
    series: [
      {
        type: 'bar',
        barWidth: '40%',
        data: videoRows.map(r => {
          const raw = parseFloat(r.score);
          const val = parseFloat((raw <= 1 ? raw * 100 : raw).toFixed(0));
          const isPassed = r.passed && r.passed.toString().toLowerCase() === 'true';
          return {
            value: val,
            itemStyle: { color: isPassed ? '#10b981' : '#f59e0b' }
          };
        }),
        label: {
          show: true,
          position: 'top',
          color: '#fff',
          formatter: '{c}分'
        }
      }
    ]
  });

  // 3.10 Frontend Agent Scores (7 Projects)
  const agentRows = data.frontend_scores || [];
  registerChart('chart-q8-agent', {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      backgroundColor: '#1c2033',
      borderColor: '#2e3553',
      textStyle: { color: '#f0f3fc' }
    },
    legend: {
      data: ['视觉评分 / 10', '整题耗时 (分钟)'],
      textStyle: { color: '#95a0c6' },
      top: 10
    },
    grid: {
      top: 50,
      right: 50,
      bottom: 60,
      left: 100,
      containLabel: true
    },
    xAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: PALETTE.grid } },
      axisLabel: { color: '#95a0c6' }
    },
    yAxis: {
      type: 'category',
      data: agentRows.map(r => r['\ufeff项目'] || r['项目']),
      axisLine: { lineStyle: { color: '#2e3553' } },
      axisLabel: { color: '#f0f3fc', fontSize: 13 }
    },
    series: [
      {
        name: '视觉评分 / 10',
        type: 'bar',
        data: agentRows.map(r => parseFloat(r['视觉分'])),
        itemStyle: { color: '#8057ce' }
      },
      {
        name: '整题耗时 (分钟)',
        type: 'bar',
        data: agentRows.map(r => (parseFloat(r['墙钟秒']) / 60).toFixed(1)),
        itemStyle: { color: '#3b82f6' }
      }
    ]
  });

  // Initial rendering of the visible tab
  initVisibleCharts();
  console.log("Initialized all 20 dynamic interactive charts successfully!");
});
