// Qwen 3.8 27B Interactive Benchmark Charts Engine (Data-driven ECharts Controller)
document.addEventListener('DOMContentLoaded', () => {
  const data = window.QWEN_DATA;
  const theme = window.QwenChartTheme;
  if (!data || !theme) {
    console.error('QWEN_DATA or QwenChartTheme not loaded!');
    return;
  }

  const {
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
  } = theme;

  const registry = createChartRegistry(echarts);
  const { registerChart, initVisibleCharts, bindTabs } = registry;
  bindTabs();

  const commonGrid = makeGrid();
  const legendGrid = makeGrid({ top: 75 });
  const dualAxisGrid = makeGrid({ top: 75, right: 60 });

  // =============================================================
  // TAB 1: QUANTIZATION COMPARISON CHARTS (7 charts)
  // =============================================================
  const speedRecords = (data.chart_json && data.chart_json.speed) || [];
  const models = ['Bonsai', 'Q2', 'Q4 OptiQ', 'Q8 MLX'];
  const xContexts = [8192, 16384, 32768, 65536];
  const xLabels = xContexts.map(formatContextLabel);

  function buildQuantSeries(metricKey) {
    return models.map(m => {
      const records = speedRecords.filter(r => r.display_model === m);
      const byPrompt = new Map(records.map(r => [Number(r.actual_prompt_tokens), r]));
      const seriesData = xContexts.map(x => {
        const rec = byPrompt.get(x);
        return {
          value: rec && rec[metricKey] !== undefined ? Number(rec[metricKey]) : null,
          itemStyle: {
            color: PALETTE[m],
            borderColor: PALETTE[m],
            borderWidth: 2,
            opacity: rec && !rec.independently_valid_output ? 0.4 : 1
          }
        };
      });
      return lineSeries(m, seriesData, PALETTE[m], {
        smooth: 0.15,
        symbolSize: 10,
        lineStyle: { width: 3.5, type: m === 'Q2' ? 'dashed' : 'solid', color: PALETTE[m] }
      });
    });
  }

  registerChart('chart-quant-prefill', {
    tooltip: unitAxisTooltip('上下文长度', ' tok/s', 1),
    legend: makeLegend(models),
    grid: commonGrid,
    xAxis: categoryAxis(xLabels),
    yAxis: valueAxis('token / 秒 (越高越好)', { min: 120, max: 320 }),
    series: buildQuantSeries('prefill_tok_s')
  });

  registerChart('chart-quant-decode', {
    tooltip: unitAxisTooltip('上下文长度', ' tok/s', 1),
    legend: makeLegend(models),
    grid: commonGrid,
    xAxis: categoryAxis(xLabels),
    yAxis: valueAxis('token / 秒 (越高越好)', { min: 10, max: 40 }),
    series: buildQuantSeries('decode_tok_s')
  });

  registerChart('chart-quant-ttft', {
    tooltip: unitAxisTooltip('上下文长度', ' 秒', 1),
    legend: makeLegend(models),
    grid: commonGrid,
    xAxis: categoryAxis(xLabels),
    yAxis: valueAxis('首字延迟 / 秒 (越低越好)', { min: 0, max: 500 }),
    series: buildQuantSeries('ttft_seconds')
  });

  // Derive 4-point output integrity counts directly from speedRecords instead of hardcoded constants
  const passCounts = [];
  const partialCounts = [];
  const crashCounts = [];
  models.forEach(m => {
    const recs = speedRecords.filter(r => r.display_model === m);
    const passed = recs.filter(r => Boolean(r.independently_valid_output)).length;
    const failed = recs.length - passed;
    passCounts.push(passed);
    partialCounts.push(passed > 0 ? failed : 0);
    crashCounts.push(passed === 0 ? failed : 0);
  });

  registerChart('chart-quant-diagnostics', {
    tooltip: makeTooltip('axis', { axisPointer: { type: 'shadow' } }),
    legend: makeLegend(['成功通过 (128行完整)', '格式遗漏/截断', '计算或格式崩溃']),
    grid: commonGrid,
    xAxis: categoryAxis(['Bonsai 2-bit', 'Q2', 'Q4 OptiQ', 'Q8 MLX']),
    yAxis: valueAxis('测试点通过数 (满分4档)', { max: 4 }),
    series: [
      barSeries('成功通过 (128行完整)', passCounts, PALETTE.accentGreen, { stack: 'total' }),
      barSeries('格式遗漏/截断', partialCounts, PALETTE.accentAmber, { stack: 'total' }),
      barSeries('计算或格式崩溃', crashCounts, PALETTE.accentRose, { stack: 'total' })
    ]
  });

  const mtpByModel = (data.chart_json && data.chart_json.mtp) || {};
  const mtpEntries = [
    { key: 'Q4 OptiQ', label: 'Q4 OptiQ (MTP)', color: PALETTE['Q4 OptiQ'] },
    { key: 'Q8 MLX', label: 'Q8 MLX (MTP)', color: PALETTE['Q8 MLX'] }
  ].map(item => {
    const rec = mtpByModel[item.key] || {};
    const rate = rec.drafts_attempted
      ? Number(((Number(rec.actual_drafts_accepted) / Number(rec.drafts_attempted)) * 100).toFixed(1))
      : 0;
    return { label: item.label, value: rate, itemStyle: { color: item.color } };
  });

  registerChart('chart-mtp-status', {
    tooltip: makeTooltip('item', { formatter: '{b}: <b>{c}%</b> 接受率' }),
    grid: commonGrid,
    xAxis: categoryAxis(mtpEntries.map(e => e.label)),
    yAxis: valueAxis('草稿接受率 (%)', { max: 100 }),
    series: [
      barSeries(null, mtpEntries, PALETTE.accentPurple, {
        barWidth: '40%',
        label: { show: true, position: 'top', color: '#fff', formatter: '{c}% (收益不足/变慢)' }
      })
    ]
  });

  const dflashCross = data.dflash_cross || [];
  registerChart('chart-dflash-cross-speed', {
    tooltip: makeTooltip('axis', { axisPointer: { type: 'shadow' } }),
    legend: makeLegend(['原生生成速度 (AR)', 'DFlash 投机生成速度']),
    grid: commonGrid,
    xAxis: categoryAxis(dflashCross.map(r => r.model)),
    yAxis: valueAxis('token / 秒'),
    series: [
      barSeries('原生生成速度 (AR)', dflashCross.map(r => Number(r.ar_decode_tok_s)), PALETTE.slate),
      barSeries('DFlash 投机生成速度', dflashCross.map(r => Number(r.dflash_decode_tok_s)), PALETTE.accentCyan)
    ]
  });

  registerChart('chart-dflash-cross-acc', {
    tooltip: makeTooltip('item', { formatter: '{b}: <b>{c}%</b> 接受率' }),
    grid: commonGrid,
    xAxis: categoryAxis(dflashCross.map(r => r.model)),
    yAxis: valueAxis('草稿接受率 (%)', { max: 100 }),
    series: [
      barSeries(
        null,
        dflashCross.map(r => {
          const acc = toPercent(r.acceptance_rate, 1);
          const color = acc > 70 ? PALETTE.accentGreen : acc > 50 ? PALETTE.accentAmber : PALETTE.accentRose;
          return { value: acc, itemStyle: { color } };
        }),
        PALETTE.accentGreen,
        {
          barWidth: '45%',
          label: { show: true, position: 'top', color: '#fff', formatter: '{c}%' }
        }
      )
    ]
  });

  // =============================================================
  // TAB 2: HARDWARE SPLIT — MAC STUDIO VS MAC MINI M5 PRO (3 charts)
  // =============================================================
  const miniInfo = data.mac_mini || {};
  const overlapTiers = miniInfo.cross_validation_overlapping_tiers || [];
  const ultraTiers = miniInfo.supplementary_ultra_long_context_tiers || [];
  const hwLabels = [
    ...overlapTiers.map(t => t.context_tier),
    ...ultraTiers.map(t => (t.context_tier === '256K_near_limit' ? '256K (极限)' : t.context_tier))
  ];
  const miniPrefill = [
    ...overlapTiers.map(t => Number(t.production_measured_q4_dflash.prefill_tok_s)),
    ...ultraTiers.map(t => Number(t.prefill_tok_s))
  ];
  const studioQ4Prefill = [
    ...overlapTiers.map(t => Number(t.historical_benchmark_q4_optiq.prefill_tok_s.toFixed(1))),
    ...ultraTiers.map(() => null)
  ];
  const studioQ8Prefill = [
    ...overlapTiers.map(t => Number(t.historical_benchmark_q8_dflash.prefill_tok_s.toFixed(1))),
    ...ultraTiers.map(() => null)
  ];
  const prefillGainPct =
    overlapTiers.length > 0
      ? (
          ((overlapTiers[0].production_measured_q4_dflash.prefill_tok_s /
            overlapTiers[0].historical_benchmark_q4_optiq.prefill_tok_s) -
            1) *
          100
        ).toFixed(1)
      : '68.4';

  registerChart('chart-hw-prefill', {
    tooltip: makeTooltip('axis'),
    legend: makeLegend([
      'Mac mini M5 Pro (B512)',
      'Mac Studio M2 Ultra (Q4, B256)',
      'Mac Studio M2 Ultra (Q8, B256)'
    ]),
    grid: legendGrid,
    xAxis: categoryAxis(hwLabels),
    yAxis: valueAxis('Prefill 吞吐 (token/s)'),
    series: [
      lineSeries('Mac mini M5 Pro (B512)', miniPrefill, PALETTE.accentCyan, {
        symbolSize: 10,
        lineStyle: { width: 4, color: PALETTE.accentCyan },
        markPoint: {
          data: [{ type: 'max', name: '最高吞吐', label: { formatter: `${miniPrefill[0]}\n(+${prefillGainPct}%)` } }]
        }
      }),
      lineSeries('Mac Studio M2 Ultra (Q4, B256)', studioQ4Prefill, PALETTE['Q4 OptiQ'], {
        symbolSize: 8,
        lineStyle: { width: 3, type: 'dashed', color: PALETTE['Q4 OptiQ'] }
      }),
      lineSeries('Mac Studio M2 Ultra (Q8, B256)', studioQ8Prefill, PALETTE['Q8 MLX'], {
        symbolSize: 8,
        lineStyle: { width: 3, type: 'dashed', color: PALETTE['Q8 MLX'] }
      })
    ]
  });

  const miniDecode = [
    ...overlapTiers.map(t => Number(t.production_measured_q4_dflash.decode_tok_s)),
    ...ultraTiers.map(t => Number(t.decode_tok_s))
  ];
  const studioQ4Decode = [
    ...overlapTiers.map(t => Number(t.historical_benchmark_q4_optiq.decode_tok_s)),
    ...ultraTiers.map(() => null)
  ];
  const studioQ8Decode = [
    ...overlapTiers.map(t => Number(t.historical_benchmark_q8_dflash.decode_tok_s)),
    ...ultraTiers.map(() => null)
  ];

  registerChart('chart-hw-decode', {
    tooltip: makeTooltip('axis'),
    legend: makeLegend([
      'Mac mini M5 Pro (Q4 DFlash)',
      'Mac Studio M2 Ultra (Q4 原生)',
      'Mac Studio M2 Ultra (Q8 DFlash)'
    ]),
    grid: legendGrid,
    xAxis: categoryAxis(hwLabels),
    yAxis: valueAxis('Decode 速度 (token/s)'),
    series: [
      lineSeries('Mac mini M5 Pro (Q4 DFlash)', miniDecode, PALETTE.accentCyan, {
        symbolSize: 10,
        lineStyle: { width: 4, color: PALETTE.accentCyan }
      }),
      lineSeries('Mac Studio M2 Ultra (Q4 原生)', studioQ4Decode, PALETTE['Q4 OptiQ'], {
        symbolSize: 8,
        lineStyle: { width: 3, type: 'dashed', color: PALETTE['Q4 OptiQ'] }
      }),
      lineSeries('Mac Studio M2 Ultra (Q8 DFlash)', studioQ8Decode, PALETTE['Q8 MLX'], {
        symbolSize: 8,
        lineStyle: { width: 3, type: 'dashed', color: PALETTE['Q8 MLX'] }
      })
    ]
  });

  const ultraLabels = ultraTiers.map(t =>
    t.context_tier === '256K_near_limit' ? '256K 极限档位' : `${t.context_tier} 档位`
  );
  registerChart('chart-hw-kv-acceleration', {
    tooltip: makeTooltip('axis', {
      axisPointer: { type: 'shadow' },
      formatter: params => {
        let res = `<strong>上下文档位: ${params[0].name}</strong><br/>`;
        params.forEach(p => {
          res += `<span style="color:${p.color}">●</span> ${p.seriesName}: <b>${p.value} 秒</b><br/>`;
        });
        return res;
      }
    }),
    legend: makeLegend(['冷启动耗时 (无KV缓存预填)', '热缓存多轮等待 (KV缓存命中>98.7%)']),
    grid: commonGrid,
    xAxis: categoryAxis(ultraLabels),
    yAxis: valueAxis('首字延迟 / 秒 (对数坐标)', { type: 'log' }),
    series: [
      barSeries(
        '冷启动耗时 (无KV缓存预填)',
        ultraTiers.map(t => Math.round(Number(t.ttft_seconds_cold))),
        PALETTE.accentRose,
        { label: { show: true, position: 'top', color: PALETTE.accentRose, formatter: '{c}s (~28.3m)' } }
      ),
      barSeries(
        '热缓存多轮等待 (KV缓存命中>98.7%)',
        ultraTiers.map(t => Number(t.ttft_seconds_warm_cache_mean)),
        PALETTE.accentGreen,
        { label: { show: true, position: 'top', color: PALETTE.accentGreen, formatter: '{c}s (加速400x)' } }
      )
    ]
  });

  // =============================================================
  // TAB 3: Q8 COMPREHENSIVE SUITE (10 charts)
  // =============================================================
  // Fix: sort q8_speed ascending by actual_prompt_tokens so [8K, 16K, 32K, 64K] align accurately!
  const q8Speed = sortByPromptTokens(data.q8_speed || []);
  const q8Labels = q8Speed.map(r => formatContextLabel(r.actual_prompt_tokens));
  const basePrefill = q8Speed.length ? Number(q8Speed[0].prefill_tok_s) : 1;
  const baseDecode = q8Speed.length ? Number(q8Speed[0].decode_tok_s) : 1;

  registerChart('chart-q8-speed', {
    tooltip: makeTooltip('axis'),
    legend: makeLegend(['Prefill 速度 (tok/s)', 'Decode 速度 (tok/s)', '首 Token 延迟 (s)']),
    grid: dualAxisGrid,
    xAxis: categoryAxis(q8Labels),
    yAxis: [
      valueAxis('速度 (tok/s)'),
      valueAxis('延迟 (秒)', { splitLine: { show: false } })
    ],
    series: [
      lineSeries('Prefill 速度 (tok/s)', q8Speed.map(r => Number(r.prefill_tok_s)), PALETTE.accentPurple),
      lineSeries('Decode 速度 (tok/s)', q8Speed.map(r => Number(r.decode_tok_s)), PALETTE.accentCyan),
      lineSeries('首 Token 延迟 (s)', q8Speed.map(r => Number(r.ttft_seconds)), PALETTE.accentAmber, {
        yAxisIndex: 1,
        lineStyle: { width: 3, type: 'dashed', color: PALETTE.accentAmber }
      })
    ]
  });

  registerChart('chart-q8-throughput', {
    tooltip: makeTooltip('axis'),
    grid: commonGrid,
    xAxis: categoryAxis(q8Labels),
    yAxis: valueAxis('吞吐衰减 (8K=100%)', { axisLabel: { formatter: '{value}%', color: PALETTE.text } }),
    series: [
      lineSeries(
        'Prefill 相对吞吐',
        q8Speed.map(r => Number(((Number(r.prefill_tok_s) / basePrefill) * 100).toFixed(1))),
        PALETTE.accentPurple
      ),
      lineSeries(
        'Decode 相对吞吐',
        q8Speed.map(r => Number(((Number(r.decode_tok_s) / baseDecode) * 100).toFixed(1))),
        PALETTE.accentCyan
      )
    ]
  });

  registerChart('chart-q8-ttft', {
    tooltip: makeTooltip('axis'),
    grid: commonGrid,
    xAxis: categoryAxis(q8Labels),
    yAxis: valueAxis('首字等待时间 (秒)'),
    series: [
      lineSeries(
        '冷输入首 Token 延迟',
        q8Speed.map(r => Number(Number(r.ttft_seconds).toFixed(1))),
        PALETTE.accentAmber,
        {
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: 'rgba(245, 158, 11, 0.4)' },
              { offset: 1, color: 'rgba(245, 158, 11, 0.02)' }
            ])
          }
        }
      )
    ]
  });

  const yarnRows = data.yarn_quality || [];
  registerChart('chart-q8-yarn', {
    tooltip: unitAxisTooltip('上下文档位', ' 分', 1),
    legend: makeLegend(['长文本召回总体评分', '前部召回率', '中部召回率', '后部召回率']),
    grid: legendGrid,
    xAxis: categoryAxis(
      yarnRows.map(r => `${r.length} (${r.profile === 'yarn2' ? 'YaRN-2' : 'Native'})`),
      12
    ),
    yAxis: valueAxis('综合评分 / 准确率 (%)', { max: 100 }),
    series: [
      lineSeries('长文本召回总体评分', yarnRows.map(r => Number(r.overall_score)), PALETTE.accentGreen, {
        smooth: false,
        lineStyle: { width: 4, color: PALETTE.accentGreen }
      }),
      barSeries('前部召回率', yarnRows.map(r => Number(r.beginning_percent)), 'rgba(59, 130, 246, 0.7)'),
      barSeries('中部召回率', yarnRows.map(r => Number(r.middle_percent)), 'rgba(128, 87, 206, 0.7)'),
      barSeries('后部召回率', yarnRows.map(r => Number(r.end_percent)), 'rgba(244, 63, 94, 0.7)')
    ]
  });

  const q8MtpRows = data.q8_mtp || [];
  const mtpOff = q8MtpRows.find(r => String(r.mtp_depth) === '0') || {};
  const mtpOn = q8MtpRows.find(r => String(r.mtp_depth) === '1') || {};
  registerChart('chart-q8-mtp-pair', {
    tooltip: makeTooltip('axis', { axisPointer: { type: 'shadow' } }),
    legend: makeLegend(['MTP OFF (默认关)', 'MTP ON (开启)']),
    grid: commonGrid,
    xAxis: categoryAxis(['Decode 生成速度 (tok/s)', '总整次耗时 (秒)']),
    yAxis: valueAxis(''),
    series: [
      barSeries(
        'MTP OFF (默认关)',
        [Number(Number(mtpOff.decode_tok_s || 0).toFixed(2)), Number(Number(mtpOff.wall_seconds || 0).toFixed(2))],
        PALETTE.accentCyan
      ),
      barSeries(
        'MTP ON (开启)',
        [Number(Number(mtpOn.decode_tok_s || 0).toFixed(2)), Number(Number(mtpOn.wall_seconds || 0).toFixed(2))],
        PALETTE.accentRose
      )
    ]
  });

  const q8Dflash = sortByPromptTokens(data.q8_dflash || []);
  registerChart('chart-q8-dflash-long', {
    tooltip: makeTooltip('axis'),
    legend: makeLegend(['原生 Decode 速度', 'DFlash 投机生成速度', '草稿接受率 (%)']),
    grid: dualAxisGrid,
    xAxis: categoryAxis(q8Dflash.map(r => formatContextLabel(r.target))),
    yAxis: [
      valueAxis('token / 秒'),
      valueAxis('接受率 (%)', { max: 100, splitLine: { show: false } })
    ],
    series: [
      barSeries('原生 Decode 速度', q8Dflash.map(r => Number(r.ar_decode_tok_s)), PALETTE.slate),
      barSeries('DFlash 投机生成速度', q8Dflash.map(r => Number(r.dflash_decode_tok_s)), PALETTE.accentCyan),
      lineSeries('草稿接受率 (%)', q8Dflash.map(r => toPercent(r.acceptance_rate, 1)), PALETTE.accentAmber, {
        smooth: false,
        yAxisIndex: 1
      })
    ]
  });

  registerChart('chart-q8-dflash-mem', {
    tooltip: makeTooltip('axis', { axisPointer: { type: 'shadow' } }),
    legend: makeLegend(['原生峰值内存 (GiB)', 'DFlash 峰值内存 (GiB)', '额外内存开销 (GiB)']),
    grid: commonGrid,
    xAxis: categoryAxis(q8Dflash.map(r => formatContextLabel(r.target))),
    yAxis: valueAxis('MLX 峰值内存 / GiB'),
    series: [
      barSeries('原生峰值内存 (GiB)', q8Dflash.map(r => Number(r.ar_peak_memory_gb)), PALETTE.slateDark),
      barSeries('DFlash 峰值内存 (GiB)', q8Dflash.map(r => Number(r.dflash_peak_memory_gb)), PALETTE.accentPurple),
      lineSeries(
        '额外内存开销 (GiB)',
        q8Dflash.map(r => Number((Number(r.dflash_peak_memory_gb) - Number(r.ar_peak_memory_gb)).toFixed(2))),
        PALETTE.accentRose,
        { smooth: false, lineStyle: { width: 3, color: PALETTE.accentRose } }
      )
    ]
  });

  const mmRows = data.multimodal || [];
  const hardMmRows = data.hard_multimodal || [];
  registerChart('chart-q8-multimodal', {
    tooltip: makeTooltip('axis', { axisPointer: { type: 'shadow' } }),
    legend: makeLegend(['基础多模态得分', '高难时序/遮挡得分']),
    grid: legendGrid,
    xAxis: categoryAxis(
      mmRows.map((r, i) => `${r.title} / ${hardMmRows[i] ? hardMmRows[i].title : ''}`),
      12
    ),
    yAxis: valueAxis('测试得分 (满分100)', { max: 100 }),
    series: [
      barSeries('基础多模态得分', mmRows.map(r => toPercent(r.score, 0)), PALETTE.accentGreen, {
        label: { show: true, position: 'top', color: '#fff', formatter: '{c}分' }
      }),
      barSeries('高难时序/遮挡得分', hardMmRows.map(r => toPercent(r.score, 0)), PALETTE.accentAmber, {
        label: { show: true, position: 'top', color: '#fff', formatter: '{c}分' }
      })
    ]
  });

  const videoRows = data.native_video || [];
  registerChart('chart-q8-video', {
    tooltip: makeTooltip('item'),
    grid: makeGrid({ top: 60 }),
    xAxis: categoryAxis(videoRows.map(r => r.title)),
    yAxis: valueAxis('理解得分 (满分100)', { max: 100 }),
    series: [
      barSeries(
        null,
        videoRows.map(r => {
          const isPassed = r.passed && String(r.passed).toLowerCase() === 'true';
          return {
            value: toPercent(r.score, 0),
            itemStyle: { color: isPassed ? PALETTE.accentGreen : PALETTE.accentAmber }
          };
        }),
        PALETTE.accentGreen,
        {
          barWidth: '40%',
          label: { show: true, position: 'top', color: '#fff', formatter: '{c}分' }
        }
      )
    ]
  });

  const agentRows = data.frontend_scores || [];
  registerChart('chart-q8-agent', {
    tooltip: makeTooltip('axis', { axisPointer: { type: 'shadow' } }),
    legend: makeLegend(['视觉评分 / 10', '整题耗时 (分钟)']),
    grid: makeGrid({ top: 50, right: 50, bottom: 60, left: 100 }),
    xAxis: valueAxis(''),
    yAxis: {
      type: 'category',
      data: agentRows.map(r => r['\ufeff项目'] || r['项目']),
      axisLine: { lineStyle: { color: PALETTE.border } },
      axisLabel: { color: PALETTE.textBright, fontSize: 13 }
    },
    series: [
      barSeries('视觉评分 / 10', agentRows.map(r => Number(r['视觉分'])), PALETTE.accentPurple),
      barSeries(
        '整题耗时 (分钟)',
        agentRows.map(r => Number((Number(r['墙钟秒']) / 60).toFixed(1))),
        PALETTE.accentBlue
      )
    ]
  });

  initVisibleCharts();
});
