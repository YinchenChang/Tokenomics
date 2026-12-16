# Tokenomics

AI 推論的物理推導模型：**Excel 活頁簿是唯一事實來源**（`model/YYYYMMDD_Tokenomics_vN.xlsx`），
本 repo 只**執行**與**呈現**它。規範見 [CLAUDE.md](CLAUDE.md)。

## 結構

| 路徑 | 內容 |
|---|---|
| `model/` | 現行活頁簿（唯一一份）；舊版在 `model/archive/` |
| `tests/parity/` | 數值檢查與情境檔：以 LibreOffice 重算現行活頁簿與每個情境，檢查錯誤值、防空轉、各版本期望值、具名範圍與 GOV_Errors |
| `app/` | Streamlit 網站（唯讀；修訂十一） |
| `tests/app/` | 網站檢查 |
| `site/` | 靜態唯讀網站（GitHub Pages：company-models `tokenomics/`）的建置、瀏覽器檢查與發布程式 |
| `trend/` | 首頁趨勢帶的資料：趨勢活頁簿（不是基準）、種子檔與產生／核對程式（見「趨勢帶」一節） |
| `tests/site/` | 靜態網站檢查 |
| `legacy/` | 暫停的公式引擎（`legacy/engine/`，修訂八）及其工具、早先停用的 v4 手抄公式；不執行 |
| `tests/legacy/` | 暫停的引擎測試（`test_functions.py`）及舊 v4 測試，不列入 CI |
| `docs/reports/` | 每輪報告（繁體中文） |
| `CHANGELOG.md` | 每次同步的 Excel 版本、commit、變動摘要 |

## 兩個管道的分工（Andy 2026-10-27，固定規格）

- **本 repo＝機器層**：程式、模型建版、數值檢查、公開數據、網站。權威版本在這裡。Andy 不需要看 repo。
- **Drive＝Andy 的閱讀層**（`02-Projects/02-算力收支/Tokenomics/`）與私人、跨專案資料。
- **每次合併後必做**：凡合併產生 Andy 要讀的產出（現行 Excel、閱讀版、報告、HTML 解說），把**帶版本號的閱讀副本**複製到 Drive 固定位置：模型 → `Tokenomics/模型/`、閱讀版 → `Tokenomics/閱讀版/`、報告與證據 → `Tokenomics/證據研究/`。檔名與 repo 相同；舊版副本移 `Tokenomics/_待刪除/`。Drive 那份是閱讀副本，不是權威；兩者不一致時以 repo 為準。
- 不再寄信到工作信箱（Andy 2026-10-27 取消）。
- 個人情境、先驗、校準紀錄只放 Drive，不進本 repo（公開 repo）。

## 具名範圍與下游連結

Excel 的具名範圍分為兩類（見 Excel README 頁）：

