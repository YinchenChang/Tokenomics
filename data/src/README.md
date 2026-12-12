# data/src：來源登錄（SRC_*）文字版

v22.6 活頁簿（`model/20261212_Tokenomics_v22.6.xlsx`）8 個來源登錄頁（`SRC_HW`、`SRC_DC`、`SRC_Model`、`SRC_Perf`、`SRC_Price`、`SRC_Cap`、`SRC_Harness`、`SRC_Demand`；`SRC_Index` 不在本目錄）原樣搬成 CSV（文字資料庫 段 2B-A）。由 `tools/textdb_extract_src.py` 產生，驗收測試 `tests/calc/test_src_migration.py`。

- 一頁一檔 `<頁名>.csv`，活頁簿第 5 列起每一列一筆紀錄，一個字都不改（CLAUDE.md 第 6 節：不得刪除或改寫來源、標記、查核狀態欄）。
- `xlsx_row`：活頁簿原列號，回查用。
- 活頁簿第 4 列表頭原文與英文欄名的逐頁對照：`_columns.csv`（頁、欄字母、英文欄名、中文表頭）。
- 活頁簿第 1–3 列的頁說明（原文）：`_sheet_notes.csv`。
- 公式格（各頁右側的三個檢查欄與同指標鍵欄）：值欄存 LibreOffice 重算後的值；原公式寫在 `formula_note`（「英文欄名=公式」，多欄以「 ｜ 」分隔）。非 Active 紀錄的同指標鍵公式結果是空字串，CSV 寫空白。
- 數字：整數照寫、小數以最短可還原的十進位寫出。型別規則：`date`（日期）欄一律是文字（例如 `2023`）；其他欄能讀成數字的就是數字（`grade` 來源等級可能是 1／2／3 或文字 `A`）。
- 過渡期：活頁簿的 SRC 頁仍被活頁簿公式頁引用；本目錄是同一份紀錄的文字版。之後新增或修改來源紀錄改在哪一邊、活頁簿 SRC 頁何時停止維護，待 Project 判斷（見 `docs/reports/20261212_文字資料庫_段2B.md`）。

## 欄名對照

| 英文欄名 | 中文表頭（活頁簿第 4 列） | 出現的頁 |
|---|---|---|
| `xlsx_row` | （活頁簿列號；本目錄新增） | 全部 8 頁 |
| `src_id` | SRC_ID | 全部 8 頁 |
| `metric` | 指標 | 全部 8 頁 |
| `value` | 數值 | 全部 8 頁 |
| `low` | 低 | 全部 8 頁 |
| `high` | 高 | 全部 8 頁 |
| `unit` | 單位 | 全部 8 頁 |
| `basis` | 口徑 | 全部 8 頁 |
| `applies_to` | 適用對象 | 全部 8 頁 |
| `date` | 日期 | 全部 8 頁 |
| `source` | 出處 | 全部 8 頁 |
| `grade` | 來源等級 | 全部 8 頁 |
| `stance` | 立場 | 全部 8 頁 |
| `stance_note` | 立場說明 | 全部 8 頁 |
| `hand` | 一手／二手 | 全部 8 頁 |
| `status` | 狀態 | 全部 8 頁 |
| `superseded_by` | 取代者 | 全部 8 頁 |
| `evidence_id` | Evidence ID | 全部 8 頁 |
| `second_src_id` | 第二來源 SRC_ID | 全部 8 頁 |
| `review_date` | 審查日 | 全部 8 頁 |
| `andy_quote` | Andy 原話 | 全部 8 頁 |
| `orig_s_id` | 原 S 編號 | 全部 8 頁 |
| `model_use` | 模型使用位置 | 全部 8 頁 |
| `note` | 備註 | 全部 8 頁 |
| `chk_active_same_key` | 同指標同口徑 Active 數（公式） | 全部 8 頁 |
| `chk_missing_evidence` | 缺 Evidence（公式） | 全部 8 頁 |
| `chk_interested_no_second` | 利害關係方缺第二來源（公式） | 全部 8 頁 |
| `same_metric_key` | 同指標鍵（公式；X 欄用，v5.12） | 全部 8 頁 |
| `platform` | 平台 | SRC_Perf |
| `software_date` | 軟體／日期 | SRC_Perf |
| `isl` | ISL | SRC_Perf |
| `osl` | OSL | SRC_Perf |
| `user_tps` | 每用戶速度 tok/s | SRC_Perf |
| `mtp` | MTP（1＝有） | SRC_Perf |
| `token_basis` | token 口徑 | SRC_Perf |
| `price_tier` | 價格層（隨需／預留／長約） | SRC_Price |
| `contract_months` | 合約期（月） | SRC_Price |
| `customer_size` | 客戶規模 | SRC_Price |
| `interruptible` | 可中斷性（是／否） | SRC_Price |
| `pricing_unit` | 計價單位（token／GPU-hr／MW-year） | SRC_Price |
| `formula_note` | （公式格的原公式；本目錄新增） | 全部 8 頁 |
