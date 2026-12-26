# 工作單 2026-12-26｜token 帳算式、OpenAI 2026 全年營收、TPU v7 下緣

依據：專案負責人 2026-12-26 交辦「五個 Nomics 與三張地圖從底層到閱讀頁都要合理、一致」。三項都可回復，決策紀錄 TD-20261226-01～03。
預估 1–1.5 小時，一段完成。

| 項目 | 位置 | 改動 | 理由 |
|---|---|---|---|
| 1 | `data/inputs/cap_in.csv` `ci_r185_fy2026` | 36.0 → 34.9036（34.4311–35.3312），標籤 Assumed → Derived | 36 是公司內部目標；三季實績已公布，改用 OpenAI 模型 v0.6.8 的實績推估（Revenue R57），兩層同一口徑 |
| 2 | `data/formulas/cap_in_b.csv` `l1_tok_ledger_2026q2`，開關 `tok_ledger_direct`＝1 | m ÷ m_fleet → 模型付費 token ÷ 需求面付費 token | 名稱與說明都寫 token 相除；原算式只在兩邊單價相同時才等於它，v22.0 起單價已不同 |
| 3 | `data/inputs/nonnv_v22.csv` `nv_out_lo[tpu_v7]` | 0.35 → 0.16（基準 0.66、上緣 0.84 不動） | 本庫自下而上推算是 0.163，原區間沒有包住它 |

另：`L1_RevGW_PQ_VR200` 系列的說明文字加註「只能當上限，引用前先除以 token 帳倍數」（不改值）。

預期變動：`L1_TokLedger_2026Q2`、`L1_M_FY2026`（含低高）、`L1_RevGW_PQ_VR200_FY`（含低高）、`IF_NonNV_Out_TPU` 的低值；其他名稱不變。
驗收：v22.6 基線不變；`tests/calc`、`tests/app`、`tests/site` 全過；`RNG_StaleFlag`＝一致。