- **`IF_` 開頭且非 `IF_Hdr`**（195 個；v5.31，v5.26–v5.30 為 192 個）：Interface 輸出，**下游模型（OpenAI、CRWV、Nebius 等）只連結這一類**。
  - v5.26 新增 Interface I 節「DC_Cost 構件」10 個（下游公司模型的每 MW 營運成本用；金額 $B/GW/年，比率與年限不換算）：`IF_DeprLifeIT`（IT 折舊年限，年）、`IF_DeprIT`（IT 折舊）、`IF_DeprFac`（廠房折舊，土地不折舊）、`IF_AvgDraw`（平均用電 ÷ 配電設計功率）、`IF_PowerPrice`（電價，$/kWh）、`IF_MaintIT`（IT 維護）、`IF_MaintFac`（廠房維護）、`IF_StaffSW`（人員、軟體、水與耗材）、`IF_TaxIns`（財產稅與保險）、`IF_OpexGW`（營運費用小計，不含折舊、含電費）。`IF_DeprIT＋IF_DeprFac＋IF_OpexGW＝IF_HoldAcct`（I 節末列核對）。
  - v5.31 新增 Interface I 節（續，放在 J 節之後，既有名稱不位移）3 個：`IF_MaintITWarr`（保固期內 IT 維護＝IT 資本 × Inputs 第 37 列費率）、`IF_MaintITPost`（保固期滿後＝IT 資本 × 第 38 列費率），金額 $B/GW/年，下游公司模型依自身機隊年齡取用、兩者不加總；`IF_WarrantyYrs`（IT 原廠保固年限，單格，年；Inputs 第 36 列＝SRC_DC_015）。`IF_MaintIT` 改為壽命期等值費率（Inputs 第 30 列公式：兩段費率以同欄 WACC 與 IT 折舊年限年金加權），`IF_StaffSW` 標籤註明「站點營運；不含平台研發」。
  - v5.32 不新增 `IF_` 名稱（下游取數契約不變）。變現率 m 追蹤放在 Cap_In H 節（第 66–108 列）與 L1：`L1_MImplied`（合併路線、模型 token 分母）、`L1_MImplied_Ext`（合併路線、Epoch 外部 token 分母），各含 `_Lo`／`_Hi`；外部欄＝`CTL_Monetize`，判讀「落在 Gov_Map 區間內／外」。模型 token 分母已知偏低（`L1_ScaleServe`），`L1_MImplied` > 1 代表分母問題，不代表 m > 1；`CTL_Monetize` 基準 1 不改（Decisions X26）。
  - v5.33 不新增 `IF_` 名稱（下游取數契約不變）。**5 個 `IF_Alloc*` 數值改變**（2025 基準年服務世代組合改為 Hopper 60／GB200 40／GB300 0／VR200 0，Decisions X28）：`IF_AllocQ1` 0.573 → 0.332、`IF_AllocQ1_R2` 0.629 → 0.420、`IF_AllocQ2` 0.614 → 0.394、`IF_AllocServeGW` 0.0675 → 0.1826 GW、`IF_AllocImpliedNk` 1.98 → 5.36；`IF_AllocDemand`、`IF_AllocRDGW` 不變。機隊口徑放在 Cap_In H7（第 108–130 列）與 L1：`L1_MFleet`（機隊 m，點估計 0.81；外部欄＝`CTL_Monetize`，判讀「落在 0.3–1.0 區間內」）、`L1_TokCeiling`（機隊付費 token 上限 1.20 × 10¹⁰ M tok／年；外部欄＝`AL_DPaid`，判讀「需求路線 ÷ 上限」），各含 `_Lo`／`_Hi`；Checks M2（需求 > 上限）、M3（機隊 m 區間外）為 WARN，依現值不觸發。
  - v5.34 不新增 `IF_` 名稱、**既有 `IF_`／`L1_` 數值全部不變**（`B4_Disc` 基準 0.2 不改，只有高端 0.3 → 0.4，`IF_Price*` 不變；`CTL_Monetize` 不改，Decisions X35）。變現率 m 細化放在 Cap_In H8（m 分拆：營收三分 消費訂閱／商用席次／API × token 三分）、H9（token 帳三路線與閉合解）、H10（m 季度序列 2025／2026 Q1／Q2／FY2026，顯示用）與 L1 六個新名稱：`L1_MAPI`（m_API 2025 三分法 0.56）、`L1_MSub`（m_消費訂閱 4.26）、`L1_MSeat`（m_商用席次 1.83）、`L1_MixFactorAPI`（m_API 隱含組合因子 0.56）、`L1_TokPerPromptClose`（閉合解 τ* ≈ 13,950 每則 token）、`L1_MAPI_Anthropic`（J21 對照：文字「缺分母」，外部欄＝Anthropic 用量計費占營收 0.83／雲端分潤比 0.16），各含 `_Lo`／`_Hi`；Checks M4（需求 ÷ 機隊 < 0.5 或 > 2）為 WARN，依現值 0.465 觸發（預期）。另加 `B4_Disc_Lo`／`B4_Disc_Hi`（Cap_In D12／E12 端點，顯示用，下游不得連結）。
  - v5.36 不新增 `IF_` 名稱、**所有 `IF_` 數值逐格不變**（下游契約不動）。支出路線改連 `SRC_DEM_004`（Lo 7.5／Hi 8.8；新增 `SRC_DEM_073` 稽核後營收成本 7.5，`SRC_DEM_018` 降為顯示對照列）；計價倍數 2.0 → 1.3（區間 1.0–1.6）；新增 κ（`AL_Kappa` 1.0，區間 0.65–1.2）乘入有效服務 GW，`L1_GapISL`＝1/κ；`L1_GapPrompt` 改為有效倍數 1.3013、`L1_GapUtil`＝`IF_Util`÷`AL_UtilActual` 1.7143，缺口恆等式與 Checks M5 放在 Cap_In J 節；L1 新增 `L1_ScaleServe2000`、`L1_PriceRealFleet`、`L1_PriceRealDemand`、`L1_PriceReqBE`、`L1_PriceRho`（各含 `_Lo`／`_Hi`）。主要變動：`AL_ServeGWSpend` 1.347 → 0.898、`L1_ScaleServe` 7.378 → 4.919、`L1_MFleet` 0.810 → 0.790、`L1_LReqFleet` 0.365 → 0.374、`L1_TokPerPromptClose` 13,950 → 14,426。
  - v5.35 不新增 `IF_` 名稱、**既有 `IF_`／`L1_` 數值全部不變**（`CTL_PriceLife`／`CTL_Monetize` 皆維持 1，Gov_Map 區間 0.3–1.0 不改，Decisions X42）。L 拆分放在 Cap_In I 節（第 225–243 列）與 L1 四個新名稱：`L1_LPrice`（牌價分項 0.7412；g −0.10、T＝`IF_DeprLifeIT` 6 年）、`L1_LDemote`（降級分項 0.867；T1 4 年、ρ 0.5）、`L1_LTotal`（0.6426＝L_price × L_demote；外部欄＝`CTL_PriceLife`，判讀「落在 0.3–1.0 區間內」）、`L1_LReqFleet`（回本所需 L，m＝`L1_MFleet` → 0.3645；外部欄＝`L1_LTotal`，判讀「回本（L_total 口徑）」），各含 `_Lo`／`_Hi`。H10 m 季度序列修正（J23）：三分營收改以 m 分子營收（營收 − 廣告）為基底、廣告每欄各自輸入（2026 Q1 0／Q2 0.5／FY2026 1.0）、2026 消費訂閱占付費 token 份額 0.65（2026 Q2 m_API 0.340、m_消費訂閱 5.399、m_商用席次 4.557、m_整體 1.343 不變）；原「中階牌價指數」預留列改為連結 L_price（顯示用，不乘入單價）。
  - v19.0 新增 Interface N 節「P×Q 取數」25 個（`IF_Disc`、`IF_MixPaid_*`、`IF_MixFree_*`、`IF_UtilActual`、`IF_ProdDerate`、`IF_FleetProdRatio_VR200`、`IF_PxEffMix`、`IF_PxEffMix25`、`IF_LTotalDisc`、`IF_LTotalFleetVDisc`〔含 `_Lo`／`_Hi`〕與 15 欄的 `IF_TokGWPaidMix`）：下游做營收＝P × Q、實際 m×L ÷ 所需 m×L 時，每 GW 參數只從這裡取（`B4_*`、`AL_*`、`L1_*`、`CTL_*` 不得直接連結）；公司層級計算放 company-models。全部是既有格的引用或組合，既有名稱的值不變。
  - v20.0 新增 `IF_ProdDerate_Lo`（0.72）、`IF_ProdDerate_Hi`（0.95）；既有 `IF_` 值不變。回本判讀主口徑改為 `L1_LReqFleet_Full`（全部算力持有成本，基準 0.807）；2025 校準以 GW 優先（`AL_FleetGW25`、`L1_TokLedger_GW25`，見 Cap_In P 節）。
  - v20.1 不新增契約名稱。Interface LifeSelf（8 個 `IFW_*_LifeSelf`）改為「`_Prod` × 世代折現 L（`L1_LDiscGen`，工程類名稱）× `L1_M`」，Rubin Ultra 欄取 VR200 的 L，仍為情境、不回流；`L1_PriceReqBE`（＋`_Lo`／`_Hi`）的 L 改主口徑 `L1_LTotalFleetVDisc`。其餘契約名稱值不變。
  - v21.0 新增 13 個 `IF_` 契約名稱，既有名稱值不變：Interface O 節「硬體取數」`IF_RackPrice`（$M/架，C–Q）、`IF_ScaleOutShare`、`IF_StoragePerGPU`（供 AI半導體 改接 `chip_bridge` In 頁抄錄值）；Interface P 節「非 NVIDIA 比例」`IF_NonNV_Out_`／`IF_NonNV_Hold_` × AMD／TPU／Trn／CS／OAI（相對 VR200，Assumed，C＝低、D＝基準、E＝高）。下游契約 v0.24 新增「權威歸屬」「證據送件」兩節。
  - v21.1 新增 10 個契約名稱，既有名稱值不變：NonNV 第 10 列（華為昇騰 910C／CloudMatrix 384）與第 11 列（Microsoft Maia 200）接入 Interface P 節第 379–382 列 `IF_NonNV_Out_`／`IF_NonNV_Hold_` × Ascend／Maia（Assumed）；Cap_In Q 節（第 344–348 列）與 L1 第 145–148 列的免費占比時間路徑 `L1_FreeShare_2026`／`_2030`（OpenAI 投資人資料預估 34%／6%，Interested-party）與情境列 `L1_RevGW_PQ_VR200_F2026`／`_F2030`（只把 1 − 免費占比換成預估年的值；不回流，`B4_Free` 0.46 不變）。下游契約 v0.25 新增第 8 節「AIM 讀者」。
  - v22.1（次版，下游契約 v0.28 不變；契約名稱無增刪）：Cap_In F 節 14 列的能力指數整表換成 Artificial Analysis Intelligence Index v5.0.2（新增 SRC_CAP_024–036，舊 SRC_CAP 11 筆改 Superseded 並保留原值；Kimi K3 的 Max 未列，維持空白）；新增 Cap_In **F2 節** Gemini 4 Argon／Carbon／Neon／Hydrogen 四列前緣比較候選（`B4_Mkt2*` 10 個名稱；SRC_CAP_037–040、SRC_PRC_078–092）與 Price_Frontier **A2 續表**（B 節前緣同時涵蓋 A、A2）。**Astra 層級前緣由 Claude Fable 5.1（有效 7.742）變為 Gemini 4 Neon（有效 2.352）**；Luna、Sol、Terra 前緣不變；OpenAI 四層級的名稱、牌價、組合、m、L、持有成本不變。細節見 `docs/reports/20261203_v22.1_AA_v5換版與Gemini4.md`。
  - v22.6（修補版，下游契約 v0.28 不變；契約名稱無增刪；**全部 `IF_`／`IFW_`／`IFC_`／`L1_` 數值 0 變動**）：只新增 DB_Evidence E583–E586（OpenAI 2026 Q3 實績、11 月營收落後內部目標、GPT-6.3 Astra；只並列、不改值）與 Decisions SL76-01。見 `docs/reports/20261212_v22.6修補版_OpenAI營收證據登錄.md`。
  - v22.5（次版，下游契約 v0.28 不變；契約名稱無增刪；**全部 `IF_`／`IFW_` 數值 0 變動**；`L1_` 只有 Epoch 外部對照列 5 個名稱變動）：SRC_MOD_055 改值 9.4e26（Epoch 資料集現值；原值留在備註欄）、承重輸入來源 2026-12-06 逐字補讀（SRC_HW_067–070 → 1 級）、vLLM 線索 E582（只登錄）、v22.4 文字待辦。見 `docs/reports/20261206_v22.5_承重來源補讀與Epoch改值.md`。
  - v22.4（修補版，下游契約 v0.28 不變；契約名稱無增刪；**全部 `IF_`／`IFW_`／`L1_` 數值 0 變動**）：Google 官方定價頁 2026-12-06 逐字讀取（SRC_PRC_078–089 → 1 級；E577 結案；Argon deprecated）、來源等級 G0-7a 回溯（備註寫明讀取方式的舊紀錄）、SL73-01 與 E576 文字更正。見 `docs/reports/20261206_v22.4修補版_等級回溯與官方頁複核.md`。
  - v22.3（修補版，下游契約 v0.28 不變；契約名稱無增刪；**全部 `IF_`／`IFW_`／`L1_` 數值 0 變動**）：來源等級規則 G0-7a 明文化（`docs/stage2_source_check_rules.md`）並套用到 SRC_PRC_078–080、093–098（1 → 2）與 SRC_CAP_025／026（2 → 3）；E573 撤回一個推論、Cap_In M51／M58／G282 文字更正；DB_Evidence E575–E577 月度補登。見 `docs/reports/20261205_v22.2修補版_來源等級與文字更正.md`。
  - v22.2（次版，下游契約 v0.28 不變；契約名稱無增刪）：Astra 層級牌價改取 GPT-6.2 Astra（8／0.40／40，原 GPT-6 Astra 10／1／50）、Sol 層級改名 GPT-6.2 Sol（價 2／0.10／10 不變）、能力指數 Astra 62、Sol 57（AA v5.0.2）；架構與成本側參數不變（無 6.2 證據，Assumed 沿用），因此 `IF_GMDefault_Astra` 轉負是「牌價換新、架構沿用舊」的結果，不是毛利判斷；`L1_M` 上升 +16.9% 屬機械性（`L1_M × IF_PxEffMix` 不變）。同版完成 v22.1 收尾（來源等級依 G0-7 改 2、過時說明改現況、Gov_Map GM477／GM478 類別更正）。見 `docs/reports/20261204_v22.2_GPT-6.2層級牌價.md`。
  - v22.0（主版，下游契約 v0.28）：GPT-6.1 Terra 成為第四個現行層級（計算索引 4；閱讀與網站依價格 Luna < Terra < Sol < Astra）。新增 Interface **R 節** Terra 契約名稱 `IF_*_Terra` 52 個、`IFW_*_Terra_*` 14 個（含 `IF_MixPaid_Terra`／`IF_MixFree_Terra`；口徑同對應節的 Luna／Sol／Astra 列，既有列不位移）與 L1 末端 `L1_CostDec_Terra_VR200`／`_GB300`、`L1_RevGW_Terra_VR200`（各含 `_Lo`／`_Hi`）；不建 `CAP_Px25_Terra*`、`L1_RLshare_Terra*`、`L1_PretrainFLOP_Terra*`。2026 付費組合 Luna 0.40／Sol 0.30／Astra 0.15／Terra 0.15（原 Sol 0.45），**三個 `IF_MixPaid_Luna／Sol／Astra` 不再合計 1**（四項合計 1）。`L1_M` 1.355 → 1.443 是有效牌價變便宜（`IF_PxEffMix` 1.943 → 1.825）造成的**機械性上升，不是變現改善**；`L1_RevGW_PQ_VR200` 49.5 → 51.8。2025 錨點不變（`L1_MFleet_Lo` 等少數經生產折減比讀到 2026 組合，+0.3%，待判斷）。細節見 `docs/reports/20261105_v22.0_Terra第四層級.md`。
