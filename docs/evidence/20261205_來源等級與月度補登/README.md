# 證據：來源等級第二次讀數、Gemini 3.8 Flash 牌價分類、Hydrogen 輸出價衝突（2026-12-05 讀）

讀取者：chat 端（AI供應鏈 專案，L0 線），2026-12-05 16:35–16:50（台北）。

## 1. AA v5.0.2 第二次讀數（12-03 只有一次讀數的三筆現行紀錄）
| 模型 | 12-03 讀數 | 12-05 讀數（WebFetch 摘頁；頁面快照時間） | 結論 |
|---|---|---|---|
| Claude Fable 5.1 | Xhigh 50、Max 49 | Xhigh 50、Max 49、High 47、Medium 43、Low 39（12-04 18:32 UTC） | 相符 → 兩次讀數 |
| Claude Opus 5 | Max 44 | Max 44，其餘設定無分數 | 相符 → 兩次讀數 |
| Qwen3.8-Max | Xhigh 34 | 34（預設 xhigh，唯一設定；12-04 22:42 UTC） | 相符 → 兩次讀數 |
GPT-6.1 Sol（55）、GPT-6 Astra（57）仍只有 12-03 一次讀數（兩筆已 Superseded，未再讀）。

## 2. Gemini 3.8 Flash 2027-01-01 牌價 ×2：是推廣價到期
- Google 官方部落格（blog.google/innovation-and-ai/models-and-research/gemini-models/3-8-flash-and-3-8-flash-cyber/；搜尋結果摘錄原句）：3.8 Flash 以與 3.7 Flash 相同的「introductory price」0.75／3.75 上市；腳註寫明 introductory price 於 2026-12-31 到期，2027-01-01 起適用 1.50／7.50。
- 二手一致（lindy.ai、eesel.ai、codersera、digitalapplied、layer3labs、techjacksolutions、hejlsvigconsulting、felloai）；hejlsvigconsulting 另稱 3.6 Flash 於 7-21 以 1.50／7.50 上市，8 月隨 3.7 Flash 減半並稱為 introductory price（只此一源，未核）。
- **分類：促銷到期（類 d），不作 L（既有模型漲價）的反方證據。** 12-01 月度 A 段第 3 節第 2 點的待查事項結案。

## 3. Gemini 4 Argon 每任務輸出 token（Block 5 對照；12-01 月度 A 段已讀）
- AA 2026-09-30 文章（artificialanalysis.ai/articles/gemini-4-argon-google-top-three-labs）：Argon 每任務約 **62K** 輸出 token（當時為指數 v4.x 口徑；同文 Astra max 27K）。v5.0.2 口徑只有「跑完指數 113M」，不可與 62K 直接相比。

## 4. Gemini 4 Hydrogen 輸出牌價：一筆衝突，未解
- TK v22.1 起用 1.50／0.075／7.50（AA 模型頁 12-03、12-05 兩次讀數皆 1.50／7.50；layer3labs、felloai 同）。
- **反方：** justinmckelvey.com（Gemini API Pricing 文，約 11 月中）寫 Hydrogen 輸出為 **9.00**（「3.8 Flash is still cheaper on output ($7.50 against $9.00)」）。
- 官方定價頁本次仍未讀到 Hydrogen 列。**未解。** 影響：Hydrogen 不是任何層級的前緣（指數 54 低於 Sol 門檻 57；在 Luna、Terra 層級比該層自身貴），輸出價取 7.50 或 9.00 都不改變任何前緣與契約數值。
