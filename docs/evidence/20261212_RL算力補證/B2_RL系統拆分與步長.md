# B2：強化學習系統的顆數比、每步時間、允許步長（新證據）

P5-R 已有的（Olmo 3、R1-Zero、INTELLECT-3、LlamaRL、RollArt、SemiAnalysis、MiniMax、GLM-5 等）不重複，只列本輪新增或補讀。

| # | 原文出處（日期） | 數字 | 口徑 | 標記 | 對應模型量 |
|---|---|---|---|---|---|
| R1 | NVIDIA NeMo RL〈Performance summary〉v0.6 | 每步秒：DeepSeek-V3 H100 256 顆 on-policy 134 秒、512 顆 111 秒、512 顆 1 步 off-policy 64.1 秒（FP8 59.2 秒）；GB200 128 顆 108 秒、256 顆 1 步 off 61.7 秒。Qwen3-235B（平均序列約 5,700）：H100 128 顆 395 秒；GB200 64 顆 286 秒。Qwen3-30B-A3B 8 步 off-policy 192 顆 34.5 秒。**Nemotron-3-Nano-30B-A3B SWE：上限 131,072、平均序列 31,599、H100 128 顆、1 步 off-policy，每步 430 秒** | 生成＋訓練共用；G-GBS＝每步生成序列數（512 或 2,048） | Interested-party（NVIDIA） | `rl_step_s`（允許步長）。平均序列 31.6K 的代理任務每步 430 秒，與一級模型的回應長度（31.6K）同量級 |
| R2 | 同上 | Qwen3-30B-A3B 從 32 顆 on-policy（192 秒）到 192 顆 8 步 off-policy（34.5 秒）：顆數 6 倍、每步快 5.6 倍 | 每顆 tok/s 由 1,102 降到 1,025（−7%） | Interested-party（NVIDIA） | 非同步可以把擴充效率維持在 93% |
| R3 | vime（vLLM，2026-06-09） | Qwen3-4B 非共用：4 顆訓練＋4 顆推論（1：1）；Qwen3-30B-A3B：4＋4 | 小實驗 | Interested-party（vLLM 專案） | 顆數比（短回應、小模型＝1：1，與 LlamaRL 一致） |
| R4 | Kimi K2.5 技術報告附錄 D（arXiv 2602.02276；快取 2026-09-19） | Rollout Manager「up to 100,000 concurrent agent tasks」 | 顆數未揭露 | Interested-party（Moonshot） | 併發：前緣規模的代理 RL 同時有 10 萬條軌跡；若 rollout 用 1 萬顆，每顆約 10 條（顆數是假設） |
| R5 | Fireworks Kimi K3（2026-10-12） | 「often accounts for most RL iteration time」（指 rollout）；16 顆 GB300、128 條軌跡 | 沒有比例 | Interested-party（Fireworks） | 定性 |
| R6 | INTELLECT-3 §3.3 | 每步約 1,500 秒、最多落後 8 步、上下文上限 65,536 | 見 A | Interested-party（Prime Intellect） | `rl_step_s` 上緣：一條軌跡最多可以花 8 步＝約 12,000 秒 |

## 本 repo 的「必須成立」（tools/rl_step_cases.py；data/results/rl_validate_step_need.csv）

用批次引擎本身求解（不是線性外推）：要讓 rollout 的預測 GPU 秒等於實際占用（即 rollout 完全沒有等待），每條軌跡平均輸出要多長：

| 驗證點 | rollout 全忙所需平均輸出 | trainer 全忙所需平均輸出 | 原文上限 |
|---|---|---|---|
| V5 INTELLECT-3 | **38,810 token** | 50,036 | 65,536（上下文） |
| V6 LlamaRL 405B | **701 token** | 1,403 | 未揭露 |
| V8 RollArt Qwen3-8B | **13,146 token**（加併發上限 12,635） | 超過 32K 上限仍只有 0.50 | 32,768 |

判讀：
- INTELLECT-3：若平均輸出約 3.9 萬（上限的 59%），rollout 全忙、trainer 約 78% 忙——這是「長回應、非同步」系統合理的樣子，但平均長度沒有揭露，所以只是「必須成立」，不是驗證通過。
- LlamaRL：MATH 單回合回應約 700 token 就能對上 59.5 秒，量級合理；同時 trainer 只有一半時間在算。
- RollArt：訓練段實際 84 秒，模型只要 22 秒（trainer 預測÷實際 0.26）；即使回應拉到上限也只有 0.50。這段的「訓練」可能含重算 logprob、共用 GPU 的權重卸載與載入，原文沒有拆。
