# B1：新晶片上的批次推論與強化學習端到端實測

「對應的模型量」一欄指 `rl_compute`／`perf_batch` 的名稱。**比值兩邊的基準一律寫明。**

| # | 原文出處（日期） | 數字 | 口徑 | 標記 | 對應模型量 |
|---|---|---|---|---|---|
| E1 | NVIDIA 技術部落格〈NVIDIA Extreme Co-Design Delivers New MLPerf Inference Records〉Table 2（MLPerf v6.0 Closed，擷取 2026-04-01；WebFetch 快取 2026-12-12） | GB300 NVL72 DeepSeek-R1：**Offline 9,821**、Server 8,064 tok/s/GPU（v5.1：5,842、2,907）；Llama 3.1 405B：Offline 271、Server 259 | 每顆＝系統總吞吐 ÷ 晶片數（NVIDIA 自己除）；精度頁面未寫；DeepSeek-R1 資料集平均輸入 800、輸出 3,880（上限 20K），Server 限 p99 TTFT 2 秒、TPOT 80 毫秒（MLCommons 2025-09-09 頁） | Interested-party（NVIDIA） | `perf_batch.decode_tps_gpu`（GB300）在離線、無速度下限時的上限；Offline 只比 Server 高 22%：低互動度時曲線已經飽和 |
| E2 | NVIDIA 部落格〈Vera Rubin NVL72 … MLPerf Inference v6.1 Debut〉（2026-09-16） | Vera Rubin NVL72 對 GB300 NVL72：DeepSeek-R1「up to 2.5x」、Qwen3-VL「up to 3.7x」 | 情境、顆數、精度頁面未寫；只有倍數 | Interested-party（NVIDIA） | VR200 對 GB300 的 rollout 速度比；模型 VR200÷GB300 的 HBM 頻寬比 2.75、峰值比 2.33 |
| E3 | NVIDIA NeMo RL 文件〈Performance summary〉（v0.6 基準，頁面 2026；WebFetch） | 同一工作負載、**同顆數**：Qwen3-235B on-policy 128 顆：H100 58.9、GB200 67.4 tok/s/GPU（1.14 倍）；DeepSeek-V3 on-policy 256 顆：H100 12.1、GB200 16.4（1.36 倍）。不同顆數：Qwen3-30B-A3B on-policy H100 32 顆 1,102、GB200 16 顆 1,910（1.73 倍） | 強化學習端到端（生成＋訓練，共用 GPU），tok/s/GPU＝每步（提示＋回應）token ÷ 每步秒 ÷ 顆數（以 Qwen3-235B 列驗算：512 × 5,698 ÷ 395 ÷ 128＝57.7，表列 58.9）；**兩邊都是 BF16** | Interested-party（NVIDIA） | 新晶片對 Hopper 的強化學習整體加速：**1.1–1.7 倍**（BF16 峰值比 2.53、HBM 頻寬比 2.39）。模型 H100→GB200 rollout 有效時間比 10.4 倍、trainer 2.5 倍（但模型 GB200 用 FP4、H100 用 FP8，且是前緣大模型，H100 放不下而批次只有 5.8） |
| E4 | vLLM 部落格〈Announcing vime〉（2026-06-09；WebFetch 快取 2026-12-12） | Qwen3-30B-A3B、8 顆共用、GRPO、dapo-math-17k：**GB200 每步約 147 秒、H200 約 252 秒（1.71 倍）** | 強化學習端到端，同顆數；精度未寫 | Interested-party（vLLM 專案） | 同 E3；GB200÷H200 頻寬比 1.67、BF16 峰值比 2.53：實測加速貼近頻寬比，不是峰值比 |
| E5 | SemiAnalysis〈TPU InferenceX Full Steam〉免費段（2026-09-07；WebFetch 快取 2026-12-11） | Qwen3.5 397B FP8、聚合服務、單 token 預測、**每用戶 20 tok/s**：TPU v7 Ironwood **9,364**、B200 8,903、B300 8,925 total tok/s/chip | total＝輸入＋輸出；8k1k；付費段未讀 | Analogy（SemiAnalysis 第三方量測；硬體多由廠商提供） | 非 NVIDIA 的低互動度點：TPU v7 ≈ B200 × 1.05。這是目前找到唯一的 TPU 低互動度數字；模型不在 calib_bench 的模型集內 |
| E6 | Fireworks〈Kimi K3 on Fireworks: Fast RL at frontier scale〉（2026-10-12） | 16 顆 GB300（TP4／DP4／EP16）、MXFP4 權重、FP8 啟用值；**128 條並行軌跡、每條 50 回合，平均 2,834 輸出 tok/s**；前綴快取命中約 99% | Derived：每顆 177 輸出 tok/s；每顆只有 8 條軌跡；每條約 22 tok/s | Interested-party（Fireworks，推論服務商） | 代理型 rollout 的**併發上限**：每顆 8 條軌跡時批次被併發卡住，不是被 HBM 或速度下限卡住（模型 VR200 一級批次 71） |
| E7 | AMD〈MI355X Sets a New Bar for DeepSeek Inference〉（2026；只見於搜尋結果，未讀全文） | — | — | — | 本輪未讀（時間停損） |

## 判讀（證據到哪裡判斷到哪裡）

1. **新晶片對 Hopper 的強化學習端到端加速，實測 1.1–1.7 倍（BF16、同顆數）**，比 BF16 峰值比（2.5 倍）小，接近 HBM 頻寬比（1.7–2.4 倍）。這支持「rollout 受記憶體頻寬限制」的建模方向，但這些都是 30B–671B 開放模型、共用 GPU、序列 700–5,700 token，**拆不出 rollout 與 trainer 各自的加速**。
2. MLPerf v6.0 的 GB300 DeepSeek-R1 離線每顆 9,821 tok/s，只比有延遲上限的 Server（8,064）高 22%。也就是說，放寬速度下限到「離線」，吞吐只多兩成——模型裡「允許步長變長 → 批次變大 → 每顆吞吐上升」的空間，在這個點上很有限。
3. 代理型 rollout（多回合、工具）實測每顆 GPU 只有 4.6–8 條軌跡在跑（Fireworks K3 8 條、RollArt 4.6 條、LlamaRL 4–6 條），每顆輸出 177 tok/s（GB300）。模型的批次引擎沒有「每步只有這麼多條軌跡」的限制。
