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