- **`IF_Hdr*`（`IF_HdrGen`、`IF_HdrCost`、`IF_HdrTask`）、`DRV_*`、`CAL_*`、`TRN_*`、`TR_*`、`B4_*`、`B5_*`、`CTL_*`**：僅供本網站顯示（表頭、推導鏈、Calib 驗證表、Tech_Registry 唯讀表）、內部用或輸入控制，下游不得連結。
  `B4_*`（41 個；v5.34 加 `B4_Disc_Lo`／`B4_Disc_Hi`）與 `B5_*`（24 個；v5.9 新增、v5.10 加 `B5_PFloor`）是 Block 4、Block 5 的顯示或內部用名稱（Cap_In／Har_In 輸入、市場候選表、有效單價列、選定 harness 檔案等），**下游一律不得連結**，應改連 `IF_` 的 Block 4、5 輸出（Interface D、E 節）。

## 範圍原則（v22.1 補句）

- 三層只給基準與輸入區間，情境只留在個股。
- 非 OpenAI 模型只進 Cap_In F／F2 前緣比較，不另建層級。

## 變現率 m 的定義（Andy 2026-10-21，權威）

- **m ＝ 有效牌價的進一步打折程度**（收費業務 token 的有效牌價變現率）：實收單價 ÷ 有效牌價。有效牌價 ＝ 表列牌價 ×（1 − d），d＝預設折扣（`B4_Disc`，基準 20%，**為可調輸入，不得寫死**）。
- **m 只有收入面**（Andy 15:39、15:59）：m 跟營收有關，跟成本無關；免費服務與訓練研發算力不產生營收，計入管理費用，不進 m（14:37）。m 的證據只取收入面，不得經由成本鏈（推論支出 → 持有成本 → GW → token）反推。
- **影響 m 的變數（全部是收入面）**：API 實收價（含 Batch／Flex 折扣、優先處理溢價、快取輸入計價）、訂閱方案定價、企業折扣（承諾用量合約）、訂閱用戶的用量分布（重度與輕度用戶的人數與比例）；chat 端補列：訂閱方案用量上限／速率限制、年繳與月繳折扣、促銷與試用額度、區域定價、經雲端市集或合作夥伴的營收分成（毛額與淨額口徑）、退款與壞帳。
- **與 token 帳係數分開**：現行模型的 m 數字（`L1_MFleet` 0.460；14:45 試算的 0.740）以成本鏈推付費 token 再反推，＝ m ×（真實付費 token ÷ 模型推算付費 token），混有 token 帳誤差，不得當作 m 使用；token 帳誤差歸入數量 Q 側處理。
- **每 GW 營收一律以 P × Q 由基本定義計算**（Andy 15:59）：Q ＝ 付費服務 token（GW × 對外服務占比 ×（1 − 免費占比）× 實際利用率 × 生產折減 × 每 GW 付費產能）；P ＝ 層級表列牌價 ×（1 − d）× m × 價格路徑（g、L）。不得以「對 2025 的比例」推算新世代營收；2025 實際營收只作回測。
- 用語：$1.359／M（`CAP_Price25Mix`、`AL_PriceFleet25`）是「有效牌價」，不是表列牌價。
- **模型名稱（v18.0 起，Excel `20261021_Tokenomics_v18.0.xlsx`）**：收入面 m 為 `L1_M`（主口徑＝2026 Q2 年化；另有 `L1_M_2025`／`_2026Q1`／`_2026Q2`／`_FY2026`），分項 `L1_M_API`／`_Sub`／`_Seat`，單價 `L1_PxEff_2026`（有效）／`L1_PxList_2026`（表列）；VR200 每 GW 營收以 P × Q 計算為 `L1_RevGW_PQ_VR200`（`_FY`、`_Life` 為變體）；舊 `L1_MFleet` 等為 token 帳診斷（`L1_TokLedger`＝模型付費 token ÷ 需求面付費 token），不是 m。細節見下游契約 v0.20 與 Decisions SL52-01…06。
- **回本成本範圍（Andy 2026-10-21 14:55）**：只算與該 GW 算力相關的成本——付費服務、免費服務、訓練、研發所用算力的全部持有成本（多 GW 時同理）；算力以外的管理成本暫不計，與暫不計廣告營收同理。現行 2025 主口徑 `L1_LReqFleet_IdNoK`（＝0.756）只含推論、不含訓練研發，與此不一致，待改版；含訓練（SRC_DEM_006 12 $B）約 1.84。
- **定義由 Andy 給、Tokenomics 依定義取數（Andy 2026-10-22 04:41）**：Andy 原話「以後這些問題，我可能就會用我自己比較可以理解的方式去做定義……然後 tokenomics 就可以根據這個定義去拿取它裡面已經有的這些資料去做計算」。Tokenomics 是事實根據，只放基本資訊；特質化（公司特有）的內容另外處理。新增輸出前，先寫明定義（待解變數、固定量、觀測量），再取數。
- **營收拆解與 m×L 回本條件（Andy 2026-10-22 04:41）**：每 GW 模型商營收 ＝ P × Q；P ＝ m × L ×（1 − d）×（表列牌價）；Q ＝ 實際用於服務的算力（分世代機隊）× 每單位算力產出的 token（分高中低層級）。以已知營收與 Q 反推實際的 m×L，再與回本所需的 m×L 比較（2025：營收 130.7 億；2026：市場傳聞 360 億，Interested-party）。L 的讀法待 Andy 確認（10-22：預設沿用 10-18 定義＝壽命期價格係數，表列牌價另為一因子）。判讀重點是比值「實際 m×L ÷ 所需 m×L」的年度趨勢，不是單年絕對值（Andy 2026-10-22 04:51）；趨勢只在各年使用同一成本口徑時成立（固定倍數才會約掉），序列須按成本口徑分列。成本口徑（Andy 2026-10-22 05:01）：年度總算力成本＝當年平均上線 GW × Σ（世代占比 × 該世代每 GW 年持有成本）；外部揭露的算力支出只作對照。**計算一律先從 Tokenomics 取數**（Andy 2026-10-22 05:15）：就算 Tokenomics 的數字有錯，也能知道錯在哪；Tokenomics 沒有的才外找，先依 DB_Evidence 規則登錄進 Tokenomics 再使用。2025 推論＋訓練支出合計 204 億（SRC_DEM_004＋006）與「平均 GW × 每 GW 持有成本」（約 1 GW × 93.5 億）不一致，不作為算力成本，只作對照，待修正（Andy 05:15）。**分層（Andy 2026-10-22 05:19）**：Tokenomics 只提供每 GW（分世代、分層級）的持有成本、產能與牌價；公司層級的機隊規模（如 OpenAI 2026 平均上線 GW）、營收與 m×L 比值序列放在 company-models 各家模型，經 Interface 取用。
- **1 GW 模型商算力收支公式（Andy 2026-10-22 07:34；07:47 依預設補層級與世代）**：營收 ＝ P × Q；P ＝ 層級組合加權表列牌價 × m × L ×（1 − d）；Q ＝ 1 GW ×（1 − 訓練研發算力占比）×（1 − 免費算力占比）× 該世代、該層級組合的理論每 GW token 產能（`IF_TokGWPaidMix`）× 實際利用率 × 效率（生產折減）；成本 ＝ 持有 1 GW 的年成本（`IF_HoldEcon`，含資本回收，故 L 用折現版）。影響營收的變數：m、L、訓練占比、免費占比、利用率、效率，另加層級組合與硬體世代（層級組合對實收營收影響小，因單價與產能大致抵銷）。只用營收觀測時，這些變數只能辨認乘積＝「每上線 GW 營收」；判斷現況回本用「每上線 GW 營收 ÷ 每 GW 持有成本」，預測新 GW 才需拆開各變數。

