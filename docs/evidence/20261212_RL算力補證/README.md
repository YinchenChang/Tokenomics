# 段 3B 證據筆記：強化學習算力（rollout 對 trainer）補驗證與補證據

- 日期：2026-12-12　性質：網路查證（WebSearch／WebFetch；讀到的多為 WebFetch 快取副本，擷取日寫在各筆）＋本 repo 計算
- 適用「高不確定性預估工作原則」（company-models `docs/plan/高不確定性預估工作原則.md`）：證據到哪裡判斷到哪裡；追求真理也要追求 CP 值。
- 讀法標記：「逐字」＝原文欄位直接讀出；「摘要一次」＝WebFetch 小模型摘要讀一次（非全文）；「沿用 P5-R」＝前一輪唯讀查證筆記，本輪未重讀。
- 付費牆（SemiAnalysis）只讀免費段；沒有登入、沒有改用其他工具或鏡像繞過。

## 分項

| 檔 | 內容 |
|---|---|
| [A_單步驗證的設定與架構.md](A_單步驗證的設定與架構.md) | V5 INTELLECT-3、V6 LlamaRL 405B、V8 RollArt Qwen3-8B：原文設定、模型 config、讀不到的格 |
| [B1_新晶片批次推論與RL端到端.md](B1_新晶片批次推論與RL端到端.md) | MLPerf v6.0 離線、NeMo RL 與 vime 的 GB200 對 Hopper 強化學習實測、TPU v7 低互動度點、Fireworks Kimi K3 GB300 rollout |
| [B2_RL系統拆分與步長.md](B2_RL系統拆分與步長.md) | 顆數比、每步時間、併發、允許步長的新證據 |
| [B3_前緣實驗室說法.md](B3_前緣實驗室說法.md) | OpenAI、xAI、Anthropic 對強化學習算力的公開說法 |

## 讀不到（照規則不繞過）

1. Hugging Face 上 Meta 官方 `meta-llama/Llama-3.1-405B` config 頁：權限請求逾時，未取得。改用搜尋結果中的 `neuralmagic/Meta-Llama-3.1-405B-Instruct-FP8` config（Meta 權重的 FP8 轉檔，架構欄相同）。
2. 第一次直接組的 Hugging Face 網址（GLM-4.5-Air、Qwen3-8B）權限請求逾時；之後經搜尋結果取得同一頁（逐字）。
3. LlamaRL 論文：最大生成長度、回應平均長度——本輪讀到的範圍內沒有。
4. INTELLECT-3：平均回應長度、rollout 精度、推論並行設定、總步數——報告與部落格都沒有。
5. RollArt：366 秒那一次的 rollout／訓練顆數、是否同步共用、回應長度——§3.1 沒有寫；生產段（§8）在頁面截斷處之後，1：5 與 62% 本輪沒有重讀到（沿用 P5-R）。
6. Kimi K2.5 技術報告：RL 基礎設施段（附錄 C、D）只讀到「最多 10 萬個並發代理任務」，沒有顆數與步長。
7. SemiAnalysis TPU InferenceX 文：付費段（TCO）沒有讀。
8. OpenAI、Anthropic、Google：沒有找到 rollout 對 trainer 比例或強化學習占總算力比例的一手數字（這是「沒找到」，不是「確認不存在」）。
