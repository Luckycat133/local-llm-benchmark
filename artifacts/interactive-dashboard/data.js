window.BENCHMARK_DATA = {
  context: [
    { tokens: 1077, prefill: 262.552, decode: 19.609, ttft: 61.64, swap: 0.73, free: 12 },
    { tokens: 8092, prefill: 253.411, decode: 21.381, ttft: 39.969, swap: 0.73, free: 13 },
    { tokens: 32096, prefill: 158.242, decode: 19.203, ttft: 210.834, swap: 0.73, free: 13 },
    { tokens: 64094, prefill: 101.781, decode: 18.157, ttft: 638.209, swap: 0.73, free: 13 },
    { tokens: 127968, prefill: 57.996, decode: 15.026, ttft: 2216.212, swap: 6.318, free: 5 },
    { tokens: 191920, prefill: 45.617, decode: 14.487, ttft: 4217.394, swap: 9.328, free: 4 },
    { tokens: 255873, prefill: 40.896, decode: 13.41, ttft: 6266.845, swap: 11.695, free: 6 }
  ],
  agent: [
    { task: "修复失败的边界测试", short: "边界 Bug", why: "定位缺陷并做最小安全修复", preview: 148.061, v0731: 130.508 },
    { task: "新增 POST /notes 接口", short: "REST 接口", why: "理解输入约束，并保证旧接口不回归", preview: 210.67, v0731: 136.147 },
    { task: "修复跨三层的布尔值流", short: "跨文件流程", why: "沿配置、模型、服务追踪根因", preview: 124.098, v0731: 244.194 },
    { task: "用参数化查询修复 SQL 注入", short: "SQL 注入", why: "判断安全修复是否真正正确", preview: 104.827, v0731: 130.643 },
    { task: "大仓库新增发票税费", short: "大型仓库", why: "在 820KB 干扰资料中跨文件改动并保持兼容", preview: 897.619, v0731: 393.472 }
  ],
  versions: [
    { id: "preview", name: "Preview 本地 Q8", short: "Preview", color: "#55d6be" },
    { id: "cloud", name: "云端 Flash", short: "云端", color: "#ff9c66" },
    { id: "v0731", name: "0731 本地 Q8", short: "0731", color: "#9d8cff" }
  ],
  frontend: {
    ocean: {
      name: "Three.js 海洋",
      prompt: "用three.js+html生成海洋风景画，越真实越好。",
      versions: {
        preview: { time: 1192, output: 18718, functional: 100, visual: 4.0, note: "可运行且自适应，但海面真实感和构图重点较弱。", demo: "demos/ocean-preview/standalone.html", desktop: "../video-materials/stills/preview-local-q8/01-threejs-ocean-desktop-1440x900.png", mobile: "../video-materials/stills/preview-local-q8/01-threejs-ocean-mobile-390x844.png" },
        cloud: { time: 1983, output: 184101, functional: 80, visual: 8.3, note: "水面高光、雾化和参数面板完整；功能扣分来自 Canvas 检测误判。", demo: "demos/ocean-cloud/standalone.html", desktop: "../video-materials/stills/cloud-flash/01-threejs-ocean-desktop-1440x900.png", mobile: "../video-materials/stills/cloud-flash/01-threejs-ocean-mobile-390x844.png" },
        v0731: { time: null, output: null, functional: null, visual: 8.8, measuredSegment: { time: 2739, output: 50953, energyWh: 93.59844 }, note: "写实程度最高，海面、天空和光照层次完整。", demo: "demos/ocean-0731/standalone.html", desktop: "../video-materials/stills/0731-local-q8/01-threejs-ocean-desktop-1440x900.png", mobile: null }
      }
    },
    product: {
      name: "无线耳机落地页",
      prompt: "请制作一个高级感的无线耳机产品落地页，包含响应式布局、滚动动效、颜色切换、产品亮点和清晰的购买区域，并确保桌面端与手机端都能正常使用。",
      versions: {
        preview: { time: 1105, output: 16497, functional: 100, visual: 8.5, note: "层级、留白和响应式布局完整，成品稳定。", demo: "demos/product-preview/standalone.html", desktop: "../video-materials/stills/preview-local-q8/02-product-landing-desktop-1440x900.png", mobile: "../video-materials/stills/preview-local-q8/02-product-landing-mobile-390x844.png" },
        cloud: { time: 381, output: 54787, functional: 100, visual: 5.8, note: "视觉语言成熟，但移动菜单默认展开并遮挡首屏。", demo: "demos/product-cloud/standalone.html", desktop: "../video-materials/stills/cloud-flash/02-product-landing-desktop-1440x900.png", mobile: "../video-materials/stills/cloud-flash/02-product-landing-mobile-390x844.png" },
        v0731: { time: 2669, output: 48045, functional: 100, visual: 8.4, note: "功能 12/12，桌面与手机布局完整，视觉完成度高。", demo: "demos/product-0731/standalone.html", desktop: "../video-materials/stills/0731-local-q8/desktop-initial-1440x900.png", mobile: "../video-materials/stills/0731-local-q8/mobile-initial-390x844.png" }
      }
    },
    dashboard: {
      name: "能源监控仪表盘",
      prompt: "请制作一个现代深色能源监控仪表盘，包含实时风格图表、关键指标卡、设备状态、告警列表和响应式手机端布局，并提供清晰的交互反馈。",
      versions: {
        preview: { time: 1155, output: 14758, functional: 100, visual: 8.7, note: "信息密度高、图表清楚，移动端收敛合理。", demo: "demos/dashboard-preview/standalone.html", desktop: "../video-materials/stills/preview-local-q8/03-energy-dashboard-desktop-1440x900.png", mobile: "../video-materials/stills/preview-local-q8/03-energy-dashboard-mobile-390x844.png" },
        cloud: { time: 661, output: 72758, functional: 100, visual: 9.2, note: "三版中信息架构和细节最成熟，手机端密度也最好。", demo: "demos/dashboard-cloud/standalone.html", desktop: "../video-materials/stills/cloud-flash/03-energy-dashboard-desktop-1440x900.png", mobile: "../video-materials/stills/cloud-flash/03-energy-dashboard-mobile-390x844.png" },
        v0731: { time: 4019, output: 68848, functional: 100, visual: 8.7, note: "完成度高、图表清楚；手机端留白稍多。", demo: "demos/dashboard-0731/standalone.html", desktop: "../video-materials/stills/0731-local-q8/03-energy-dashboard-desktop-1440x900.png", mobile: "../video-materials/stills/0731-local-q8/03-energy-dashboard-mobile-390x844.png" }
      }
    }
  },
  aggregateCosts: [
    { id: "preview", name: "Preview 本地 Q8", scope: "三个项目合计", miss: 79252, hit: 291481, output: 49973, total: 420706, energyWh: 108.914, runtimeSeconds: 3452, actualCost: 0.072195687, actualLabel: "三题实测电费", apiEquivalent: 0.35833055 },
    { id: "cloud", name: "云端 Flash", scope: "三个项目合计", miss: 120731, hit: 30802688, output: 311646, total: 31235065, energyWh: null, runtimeSeconds: 3025, actualCost: 3.12, actualLabel: "2026-08-20 账户实扣", apiEquivalent: 3.1236379 },
    { id: "v0731", name: "0731 本地 Q8", scope: "现有三题记录合计", miss: 70020, hit: 1869463, output: 167846, total: 2107329, energyWh: 345.919159, runtimeSeconds: 9427, actualCost: 0.229299, actualLabel: "记录段实测电费", apiEquivalent: 0.95381015 }
  ],
  pricing: {
    model: "deepseek-v4-flash",
    atRun: { label: "本次账单单价", cacheHitPerM: 0.05, cacheMissPerM: 1.5, outputPerM: 4.5, effectiveAtRun: "2026-08-20" },
    currency: "CNY",
    officialUrl: "https://api-docs.deepseek.com/zh-cn/quick_start/pricing"
  },
  electricity: { city: "深圳", residentialTier: "居民第一档平期", yuanPerKWh: 0.66286875, gridCarbonKgPerKWh: 0.4042, gridCarbonRegion: "南方区域 2023", cloudTotalBill: 3.12 },
  economics: {
    hardwarePrice: 58199,
    priceBasis: "Apple 中国大陆 2026-08-25 M2 Ultra 192GB / 1TB 官方翻新页实时价格",
    depreciationYears: 5,
    aiCostSharePct: 25,
    aiHoursPerYear: 1000,
    appleLifecycleCarbonKg: 346,
    appleNonUseSharePct: 61,
    carbonBasis: "Apple M2 Ultra 1TB 产品环境报告"
  },
  inference: {
    baselineDsparkEnabled: false,
    dsparkSupplementTested: true,
    ollamaVersion: "0.32.15",
    evidence: ["no implementations specified for speculative decoding", "draft: 0.000 MiB"],
    note: "主评测仍是 Ollama 直接解码基线。后补 llama.cpp b10280 测试中，全 Metal drafter 因 GPU 工作集与瞬时 Metal 驻留预算超限而 OOM，并非简单的 192GB 物理 RAM 不足；将 3 层 drafter MoE 放到 CPU 后可运行。",
    dspark: {
      context: 8192,
      outputTokens: 512,
      offTokS: [22.85981153603423, 22.871125895943972],
      onN3TokS: [23.590765100116997, 23.395311259765773],
      meanSpeedup: 1.0274472869364597,
      acceptanceN3: 0.61524,
      onN2TokS: 22.73042277964835,
      acceptanceN2: 0.72249,
      outputExactMatch: true,
      allMetalStatus: "Metal OOM",
      usablePlacement: "3 drafter MoE layers on CPU",
      warmPrefillOffTokS: 95.38,
      warmPrefillOnTokS: 76.65,
      recommendation: "not_recommended_on_this_mac",
      auxiliaryModelRemovedAt: "2026-08-25",
      crossHardware: [
        { hardware: "M3 Ultra 512GB", backend: "社区实测", off: null, on: 39.8, evidence: "community_single_point" },
        { hardware: "M3 Ultra 60 GPU", backend: "oMLX Lightning MTP, not DSpark", off: 36.9, on: 38.9, evidence: "community_paired_4k" },
        { hardware: "1x B200 180GB", backend: "llama.cpp Q4 n=3", off: 62.6, on: 119.7, evidence: "publisher_paired" },
        { hardware: "2x H200 SXM", backend: "vLLM, 45K to 1K", off: 125.7, on: 375.1, evidence: "reproducible_repo_paired" },
        { hardware: "4x RTX 4090 SM89", backend: "custom vLLM/FlashInfer, 8K to 1K", off: 82, on: 366.95, evidence: "reproducible_repo_paired" },
        { hardware: "8x RTX PRO 6000 96GB", backend: "production vLLM+DSpark", off: null, on: 204, aggregate: 946.6, evidence: "production_self_report" }
      ]
    }
  }
};