## 執行（網站：唯讀呈現現行活頁簿；CLAUDE.md 修訂十一）

- Windows：雙擊 `run_local.bat`（第一次會自動建立 `.venv` 並安裝套件），瀏覽器開 http://localhost:8501 。
- 其他：`pip install -r requirements.txt`，然後 `streamlit run tokenomics.py`。
- Streamlit Community Cloud：主程式 `tokenomics.py`、分支 `master`、套件 `requirements.txt`。

網站顯示的每個數字都是 `model/CURRENT` 活頁簿中 LibreOffice 重算後存下的值；網站不計算、不改輸入。頁面：回本判讀（m、L、每 GW 營收 P×Q、持有成本、承重輸入、非 NVIDIA）、名稱查詢（任一具名範圍與 L1 全表）、Interface Block 1–5、Alloc、問答、證據登錄、治理。

## 靜態網站（GitHub Pages，公司內可開）

Streamlit 在公司網路連不到，因此另有一份**唯讀靜態版**，與 AI 投資地圖、Wattonomics 同站：
https://yinchenchang.github.io/company-models/tokenomics/ （company-models 的 gh-pages 分支 `tokenomics/` 子目錄）。

- 內容與 Streamlit 各頁相同，取數沿用 `app/common.py`、`app/views/*` 的同一批函式；只讀 `model/CURRENT` 活頁簿存下的值，不做任何計算、不可調整。
  表格 → 靜態表、圖 → inline SVG；選擇器（層級、成本情境、世代、任務、工作表）的每個組合預先產生，以頁內小段 JS 切換（無 JS 時顯示 Streamlit 的預設組合）。
