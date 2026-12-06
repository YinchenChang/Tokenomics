# 證據：承重輸入來源逐字補讀、Epoch GPT-6 Astra 改值、vLLM Vera Rubin 線索查證（2026-12-06）

讀取者：chat 端（AI供應鏈 專案，L0 線），2026-12-06 17:10–17:40（台北）。
讀取方式：**Claude 桌面版內建瀏覽器開頁，以頁內 `document.body.innerText`（或同源 `fetch` 取回原檔全文）讀出逐字文字**，不是摘要工具。依 G0-7a (iv)，直接讀到原文全文者給 1。
依據：Andy 12-06 17:05「照第 4 節的順序繼續」；v22.4 交接第 7 節三題未回應，照預設——(1) 不全面補讀，只補讀承重輸入（Load_Bearing 頁）的來源，其餘在規則檔註明「未回溯」；(2) Argon 候選列保留到下次月度；(3) Astra／Sol 成本側改用 GPT-6.2：等證據，不動。

## 1. 承重輸入的來源範圍
Load_Bearing 頁（v22.4）57 格，其中 Gov_Map 連到 SRC 的只有 7 筆：SRC_DEM_014（GM245–250）、SRC_PERF_041（GM304）、SRC_PERF_009（GM343–345）、SRC_PERF_036（GM519）、SRC_PERF_037（GM520）、SRC_DEM_001（GM526）、SRC_DEM_012（GM586）。其餘 50 格是 Assumed，沒有外部來源可讀。另加 v22.4 交接列為「等級理由偏弱」的 SRC_MOD_055、SRC_HW_067–070。共 12 筆。

## 2. 逐筆結果
| SRC | 現等級 | 讀到的原文（逐字要點） | 與模型值 | 結論 |
|---|---|---|---|---|
| SRC_HW_067 H200 HBM 容量 141 | 2 | nvidia.com/en-us/data-center/h200/ 規格表「GPU Memory 141GB 141GB」（SXM、NVL 兩欄）；內文「141 gigabytes (GB) of HBM3e memory at 4.8 terabytes per second (TB/s)」 | 相符 | **2 → 1** |
| SRC_HW_068 H200 HBM 頻寬 4.8 | 2 | 同頁規格表「GPU Memory Bandwidth 4.8TB/s 4.8TB/s」 | 相符 | **2 → 1** |
| SRC_HW_069 Lenovo LP1944 容量 141 | 2 | lenovopress.lenovo.com/lp1944-nvidia-h200-141gb-gpu 規格表「GPU Memory 141 GB HBM3e 141 GB HBM3e」；頁首「Updated 7 Nov 2025」 | 相符 | **2 → 1** |
| SRC_HW_070 Lenovo LP1944 頻寬 4.8 | 2 | 同頁「GPU Memory Bandwidth 4.8 TB/s 4.8 TB/s」 | 相符 | **2 → 1** |
| SRC_MOD_055 Epoch GPT-6 Astra 訓練算力 | 2 | 在 epoch.ai 同源 `fetch('/data/frontier_ai_models.csv')` 取回全檔（373,493 字元），GPT-6 Astra 列：Training compute (FLOP)＝**9.4e+26**；notes「This suggests around 9e26 FLOP (corresponding to ~100k GB200s over 90 days at 25% FP8 MFU). See more detailed estimate in this notebook, yielding a CI of ~[5e26, 2e27] FLOP.」；Hardware quantity＝100000.0；Training hardware＝NVIDIA GB200；Confidence＝Likely | **不符：模型 1.0001e27（10-07 讀數），Epoch 已改為 9.4e26**（−6.0%）；區間 5e26–2e27 未變 | **2 → 1，值改 9.4e26**（見第 3 節） |
| SRC_DEM_001 OpenAI 最終訓練占研發 9.6% | 1 | epoch.ai/gradient-updates/r-and-d-vs-training-compute：「final training runs account for a small fraction of total R&D compute spending: 9.6% for OpenAI, 22.6% for MiniMax, and 12.3% for Z.ai」 | 相符 | 維持 1（補註 12-06 逐字複核） |
| SRC_DEM_014 OpenRouter 平均輸入 6K | 1 | arxiv.org/html/2601.10088v1 第 4.3 節「Average prompt tokens per request have increased roughly fourfold from around 1.5K to over 6K」；資料期間「November 3, 2024 – November 30, 2025」 | 相符 | 維持 1（補註） |
| SRC_PERF_036 Llama 3 BF16 MFU 38–43% | 1 | arxiv.org/html/2407.21783v3 Table 4：8,192 GPU 43%、16,384（DP 128）41%、16,384（CP 16）38% | 相符 | 維持 1（補註） |
| SRC_PERF_037 Llama 3 goodput >90% | 1 | 同文「we achieved higher than 90% effective training time」 | 相符 | 維持 1（補註） |
| SRC_PERF_041 DeepSeek 每節點輸入 73.7k | 1 | github.com/deepseek-ai/open-infra-index …day_6…md「Each H800 node delivers an average throughput of ~73.7k tokens/s input (including cache hits) during prefilling」 | 相符 | 維持 1（補註） |
| SRC_DEM_012 ChatGPT 每日 2.5B 提示 | 2 | 未開原報導；多家媒體一致轉述「OpenAI 告知 Axios」2.5B／日、美國 0.33B | — | 維持 2：本質是公司經媒體轉述（二手），補讀原報導也不會到 1 |
| SRC_PERF_009 InferenceX GB300 9,342.1 | 2 | 未讀 | — | 維持 2：值是 chat 端由原始資料內插的 Derived 值，網頁是互動圖表，補讀不改等級；缺第二來源（W1）照舊 |

