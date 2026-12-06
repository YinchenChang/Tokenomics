# 證據：Google 官方定價頁逐字讀取（Gemini 4 四款）與來源等級回溯清單（2026-12-06）

讀取者：chat 端（AI供應鏈 專案，L0 線），2026-12-06 13:20–13:30（台北）。
讀取方式：**Claude 桌面版內建瀏覽器直接開頁、以頁內 `innerText` 取出逐字文字**（不是摘要工具）。網址 `https://ai.google.dev/gemini-api/docs/pricing`，轉址到 `https://aistudio.google.com/docs/pricing`（頁名「Gemini Developer API pricing」）。依 G0-7a (iv) 屬「直接讀到原文」。

## 1. 逐字讀到的牌價（Standard；Paid Tier, per 1M tokens in USD）
| 模型（model id） | Input price | Context caching price | Output price (including thinking tokens) | 頁面其他文字 |
|---|---|---|---|---|
| Gemini 4 Carbon（gemini-4-carbon） | $4.00 | $0.20 | $20.00 | Free tier: Not available；「Implicit caching only (explicit caching is not supported).」 |
| Gemini 4 Neon（gemini-4-neon） | $3.00 | $0.15 | $15.00 | 同上 |
| Gemini 4 Hydrogen（gemini-4-hydrogen） | $1.50 | $0.075 | $7.50 | Free tier: Free of charge |
| Gemini 4 Argon（gemini-4-argon） | $4.00 | $0.20 | $20.00 | **已標 deprecated**（見第 2 節） |
| Gemini 3.8 Flash（gemini-3.8-flash） | $0.75 至 2026-12-31；$1.50 自 2027-01-01 | $0.075 → $0.15 | $3.75 至 2026-12-31；$7.50 自 2027-01-01 | |

結論：
- TK v22.1 起所用的四款牌價（4／0.20／20、3／0.15／15、1.50／0.075／7.50、4／0.20／20）**全部與官方頁逐字相符**。Carbon 0.20、Hydrogen 0.075 的快取價不再是推導值，官方頁直接列出。
- **Hydrogen 輸出牌價衝突結案：官方頁為 $7.50。** justinmckelvey.com 文中的 9.00 與官方頁不符，不採用（E577）。
- 12-03、12-05 以摘要工具（WebFetch）讀同一頁只回傳 Argon 與 3.8 Flash——是摘要工具漏讀，不是頁面沒有。

## 2. 新事實：Gemini 4 Argon 已標 deprecated
頁面原句要點：Gemini 4 Argon（gemini-4-argon）is deprecated；自 2026-12-15 起不能在 Google AI Studio 選用；對 gemini-4-argon 的 API 請求自動轉到 Gemini 4 Carbon，按 Carbon 費率計價。
對 TK 的意義：Argon 與 Carbon 同價（4／0.20／20），Argon 不是任何層級的前緣（指數 51），轉址不改變任何前緣或契約數值。候選列先保留並註記；是否移除留待 12-15 之後的月度。

## 3. 來源等級回溯清單（chat 端 12-06 掃描 v22.3）
掃描法：各 SRC_* 頁（不含 SRC_Index）中等級＝1 的列，整列文字出現「WebFetch／摘頁／摘要工具／小型模型轉文字／搜尋摘錄／搜尋結果摘」任一字樣者。結果 18 筆：
- SRC_HW_067、068、069、070（Active）
- SRC_DC_018（Active）
- SRC_MOD_055、057、058、059、060、061、062（Active）
- SRC_PERF_074、081（Active）
- SRC_PRC_049（Superseded）
- SRC_PRC_090、091、092（Alt；Argon 推廣價，12-01、12-03 兩次摘要工具讀數）
各頁等級＝1 的筆數（供對照）：SRC_HW 35、SRC_DC 11、SRC_Model 57、SRC_Perf 66、SRC_Price 68、SRC_Cap 3、SRC_Demand 33、SRC_Harness 0。
**限制：** 這只找得到「備註有寫明讀取方式」的紀錄。其餘等級 1 而未寫讀取方式的紀錄（約 255 筆）無法由文字判定當時怎麼讀的，本次不動；「找到 18 筆」不等於「只有 18 筆」。

## 4. 補讀（12-06 15:10–15:20；同樣以內建瀏覽器直接開頁、取頁內逐字文字）
建置第一輪依規則把三筆「只有一次摘要工具讀數」的現行紀錄降為 3 級，其中 SRC_PERF_074 是 Calib 批次效率的校準目標，降級會連帶把 Interface 66 列的信心標籤由 B 改 C。與其讓標籤因「讀法不夠好」而變動，不如把原文讀到。三筆都逐字讀到、值相符：
| 紀錄 | 模型內的值 | 頁面逐字 | 網址 |
|---|---|---|---|
| SRC_PERF_074 | 10,100 tok/s/GPU（decode） | 「vLLM achieves 26.2K prefill TPGS and 10.1K decode TPGS for DeepSeek-style MoE models」；前文寫明 GB200、2K input／2K output | https://vllm.ai/blog/2026-02-03-dsr1-gb200-part1 |
| SRC_PERF_081 | 1,436.2 tok/s/GPU | 「Per GPU Output Throughput (tokens/sec/gpu): 1436.1584」；同表 Total Output Throughput 11489.2671、Per User 11.3476；「Batch = 1024, ISL = 1K, OSL = 2K」（H200 max-throughput 節） | https://nvidia.github.io/TensorRT-LLM/0.21.0rc1/blogs/Best_perf_practice_on_DeepSeek-R1_in_TensorRT-LLM.html |
| SRC_DC_018 | 1.09 | 「In 2025, the average annual power usage effectiveness for our global fleet of data centers was 1.09.」；2026 Q2 表 Fleet 季 1.08、TTM 1.09 | https://datacenters.google/efficiency/ |
→ 三筆依 G0-7a (iv) 給 **1**（不是 3）。
另見（未處理，只留線索）：vLLM 部落格首頁列有 2026-11-12 一文，稱 Vera Rubin NVL72 上 DeepSeek-V4.1-Flash 每 GPU 1.7M tokens/s、為 GB300 NVL72 同互動性下的 58 倍——可能是 VR200 吞吐的新證據，待月度查證。