- 每頁一個自含 HTML（CSS、JS inline，不載入任何外部資源）；刊頭列模型版本、Excel 檔名、master commit、建置日期。
- 頁名清單在 `app/nav.py`，Streamlit（`app/main.py`）與靜態網站共用，兩邊一致。

每次 Excel 換版（或 `app/` 改版）合併後，在 master 重建並發布：

```bash
python3 site/build_site.py                                   # → site/dist/（約 10 秒；不進版控）
python -m pytest tests/site                                  # 頁面齊全、頁名、抽樣數字＝Excel、無外部資源；瀏覽器檢查（約 30 秒）
python3 site/check_site_playwright.py                        # 選用：截圖到 site/screenshots/（1280／390 px）
bash site/publish_to_company_models_pages.sh                 # dry run：列出 gh-pages 上會變動的檔案，不 commit、不 push
bash site/publish_to_company_models_pages.sh --push          # 發布（需 Andy 明確指示；Project Instructions 第 6 條）
```

**2026-12-16 起 `tokenomics/index.html` 不由本程式發布**：它是 Tokenomics 閱讀頁，由 company-models 的 `tools/nomics_pages/` 產生與發布（讀本 repo 的 `data/results/names_snapshot_v22_6.json` 副本）；發布程式保留 gh-pages 上現有的那一份，只更新其餘頁面。