## 3. Epoch 改值的處理
- 事實：Epoch 資料集現值 9.4e26，notes 由「around 1e27」改為「around 9e26」；10-07 模型讀到 1.0001e27。資料集不提供修改紀錄（HEAD 無 last-modified），**改值日期不明**，只能確定在 10-07 與 12-06 之間。
- 決定（chat 端，工程與證據類；不涉 Andy 觀點）：照證據更新 SRC_MOD_055 值欄為 9.4e26，原值 1.0001e27 與原出處逐字保留在備註欄；低／高 5e26／2e27 不變。
- 影響（v22.4 實算）：只有外部對照列——L1_PretrainFLOP_Astra_Ext（L1 第 66 列）1.0001e27 → 9.4e26；L1_AstraExtTok_180B／400B／800B（Cap_In 第 294–296 列 C 欄經 L1 第 108–110 列）926.0／416.7／208.4 T → **870.4／391.7／195.8 T**。這幾個名稱**不在下游契約**，company-models 全庫無讀取（GitHub 程式碼搜尋 0 筆）。所有 `IF_`／`IFW_` 名稱與 bottom-up 的 L1_PretrainFLOP_Astra（6.84e25）不變。
- 意義：J8 缺口（bottom-up ÷ Epoch）由約 0.068 變約 0.073，方向與結論不變。

## 4. vLLM 部落格：DeepSeek-V4.1-Flash on Vera Rubin NVL72（線索查證）
- 出處：https://vllm.ai/blog/2026-11-12-deepseek-v41-flash-vera-rubin（Inferact and the vLLM Team，2026-11-12），內建瀏覽器讀全文。
- 原文要點：一架 Vera Rubin NVL72、vLLM、P/D 分離＋Wide-EP，DeepSeek-V4.1-Flash 在 SemiAnalysis AgentX 上每 GPU 1.7M tokens/s、每用戶 387 tokens/s，為 GB300 NVL72 的 58 倍；峰值吞吐 2.52M；單用戶 1,810 tokens/s。吞吐「counts cached input, uncached input and output tokens」；前綴命中率 96.5–97%。同頁相關文（2026-10-23）摘要：GB300 NVL72 同模型 954K tokens/s per GPU，P90 196 tokens/s per user。
- 口徑：(a) 吞吐含快取輸入，命中率約 97%，大部分 token 不需 prefill 計算；TK `IF_TokRack_*`、`IF_TokGW_*` 是參考任務 P:D 下的總 token，口徑不同。(b) 58 倍是在每用戶 387 tok/s 的比較點，GB300 在該互動性已接近曲線尾端；兩文在各自報告點的比值約 1.8 倍（1.7M ÷ 954K），但互動性不同（387 對 196）。(c) 立場：vLLM／Inferact 為軟體方，NVIDIA 提供早期機台並參與優化——利害關係方。
- 與 TK 對照（v22.4）：每架總 tok/s，Luna VR200 9.62M 對 GB300 3.99M＝**2.41 倍**。vLLM 兩文約 1.8 倍（不同互動性、不同 token 口徑），方向一致、無法換算成 TK 口徑。
- 判定：**只登錄、不採用、不連結任何模型格**。58 倍不可用於 VR200 吞吐基準。等 SemiAnalysis AgentX 或 InferenceX 公開同互動性的 VR200／GB300 曲線時再做對帳。
