# trend/data — 趨勢圖用的外部原始資料

| 檔 | 內容 | 來源與授權 | 取得 |
|---|---|---|---|
| `getdeploying_gpu_weekly_ondemand.csv` | NVIDIA H100、H200、B200、B300 隨需（ON_DEMAND）每 GPU 小時租價，週資料 2025-12-01 至 2026-11-30，各 53 週。`provider_median_price`＝各供應商自己中位數的中位數（每家算一次），`provider_count`＝有掛牌的供應商家數 | GetDeploying, GPU rental price history, https://getdeploying.com/gpus, CC BY 4.0（https://creativecommons.org/licenses/by/4.0/）。資料集頁 https://getdeploying.com/dataset/gpu-prices | 2026-12-04 由 `weekly.csv` 篩出四個機型的 ON_DEMAND 列與兩個欄位；四個機型的列數與價格加總已對原檔核對 |

用途：首頁趨勢圖 T3（GPU 租價，月頻、三個月移動平均；Andy 2026-12-04 指示）。屬第三方資料，圖上性質標「參照」並註明出處與授權。
未收：GB200（3–5 家）、GB300（1–2 家，2026-07 起）供應商太少，週值在兩三個掛牌價之間跳動。2026-07-30 以前每週只有週一一次擷取。