發布程式在最新 `origin/gh-pages` 上追加一個 commit，只新增或取代 `tokenomics/`（有其他目錄變動即停止），一般 push、不 force；
company-models 的位置預設為同層的 `../company-models`（或環境變數 `COMPANY_MODELS`、選項 `--company-models`）。
**注意**：company-models 的 `markets/invest_map/publish_pages.sh` 會以全新歷史 force 覆寫整個 gh-pages；它會把現有的 `tokenomics/` 原樣帶過來（含閱讀頁）。萬一 gh-pages 上的 `tokenomics/` 不見了：先跑本發布程式補回其餘頁面，再到 company-models 跑 `tools/nomics_pages/publish_nomics_pages.sh` 補回 `tokenomics/index.html`（本程式不發布首頁）。

### 趨勢帶（首頁開頭的 5 張趨勢圖）

> 2026-12-16：帶趨勢帶的首頁（`site/dist/index.html`）已不上網站，網站首頁改為 company-models `tools/nomics_pages/` 的閱讀頁。下面的程式與測試仍在本 repo、仍可建置；company-models 的 `tools/trend_charts/` 與 `docs/plan/nomics趨勢圖規格.md` 已自該 repo 移除（在其 git 歷史），本節提到它們的地方是當時的紀錄，`site/` 的三個副本現在是僅存的一份。

