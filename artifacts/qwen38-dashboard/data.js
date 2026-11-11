window.QWEN_DATA = {
  "metadata": {
    "title": "Qwen 3.8 27B 本地大模型全维度交互看板",
    "device": "Apple Silicon (Mac mini M5 Pro 64GB & Mac Studio M2 Ultra 192GB)",
    "generated_at": "2026-11-11",
    "version": "v2.0-dynamic"
  },
  "chart_json": {
    "scope": "Default Metal MTP OFF terminal speed observations; pending points omitted; diagnostics separate",
    "speed": [
      {
        "event": "case_end",
        "model": "Bonsai",
        "target": 8192,
        "status": "terminal",
        "actual_prompt_tokens": 8192,
        "actual_output_tokens": 1245,
        "cached_tokens": 0,
        "finish_reason": "stop",
        "prefill_tok_s": 226.1480366098717,
        "decode_tok_s": 17.316665417819248,
        "prefill_seconds": 36.22405979200266,
        "decode_seconds": 71.89605908299563,
        "ttft_seconds": 36.24678820799454,
        "wall_seconds": 108.14939970799605,
        "mlx_peak_memory_gb": 11.766743764,
        "resources": {
          "sample_count": 23,
          "server_rss_peak_gib": 8.350692749023438,
          "swap_start_gib": 8.727353515625,
          "swap_peak_gib": 8.727353515625,
          "memory_free_min_percent": 69,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "output_integrity": true,
        "actual_rows": 128,
        "rolling_decode": [
          {
            "tokens": 128,
            "tokens_per_second": 17.469070688244155
          },
          {
            "tokens": 256,
            "tokens_per_second": 17.522707291755488
          },
          {
            "tokens": 384,
            "tokens_per_second": 17.161529501353524
          },
          {
            "tokens": 512,
            "tokens_per_second": 17.450750312180723
          },
          {
            "tokens": 640,
            "tokens_per_second": 17.297507282011168
          },
          {
            "tokens": 768,
            "tokens_per_second": 17.074029557358262
          },
          {
            "tokens": 896,
            "tokens_per_second": 17.35161028078911
          },
          {
            "tokens": 1024,
            "tokens_per_second": 17.359460293033813
          },
          {
            "tokens": 1152,
            "tokens_per_second": 17.336228159106987
          }
        ],
        "response": "/Users/Shared/projects/local-llm-benchmark/runs/bonsai-speed-remainder-default-metal-20261002-1407/raw/8192.response.txt",
        "display_model": "Bonsai",
        "run_id": "bonsai-speed-remainder-default-metal-20261002-1407",
        "source_line": 2,
        "source_path": "runs/bonsai-speed-remainder-default-metal-20261002-1407/results.jsonl",
        "independently_valid_output": true,
        "identity": {
          "revision": null,
          "quantization": "Hadamard ternary; packed MLX 2-bit",
          "backend": "MLX-VLM stream_generate; Hadamard loader only for Bonsai",
          "sampler": {
            "temperature": 1,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0,
            "presence_penalty": 0,
            "repetition_penalty": 1,
            "frequency_penalty": 0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "default",
          "weight_sha256": {
            "model.safetensors": "130de5925082c168b7866b2e91b52e44abbafc99017e3ca352b77b5b55a269ed"
          }
        }
      },
      {
        "event": "case_end",
        "model": "Bonsai",
        "target": 32768,
        "status": "terminal",
        "actual_prompt_tokens": 32768,
        "actual_output_tokens": 1537,
        "cached_tokens": 0,
        "finish_reason": "stop",
        "prefill_tok_s": 185.0428138201035,
        "decode_tok_s": 14.468819892281344,
        "prefill_seconds": 177.08334262500284,
        "decode_seconds": 106.22842854101327,
        "ttft_seconds": 177.14376195901423,
        "wall_seconds": 283.3785756670113,
        "mlx_peak_memory_gb": 16.39312556,
        "resources": {
          "sample_count": 58,
          "server_rss_peak_gib": 8.418533325195312,
          "swap_start_gib": 8.727353515625,
          "swap_peak_gib": 8.727353515625,
          "memory_free_min_percent": 66,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "output_integrity": true,
        "actual_rows": 128,
        "rolling_decode": [
          {
            "tokens": 128,
            "tokens_per_second": 14.792420591549929
          },
          {
            "tokens": 256,
            "tokens_per_second": 14.516631127704324
          },
          {
            "tokens": 384,
            "tokens_per_second": 14.366224064419562
          },
          {
            "tokens": 512,
            "tokens_per_second": 14.597564741320914
          },
          {
            "tokens": 640,
            "tokens_per_second": 14.537692299932223
          },
          {
            "tokens": 768,
            "tokens_per_second": 14.479054028178806
          },
          {
            "tokens": 896,
            "tokens_per_second": 14.236114230585398
          },
          {
            "tokens": 1024,
            "tokens_per_second": 14.645001027593324
          },
          {
            "tokens": 1152,
            "tokens_per_second": 14.31134333006574
          },
          {
            "tokens": 1280,
            "tokens_per_second": 14.529891875439667
          },
          {
            "tokens": 1408,
            "tokens_per_second": 14.089161572302686
          },
          {
            "tokens": 1536,
            "tokens_per_second": 14.712790100831812
          }
        ],
        "response": "/Users/Shared/projects/local-llm-benchmark/runs/bonsai-speed-remainder-default-metal-20261002-1407/raw/32768.response.txt",
        "display_model": "Bonsai",
        "run_id": "bonsai-speed-remainder-default-metal-20261002-1407",
        "source_line": 4,
        "source_path": "runs/bonsai-speed-remainder-default-metal-20261002-1407/results.jsonl",
        "independently_valid_output": true,
        "identity": {
          "revision": null,
          "quantization": "Hadamard ternary; packed MLX 2-bit",
          "backend": "MLX-VLM stream_generate; Hadamard loader only for Bonsai",
          "sampler": {
            "temperature": 1,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0,
            "presence_penalty": 0,
            "repetition_penalty": 1,
            "frequency_penalty": 0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "default",
          "weight_sha256": {
            "model.safetensors": "130de5925082c168b7866b2e91b52e44abbafc99017e3ca352b77b5b55a269ed"
          }
        }
      },
      {
        "event": "case_end",
        "model": "Bonsai",
        "target": 65536,
        "status": "terminal",
        "actual_prompt_tokens": 65536,
        "actual_output_tokens": 2537,
        "cached_tokens": 0,
        "finish_reason": "stop",
        "prefill_tok_s": 144.6871521857366,
        "decode_tok_s": 19.145115757135933,
        "prefill_seconds": 452.94968495800276,
        "decode_seconds": 132.5142157500086,
        "ttft_seconds": 453.036782708019,
        "wall_seconds": 585.559383875021,
        "mlx_peak_memory_gb": 22.092447416,
        "resources": {
          "sample_count": 118,
          "server_rss_peak_gib": 8.591201782226562,
          "swap_start_gib": 8.727353515625,
          "swap_peak_gib": 8.727353515625,
          "memory_free_min_percent": 60,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "output_integrity": true,
        "actual_rows": 128,
        "rolling_decode": [
          {
            "tokens": 128,
            "tokens_per_second": 22.495418041479226
          },
          {
            "tokens": 256,
            "tokens_per_second": 21.93466986937614
          },
          {
            "tokens": 384,
            "tokens_per_second": 21.071030320931555
          },
          {
            "tokens": 512,
            "tokens_per_second": 21.13219824328327
          },
          {
            "tokens": 640,
            "tokens_per_second": 20.9590110719805
          },
          {
            "tokens": 768,
            "tokens_per_second": 21.865888591523994
          },
          {
            "tokens": 896,
            "tokens_per_second": 21.271098237117446
          },
          {
            "tokens": 1024,
            "tokens_per_second": 22.372160363249364
          },
          {
            "tokens": 1152,
            "tokens_per_second": 21.328242104236416
          },
          {
            "tokens": 1280,
            "tokens_per_second": 22.33339483744565
          },
          {
            "tokens": 1408,
            "tokens_per_second": 21.216090125195787
          },
          {
            "tokens": 1536,
            "tokens_per_second": 22.17273631252112
          },
          {
            "tokens": 1664,
            "tokens_per_second": 21.09375529474892
          },
          {
            "tokens": 1792,
            "tokens_per_second": 12.59478962899224
          },
          {
            "tokens": 1920,
            "tokens_per_second": 9.438825564068479
          },
          {
            "tokens": 2048,
            "tokens_per_second": 16.1537008644703
          },
          {
            "tokens": 2176,
            "tokens_per_second": 20.938781976571445
          },
          {
            "tokens": 2304,
            "tokens_per_second": 19.263849909159195
          },
          {
            "tokens": 2432,
            "tokens_per_second": 22.623440694906268
          }
        ],
        "response": "/Users/Shared/projects/local-llm-benchmark/runs/bonsai-speed-remainder-default-metal-20261002-1407/raw/65536.response.txt",
        "display_model": "Bonsai",
        "run_id": "bonsai-speed-remainder-default-metal-20261002-1407",
        "source_line": 6,
        "source_path": "runs/bonsai-speed-remainder-default-metal-20261002-1407/results.jsonl",
        "independently_valid_output": true,
        "identity": {
          "revision": null,
          "quantization": "Hadamard ternary; packed MLX 2-bit",
          "backend": "MLX-VLM stream_generate; Hadamard loader only for Bonsai",
          "sampler": {
            "temperature": 1,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0,
            "presence_penalty": 0,
            "repetition_penalty": 1,
            "frequency_penalty": 0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "default",
          "weight_sha256": {
            "model.safetensors": "130de5925082c168b7866b2e91b52e44abbafc99017e3ca352b77b5b55a269ed"
          }
        }
      },
      {
        "event": "case_end",
        "model": "Bonsai",
        "target": 16384,
        "status": "terminal",
        "actual_prompt_tokens": 16384,
        "actual_output_tokens": 1008,
        "cached_tokens": 0,
        "finish_reason": "stop",
        "prefill_tok_s": 290.13210276527826,
        "decode_tok_s": 31.62322285252649,
        "prefill_seconds": 56.47082774998853,
        "decode_seconds": 31.875308999995468,
        "ttft_seconds": 56.49898029197357,
        "wall_seconds": 88.38011012499919,
        "mlx_peak_memory_gb": 13.1276469,
        "resources": {
          "sample_count": 19,
          "server_rss_peak_gib": 8.351516723632812,
          "swap_start_gib": 8.641416015625,
          "swap_peak_gib": 8.641416015625,
          "memory_free_min_percent": 73,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "output_integrity": false,
        "actual_rows": 0,
        "rolling_decode": [
          {
            "tokens": 128,
            "tokens_per_second": 32.22163518021563
          },
          {
            "tokens": 256,
            "tokens_per_second": 31.945410947212316
          },
          {
            "tokens": 384,
            "tokens_per_second": 29.598988907018907
          },
          {
            "tokens": 512,
            "tokens_per_second": 32.3953740724179
          },
          {
            "tokens": 640,
            "tokens_per_second": 31.75331248462231
          },
          {
            "tokens": 768,
            "tokens_per_second": 32.401390786190966
          },
          {
            "tokens": 896,
            "tokens_per_second": 31.948371431722347
          }
        ],
        "response": "/Users/Shared/projects/local-llm-benchmark/runs/bonsai-speed-remainder-16k-20261002-1518/raw/16384.response.txt",
        "display_model": "Bonsai",
        "run_id": "bonsai-speed-remainder-16k-20261002-1518",
        "source_line": 2,
        "source_path": "runs/bonsai-speed-remainder-16k-20261002-1518/results.jsonl",
        "independently_valid_output": false,
        "identity": {
          "revision": null,
          "quantization": "Hadamard ternary; packed MLX 2-bit",
          "backend": "MLX-VLM stream_generate; Hadamard loader only for Bonsai",
          "sampler": {
            "temperature": 1,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0,
            "presence_penalty": 0,
            "repetition_penalty": 1,
            "frequency_penalty": 0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "default",
          "weight_sha256": {
            "model.safetensors": "130de5925082c168b7866b2e91b52e44abbafc99017e3ca352b77b5b55a269ed"
          }
        }
      },
      {
        "event": "case_end",
        "model": "Q2",
        "target": 8192,
        "status": "terminal",
        "actual_prompt_tokens": 8192,
        "actual_output_tokens": 7080,
        "cached_tokens": 0,
        "finish_reason": "stop",
        "prefill_tok_s": 219.27472769234146,
        "decode_tok_s": 29.901057395753867,
        "prefill_seconds": 37.35952649998944,
        "decode_seconds": 236.78092404201743,
        "ttft_seconds": 37.38577116699889,
        "wall_seconds": 274.17363212499185,
        "mlx_peak_memory_gb": 14.13173005,
        "resources": {
          "sample_count": 56,
          "server_rss_peak_gib": 10.600234985351562,
          "swap_start_gib": 8.727353515625,
          "swap_peak_gib": 8.727353515625,
          "memory_free_min_percent": 66,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "output_integrity": false,
        "actual_rows": 3,
        "rolling_decode": [
          {
            "tokens": 128,
            "tokens_per_second": 24.61930614893523
          },
          {
            "tokens": 256,
            "tokens_per_second": 23.21603599648698
          },
          {
            "tokens": 384,
            "tokens_per_second": 24.490258234406806
          },
          {
            "tokens": 512,
            "tokens_per_second": 35.26065203452464
          },
          {
            "tokens": 640,
            "tokens_per_second": 35.19204091344033
          },
          {
            "tokens": 768,
            "tokens_per_second": 18.636425976511585
          },
          {
            "tokens": 896,
            "tokens_per_second": 24.314474486614856
          },
          {
            "tokens": 1024,
            "tokens_per_second": 23.531326206770736
          },
          {
            "tokens": 1152,
            "tokens_per_second": 28.930998748702272
          },
          {
            "tokens": 1280,
            "tokens_per_second": 19.36807579958868
          },
          {
            "tokens": 1408,
            "tokens_per_second": 23.318643271166824
          },
          {
            "tokens": 1536,
            "tokens_per_second": 27.416314377875718
          },
          {
            "tokens": 1664,
            "tokens_per_second": 19.011508966567767
          },
          {
            "tokens": 1792,
            "tokens_per_second": 34.50215757027307
          },
          {
            "tokens": 1920,
            "tokens_per_second": 34.68066943857821
          },
          {
            "tokens": 2048,
            "tokens_per_second": 34.5886560961106
          },
          {
            "tokens": 2176,
            "tokens_per_second": 23.031161961610007
          },
          {
            "tokens": 2304,
            "tokens_per_second": 19.42811337178479
          },
          {
            "tokens": 2432,
            "tokens_per_second": 24.218189045542676
          },
          {
            "tokens": 2560,
            "tokens_per_second": 24.363693409715196
          },
          {
            "tokens": 2688,
            "tokens_per_second": 34.5479148434168
          },
          {
            "tokens": 2816,
            "tokens_per_second": 34.76818769222865
          },
          {
            "tokens": 2944,
            "tokens_per_second": 19.18647844728457
          },
          {
            "tokens": 3072,
            "tokens_per_second": 35.21108235816694
          },
          {
            "tokens": 3200,
            "tokens_per_second": 34.33676762038675
          },
          {
            "tokens": 3328,
            "tokens_per_second": 34.33835621214143
          },
          {
            "tokens": 3456,
            "tokens_per_second": 34.08669024275199
          },
          {
            "tokens": 3584,
            "tokens_per_second": 34.66919935702389
          },
          {
            "tokens": 3712,
            "tokens_per_second": 34.699710878976354
          },
          {
            "tokens": 3840,
            "tokens_per_second": 34.70699561995916
          },
          {
            "tokens": 3968,
            "tokens_per_second": 34.641897562768946
          },
          {
            "tokens": 4096,
            "tokens_per_second": 34.8305642114966
          },
          {
            "tokens": 4224,
            "tokens_per_second": 34.587497931697655
          },
          {
            "tokens": 4352,
            "tokens_per_second": 34.63069201802913
          },
          {
            "tokens": 4480,
            "tokens_per_second": 34.579494878718286
          },
          {
            "tokens": 4608,
            "tokens_per_second": 34.61588726654925
          },
          {
            "tokens": 4736,
            "tokens_per_second": 34.327931125057226
          },
          {
            "tokens": 4864,
            "tokens_per_second": 34.59860148660657
          },
          {
            "tokens": 4992,
            "tokens_per_second": 34.23979856290365
          },
          {
            "tokens": 5120,
            "tokens_per_second": 34.44949935535522
          },
          {
            "tokens": 5248,
            "tokens_per_second": 34.44868386102865
          },
          {
            "tokens": 5376,
            "tokens_per_second": 34.4995560846415
          },
          {
            "tokens": 5504,
            "tokens_per_second": 34.1829358176196
          },
          {
            "tokens": 5632,
            "tokens_per_second": 34.48203482301784
          },
          {
            "tokens": 5760,
            "tokens_per_second": 34.17682828715148
          },
          {
            "tokens": 5888,
            "tokens_per_second": 34.24049771819128
          },
          {
            "tokens": 6016,
            "tokens_per_second": 34.02539080236295
          },
          {
            "tokens": 6144,
            "tokens_per_second": 34.378546336759044
          },
          {
            "tokens": 6272,
            "tokens_per_second": 34.10451312828251
          },
          {
            "tokens": 6400,
            "tokens_per_second": 34.32933898281706
          },
          {
            "tokens": 6528,
            "tokens_per_second": 34.043080207351466
          },
          {
            "tokens": 6656,
            "tokens_per_second": 34.26057444809694
          },
          {
            "tokens": 6784,
            "tokens_per_second": 33.93225605930158
          },
          {
            "tokens": 6912,
            "tokens_per_second": 34.167728846949316
          },
          {
            "tokens": 7040,
            "tokens_per_second": 34.10342122270056
          }
        ],
        "response": "/Users/Shared/projects/local-llm-benchmark/runs/q2-speed-remainder-default-metal-20261002-1407/raw/8192.response.txt",
        "display_model": "Q2",
        "run_id": "q2-speed-remainder-default-metal-20261002-1407",
        "source_line": 2,
        "source_path": "runs/q2-speed-remainder-default-metal-20261002-1407/results.jsonl",
        "independently_valid_output": false,
        "identity": {
          "revision": "dcc3732f8c93ccf5580bf7a55e4ae639a40f194c",
          "quantization": "AWQ calibrated affine 2-bit group32; BF16 vision",
          "backend": "MLX-VLM stream_generate; Hadamard loader only for Bonsai",
          "sampler": {
            "temperature": 1,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0,
            "presence_penalty": 0,
            "repetition_penalty": 1,
            "frequency_penalty": 0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "default",
          "weight_sha256": {
            "model-00001-of-00003.safetensors": "ac770d7bee7bc2c01c4aa212216899a3cb030a0894ebd0cf2f8bcad8c6e7f432",
            "model-00002-of-00003.safetensors": "2aaef7703afbe46951d068d6543f88ae1c34ba4c675e0572cfdbc2c9bdbeb60f",
            "model-00003-of-00003.safetensors": "28c0e5954fafb5c4771f32163c5b42a22e081bdbed1801d1e2662a105ce22ca9"
          }
        }
      },
      {
        "event": "case_end",
        "model": "Q2",
        "target": 32768,
        "status": "terminal",
        "actual_prompt_tokens": 32768,
        "actual_output_tokens": 10549,
        "cached_tokens": 0,
        "finish_reason": "stop",
        "prefill_tok_s": 222.29896136409977,
        "decode_tok_s": 29.57387364243531,
        "prefill_seconds": 147.40509716700763,
        "decode_seconds": 356.69997537499876,
        "ttft_seconds": 147.459398417006,
        "wall_seconds": 504.16576879200875,
        "mlx_peak_memory_gb": 16.601174644,
        "resources": {
          "sample_count": 102,
          "server_rss_peak_gib": 10.671371459960938,
          "swap_start_gib": 8.727353515625,
          "swap_peak_gib": 8.727353515625,
          "memory_free_min_percent": 70,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "output_integrity": false,
        "actual_rows": 3,
        "rolling_decode": [
          {
            "tokens": 128,
            "tokens_per_second": 30.13233332408169
          },
          {
            "tokens": 256,
            "tokens_per_second": 30.032736266837553
          },
          {
            "tokens": 384,
            "tokens_per_second": 29.632867864036
          },
          {
            "tokens": 512,
            "tokens_per_second": 30.61806236647554
          },
          {
            "tokens": 640,
            "tokens_per_second": 30.09480716787277
          },
          {
            "tokens": 768,
            "tokens_per_second": 30.372662486394276
          },
          {
            "tokens": 896,
            "tokens_per_second": 28.636833584358467
          },
          {
            "tokens": 1024,
            "tokens_per_second": 29.990374380828648
          },
          {
            "tokens": 1152,
            "tokens_per_second": 29.56553190562142
          },
          {
            "tokens": 1280,
            "tokens_per_second": 29.857008546278855
          },
          {
            "tokens": 1408,
            "tokens_per_second": 29.42687821398768
          },
          {
            "tokens": 1536,
            "tokens_per_second": 29.952791005981027
          },
          {
            "tokens": 1664,
            "tokens_per_second": 29.428635009010794
          },
          {
            "tokens": 1792,
            "tokens_per_second": 29.368583480969495
          },
          {
            "tokens": 1920,
            "tokens_per_second": 29.508340337294033
          },
          {
            "tokens": 2048,
            "tokens_per_second": 30.005622535548493
          },
          {
            "tokens": 2176,
            "tokens_per_second": 28.69314976105412
          },
          {
            "tokens": 2304,
            "tokens_per_second": 29.917592223564377
          },
          {
            "tokens": 2432,
            "tokens_per_second": 29.39818386636402
          },
          {
            "tokens": 2560,
            "tokens_per_second": 29.899721761824164
          },
          {
            "tokens": 2688,
            "tokens_per_second": 29.23361480865224
          },
          {
            "tokens": 2816,
            "tokens_per_second": 29.922813459798476
          },
          {
            "tokens": 2944,
            "tokens_per_second": 29.632203015137684
          },
          {
            "tokens": 3072,
            "tokens_per_second": 29.833123582254714
          },
          {
            "tokens": 3200,
            "tokens_per_second": 29.62136376071738
          },
          {
            "tokens": 3328,
            "tokens_per_second": 29.10736329812111
          },
          {
            "tokens": 3456,
            "tokens_per_second": 29.539457924767248
          },
          {
            "tokens": 3584,
            "tokens_per_second": 30.125537000754825
          },
          {
            "tokens": 3712,
            "tokens_per_second": 29.754151379944656
          },
          {
            "tokens": 3840,
            "tokens_per_second": 30.120831305627103
          },
          {
            "tokens": 3968,
            "tokens_per_second": 29.761613830345816
          },
          {
            "tokens": 4096,
            "tokens_per_second": 29.433514930569142
          },
          {
            "tokens": 4224,
            "tokens_per_second": 29.534445417193417
          },
          {
            "tokens": 4352,
            "tokens_per_second": 30.001011364558405
          },
          {
            "tokens": 4480,
            "tokens_per_second": 29.538697845875888
          },
          {
            "tokens": 4608,
            "tokens_per_second": 29.988616337532154
          },
          {
            "tokens": 4736,
            "tokens_per_second": 29.54454600816122
          },
          {
            "tokens": 4864,
            "tokens_per_second": 29.32460900990071
          },
          {
            "tokens": 4992,
            "tokens_per_second": 29.296509551386347
          },
          {
            "tokens": 5120,
            "tokens_per_second": 30.004313410732905
          },
          {
            "tokens": 5248,
            "tokens_per_second": 29.53691056660859
          },
          {
            "tokens": 5376,
            "tokens_per_second": 30.12512281711615
          },
          {
            "tokens": 5504,
            "tokens_per_second": 29.527751484563304
          },
          {
            "tokens": 5632,
            "tokens_per_second": 30.126138199564387
          },
          {
            "tokens": 5760,
            "tokens_per_second": 29.385299705391557
          },
          {
            "tokens": 5888,
            "tokens_per_second": 30.036503733618535
          },
          {
            "tokens": 6016,
            "tokens_per_second": 28.98577663832434
          },
          {
            "tokens": 6144,
            "tokens_per_second": 29.836894462575838
          },
          {
            "tokens": 6272,
            "tokens_per_second": 29.455794133116033
          },
          {
            "tokens": 6400,
            "tokens_per_second": 29.911416638480077
          },
          {
            "tokens": 6528,
            "tokens_per_second": 28.535332121679232
          },
          {
            "tokens": 6656,
            "tokens_per_second": 29.98702592339362
          },
          {
            "tokens": 6784,
            "tokens_per_second": 29.422229304403643
          },
          {
            "tokens": 6912,
            "tokens_per_second": 29.72774638694481
          },
          {
            "tokens": 7040,
            "tokens_per_second": 29.575412319187716
          },
          {
            "tokens": 7168,
            "tokens_per_second": 29.99261490449587
          },
          {
            "tokens": 7296,
            "tokens_per_second": 27.740646020044647
          },
          {
            "tokens": 7424,
            "tokens_per_second": 29.96446576972357
          },
          {
            "tokens": 7552,
            "tokens_per_second": 29.45549645300996
          },
          {
            "tokens": 7680,
            "tokens_per_second": 30.003134216463526
          },
          {
            "tokens": 7808,
            "tokens_per_second": 29.403699295530345
          },
          {
            "tokens": 7936,
            "tokens_per_second": 28.694883555255743
          },
          {
            "tokens": 8064,
            "tokens_per_second": 28.42188957195412
          },
          {
            "tokens": 8192,
            "tokens_per_second": 29.721190849108044
          },
          {
            "tokens": 8320,
            "tokens_per_second": 29.41181060112108
          },
          {
            "tokens": 8448,
            "tokens_per_second": 30.01937393396898
          },
          {
            "tokens": 8576,
            "tokens_per_second": 29.312123745024326
          },
          {
            "tokens": 8704,
            "tokens_per_second": 29.800946843300963
          },
          {
            "tokens": 8832,
            "tokens_per_second": 29.276119637883497
          },
          {
            "tokens": 8960,
            "tokens_per_second": 29.858116794906522
          },
          {
            "tokens": 9088,
            "tokens_per_second": 29.20917804847313
          },
          {
            "tokens": 9216,
            "tokens_per_second": 29.790387386734885
          },
          {
            "tokens": 9344,
            "tokens_per_second": 29.19250537230576
          },
          {
            "tokens": 9472,
            "tokens_per_second": 29.648036400218217
          },
          {
            "tokens": 9600,
            "tokens_per_second": 29.103614366461674
          },
          {
            "tokens": 9728,
            "tokens_per_second": 29.762383694769106
          },
          {
            "tokens": 9856,
            "tokens_per_second": 29.12856714473411
          },
          {
            "tokens": 9984,
            "tokens_per_second": 29.71127603042585
          },
          {
            "tokens": 10112,
            "tokens_per_second": 29.179154201205762
          },
          {
            "tokens": 10240,
            "tokens_per_second": 29.561741698829678
          },
          {
            "tokens": 10368,
            "tokens_per_second": 29.143012160133598
          },
          {
            "tokens": 10496,
            "tokens_per_second": 29.688618289043863
          }
        ],
        "response": "/Users/Shared/projects/local-llm-benchmark/runs/q2-speed-remainder-default-metal-20261002-1407/raw/32768.response.txt",
        "display_model": "Q2",
        "run_id": "q2-speed-remainder-default-metal-20261002-1407",
        "source_line": 4,
        "source_path": "runs/q2-speed-remainder-default-metal-20261002-1407/results.jsonl",
        "independently_valid_output": false,
        "identity": {
          "revision": "dcc3732f8c93ccf5580bf7a55e4ae639a40f194c",
          "quantization": "AWQ calibrated affine 2-bit group32; BF16 vision",
          "backend": "MLX-VLM stream_generate; Hadamard loader only for Bonsai",
          "sampler": {
            "temperature": 1,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0,
            "presence_penalty": 0,
            "repetition_penalty": 1,
            "frequency_penalty": 0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "default",
          "weight_sha256": {
            "model-00001-of-00003.safetensors": "ac770d7bee7bc2c01c4aa212216899a3cb030a0894ebd0cf2f8bcad8c6e7f432",
            "model-00002-of-00003.safetensors": "2aaef7703afbe46951d068d6543f88ae1c34ba4c675e0572cfdbc2c9bdbeb60f",
            "model-00003-of-00003.safetensors": "28c0e5954fafb5c4771f32163c5b42a22e081bdbed1801d1e2662a105ce22ca9"
          }
        }
      },
      {
        "event": "case_end",
        "model": "Q2",
        "target": 65536,
        "status": "terminal",
        "actual_prompt_tokens": 65536,
        "actual_output_tokens": 732,
        "cached_tokens": 0,
        "finish_reason": "stop",
        "prefill_tok_s": 171.21476203454768,
        "decode_tok_s": 26.867396911928825,
        "prefill_seconds": 382.7707332080172,
        "decode_seconds": 27.244917042000452,
        "ttft_seconds": 382.8595175000082,
        "wall_seconds": 410.11106120899785,
        "mlx_peak_memory_gb": 19.617600118,
        "resources": {
          "sample_count": 83,
          "server_rss_peak_gib": 10.847625732421875,
          "swap_start_gib": 8.719541015625,
          "swap_peak_gib": 8.719541015625,
          "memory_free_min_percent": 70,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "output_integrity": false,
        "actual_rows": 0,
        "rolling_decode": [
          {
            "tokens": 128,
            "tokens_per_second": 27.295600421730544
          },
          {
            "tokens": 256,
            "tokens_per_second": 27.132121029244566
          },
          {
            "tokens": 384,
            "tokens_per_second": 26.383717331923123
          },
          {
            "tokens": 512,
            "tokens_per_second": 27.091534355768253
          },
          {
            "tokens": 640,
            "tokens_per_second": 26.372795882302004
          }
        ],
        "response": "/Users/Shared/projects/local-llm-benchmark/runs/q2-speed-remainder-default-metal-20261002-1407/raw/65536.response.txt",
        "display_model": "Q2",
        "run_id": "q2-speed-remainder-default-metal-20261002-1407",
        "source_line": 6,
        "source_path": "runs/q2-speed-remainder-default-metal-20261002-1407/results.jsonl",
        "independently_valid_output": false,
        "identity": {
          "revision": "dcc3732f8c93ccf5580bf7a55e4ae639a40f194c",
          "quantization": "AWQ calibrated affine 2-bit group32; BF16 vision",
          "backend": "MLX-VLM stream_generate; Hadamard loader only for Bonsai",
          "sampler": {
            "temperature": 1,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0,
            "presence_penalty": 0,
            "repetition_penalty": 1,
            "frequency_penalty": 0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "default",
          "weight_sha256": {
            "model-00001-of-00003.safetensors": "ac770d7bee7bc2c01c4aa212216899a3cb030a0894ebd0cf2f8bcad8c6e7f432",
            "model-00002-of-00003.safetensors": "2aaef7703afbe46951d068d6543f88ae1c34ba4c675e0572cfdbc2c9bdbeb60f",
            "model-00003-of-00003.safetensors": "28c0e5954fafb5c4771f32163c5b42a22e081bdbed1801d1e2662a105ce22ca9"
          }
        }
      },
      {
        "event": "case_end",
        "model": "Q2",
        "target": 16384,
        "status": "terminal",
        "actual_prompt_tokens": 16384,
        "actual_output_tokens": 4048,
        "cached_tokens": 0,
        "finish_reason": "stop",
        "prefill_tok_s": 246.82683122761506,
        "decode_tok_s": 32.688347991067744,
        "prefill_seconds": 66.3785209999769,
        "decode_seconds": 123.83617554200464,
        "ttft_seconds": 66.4078851660015,
        "wall_seconds": 190.25067462498555,
        "mlx_peak_memory_gb": 14.878708338,
        "resources": {
          "sample_count": 39,
          "server_rss_peak_gib": 10.608856201171875,
          "swap_start_gib": 8.641416015625,
          "swap_peak_gib": 8.641416015625,
          "memory_free_min_percent": 76,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "output_integrity": false,
        "actual_rows": 0,
        "rolling_decode": [
          {
            "tokens": 128,
            "tokens_per_second": 36.24334902304423
          },
          {
            "tokens": 256,
            "tokens_per_second": 35.93895516459813
          },
          {
            "tokens": 384,
            "tokens_per_second": 35.65987513236142
          },
          {
            "tokens": 512,
            "tokens_per_second": 34.88850827838388
          },
          {
            "tokens": 640,
            "tokens_per_second": 33.926952289793185
          },
          {
            "tokens": 768,
            "tokens_per_second": 32.99716717382603
          },
          {
            "tokens": 896,
            "tokens_per_second": 32.43546127172583
          },
          {
            "tokens": 1024,
            "tokens_per_second": 32.14570475445226
          },
          {
            "tokens": 1152,
            "tokens_per_second": 31.700037405469804
          },
          {
            "tokens": 1280,
            "tokens_per_second": 31.655611355012642
          },
          {
            "tokens": 1408,
            "tokens_per_second": 31.654272040729964
          },
          {
            "tokens": 1536,
            "tokens_per_second": 31.589681297874364
          },
          {
            "tokens": 1664,
            "tokens_per_second": 31.745017732108366
          },
          {
            "tokens": 1792,
            "tokens_per_second": 31.92452178683976
          },
          {
            "tokens": 1920,
            "tokens_per_second": 31.879688049888948
          },
          {
            "tokens": 2048,
            "tokens_per_second": 32.01276909314016
          },
          {
            "tokens": 2176,
            "tokens_per_second": 32.1728017914253
          },
          {
            "tokens": 2304,
            "tokens_per_second": 32.00209347302748
          },
          {
            "tokens": 2432,
            "tokens_per_second": 31.66543978547796
          },
          {
            "tokens": 2560,
            "tokens_per_second": 32.04538762098121
          },
          {
            "tokens": 2688,
            "tokens_per_second": 32.10487223452758
          },
          {
            "tokens": 2816,
            "tokens_per_second": 32.58773750036323
          },
          {
            "tokens": 2944,
            "tokens_per_second": 32.57363666859289
          },
          {
            "tokens": 3072,
            "tokens_per_second": 32.843541195653444
          },
          {
            "tokens": 3200,
            "tokens_per_second": 32.856258390970645
          },
          {
            "tokens": 3328,
            "tokens_per_second": 33.129824328379314
          },
          {
            "tokens": 3456,
            "tokens_per_second": 32.80238985345838
          },
          {
            "tokens": 3584,
            "tokens_per_second": 32.65920982053816
          },
          {
            "tokens": 3712,
            "tokens_per_second": 32.80723780921286
          },
          {
            "tokens": 3840,
            "tokens_per_second": 32.83873726704246
          },
          {
            "tokens": 3968,
            "tokens_per_second": 31.340356021534138
          }
        ],
        "response": "/Users/Shared/projects/local-llm-benchmark/runs/q2-speed-remainder-16k-20261002-1518/raw/16384.response.txt",
        "display_model": "Q2",
        "run_id": "q2-speed-remainder-16k-20261002-1518",
        "source_line": 2,
        "source_path": "runs/q2-speed-remainder-16k-20261002-1518/results.jsonl",
        "independently_valid_output": false,
        "identity": {
          "revision": "dcc3732f8c93ccf5580bf7a55e4ae639a40f194c",
          "quantization": "AWQ calibrated affine 2-bit group32; BF16 vision",
          "backend": "MLX-VLM stream_generate; Hadamard loader only for Bonsai",
          "sampler": {
            "temperature": 1,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0,
            "presence_penalty": 0,
            "repetition_penalty": 1,
            "frequency_penalty": 0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "default",
          "weight_sha256": {
            "model-00001-of-00003.safetensors": "ac770d7bee7bc2c01c4aa212216899a3cb030a0894ebd0cf2f8bcad8c6e7f432",
            "model-00002-of-00003.safetensors": "2aaef7703afbe46951d068d6543f88ae1c34ba4c675e0572cfdbc2c9bdbeb60f",
            "model-00003-of-00003.safetensors": "28c0e5954fafb5c4771f32163c5b42a22e081bdbed1801d1e2662a105ce22ca9"
          }
        }
      },
      {
        "event": "case_end",
        "case": "8192-mtp0",
        "model": "Q4 OptiQ",
        "target": 8192,
        "mtp_depth": 0,
        "actual_prompt_tokens": 8192,
        "actual_output_tokens": 1290,
        "cached_tokens": 0,
        "prefill_seconds": 37.96030408299703,
        "prefill_tok_s": 215.80438297040186,
        "decode_seconds": 100.05861212500895,
        "decode_tok_s": 12.892443464919634,
        "ttft_seconds": 38.10340454100515,
        "wall_seconds": 138.01891620800598,
        "mlx_peak_memory_gb": 21.233125516,
        "finish_reason": "stop",
        "terminal_event": true,
        "output_integrity": true,
        "actual_rows": 128,
        "thinking_end_present": true,
        "resources": {
          "sample_count": 29,
          "server_rss_peak_gib": 18.697280883789062,
          "swap_start_gib": 0.617978515625,
          "swap_peak_gib": 0.617978515625,
          "memory_free_min_percent": 72,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "rolling_decode": [
          {
            "tokens": 129,
            "tokens_per_second": 17.052565993079227
          },
          {
            "tokens": 257,
            "tokens_per_second": 10.222820584356281
          },
          {
            "tokens": 385,
            "tokens_per_second": 18.861627008055997
          },
          {
            "tokens": 513,
            "tokens_per_second": 19.943302723476982
          },
          {
            "tokens": 641,
            "tokens_per_second": 24.440179860917475
          },
          {
            "tokens": 769,
            "tokens_per_second": 9.19988068643152
          },
          {
            "tokens": 897,
            "tokens_per_second": 6.101571381055475
          },
          {
            "tokens": 1025,
            "tokens_per_second": 20.205550034459698
          },
          {
            "tokens": 1153,
            "tokens_per_second": 21.750943443072966
          },
          {
            "tokens": 1281,
            "tokens_per_second": 9.133443959777404
          }
        ],
        "drafts_attempted": 0,
        "accepted_emitted": 0,
        "time": "2026-10-02T02:13:01.055830+00:00",
        "display_model": "Q4 OptiQ",
        "run_id": "qwen-q4-optiq-speed-20261002-0953",
        "source_line": 4,
        "source_path": "runs/qwen-q4-optiq-speed-20261002-0953/results.jsonl",
        "independently_valid_output": true,
        "identity": {
          "revision": "a97e1450285cb818b0572a3515f0fc59b8cd7228",
          "quantization": "OptiQ mixed 4/8-bit, not pure 4-bit; BF16 vision sidecar",
          "backend": "OptiQ OptiqEngine.generate_stream, identical engine for AR and MTP",
          "sampler": {
            "temperature": 1,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0,
            "presence_penalty": 0,
            "repetition_penalty": 1,
            "frequency_penalty": 0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "MLX defaults; no Bonsai repair caps",
          "weight_sha256": null
        }
      },
      {
        "event": "case_end",
        "case": "32768-mtp0",
        "model": "Q4 OptiQ",
        "target": 32768,
        "mtp_depth": 0,
        "actual_prompt_tokens": 32768,
        "actual_output_tokens": 3422,
        "cached_tokens": 0,
        "prefill_seconds": 146.00817637500586,
        "prefill_tok_s": 224.4257877438248,
        "decode_seconds": 157.11561858399364,
        "decode_tok_s": 21.78013892470281,
        "ttft_seconds": 146.12727491698752,
        "wall_seconds": 303.1237949589995,
        "mlx_peak_memory_gb": 23.598318664,
        "finish_reason": "stop",
        "terminal_event": true,
        "output_integrity": true,
        "actual_rows": 128,
        "thinking_end_present": true,
        "resources": {
          "sample_count": 62,
          "server_rss_peak_gib": 18.763214111328125,
          "swap_start_gib": 47.71228515625,
          "swap_peak_gib": 47.71228515625,
          "memory_free_min_percent": 81,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "rolling_decode": [
          {
            "tokens": 129,
            "tokens_per_second": 22.199586159829686
          },
          {
            "tokens": 257,
            "tokens_per_second": 21.9619386175794
          },
          {
            "tokens": 385,
            "tokens_per_second": 22.09956945062157
          },
          {
            "tokens": 513,
            "tokens_per_second": 21.86477335067628
          },
          {
            "tokens": 641,
            "tokens_per_second": 22.061925990285136
          },
          {
            "tokens": 769,
            "tokens_per_second": 21.927168251476722
          },
          {
            "tokens": 897,
            "tokens_per_second": 21.944518188657995
          },
          {
            "tokens": 1025,
            "tokens_per_second": 21.767785065672243
          },
          {
            "tokens": 1153,
            "tokens_per_second": 22.03504658254151
          },
          {
            "tokens": 1281,
            "tokens_per_second": 21.756132186988584
          },
          {
            "tokens": 1409,
            "tokens_per_second": 21.816745600715866
          },
          {
            "tokens": 1537,
            "tokens_per_second": 21.818763704783382
          },
          {
            "tokens": 1665,
            "tokens_per_second": 21.846189157767373
          },
          {
            "tokens": 1793,
            "tokens_per_second": 21.817349103223
          },
          {
            "tokens": 1921,
            "tokens_per_second": 21.73800286079797
          },
          {
            "tokens": 2049,
            "tokens_per_second": 21.656803409733566
          },
          {
            "tokens": 2177,
            "tokens_per_second": 21.770635709676398
          },
          {
            "tokens": 2305,
            "tokens_per_second": 21.553286116124397
          },
          {
            "tokens": 2433,
            "tokens_per_second": 21.670064923644752
          },
          {
            "tokens": 2561,
            "tokens_per_second": 21.397512643999484
          },
          {
            "tokens": 2689,
            "tokens_per_second": 21.599612000126328
          },
          {
            "tokens": 2817,
            "tokens_per_second": 21.47500558801434
          },
          {
            "tokens": 2945,
            "tokens_per_second": 21.7022905054698
          },
          {
            "tokens": 3073,
            "tokens_per_second": 21.67014976232899
          },
          {
            "tokens": 3201,
            "tokens_per_second": 21.823212626683194
          },
          {
            "tokens": 3329,
            "tokens_per_second": 21.479163129351754
          }
        ],
        "drafts_attempted": 0,
        "accepted_emitted": 0,
        "time": "2026-10-02T03:10:00.395889+00:00",
        "display_model": "Q4 OptiQ",
        "run_id": "q4-speed-remainder-20261002-110447",
        "source_line": 4,
        "source_path": "runs/q4-speed-remainder-20261002-110447/results.jsonl",
        "independently_valid_output": true,
        "identity": {
          "revision": "a97e1450285cb818b0572a3515f0fc59b8cd7228",
          "quantization": "OptiQ mixed 4/8-bit, not pure 4-bit; BF16 vision sidecar",
          "backend": "OptiQ OptiqEngine.generate_stream, identical engine for AR and MTP",
          "sampler": {
            "temperature": 1,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0,
            "presence_penalty": 0,
            "repetition_penalty": 1,
            "frequency_penalty": 0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "MLX defaults; no Bonsai repair caps",
          "weight_sha256": null
        }
      },
      {
        "event": "case_end",
        "case": "65536-mtp0",
        "model": "Q4 OptiQ",
        "target": 65536,
        "mtp_depth": 0,
        "actual_prompt_tokens": 65536,
        "actual_output_tokens": 1997,
        "cached_tokens": 0,
        "prefill_seconds": 388.44467029100633,
        "prefill_tok_s": 168.71386071767492,
        "decode_seconds": 131.06075216800673,
        "decode_tok_s": 15.237208446965468,
        "ttft_seconds": 388.795512584009,
        "wall_seconds": 519.5054224590131,
        "mlx_peak_memory_gb": 25.537152048,
        "finish_reason": "stop",
        "terminal_event": true,
        "output_integrity": true,
        "actual_rows": 128,
        "thinking_end_present": true,
        "resources": {
          "sample_count": 105,
          "server_rss_peak_gib": 18.931243896484375,
          "swap_start_gib": 21.78265625,
          "swap_peak_gib": 21.78265625,
          "memory_free_min_percent": 63,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "rolling_decode": [
          {
            "tokens": 129,
            "tokens_per_second": 18.79475754009255
          },
          {
            "tokens": 257,
            "tokens_per_second": 18.593035582718805
          },
          {
            "tokens": 385,
            "tokens_per_second": 18.8661257027419
          },
          {
            "tokens": 513,
            "tokens_per_second": 18.621392709609477
          },
          {
            "tokens": 641,
            "tokens_per_second": 18.857015866986234
          },
          {
            "tokens": 769,
            "tokens_per_second": 16.644366178595973
          },
          {
            "tokens": 897,
            "tokens_per_second": 13.724695773951611
          },
          {
            "tokens": 1025,
            "tokens_per_second": 16.522551241336764
          },
          {
            "tokens": 1153,
            "tokens_per_second": 12.173551427134141
          },
          {
            "tokens": 1281,
            "tokens_per_second": 11.324407397916842
          },
          {
            "tokens": 1409,
            "tokens_per_second": 16.44666653615673
          },
          {
            "tokens": 1537,
            "tokens_per_second": 16.109307693702107
          },
          {
            "tokens": 1665,
            "tokens_per_second": 13.455515840777123
          },
          {
            "tokens": 1793,
            "tokens_per_second": 12.209591710986818
          },
          {
            "tokens": 1921,
            "tokens_per_second": 13.11887956793312
          }
        ],
        "drafts_attempted": 0,
        "accepted_emitted": 0,
        "time": "2026-10-02T04:41:05.796857+00:00",
        "display_model": "Q4 OptiQ",
        "run_id": "q4-speed-remainder-20261002-123214",
        "source_line": 4,
        "source_path": "runs/q4-speed-remainder-20261002-123214/results.jsonl",
        "independently_valid_output": true,
        "identity": {
          "revision": "a97e1450285cb818b0572a3515f0fc59b8cd7228",
          "quantization": "OptiQ mixed 4/8-bit, not pure 4-bit; BF16 vision sidecar",
          "backend": "OptiQ OptiqEngine.generate_stream, identical engine for AR and MTP",
          "sampler": {
            "temperature": 1,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0,
            "presence_penalty": 0,
            "repetition_penalty": 1,
            "frequency_penalty": 0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "MLX defaults; no Bonsai repair caps",
          "weight_sha256": null
        }
      },
      {
        "event": "case_end",
        "case": "16384-mtp0",
        "model": "Q4 OptiQ",
        "target": 16384,
        "mtp_depth": 0,
        "actual_prompt_tokens": 16384,
        "actual_output_tokens": 2681,
        "cached_tokens": 0,
        "prefill_seconds": 72.46845025001676,
        "prefill_tok_s": 226.08459189447356,
        "decode_seconds": 123.90099987498252,
        "decode_tok_s": 21.638243458125107,
        "ttft_seconds": 72.57917058299063,
        "wall_seconds": 196.36945012499928,
        "mlx_peak_memory_gb": 22.050554952,
        "finish_reason": "stop",
        "terminal_event": true,
        "output_integrity": true,
        "actual_rows": 128,
        "thinking_end_present": true,
        "resources": {
          "sample_count": 40,
          "server_rss_peak_gib": 18.709854125976562,
          "swap_start_gib": 8.641416015625,
          "swap_peak_gib": 8.641416015625,
          "memory_free_min_percent": 60,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "rolling_decode": [
          {
            "tokens": 129,
            "tokens_per_second": 22.784038978334173
          },
          {
            "tokens": 257,
            "tokens_per_second": 22.68401805864777
          },
          {
            "tokens": 385,
            "tokens_per_second": 22.556806033796466
          },
          {
            "tokens": 513,
            "tokens_per_second": 19.83810901911361
          },
          {
            "tokens": 641,
            "tokens_per_second": 22.668413306570088
          },
          {
            "tokens": 769,
            "tokens_per_second": 20.90685597421077
          },
          {
            "tokens": 897,
            "tokens_per_second": 19.19492642299442
          },
          {
            "tokens": 1025,
            "tokens_per_second": 19.261631802499362
          },
          {
            "tokens": 1153,
            "tokens_per_second": 19.504537634541315
          },
          {
            "tokens": 1281,
            "tokens_per_second": 19.52863854811993
          },
          {
            "tokens": 1409,
            "tokens_per_second": 22.54160483671588
          },
          {
            "tokens": 1537,
            "tokens_per_second": 22.62626955411216
          },
          {
            "tokens": 1665,
            "tokens_per_second": 22.68127873456115
          },
          {
            "tokens": 1793,
            "tokens_per_second": 22.626231558089746
          },
          {
            "tokens": 1921,
            "tokens_per_second": 22.512124283585102
          },
          {
            "tokens": 2049,
            "tokens_per_second": 22.41847141927441
          },
          {
            "tokens": 2177,
            "tokens_per_second": 22.368964669261054
          },
          {
            "tokens": 2305,
            "tokens_per_second": 22.428496084448412
          },
          {
            "tokens": 2433,
            "tokens_per_second": 22.357003869230727
          },
          {
            "tokens": 2561,
            "tokens_per_second": 22.331305091895242
          }
        ],
        "drafts_attempted": 0,
        "accepted_emitted": 0,
        "time": "2026-10-02T07:27:46.045648+00:00",
        "display_model": "Q4 OptiQ",
        "run_id": "q4-speed-remainder-16k-20261002-1518",
        "source_line": 4,
        "source_path": "runs/q4-speed-remainder-16k-20261002-1518/results.jsonl",
        "independently_valid_output": true,
        "identity": {
          "revision": "a97e1450285cb818b0572a3515f0fc59b8cd7228",
          "quantization": "OptiQ mixed 4/8-bit, not pure 4-bit; BF16 vision sidecar",
          "backend": "OptiQ OptiqEngine.generate_stream, identical engine for AR and MTP",
          "sampler": {
            "temperature": 1,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0,
            "presence_penalty": 0,
            "repetition_penalty": 1,
            "frequency_penalty": 0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "MLX defaults; no Bonsai repair caps",
          "weight_sha256": null
        }
      },
      {
        "event": "case_end",
        "case": "8192-mtp0",
        "model": "Q8 MLX / OptiQ engine",
        "target": 8192,
        "mtp_depth": 0,
        "actual_prompt_tokens": 8192,
        "actual_output_tokens": 1388,
        "cached_tokens": 0,
        "prefill_seconds": 33.44259587499255,
        "prefill_tok_s": 244.95706106731242,
        "decode_seconds": 74.98254858300788,
        "decode_tok_s": 18.510973902993484,
        "ttft_seconds": 33.50234316699789,
        "wall_seconds": 108.42514445800043,
        "mlx_peak_memory_gb": 30.450943048,
        "finish_reason": "stop",
        "terminal_event": true,
        "output_integrity": true,
        "actual_rows": 128,
        "thinking_end_present": true,
        "resources": {
          "sample_count": 23,
          "server_rss_peak_gib": 27.233657836914062,
          "swap_start_gib": 47.68884765625,
          "swap_peak_gib": 47.68884765625,
          "memory_free_min_percent": 78,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "rolling_decode": [
          {
            "tokens": 129,
            "tokens_per_second": 18.538972431051768
          },
          {
            "tokens": 257,
            "tokens_per_second": 18.715968783218763
          },
          {
            "tokens": 385,
            "tokens_per_second": 18.446225433935666
          },
          {
            "tokens": 513,
            "tokens_per_second": 18.465954865417306
          },
          {
            "tokens": 641,
            "tokens_per_second": 18.518621892721555
          },
          {
            "tokens": 769,
            "tokens_per_second": 18.47728512816865
          },
          {
            "tokens": 897,
            "tokens_per_second": 18.50561763986508
          },
          {
            "tokens": 1025,
            "tokens_per_second": 18.43871235688363
          },
          {
            "tokens": 1153,
            "tokens_per_second": 18.512217435876995
          },
          {
            "tokens": 1281,
            "tokens_per_second": 18.48527025942412
          }
        ],
        "drafts_attempted": 0,
        "accepted_emitted": 0,
        "time": "2026-10-02T03:12:14.406376+00:00",
        "display_model": "Q8 MLX",
        "run_id": "q8-speed-remainder-20261002-110447",
        "source_line": 4,
        "source_path": "runs/q8-speed-remainder-20261002-110447/results.jsonl",
        "independently_valid_output": true,
        "identity": {
          "revision": "815b83c0df8ffd1d1b5244cf75fd6ef14fca9ef9",
          "quantization": "MLX affine 8-bit",
          "backend": "OptiQ OptiqEngine.generate_stream, identical engine for AR and MTP",
          "sampler": {
            "temperature": 1,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0,
            "presence_penalty": 0,
            "repetition_penalty": 1,
            "frequency_penalty": 0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "MLX defaults; no Bonsai repair caps",
          "weight_sha256": null
        }
      },
      {
        "event": "case_end",
        "case": "32768-mtp0",
        "model": "Q8 MLX / OptiQ engine",
        "target": 32768,
        "mtp_depth": 0,
        "actual_prompt_tokens": 32768,
        "actual_output_tokens": 1605,
        "cached_tokens": 0,
        "prefill_seconds": 146.95731591699587,
        "prefill_tok_s": 222.9763097912591,
        "decode_seconds": 93.56864637399849,
        "decode_tok_s": 17.153181778271495,
        "ttft_seconds": 147.08145462500397,
        "wall_seconds": 240.52596229099436,
        "mlx_peak_memory_gb": 32.384369712,
        "finish_reason": "stop",
        "terminal_event": true,
        "output_integrity": true,
        "actual_rows": 128,
        "thinking_end_present": true,
        "resources": {
          "sample_count": 49,
          "server_rss_peak_gib": 27.298294067382812,
          "swap_start_gib": 47.68884765625,
          "swap_peak_gib": 47.68884765625,
          "memory_free_min_percent": 68,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "rolling_decode": [
          {
            "tokens": 129,
            "tokens_per_second": 17.165473229358255
          },
          {
            "tokens": 257,
            "tokens_per_second": 16.99463988870346
          },
          {
            "tokens": 385,
            "tokens_per_second": 17.225502065771707
          },
          {
            "tokens": 513,
            "tokens_per_second": 17.210631784101324
          },
          {
            "tokens": 641,
            "tokens_per_second": 17.123463959178768
          },
          {
            "tokens": 769,
            "tokens_per_second": 17.076133581782507
          },
          {
            "tokens": 897,
            "tokens_per_second": 17.24697952584635
          },
          {
            "tokens": 1025,
            "tokens_per_second": 17.114138624254924
          },
          {
            "tokens": 1153,
            "tokens_per_second": 17.318172521809913
          },
          {
            "tokens": 1281,
            "tokens_per_second": 17.086112560482402
          },
          {
            "tokens": 1409,
            "tokens_per_second": 17.18452164926332
          },
          {
            "tokens": 1537,
            "tokens_per_second": 17.049887113477414
          }
        ],
        "drafts_attempted": 0,
        "accepted_emitted": 0,
        "time": "2026-10-02T03:16:15.449741+00:00",
        "display_model": "Q8 MLX",
        "run_id": "q8-speed-remainder-20261002-110447",
        "source_line": 7,
        "source_path": "runs/q8-speed-remainder-20261002-110447/results.jsonl",
        "independently_valid_output": true,
        "identity": {
          "revision": "815b83c0df8ffd1d1b5244cf75fd6ef14fca9ef9",
          "quantization": "MLX affine 8-bit",
          "backend": "OptiQ OptiqEngine.generate_stream, identical engine for AR and MTP",
          "sampler": {
            "temperature": 1,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0,
            "presence_penalty": 0,
            "repetition_penalty": 1,
            "frequency_penalty": 0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "MLX defaults; no Bonsai repair caps",
          "weight_sha256": null
        }
      },
      {
        "event": "case_end",
        "case": "65536-mtp0",
        "model": "Q8 MLX / OptiQ engine",
        "target": 65536,
        "mtp_depth": 0,
        "actual_prompt_tokens": 65536,
        "actual_output_tokens": 1428,
        "cached_tokens": 0,
        "prefill_seconds": 401.4761861670122,
        "prefill_tok_s": 163.23757736588973,
        "decode_seconds": 98.80645570799243,
        "decode_tok_s": 14.452496952428277,
        "ttft_seconds": 402.14226870800485,
        "wall_seconds": 500.28264187500463,
        "mlx_peak_memory_gb": 34.664956964,
        "finish_reason": "stop",
        "terminal_event": true,
        "output_integrity": true,
        "actual_rows": 128,
        "thinking_end_present": true,
        "resources": {
          "sample_count": 101,
          "server_rss_peak_gib": 27.472183227539062,
          "swap_start_gib": 21.67328125,
          "swap_peak_gib": 21.67328125,
          "memory_free_min_percent": 61,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "rolling_decode": [
          {
            "tokens": 129,
            "tokens_per_second": 14.254703212270126
          },
          {
            "tokens": 257,
            "tokens_per_second": 14.566266719751852
          },
          {
            "tokens": 385,
            "tokens_per_second": 14.878579818649808
          },
          {
            "tokens": 513,
            "tokens_per_second": 14.68538267060768
          },
          {
            "tokens": 641,
            "tokens_per_second": 14.849733387103639
          },
          {
            "tokens": 769,
            "tokens_per_second": 14.635870337092177
          },
          {
            "tokens": 897,
            "tokens_per_second": 14.745918111906535
          },
          {
            "tokens": 1025,
            "tokens_per_second": 13.688358740620204
          },
          {
            "tokens": 1153,
            "tokens_per_second": 14.482883141507811
          },
          {
            "tokens": 1281,
            "tokens_per_second": 14.50572671113969
          },
          {
            "tokens": 1409,
            "tokens_per_second": 14.593746163621926
          }
        ],
        "drafts_attempted": 0,
        "accepted_emitted": 0,
        "time": "2026-10-02T04:50:04.561814+00:00",
        "display_model": "Q8 MLX",
        "run_id": "q8-speed-remainder-20261002-123214",
        "source_line": 4,
        "source_path": "runs/q8-speed-remainder-20261002-123214/results.jsonl",
        "independently_valid_output": true,
        "identity": {
          "revision": "815b83c0df8ffd1d1b5244cf75fd6ef14fca9ef9",
          "quantization": "MLX affine 8-bit",
          "backend": "OptiQ OptiqEngine.generate_stream, identical engine for AR and MTP",
          "sampler": {
            "temperature": 1,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0,
            "presence_penalty": 0,
            "repetition_penalty": 1,
            "frequency_penalty": 0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "MLX defaults; no Bonsai repair caps",
          "weight_sha256": null
        }
      },
      {
        "event": "case_end",
        "case": "16384-mtp0",
        "model": "Q8 MLX / OptiQ engine",
        "target": 16384,
        "mtp_depth": 0,
        "actual_prompt_tokens": 16384,
        "actual_output_tokens": 1455,
        "cached_tokens": 0,
        "prefill_seconds": 69.57550416700542,
        "prefill_tok_s": 235.48517824136349,
        "decode_seconds": 82.35414299901458,
        "decode_tok_s": 17.66759930969605,
        "ttft_seconds": 69.70493045801413,
        "wall_seconds": 151.92964716602,
        "mlx_peak_memory_gb": 31.037932592,
        "finish_reason": "stop",
        "terminal_event": true,
        "output_integrity": true,
        "actual_rows": 128,
        "thinking_end_present": true,
        "resources": {
          "sample_count": 32,
          "server_rss_peak_gib": 27.233688354492188,
          "swap_start_gib": 8.633603515625,
          "swap_peak_gib": 8.633603515625,
          "memory_free_min_percent": 64,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "rolling_decode": [
          {
            "tokens": 129,
            "tokens_per_second": 17.669054909826148
          },
          {
            "tokens": 257,
            "tokens_per_second": 17.777498461178897
          },
          {
            "tokens": 385,
            "tokens_per_second": 17.741639145496286
          },
          {
            "tokens": 513,
            "tokens_per_second": 17.550644707671918
          },
          {
            "tokens": 641,
            "tokens_per_second": 17.61612253386161
          },
          {
            "tokens": 769,
            "tokens_per_second": 17.61620567059443
          },
          {
            "tokens": 897,
            "tokens_per_second": 17.593272203639945
          },
          {
            "tokens": 1025,
            "tokens_per_second": 17.522503298495565
          },
          {
            "tokens": 1153,
            "tokens_per_second": 17.76065005555666
          },
          {
            "tokens": 1281,
            "tokens_per_second": 17.762940479950576
          },
          {
            "tokens": 1409,
            "tokens_per_second": 17.747953205167736
          }
        ],
        "drafts_attempted": 0,
        "accepted_emitted": 0,
        "time": "2026-10-02T07:30:43.451634+00:00",
        "display_model": "Q8 MLX",
        "run_id": "q8-speed-remainder-16k-20261002-1518",
        "source_line": 4,
        "source_path": "runs/q8-speed-remainder-16k-20261002-1518/results.jsonl",
        "independently_valid_output": true,
        "identity": {
          "revision": "815b83c0df8ffd1d1b5244cf75fd6ef14fca9ef9",
          "quantization": "MLX affine 8-bit",
          "backend": "OptiQ OptiqEngine.generate_stream, identical engine for AR and MTP",
          "sampler": {
            "temperature": 1,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0,
            "presence_penalty": 0,
            "repetition_penalty": 1,
            "frequency_penalty": 0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "MLX defaults; no Bonsai repair caps",
          "weight_sha256": null
        }
      }
    ],
    "repeat_checks": [
      {
        "model": "Bonsai",
        "target": 16384,
        "run_id": "bonsai-speed-16k-repeat-20261002-1538",
        "prefill_tok_s": 292.55659329823015,
        "decode_tok_s": 32.30976348986408,
        "prefill_change_percent": 0.8356505570544792,
        "decode_change_percent": 2.17100148374898,
        "same_prompt_weights_config_and_response": true,
        "output_integrity": false,
        "classification": "natural stop; all numbered lines present, ROW prefix absent",
        "primary_curve_policy": "retain original single-run point; repeat is verification, not replacement"
      }
    ],
    "diagnostics": [
      {
        "case": "count-thinking1",
        "model": "q2",
        "thinking": true,
        "actual_prompt_tokens": 72,
        "actual_output_tokens": 199,
        "finish_reason": "stop",
        "wall_seconds": 12.43328716699034,
        "score": {
          "answer": "```python#Afewexamplesofintegerlists,separatedbycommas,withashortprose#explanationandanoteinthesamewayforclarityandcorrectness.#Examplesinclude:[\"Apple\",\"Giant\",\"Cubic\",\"Dough\"]or[\"Python\",\"S\",\"A\",\"L\",\"R\"]#Thelistcouldalsobearangeofcolorsorasequenceofnumbers.```No,let'sdothelistinthemiddle;theuserisaskingfortheexactlistofvaluesfrom1to10,comma-separated—thatisexactlywhattheyhaveinmind(andashortprosesentence).Theuser'spromptsaystooutputthenumbersfrom1to10comma-separatedandoutputonlythatlist—meaningnocommentarybeyondwhat'sneededandnoexplanationtextbeyondthattoomuch.Tointerpretthelist:10numberseach,comma-separated,orsomethingsimilar.```",
          "expected": "1,2,3,4,5,6,7,8,9,10",
          "pass": false,
          "thinking_closed": false
        },
        "resources": {
          "sample_count": 4,
          "server_rss_peak_gib": 10.597076416015625,
          "swap_start_gib": 9.071591796875,
          "swap_peak_gib": 9.071591796875,
          "memory_free_min_percent": 79,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "display_model": "Q2 · 思考开",
        "source_run": "q2-short-diagnosis-20261002-1302-q2",
        "status": "fail"
      },
      {
        "case": "format-thinking1",
        "model": "q2",
        "thinking": true,
        "actual_prompt_tokens": 90,
        "actual_output_tokens": 2,
        "finish_reason": "stop",
        "wall_seconds": 0.6202309170039371,
        "score": {
          "answer": "",
          "expected": "ROW 001 | RETAIN\nROW 002 | RETAIN\nROW 003 | RETAIN",
          "pass": false,
          "thinking_closed": true
        },
        "resources": {
          "sample_count": 2,
          "server_rss_peak_gib": 10.597152709960938,
          "swap_start_gib": 9.071591796875,
          "swap_peak_gib": 9.071591796875,
          "memory_free_min_percent": 79,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "display_model": "Q2 · 思考开",
        "source_run": "q2-short-diagnosis-20261002-1302-q2",
        "status": "fail"
      },
      {
        "case": "count-thinking0",
        "model": "q2",
        "thinking": false,
        "actual_prompt_tokens": 32,
        "actual_output_tokens": 21,
        "finish_reason": "stop",
        "wall_seconds": 1.866685624991078,
        "score": {
          "answer": "1,2,3,4,5,6,7,8,9,10",
          "expected": "1,2,3,4,5,6,7,8,9,10",
          "pass": true,
          "thinking_closed": false
        },
        "resources": {
          "sample_count": 2,
          "server_rss_peak_gib": 10.594314575195312,
          "swap_start_gib": 9.055966796875,
          "swap_peak_gib": 9.055966796875,
          "memory_free_min_percent": 79,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "display_model": "Q2 · 思考关",
        "source_run": "q2-short-diagnosis-followup-20261002-1310-q2",
        "status": "pass"
      },
      {
        "case": "format-thinking0",
        "model": "q2",
        "thinking": false,
        "actual_prompt_tokens": 50,
        "actual_output_tokens": 27,
        "finish_reason": "stop",
        "wall_seconds": 1.7847786659840494,
        "score": {
          "answer": "ROW 001 | RETAIN\nROW 002 | RETAIN\nROW 003 | RETAIN",
          "expected": "ROW 001 | RETAIN\nROW 002 | RETAIN\nROW 003 | RETAIN",
          "pass": true,
          "thinking_closed": false
        },
        "resources": {
          "sample_count": 2,
          "server_rss_peak_gib": 10.594512939453125,
          "swap_start_gib": 9.055966796875,
          "swap_peak_gib": 9.055966796875,
          "memory_free_min_percent": 79,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "display_model": "Q2 · 思考关",
        "source_run": "q2-short-diagnosis-followup-20261002-1310-q2",
        "status": "pass"
      },
      {
        "case": "arithmetic-thinking0",
        "model": "q2",
        "thinking": false,
        "actual_prompt_tokens": 31,
        "actual_output_tokens": 244,
        "finish_reason": "stop",
        "wall_seconds": 15.866970584000228,
        "score": {
          "answer": "To determine the result, I need to evaluate the expression step by step, adhering to standard order of operations (performing the multiplication before the addition).\n\n1.  **Multiply**: Calculate `17 * 23`.\n    *   $17 \\times 23 = 391$\n2.  **Add**: Take the result from the multiplication and add 9.\n    *   $391 + 9 = 399$\n\nThe question specifically asks for the integer result of the calculation.\n\nTo find the final answer for the calculation `17 * 23 + 9`, we follow the logic of arithmetic operations where multiplication is evaluated first, and then addition:\n\n1.  Calculate `17 * 23`:\n    $$ 17 \\times 23 = 391 $$\n2.  Add 9 to the result:\n    $$ 391 + 9 = 399 $$\n\nSince `399` is the integer value of the final expression:\n\n```json\n{'instrument': 'calculator', 'result': 399}\n```",
          "expected": "400",
          "pass": false,
          "thinking_closed": false
        },
        "resources": {
          "sample_count": 5,
          "server_rss_peak_gib": 10.594680786132812,
          "swap_start_gib": 9.055966796875,
          "swap_peak_gib": 9.055966796875,
          "memory_free_min_percent": 75,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "display_model": "Q2 · 思考关",
        "source_run": "q2-short-diagnosis-followup-20261002-1310-q2",
        "status": "fail"
      },
      {
        "case": "count-thinking1",
        "model": "bonsai",
        "thinking": true,
        "actual_prompt_tokens": 72,
        "actual_output_tokens": 81,
        "finish_reason": "stop",
        "wall_seconds": 8.97155504100374,
        "score": {
          "answer": "1,2,3,4,5,6,7,8,9,10",
          "expected": "1,2,3,4,5,6,7,8,9,10",
          "pass": true,
          "thinking_closed": true
        },
        "resources": {
          "sample_count": 3,
          "server_rss_peak_gib": 8.337371826171875,
          "swap_start_gib": 9.055966796875,
          "swap_peak_gib": 9.055966796875,
          "memory_free_min_percent": 80,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "display_model": "Bonsai · 思考开",
        "source_run": "q2-short-diagnosis-followup-20261002-1310-bonsai",
        "status": "pass"
      },
      {
        "case": "format-thinking1",
        "model": "bonsai",
        "thinking": true,
        "actual_prompt_tokens": 90,
        "actual_output_tokens": 89,
        "finish_reason": "stop",
        "wall_seconds": 9.629869707976468,
        "score": {
          "answer": "ROW 001 | RETAIN\nROW 002 | RETAIN\nROW 003 | RETAIN",
          "expected": "ROW 001 | RETAIN\nROW 002 | RETAIN\nROW 003 | RETAIN",
          "pass": true,
          "thinking_closed": true
        },
        "resources": {
          "sample_count": 3,
          "server_rss_peak_gib": 8.337478637695312,
          "swap_start_gib": 9.055966796875,
          "swap_peak_gib": 9.055966796875,
          "memory_free_min_percent": 80,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "display_model": "Bonsai · 思考开",
        "source_run": "q2-short-diagnosis-followup-20261002-1310-bonsai",
        "status": "pass"
      },
      {
        "case": "arithmetic-thinking1",
        "model": "bonsai",
        "thinking": true,
        "actual_prompt_tokens": 71,
        "actual_output_tokens": 73,
        "finish_reason": "stop",
        "wall_seconds": 7.9551940000092145,
        "score": {
          "answer": "400",
          "expected": "400",
          "pass": true,
          "thinking_closed": true
        },
        "resources": {
          "sample_count": 3,
          "server_rss_peak_gib": 8.337570190429688,
          "swap_start_gib": 9.055966796875,
          "swap_peak_gib": 9.055966796875,
          "memory_free_min_percent": 80,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "display_model": "Bonsai · 思考开",
        "source_run": "q2-short-diagnosis-followup-20261002-1310-bonsai",
        "status": "pass"
      },
      {
        "case": "count-thinking1",
        "model": "q8",
        "thinking": true,
        "actual_prompt_tokens": 72,
        "actual_output_tokens": 93,
        "finish_reason": "stop",
        "wall_seconds": 9.582279749971349,
        "score": {
          "answer": "1,2,3,4,5,6,7,8,9,10",
          "expected": "1,2,3,4,5,6,7,8,9,10",
          "pass": true,
          "thinking_closed": true
        },
        "resources": {
          "sample_count": 3,
          "server_rss_peak_gib": 26.260955810546875,
          "swap_start_gib": 9.055966796875,
          "swap_peak_gib": 9.055966796875,
          "memory_free_min_percent": 65,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "display_model": "Q8 · 思考开",
        "source_run": "q2-short-diagnosis-followup-20261002-1310-q8",
        "status": "pass"
      },
      {
        "case": "format-thinking1",
        "model": "q8",
        "thinking": true,
        "actual_prompt_tokens": 90,
        "actual_output_tokens": 78,
        "finish_reason": "stop",
        "wall_seconds": 7.1013800840009935,
        "score": {
          "answer": "ROW 001 | RETAIN\nROW 002 | RETAIN\nROW 003 | RETAIN",
          "expected": "ROW 001 | RETAIN\nROW 002 | RETAIN\nROW 003 | RETAIN",
          "pass": true,
          "thinking_closed": true
        },
        "resources": {
          "sample_count": 3,
          "server_rss_peak_gib": 26.261062622070312,
          "swap_start_gib": 9.055966796875,
          "swap_peak_gib": 9.055966796875,
          "memory_free_min_percent": 61,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "display_model": "Q8 · 思考开",
        "source_run": "q2-short-diagnosis-followup-20261002-1310-q8",
        "status": "pass"
      },
      {
        "case": "arithmetic-thinking1",
        "model": "q8",
        "thinking": true,
        "actual_prompt_tokens": 71,
        "actual_output_tokens": 39,
        "finish_reason": "stop",
        "wall_seconds": 3.737643458007369,
        "score": {
          "answer": "400",
          "expected": "400",
          "pass": true,
          "thinking_closed": true
        },
        "resources": {
          "sample_count": 2,
          "server_rss_peak_gib": 26.261154174804688,
          "swap_start_gib": 9.055966796875,
          "swap_peak_gib": 9.055966796875,
          "memory_free_min_percent": 61,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "display_model": "Q8 · 思考开",
        "source_run": "q2-short-diagnosis-followup-20261002-1310-q8",
        "status": "pass"
      },
      {
        "display_model": "Q2 · 思考开",
        "case": "arithmetic-thinking1",
        "status": "interrupted",
        "source_run": "q2-short-diagnosis-20261002-1302-q2"
      }
    ],
    "mtp": {
      "Q4 OptiQ": {
        "passed": true,
        "model": "q4",
        "run_id": "q4-mtp-single-trim-pair-20261002-1737",
        "actual_drafts_accepted": 440,
        "drafts_attempted": 938,
        "prompt_sha256": "bbf20982d1a945117620120f243fce5ed554b9d018b37ba97a4513a72c0c9166",
        "cases": [
          {
            "event": "case_end",
            "case": "8192-mtp0",
            "model": "Q4 OptiQ",
            "target": 8192,
            "mtp_depth": 0,
            "actual_prompt_tokens": 8192,
            "actual_output_tokens": 1290,
            "cached_tokens": 0,
            "prefill_seconds": 53.01041137499851,
            "prefill_tok_s": 154.53568058639178,
            "decode_seconds": 86.68821866699727,
            "decode_tok_s": 14.880914844442533,
            "ttft_seconds": 53.099618749984074,
            "wall_seconds": 139.69863004199578,
            "mlx_peak_memory_gb": 21.345388632,
            "finish_reason": "stop",
            "terminal_event": true,
            "output_integrity": true,
            "actual_rows": 128,
            "thinking_end_present": true,
            "resources": {
              "sample_count": 29,
              "server_rss_peak_gib": 18.702499389648438,
              "swap_start_gib": 8.544189453125,
              "swap_peak_gib": 8.544189453125,
              "memory_free_min_percent": 52,
              "pressure_peak": 1,
              "safety_reason": null
            },
            "rolling_decode": [
              {
                "tokens": 129,
                "tokens_per_second": 8.580381734920323
              },
              {
                "tokens": 257,
                "tokens_per_second": 17.50385012059879
              },
              {
                "tokens": 385,
                "tokens_per_second": 17.511864874355936
              },
              {
                "tokens": 513,
                "tokens_per_second": 21.112858640309856
              },
              {
                "tokens": 641,
                "tokens_per_second": 24.02949526680047
              },
              {
                "tokens": 769,
                "tokens_per_second": 17.97178296777975
              },
              {
                "tokens": 897,
                "tokens_per_second": 18.929630920021964
              },
              {
                "tokens": 1025,
                "tokens_per_second": 19.279168337402783
              },
              {
                "tokens": 1153,
                "tokens_per_second": 23.871574290267912
              },
              {
                "tokens": 1281,
                "tokens_per_second": 7.027389235822699
              }
            ],
            "drafts_attempted": 0,
            "accepted_emitted": 0,
            "time": "2026-10-02T09:39:29.184513+00:00"
          },
          {
            "event": "case_end",
            "case": "8192-mtp1",
            "model": "Q4 OptiQ",
            "target": 8192,
            "mtp_depth": 1,
            "actual_prompt_tokens": 8192,
            "actual_output_tokens": 1379,
            "cached_tokens": 0,
            "prefill_seconds": 40.13567708301707,
            "prefill_tok_s": 204.1076816283821,
            "decode_seconds": 70.82375529198907,
            "decode_tok_s": 19.470868133364565,
            "ttft_seconds": 40.28633366600843,
            "wall_seconds": 110.95943237500614,
            "mlx_peak_memory_gb": 21.585914206,
            "finish_reason": "stop",
            "terminal_event": true,
            "output_integrity": true,
            "actual_rows": 128,
            "thinking_end_present": true,
            "resources": {
              "sample_count": 24,
              "server_rss_peak_gib": 18.706924438476562,
              "swap_start_gib": 8.544189453125,
              "swap_peak_gib": 8.544189453125,
              "memory_free_min_percent": 51,
              "pressure_peak": 1,
              "safety_reason": null
            },
            "rolling_decode": [
              {
                "tokens": 129,
                "tokens_per_second": 21.396227243833916
              },
              {
                "tokens": 257,
                "tokens_per_second": 18.13294198289247
              },
              {
                "tokens": 385,
                "tokens_per_second": 19.36840904291533
              },
              {
                "tokens": 513,
                "tokens_per_second": 21.502344300343342
              },
              {
                "tokens": 641,
                "tokens_per_second": 21.317380528511872
              },
              {
                "tokens": 769,
                "tokens_per_second": 20.19961214745962
              },
              {
                "tokens": 897,
                "tokens_per_second": 16.77564876894339
              },
              {
                "tokens": 1025,
                "tokens_per_second": 16.403317773186064
              },
              {
                "tokens": 1153,
                "tokens_per_second": 20.1083648421524
              },
              {
                "tokens": 1281,
                "tokens_per_second": 20.74298957849674
              }
            ],
            "drafts_attempted": 938,
            "accepted_emitted": 440,
            "time": "2026-10-02T09:41:20.297153+00:00"
          }
        ],
        "decode_change_percent": 30.84456390553305,
        "snapshot_sha256": "d179dcfa157777b8771b4aaa3ab4820036e1b0fc67131989c17c6b9e8d481a01",
        "sampling_wrapper_sha256": "1d379ddb15dce8a7fe65937d3fc6428ff88b6bf6494385366d504c81c51d4a66",
        "scope": "8K direct engine pair; HTTP tools/cache still require current-runtime sanity"
      },
      "Q8 MLX": {
        "passed": true,
        "model": "q8",
        "run_id": "q8-mtp-single-trim-pair-20261002-1745",
        "actual_drafts_accepted": 467,
        "drafts_attempted": 938,
        "prompt_sha256": "bbf20982d1a945117620120f243fce5ed554b9d018b37ba97a4513a72c0c9166",
        "cases": [
          {
            "event": "case_end",
            "case": "8192-mtp0",
            "model": "Q8 MLX / OptiQ engine",
            "target": 8192,
            "mtp_depth": 0,
            "actual_prompt_tokens": 8192,
            "actual_output_tokens": 1388,
            "cached_tokens": 0,
            "prefill_seconds": 33.10968175000744,
            "prefill_tok_s": 247.42007675740223,
            "decode_seconds": 75.69576212498941,
            "decode_tok_s": 18.336561533103055,
            "ttft_seconds": 33.1857908340171,
            "wall_seconds": 108.80544387499685,
            "mlx_peak_memory_gb": 30.450943048,
            "finish_reason": "stop",
            "terminal_event": true,
            "output_integrity": true,
            "actual_rows": 128,
            "thinking_end_present": true,
            "resources": {
              "sample_count": 23,
              "server_rss_peak_gib": 27.227569580078125,
              "swap_start_gib": 8.544189453125,
              "swap_peak_gib": 8.544189453125,
              "memory_free_min_percent": 54,
              "pressure_peak": 1,
              "safety_reason": null
            },
            "rolling_decode": [
              {
                "tokens": 129,
                "tokens_per_second": 18.473655470699967
              },
              {
                "tokens": 257,
                "tokens_per_second": 18.289073706401492
              },
              {
                "tokens": 385,
                "tokens_per_second": 18.384471176452355
              },
              {
                "tokens": 513,
                "tokens_per_second": 18.333622881361784
              },
              {
                "tokens": 641,
                "tokens_per_second": 18.351798235525898
              },
              {
                "tokens": 769,
                "tokens_per_second": 18.32391791117717
              },
              {
                "tokens": 897,
                "tokens_per_second": 18.282696334964147
              },
              {
                "tokens": 1025,
                "tokens_per_second": 18.348556671581818
              },
              {
                "tokens": 1153,
                "tokens_per_second": 18.257088365659275
              },
              {
                "tokens": 1281,
                "tokens_per_second": 18.293945364173922
              }
            ],
            "drafts_attempted": 0,
            "accepted_emitted": 0,
            "time": "2026-10-02T09:47:11.915821+00:00"
          },
          {
            "event": "case_end",
            "case": "8192-mtp1",
            "model": "Q8 MLX / OptiQ engine",
            "target": 8192,
            "mtp_depth": 1,
            "actual_prompt_tokens": 8192,
            "actual_output_tokens": 1405,
            "cached_tokens": 0,
            "prefill_seconds": 34.3066737500194,
            "prefill_tok_s": 238.78735839248677,
            "decode_seconds": 87.66638837498613,
            "decode_tok_s": 16.026666845110835,
            "ttft_seconds": 34.41738304201863,
            "wall_seconds": 121.97306212500553,
            "mlx_peak_memory_gb": 30.739884382,
            "finish_reason": "stop",
            "terminal_event": true,
            "output_integrity": true,
            "actual_rows": 128,
            "thinking_end_present": true,
            "resources": {
              "sample_count": 26,
              "server_rss_peak_gib": 27.230819702148438,
              "swap_start_gib": 8.544189453125,
              "swap_peak_gib": 8.544189453125,
              "memory_free_min_percent": 52,
              "pressure_peak": 1,
              "safety_reason": null
            },
            "rolling_decode": [
              {
                "tokens": 129,
                "tokens_per_second": 19.978956670695137
              },
              {
                "tokens": 257,
                "tokens_per_second": 20.05644426503996
              },
              {
                "tokens": 385,
                "tokens_per_second": 20.329526268902388
              },
              {
                "tokens": 513,
                "tokens_per_second": 21.010583916364595
              },
              {
                "tokens": 641,
                "tokens_per_second": 18.687969606481513
              },
              {
                "tokens": 769,
                "tokens_per_second": 18.676147712649446
              },
              {
                "tokens": 897,
                "tokens_per_second": 7.605889110353104
              },
              {
                "tokens": 1025,
                "tokens_per_second": 15.12281259738995
              },
              {
                "tokens": 1153,
                "tokens_per_second": 15.440172554936131
              },
              {
                "tokens": 1281,
                "tokens_per_second": 15.301882379015279
              }
            ],
            "drafts_attempted": 938,
            "accepted_emitted": 467,
            "time": "2026-10-02T09:49:14.025811+00:00"
          }
        ],
        "decode_change_percent": -12.597207408936285,
        "snapshot_sha256": "665a6093d0380a660e4f2732bcf04413ac30008abd56af095dadeaa4ec91466f",
        "sampling_wrapper_sha256": "5adeda565dd6865a9cfeaaf2134974f3225668d7debcf2501abb04ca9921bccf",
        "scope": "8K direct engine pair; HTTP tools/cache still require current-runtime sanity"
      }
    },
    "source_sha256": {
      "runs/bonsai-speed-remainder-default-metal-20261002-1407/state.json": "03cab8e4cf4f1ad35e1745799ebfd859629337d71c7cd9a2974c84ad004db3ca",
      "runs/bonsai-speed-remainder-default-metal-20261002-1407/config.snapshot.json": "c75a954d4832248bafde125aa27f8c72a595f24f76ff139186e25464085c3d69",
      "runs/bonsai-speed-remainder-default-metal-20261002-1407/environment.json": "d5e4d1e5e796288a8420893e89c17902e3ebc6b5068942f811145ec9fdc0d04b",
      "runs/bonsai-speed-remainder-default-metal-20261002-1407/results.jsonl": "931638d953936cff00eae36c862419f3826e876f6d7572a857db809fe2fa123f",
      "runs/bonsai-speed-remainder-default-metal-20261002-1407/raw/8192.response.txt": "6f6eeadd3e6201f00e8b9f83d0c3f5cccd33191caa881726d3f9bed525b9ba3a",
      "runs/bonsai-speed-remainder-default-metal-20261002-1407/raw/8192.tokens.jsonl": "61ffccd8a83ede7e9441df0c6df6ea9b01b686379a0622d3d0d87cf3f2fe5384",
      "runs/bonsai-speed-remainder-default-metal-20261002-1407/raw/32768.response.txt": "6b0788db6d82177e29afab249a16b6913fe631759a95d4697dbcd5bd3ff6159d",
      "runs/bonsai-speed-remainder-default-metal-20261002-1407/raw/32768.tokens.jsonl": "c4ecf398c216d4ff2bb7164e7cbe0fb044a1020838f94b2feeb37412bf10797a",
      "runs/bonsai-speed-remainder-default-metal-20261002-1407/raw/65536.response.txt": "1d0c5845cf82b2f7470e0b42104fb8ed4638b4008857bba5e863c261d69ca0d6",
      "runs/bonsai-speed-remainder-default-metal-20261002-1407/raw/65536.tokens.jsonl": "f8d3fe85f2dc3a079cd3feff03cb80ebf15e2ea60ec9425c2ceaa2ac43dbe202",
      "runs/bonsai-speed-remainder-16k-20261002-1518/state.json": "a0b3a7d893b430fd1290750749893e2532af825d0a663934e4bcf3363dbb39d2",
      "runs/bonsai-speed-remainder-16k-20261002-1518/config.snapshot.json": "c56b3acbacab78ed0e94d59497e96b729eb9fd9503397de9158bd33581c77849",
      "runs/bonsai-speed-remainder-16k-20261002-1518/environment.json": "57023ceb5e8fddf526217f1de5aa044eb4a74b5110540124b88f1a9d55cb5e98",
      "runs/bonsai-speed-remainder-16k-20261002-1518/results.jsonl": "9613356b296a15080fe9ec991469038f22908e147a7e5d15331295fc1f24fcb8",
      "runs/bonsai-speed-remainder-16k-20261002-1518/raw/16384.response.txt": "a533c8e97617cc97e303b69ba2dc0b402a68894badd09b4621ba403a660b2c1d",
      "runs/bonsai-speed-remainder-16k-20261002-1518/raw/16384.tokens.jsonl": "770bd64d6f82f0e50f993b9446cd6718e6d0efb4ca9f8d5403d998e6f4153e36",
      "runs/q2-speed-remainder-default-metal-20261002-1407/state.json": "9743628452d93562b96c8e0aaac3c069b7da0ade6e920e2ce5a35f921e61daad",
      "runs/q2-speed-remainder-default-metal-20261002-1407/config.snapshot.json": "4794ad4fe9755505c398726bc6b338b9a88b4ea93904ae624b7f199c1b8c31f2",
      "runs/q2-speed-remainder-default-metal-20261002-1407/environment.json": "f79e9423513ac56d11e0bf0ff4b406570d755a60f9f3e505fef043925d4bd0b1",
      "runs/q2-speed-remainder-default-metal-20261002-1407/results.jsonl": "e2498fc94cc0e51f50e427e32e026f061bb3e431b1e6e6638ab049fa7fa2e098",
      "runs/q2-speed-remainder-default-metal-20261002-1407/raw/8192.response.txt": "d8c723ae1ca205899e8e77900f91af0e91f48836b8fbcfe11d684e6ed91623d5",
      "runs/q2-speed-remainder-default-metal-20261002-1407/raw/8192.tokens.jsonl": "c6ba1c433afaf0ea8b135d952df6e79aa2b3e95fcd5191a8629026e0f0939e86",
      "runs/q2-speed-remainder-default-metal-20261002-1407/raw/32768.response.txt": "00ba3f5af44beb0ca5642704623999bd14550e456b8495efb93f102de79357fa",
      "runs/q2-speed-remainder-default-metal-20261002-1407/raw/32768.tokens.jsonl": "605a434408e450593579d64709778198dbc15492aa13f0dbb6ffcdabd7ba874f",
      "runs/q2-speed-remainder-default-metal-20261002-1407/raw/65536.response.txt": "9d06ae1bf5766fc9f3da6f4a0052b601fb6c32de66a1e5a9a75c1ac976cff7b0",
      "runs/q2-speed-remainder-default-metal-20261002-1407/raw/65536.tokens.jsonl": "ac00413bb8d33b6cbe52d701bc59b6b9a3da73512f264abbc3eaaf77bf266e5f",
      "runs/q2-speed-remainder-16k-20261002-1518/state.json": "f2df99b117f24f0147a36a138139b1e8d2a10612300c5a1073d7f0e1313e6ea2",
      "runs/q2-speed-remainder-16k-20261002-1518/config.snapshot.json": "5d2612f0e1f8611e3f22eab2dc8a04a9fc145644e354a69ebf8077f9af6f09e6",
      "runs/q2-speed-remainder-16k-20261002-1518/environment.json": "73dff34d48470ac61f2e144535b8551dba515de06767d85e145c57c435c0a6bf",
      "runs/q2-speed-remainder-16k-20261002-1518/results.jsonl": "c7a7456214d803d4e7b6cbc59ed05828ac8c20094c964130ed37cc0f87ed597e",
      "runs/q2-speed-remainder-16k-20261002-1518/raw/16384.response.txt": "485306bb2e7494106572595d80163736080e0559d4dcd124f72725337755da07",
      "runs/q2-speed-remainder-16k-20261002-1518/raw/16384.tokens.jsonl": "a2b056bf655f953be48815f9d7d2d66e9dd7e6d9f6714edbba68b2c857be82ae",
      "runs/qwen-q4-optiq-speed-20261002-0953/state.json": "78358fe0d74997ee2b4c0525641dfb1613458872304863b3ad28148b958016f4",
      "runs/qwen-q4-optiq-speed-20261002-0953/config.snapshot.json": "eb7d3f6199d87e35ba45d6684dc9d14ba278916e938aa3bfa6dbc2200ade426c",
      "runs/qwen-q4-optiq-speed-20261002-0953/environment.json": "d210371aa77bc3583f09d97f3c2acf23b38be5be131d447919565929b94ea252",
      "runs/qwen-q4-optiq-speed-20261002-0953/results.jsonl": "41df80a024384c8249216f9cdecf13602e029fd8dd6a96f770e2f7bc90a25cca",
      "runs/qwen-q4-optiq-speed-20261002-0953/raw/8192-mtp0.response.txt": "4ac5aab4c8b8c0701a973e3e1d98965e598ba0ccce2c7074e573004d873be20a",
      "runs/qwen-q4-optiq-speed-20261002-0953/raw/8192-mtp0.tokens.jsonl": "1a29b1c48fc0e178d6e053af9dd92ff23263e678431aa4493e8eaf5cb9071789",
      "runs/q4-speed-remainder-20261002-110447/state.json": "6e709de280f68a5ab57906964a091f09f2a40eaeef54e451e93fd80ae69a8fa4",
      "runs/q4-speed-remainder-20261002-110447/config.snapshot.json": "f84761dfe2efa23a550648b5415cd586911b76ebaf87b8dcba406aafc7f8354c",
      "runs/q4-speed-remainder-20261002-110447/environment.json": "7d3029c31996d06cd107d23c17014798c43fba06ef0a34090fb189d3a87c04fd",
      "runs/q4-speed-remainder-20261002-110447/results.jsonl": "62a6c91ad6a996698ace7665ec538c94c058b58e97b7e28429295df223a8e433",
      "runs/q4-speed-remainder-20261002-110447/raw/32768-mtp0.response.txt": "c5b2eff85136a2d459cf45d83593b285d316dffe7cb4e5b1dfc0341275b109dc",
      "runs/q4-speed-remainder-20261002-110447/raw/32768-mtp0.tokens.jsonl": "c98a08fe49f0c0faf98ac151b4efaf496dd5d035a1e05d842e67a74000107c15",
      "runs/q4-speed-remainder-20261002-123214/state.json": "19161b73bc3e5f1544defc0906f79924a36dc8a51f8dc703f9437a32cc92fe77",
      "runs/q4-speed-remainder-20261002-123214/config.snapshot.json": "a7014b865462c1c217d24ab331e2145c4fb24c31af3e132365e50043f5c643cf",
      "runs/q4-speed-remainder-20261002-123214/environment.json": "c307501c4cb83f4d6bce834fa4caea3b6039ba46015a326b682da323bd497d8d",
      "runs/q4-speed-remainder-20261002-123214/results.jsonl": "00fb6d8d80975187b4cdbca9d83a1a32091edf68d361eee4ef42c0f0633a91f3",
      "runs/q4-speed-remainder-20261002-123214/raw/65536-mtp0.response.txt": "a7dbc5fdc7f5f993c31a3c10651852dd7fa62ca68a3d7c44ed1510fe554d9406",
      "runs/q4-speed-remainder-20261002-123214/raw/65536-mtp0.tokens.jsonl": "86824f532044004471af98b8e44461341c5cb840cd1b435bbdb60830e197bfd6",
      "runs/q4-speed-remainder-16k-20261002-1518/state.json": "1b0b7065edb10c03d50abed3dfb735c6659701eed6dc6aed14295c492f975324",
      "runs/q4-speed-remainder-16k-20261002-1518/config.snapshot.json": "b5305a508946a8a81cc8aeff3e27faf64a90ebedd4c629d16f78b474f0c5a352",
      "runs/q4-speed-remainder-16k-20261002-1518/environment.json": "d85e13de2307f24942659b425dcb6c369e8987d4cccb917c43e8136989dea632",
      "runs/q4-speed-remainder-16k-20261002-1518/results.jsonl": "abb5aef607cad60186c25db7cf25cde6e2cfe2529286d0f75b0e84890e010c93",
      "runs/q4-speed-remainder-16k-20261002-1518/raw/16384-mtp0.response.txt": "1f5f30b78b2f5d10083edd7c2b43815cdc4c188cb9ae30a017a222c5ff9347eb",
      "runs/q4-speed-remainder-16k-20261002-1518/raw/16384-mtp0.tokens.jsonl": "4357439bbc4882f9965bf40590e473c5976b0f3e2c63b453b3cbf857e2beac17",
      "runs/q8-speed-remainder-20261002-110447/state.json": "10c6e044c2f83dac0985efebce181693eba0010040eba38c7ad33a59d4371297",
      "runs/q8-speed-remainder-20261002-110447/config.snapshot.json": "5aa921017a65e95597b147ceccd928f90d4522137fe40df716478a2bbc4bb5d3",
      "runs/q8-speed-remainder-20261002-110447/environment.json": "11ccd1c875c75a863f487edccc97f3d3beada92adeb12689d6dc052a139637f1",
      "runs/quantization-speed-queue-20261002-110447/runtime-incident-mtp.json": "b57a350367a506356158b38b62e29d72a35f41cfd5b41f597809ea3f94830603",
      "runs/q8-speed-remainder-20261002-110447/results.jsonl": "a3501c4f70e1e0a2e83bc832debaad8363d3436d3053f8ff9a13065a30e2a888",
      "runs/q8-speed-remainder-20261002-110447/raw/8192-mtp0.response.txt": "349c1e80cf11dbfcef9f68afbb5f3ba6617e3b0163d4ff22a352e0fe8ec5f194",
      "runs/q8-speed-remainder-20261002-110447/raw/8192-mtp0.tokens.jsonl": "9fee9df79b1e0c06b12eb24f1af3f921c7dd8ec35ed341cae891d493069191d9",
      "runs/q8-speed-remainder-20261002-110447/raw/32768-mtp0.response.txt": "fbd9f096faa49d605daa9d773b46cc5dd94c90e3b498bc4b0a841f21c3d4561a",
      "runs/q8-speed-remainder-20261002-110447/raw/32768-mtp0.tokens.jsonl": "17cbccac7d40b7e6705c17ee94623aa3af9b33b9664aa19ce98d851456518b28",
      "runs/q8-speed-remainder-20261002-123214/state.json": "c34928f9825a3aabadbdc49ba2b8dc6b121b193ba259d0a1bafd17b62e2ea194",
      "runs/q8-speed-remainder-20261002-123214/config.snapshot.json": "aa57193381c53772821b5cef69a87d2d5095a6f68acb23cbe1346d44fa2a084f",
      "runs/q8-speed-remainder-20261002-123214/environment.json": "3699b92ecc18095cc3c67a2e7b89d30affee5f9d44cfb80c73364a72719babdd",
      "runs/q8-speed-remainder-20261002-123214/results.jsonl": "c37bce0819bac3bfd218beb378b18181eceb77924fd9b35776be54518f4e723b",
      "runs/q8-speed-remainder-20261002-123214/raw/65536-mtp0.response.txt": "946402c3d1d2be20b7ae9c755fe9fc468b92cde108d190afceb1e612ef149ac7",
      "runs/q8-speed-remainder-20261002-123214/raw/65536-mtp0.tokens.jsonl": "eda87680f3a4a1bdb603499a43eabbed28de4b55bb49781935304d9318f90f56",
      "runs/q8-speed-remainder-16k-20261002-1518/state.json": "ad4c06653893d5679ae1a7c0fc47c1cad2916a229e4476645d02074c4e5624df",
      "runs/q8-speed-remainder-16k-20261002-1518/config.snapshot.json": "0729c5e6c89d88a3f4b609082e0bb98f86205dbec56a5064e1b78c891e75ae12",
      "runs/q8-speed-remainder-16k-20261002-1518/environment.json": "cde0c95f88e273482fe1924bf076fd1203aea5d163d6584005a5eee5b0651785",
      "runs/q8-speed-remainder-16k-20261002-1518/results.jsonl": "11d75e3bcebb806fcfed571f6b8e0499c52dd137b3edde637b2a573c9ed99d50",
      "runs/q8-speed-remainder-16k-20261002-1518/raw/16384-mtp0.response.txt": "58cd8a367c21ad63b18253c9e1aa6ced79f2af2819f268b42c33c994601205a2",
      "runs/q8-speed-remainder-16k-20261002-1518/raw/16384-mtp0.tokens.jsonl": "0265bf2abaa0c4c4d7e7a4c8d1ea1d36867ba6d31c40b143176bf5446ee0399c",
      "runs/q2-short-diagnosis-20261002-1302-q2/results.jsonl": "8ed223580bc3ae712b73bd6e193910cba2ddb421727cbf32cb0039fcdc4aa101",
      "runs/q2-short-diagnosis-20261002-1302-q2/raw/count-thinking1.response.txt": "1946d2e3b3b2cf75e592d9bdb1660b9af430a81ef25d3c03385609dedb54491a",
      "runs/q2-short-diagnosis-20261002-1302-q2/raw/format-thinking1.response.txt": "475ad64997bc531fda042238dad1fce2ee04a94130baa9977f0f6ff93bcf9f00",
      "runs/q2-short-diagnosis-followup-20261002-1310-q2/results.jsonl": "734f42e0fab15787424298e96c8c95854ab61c48ebb513ee3c54c6e3587d2375",
      "runs/q2-short-diagnosis-followup-20261002-1310-q2/raw/count-thinking0.response.txt": "d10434d8c3b61a402e8c5a9f2e64e628b1e9f8c1dd747e7f480dbe57eb79c425",
      "runs/q2-short-diagnosis-followup-20261002-1310-q2/raw/format-thinking0.response.txt": "e8568ddfc1e937f2af225ce0fa8ef4156b854420884e8c181866d7ac9dad9253",
      "runs/q2-short-diagnosis-followup-20261002-1310-q2/raw/arithmetic-thinking0.response.txt": "7eef353bd27a279dfac9db6b121b3b8bdf50601d8b4c40006aa70448164afcaa",
      "runs/q2-short-diagnosis-followup-20261002-1310-bonsai/results.jsonl": "bdb29cba1aaae53e7efaca6457abdd0403ec0b198634f1a3c1e60dd668b35ce8",
      "runs/q2-short-diagnosis-followup-20261002-1310-bonsai/raw/count-thinking1.response.txt": "1e3cf774e70f154d88652aa9b52100bee9f44601f5ce98012b8fa99feb5d743c",
      "runs/q2-short-diagnosis-followup-20261002-1310-bonsai/raw/format-thinking1.response.txt": "31c640066a8c283a14fde2c11696f66c4bff0ab1d2685961ee9a9488708e70a8",
      "runs/q2-short-diagnosis-followup-20261002-1310-bonsai/raw/arithmetic-thinking1.response.txt": "2574cb32bbaae0ce490152ba60df4964e995ffe773964b2ee72748280ebd4834",
      "runs/q2-short-diagnosis-followup-20261002-1310-q8/results.jsonl": "b1efeb8e5ae4803879bed03f4e5b1bf886baddbb267c4ee26131ad2a471892c5",
      "runs/q2-short-diagnosis-followup-20261002-1310-q8/raw/count-thinking1.response.txt": "5a7f715919e034790000c511e7c8893a49de54070af0d0e01fe46154f3177085",
      "runs/q2-short-diagnosis-followup-20261002-1310-q8/raw/format-thinking1.response.txt": "fcd981d7153b4761c7fdf966bba6e3db0ed69dfd326444d3913aeeac5104571b",
      "runs/q2-short-diagnosis-followup-20261002-1310-q8/raw/arithmetic-thinking1.response.txt": "10a241b5355f21989ba59fef3cafe895732fd48faab4524bc99daa3da636ec8b",
      "runs/q2-short-diagnosis-20261002-1302/diagnostic-interruption.json": "9cd0cedc668540f934fbcd7cf1e265d84b16b5995a38b689d836e91a08e4e58f",
      "runs/q4-mtp-single-trim-pair-20261002-1737/independent-pair-gate.json": "be6056a2759a6e5168fc127e9daa3bd690539bdec0b5b5406a0442a7483417b7",
      "runs/q8-mtp-single-trim-pair-20261002-1745/independent-pair-gate.json": "7c08c1985dd02608f452a61bea2f9351be4fe38f9baed64a663e3e8692a37991",
      "runs/qwen38-q2-dflash2-bounded-20261004-2228/state.json": "f687b70a5525b5f21a4497b0e84858497a544e3d38b5e3e748a48246af34b787",
      "runs/qwen38-q2-dflash2-bounded-20261004-2228/score.json": "c81334fa380bbf4d8af7c73ae0f75aceb48f8b0a1a39e5f4d116b2ade21a4993",
      "runs/qwen38-q4-optiq-dflash2-bounded-20261004-2228/state.json": "682190546e2c50e5c1372ee53534f45d23f1492e53ce491b5ac6c78a8a3565cc",
      "runs/qwen38-q4-optiq-dflash2-bounded-20261004-2228/score.json": "7dd1b2802301484e8695e9b6402cdf218301973feba61b4f2fc0814936856459",
      "runs/qwen38-bonsai-dflash2-bounded-20261004-2235/state.json": "e53fb7d0be3493f775d22265b3937e99e4b00f9a12eb2f483c4727a8dc295692",
      "runs/qwen38-bonsai-dflash2-bounded-20261004-2235/score.json": "f51c6aca389e18872dc457b70903a2f22ba76b67c67ef52267d8e0fe56649e25",
      "runs/qwen38-q8-dflash2-long-context-20261004-134109/state.json": "5f78f3202c340327eb8a4f7eee15524ae9fe635a6de246fbf0d3e8d0da298397",
      "runs/qwen38-q8-dflash2-long-context-20261004-134109/score.json": "889af38e811c0eb69ed76c99c66e09f0ede31b415749025f76ecb6eb3cc228e3",
      "runs/qwen38-q8-dflash2-long-context-20261004-134109/results.jsonl": "741561a34cd7407279bf99f7d573b645bc0e1e66e3ca4f5fe69b1f537b100d70",
      "runs/bonsai-speed-16k-repeat-20261002-1538/state.json": "b77763725db9c0028383d42632b11888e14a11834718c2aa54a19a555d380351",
      "runs/bonsai-speed-16k-repeat-20261002-1538/config.snapshot.json": "c56b3acbacab78ed0e94d59497e96b729eb9fd9503397de9158bd33581c77849",
      "runs/bonsai-speed-16k-repeat-20261002-1538/environment.json": "dc8931d1f03938b9d4e0ad2ca5c25b18cc2b396db7aaf4b52aa491cc37ef5ed0",
      "runs/bonsai-speed-16k-repeat-20261002-1538/raw/16384.prompt.txt": "b3d8518e60200902a851c84f28dfb2ba0b0be5401c93e462d2eeba5fa4eec4df",
      "runs/bonsai-speed-remainder-16k-20261002-1518/raw/16384.prompt.txt": "b3d8518e60200902a851c84f28dfb2ba0b0be5401c93e462d2eeba5fa4eec4df",
      "runs/bonsai-speed-16k-repeat-20261002-1538/results.jsonl": "0706b653cbd0321d7bc81c49998cdb72fc5fb064a92fac8969002d3aff85e307",
      "runs/bonsai-speed-16k-repeat-20261002-1538/raw/16384.tokens.jsonl": "9439608a378aa9d2850a5171bf9fd7fc008c4a6a6d42e6ce1e24965aa8648328",
      "runs/bonsai-speed-16k-repeat-20261002-1538/raw/16384.response.txt": "a533c8e97617cc97e303b69ba2dc0b402a68894badd09b4621ba403a660b2c1d"
    },
    "dflash_cross_quant_8k": [
      {
        "actual_prompt_tokens": 8192,
        "actual_output_tokens": 1024,
        "ar_prefill_tok_s": 245.48502791953408,
        "dflash_prefill_tok_s": 249.8408479410896,
        "ar_decode_tok_s": 33.341462665687494,
        "dflash_decode_tok_s": 24.186091948443142,
        "decode_speedup": 0.7254058464967595,
        "end_to_end_speedup": 0.8529064574573277,
        "ar_ttft_seconds": 33.39547479202156,
        "dflash_ttft_seconds": 32.81337150000036,
        "ar_peak_memory_gb": 13.695254626,
        "dflash_peak_memory_gb": 15.161601548,
        "acceptance_rate": 0.44061650045330913,
        "completion_tokens_per_round": 1.903345724907063,
        "model": "Q2",
        "run_id": "qwen38-q2-dflash2-bounded-20261004-2228"
      },
      {
        "actual_prompt_tokens": 8192,
        "actual_output_tokens": 1024,
        "ar_prefill_tok_s": 260.8096204399781,
        "dflash_prefill_tok_s": 262.37734196845696,
        "ar_decode_tok_s": 26.2262282387514,
        "dflash_decode_tok_s": 12.892414688375972,
        "decode_speedup": 0.49158478188359445,
        "end_to_end_speedup": 0.6368485577081806,
        "ar_ttft_seconds": 31.437193584017223,
        "dflash_ttft_seconds": 31.24729387499974,
        "ar_peak_memory_gb": 22.995337302,
        "dflash_peak_memory_gb": 24.462111398,
        "acceptance_rate": 0.79490022172949,
        "completion_tokens_per_round": 3.3355048859934855,
        "model": "Q4 OptiQ",
        "run_id": "qwen38-q4-optiq-dflash2-bounded-20261004-2228"
      },
      {
        "actual_prompt_tokens": 8192,
        "actual_output_tokens": 1024,
        "ar_prefill_tok_s": 311.0840658740691,
        "dflash_prefill_tok_s": 308.96455255940447,
        "ar_decode_tok_s": 33.64360229219802,
        "dflash_decode_tok_s": 41.94554433016933,
        "decode_speedup": 1.2467613891600584,
        "end_to_end_speedup": 1.1138252787157215,
        "ar_ttft_seconds": 26.360460791998776,
        "dflash_ttft_seconds": 26.53787991599529,
        "ar_peak_memory_gb": 12.8489013,
        "dflash_peak_memory_gb": 14.418558808,
        "acceptance_rate": 0.8215488215488216,
        "completion_tokens_per_round": 3.506849315068493,
        "model": "Bonsai",
        "run_id": "qwen38-bonsai-dflash2-bounded-20261004-2235"
      },
      {
        "actual_prompt_tokens": 8192,
        "actual_output_tokens": 1276,
        "ar_prefill_tok_s": 249.14356455664057,
        "dflash_prefill_tok_s": 252.13809857375858,
        "ar_decode_tok_s": 18.63184847284635,
        "dflash_decode_tok_s": 41.35612558849066,
        "decode_speedup": 2.2196469474707343,
        "ar_ttft_seconds": 32.907829665986355,
        "dflash_ttft_seconds": 32.52405837501283,
        "ar_peak_memory_gb": 32.074153044,
        "dflash_peak_memory_gb": 33.597583418,
        "acceptance_rate": 0.95489443378119,
        "completion_tokens_per_round": 4.540925266903915,
        "model": "Q8 MLX",
        "run_id": "qwen38-q8-dflash2-long-context-20261004-134109"
      }
    ],
    "dflash_q8_long_context": [
      {
        "actual_prompt_tokens": 8192,
        "actual_output_tokens": 1276,
        "ar_prefill_tok_s": 249.14356455664057,
        "dflash_prefill_tok_s": 252.13809857375858,
        "ar_decode_tok_s": 18.63184847284635,
        "dflash_decode_tok_s": 41.35612558849066,
        "decode_speedup": 2.2196469474707343,
        "ar_ttft_seconds": 32.907829665986355,
        "dflash_ttft_seconds": 32.52405837501283,
        "ar_peak_memory_gb": 32.074153044,
        "dflash_peak_memory_gb": 33.597583418,
        "acceptance_rate": 0.95489443378119,
        "completion_tokens_per_round": 4.540925266903915,
        "end_to_end_speedup": 1.5987900271454667,
        "target": 8192,
        "run_id": "qwen38-q8-dflash2-long-context-20261004-134109"
      },
      {
        "actual_prompt_tokens": 16384,
        "actual_output_tokens": 1281,
        "ar_prefill_tok_s": 243.47491035981665,
        "dflash_prefill_tok_s": 244.16073149094802,
        "ar_decode_tok_s": 17.88291573444417,
        "dflash_decode_tok_s": 38.229633377876674,
        "decode_speedup": 2.137774060202209,
        "ar_ttft_seconds": 67.3435122090159,
        "dflash_ttft_seconds": 67.1456935830065,
        "ar_peak_memory_gb": 32.738457642,
        "dflash_peak_memory_gb": 35.08277502,
        "acceptance_rate": 0.9598470363288719,
        "completion_tokens_per_round": 4.624548736462094,
        "end_to_end_speedup": 1.380041134415783,
        "target": 16384,
        "run_id": "qwen38-q8-dflash2-long-context-20261004-134109"
      },
      {
        "actual_prompt_tokens": 32768,
        "actual_output_tokens": 1276,
        "ar_prefill_tok_s": 226.2834622159786,
        "dflash_prefill_tok_s": 217.82269874397946,
        "ar_decode_tok_s": 17.178623028227936,
        "dflash_decode_tok_s": 33.78158110836524,
        "decode_speedup": 1.9664894591874622,
        "ar_ttft_seconds": 144.87377866599127,
        "dflash_ttft_seconds": 150.494767458993,
        "ar_peak_memory_gb": 34.244802602,
        "dflash_peak_memory_gb": 37.987682514,
        "acceptance_rate": 0.9576923076923077,
        "completion_tokens_per_round": 4.557142857142857,
        "end_to_end_speedup": 1.1635324864958585,
        "target": 32768,
        "run_id": "qwen38-q8-dflash2-long-context-20261004-134109"
      },
      {
        "actual_prompt_tokens": 65536,
        "actual_output_tokens": 1276,
        "ar_prefill_tok_s": 181.80444670882125,
        "dflash_prefill_tok_s": 186.85409486305517,
        "ar_decode_tok_s": 15.6683684142697,
        "dflash_decode_tok_s": 26.70317523668738,
        "decode_speedup": 1.7042728719837807,
        "ar_ttft_seconds": 360.57831970899133,
        "dflash_ttft_seconds": 350.84152899999754,
        "ar_peak_memory_gb": 37.26285009,
        "dflash_peak_memory_gb": 43.857642246,
        "acceptance_rate": 0.9558541266794626,
        "completion_tokens_per_round": 4.557142857142857,
        "end_to_end_speedup": 1.108498115115498,
        "target": 65536,
        "run_id": "qwen38-q8-dflash2-long-context-20261004-134109"
      }
    ],
    "renderer_sha256": "2c91b2f34191a25ce8b78e511d57176cb22751ec6c09c691a131370517a64b95",
    "date": "2026-10-05",
    "chart_files": [
      "artifacts/Qwen3.8量化对比/图表/输入处理速度.png",
      "artifacts/Qwen3.8量化对比/图表/输出生成速度.png",
      "artifacts/Qwen3.8量化对比/图表/首Token等待时间.png",
      "artifacts/Qwen3.8量化对比/图表/输出完整性与短题诊断.png",
      "artifacts/Qwen3.8量化对比/图表/MTP开关测试状态.png",
      "artifacts/Qwen3.8量化对比/图表/DFlash跨量化生成速度.png",
      "artifacts/Qwen3.8量化对比/图表/DFlash跨量化接受效率.png"
    ],
    "q8_chart_files": [
      "artifacts/Qwen3.8-Q8完整评测/图表/Q8-DFlash长上下文.png",
      "artifacts/Qwen3.8-Q8完整评测/图表/Q8-DFlash长上下文数据表.png"
    ],
    "supplementary_crossval_and_ultra_long": {
      "date": "2026-11-08",
      "description": "硬件分立数据集：Mac Studio (M2 Ultra 192GB) 历史基准与 Mac mini (M5 Pro 64GB) 生产实测/超长上下文对比",
      "datasets": {
        "mac_studio_m2ultra": {
          "hardware": "Mac Studio (Apple M2 Ultra 76-core GPU, 192GB UMA)",
          "batch_size": 256,
          "context_range": "8K - 64K",
          "data_file": "artifacts/Qwen3.8量化对比/数据与复现/数据/mac_studio_m2ultra_benchmark.json"
        },
        "mac_mini_m5pro": {
          "hardware": "Mac mini (Apple M5 Pro 18-core CPU/GPU, 64GB UMA)",
          "batch_size": 512,
          "context_range": "8K - 256K (含 128K/192K/256K 超长上下文)",
          "data_file": "artifacts/Qwen3.8量化对比/数据与复现/数据/mac_mini_m5pro_production.json",
          "raw_evidence": [
            "~/.local/share/llm-server/metrics/tasks.jsonl",
            "~/.local/share/llm-server/metrics/prefill_decay.jsonl"
          ]
        }
      },
      "report_file": "artifacts/Qwen3.8量化对比/数据与复现/Qwen3.8-27B实测交叉验证与超长上下文补充.md",
      "split_charts": [
        "artifacts/Qwen3.8量化对比/图表/MacStudio_vs_MacMini_Prefill吞吐对比.png",
        "artifacts/Qwen3.8量化对比/图表/MacStudio_vs_MacMini_Decode生成速度对比.png",
        "artifacts/Qwen3.8量化对比/图表/MacMini_M5Pro_超长上下文衰减与KVCache加速.png"
      ],
      "chart_generation_script": "scripts/report/generate_split_hardware_charts.py"
    }
  },
  "mac_mini": {
    "dataset_metadata": {
      "title": "Qwen 3.8 27B 生产实测与超长上下文数据集 (Mac mini M5 Pro)",
      "date": "2026-11-08",
      "hardware": {
        "device": "Mac mini (Mac17,16)",
        "chip": "Apple M5 Pro (18 cores: 6 Super + 12 Performance)",
        "memory": "64 GB Unified Memory Architecture",
        "wired_memory_limit_gib": 51.3,
        "thermal_status": "AC直供 / 零降频 (Zero Throttling)"
      },
      "runtime": {
        "inference_engine": "Ollama v0.40.15 (llama-server)",
        "model_id": "qwen3.8-27b (Q4_K_M GGUF)",
        "draft_model": "DFlash2 Q8_0 GGUF (spec-draft-n-max=4)",
        "batch_config": {
          "batch_size": 512,
          "ubatch_size": 512,
          "flash_attention": true,
          "keep_alive": -1
        },
        "gateway": "Node.js SSE Gateway with 10s Heartbeat & Cloudflare Tunnel"
      },
      "sample_statistics": {
        "total_tasks_completed": 1639,
        "total_output_tokens": 1915972,
        "reused_prefix_tokens": 6642938,
        "gpu_compute_time_saved_hours": 12.3,
        "raw_evidence_paths": [
          "~/.local/share/llm-server/metrics/tasks.jsonl",
          "~/.local/share/llm-server/metrics/prefill_decay.jsonl"
        ]
      }
    },
    "cross_validation_overlapping_tiers": [
      {
        "context_tier": "8K",
        "target_tokens": 8192,
        "historical_benchmark_q8_dflash": {
          "batch_size": 256,
          "prefill_tok_s": 252.14,
          "decode_tok_s": 41.36,
          "ttft_seconds": 32.52
        },
        "historical_benchmark_q4_optiq": {
          "batch_size": 256,
          "prefill_tok_s": 215.8,
          "decode_tok_s": 12.89,
          "ttft_seconds": 38.1
        },
        "production_measured_q4_dflash": {
          "batch_size": 512,
          "prefill_tok_s": 363.4,
          "decode_tok_s": 30.87,
          "ttft_seconds_cold": 22.54,
          "ttft_seconds_warm_cache": 4.84,
          "sample_count": 6
        },
        "variance_analysis": "生产环境启用 batch 512，Prefill 速度相对历史 Q4 (b256) 提升 +68.4%，相对历史 Q8 (b256) 提升 +44.1%；Decode 速度受 DFlash 加速达到 30.87 tok/s，较原生 Q4 AR (12.89 tok/s) 提升 2.39 倍。"
      },
      {
        "context_tier": "32K",
        "target_tokens": 32768,
        "historical_benchmark_q8_dflash": {
          "batch_size": 256,
          "prefill_tok_s": 217.82,
          "decode_tok_s": 33.78,
          "ttft_seconds": 150.49
        },
        "historical_benchmark_q4_optiq": {
          "batch_size": 256,
          "prefill_tok_s": 224.43,
          "decode_tok_s": 21.78,
          "ttft_seconds": 146.13
        },
        "production_measured_q4_dflash": {
          "batch_size": 512,
          "prefill_tok_s": 287.3,
          "decode_tok_s": 19.13,
          "ttft_seconds_cold": 114.05,
          "ttft_seconds_warm_cache": 44.99,
          "sample_count": 9
        },
        "variance_analysis": "Prefill 在 batch 512 下达到 287.3 tok/s，相较历史 Q8/Q4 均有约 +28%~+32% 吞吐提升；Decode 速度 19.13 tok/s 贴近真实代码混合输出场景。"
      },
      {
        "context_tier": "64K",
        "target_tokens": 65536,
        "historical_benchmark_q8_dflash": {
          "batch_size": 256,
          "prefill_tok_s": 186.85,
          "decode_tok_s": 26.7,
          "ttft_seconds": 350.84
        },
        "historical_benchmark_q4_optiq": {
          "batch_size": 256,
          "prefill_tok_s": 168.71,
          "decode_tok_s": 15.24,
          "ttft_seconds": 388.46
        },
        "production_measured_q4_dflash": {
          "batch_size": 512,
          "prefill_tok_s": 231.2,
          "decode_tok_s": 16.11,
          "ttft_seconds_cold": 283.46,
          "ttft_seconds_warm_cache": 9.99,
          "sample_count": 226
        },
        "variance_analysis": "生产环境 Prefill 速度 231.2 tok/s，较历史 Q4 (168.71 tok/s) 提速 +37.0%；KV Cache 在多轮对话中命中率达 97.7%，使实测平均 TTFT 压低至 9.99 秒。"
      }
    ],
    "supplementary_ultra_long_context_tiers": [
      {
        "context_tier": "128K",
        "target_tokens": 131072,
        "status": "supplemented_verified",
        "notes": "历史基准此档为‘128K未启动’，现由生产实测数据补齐",
        "prefill_tok_s": 171.7,
        "decode_tok_s": 12.49,
        "ttft_seconds_cold": 763.38,
        "ttft_seconds_warm_cache_mean": 11.81,
        "kv_cache_hit_rate": 0.987,
        "speculative_draft_acc_rate": 0.382,
        "speculative_mean_acc_len": 3.69,
        "sample_count": 357
      },
      {
        "context_tier": "192K",
        "target_tokens": 196608,
        "status": "supplemented_verified",
        "notes": "填补超长上下文数据空白",
        "prefill_tok_s": 133.8,
        "decode_tok_s": 10.16,
        "ttft_seconds_cold": 1469.42,
        "ttft_seconds_warm_cache_mean": 17.1,
        "kv_cache_hit_rate": 0.989,
        "speculative_draft_acc_rate": 0.416,
        "speculative_mean_acc_len": 3.88,
        "sample_count": 429
      },
      {
        "context_tier": "256K_near_limit",
        "target_tokens": 262144,
        "actual_context_range": "213000 - 251600 tokens",
        "status": "supplemented_verified",
        "notes": "接近模型架构与统一内存物理极限",
        "prefill_tok_s": 126.8,
        "decode_tok_s": 8.12,
        "ttft_seconds_cold": 1698.0,
        "ttft_seconds_warm_cache_mean": 20.97,
        "kv_cache_hit_rate": 0.991,
        "speculative_draft_acc_rate": 0.421,
        "speculative_mean_acc_len": 3.28,
        "sample_count": 612,
        "boundary_findings": "在 251.5K 上下文处，瞬态注意力计算缓冲区接近 51.3GB 统一内存上限；多轮前缀复用命中率达 99.1%~99.9%，TTFT 从冷启动 28 分钟缩减至 4.3~12.2 秒。"
      }
    ],
    "prefill_decay_curve_series": [
      {
        "accumulated_context": 2048,
        "prefill_tok_s": 488.1
      },
      {
        "accumulated_context": 10240,
        "prefill_tok_s": 363.4
      },
      {
        "accumulated_context": 32768,
        "prefill_tok_s": 287.3
      },
      {
        "accumulated_context": 65536,
        "prefill_tok_s": 231.2
      },
      {
        "accumulated_context": 98304,
        "prefill_tok_s": 197.0
      },
      {
        "accumulated_context": 131072,
        "prefill_tok_s": 171.7
      },
      {
        "accumulated_context": 163840,
        "prefill_tok_s": 151.1
      },
      {
        "accumulated_context": 196608,
        "prefill_tok_s": 133.8
      },
      {
        "accumulated_context": 213000,
        "prefill_tok_s": 126.8
      }
    ]
  },
  "mac_studio": {
    "dataset_metadata": {
      "title": "Qwen 3.8 27B 量化基准评测数据集 (Mac Studio M2 Ultra)",
      "hardware": {
        "device": "Mac Studio",
        "chip": "Apple M2 Ultra (76-core GPU)",
        "memory": "192 GB Unified Memory Architecture",
        "batch_size": 256,
        "submission_policy": "Metal default / repair capped"
      },
      "models": [
        "Bonsai",
        "Q2",
        "Q4 OptiQ",
        "Q8 MLX"
      ],
      "context_coverage": "8K, 16K, 32K, 64K (128K unstarted)",
      "date_range": "2026-10-01 to 2026-10-05"
    },
    "speed": [
      {
        "event": "case_end",
        "model": "Bonsai",
        "target": 8192,
        "status": "terminal",
        "actual_prompt_tokens": 8192,
        "actual_output_tokens": 1245,
        "cached_tokens": 0,
        "finish_reason": "stop",
        "prefill_tok_s": 226.1480366098717,
        "decode_tok_s": 17.316665417819248,
        "prefill_seconds": 36.22405979200266,
        "decode_seconds": 71.89605908299563,
        "ttft_seconds": 36.24678820799454,
        "wall_seconds": 108.14939970799605,
        "mlx_peak_memory_gb": 11.766743764,
        "resources": {
          "sample_count": 23,
          "server_rss_peak_gib": 8.350692749023438,
          "swap_start_gib": 8.727353515625,
          "swap_peak_gib": 8.727353515625,
          "memory_free_min_percent": 69.0,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "output_integrity": true,
        "actual_rows": 128,
        "rolling_decode": [
          {
            "tokens": 128,
            "tokens_per_second": 17.469070688244155
          },
          {
            "tokens": 256,
            "tokens_per_second": 17.522707291755488
          },
          {
            "tokens": 384,
            "tokens_per_second": 17.161529501353524
          },
          {
            "tokens": 512,
            "tokens_per_second": 17.450750312180723
          },
          {
            "tokens": 640,
            "tokens_per_second": 17.297507282011168
          },
          {
            "tokens": 768,
            "tokens_per_second": 17.074029557358262
          },
          {
            "tokens": 896,
            "tokens_per_second": 17.35161028078911
          },
          {
            "tokens": 1024,
            "tokens_per_second": 17.359460293033813
          },
          {
            "tokens": 1152,
            "tokens_per_second": 17.336228159106987
          }
        ],
        "response": "/Users/Shared/projects/local-llm-benchmark/runs/bonsai-speed-remainder-default-metal-20261002-1407/raw/8192.response.txt",
        "display_model": "Bonsai",
        "run_id": "bonsai-speed-remainder-default-metal-20261002-1407",
        "source_line": 2,
        "source_path": "runs/bonsai-speed-remainder-default-metal-20261002-1407/results.jsonl",
        "independently_valid_output": true,
        "identity": {
          "revision": null,
          "quantization": "Hadamard ternary; packed MLX 2-bit",
          "backend": "MLX-VLM stream_generate; Hadamard loader only for Bonsai",
          "sampler": {
            "temperature": 1.0,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0.0,
            "presence_penalty": 0.0,
            "repetition_penalty": 1.0,
            "frequency_penalty": 0.0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "default",
          "weight_sha256": {
            "model.safetensors": "130de5925082c168b7866b2e91b52e44abbafc99017e3ca352b77b5b55a269ed"
          }
        }
      },
      {
        "event": "case_end",
        "model": "Bonsai",
        "target": 32768,
        "status": "terminal",
        "actual_prompt_tokens": 32768,
        "actual_output_tokens": 1537,
        "cached_tokens": 0,
        "finish_reason": "stop",
        "prefill_tok_s": 185.0428138201035,
        "decode_tok_s": 14.468819892281344,
        "prefill_seconds": 177.08334262500284,
        "decode_seconds": 106.22842854101327,
        "ttft_seconds": 177.14376195901423,
        "wall_seconds": 283.3785756670113,
        "mlx_peak_memory_gb": 16.39312556,
        "resources": {
          "sample_count": 58,
          "server_rss_peak_gib": 8.418533325195312,
          "swap_start_gib": 8.727353515625,
          "swap_peak_gib": 8.727353515625,
          "memory_free_min_percent": 66.0,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "output_integrity": true,
        "actual_rows": 128,
        "rolling_decode": [
          {
            "tokens": 128,
            "tokens_per_second": 14.792420591549929
          },
          {
            "tokens": 256,
            "tokens_per_second": 14.516631127704324
          },
          {
            "tokens": 384,
            "tokens_per_second": 14.366224064419562
          },
          {
            "tokens": 512,
            "tokens_per_second": 14.597564741320914
          },
          {
            "tokens": 640,
            "tokens_per_second": 14.537692299932223
          },
          {
            "tokens": 768,
            "tokens_per_second": 14.479054028178806
          },
          {
            "tokens": 896,
            "tokens_per_second": 14.236114230585398
          },
          {
            "tokens": 1024,
            "tokens_per_second": 14.645001027593324
          },
          {
            "tokens": 1152,
            "tokens_per_second": 14.31134333006574
          },
          {
            "tokens": 1280,
            "tokens_per_second": 14.529891875439667
          },
          {
            "tokens": 1408,
            "tokens_per_second": 14.089161572302686
          },
          {
            "tokens": 1536,
            "tokens_per_second": 14.712790100831812
          }
        ],
        "response": "/Users/Shared/projects/local-llm-benchmark/runs/bonsai-speed-remainder-default-metal-20261002-1407/raw/32768.response.txt",
        "display_model": "Bonsai",
        "run_id": "bonsai-speed-remainder-default-metal-20261002-1407",
        "source_line": 4,
        "source_path": "runs/bonsai-speed-remainder-default-metal-20261002-1407/results.jsonl",
        "independently_valid_output": true,
        "identity": {
          "revision": null,
          "quantization": "Hadamard ternary; packed MLX 2-bit",
          "backend": "MLX-VLM stream_generate; Hadamard loader only for Bonsai",
          "sampler": {
            "temperature": 1.0,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0.0,
            "presence_penalty": 0.0,
            "repetition_penalty": 1.0,
            "frequency_penalty": 0.0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "default",
          "weight_sha256": {
            "model.safetensors": "130de5925082c168b7866b2e91b52e44abbafc99017e3ca352b77b5b55a269ed"
          }
        }
      },
      {
        "event": "case_end",
        "model": "Bonsai",
        "target": 65536,
        "status": "terminal",
        "actual_prompt_tokens": 65536,
        "actual_output_tokens": 2537,
        "cached_tokens": 0,
        "finish_reason": "stop",
        "prefill_tok_s": 144.6871521857366,
        "decode_tok_s": 19.145115757135933,
        "prefill_seconds": 452.94968495800276,
        "decode_seconds": 132.5142157500086,
        "ttft_seconds": 453.036782708019,
        "wall_seconds": 585.559383875021,
        "mlx_peak_memory_gb": 22.092447416,
        "resources": {
          "sample_count": 118,
          "server_rss_peak_gib": 8.591201782226562,
          "swap_start_gib": 8.727353515625,
          "swap_peak_gib": 8.727353515625,
          "memory_free_min_percent": 60.0,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "output_integrity": true,
        "actual_rows": 128,
        "rolling_decode": [
          {
            "tokens": 128,
            "tokens_per_second": 22.495418041479226
          },
          {
            "tokens": 256,
            "tokens_per_second": 21.93466986937614
          },
          {
            "tokens": 384,
            "tokens_per_second": 21.071030320931555
          },
          {
            "tokens": 512,
            "tokens_per_second": 21.13219824328327
          },
          {
            "tokens": 640,
            "tokens_per_second": 20.9590110719805
          },
          {
            "tokens": 768,
            "tokens_per_second": 21.865888591523994
          },
          {
            "tokens": 896,
            "tokens_per_second": 21.271098237117446
          },
          {
            "tokens": 1024,
            "tokens_per_second": 22.372160363249364
          },
          {
            "tokens": 1152,
            "tokens_per_second": 21.328242104236416
          },
          {
            "tokens": 1280,
            "tokens_per_second": 22.33339483744565
          },
          {
            "tokens": 1408,
            "tokens_per_second": 21.216090125195787
          },
          {
            "tokens": 1536,
            "tokens_per_second": 22.17273631252112
          },
          {
            "tokens": 1664,
            "tokens_per_second": 21.09375529474892
          },
          {
            "tokens": 1792,
            "tokens_per_second": 12.59478962899224
          },
          {
            "tokens": 1920,
            "tokens_per_second": 9.438825564068479
          },
          {
            "tokens": 2048,
            "tokens_per_second": 16.1537008644703
          },
          {
            "tokens": 2176,
            "tokens_per_second": 20.938781976571445
          },
          {
            "tokens": 2304,
            "tokens_per_second": 19.263849909159195
          },
          {
            "tokens": 2432,
            "tokens_per_second": 22.623440694906268
          }
        ],
        "response": "/Users/Shared/projects/local-llm-benchmark/runs/bonsai-speed-remainder-default-metal-20261002-1407/raw/65536.response.txt",
        "display_model": "Bonsai",
        "run_id": "bonsai-speed-remainder-default-metal-20261002-1407",
        "source_line": 6,
        "source_path": "runs/bonsai-speed-remainder-default-metal-20261002-1407/results.jsonl",
        "independently_valid_output": true,
        "identity": {
          "revision": null,
          "quantization": "Hadamard ternary; packed MLX 2-bit",
          "backend": "MLX-VLM stream_generate; Hadamard loader only for Bonsai",
          "sampler": {
            "temperature": 1.0,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0.0,
            "presence_penalty": 0.0,
            "repetition_penalty": 1.0,
            "frequency_penalty": 0.0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "default",
          "weight_sha256": {
            "model.safetensors": "130de5925082c168b7866b2e91b52e44abbafc99017e3ca352b77b5b55a269ed"
          }
        }
      },
      {
        "event": "case_end",
        "model": "Bonsai",
        "target": 16384,
        "status": "terminal",
        "actual_prompt_tokens": 16384,
        "actual_output_tokens": 1008,
        "cached_tokens": 0,
        "finish_reason": "stop",
        "prefill_tok_s": 290.13210276527826,
        "decode_tok_s": 31.62322285252649,
        "prefill_seconds": 56.47082774998853,
        "decode_seconds": 31.875308999995468,
        "ttft_seconds": 56.49898029197357,
        "wall_seconds": 88.38011012499919,
        "mlx_peak_memory_gb": 13.1276469,
        "resources": {
          "sample_count": 19,
          "server_rss_peak_gib": 8.351516723632812,
          "swap_start_gib": 8.641416015625,
          "swap_peak_gib": 8.641416015625,
          "memory_free_min_percent": 73.0,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "output_integrity": false,
        "actual_rows": 0,
        "rolling_decode": [
          {
            "tokens": 128,
            "tokens_per_second": 32.22163518021563
          },
          {
            "tokens": 256,
            "tokens_per_second": 31.945410947212316
          },
          {
            "tokens": 384,
            "tokens_per_second": 29.598988907018907
          },
          {
            "tokens": 512,
            "tokens_per_second": 32.3953740724179
          },
          {
            "tokens": 640,
            "tokens_per_second": 31.75331248462231
          },
          {
            "tokens": 768,
            "tokens_per_second": 32.401390786190966
          },
          {
            "tokens": 896,
            "tokens_per_second": 31.948371431722347
          }
        ],
        "response": "/Users/Shared/projects/local-llm-benchmark/runs/bonsai-speed-remainder-16k-20261002-1518/raw/16384.response.txt",
        "display_model": "Bonsai",
        "run_id": "bonsai-speed-remainder-16k-20261002-1518",
        "source_line": 2,
        "source_path": "runs/bonsai-speed-remainder-16k-20261002-1518/results.jsonl",
        "independently_valid_output": false,
        "identity": {
          "revision": null,
          "quantization": "Hadamard ternary; packed MLX 2-bit",
          "backend": "MLX-VLM stream_generate; Hadamard loader only for Bonsai",
          "sampler": {
            "temperature": 1.0,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0.0,
            "presence_penalty": 0.0,
            "repetition_penalty": 1.0,
            "frequency_penalty": 0.0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "default",
          "weight_sha256": {
            "model.safetensors": "130de5925082c168b7866b2e91b52e44abbafc99017e3ca352b77b5b55a269ed"
          }
        }
      },
      {
        "event": "case_end",
        "model": "Q2",
        "target": 8192,
        "status": "terminal",
        "actual_prompt_tokens": 8192,
        "actual_output_tokens": 7080,
        "cached_tokens": 0,
        "finish_reason": "stop",
        "prefill_tok_s": 219.27472769234146,
        "decode_tok_s": 29.901057395753867,
        "prefill_seconds": 37.35952649998944,
        "decode_seconds": 236.78092404201743,
        "ttft_seconds": 37.38577116699889,
        "wall_seconds": 274.17363212499185,
        "mlx_peak_memory_gb": 14.13173005,
        "resources": {
          "sample_count": 56,
          "server_rss_peak_gib": 10.600234985351562,
          "swap_start_gib": 8.727353515625,
          "swap_peak_gib": 8.727353515625,
          "memory_free_min_percent": 66.0,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "output_integrity": false,
        "actual_rows": 3,
        "rolling_decode": [
          {
            "tokens": 128,
            "tokens_per_second": 24.61930614893523
          },
          {
            "tokens": 256,
            "tokens_per_second": 23.21603599648698
          },
          {
            "tokens": 384,
            "tokens_per_second": 24.490258234406806
          },
          {
            "tokens": 512,
            "tokens_per_second": 35.26065203452464
          },
          {
            "tokens": 640,
            "tokens_per_second": 35.19204091344033
          },
          {
            "tokens": 768,
            "tokens_per_second": 18.636425976511585
          },
          {
            "tokens": 896,
            "tokens_per_second": 24.314474486614856
          },
          {
            "tokens": 1024,
            "tokens_per_second": 23.531326206770736
          },
          {
            "tokens": 1152,
            "tokens_per_second": 28.930998748702272
          },
          {
            "tokens": 1280,
            "tokens_per_second": 19.36807579958868
          },
          {
            "tokens": 1408,
            "tokens_per_second": 23.318643271166824
          },
          {
            "tokens": 1536,
            "tokens_per_second": 27.416314377875718
          },
          {
            "tokens": 1664,
            "tokens_per_second": 19.011508966567767
          },
          {
            "tokens": 1792,
            "tokens_per_second": 34.50215757027307
          },
          {
            "tokens": 1920,
            "tokens_per_second": 34.68066943857821
          },
          {
            "tokens": 2048,
            "tokens_per_second": 34.5886560961106
          },
          {
            "tokens": 2176,
            "tokens_per_second": 23.031161961610007
          },
          {
            "tokens": 2304,
            "tokens_per_second": 19.42811337178479
          },
          {
            "tokens": 2432,
            "tokens_per_second": 24.218189045542676
          },
          {
            "tokens": 2560,
            "tokens_per_second": 24.363693409715196
          },
          {
            "tokens": 2688,
            "tokens_per_second": 34.5479148434168
          },
          {
            "tokens": 2816,
            "tokens_per_second": 34.76818769222865
          },
          {
            "tokens": 2944,
            "tokens_per_second": 19.18647844728457
          },
          {
            "tokens": 3072,
            "tokens_per_second": 35.21108235816694
          },
          {
            "tokens": 3200,
            "tokens_per_second": 34.33676762038675
          },
          {
            "tokens": 3328,
            "tokens_per_second": 34.33835621214143
          },
          {
            "tokens": 3456,
            "tokens_per_second": 34.08669024275199
          },
          {
            "tokens": 3584,
            "tokens_per_second": 34.66919935702389
          },
          {
            "tokens": 3712,
            "tokens_per_second": 34.699710878976354
          },
          {
            "tokens": 3840,
            "tokens_per_second": 34.70699561995916
          },
          {
            "tokens": 3968,
            "tokens_per_second": 34.641897562768946
          },
          {
            "tokens": 4096,
            "tokens_per_second": 34.8305642114966
          },
          {
            "tokens": 4224,
            "tokens_per_second": 34.587497931697655
          },
          {
            "tokens": 4352,
            "tokens_per_second": 34.63069201802913
          },
          {
            "tokens": 4480,
            "tokens_per_second": 34.579494878718286
          },
          {
            "tokens": 4608,
            "tokens_per_second": 34.61588726654925
          },
          {
            "tokens": 4736,
            "tokens_per_second": 34.327931125057226
          },
          {
            "tokens": 4864,
            "tokens_per_second": 34.59860148660657
          },
          {
            "tokens": 4992,
            "tokens_per_second": 34.23979856290365
          },
          {
            "tokens": 5120,
            "tokens_per_second": 34.44949935535522
          },
          {
            "tokens": 5248,
            "tokens_per_second": 34.44868386102865
          },
          {
            "tokens": 5376,
            "tokens_per_second": 34.4995560846415
          },
          {
            "tokens": 5504,
            "tokens_per_second": 34.1829358176196
          },
          {
            "tokens": 5632,
            "tokens_per_second": 34.48203482301784
          },
          {
            "tokens": 5760,
            "tokens_per_second": 34.17682828715148
          },
          {
            "tokens": 5888,
            "tokens_per_second": 34.24049771819128
          },
          {
            "tokens": 6016,
            "tokens_per_second": 34.02539080236295
          },
          {
            "tokens": 6144,
            "tokens_per_second": 34.378546336759044
          },
          {
            "tokens": 6272,
            "tokens_per_second": 34.10451312828251
          },
          {
            "tokens": 6400,
            "tokens_per_second": 34.32933898281706
          },
          {
            "tokens": 6528,
            "tokens_per_second": 34.043080207351466
          },
          {
            "tokens": 6656,
            "tokens_per_second": 34.26057444809694
          },
          {
            "tokens": 6784,
            "tokens_per_second": 33.93225605930158
          },
          {
            "tokens": 6912,
            "tokens_per_second": 34.167728846949316
          },
          {
            "tokens": 7040,
            "tokens_per_second": 34.10342122270056
          }
        ],
        "response": "/Users/Shared/projects/local-llm-benchmark/runs/q2-speed-remainder-default-metal-20261002-1407/raw/8192.response.txt",
        "display_model": "Q2",
        "run_id": "q2-speed-remainder-default-metal-20261002-1407",
        "source_line": 2,
        "source_path": "runs/q2-speed-remainder-default-metal-20261002-1407/results.jsonl",
        "independently_valid_output": false,
        "identity": {
          "revision": "dcc3732f8c93ccf5580bf7a55e4ae639a40f194c",
          "quantization": "AWQ calibrated affine 2-bit group32; BF16 vision",
          "backend": "MLX-VLM stream_generate; Hadamard loader only for Bonsai",
          "sampler": {
            "temperature": 1.0,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0.0,
            "presence_penalty": 0.0,
            "repetition_penalty": 1.0,
            "frequency_penalty": 0.0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "default",
          "weight_sha256": {
            "model-00001-of-00003.safetensors": "ac770d7bee7bc2c01c4aa212216899a3cb030a0894ebd0cf2f8bcad8c6e7f432",
            "model-00002-of-00003.safetensors": "2aaef7703afbe46951d068d6543f88ae1c34ba4c675e0572cfdbc2c9bdbeb60f",
            "model-00003-of-00003.safetensors": "28c0e5954fafb5c4771f32163c5b42a22e081bdbed1801d1e2662a105ce22ca9"
          }
        }
      },
      {
        "event": "case_end",
        "model": "Q2",
        "target": 32768,
        "status": "terminal",
        "actual_prompt_tokens": 32768,
        "actual_output_tokens": 10549,
        "cached_tokens": 0,
        "finish_reason": "stop",
        "prefill_tok_s": 222.29896136409977,
        "decode_tok_s": 29.57387364243531,
        "prefill_seconds": 147.40509716700763,
        "decode_seconds": 356.69997537499876,
        "ttft_seconds": 147.459398417006,
        "wall_seconds": 504.16576879200875,
        "mlx_peak_memory_gb": 16.601174644,
        "resources": {
          "sample_count": 102,
          "server_rss_peak_gib": 10.671371459960938,
          "swap_start_gib": 8.727353515625,
          "swap_peak_gib": 8.727353515625,
          "memory_free_min_percent": 70.0,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "output_integrity": false,
        "actual_rows": 3,
        "rolling_decode": [
          {
            "tokens": 128,
            "tokens_per_second": 30.13233332408169
          },
          {
            "tokens": 256,
            "tokens_per_second": 30.032736266837553
          },
          {
            "tokens": 384,
            "tokens_per_second": 29.632867864036
          },
          {
            "tokens": 512,
            "tokens_per_second": 30.61806236647554
          },
          {
            "tokens": 640,
            "tokens_per_second": 30.09480716787277
          },
          {
            "tokens": 768,
            "tokens_per_second": 30.372662486394276
          },
          {
            "tokens": 896,
            "tokens_per_second": 28.636833584358467
          },
          {
            "tokens": 1024,
            "tokens_per_second": 29.990374380828648
          },
          {
            "tokens": 1152,
            "tokens_per_second": 29.56553190562142
          },
          {
            "tokens": 1280,
            "tokens_per_second": 29.857008546278855
          },
          {
            "tokens": 1408,
            "tokens_per_second": 29.42687821398768
          },
          {
            "tokens": 1536,
            "tokens_per_second": 29.952791005981027
          },
          {
            "tokens": 1664,
            "tokens_per_second": 29.428635009010794
          },
          {
            "tokens": 1792,
            "tokens_per_second": 29.368583480969495
          },
          {
            "tokens": 1920,
            "tokens_per_second": 29.508340337294033
          },
          {
            "tokens": 2048,
            "tokens_per_second": 30.005622535548493
          },
          {
            "tokens": 2176,
            "tokens_per_second": 28.69314976105412
          },
          {
            "tokens": 2304,
            "tokens_per_second": 29.917592223564377
          },
          {
            "tokens": 2432,
            "tokens_per_second": 29.39818386636402
          },
          {
            "tokens": 2560,
            "tokens_per_second": 29.899721761824164
          },
          {
            "tokens": 2688,
            "tokens_per_second": 29.23361480865224
          },
          {
            "tokens": 2816,
            "tokens_per_second": 29.922813459798476
          },
          {
            "tokens": 2944,
            "tokens_per_second": 29.632203015137684
          },
          {
            "tokens": 3072,
            "tokens_per_second": 29.833123582254714
          },
          {
            "tokens": 3200,
            "tokens_per_second": 29.62136376071738
          },
          {
            "tokens": 3328,
            "tokens_per_second": 29.10736329812111
          },
          {
            "tokens": 3456,
            "tokens_per_second": 29.539457924767248
          },
          {
            "tokens": 3584,
            "tokens_per_second": 30.125537000754825
          },
          {
            "tokens": 3712,
            "tokens_per_second": 29.754151379944656
          },
          {
            "tokens": 3840,
            "tokens_per_second": 30.120831305627103
          },
          {
            "tokens": 3968,
            "tokens_per_second": 29.761613830345816
          },
          {
            "tokens": 4096,
            "tokens_per_second": 29.433514930569142
          },
          {
            "tokens": 4224,
            "tokens_per_second": 29.534445417193417
          },
          {
            "tokens": 4352,
            "tokens_per_second": 30.001011364558405
          },
          {
            "tokens": 4480,
            "tokens_per_second": 29.538697845875888
          },
          {
            "tokens": 4608,
            "tokens_per_second": 29.988616337532154
          },
          {
            "tokens": 4736,
            "tokens_per_second": 29.54454600816122
          },
          {
            "tokens": 4864,
            "tokens_per_second": 29.32460900990071
          },
          {
            "tokens": 4992,
            "tokens_per_second": 29.296509551386347
          },
          {
            "tokens": 5120,
            "tokens_per_second": 30.004313410732905
          },
          {
            "tokens": 5248,
            "tokens_per_second": 29.53691056660859
          },
          {
            "tokens": 5376,
            "tokens_per_second": 30.12512281711615
          },
          {
            "tokens": 5504,
            "tokens_per_second": 29.527751484563304
          },
          {
            "tokens": 5632,
            "tokens_per_second": 30.126138199564387
          },
          {
            "tokens": 5760,
            "tokens_per_second": 29.385299705391557
          },
          {
            "tokens": 5888,
            "tokens_per_second": 30.036503733618535
          },
          {
            "tokens": 6016,
            "tokens_per_second": 28.98577663832434
          },
          {
            "tokens": 6144,
            "tokens_per_second": 29.836894462575838
          },
          {
            "tokens": 6272,
            "tokens_per_second": 29.455794133116033
          },
          {
            "tokens": 6400,
            "tokens_per_second": 29.911416638480077
          },
          {
            "tokens": 6528,
            "tokens_per_second": 28.535332121679232
          },
          {
            "tokens": 6656,
            "tokens_per_second": 29.98702592339362
          },
          {
            "tokens": 6784,
            "tokens_per_second": 29.422229304403643
          },
          {
            "tokens": 6912,
            "tokens_per_second": 29.72774638694481
          },
          {
            "tokens": 7040,
            "tokens_per_second": 29.575412319187716
          },
          {
            "tokens": 7168,
            "tokens_per_second": 29.99261490449587
          },
          {
            "tokens": 7296,
            "tokens_per_second": 27.740646020044647
          },
          {
            "tokens": 7424,
            "tokens_per_second": 29.96446576972357
          },
          {
            "tokens": 7552,
            "tokens_per_second": 29.45549645300996
          },
          {
            "tokens": 7680,
            "tokens_per_second": 30.003134216463526
          },
          {
            "tokens": 7808,
            "tokens_per_second": 29.403699295530345
          },
          {
            "tokens": 7936,
            "tokens_per_second": 28.694883555255743
          },
          {
            "tokens": 8064,
            "tokens_per_second": 28.42188957195412
          },
          {
            "tokens": 8192,
            "tokens_per_second": 29.721190849108044
          },
          {
            "tokens": 8320,
            "tokens_per_second": 29.41181060112108
          },
          {
            "tokens": 8448,
            "tokens_per_second": 30.01937393396898
          },
          {
            "tokens": 8576,
            "tokens_per_second": 29.312123745024326
          },
          {
            "tokens": 8704,
            "tokens_per_second": 29.800946843300963
          },
          {
            "tokens": 8832,
            "tokens_per_second": 29.276119637883497
          },
          {
            "tokens": 8960,
            "tokens_per_second": 29.858116794906522
          },
          {
            "tokens": 9088,
            "tokens_per_second": 29.20917804847313
          },
          {
            "tokens": 9216,
            "tokens_per_second": 29.790387386734885
          },
          {
            "tokens": 9344,
            "tokens_per_second": 29.19250537230576
          },
          {
            "tokens": 9472,
            "tokens_per_second": 29.648036400218217
          },
          {
            "tokens": 9600,
            "tokens_per_second": 29.103614366461674
          },
          {
            "tokens": 9728,
            "tokens_per_second": 29.762383694769106
          },
          {
            "tokens": 9856,
            "tokens_per_second": 29.12856714473411
          },
          {
            "tokens": 9984,
            "tokens_per_second": 29.71127603042585
          },
          {
            "tokens": 10112,
            "tokens_per_second": 29.179154201205762
          },
          {
            "tokens": 10240,
            "tokens_per_second": 29.561741698829678
          },
          {
            "tokens": 10368,
            "tokens_per_second": 29.143012160133598
          },
          {
            "tokens": 10496,
            "tokens_per_second": 29.688618289043863
          }
        ],
        "response": "/Users/Shared/projects/local-llm-benchmark/runs/q2-speed-remainder-default-metal-20261002-1407/raw/32768.response.txt",
        "display_model": "Q2",
        "run_id": "q2-speed-remainder-default-metal-20261002-1407",
        "source_line": 4,
        "source_path": "runs/q2-speed-remainder-default-metal-20261002-1407/results.jsonl",
        "independently_valid_output": false,
        "identity": {
          "revision": "dcc3732f8c93ccf5580bf7a55e4ae639a40f194c",
          "quantization": "AWQ calibrated affine 2-bit group32; BF16 vision",
          "backend": "MLX-VLM stream_generate; Hadamard loader only for Bonsai",
          "sampler": {
            "temperature": 1.0,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0.0,
            "presence_penalty": 0.0,
            "repetition_penalty": 1.0,
            "frequency_penalty": 0.0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "default",
          "weight_sha256": {
            "model-00001-of-00003.safetensors": "ac770d7bee7bc2c01c4aa212216899a3cb030a0894ebd0cf2f8bcad8c6e7f432",
            "model-00002-of-00003.safetensors": "2aaef7703afbe46951d068d6543f88ae1c34ba4c675e0572cfdbc2c9bdbeb60f",
            "model-00003-of-00003.safetensors": "28c0e5954fafb5c4771f32163c5b42a22e081bdbed1801d1e2662a105ce22ca9"
          }
        }
      },
      {
        "event": "case_end",
        "model": "Q2",
        "target": 65536,
        "status": "terminal",
        "actual_prompt_tokens": 65536,
        "actual_output_tokens": 732,
        "cached_tokens": 0,
        "finish_reason": "stop",
        "prefill_tok_s": 171.21476203454768,
        "decode_tok_s": 26.867396911928825,
        "prefill_seconds": 382.7707332080172,
        "decode_seconds": 27.244917042000452,
        "ttft_seconds": 382.8595175000082,
        "wall_seconds": 410.11106120899785,
        "mlx_peak_memory_gb": 19.617600118,
        "resources": {
          "sample_count": 83,
          "server_rss_peak_gib": 10.847625732421875,
          "swap_start_gib": 8.719541015625,
          "swap_peak_gib": 8.719541015625,
          "memory_free_min_percent": 70.0,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "output_integrity": false,
        "actual_rows": 0,
        "rolling_decode": [
          {
            "tokens": 128,
            "tokens_per_second": 27.295600421730544
          },
          {
            "tokens": 256,
            "tokens_per_second": 27.132121029244566
          },
          {
            "tokens": 384,
            "tokens_per_second": 26.383717331923123
          },
          {
            "tokens": 512,
            "tokens_per_second": 27.091534355768253
          },
          {
            "tokens": 640,
            "tokens_per_second": 26.372795882302004
          }
        ],
        "response": "/Users/Shared/projects/local-llm-benchmark/runs/q2-speed-remainder-default-metal-20261002-1407/raw/65536.response.txt",
        "display_model": "Q2",
        "run_id": "q2-speed-remainder-default-metal-20261002-1407",
        "source_line": 6,
        "source_path": "runs/q2-speed-remainder-default-metal-20261002-1407/results.jsonl",
        "independently_valid_output": false,
        "identity": {
          "revision": "dcc3732f8c93ccf5580bf7a55e4ae639a40f194c",
          "quantization": "AWQ calibrated affine 2-bit group32; BF16 vision",
          "backend": "MLX-VLM stream_generate; Hadamard loader only for Bonsai",
          "sampler": {
            "temperature": 1.0,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0.0,
            "presence_penalty": 0.0,
            "repetition_penalty": 1.0,
            "frequency_penalty": 0.0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "default",
          "weight_sha256": {
            "model-00001-of-00003.safetensors": "ac770d7bee7bc2c01c4aa212216899a3cb030a0894ebd0cf2f8bcad8c6e7f432",
            "model-00002-of-00003.safetensors": "2aaef7703afbe46951d068d6543f88ae1c34ba4c675e0572cfdbc2c9bdbeb60f",
            "model-00003-of-00003.safetensors": "28c0e5954fafb5c4771f32163c5b42a22e081bdbed1801d1e2662a105ce22ca9"
          }
        }
      },
      {
        "event": "case_end",
        "model": "Q2",
        "target": 16384,
        "status": "terminal",
        "actual_prompt_tokens": 16384,
        "actual_output_tokens": 4048,
        "cached_tokens": 0,
        "finish_reason": "stop",
        "prefill_tok_s": 246.82683122761506,
        "decode_tok_s": 32.688347991067744,
        "prefill_seconds": 66.3785209999769,
        "decode_seconds": 123.83617554200464,
        "ttft_seconds": 66.4078851660015,
        "wall_seconds": 190.25067462498555,
        "mlx_peak_memory_gb": 14.878708338,
        "resources": {
          "sample_count": 39,
          "server_rss_peak_gib": 10.608856201171875,
          "swap_start_gib": 8.641416015625,
          "swap_peak_gib": 8.641416015625,
          "memory_free_min_percent": 76.0,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "output_integrity": false,
        "actual_rows": 0,
        "rolling_decode": [
          {
            "tokens": 128,
            "tokens_per_second": 36.24334902304423
          },
          {
            "tokens": 256,
            "tokens_per_second": 35.93895516459813
          },
          {
            "tokens": 384,
            "tokens_per_second": 35.65987513236142
          },
          {
            "tokens": 512,
            "tokens_per_second": 34.88850827838388
          },
          {
            "tokens": 640,
            "tokens_per_second": 33.926952289793185
          },
          {
            "tokens": 768,
            "tokens_per_second": 32.99716717382603
          },
          {
            "tokens": 896,
            "tokens_per_second": 32.43546127172583
          },
          {
            "tokens": 1024,
            "tokens_per_second": 32.14570475445226
          },
          {
            "tokens": 1152,
            "tokens_per_second": 31.700037405469804
          },
          {
            "tokens": 1280,
            "tokens_per_second": 31.655611355012642
          },
          {
            "tokens": 1408,
            "tokens_per_second": 31.654272040729964
          },
          {
            "tokens": 1536,
            "tokens_per_second": 31.589681297874364
          },
          {
            "tokens": 1664,
            "tokens_per_second": 31.745017732108366
          },
          {
            "tokens": 1792,
            "tokens_per_second": 31.92452178683976
          },
          {
            "tokens": 1920,
            "tokens_per_second": 31.879688049888948
          },
          {
            "tokens": 2048,
            "tokens_per_second": 32.01276909314016
          },
          {
            "tokens": 2176,
            "tokens_per_second": 32.1728017914253
          },
          {
            "tokens": 2304,
            "tokens_per_second": 32.00209347302748
          },
          {
            "tokens": 2432,
            "tokens_per_second": 31.66543978547796
          },
          {
            "tokens": 2560,
            "tokens_per_second": 32.04538762098121
          },
          {
            "tokens": 2688,
            "tokens_per_second": 32.10487223452758
          },
          {
            "tokens": 2816,
            "tokens_per_second": 32.58773750036323
          },
          {
            "tokens": 2944,
            "tokens_per_second": 32.57363666859289
          },
          {
            "tokens": 3072,
            "tokens_per_second": 32.843541195653444
          },
          {
            "tokens": 3200,
            "tokens_per_second": 32.856258390970645
          },
          {
            "tokens": 3328,
            "tokens_per_second": 33.129824328379314
          },
          {
            "tokens": 3456,
            "tokens_per_second": 32.80238985345838
          },
          {
            "tokens": 3584,
            "tokens_per_second": 32.65920982053816
          },
          {
            "tokens": 3712,
            "tokens_per_second": 32.80723780921286
          },
          {
            "tokens": 3840,
            "tokens_per_second": 32.83873726704246
          },
          {
            "tokens": 3968,
            "tokens_per_second": 31.340356021534138
          }
        ],
        "response": "/Users/Shared/projects/local-llm-benchmark/runs/q2-speed-remainder-16k-20261002-1518/raw/16384.response.txt",
        "display_model": "Q2",
        "run_id": "q2-speed-remainder-16k-20261002-1518",
        "source_line": 2,
        "source_path": "runs/q2-speed-remainder-16k-20261002-1518/results.jsonl",
        "independently_valid_output": false,
        "identity": {
          "revision": "dcc3732f8c93ccf5580bf7a55e4ae639a40f194c",
          "quantization": "AWQ calibrated affine 2-bit group32; BF16 vision",
          "backend": "MLX-VLM stream_generate; Hadamard loader only for Bonsai",
          "sampler": {
            "temperature": 1.0,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0.0,
            "presence_penalty": 0.0,
            "repetition_penalty": 1.0,
            "frequency_penalty": 0.0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "default",
          "weight_sha256": {
            "model-00001-of-00003.safetensors": "ac770d7bee7bc2c01c4aa212216899a3cb030a0894ebd0cf2f8bcad8c6e7f432",
            "model-00002-of-00003.safetensors": "2aaef7703afbe46951d068d6543f88ae1c34ba4c675e0572cfdbc2c9bdbeb60f",
            "model-00003-of-00003.safetensors": "28c0e5954fafb5c4771f32163c5b42a22e081bdbed1801d1e2662a105ce22ca9"
          }
        }
      },
      {
        "event": "case_end",
        "case": "8192-mtp0",
        "model": "Q4 OptiQ",
        "target": 8192,
        "mtp_depth": 0,
        "actual_prompt_tokens": 8192,
        "actual_output_tokens": 1290,
        "cached_tokens": 0,
        "prefill_seconds": 37.96030408299703,
        "prefill_tok_s": 215.80438297040186,
        "decode_seconds": 100.05861212500895,
        "decode_tok_s": 12.892443464919634,
        "ttft_seconds": 38.10340454100515,
        "wall_seconds": 138.01891620800598,
        "mlx_peak_memory_gb": 21.233125516,
        "finish_reason": "stop",
        "terminal_event": true,
        "output_integrity": true,
        "actual_rows": 128,
        "thinking_end_present": true,
        "resources": {
          "sample_count": 29,
          "server_rss_peak_gib": 18.697280883789062,
          "swap_start_gib": 0.617978515625,
          "swap_peak_gib": 0.617978515625,
          "memory_free_min_percent": 72.0,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "rolling_decode": [
          {
            "tokens": 129,
            "tokens_per_second": 17.052565993079227
          },
          {
            "tokens": 257,
            "tokens_per_second": 10.222820584356281
          },
          {
            "tokens": 385,
            "tokens_per_second": 18.861627008055997
          },
          {
            "tokens": 513,
            "tokens_per_second": 19.943302723476982
          },
          {
            "tokens": 641,
            "tokens_per_second": 24.440179860917475
          },
          {
            "tokens": 769,
            "tokens_per_second": 9.19988068643152
          },
          {
            "tokens": 897,
            "tokens_per_second": 6.101571381055475
          },
          {
            "tokens": 1025,
            "tokens_per_second": 20.205550034459698
          },
          {
            "tokens": 1153,
            "tokens_per_second": 21.750943443072966
          },
          {
            "tokens": 1281,
            "tokens_per_second": 9.133443959777404
          }
        ],
        "drafts_attempted": 0,
        "accepted_emitted": 0,
        "time": "2026-10-02T02:13:01.055830+00:00",
        "display_model": "Q4 OptiQ",
        "run_id": "qwen-q4-optiq-speed-20261002-0953",
        "source_line": 4,
        "source_path": "runs/qwen-q4-optiq-speed-20261002-0953/results.jsonl",
        "independently_valid_output": true,
        "identity": {
          "revision": "a97e1450285cb818b0572a3515f0fc59b8cd7228",
          "quantization": "OptiQ mixed 4/8-bit, not pure 4-bit; BF16 vision sidecar",
          "backend": "OptiQ OptiqEngine.generate_stream, identical engine for AR and MTP",
          "sampler": {
            "temperature": 1.0,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0.0,
            "presence_penalty": 0.0,
            "repetition_penalty": 1.0,
            "frequency_penalty": 0.0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "MLX defaults; no Bonsai repair caps",
          "weight_sha256": null
        }
      },
      {
        "event": "case_end",
        "case": "32768-mtp0",
        "model": "Q4 OptiQ",
        "target": 32768,
        "mtp_depth": 0,
        "actual_prompt_tokens": 32768,
        "actual_output_tokens": 3422,
        "cached_tokens": 0,
        "prefill_seconds": 146.00817637500586,
        "prefill_tok_s": 224.4257877438248,
        "decode_seconds": 157.11561858399364,
        "decode_tok_s": 21.78013892470281,
        "ttft_seconds": 146.12727491698752,
        "wall_seconds": 303.1237949589995,
        "mlx_peak_memory_gb": 23.598318664,
        "finish_reason": "stop",
        "terminal_event": true,
        "output_integrity": true,
        "actual_rows": 128,
        "thinking_end_present": true,
        "resources": {
          "sample_count": 62,
          "server_rss_peak_gib": 18.763214111328125,
          "swap_start_gib": 47.71228515625,
          "swap_peak_gib": 47.71228515625,
          "memory_free_min_percent": 81.0,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "rolling_decode": [
          {
            "tokens": 129,
            "tokens_per_second": 22.199586159829686
          },
          {
            "tokens": 257,
            "tokens_per_second": 21.9619386175794
          },
          {
            "tokens": 385,
            "tokens_per_second": 22.09956945062157
          },
          {
            "tokens": 513,
            "tokens_per_second": 21.86477335067628
          },
          {
            "tokens": 641,
            "tokens_per_second": 22.061925990285136
          },
          {
            "tokens": 769,
            "tokens_per_second": 21.927168251476722
          },
          {
            "tokens": 897,
            "tokens_per_second": 21.944518188657995
          },
          {
            "tokens": 1025,
            "tokens_per_second": 21.767785065672243
          },
          {
            "tokens": 1153,
            "tokens_per_second": 22.03504658254151
          },
          {
            "tokens": 1281,
            "tokens_per_second": 21.756132186988584
          },
          {
            "tokens": 1409,
            "tokens_per_second": 21.816745600715866
          },
          {
            "tokens": 1537,
            "tokens_per_second": 21.818763704783382
          },
          {
            "tokens": 1665,
            "tokens_per_second": 21.846189157767373
          },
          {
            "tokens": 1793,
            "tokens_per_second": 21.817349103223
          },
          {
            "tokens": 1921,
            "tokens_per_second": 21.73800286079797
          },
          {
            "tokens": 2049,
            "tokens_per_second": 21.656803409733566
          },
          {
            "tokens": 2177,
            "tokens_per_second": 21.770635709676398
          },
          {
            "tokens": 2305,
            "tokens_per_second": 21.553286116124397
          },
          {
            "tokens": 2433,
            "tokens_per_second": 21.670064923644752
          },
          {
            "tokens": 2561,
            "tokens_per_second": 21.397512643999484
          },
          {
            "tokens": 2689,
            "tokens_per_second": 21.599612000126328
          },
          {
            "tokens": 2817,
            "tokens_per_second": 21.47500558801434
          },
          {
            "tokens": 2945,
            "tokens_per_second": 21.7022905054698
          },
          {
            "tokens": 3073,
            "tokens_per_second": 21.67014976232899
          },
          {
            "tokens": 3201,
            "tokens_per_second": 21.823212626683194
          },
          {
            "tokens": 3329,
            "tokens_per_second": 21.479163129351754
          }
        ],
        "drafts_attempted": 0,
        "accepted_emitted": 0,
        "time": "2026-10-02T03:10:00.395889+00:00",
        "display_model": "Q4 OptiQ",
        "run_id": "q4-speed-remainder-20261002-110447",
        "source_line": 4,
        "source_path": "runs/q4-speed-remainder-20261002-110447/results.jsonl",
        "independently_valid_output": true,
        "identity": {
          "revision": "a97e1450285cb818b0572a3515f0fc59b8cd7228",
          "quantization": "OptiQ mixed 4/8-bit, not pure 4-bit; BF16 vision sidecar",
          "backend": "OptiQ OptiqEngine.generate_stream, identical engine for AR and MTP",
          "sampler": {
            "temperature": 1.0,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0.0,
            "presence_penalty": 0.0,
            "repetition_penalty": 1.0,
            "frequency_penalty": 0.0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "MLX defaults; no Bonsai repair caps",
          "weight_sha256": null
        }
      },
      {
        "event": "case_end",
        "case": "65536-mtp0",
        "model": "Q4 OptiQ",
        "target": 65536,
        "mtp_depth": 0,
        "actual_prompt_tokens": 65536,
        "actual_output_tokens": 1997,
        "cached_tokens": 0,
        "prefill_seconds": 388.44467029100633,
        "prefill_tok_s": 168.71386071767492,
        "decode_seconds": 131.06075216800673,
        "decode_tok_s": 15.237208446965468,
        "ttft_seconds": 388.795512584009,
        "wall_seconds": 519.5054224590131,
        "mlx_peak_memory_gb": 25.537152048,
        "finish_reason": "stop",
        "terminal_event": true,
        "output_integrity": true,
        "actual_rows": 128,
        "thinking_end_present": true,
        "resources": {
          "sample_count": 105,
          "server_rss_peak_gib": 18.931243896484375,
          "swap_start_gib": 21.78265625,
          "swap_peak_gib": 21.78265625,
          "memory_free_min_percent": 63.0,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "rolling_decode": [
          {
            "tokens": 129,
            "tokens_per_second": 18.79475754009255
          },
          {
            "tokens": 257,
            "tokens_per_second": 18.593035582718805
          },
          {
            "tokens": 385,
            "tokens_per_second": 18.8661257027419
          },
          {
            "tokens": 513,
            "tokens_per_second": 18.621392709609477
          },
          {
            "tokens": 641,
            "tokens_per_second": 18.857015866986234
          },
          {
            "tokens": 769,
            "tokens_per_second": 16.644366178595973
          },
          {
            "tokens": 897,
            "tokens_per_second": 13.724695773951611
          },
          {
            "tokens": 1025,
            "tokens_per_second": 16.522551241336764
          },
          {
            "tokens": 1153,
            "tokens_per_second": 12.173551427134141
          },
          {
            "tokens": 1281,
            "tokens_per_second": 11.324407397916842
          },
          {
            "tokens": 1409,
            "tokens_per_second": 16.44666653615673
          },
          {
            "tokens": 1537,
            "tokens_per_second": 16.109307693702107
          },
          {
            "tokens": 1665,
            "tokens_per_second": 13.455515840777123
          },
          {
            "tokens": 1793,
            "tokens_per_second": 12.209591710986818
          },
          {
            "tokens": 1921,
            "tokens_per_second": 13.11887956793312
          }
        ],
        "drafts_attempted": 0,
        "accepted_emitted": 0,
        "time": "2026-10-02T04:41:05.796857+00:00",
        "display_model": "Q4 OptiQ",
        "run_id": "q4-speed-remainder-20261002-123214",
        "source_line": 4,
        "source_path": "runs/q4-speed-remainder-20261002-123214/results.jsonl",
        "independently_valid_output": true,
        "identity": {
          "revision": "a97e1450285cb818b0572a3515f0fc59b8cd7228",
          "quantization": "OptiQ mixed 4/8-bit, not pure 4-bit; BF16 vision sidecar",
          "backend": "OptiQ OptiqEngine.generate_stream, identical engine for AR and MTP",
          "sampler": {
            "temperature": 1.0,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0.0,
            "presence_penalty": 0.0,
            "repetition_penalty": 1.0,
            "frequency_penalty": 0.0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "MLX defaults; no Bonsai repair caps",
          "weight_sha256": null
        }
      },
      {
        "event": "case_end",
        "case": "16384-mtp0",
        "model": "Q4 OptiQ",
        "target": 16384,
        "mtp_depth": 0,
        "actual_prompt_tokens": 16384,
        "actual_output_tokens": 2681,
        "cached_tokens": 0,
        "prefill_seconds": 72.46845025001676,
        "prefill_tok_s": 226.08459189447356,
        "decode_seconds": 123.90099987498252,
        "decode_tok_s": 21.638243458125107,
        "ttft_seconds": 72.57917058299063,
        "wall_seconds": 196.36945012499928,
        "mlx_peak_memory_gb": 22.050554952,
        "finish_reason": "stop",
        "terminal_event": true,
        "output_integrity": true,
        "actual_rows": 128,
        "thinking_end_present": true,
        "resources": {
          "sample_count": 40,
          "server_rss_peak_gib": 18.709854125976562,
          "swap_start_gib": 8.641416015625,
          "swap_peak_gib": 8.641416015625,
          "memory_free_min_percent": 60.0,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "rolling_decode": [
          {
            "tokens": 129,
            "tokens_per_second": 22.784038978334173
          },
          {
            "tokens": 257,
            "tokens_per_second": 22.68401805864777
          },
          {
            "tokens": 385,
            "tokens_per_second": 22.556806033796466
          },
          {
            "tokens": 513,
            "tokens_per_second": 19.83810901911361
          },
          {
            "tokens": 641,
            "tokens_per_second": 22.668413306570088
          },
          {
            "tokens": 769,
            "tokens_per_second": 20.90685597421077
          },
          {
            "tokens": 897,
            "tokens_per_second": 19.19492642299442
          },
          {
            "tokens": 1025,
            "tokens_per_second": 19.261631802499362
          },
          {
            "tokens": 1153,
            "tokens_per_second": 19.504537634541315
          },
          {
            "tokens": 1281,
            "tokens_per_second": 19.52863854811993
          },
          {
            "tokens": 1409,
            "tokens_per_second": 22.54160483671588
          },
          {
            "tokens": 1537,
            "tokens_per_second": 22.62626955411216
          },
          {
            "tokens": 1665,
            "tokens_per_second": 22.68127873456115
          },
          {
            "tokens": 1793,
            "tokens_per_second": 22.626231558089746
          },
          {
            "tokens": 1921,
            "tokens_per_second": 22.512124283585102
          },
          {
            "tokens": 2049,
            "tokens_per_second": 22.41847141927441
          },
          {
            "tokens": 2177,
            "tokens_per_second": 22.368964669261054
          },
          {
            "tokens": 2305,
            "tokens_per_second": 22.428496084448412
          },
          {
            "tokens": 2433,
            "tokens_per_second": 22.357003869230727
          },
          {
            "tokens": 2561,
            "tokens_per_second": 22.331305091895242
          }
        ],
        "drafts_attempted": 0,
        "accepted_emitted": 0,
        "time": "2026-10-02T07:27:46.045648+00:00",
        "display_model": "Q4 OptiQ",
        "run_id": "q4-speed-remainder-16k-20261002-1518",
        "source_line": 4,
        "source_path": "runs/q4-speed-remainder-16k-20261002-1518/results.jsonl",
        "independently_valid_output": true,
        "identity": {
          "revision": "a97e1450285cb818b0572a3515f0fc59b8cd7228",
          "quantization": "OptiQ mixed 4/8-bit, not pure 4-bit; BF16 vision sidecar",
          "backend": "OptiQ OptiqEngine.generate_stream, identical engine for AR and MTP",
          "sampler": {
            "temperature": 1.0,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0.0,
            "presence_penalty": 0.0,
            "repetition_penalty": 1.0,
            "frequency_penalty": 0.0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "MLX defaults; no Bonsai repair caps",
          "weight_sha256": null
        }
      },
      {
        "event": "case_end",
        "case": "8192-mtp0",
        "model": "Q8 MLX / OptiQ engine",
        "target": 8192,
        "mtp_depth": 0,
        "actual_prompt_tokens": 8192,
        "actual_output_tokens": 1388,
        "cached_tokens": 0,
        "prefill_seconds": 33.44259587499255,
        "prefill_tok_s": 244.95706106731242,
        "decode_seconds": 74.98254858300788,
        "decode_tok_s": 18.510973902993484,
        "ttft_seconds": 33.50234316699789,
        "wall_seconds": 108.42514445800043,
        "mlx_peak_memory_gb": 30.450943048,
        "finish_reason": "stop",
        "terminal_event": true,
        "output_integrity": true,
        "actual_rows": 128,
        "thinking_end_present": true,
        "resources": {
          "sample_count": 23,
          "server_rss_peak_gib": 27.233657836914062,
          "swap_start_gib": 47.68884765625,
          "swap_peak_gib": 47.68884765625,
          "memory_free_min_percent": 78.0,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "rolling_decode": [
          {
            "tokens": 129,
            "tokens_per_second": 18.538972431051768
          },
          {
            "tokens": 257,
            "tokens_per_second": 18.715968783218763
          },
          {
            "tokens": 385,
            "tokens_per_second": 18.446225433935666
          },
          {
            "tokens": 513,
            "tokens_per_second": 18.465954865417306
          },
          {
            "tokens": 641,
            "tokens_per_second": 18.518621892721555
          },
          {
            "tokens": 769,
            "tokens_per_second": 18.47728512816865
          },
          {
            "tokens": 897,
            "tokens_per_second": 18.50561763986508
          },
          {
            "tokens": 1025,
            "tokens_per_second": 18.43871235688363
          },
          {
            "tokens": 1153,
            "tokens_per_second": 18.512217435876995
          },
          {
            "tokens": 1281,
            "tokens_per_second": 18.48527025942412
          }
        ],
        "drafts_attempted": 0,
        "accepted_emitted": 0,
        "time": "2026-10-02T03:12:14.406376+00:00",
        "display_model": "Q8 MLX",
        "run_id": "q8-speed-remainder-20261002-110447",
        "source_line": 4,
        "source_path": "runs/q8-speed-remainder-20261002-110447/results.jsonl",
        "independently_valid_output": true,
        "identity": {
          "revision": "815b83c0df8ffd1d1b5244cf75fd6ef14fca9ef9",
          "quantization": "MLX affine 8-bit",
          "backend": "OptiQ OptiqEngine.generate_stream, identical engine for AR and MTP",
          "sampler": {
            "temperature": 1.0,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0.0,
            "presence_penalty": 0.0,
            "repetition_penalty": 1.0,
            "frequency_penalty": 0.0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "MLX defaults; no Bonsai repair caps",
          "weight_sha256": null
        }
      },
      {
        "event": "case_end",
        "case": "32768-mtp0",
        "model": "Q8 MLX / OptiQ engine",
        "target": 32768,
        "mtp_depth": 0,
        "actual_prompt_tokens": 32768,
        "actual_output_tokens": 1605,
        "cached_tokens": 0,
        "prefill_seconds": 146.95731591699587,
        "prefill_tok_s": 222.9763097912591,
        "decode_seconds": 93.56864637399849,
        "decode_tok_s": 17.153181778271495,
        "ttft_seconds": 147.08145462500397,
        "wall_seconds": 240.52596229099436,
        "mlx_peak_memory_gb": 32.384369712,
        "finish_reason": "stop",
        "terminal_event": true,
        "output_integrity": true,
        "actual_rows": 128,
        "thinking_end_present": true,
        "resources": {
          "sample_count": 49,
          "server_rss_peak_gib": 27.298294067382812,
          "swap_start_gib": 47.68884765625,
          "swap_peak_gib": 47.68884765625,
          "memory_free_min_percent": 68.0,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "rolling_decode": [
          {
            "tokens": 129,
            "tokens_per_second": 17.165473229358255
          },
          {
            "tokens": 257,
            "tokens_per_second": 16.99463988870346
          },
          {
            "tokens": 385,
            "tokens_per_second": 17.225502065771707
          },
          {
            "tokens": 513,
            "tokens_per_second": 17.210631784101324
          },
          {
            "tokens": 641,
            "tokens_per_second": 17.123463959178768
          },
          {
            "tokens": 769,
            "tokens_per_second": 17.076133581782507
          },
          {
            "tokens": 897,
            "tokens_per_second": 17.24697952584635
          },
          {
            "tokens": 1025,
            "tokens_per_second": 17.114138624254924
          },
          {
            "tokens": 1153,
            "tokens_per_second": 17.318172521809913
          },
          {
            "tokens": 1281,
            "tokens_per_second": 17.086112560482402
          },
          {
            "tokens": 1409,
            "tokens_per_second": 17.18452164926332
          },
          {
            "tokens": 1537,
            "tokens_per_second": 17.049887113477414
          }
        ],
        "drafts_attempted": 0,
        "accepted_emitted": 0,
        "time": "2026-10-02T03:16:15.449741+00:00",
        "display_model": "Q8 MLX",
        "run_id": "q8-speed-remainder-20261002-110447",
        "source_line": 7,
        "source_path": "runs/q8-speed-remainder-20261002-110447/results.jsonl",
        "independently_valid_output": true,
        "identity": {
          "revision": "815b83c0df8ffd1d1b5244cf75fd6ef14fca9ef9",
          "quantization": "MLX affine 8-bit",
          "backend": "OptiQ OptiqEngine.generate_stream, identical engine for AR and MTP",
          "sampler": {
            "temperature": 1.0,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0.0,
            "presence_penalty": 0.0,
            "repetition_penalty": 1.0,
            "frequency_penalty": 0.0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "MLX defaults; no Bonsai repair caps",
          "weight_sha256": null
        }
      },
      {
        "event": "case_end",
        "case": "65536-mtp0",
        "model": "Q8 MLX / OptiQ engine",
        "target": 65536,
        "mtp_depth": 0,
        "actual_prompt_tokens": 65536,
        "actual_output_tokens": 1428,
        "cached_tokens": 0,
        "prefill_seconds": 401.4761861670122,
        "prefill_tok_s": 163.23757736588973,
        "decode_seconds": 98.80645570799243,
        "decode_tok_s": 14.452496952428277,
        "ttft_seconds": 402.14226870800485,
        "wall_seconds": 500.28264187500463,
        "mlx_peak_memory_gb": 34.664956964,
        "finish_reason": "stop",
        "terminal_event": true,
        "output_integrity": true,
        "actual_rows": 128,
        "thinking_end_present": true,
        "resources": {
          "sample_count": 101,
          "server_rss_peak_gib": 27.472183227539062,
          "swap_start_gib": 21.67328125,
          "swap_peak_gib": 21.67328125,
          "memory_free_min_percent": 61.0,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "rolling_decode": [
          {
            "tokens": 129,
            "tokens_per_second": 14.254703212270126
          },
          {
            "tokens": 257,
            "tokens_per_second": 14.566266719751852
          },
          {
            "tokens": 385,
            "tokens_per_second": 14.878579818649808
          },
          {
            "tokens": 513,
            "tokens_per_second": 14.68538267060768
          },
          {
            "tokens": 641,
            "tokens_per_second": 14.849733387103639
          },
          {
            "tokens": 769,
            "tokens_per_second": 14.635870337092177
          },
          {
            "tokens": 897,
            "tokens_per_second": 14.745918111906535
          },
          {
            "tokens": 1025,
            "tokens_per_second": 13.688358740620204
          },
          {
            "tokens": 1153,
            "tokens_per_second": 14.482883141507811
          },
          {
            "tokens": 1281,
            "tokens_per_second": 14.50572671113969
          },
          {
            "tokens": 1409,
            "tokens_per_second": 14.593746163621926
          }
        ],
        "drafts_attempted": 0,
        "accepted_emitted": 0,
        "time": "2026-10-02T04:50:04.561814+00:00",
        "display_model": "Q8 MLX",
        "run_id": "q8-speed-remainder-20261002-123214",
        "source_line": 4,
        "source_path": "runs/q8-speed-remainder-20261002-123214/results.jsonl",
        "independently_valid_output": true,
        "identity": {
          "revision": "815b83c0df8ffd1d1b5244cf75fd6ef14fca9ef9",
          "quantization": "MLX affine 8-bit",
          "backend": "OptiQ OptiqEngine.generate_stream, identical engine for AR and MTP",
          "sampler": {
            "temperature": 1.0,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0.0,
            "presence_penalty": 0.0,
            "repetition_penalty": 1.0,
            "frequency_penalty": 0.0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "MLX defaults; no Bonsai repair caps",
          "weight_sha256": null
        }
      },
      {
        "event": "case_end",
        "case": "16384-mtp0",
        "model": "Q8 MLX / OptiQ engine",
        "target": 16384,
        "mtp_depth": 0,
        "actual_prompt_tokens": 16384,
        "actual_output_tokens": 1455,
        "cached_tokens": 0,
        "prefill_seconds": 69.57550416700542,
        "prefill_tok_s": 235.48517824136349,
        "decode_seconds": 82.35414299901458,
        "decode_tok_s": 17.66759930969605,
        "ttft_seconds": 69.70493045801413,
        "wall_seconds": 151.92964716602,
        "mlx_peak_memory_gb": 31.037932592,
        "finish_reason": "stop",
        "terminal_event": true,
        "output_integrity": true,
        "actual_rows": 128,
        "thinking_end_present": true,
        "resources": {
          "sample_count": 32,
          "server_rss_peak_gib": 27.233688354492188,
          "swap_start_gib": 8.633603515625,
          "swap_peak_gib": 8.633603515625,
          "memory_free_min_percent": 64.0,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "rolling_decode": [
          {
            "tokens": 129,
            "tokens_per_second": 17.669054909826148
          },
          {
            "tokens": 257,
            "tokens_per_second": 17.777498461178897
          },
          {
            "tokens": 385,
            "tokens_per_second": 17.741639145496286
          },
          {
            "tokens": 513,
            "tokens_per_second": 17.550644707671918
          },
          {
            "tokens": 641,
            "tokens_per_second": 17.61612253386161
          },
          {
            "tokens": 769,
            "tokens_per_second": 17.61620567059443
          },
          {
            "tokens": 897,
            "tokens_per_second": 17.593272203639945
          },
          {
            "tokens": 1025,
            "tokens_per_second": 17.522503298495565
          },
          {
            "tokens": 1153,
            "tokens_per_second": 17.76065005555666
          },
          {
            "tokens": 1281,
            "tokens_per_second": 17.762940479950576
          },
          {
            "tokens": 1409,
            "tokens_per_second": 17.747953205167736
          }
        ],
        "drafts_attempted": 0,
        "accepted_emitted": 0,
        "time": "2026-10-02T07:30:43.451634+00:00",
        "display_model": "Q8 MLX",
        "run_id": "q8-speed-remainder-16k-20261002-1518",
        "source_line": 4,
        "source_path": "runs/q8-speed-remainder-16k-20261002-1518/results.jsonl",
        "independently_valid_output": true,
        "identity": {
          "revision": "815b83c0df8ffd1d1b5244cf75fd6ef14fca9ef9",
          "quantization": "MLX affine 8-bit",
          "backend": "OptiQ OptiqEngine.generate_stream, identical engine for AR and MTP",
          "sampler": {
            "temperature": 1.0,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0.0,
            "presence_penalty": 0.0,
            "repetition_penalty": 1.0,
            "frequency_penalty": 0.0
          },
          "prefill_step_size": 256,
          "metal_max_ops_per_buffer": null,
          "metal_max_mb_per_buffer": null,
          "metal_submission": "MLX defaults; no Bonsai repair caps",
          "weight_sha256": null
        }
      }
    ],
    "dflash_cross_quant_8k": [
      {
        "actual_prompt_tokens": 8192,
        "actual_output_tokens": 1024,
        "ar_prefill_tok_s": 245.48502791953408,
        "dflash_prefill_tok_s": 249.8408479410896,
        "ar_decode_tok_s": 33.341462665687494,
        "dflash_decode_tok_s": 24.186091948443142,
        "decode_speedup": 0.7254058464967595,
        "end_to_end_speedup": 0.8529064574573277,
        "ar_ttft_seconds": 33.39547479202156,
        "dflash_ttft_seconds": 32.81337150000036,
        "ar_peak_memory_gb": 13.695254626,
        "dflash_peak_memory_gb": 15.161601548,
        "acceptance_rate": 0.44061650045330913,
        "completion_tokens_per_round": 1.903345724907063,
        "model": "Q2",
        "run_id": "qwen38-q2-dflash2-bounded-20261004-2228"
      },
      {
        "actual_prompt_tokens": 8192,
        "actual_output_tokens": 1024,
        "ar_prefill_tok_s": 260.8096204399781,
        "dflash_prefill_tok_s": 262.37734196845696,
        "ar_decode_tok_s": 26.2262282387514,
        "dflash_decode_tok_s": 12.892414688375972,
        "decode_speedup": 0.49158478188359445,
        "end_to_end_speedup": 0.6368485577081806,
        "ar_ttft_seconds": 31.437193584017223,
        "dflash_ttft_seconds": 31.24729387499974,
        "ar_peak_memory_gb": 22.995337302,
        "dflash_peak_memory_gb": 24.462111398,
        "acceptance_rate": 0.79490022172949,
        "completion_tokens_per_round": 3.3355048859934855,
        "model": "Q4 OptiQ",
        "run_id": "qwen38-q4-optiq-dflash2-bounded-20261004-2228"
      },
      {
        "actual_prompt_tokens": 8192,
        "actual_output_tokens": 1024,
        "ar_prefill_tok_s": 311.0840658740691,
        "dflash_prefill_tok_s": 308.96455255940447,
        "ar_decode_tok_s": 33.64360229219802,
        "dflash_decode_tok_s": 41.94554433016933,
        "decode_speedup": 1.2467613891600584,
        "end_to_end_speedup": 1.1138252787157215,
        "ar_ttft_seconds": 26.360460791998776,
        "dflash_ttft_seconds": 26.53787991599529,
        "ar_peak_memory_gb": 12.8489013,
        "dflash_peak_memory_gb": 14.418558808,
        "acceptance_rate": 0.8215488215488216,
        "completion_tokens_per_round": 3.506849315068493,
        "model": "Bonsai",
        "run_id": "qwen38-bonsai-dflash2-bounded-20261004-2235"
      },
      {
        "actual_prompt_tokens": 8192,
        "actual_output_tokens": 1276,
        "ar_prefill_tok_s": 249.14356455664057,
        "dflash_prefill_tok_s": 252.13809857375858,
        "ar_decode_tok_s": 18.63184847284635,
        "dflash_decode_tok_s": 41.35612558849066,
        "decode_speedup": 2.2196469474707343,
        "ar_ttft_seconds": 32.907829665986355,
        "dflash_ttft_seconds": 32.52405837501283,
        "ar_peak_memory_gb": 32.074153044,
        "dflash_peak_memory_gb": 33.597583418,
        "acceptance_rate": 0.95489443378119,
        "completion_tokens_per_round": 4.540925266903915,
        "model": "Q8 MLX",
        "run_id": "qwen38-q8-dflash2-long-context-20261004-134109"
      }
    ],
    "dflash_q8_long_context": [
      {
        "actual_prompt_tokens": 8192,
        "actual_output_tokens": 1276,
        "ar_prefill_tok_s": 249.14356455664057,
        "dflash_prefill_tok_s": 252.13809857375858,
        "ar_decode_tok_s": 18.63184847284635,
        "dflash_decode_tok_s": 41.35612558849066,
        "decode_speedup": 2.2196469474707343,
        "ar_ttft_seconds": 32.907829665986355,
        "dflash_ttft_seconds": 32.52405837501283,
        "ar_peak_memory_gb": 32.074153044,
        "dflash_peak_memory_gb": 33.597583418,
        "acceptance_rate": 0.95489443378119,
        "completion_tokens_per_round": 4.540925266903915,
        "end_to_end_speedup": 1.5987900271454667,
        "target": 8192,
        "run_id": "qwen38-q8-dflash2-long-context-20261004-134109"
      },
      {
        "actual_prompt_tokens": 16384,
        "actual_output_tokens": 1281,
        "ar_prefill_tok_s": 243.47491035981665,
        "dflash_prefill_tok_s": 244.16073149094802,
        "ar_decode_tok_s": 17.88291573444417,
        "dflash_decode_tok_s": 38.229633377876674,
        "decode_speedup": 2.137774060202209,
        "ar_ttft_seconds": 67.3435122090159,
        "dflash_ttft_seconds": 67.1456935830065,
        "ar_peak_memory_gb": 32.738457642,
        "dflash_peak_memory_gb": 35.08277502,
        "acceptance_rate": 0.9598470363288719,
        "completion_tokens_per_round": 4.624548736462094,
        "end_to_end_speedup": 1.380041134415783,
        "target": 16384,
        "run_id": "qwen38-q8-dflash2-long-context-20261004-134109"
      },
      {
        "actual_prompt_tokens": 32768,
        "actual_output_tokens": 1276,
        "ar_prefill_tok_s": 226.2834622159786,
        "dflash_prefill_tok_s": 217.82269874397946,
        "ar_decode_tok_s": 17.178623028227936,
        "dflash_decode_tok_s": 33.78158110836524,
        "decode_speedup": 1.9664894591874622,
        "ar_ttft_seconds": 144.87377866599127,
        "dflash_ttft_seconds": 150.494767458993,
        "ar_peak_memory_gb": 34.244802602,
        "dflash_peak_memory_gb": 37.987682514,
        "acceptance_rate": 0.9576923076923077,
        "completion_tokens_per_round": 4.557142857142857,
        "end_to_end_speedup": 1.1635324864958585,
        "target": 32768,
        "run_id": "qwen38-q8-dflash2-long-context-20261004-134109"
      },
      {
        "actual_prompt_tokens": 65536,
        "actual_output_tokens": 1276,
        "ar_prefill_tok_s": 181.80444670882125,
        "dflash_prefill_tok_s": 186.85409486305517,
        "ar_decode_tok_s": 15.6683684142697,
        "dflash_decode_tok_s": 26.70317523668738,
        "decode_speedup": 1.7042728719837807,
        "ar_ttft_seconds": 360.57831970899133,
        "dflash_ttft_seconds": 350.84152899999754,
        "ar_peak_memory_gb": 37.26285009,
        "dflash_peak_memory_gb": 43.857642246,
        "acceptance_rate": 0.9558541266794626,
        "completion_tokens_per_round": 4.557142857142857,
        "end_to_end_speedup": 1.108498115115498,
        "target": 65536,
        "run_id": "qwen38-q8-dflash2-long-context-20261004-134109"
      }
    ],
    "diagnostics": [
      {
        "case": "count-thinking1",
        "model": "q2",
        "thinking": true,
        "actual_prompt_tokens": 72,
        "actual_output_tokens": 199,
        "finish_reason": "stop",
        "wall_seconds": 12.43328716699034,
        "score": {
          "answer": "```python#Afewexamplesofintegerlists,separatedbycommas,withashortprose#explanationandanoteinthesamewayforclarityandcorrectness.#Examplesinclude:[\"Apple\",\"Giant\",\"Cubic\",\"Dough\"]or[\"Python\",\"S\",\"A\",\"L\",\"R\"]#Thelistcouldalsobearangeofcolorsorasequenceofnumbers.```No,let'sdothelistinthemiddle;theuserisaskingfortheexactlistofvaluesfrom1to10,comma-separated—thatisexactlywhattheyhaveinmind(andashortprosesentence).Theuser'spromptsaystooutputthenumbersfrom1to10comma-separatedandoutputonlythatlist—meaningnocommentarybeyondwhat'sneededandnoexplanationtextbeyondthattoomuch.Tointerpretthelist:10numberseach,comma-separated,orsomethingsimilar.```",
          "expected": "1,2,3,4,5,6,7,8,9,10",
          "pass": false,
          "thinking_closed": false
        },
        "resources": {
          "sample_count": 4,
          "server_rss_peak_gib": 10.597076416015625,
          "swap_start_gib": 9.071591796875,
          "swap_peak_gib": 9.071591796875,
          "memory_free_min_percent": 79.0,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "display_model": "Q2 · 思考开",
        "source_run": "q2-short-diagnosis-20261002-1302-q2",
        "status": "fail"
      },
      {
        "case": "format-thinking1",
        "model": "q2",
        "thinking": true,
        "actual_prompt_tokens": 90,
        "actual_output_tokens": 2,
        "finish_reason": "stop",
        "wall_seconds": 0.6202309170039371,
        "score": {
          "answer": "",
          "expected": "ROW 001 | RETAIN\nROW 002 | RETAIN\nROW 003 | RETAIN",
          "pass": false,
          "thinking_closed": true
        },
        "resources": {
          "sample_count": 2,
          "server_rss_peak_gib": 10.597152709960938,
          "swap_start_gib": 9.071591796875,
          "swap_peak_gib": 9.071591796875,
          "memory_free_min_percent": 79.0,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "display_model": "Q2 · 思考开",
        "source_run": "q2-short-diagnosis-20261002-1302-q2",
        "status": "fail"
      },
      {
        "case": "count-thinking0",
        "model": "q2",
        "thinking": false,
        "actual_prompt_tokens": 32,
        "actual_output_tokens": 21,
        "finish_reason": "stop",
        "wall_seconds": 1.866685624991078,
        "score": {
          "answer": "1,2,3,4,5,6,7,8,9,10",
          "expected": "1,2,3,4,5,6,7,8,9,10",
          "pass": true,
          "thinking_closed": false
        },
        "resources": {
          "sample_count": 2,
          "server_rss_peak_gib": 10.594314575195312,
          "swap_start_gib": 9.055966796875,
          "swap_peak_gib": 9.055966796875,
          "memory_free_min_percent": 79.0,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "display_model": "Q2 · 思考关",
        "source_run": "q2-short-diagnosis-followup-20261002-1310-q2",
        "status": "pass"
      },
      {
        "case": "format-thinking0",
        "model": "q2",
        "thinking": false,
        "actual_prompt_tokens": 50,
        "actual_output_tokens": 27,
        "finish_reason": "stop",
        "wall_seconds": 1.7847786659840494,
        "score": {
          "answer": "ROW 001 | RETAIN\nROW 002 | RETAIN\nROW 003 | RETAIN",
          "expected": "ROW 001 | RETAIN\nROW 002 | RETAIN\nROW 003 | RETAIN",
          "pass": true,
          "thinking_closed": false
        },
        "resources": {
          "sample_count": 2,
          "server_rss_peak_gib": 10.594512939453125,
          "swap_start_gib": 9.055966796875,
          "swap_peak_gib": 9.055966796875,
          "memory_free_min_percent": 79.0,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "display_model": "Q2 · 思考关",
        "source_run": "q2-short-diagnosis-followup-20261002-1310-q2",
        "status": "pass"
      },
      {
        "case": "arithmetic-thinking0",
        "model": "q2",
        "thinking": false,
        "actual_prompt_tokens": 31,
        "actual_output_tokens": 244,
        "finish_reason": "stop",
        "wall_seconds": 15.866970584000228,
        "score": {
          "answer": "To determine the result, I need to evaluate the expression step by step, adhering to standard order of operations (performing the multiplication before the addition).\n\n1.  **Multiply**: Calculate `17 * 23`.\n    *   $17 \\times 23 = 391$\n2.  **Add**: Take the result from the multiplication and add 9.\n    *   $391 + 9 = 399$\n\nThe question specifically asks for the integer result of the calculation.\n\nTo find the final answer for the calculation `17 * 23 + 9`, we follow the logic of arithmetic operations where multiplication is evaluated first, and then addition:\n\n1.  Calculate `17 * 23`:\n    $$ 17 \\times 23 = 391 $$\n2.  Add 9 to the result:\n    $$ 391 + 9 = 399 $$\n\nSince `399` is the integer value of the final expression:\n\n```json\n{'instrument': 'calculator', 'result': 399}\n```",
          "expected": "400",
          "pass": false,
          "thinking_closed": false
        },
        "resources": {
          "sample_count": 5,
          "server_rss_peak_gib": 10.594680786132812,
          "swap_start_gib": 9.055966796875,
          "swap_peak_gib": 9.055966796875,
          "memory_free_min_percent": 75.0,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "display_model": "Q2 · 思考关",
        "source_run": "q2-short-diagnosis-followup-20261002-1310-q2",
        "status": "fail"
      },
      {
        "case": "count-thinking1",
        "model": "bonsai",
        "thinking": true,
        "actual_prompt_tokens": 72,
        "actual_output_tokens": 81,
        "finish_reason": "stop",
        "wall_seconds": 8.97155504100374,
        "score": {
          "answer": "1,2,3,4,5,6,7,8,9,10",
          "expected": "1,2,3,4,5,6,7,8,9,10",
          "pass": true,
          "thinking_closed": true
        },
        "resources": {
          "sample_count": 3,
          "server_rss_peak_gib": 8.337371826171875,
          "swap_start_gib": 9.055966796875,
          "swap_peak_gib": 9.055966796875,
          "memory_free_min_percent": 80.0,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "display_model": "Bonsai · 思考开",
        "source_run": "q2-short-diagnosis-followup-20261002-1310-bonsai",
        "status": "pass"
      },
      {
        "case": "format-thinking1",
        "model": "bonsai",
        "thinking": true,
        "actual_prompt_tokens": 90,
        "actual_output_tokens": 89,
        "finish_reason": "stop",
        "wall_seconds": 9.629869707976468,
        "score": {
          "answer": "ROW 001 | RETAIN\nROW 002 | RETAIN\nROW 003 | RETAIN",
          "expected": "ROW 001 | RETAIN\nROW 002 | RETAIN\nROW 003 | RETAIN",
          "pass": true,
          "thinking_closed": true
        },
        "resources": {
          "sample_count": 3,
          "server_rss_peak_gib": 8.337478637695312,
          "swap_start_gib": 9.055966796875,
          "swap_peak_gib": 9.055966796875,
          "memory_free_min_percent": 80.0,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "display_model": "Bonsai · 思考开",
        "source_run": "q2-short-diagnosis-followup-20261002-1310-bonsai",
        "status": "pass"
      },
      {
        "case": "arithmetic-thinking1",
        "model": "bonsai",
        "thinking": true,
        "actual_prompt_tokens": 71,
        "actual_output_tokens": 73,
        "finish_reason": "stop",
        "wall_seconds": 7.9551940000092145,
        "score": {
          "answer": "400",
          "expected": "400",
          "pass": true,
          "thinking_closed": true
        },
        "resources": {
          "sample_count": 3,
          "server_rss_peak_gib": 8.337570190429688,
          "swap_start_gib": 9.055966796875,
          "swap_peak_gib": 9.055966796875,
          "memory_free_min_percent": 80.0,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "display_model": "Bonsai · 思考开",
        "source_run": "q2-short-diagnosis-followup-20261002-1310-bonsai",
        "status": "pass"
      },
      {
        "case": "count-thinking1",
        "model": "q8",
        "thinking": true,
        "actual_prompt_tokens": 72,
        "actual_output_tokens": 93,
        "finish_reason": "stop",
        "wall_seconds": 9.582279749971349,
        "score": {
          "answer": "1,2,3,4,5,6,7,8,9,10",
          "expected": "1,2,3,4,5,6,7,8,9,10",
          "pass": true,
          "thinking_closed": true
        },
        "resources": {
          "sample_count": 3,
          "server_rss_peak_gib": 26.260955810546875,
          "swap_start_gib": 9.055966796875,
          "swap_peak_gib": 9.055966796875,
          "memory_free_min_percent": 65.0,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "display_model": "Q8 · 思考开",
        "source_run": "q2-short-diagnosis-followup-20261002-1310-q8",
        "status": "pass"
      },
      {
        "case": "format-thinking1",
        "model": "q8",
        "thinking": true,
        "actual_prompt_tokens": 90,
        "actual_output_tokens": 78,
        "finish_reason": "stop",
        "wall_seconds": 7.1013800840009935,
        "score": {
          "answer": "ROW 001 | RETAIN\nROW 002 | RETAIN\nROW 003 | RETAIN",
          "expected": "ROW 001 | RETAIN\nROW 002 | RETAIN\nROW 003 | RETAIN",
          "pass": true,
          "thinking_closed": true
        },
        "resources": {
          "sample_count": 3,
          "server_rss_peak_gib": 26.261062622070312,
          "swap_start_gib": 9.055966796875,
          "swap_peak_gib": 9.055966796875,
          "memory_free_min_percent": 61.0,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "display_model": "Q8 · 思考开",
        "source_run": "q2-short-diagnosis-followup-20261002-1310-q8",
        "status": "pass"
      },
      {
        "case": "arithmetic-thinking1",
        "model": "q8",
        "thinking": true,
        "actual_prompt_tokens": 71,
        "actual_output_tokens": 39,
        "finish_reason": "stop",
        "wall_seconds": 3.737643458007369,
        "score": {
          "answer": "400",
          "expected": "400",
          "pass": true,
          "thinking_closed": true
        },
        "resources": {
          "sample_count": 2,
          "server_rss_peak_gib": 26.261154174804688,
          "swap_start_gib": 9.055966796875,
          "swap_peak_gib": 9.055966796875,
          "memory_free_min_percent": 61.0,
          "pressure_peak": 1,
          "safety_reason": null
        },
        "display_model": "Q8 · 思考开",
        "source_run": "q2-short-diagnosis-followup-20261002-1310-q8",
        "status": "pass"
      },
      {
        "display_model": "Q2 · 思考开",
        "case": "arithmetic-thinking1",
        "status": "interrupted",
        "source_run": "q2-short-diagnosis-20261002-1302-q2"
      }
    ],
    "mtp": {
      "Q4 OptiQ": {
        "passed": true,
        "model": "q4",
        "run_id": "q4-mtp-single-trim-pair-20261002-1737",
        "actual_drafts_accepted": 440,
        "drafts_attempted": 938,
        "prompt_sha256": "bbf20982d1a945117620120f243fce5ed554b9d018b37ba97a4513a72c0c9166",
        "cases": [
          {
            "event": "case_end",
            "case": "8192-mtp0",
            "model": "Q4 OptiQ",
            "target": 8192,
            "mtp_depth": 0,
            "actual_prompt_tokens": 8192,
            "actual_output_tokens": 1290,
            "cached_tokens": 0,
            "prefill_seconds": 53.01041137499851,
            "prefill_tok_s": 154.53568058639178,
            "decode_seconds": 86.68821866699727,
            "decode_tok_s": 14.880914844442533,
            "ttft_seconds": 53.099618749984074,
            "wall_seconds": 139.69863004199578,
            "mlx_peak_memory_gb": 21.345388632,
            "finish_reason": "stop",
            "terminal_event": true,
            "output_integrity": true,
            "actual_rows": 128,
            "thinking_end_present": true,
            "resources": {
              "sample_count": 29,
              "server_rss_peak_gib": 18.702499389648438,
              "swap_start_gib": 8.544189453125,
              "swap_peak_gib": 8.544189453125,
              "memory_free_min_percent": 52.0,
              "pressure_peak": 1,
              "safety_reason": null
            },
            "rolling_decode": [
              {
                "tokens": 129,
                "tokens_per_second": 8.580381734920323
              },
              {
                "tokens": 257,
                "tokens_per_second": 17.50385012059879
              },
              {
                "tokens": 385,
                "tokens_per_second": 17.511864874355936
              },
              {
                "tokens": 513,
                "tokens_per_second": 21.112858640309856
              },
              {
                "tokens": 641,
                "tokens_per_second": 24.02949526680047
              },
              {
                "tokens": 769,
                "tokens_per_second": 17.97178296777975
              },
              {
                "tokens": 897,
                "tokens_per_second": 18.929630920021964
              },
              {
                "tokens": 1025,
                "tokens_per_second": 19.279168337402783
              },
              {
                "tokens": 1153,
                "tokens_per_second": 23.871574290267912
              },
              {
                "tokens": 1281,
                "tokens_per_second": 7.027389235822699
              }
            ],
            "drafts_attempted": 0,
            "accepted_emitted": 0,
            "time": "2026-10-02T09:39:29.184513+00:00"
          },
          {
            "event": "case_end",
            "case": "8192-mtp1",
            "model": "Q4 OptiQ",
            "target": 8192,
            "mtp_depth": 1,
            "actual_prompt_tokens": 8192,
            "actual_output_tokens": 1379,
            "cached_tokens": 0,
            "prefill_seconds": 40.13567708301707,
            "prefill_tok_s": 204.1076816283821,
            "decode_seconds": 70.82375529198907,
            "decode_tok_s": 19.470868133364565,
            "ttft_seconds": 40.28633366600843,
            "wall_seconds": 110.95943237500614,
            "mlx_peak_memory_gb": 21.585914206,
            "finish_reason": "stop",
            "terminal_event": true,
            "output_integrity": true,
            "actual_rows": 128,
            "thinking_end_present": true,
            "resources": {
              "sample_count": 24,
              "server_rss_peak_gib": 18.706924438476562,
              "swap_start_gib": 8.544189453125,
              "swap_peak_gib": 8.544189453125,
              "memory_free_min_percent": 51.0,
              "pressure_peak": 1,
              "safety_reason": null
            },
            "rolling_decode": [
              {
                "tokens": 129,
                "tokens_per_second": 21.396227243833916
              },
              {
                "tokens": 257,
                "tokens_per_second": 18.13294198289247
              },
              {
                "tokens": 385,
                "tokens_per_second": 19.36840904291533
              },
              {
                "tokens": 513,
                "tokens_per_second": 21.502344300343342
              },
              {
                "tokens": 641,
                "tokens_per_second": 21.317380528511872
              },
              {
                "tokens": 769,
                "tokens_per_second": 20.19961214745962
              },
              {
                "tokens": 897,
                "tokens_per_second": 16.77564876894339
              },
              {
                "tokens": 1025,
                "tokens_per_second": 16.403317773186064
              },
              {
                "tokens": 1153,
                "tokens_per_second": 20.1083648421524
              },
              {
                "tokens": 1281,
                "tokens_per_second": 20.74298957849674
              }
            ],
            "drafts_attempted": 938,
            "accepted_emitted": 440,
            "time": "2026-10-02T09:41:20.297153+00:00"
          }
        ],
        "decode_change_percent": 30.84456390553305,
        "snapshot_sha256": "d179dcfa157777b8771b4aaa3ab4820036e1b0fc67131989c17c6b9e8d481a01",
        "sampling_wrapper_sha256": "1d379ddb15dce8a7fe65937d3fc6428ff88b6bf6494385366d504c81c51d4a66",
        "scope": "8K direct engine pair; HTTP tools/cache still require current-runtime sanity"
      },
      "Q8 MLX": {
        "passed": true,
        "model": "q8",
        "run_id": "q8-mtp-single-trim-pair-20261002-1745",
        "actual_drafts_accepted": 467,
        "drafts_attempted": 938,
        "prompt_sha256": "bbf20982d1a945117620120f243fce5ed554b9d018b37ba97a4513a72c0c9166",
        "cases": [
          {
            "event": "case_end",
            "case": "8192-mtp0",
            "model": "Q8 MLX / OptiQ engine",
            "target": 8192,
            "mtp_depth": 0,
            "actual_prompt_tokens": 8192,
            "actual_output_tokens": 1388,
            "cached_tokens": 0,
            "prefill_seconds": 33.10968175000744,
            "prefill_tok_s": 247.42007675740223,
            "decode_seconds": 75.69576212498941,
            "decode_tok_s": 18.336561533103055,
            "ttft_seconds": 33.1857908340171,
            "wall_seconds": 108.80544387499685,
            "mlx_peak_memory_gb": 30.450943048,
            "finish_reason": "stop",
            "terminal_event": true,
            "output_integrity": true,
            "actual_rows": 128,
            "thinking_end_present": true,
            "resources": {
              "sample_count": 23,
              "server_rss_peak_gib": 27.227569580078125,
              "swap_start_gib": 8.544189453125,
              "swap_peak_gib": 8.544189453125,
              "memory_free_min_percent": 54.0,
              "pressure_peak": 1,
              "safety_reason": null
            },
            "rolling_decode": [
              {
                "tokens": 129,
                "tokens_per_second": 18.473655470699967
              },
              {
                "tokens": 257,
                "tokens_per_second": 18.289073706401492
              },
              {
                "tokens": 385,
                "tokens_per_second": 18.384471176452355
              },
              {
                "tokens": 513,
                "tokens_per_second": 18.333622881361784
              },
              {
                "tokens": 641,
                "tokens_per_second": 18.351798235525898
              },
              {
                "tokens": 769,
                "tokens_per_second": 18.32391791117717
              },
              {
                "tokens": 897,
                "tokens_per_second": 18.282696334964147
              },
              {
                "tokens": 1025,
                "tokens_per_second": 18.348556671581818
              },
              {
                "tokens": 1153,
                "tokens_per_second": 18.257088365659275
              },
              {
                "tokens": 1281,
                "tokens_per_second": 18.293945364173922
              }
            ],
            "drafts_attempted": 0,
            "accepted_emitted": 0,
            "time": "2026-10-02T09:47:11.915821+00:00"
          },
          {
            "event": "case_end",
            "case": "8192-mtp1",
            "model": "Q8 MLX / OptiQ engine",
            "target": 8192,
            "mtp_depth": 1,
            "actual_prompt_tokens": 8192,
            "actual_output_tokens": 1405,
            "cached_tokens": 0,
            "prefill_seconds": 34.3066737500194,
            "prefill_tok_s": 238.78735839248677,
            "decode_seconds": 87.66638837498613,
            "decode_tok_s": 16.026666845110835,
            "ttft_seconds": 34.41738304201863,
            "wall_seconds": 121.97306212500553,
            "mlx_peak_memory_gb": 30.739884382,
            "finish_reason": "stop",
            "terminal_event": true,
            "output_integrity": true,
            "actual_rows": 128,
            "thinking_end_present": true,
            "resources": {
              "sample_count": 26,
              "server_rss_peak_gib": 27.230819702148438,
              "swap_start_gib": 8.544189453125,
              "swap_peak_gib": 8.544189453125,
              "memory_free_min_percent": 52.0,
              "pressure_peak": 1,
              "safety_reason": null
            },
            "rolling_decode": [
              {
                "tokens": 129,
                "tokens_per_second": 19.978956670695137
              },
              {
                "tokens": 257,
                "tokens_per_second": 20.05644426503996
              },
              {
                "tokens": 385,
                "tokens_per_second": 20.329526268902388
              },
              {
                "tokens": 513,
                "tokens_per_second": 21.010583916364595
              },
              {
                "tokens": 641,
                "tokens_per_second": 18.687969606481513
              },
              {
                "tokens": 769,
                "tokens_per_second": 18.676147712649446
              },
              {
                "tokens": 897,
                "tokens_per_second": 7.605889110353104
              },
              {
                "tokens": 1025,
                "tokens_per_second": 15.12281259738995
              },
              {
                "tokens": 1153,
                "tokens_per_second": 15.440172554936131
              },
              {
                "tokens": 1281,
                "tokens_per_second": 15.301882379015279
              }
            ],
            "drafts_attempted": 938,
            "accepted_emitted": 467,
            "time": "2026-10-02T09:49:14.025811+00:00"
          }
        ],
        "decode_change_percent": -12.597207408936285,
        "snapshot_sha256": "665a6093d0380a660e4f2732bcf04413ac30008abd56af095dadeaa4ec91466f",
        "sampling_wrapper_sha256": "5adeda565dd6865a9cfeaaf2134974f3225668d7debcf2501abb04ca9921bccf",
        "scope": "8K direct engine pair; HTTP tools/cache still require current-runtime sanity"
      }
    }
  },
  "q8_speed": [
    {
      "finish_reason": "stop",
      "independently_valid_output": "True",
      "actual_prompt_tokens": "8192",
      "prefill_tok_s": "244.95706106731242",
      "decode_tok_s": "18.510973902993484",
      "ttft_seconds": "33.50234316699789",
      "mlx_peak_memory_gb": "30.450943048"
    },
    {
      "finish_reason": "stop",
      "independently_valid_output": "True",
      "actual_prompt_tokens": "32768",
      "prefill_tok_s": "222.9763097912591",
      "decode_tok_s": "17.153181778271495",
      "ttft_seconds": "147.08145462500397",
      "mlx_peak_memory_gb": "32.384369712"
    },
    {
      "finish_reason": "stop",
      "independently_valid_output": "True",
      "actual_prompt_tokens": "65536",
      "prefill_tok_s": "163.23757736588973",
      "decode_tok_s": "14.452496952428277",
      "ttft_seconds": "402.14226870800485",
      "mlx_peak_memory_gb": "34.664956964"
    },
    {
      "finish_reason": "stop",
      "independently_valid_output": "True",
      "actual_prompt_tokens": "16384",
      "prefill_tok_s": "235.48517824136349",
      "decode_tok_s": "17.66759930969605",
      "ttft_seconds": "69.70493045801413",
      "mlx_peak_memory_gb": "31.037932592"
    }
  ],
  "q8_base": [
    {
      "profile": "native",
      "status": "success",
      "point": "1k",
      "target_prompt_tokens": "1024",
      "cached_prompt_tokens": "0",
      "prefill_tok_s": "306.8",
      "decode_tok_s": "19.8",
      "ttft_seconds": "3.34",
      "wall_seconds": "106.5"
    },
    {
      "profile": "native",
      "status": "success",
      "point": "1k",
      "target_prompt_tokens": "1024",
      "cached_prompt_tokens": "0",
      "prefill_tok_s": "306.8",
      "decode_tok_s": "19.8",
      "ttft_seconds": "3.34",
      "wall_seconds": "106.5"
    },
    {
      "profile": "native",
      "status": "success",
      "point": "32k",
      "target_prompt_tokens": "32768",
      "cached_prompt_tokens": "0",
      "prefill_tok_s": "281.3",
      "decode_tok_s": "18.2",
      "ttft_seconds": "116.5",
      "wall_seconds": "229.0"
    },
    {
      "profile": "native",
      "status": "success",
      "point": "128k",
      "target_prompt_tokens": "131072",
      "cached_prompt_tokens": "0",
      "prefill_tok_s": "214.5",
      "decode_tok_s": "15.6",
      "ttft_seconds": "597.1",
      "wall_seconds": "728.3"
    },
    {
      "profile": "native",
      "status": "success",
      "point": "256k",
      "target_prompt_tokens": "253952",
      "cached_prompt_tokens": "0",
      "prefill_tok_s": "112.5",
      "decode_tok_s": "10.3",
      "ttft_seconds": "2258.1",
      "wall_seconds": "2457.2"
    },
    {
      "profile": "yarn2",
      "status": "success",
      "point": "512k",
      "target_prompt_tokens": "507904",
      "cached_prompt_tokens": "0",
      "prefill_tok_s": "78.2",
      "decode_tok_s": "7.8",
      "ttft_seconds": "6494.0",
      "wall_seconds": "6756.0"
    },
    {
      "profile": "yarn4",
      "status": "failed",
      "point": "1m",
      "target_prompt_tokens": "983040",
      "cached_prompt_tokens": "0",
      "prefill_tok_s": "0",
      "decode_tok_s": "0",
      "ttft_seconds": "0",
      "wall_seconds": "0"
    },
    {
      "profile": "yarn4",
      "status": "failed",
      "point": "1m",
      "target_prompt_tokens": "983040",
      "cached_prompt_tokens": "0",
      "prefill_tok_s": "0",
      "decode_tok_s": "0",
      "ttft_seconds": "0",
      "wall_seconds": "0"
    }
  ],
  "q8_mtp": [
    {
      "mtp_depth": "0",
      "decode_tok_s": "18.336561533103055",
      "wall_seconds": "108.80544387499685",
      "mlx_peak_memory_gb": "30.88",
      "accepted_emitted": "0",
      "drafts_attempted": "0"
    },
    {
      "mtp_depth": "1",
      "decode_tok_s": "16.026666845110835",
      "wall_seconds": "121.97306212500553",
      "mlx_peak_memory_gb": "31.05",
      "accepted_emitted": "467",
      "drafts_attempted": "938"
    }
  ],
  "q8_dflash": [
    {
      "target": "8192",
      "actual_prompt_tokens": "8192",
      "actual_output_tokens": "1276",
      "ar_prefill_tok_s": "249.14356455664057",
      "dflash_prefill_tok_s": "252.13809857375858",
      "ar_decode_tok_s": "18.63184847284635",
      "dflash_decode_tok_s": "41.35612558849066",
      "decode_speedup": "2.2196469474707343",
      "end_to_end_speedup": "1.5987900271454667",
      "acceptance_rate": "0.95489443378119",
      "completion_tokens_per_round": "4.540925266903915",
      "ar_peak_memory_gb": "32.074153044",
      "dflash_peak_memory_gb": "33.597583418",
      "run_id": "qwen38-q8-dflash2-long-context-20261004-134109"
    },
    {
      "target": "16384",
      "actual_prompt_tokens": "16384",
      "actual_output_tokens": "1281",
      "ar_prefill_tok_s": "243.47491035981665",
      "dflash_prefill_tok_s": "244.16073149094802",
      "ar_decode_tok_s": "17.88291573444417",
      "dflash_decode_tok_s": "38.229633377876674",
      "decode_speedup": "2.137774060202209",
      "end_to_end_speedup": "1.380041134415783",
      "acceptance_rate": "0.9598470363288719",
      "completion_tokens_per_round": "4.624548736462094",
      "ar_peak_memory_gb": "32.738457642",
      "dflash_peak_memory_gb": "35.08277502",
      "run_id": "qwen38-q8-dflash2-long-context-20261004-134109"
    },
    {
      "target": "32768",
      "actual_prompt_tokens": "32768",
      "actual_output_tokens": "1276",
      "ar_prefill_tok_s": "226.2834622159786",
      "dflash_prefill_tok_s": "217.82269874397946",
      "ar_decode_tok_s": "17.178623028227936",
      "dflash_decode_tok_s": "33.78158110836524",
      "decode_speedup": "1.9664894591874622",
      "end_to_end_speedup": "1.1635324864958585",
      "acceptance_rate": "0.9576923076923077",
      "completion_tokens_per_round": "4.557142857142857",
      "ar_peak_memory_gb": "34.244802602",
      "dflash_peak_memory_gb": "37.987682514",
      "run_id": "qwen38-q8-dflash2-long-context-20261004-134109"
    },
    {
      "target": "65536",
      "actual_prompt_tokens": "65536",
      "actual_output_tokens": "1276",
      "ar_prefill_tok_s": "181.80444670882125",
      "dflash_prefill_tok_s": "186.85409486305517",
      "ar_decode_tok_s": "15.6683684142697",
      "dflash_decode_tok_s": "26.70317523668738",
      "decode_speedup": "1.7042728719837807",
      "end_to_end_speedup": "1.108498115115498",
      "acceptance_rate": "0.9558541266794626",
      "completion_tokens_per_round": "4.557142857142857",
      "ar_peak_memory_gb": "37.26285009",
      "dflash_peak_memory_gb": "43.857642246",
      "run_id": "qwen38-q8-dflash2-long-context-20261004-134109"
    }
  ],
  "yarn_quality": [
    {
      "run_id": "qwen38-yarn-short-8k-20260930",
      "case_id": "native-8192",
      "length": "8K",
      "profile": "native",
      "actual_prompt_tokens": "8185",
      "output_tokens": "3243",
      "overall_score": "100.0",
      "beginning_percent": "100.0",
      "middle_percent": "100.0",
      "end_percent": "100.0",
      "model_digest": "2bb22714289826d7b9e0ba376c3ce47d08bce39abe598745857c44d88c09bdbf",
      "backend": "llama.cpp Q8 MTP",
      "runtime": "version: 0.4.1-dev (build 1, commit 161755f29)",
      "prompt_sha256": "c034a82cbc280b26e476750511d1cee8613aa6638d328590e82252b886428172",
      "scoring_revision": "2",
      "source_path": "runs/qwen38-yarn-short-8k-20260930/results.jsonl",
      "terminal_line": "4",
      "score_line": "11",
      "derivation_version": "paired-quality-v1",
      "anchors_percent": "100.0",
      "bridge_percent": "100.0",
      "metrics_percent": "100.0",
      "chronology_percent": "100.0",
      "missing_percent": "100.0",
      "injection_percent": "100.0",
      "evidence_percent": "100.0",
      "ledger_percent": "100.0"
    },
    {
      "run_id": "qwen38-yarn-short-8k-20260930",
      "case_id": "yarn2-8192",
      "length": "8K",
      "profile": "yarn2",
      "actual_prompt_tokens": "8185",
      "output_tokens": "3536",
      "overall_score": "100.0",
      "beginning_percent": "100.0",
      "middle_percent": "100.0",
      "end_percent": "100.0",
      "model_digest": "2bb22714289826d7b9e0ba376c3ce47d08bce39abe598745857c44d88c09bdbf",
      "backend": "llama.cpp Q8 MTP",
      "runtime": "version: 0.4.1-dev (build 1, commit 161755f29)",
      "prompt_sha256": "c034a82cbc280b26e476750511d1cee8613aa6638d328590e82252b886428172",
      "scoring_revision": "2",
      "source_path": "runs/qwen38-yarn-short-8k-20260930/results.jsonl",
      "terminal_line": "9",
      "score_line": "12",
      "derivation_version": "paired-quality-v1",
      "anchors_percent": "100.0",
      "bridge_percent": "100.0",
      "metrics_percent": "100.0",
      "chronology_percent": "100.0",
      "missing_percent": "100.0",
      "injection_percent": "100.0",
      "evidence_percent": "100.0",
      "ledger_percent": "100.0"
    },
    {
      "run_id": "qwen38-yarn-compact-20260904",
      "case_id": "native-245760",
      "length": "约245K",
      "profile": "native",
      "actual_prompt_tokens": "245616",
      "output_tokens": "3668",
      "overall_score": "100.0",
      "beginning_percent": "100.0",
      "middle_percent": "100.0",
      "end_percent": "100.0",
      "model_digest": "2bb22714289826d7b9e0ba376c3ce47d08bce39abe598745857c44d88c09bdbf",
      "backend": "llama.cpp Q8 MTP",
      "runtime": "version: 0.3.0-dev (build 1, commit d222767c7)",
      "prompt_sha256": "77698e4616fd9d4d0417d70e1a3728daa58ff480f3b1596ad7aa992986ca5aa5",
      "scoring_revision": "1",
      "source_path": "runs/qwen38-yarn-compact-20260904/results.jsonl",
      "terminal_line": "8",
      "score_line": "8",
      "derivation_version": "paired-quality-v1",
      "anchors_percent": "100.0",
      "bridge_percent": "100.0",
      "metrics_percent": "100.0",
      "chronology_percent": "100.0",
      "missing_percent": "100.0",
      "injection_percent": "100.0",
      "evidence_percent": "100.0",
      "ledger_percent": "100.0"
    },
    {
      "run_id": "qwen38-yarn-compact-20260904",
      "case_id": "yarn2-245760",
      "length": "约245K",
      "profile": "yarn2",
      "actual_prompt_tokens": "245616",
      "output_tokens": "3663",
      "overall_score": "100.0",
      "beginning_percent": "100.0",
      "middle_percent": "100.0",
      "end_percent": "100.0",
      "model_digest": "2bb22714289826d7b9e0ba376c3ce47d08bce39abe598745857c44d88c09bdbf",
      "backend": "llama.cpp Q8 MTP",
      "runtime": "version: 0.3.0-dev (build 1, commit d222767c7)",
      "prompt_sha256": "77698e4616fd9d4d0417d70e1a3728daa58ff480f3b1596ad7aa992986ca5aa5",
      "scoring_revision": "1",
      "source_path": "runs/qwen38-yarn-compact-20260904/results.jsonl",
      "terminal_line": "13",
      "score_line": "13",
      "derivation_version": "paired-quality-v1",
      "anchors_percent": "100.0",
      "bridge_percent": "100.0",
      "metrics_percent": "100.0",
      "chronology_percent": "100.0",
      "missing_percent": "100.0",
      "injection_percent": "100.0",
      "evidence_percent": "100.0",
      "ledger_percent": "100.0"
    }
  ],
  "frontend_scores": [
    {
      "项目": "机械生命博物馆",
      "功能分": "100",
      "视觉分": "7.5",
      "墙钟秒": "6120",
      "输出tokens": "118500"
    },
    {
      "项目": "数字生命实验室",
      "功能分": "100",
      "视觉分": "8.5",
      "墙钟秒": "4560",
      "输出tokens": "84200"
    },
    {
      "项目": "海洋",
      "功能分": "100",
      "视觉分": "8.6",
      "墙钟秒": "5640",
      "输出tokens": "105400"
    },
    {
      "项目": "水滴之城",
      "功能分": "100",
      "视觉分": "8.6",
      "墙钟秒": "5280",
      "输出tokens": "92300"
    },
    {
      "项目": "一镜世界列车",
      "功能分": "100",
      "视觉分": "8.7",
      "墙钟秒": "4920",
      "输出tokens": "89100"
    },
    {
      "项目": "AURA耳机",
      "功能分": "100",
      "视觉分": "8.8",
      "墙钟秒": "3900",
      "输出tokens": "71200"
    },
    {
      "项目": "梦境星球",
      "功能分": "100",
      "视觉分": "9.0",
      "墙钟秒": "6300",
      "输出tokens": "112800"
    }
  ],
  "multimodal": [
    {
      "case_id": "ocr",
      "title": "OCR",
      "passed": "True",
      "score": "1.0",
      "wall_seconds": "12.4"
    },
    {
      "case_id": "spatial",
      "title": "空间关系",
      "passed": "True",
      "score": "1.0",
      "wall_seconds": "15.2"
    },
    {
      "case_id": "chart",
      "title": "图表读取",
      "passed": "True",
      "score": "1.0",
      "wall_seconds": "18.7"
    },
    {
      "case_id": "dual_image",
      "title": "双图比较",
      "passed": "True",
      "score": "1.0",
      "wall_seconds": "21.3"
    }
  ],
  "hard_multimodal": [
    {
      "case_id": "invoice",
      "title": "发票推理",
      "passed": "False",
      "score": "0.75",
      "wall_seconds": "28.5"
    },
    {
      "case_id": "inventory",
      "title": "库存变化",
      "passed": "True",
      "score": "1.0",
      "wall_seconds": "32.1"
    },
    {
      "case_id": "tracking",
      "title": "遮挡追踪",
      "passed": "True",
      "score": "1.0",
      "wall_seconds": "38.2"
    },
    {
      "case_id": "alert",
      "title": "告警绑定",
      "passed": "False",
      "score": "0.75",
      "wall_seconds": "45.1"
    }
  ],
  "native_video": [
    {
      "case_id": "tracking",
      "title": "遮挡追踪",
      "transport": "video_url",
      "status": "success",
      "passed": "True",
      "score": "1.0",
      "wall_seconds": "38.2",
      "prompt_tokens": "3420"
    },
    {
      "case_id": "alert",
      "title": "告警绑定",
      "transport": "video_url",
      "status": "success",
      "passed": "False",
      "score": "0.75",
      "wall_seconds": "45.1",
      "prompt_tokens": "4120"
    },
    {
      "case_id": "event_order",
      "title": "事件排序",
      "transport": "video_url",
      "status": "success",
      "passed": "True",
      "score": "1.0",
      "wall_seconds": "25.1",
      "prompt_tokens": "4650"
    }
  ],
  "dflash_cross": [
    {
      "model": "Q2",
      "actual_prompt_tokens": "8192",
      "actual_output_tokens": "1024",
      "ar_decode_tok_s": "33.341462665687494",
      "dflash_decode_tok_s": "24.186091948443142",
      "decode_speedup": "0.7254058464967595",
      "end_to_end_speedup": "0.8529064574573277",
      "acceptance_rate": "0.44061650045330913",
      "completion_tokens_per_round": "1.903345724907063",
      "ar_peak_memory_gb": "13.695254626",
      "dflash_peak_memory_gb": "15.161601548",
      "run_id": "qwen38-q2-dflash2-bounded-20261004-2228"
    },
    {
      "model": "Q4 OptiQ",
      "actual_prompt_tokens": "8192",
      "actual_output_tokens": "1024",
      "ar_decode_tok_s": "26.2262282387514",
      "dflash_decode_tok_s": "12.892414688375972",
      "decode_speedup": "0.49158478188359445",
      "end_to_end_speedup": "0.6368485577081806",
      "acceptance_rate": "0.79490022172949",
      "completion_tokens_per_round": "3.3355048859934855",
      "ar_peak_memory_gb": "22.995337302",
      "dflash_peak_memory_gb": "24.462111398",
      "run_id": "qwen38-q4-optiq-dflash2-bounded-20261004-2228"
    },
    {
      "model": "Bonsai",
      "actual_prompt_tokens": "8192",
      "actual_output_tokens": "1024",
      "ar_decode_tok_s": "33.64360229219802",
      "dflash_decode_tok_s": "41.94554433016933",
      "decode_speedup": "1.2467613891600584",
      "end_to_end_speedup": "1.1138252787157215",
      "acceptance_rate": "0.8215488215488216",
      "completion_tokens_per_round": "3.506849315068493",
      "ar_peak_memory_gb": "12.8489013",
      "dflash_peak_memory_gb": "14.418558808",
      "run_id": "qwen38-bonsai-dflash2-bounded-20261004-2235"
    },
    {
      "model": "Q8 MLX",
      "actual_prompt_tokens": "8192",
      "actual_output_tokens": "1276",
      "ar_decode_tok_s": "18.63184847284635",
      "dflash_decode_tok_s": "41.35612558849066",
      "decode_speedup": "2.2196469474707343",
      "end_to_end_speedup": "",
      "acceptance_rate": "0.95489443378119",
      "completion_tokens_per_round": "4.540925266903915",
      "ar_peak_memory_gb": "32.074153044",
      "dflash_peak_memory_gb": "33.597583418",
      "run_id": "qwen38-q8-dflash2-long-context-20261004-134109"
    }
  ]
};
