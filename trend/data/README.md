# trend/data — 趨勢圖用的外部原始資料

| 檔 | 內容 | 來源與授權 | 取得 |
|---|---|---|---|
| `getdeploying_gpu_weekly_ondemand.csv` | NVIDIA H100、H200、B200、B300 隨需（ON_DEMAND）每 GPU 小時租價，週資料 2025-12-01 至 2026-11-30，各 53 週。`provider_median_price`＝各供應商自己中位數的中位數（每家算一次），`provider_count`＝有掛牌的供應商家數 | GetDeploying, GPU rental price history, https://getdeploying.com/gpus, CC BY 4.0（https://creativecommons.org/licenses/by/4.0/）。資料集頁 https://getdeploying.com/dataset/gpu-prices | 2026-12-04 由 `weekly.csv` 篩出四個機型的 ON_DEMAND 列與兩個欄位；四個機型的列數與價格加總已對原檔核對 |
| `token_list_prices.csv` | OpenAI 各代主力與最高階文字模型的官方牌價（輸入、快取輸入、輸出，$/M token）與上市或調價日，15 列。欄位：線（主力／最高階，本 repo 的整理，不是 OpenAI 的分類）、模型、日期、三項價格、來源等級、價格來源網址、日期來源網址、讀取日、備註 | OpenAI 開發者文件：模型頁 `developers.openai.com/api/docs/models/<模型>`、定價頁 `…/api/docs/pricing`、changelog `…/api/docs/changelog`（官方頁，來源等級 1；價格與日期的對應未在官方頁讀到者列等級 2、待一手確認）。事實性價格資料，逐列附網址 | 2026-12-04 逐頁開啟讀取；gpt-4o、gpt-5、gpt-5.2、gpt-6.1-sol 換算成參考請求單價後與基準活頁簿 Cap_In 第 258–261 列相同（`build_trend.py` 產生時核對） |
| `token_volume_disclosures.csv` | 公司管理層公開揭露的 token 處理量：Google 全產品介面（每月）5 筆、Google 第一方模型 API（每分鐘）6 筆、OpenAI API 1 筆（對照）、Google 內部開發工具 1 筆與 Microsoft Foundry 客戶數 2 筆（不入圖）。欄位：公司、序列、口徑、日期、期間、限定詞、數值、單位、入圖、來源等級、來源網址、讀取日、原話 | Alphabet 各季法說 CEO 講稿與 I/O 講稿（blog.google）、Microsoft 法說逐字稿（microsoft.com/investor）、TechCrunch（等級 2）。全部是公司自揭 | 2026-12-04 逐頁開啟讀取；2026-10 的 Google API 值與基準活頁簿 SRC_DEM_091 相同 |

用途：首頁趨勢圖 T3（GPU 租價，月頻、三個月移動平均；Andy 2026-12-04 指示；屬第三方資料，圖上性質標「參照」並註明出處與授權）、T2（token 牌價）、T5（token 用量）。
這些資料只進趨勢活頁簿，不寫進基準活頁簿；要不要登錄為 SRC 由每月證據更新決定。新增列時每筆都要實際打開來源讀到，並填來源網址、讀取日、來源等級。
未收：GB200（3–5 家）、GB300（1–2 家，2026-07 起）供應商太少，週值在兩三個掛牌價之間跳動。2026-07-30 以前每週只有週一一次擷取。