規格在 company-models `docs/plan/nomics趨勢圖規格.md`（v1.1，2026-12-04），同時適用同 repo `docs/plan/高不確定性預估工作原則.md`：
實績與本庫基準分開畫，證據到哪，線畫到哪。首頁（回本判讀）標題下方、既有內容之前有一條趨勢帶；其他十頁沒有。

固定規格（Andy 2026-12-04）：圖是給人看的，易讀第一，重點是趨勢；**一張圖一列**、寬度同首頁內容欄，不並列；每張圖的文字是「摘要」（≤120 字，白話：看什麼、走勢如何、最重要的一個限制，不放儲存格位址），口徑、來源與限制放「圖說」，網頁上折疊在「詳細說明與限制」；缺資料自行搜尋補齊，放 `trend/data/`。

| 檔 | 用途 |
|---|---|
| `trend/build_trend.py` | 讀 `model/CURRENT` 的基準活頁簿、`trend/seed_actuals.csv` 與 `trend/data/` → 寫趨勢活頁簿與 `trend/CURRENT`；`--verify` 逐點對回 |
| `trend/seed_actuals.csv` | 不在基準活頁簿裡的點（目前只有 T1 的 2026 回本比值），每列寫明檔名與儲存格 |
| `trend/data/` | 外部原始資料（GetDeploying GPU 租價週資料、OpenAI 官方牌價、公司揭露的 token 量）；來源、授權、讀取日見該資料夾 README。**不寫進基準活頁簿** |
| `trend/<日期>_Tokenomics_Trend_v<基準版號>-t<序號>.xlsx` | 趨勢活頁簿：`Trend_Charts`（每張圖一列，含摘要與圖說）與 `Trend`（圖上每一點一列，含性質、標記、軸、畫法、標籤、來源）。不含公式，**不是基準**；`trend/` 只留現行一份 |
| `site/trend_svg.py`、`site/trend_xlsx.py`、`site/check_trend.py` | company-models `tools/trend_charts/` 的副本，**權威版在那裡，不得在本 repo 修改**（`tests/site/test_trend.py` 比對 sha256） |

現行五張圖：

| 圖 | 畫法 | 資料 |
|---|---|---|
| T1 回本比值（A） | 線＋區間；四個基準點標數字；不畫 m | 基準活頁簿 `L1_PayRatio25`；OpenAI 個股模型 PxQ 頁（種子檔） |
| T2 OpenAI token 牌價（I） | 月頻線圖：每月取月底有效的官方牌價，以參考請求權重（`B4_ISL`、`B4_OSL` 的 Sol 欄與 `B4_CacheHit`）合成單價；主力、最高階兩條線；來源等級 1＝實心、等級 2＝空心；基準 g 只延伸一年（虛線＋區間） | `trend/data/token_list_prices.csv`；Cap_In 第 226、261 列 |
| T3 GPU 隨需租價（I） | 一年、月頻：H100／H200／B200／B300 各一條三個月移動平均線（月平均寫在各點備註與活頁簿 README 頁）；性質「參照」、標記 Derived；同機型的 Verda 官方牌價（單一供應商）不入圖，只在圖說列值 | `trend/data/getdeploying_gpu_weekly_ondemand.csv`（GetDeploying, GPU rental price history, https://getdeploying.com/gpus, CC BY 4.0）；SRC_PRC_058–061 |
| T4 各世代每百萬 token 算力成本（P） | 對數線圖＋低／高成本色帶；首尾世代標數字 | `IF_CostDec_<層級>`、Cap_In 第 300 列 |
| T5 公開揭露的 token 用量（P） | 對數線圖，三條線都換成「兆 token／月」（每分鐘處理量 × 43,830 分鐘 ÷ 1,000）；全部空心點（公司自揭）；不同口徑不連線 | `trend/data/token_volume_disclosures.csv`；SRC_DEM_010、011 |

- 每一點的來源欄逐點寫明：基準活頁簿的具名範圍或儲存格；SRC_* 證據列；T1 的 OpenAI 個股模型儲存格；或 `trend/data/` 的檔名、列號與網址。不估計、不內插。
- **T1 的例外**：2026 回本比值是公司層級的數字，依分層不放在 Tokenomics 基準，所以從 `company-models openai/dist/` 現行的「OpenAI收支模型」xlsx 抄進種子檔，屬展示層並列，不寫進基準活頁簿。OpenAI 個股模型換版時更新種子檔的檔名與值，並用 `--openai-xlsx` 對回原檔。
- 程式裡的計算只有四種，點都在備註寫算式，`--verify` 以另一段程式由原始檔重算：T2 參考請求單價與「基準 g 延伸」、T3 月平均與三個月移動平均、T5 單位換算。T3 的算法：月平均＝該月各週 `provider_median_price` 的平均（週以週一日期歸月）；三個月移動平均＝當月與前兩個月月平均的平均，前兩個月不出點。
- 摘要、讀數、圖說裡的數字都由 `build_trend.py` 從 Trend 表的點或基準活頁簿的格格式化寫入（`trend_svg.fmt`）；摘要超過 120 字時產生程式直接停。
- 網站規則不變：網站不做任何計算，趨勢帶的每個數字都在趨勢活頁簿。趨勢圖不改基準活頁簿，也不升基準版號；`trend/data/` 的外部資料要不要登錄為 SRC，由每月證據更新決定。

更新流程（每月證據更新後，以及每次基準升版的同一輪）：

```bash
python3 trend/build_trend.py --serial N --openai-xlsx ../company-models/openai/dist/<現行 OpenAI收支模型>.xlsx   # 重產（N＝同一基準版號下的序號）
python3 site/check_trend.py trend/$(cat trend/CURRENT) --json /tmp/trend_check.json                   # 必須 0 ERROR
python3 trend/build_trend.py --verify --openai-xlsx ../company-models/openai/dist/<同上>.xlsx          # 逐點對回，結束碼 0
python3 site/build_site.py && python -m pytest tests/site                                              # 重建網站並檢查
```

每月要補的資料：T3 把 GetDeploying 新的週資料接在 csv 後面（整月到齊才會多一個月）；T2 有新模型或調價時在 `token_list_prices.csv` 加一列；T5 每季法說後在 `token_volume_disclosures.csv` 加一列。每筆都要實際打開來源讀到。舊的趨勢活頁簿以 `git rm` 移除，`trend/` 只留現行一份。
`資料至`超過 4 個月的圖卡會自動顯示「已 N 個月未更新」。發布前由未參與製作的代理逐點核對圖上數字與來源。

匯出 SRC_／Interface CSV 並檢查 GOV_Errors（以 LibreOffice 重算 `model/CURRENT`）：`python3 tools/export_csv.py --out data/export`。

## 測試

```bash
sudo apt-get install -y libreoffice-calc      # 重算用
pip install -r requirements-dev.txt
python -m pytest tests/calc                    # 文字資料庫計算檢查，約 7 分鐘，不需要 LibreOffice；CI（calc.yml）在每個 PR 與 master 的 push 執行
python -m pytest tests/parity                  # 全套約 60 分鐘；超過 2 分鐘請背景執行；CI（parity.yml）自 2026-12-16 起只在 model/、builder/、legacy/、tests/parity/、tools/ 變動時、每週一次或手動觸發時執行
python -m pytest tests/app                     # 網站：各頁渲染＋全部具名範圍與 LibreOffice 重算逐格相同（約 1 分鐘）
```

數值檢查在本機執行，通過即可合併；CI（`.github/workflows/parity.yml`：單一 parity job＋governance）供事後對照，不阻擋合併。
