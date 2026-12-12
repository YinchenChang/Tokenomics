# P4-A 下游名稱盤點：Tokenomics 改文字資料庫還差多少

- 產出日期：2026-12-12；唯讀盤點，沒有改任何 repo 檔、沒有 commit、沒有上網。
- 依據：Tokenomics `54698f4`（活頁簿 `model/20261212_Tokenomics_v22.6.xlsx`，openpyxl 讀公式與具名範圍，不重算）；company-models `7bb498c2`。兩份都是 /home/claude/w-inv-tk、/home/claude/w-inv-cm 的新 clone。
- 適用「高不確定性預估工作原則」：下文把**查到的**（程式直接數出來的）與**沒查到／推論的**分開寫；每個計數都寫明怎麼數的。分析程式放在 `/home/claude/p0/p4a/`（scan2.py、tklink.py、deps.py、final.py、sheets.py、order2.py、plan2.py），可重跑。

## 摘要

- 下游實際在讀的 Tokenomics 名稱：**259 個**（IF_ 147、L1_ 84、SRC_ 15、IFW_ 4、IFC_ 4、RNG_ 5）。其中 153 個出現在現行快照，其餘 106 個是 openai／anthropic／zhipu 三個 `builder/tk_link.py` 直接開活頁簿讀的（不經 JSON 快照），或其他程式直接寫名稱。
- 覆蓋率（嚴格定義，見第 3 節）：(a) 已可由文字資料庫直接產生 **0 個**；(b) 只差一層彙總 **91 個**（程式／設定檔引用加總 633）；(c) 還依賴未搬的公式頁 **168 個**（引用加總 599）。
- 為什麼 (a) 是 0：下游名稱全部落在 Interface、L1、SRC_*、Alloc 這幾頁，這幾頁都還沒搬。`data/names/*.csv` 已把 11 個下游名稱接到模組結果（IF_TokGW_*、IF_ProgGWyr_*、IF_TrainCost_*、IF_RDMult、IF_TrainGenDefault），但仍缺 Interface 那層的展開（15 欄＝5 世代×3 成本情境；IF_TrainCost 另乘 Unit_Cost 的每 GPU 小時成本；Perf 模組只有 4 世代、缺 Rubin Ultra），所以歸 (b) 或 (c)。
- 卡最多名稱的未搬頁（c 類名稱中有幾個依賴它）：Tech_Registry 122、Perf（Rubin Ultra 4 欄）100、Calib 97、Cap_In 88、Interface 77（L1 名稱經 Interface）、Alloc 63、Price_Frontier 62。
- 依建議順序搬（第 5 節），第 0 批（只搬輸入頁的輸入值，Interface／L1 只做名稱對應）就能讓 103 個名稱可由文字資料庫產生；到第 7 批（Alloc）累計 230 個；剩下 29 個是生產折減鏡像組（_Prod）與治理欄（IFC_、RNG_StaleFlag、Gov_Map／SRC_Index）。
- 一個結構問題：以「一頁一個模組」來搬，Alloc、Cap_In、Checks、Price_Frontier、Theory_Rev、Theory_Rev_Prod 六頁在頁的層次互相引用（形成循環），而文字資料庫規格 v0.2 第 7.4 節禁止模組之間循環引用。逐列檢查後，循環可以拆開：Cap_In 的公式格分成「被 Price_Frontier 讀、不回讀 Alloc」的 A 段（183 格）與「讀 Alloc」的 B 段（77 格）即可。Interface 與 L1 也被計算頁回讀（例：Alloc、Amortize、Fleet_1GW、Theory_Rev 讀 IF_ 名稱），所以 Interface 不能當最後一層的「彙總模組」，要改成名稱對應（data/names），各計算模組直接互相引用。

## 1. 下游實際讀哪些名稱

### 1.1 快照檔與產生工具（查到的）

- 怎麼找快照：掃 company-models 全部 git 檔中的 JSON，凡是頂層有 `source`（含 Tokenomics 字樣）與 `items` 兩欄者，認定為 Tokenomics 名稱快照；另加 minimax 的舊格式（頂層 `names`）。結果：共 83 個（`items` 格式），其中 `_待刪除/` 之外的現行檔 68 個；minimax 另有 3 個舊格式檔（v5.24、v19.0、v22.0，`tokenomics_snapshot_CURRENT` 指 v22.0）。
- 現行快照的版本分布：v22.0 43 個、v21.10 7 個、v22.5 7 個、v19.0 3 個、v21.7 2 個、v18.0 1 個、v21.8 1 個、v21.4 1 個、v22.3 1 個、未記 1 個、v21.9 1 個。也就是說多數下游停在 v22.0，沒有任何快照是 v22.6。
- 現行快照所在目錄（頂層）：software_ai 38、microsoft 4、wattonomics 4、oracle 3、siliconomics 3、alphabet 2、amazon 2、coreweave 2、markets 2、nebius 2、spacex 2、whitefiber 2、cbrs 1、meta 1。
- 產生工具：
  - `tools/tokenomics/import_tokenomics.py`（共用，371 行）：讀名稱清單 `data/tokenomics_names.txt` 或 `data/tk_names.txt`，只接受 IF_（不含 IF_Hdr*）、IFW_、IFC_、L1_、SRC_（狀態須 Active）。67 個現行快照的 `source` 欄位組合與它的輸出相同（commit、current、extractedAt、file、generations、note、optional、recalculated、repo、version）。
  - 快照內容不只具名範圍那一格：Interface 名稱依 IF_HdrGen／IF_HdrCost 拆成 {世代: {低成本, 基準, 高成本}}，並帶 A、B 欄（標籤、單位）；L1 名稱另帶 E／F（低／高）、G（單位）、H（區間定義）；SRC_ 名稱另帶同列紀錄（指標、低、高、單位、口徑、日期、出處、來源等級、狀態）；IFC_ 存成 {IF_ 名稱: 值}。文字資料庫產生快照時這些附帶欄也要有。
  - `minimax/scripts/tk_snapshot.py`：minimax 自己的舊格式快照。
  - **不經快照、直接開活頁簿**：`openai/builder/tk_link.py`、`anthropic/builder/tk_link.py`、`zhipu/builder/tk_link.py` 以 openpyxl 開 Tokenomics `model/CURRENT` 逐名讀值，寫進各自 Excel 的 TK_Link 頁。它們用正規式（例 `IF_TokGW_(Luna|Sol|Astra)`）與 f 字串組名稱，所以單純全文搜尋會漏。本盤點用靜態方式展開這三檔頂層常數（openai 91、anthropic 106、zhipu 77 個名稱）。openai 列了 `IF_PxEffMix_Lo／_Hi` 兩個 v22.6 沒有的名稱（tk_link 的設計是缺名留空、標 PENDING）；openai 與 zhipu 還讀了契約外的 `RNG_` 名稱（RNG_StaleFlag、RNG_IF_AllocQ1_Lo／Hi、RNG_IF_AllocRDGW_Lo／Hi）。
  - 另有 `siliconomics/tools/export_snapshot.py`、`wattonomics/tools/export_snapshot.py`：那是 Siliconomics／Wattonomics 自己的快照，不是 Tokenomics 的。

### 1.2 怎麼數「實際被讀取」

1. 名稱範圍：v22.6 活頁簿的 2,027 個具名範圍；只看下游契約允許前綴 IF_／IFW_／IFC_／L1_／SRC_，加上 tk_link 實際讀的 RNG_。下游自己也有 L1_、SRC_ 名稱（例 SRC_OAI_*），只要不是 v22.6 的名稱就不算。
2. 掃描範圍（依 Tokenomics CLAUDE.md 4a-ter：company-models 全部非快照檔，含 `markets/`）：.py、.js、.sh、.gs、.yaml、.yml、非快照 .json、.csv、.txt、.md、.html。xlsx、png、pdf 等二進位檔沒掃。`_待刪除/` 內的檔與 `legacy*` 目錄另記，不算「現行讀取」。
3. 「程式／設定檔讀取」＝現行 .py／.js／.sh／.yaml／.yml，加上不在 docs／reports 之下的 .json／.csv，加上 tk_link 展開的名稱。名稱清單 .txt 另計。
4. 「被幾個檔引用」＝符合第 3 點的不同檔案數；「快照檔數」＝含該名稱的現行快照數。兩者分開列。

### 1.3 結果

- 被讀取的名稱 259 個：至少一個程式／設定檔直接寫出名稱的 192 個；只出現在名稱清單＋快照、沒有程式直接寫出名稱的 67 個。
- **沒有「只出現在快照」的名稱**：153 個快照名稱全部也在某個名稱清單（tokenomics_names.txt／tk_names.txt）裡。上面那 67 個雖然沒有程式直接寫出名稱，但有 38 個建置程式（多數在 software_ai/）用 f 字串組名（例 `f"IF_PriceFresh_{…}"` 出現在 13 個檔）去讀快照，所以它們很可能也被讀，只是本盤點無法逐一證實（列在第 6 節）。
- 只出現在 md／html 文件、沒有任何程式或快照讀的 v22.6 名稱，另有 192 個（文件、`_待刪除/`、legacy 目錄內），不算下游依賴。
- 被最多程式／設定檔引用的前 15 名：

| 名稱 | 程式／設定檔 | 現行快照 | 覆蓋類別 |
|---|---|---|---|
| IF_CapexIT | 84 | 29 | b |
| IF_HoldEcon | 80 | 23 | b |
| IF_CapexFacility | 52 | 29 | b |
| IF_FacilityGW | 47 | 24 | b |
| IF_CapexTotal | 46 | 29 | b |
| IF_TaskTokFresh | 44 | 35 | c |
| IF_TaskTokCached | 41 | 35 | c |
| IF_TaskTokDec | 41 | 35 | c |
| IF_GPUsPerGW | 36 | 28 | b |
| IF_OpexGW | 27 | 20 | b |
| IF_Util | 23 | 20 | b |
| IF_GPUhrEcon | 21 | 20 | b |
| IF_DeprLifeIT | 20 | 20 | b |
| IF_PriceRef_Sol | 19 | 20 | c |
| IF_TaskTokMult | 17 | 37 | c |

完整清單（每個名稱的讀取方式與檔數）併在第 2 節的大表。

## 2. 名稱 → 所在頁 → 依賴的頁

- 做法：把 v22.6 每個公式格（60,502 格）的引用解析成「被引用的格」：含跨頁位址、本頁位址、整欄整列、公式內的具名範圍（再展開成它指向的格）。範圍引用（例 `INDEX(Perf!$C$98:$V$98, …)`）一律當成依賴整個範圍，這是保守的寫法：INDEX 實際只取其中一格，但取哪一格由另一格的值決定，靜態看不出來。活頁簿裡沒有 INDIRECT／OFFSET，所以沒有看不見的引用。
- 「依賴的頁」＝從名稱所指的格往上遞迴，直到常數格（輸入值）為止，經過的所有頁（不含名稱本身所在頁）。L1 名稱另加 B、E、F、G、H 欄（快照會帶走低／高與區間定義），所以 L1 的依賴會比只看 D 欄多。
- 欄位：「讀取」＝程式／名稱清單；「程式檔」「快照」＝第 1.2 節的兩種檔數；「類別」見第 3 節；「尚未搬的公式頁」＝往上遞迴、遇到已搬的格就停時，還碰到的未搬公式頁（不含本頁）；「尚需的輸入頁」＝同樣遞迴時碰到、尚未搬進 CSV 的常數格所在頁。

| 名稱 | 讀取 | 程式檔 | 快照 | 所在格 | 依賴的頁（遞迴到輸入頁） | 類別 | 尚未搬的公式頁 | 尚需的輸入頁 |
|---|---|---|---|---|---|---|---|---|
| IFC_Conf | 程式 | 4 | 15 | Interface!$R$6:$R$461 | Alloc_In、Arch、Calib、Cap_In、DC_Cost、Gov_Map、Har_In、Inputs、NonNV、Perf、Price_Frontier、SRC_Cap、SRC_DC、SRC_Demand、SRC_HW、SRC_Harness、SRC_Index、SRC_Model、SRC_Perf、SRC_Price、Sens_Train、Sensitivity、Serving、Spec_Rack、Tech_Registry、Unit_Cost、Workload | c | Calib、Cap_In、Gov_Map、Inputs、Perf、Price_Frontier、SRC_Index、Tech_Registry | Alloc_In、Calib、Cap_In、Gov_Map、Har_In、Inputs、Interface、NonNV、Perf、SRC_Cap、SRC_DC、SRC_Demand、SRC_HW、SRC_Harness、SRC_Index、SRC_Model、SRC_Perf、SRC_Price、Sens_Train、Sensitivity、Tech_Registry、Unit_Cost、Workload |
| IFC_Layer | 程式 | 1 | 1 | Interface!$T$6:$T$461 | （無；常數格） | b | — | Interface |
| IFC_Updated | 程式 | 1 | 0 | Interface!$U$6:$U$461 | Gov_Map、SRC_Cap、SRC_DC、SRC_Demand、SRC_HW、SRC_Harness、SRC_Index、SRC_Model、SRC_Perf、SRC_Price | c | Gov_Map、SRC_Index | Gov_Map、Interface、SRC_Cap、SRC_DC、SRC_Demand、SRC_HW、SRC_Harness、SRC_Index、SRC_Model、SRC_Perf、SRC_Price |
| IFC_Use | 程式 | 2 | 35 | Interface!$S$6:$S$461 | Alloc_In、Arch、Calib、Cap_In、DC_Cost、Gov_Map、Har_In、Inputs、NonNV、Perf、Price_Frontier、SRC_Cap、SRC_DC、SRC_Demand、SRC_HW、SRC_Harness、SRC_Index、SRC_Model、SRC_Perf、SRC_Price、Sens_Train、Sensitivity、Serving、Spec_Rack、Tech_Registry、Unit_Cost、Workload | c | Calib、Cap_In、Gov_Map、Inputs、Perf、Price_Frontier、SRC_Index、Tech_Registry | Alloc_In、Calib、Cap_In、Gov_Map、Har_In、Inputs、Interface、NonNV、Perf、SRC_Cap、SRC_DC、SRC_Demand、SRC_HW、SRC_Harness、SRC_Index、SRC_Model、SRC_Perf、SRC_Price、Sens_Train、Sensitivity、Tech_Registry、Unit_Cost、Workload |
| IFW_RevGWFleet_100 | 清單＋快照 | 0 | 20 | Interface!$C$248:$Q$248 | Arch、Calib、Cap_In、DC_Cost、Fleet_1GW、Inputs、Perf、Price_Frontier、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Unit_Cost | c | Calib、Cap_In、Fleet_1GW、Perf、Price_Frontier、Tech_Registry、Theory_Rev | Calib、Cap_In、Fleet_1GW、Inputs、Perf、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| IFW_RevGWFleet_Life | 清單＋快照 | 0 | 20 | Interface!$C$251:$Q$251 | Arch、Calib、Cap_In、DC_Cost、Fleet_1GW、Fleet_1GW_Prod、Inputs、Interface_Prod、Perf、Perf_Prod、Price_Frontier、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Theory_Rev_Prod、Unit_Cost | c | Calib、Cap_In、Fleet_1GW、Fleet_1GW_Prod、Interface_Prod、Perf、Perf_Prod、Price_Frontier、Tech_Registry、Theory_Rev_Prod | Calib、Cap_In、Fleet_1GW、Inputs、Perf、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| IFW_RevGWFleet_Prod | 清單＋快照 | 0 | 20 | Interface!$C$250:$Q$250 | Arch、Calib、Cap_In、DC_Cost、Fleet_1GW、Fleet_1GW_Prod、Inputs、Interface_Prod、Perf、Perf_Prod、Price_Frontier、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Theory_Rev_Prod、Unit_Cost | c | Calib、Cap_In、Fleet_1GW、Fleet_1GW_Prod、Interface_Prod、Perf、Perf_Prod、Price_Frontier、Tech_Registry、Theory_Rev_Prod | Calib、Cap_In、Fleet_1GW、Inputs、Perf、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| IFW_RevGWFleet_Util | 程式 | 2 | 20 | Interface!$C$249:$Q$249 | Arch、Calib、Cap_In、DC_Cost、Fleet_1GW、Inputs、Perf、Price_Frontier、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Unit_Cost | c | Calib、Cap_In、Fleet_1GW、Perf、Price_Frontier、Tech_Registry、Theory_Rev | Calib、Cap_In、Fleet_1GW、Inputs、Perf、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| IF_AllocDemand | 程式 | 7 | 0 | Interface!$C$200 | Alloc、Alloc_In、SRC_Demand | c | Alloc | Alloc_In、SRC_Demand |
| IF_AllocImpliedNk | 程式 | 5 | 0 | Interface!$C$201 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Perf、Perf_Batch、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Train_In、Training、Unit_Cost | c | Alloc、Calib、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| IF_AllocQ1 | 程式 | 6 | 0 | Interface!$C$195 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Perf、Perf_Batch、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Train_In、Training、Unit_Cost | c | Alloc、Calib、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| IF_AllocQ1_R2 | 程式 | 3 | 0 | Interface!$C$196 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Perf、Perf_Batch、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Train_In、Training、Unit_Cost | c | Alloc、Calib、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| IF_AllocQ2 | 程式 | 4 | 0 | Interface!$C$197 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Perf、Perf_Batch、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Train_In、Training、Unit_Cost | c | Alloc、Calib、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| IF_AllocRDGW | 程式 | 13 | 0 | Interface!$C$199 | Alloc、Alloc_In、Arch、Calib、DC_Cost、Inputs、Perf_Batch、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Train_In、Training、Unit_Cost | c | Alloc | Alloc、Alloc_In、Unit_Cost |
| IF_AllocServeGW | 程式 | 5 | 0 | Interface!$C$198 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Perf、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| IF_AvgDraw | 程式 | 1 | 20 | Interface!$C$222:$Q$222 | DC_Cost、Inputs | b | — | — |
| IF_CapexFacility | 程式 | 52 | 29 | Interface!$C$10:$Q$10 | DC_Cost、Inputs | b | — | Inputs |
| IF_CapexIT | 程式 | 84 | 29 | Interface!$C$9:$Q$9 | DC_Cost、Inputs、SRC_DC、SRC_HW、Spec_Rack | b | — | Inputs |
| IF_CapexTotal | 程式 | 46 | 29 | Interface!$C$11:$Q$11 | DC_Cost、Inputs、SRC_DC、SRC_HW、Spec_Rack | b | — | Inputs |
| IF_CostCache_Astra | 程式 | 1 | 0 | Interface!$C$44:$Q$44 | Arch、DC_Cost、Inputs、Perf、SRC_DC、SRC_HW、SRC_Model、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Perf、Tech_Registry、Unit_Cost | Perf、Tech_Registry、Unit_Cost |
| IF_CostCache_Luna | 程式 | 1 | 0 | Interface!$C$24:$Q$24 | Arch、DC_Cost、Inputs、Perf、SRC_DC、SRC_HW、SRC_Model、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Perf、Tech_Registry、Unit_Cost | Perf、Tech_Registry、Unit_Cost |
| IF_CostCache_Sol | 程式 | 1 | 0 | Interface!$C$34:$Q$34 | Arch、DC_Cost、Inputs、Perf、SRC_DC、SRC_HW、SRC_Model、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Perf、Tech_Registry、Unit_Cost | Perf、Tech_Registry、Unit_Cost |
| IF_CostDec_Astra | 程式 | 1 | 0 | Interface!$C$45:$Q$45 | Arch、Calib、Cap_In、DC_Cost、Inputs、Perf、SRC_DC、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Calib、Perf、Tech_Registry、Unit_Cost | Calib、Cap_In、Perf、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| IF_CostDec_Luna | 程式 | 1 | 0 | Interface!$C$25:$Q$25 | Arch、Calib、Cap_In、DC_Cost、Inputs、Perf、SRC_DC、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Calib、Perf、Tech_Registry、Unit_Cost | Calib、Cap_In、Perf、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| IF_CostDec_Sol | 程式 | 1 | 0 | Interface!$C$35:$Q$35 | Arch、Calib、Cap_In、DC_Cost、Inputs、Perf、SRC_DC、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Calib、Perf、Tech_Registry、Unit_Cost | Calib、Cap_In、Perf、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| IF_CostPre_Astra | 程式 | 1 | 0 | Interface!$C$43:$Q$43 | Arch、Calib、DC_Cost、Inputs、Perf、SRC_DC、SRC_HW、SRC_Model、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Calib、Perf、Tech_Registry、Unit_Cost | Calib、Perf、SRC_HW、Tech_Registry、Unit_Cost |
| IF_CostPre_Luna | 程式 | 1 | 0 | Interface!$C$23:$Q$23 | Arch、Calib、DC_Cost、Inputs、Perf、SRC_DC、SRC_HW、SRC_Model、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Calib、Perf、Tech_Registry、Unit_Cost | Calib、Perf、SRC_HW、Tech_Registry、Unit_Cost |
| IF_CostPre_Sol | 程式 | 1 | 0 | Interface!$C$33:$Q$33 | Arch、Calib、DC_Cost、Inputs、Perf、SRC_DC、SRC_HW、SRC_Model、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Calib、Perf、Tech_Registry、Unit_Cost | Calib、Perf、SRC_HW、Tech_Registry、Unit_Cost |
| IF_CostSuccVR_Astra | 清單＋快照 | 0 | 12 | Interface!$C$178:$G$178 | Arch、Cache_Store、Calib、Cap_In、DC_Cost、Har_In、Harness、Inputs、Perf、SRC_DC、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost、Workload | c | Cache_Store、Calib、Har_In、Harness、Perf、Tech_Registry、Unit_Cost、Workload | Cache_Store、Calib、Cap_In、Har_In、Perf、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost、Workload |
| IF_CostSuccVR_Luna | 清單＋快照 | 0 | 12 | Interface!$C$164:$G$164 | Arch、Cache_Store、Calib、Cap_In、DC_Cost、Har_In、Harness、Inputs、Perf、SRC_DC、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost、Workload | c | Cache_Store、Calib、Har_In、Harness、Perf、Tech_Registry、Unit_Cost、Workload | Cache_Store、Calib、Cap_In、Har_In、Perf、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost、Workload |
| IF_CostSuccVR_Sol | 清單＋快照 | 0 | 12 | Interface!$C$171:$G$171 | Arch、Cache_Store、Calib、Cap_In、DC_Cost、Har_In、Harness、Inputs、Perf、SRC_DC、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost、Workload | c | Cache_Store、Calib、Har_In、Harness、Perf、Tech_Registry、Unit_Cost、Workload | Cache_Store、Calib、Cap_In、Har_In、Perf、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost、Workload |
| IF_CostSuccVR_Terra | 清單＋快照 | 0 | 12 | Interface!$C$427:$G$427 | Arch、Cache_Store、Calib、Cap_In、DC_Cost、Har_In、Harness、Inputs、Perf、SRC_DC、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost、Workload | c | Cache_Store、Calib、Har_In、Harness、Perf、Tech_Registry、Unit_Cost、Workload | Cache_Store、Calib、Cap_In、Har_In、Perf、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost、Workload |
| IF_DeprFac | 程式 | 4 | 20 | Interface!$C$221:$Q$221 | DC_Cost、Inputs | b | — | Inputs |
| IF_DeprIT | 程式 | 6 | 20 | Interface!$C$220:$Q$220 | DC_Cost、Inputs、SRC_DC、SRC_HW、Spec_Rack | b | — | Inputs |
| IF_DeprLifeIT | 程式 | 20 | 20 | Interface!$C$219:$Q$219 | DC_Cost、Inputs、SRC_DC | b | — | — |
| IF_Disc | 程式 | 2 | 31 | Interface!$C$347 | Cap_In | b | — | Cap_In |
| IF_FacilityGW | 程式 | 47 | 24 | Interface!$C$8:$Q$8 | DC_Cost、Inputs | b | — | Inputs |
| IF_FleetProdRatio_VR200 | 程式 | 3 | 0 | Interface!$C$356 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Fleet_1GW、Fleet_1GW_Prod、Inputs、Interface_Prod、L1、Perf、Perf_Prod、Price_Frontier、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Theory_Rev_Prod、Unit_Cost | c | Alloc、Calib、Cap_In、Fleet_1GW、Fleet_1GW_Prod、Interface_Prod、L1、Perf、Perf_Prod、Price_Frontier、Tech_Registry、Theory_Rev、Theory_Rev_Prod | Alloc、Alloc_In、Calib、Cap_In、Fleet_1GW、Inputs、Perf、SRC_Demand、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| IF_FreeShare | 程式 | 3 | 1 | Interface!$C$149 | Cap_In | b | — | Cap_In |
| IF_FrontRef_Astra | 程式 | 3 | 0 | Interface!$C$127 | Cap_In、Price_Frontier、SRC_Cap、SRC_Price、Serving | c | Cap_In、Price_Frontier | Cap_In、Price_Frontier、SRC_Cap、SRC_Price |
| IF_FrontRef_Luna | 程式 | 3 | 0 | Interface!$C$91 | Cap_In、Price_Frontier、SRC_Cap、SRC_Price、Serving | c | Cap_In、Price_Frontier | Cap_In、Price_Frontier、SRC_Cap、SRC_Price |
| IF_FrontRef_Sol | 程式 | 3 | 0 | Interface!$C$109 | Cap_In、Price_Frontier、SRC_Cap、SRC_Price、Serving | c | Cap_In、Price_Frontier | Cap_In、Price_Frontier、SRC_Cap、SRC_Price |
| IF_FullCostDefault_Astra | 程式 | 3 | 12 | Interface!$C$136:$Q$136 | Amortize、Arch、Cache_Store、Calib、Cap_In、DC_Cost、Fleet_1GW、Inputs、Perf、Perf_Batch、SRC_DC、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Train_In、Training、Unit_Cost | c | Amortize、Cache_Store、Calib、Fleet_1GW、Perf、Tech_Registry、Theory_Rev、Unit_Cost | Amortize、Cache_Store、Calib、Cap_In、Fleet_1GW、Inputs、Perf、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| IF_FullCostDefault_Luna | 程式 | 5 | 32 | Interface!$C$100:$Q$100 | Amortize、Arch、Cache_Store、Calib、Cap_In、DC_Cost、Fleet_1GW、Inputs、Perf、Perf_Batch、SRC_DC、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Train_In、Training、Unit_Cost | c | Amortize、Cache_Store、Calib、Fleet_1GW、Perf、Tech_Registry、Theory_Rev、Unit_Cost | Amortize、Cache_Store、Calib、Cap_In、Fleet_1GW、Inputs、Perf、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| IF_FullCostDefault_Sol | 程式 | 11 | 30 | Interface!$C$118:$Q$118 | Amortize、Arch、Cache_Store、Calib、Cap_In、DC_Cost、Fleet_1GW、Inputs、Perf、Perf_Batch、SRC_DC、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Train_In、Training、Unit_Cost | c | Amortize、Cache_Store、Calib、Fleet_1GW、Perf、Tech_Registry、Theory_Rev、Unit_Cost | Amortize、Cache_Store、Calib、Cap_In、Fleet_1GW、Inputs、Perf、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| IF_FullCostDefault_Terra | 程式 | 4 | 31 | Interface!$C$419:$Q$419 | Amortize、Arch、Cache_Store、Calib、Cap_In、DC_Cost、Fleet_1GW、Inputs、Perf、Perf_Batch、SRC_DC、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Train_In、Training、Unit_Cost | c | Amortize、Cache_Store、Calib、Fleet_1GW、Perf、Tech_Registry、Theory_Rev、Unit_Cost | Amortize、Cache_Store、Calib、Cap_In、Fleet_1GW、Inputs、Perf、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| IF_FullCost_Astra | 程式 | 3 | 13 | Interface!$C$133:$Q$133 | Amortize、Arch、Cache_Store、Calib、Cap_In、DC_Cost、Fleet_1GW、Inputs、Perf、Perf_Batch、SRC_DC、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Train_In、Training、Unit_Cost | c | Amortize、Cache_Store、Calib、Fleet_1GW、Perf、Tech_Registry、Theory_Rev、Unit_Cost | Amortize、Cache_Store、Calib、Cap_In、Fleet_1GW、Inputs、Perf、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| IF_FullCost_Luna | 程式 | 11 | 14 | Interface!$C$97:$Q$97 | Amortize、Arch、Cache_Store、Calib、Cap_In、DC_Cost、Fleet_1GW、Inputs、Perf、Perf_Batch、SRC_DC、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Train_In、Training、Unit_Cost | c | Amortize、Cache_Store、Calib、Fleet_1GW、Perf、Tech_Registry、Theory_Rev、Unit_Cost | Amortize、Cache_Store、Calib、Cap_In、Fleet_1GW、Inputs、Perf、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| IF_FullCost_Sol | 程式 | 15 | 16 | Interface!$C$115:$Q$115 | Amortize、Arch、Cache_Store、Calib、Cap_In、DC_Cost、Fleet_1GW、Inputs、Perf、Perf_Batch、SRC_DC、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Train_In、Training、Unit_Cost | c | Amortize、Cache_Store、Calib、Fleet_1GW、Perf、Tech_Registry、Theory_Rev、Unit_Cost | Amortize、Cache_Store、Calib、Cap_In、Fleet_1GW、Inputs、Perf、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| IF_FullCost_Terra | 程式 | 2 | 16 | Interface!$C$416:$Q$416 | Amortize、Arch、Cache_Store、Calib、Cap_In、DC_Cost、Fleet_1GW、Inputs、Perf、Perf_Batch、SRC_DC、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Train_In、Training、Unit_Cost | c | Amortize、Cache_Store、Calib、Fleet_1GW、Perf、Tech_Registry、Theory_Rev、Unit_Cost | Cache_Store、Calib、Cap_In、Fleet_1GW、Inputs、Perf、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| IF_GPUhrEcon | 程式 | 21 | 20 | Interface!$C$14:$Q$14 | DC_Cost、Inputs、SRC_DC、SRC_HW、Spec_Rack | b | — | — |
| IF_GPUsPerGW | 程式 | 36 | 28 | Interface!$C$7:$Q$7 | DC_Cost、Inputs、SRC_HW、Spec_Rack | b | — | Inputs |
| IF_HdrCost | 程式 | 1 | 0 | Interface!$C$5:$Q$5 | （無；常數格） | b | — | Interface |
| IF_HdrGen | 程式 | 1 | 0 | Interface!$C$4:$Q$4 | Spec_Rack | b | — | — |
| IF_HdrTask | 程式 | 5 | 0 | Interface!$C$152:$G$152 | Workload | b | — | Workload |
| IF_HoldAcct | 程式 | 4 | 20 | Interface!$C$12:$Q$12 | DC_Cost、Inputs、SRC_DC、SRC_HW、Spec_Rack | b | — | Inputs |
| IF_HoldEcon | 程式 | 80 | 23 | Interface!$C$13:$Q$13 | DC_Cost、Inputs、SRC_DC、SRC_HW、Spec_Rack | b | — | Inputs |
| IF_LTotalDisc | 程式 | 1 | 0 | Interface!$C$359 | Cap_In、DC_Cost、Inputs、L1、SRC_DC | c | Cap_In、L1 | Cap_In、Inputs |
| IF_LTotalDisc_Hi | 程式 | 1 | 0 | Interface!$E$359 | Cap_In、DC_Cost、Inputs、L1、SRC_DC | c | Cap_In、L1 | Cap_In、Inputs |
| IF_LTotalDisc_Lo | 程式 | 1 | 0 | Interface!$D$359 | Arch、Calib、Cap_In、DC_Cost、Inputs、L1、Perf、Price_Frontier、SRC_DC、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Calib、Cap_In、L1、Perf、Price_Frontier、Tech_Registry | Calib、Cap_In、Inputs、Perf、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| IF_LTotalFleetVDisc | 程式 | 1 | 0 | Interface!$C$360 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、L1、Perf、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Cap_In、L1、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| IF_LTotalFleetVDisc_Hi | 程式 | 1 | 0 | Interface!$E$360 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、L1、Perf、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Cap_In、L1、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| IF_LTotalFleetVDisc_Lo | 程式 | 1 | 0 | Interface!$D$360 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、L1、Perf、Price_Frontier、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Cap_In、L1、Perf、Price_Frontier、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、Perf、SRC_Demand、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| IF_MaintFac | 清單＋快照 | 0 | 20 | Interface!$C$225:$Q$225 | DC_Cost、Inputs | b | — | Inputs |
| IF_MaintIT | 程式 | 1 | 20 | Interface!$C$224:$Q$224 | DC_Cost、Inputs、SRC_DC、SRC_HW、Spec_Rack | b | — | Inputs |
| IF_MaintITPost | 清單＋快照 | 0 | 4 | Interface!$C$314:$Q$314 | DC_Cost、Inputs、SRC_DC、SRC_HW、Spec_Rack | b | — | Inputs |
| IF_MaintITWarr | 清單＋快照 | 0 | 4 | Interface!$C$313:$Q$313 | DC_Cost、Inputs、SRC_DC、SRC_HW、Spec_Rack | b | — | Inputs |
| IF_MixFree_Astra | 清單＋快照 | 0 | 1 | Interface!$C$353 | Cap_In | b | — | Cap_In |
| IF_MixFree_Luna | 清單＋快照 | 0 | 1 | Interface!$C$351 | Cap_In | b | — | Cap_In |
| IF_MixFree_Sol | 清單＋快照 | 0 | 1 | Interface!$C$352 | Cap_In | b | — | Cap_In |
| IF_MixFree_Terra | 清單＋快照 | 0 | 1 | Interface!$C$460 | Cap_In | b | — | Cap_In |
| IF_MixPaid_Astra | 程式 | 1 | 1 | Interface!$C$350 | Cap_In | b | — | Cap_In |
| IF_MixPaid_Luna | 程式 | 1 | 1 | Interface!$C$348 | Cap_In | b | — | Cap_In |
| IF_MixPaid_Sol | 程式 | 1 | 1 | Interface!$C$349 | Cap_In | b | — | Cap_In |
| IF_MixPaid_Terra | 清單＋快照 | 0 | 1 | Interface!$C$459 | Cap_In | b | — | Cap_In |
| IF_NonNV_Hold_AMD | 程式 | 1 | 6 | Interface!$C$374:$E$374 | NonNV | b | — | NonNV |
| IF_NonNV_Hold_Ascend | 清單＋快照 | 0 | 6 | Interface!$C$381:$E$381 | NonNV | b | — | NonNV |
| IF_NonNV_Hold_CS | 程式 | 1 | 7 | Interface!$C$377:$E$377 | NonNV | b | — | NonNV |
| IF_NonNV_Hold_Maia | 程式 | 3 | 12 | Interface!$C$382:$E$382 | NonNV | b | — | NonNV |
| IF_NonNV_Hold_OAI | 清單＋快照 | 0 | 6 | Interface!$C$378:$E$378 | NonNV | b | — | NonNV |
| IF_NonNV_Hold_TPU | 程式 | 3 | 11 | Interface!$C$375:$E$375 | NonNV | b | — | NonNV |
| IF_NonNV_Hold_Trn | 程式 | 3 | 8 | Interface!$C$376:$E$376 | NonNV | b | — | NonNV |
| IF_NonNV_Out_AMD | 清單＋快照 | 0 | 6 | Interface!$C$369:$E$369 | NonNV | b | — | NonNV |
| IF_NonNV_Out_Ascend | 清單＋快照 | 0 | 6 | Interface!$C$379:$E$379 | NonNV | b | — | NonNV |
| IF_NonNV_Out_CS | 程式 | 1 | 7 | Interface!$C$372:$E$372 | NonNV | b | — | NonNV |
| IF_NonNV_Out_Maia | 程式 | 2 | 12 | Interface!$C$380:$E$380 | NonNV | b | — | NonNV |
| IF_NonNV_Out_OAI | 清單＋快照 | 0 | 6 | Interface!$C$373:$E$373 | NonNV | b | — | NonNV |
| IF_NonNV_Out_TPU | 程式 | 6 | 11 | Interface!$C$370:$E$370 | NonNV | b | — | NonNV |
| IF_NonNV_Out_Trn | 程式 | 6 | 8 | Interface!$C$371:$E$371 | NonNV | b | — | NonNV |
| IF_OpexGW | 程式 | 27 | 20 | Interface!$C$228:$Q$228 | DC_Cost、Inputs、SRC_DC、SRC_HW、Spec_Rack | b | — | Inputs |
| IF_PowerCost | 程式 | 3 | 20 | Interface!$C$15:$Q$15 | DC_Cost、Inputs | b | — | Inputs |
| IF_PowerPrice | 程式 | 1 | 20 | Interface!$C$223:$Q$223 | DC_Cost、Inputs | b | — | — |
| IF_PriceCached_Astra | 程式 | 3 | 12 | Interface!$C$123 | Cap_In、Price_Frontier、SRC_Price、Tech_Registry | c | Cap_In、Price_Frontier、Tech_Registry | Cap_In、SRC_Price、Tech_Registry |
| IF_PriceCached_Luna | 程式 | 8 | 30 | Interface!$C$87 | Cap_In、Price_Frontier、SRC_Price、Tech_Registry | c | Cap_In、Price_Frontier、Tech_Registry | Cap_In、SRC_Price、Tech_Registry |
| IF_PriceCached_Sol | 程式 | 8 | 30 | Interface!$C$105 | Cap_In、Price_Frontier、SRC_Price、Tech_Registry | c | Cap_In、Price_Frontier、Tech_Registry | Cap_In、SRC_Price、Tech_Registry |
| IF_PriceCached_Terra | 程式 | 7 | 30 | Interface!$C$406 | Cap_In、Price_Frontier、SRC_Price、Tech_Registry | c | Cap_In、Price_Frontier、Tech_Registry | Cap_In、SRC_Price、Tech_Registry |
| IF_PriceFresh_Astra | 程式 | 3 | 12 | Interface!$C$122 | Cap_In、Price_Frontier、SRC_Price、Tech_Registry | c | Cap_In、Price_Frontier、Tech_Registry | Cap_In、SRC_Price、Tech_Registry |
| IF_PriceFresh_Luna | 程式 | 10 | 30 | Interface!$C$86 | Cap_In、Price_Frontier、SRC_Price、Tech_Registry | c | Cap_In、Price_Frontier、Tech_Registry | Cap_In、SRC_Price、Tech_Registry |
| IF_PriceFresh_Sol | 程式 | 8 | 30 | Interface!$C$104 | Cap_In、Price_Frontier、SRC_Price、Tech_Registry | c | Cap_In、Price_Frontier、Tech_Registry | Cap_In、SRC_Price、Tech_Registry |
| IF_PriceFresh_Terra | 程式 | 8 | 30 | Interface!$C$405 | Cap_In、Price_Frontier、SRC_Price、Tech_Registry | c | Cap_In、Price_Frontier、Tech_Registry | Cap_In、SRC_Price、Tech_Registry |
| IF_PriceOut_Astra | 程式 | 3 | 12 | Interface!$C$125 | Cap_In、Price_Frontier、SRC_Price、Tech_Registry | c | Cap_In、Price_Frontier、Tech_Registry | Cap_In、SRC_Price、Tech_Registry |
| IF_PriceOut_Luna | 程式 | 8 | 30 | Interface!$C$89 | Cap_In、Price_Frontier、SRC_Price、Tech_Registry | c | Cap_In、Price_Frontier、Tech_Registry | Cap_In、SRC_Price、Tech_Registry |
| IF_PriceOut_Sol | 程式 | 8 | 30 | Interface!$C$107 | Cap_In、Price_Frontier、SRC_Price、Tech_Registry | c | Cap_In、Price_Frontier、Tech_Registry | Cap_In、SRC_Price、Tech_Registry |
| IF_PriceOut_Terra | 程式 | 7 | 30 | Interface!$C$408 | Cap_In、Price_Frontier、SRC_Price、Tech_Registry | c | Cap_In、Price_Frontier、Tech_Registry | Cap_In、SRC_Price、Tech_Registry |
| IF_PriceRef_Astra | 程式 | 8 | 17 | Interface!$C$126 | Cap_In、Price_Frontier、SRC_Price、Serving、Tech_Registry | c | Cap_In、Price_Frontier、Tech_Registry | Cap_In、SRC_Price、Tech_Registry |
| IF_PriceRef_Luna | 程式 | 16 | 20 | Interface!$C$90 | Cap_In、Price_Frontier、SRC_Price、Serving、Tech_Registry | c | Cap_In、Price_Frontier、Tech_Registry | Cap_In、SRC_Price、Tech_Registry |
| IF_PriceRef_Sol | 程式 | 19 | 20 | Interface!$C$108 | Cap_In、Price_Frontier、SRC_Price、Serving、Tech_Registry | c | Cap_In、Price_Frontier、Tech_Registry | Cap_In、SRC_Price、Tech_Registry |
| IF_PriceRef_Terra | 程式 | 7 | 18 | Interface!$C$409 | Cap_In、Price_Frontier、SRC_Price、Serving、Tech_Registry | c | Cap_In、Price_Frontier、Tech_Registry | Cap_In、SRC_Price、Tech_Registry |
| IF_PriceThink_Astra | 程式 | 3 | 12 | Interface!$C$124 | Cap_In、Price_Frontier、SRC_Price、Tech_Registry | c | Cap_In、Price_Frontier、Tech_Registry | Cap_In、SRC_Price、Tech_Registry |
| IF_PriceThink_Luna | 程式 | 3 | 12 | Interface!$C$88 | Cap_In、Price_Frontier、SRC_Price、Tech_Registry | c | Cap_In、Price_Frontier、Tech_Registry | Cap_In、SRC_Price、Tech_Registry |
| IF_PriceThink_Sol | 程式 | 3 | 12 | Interface!$C$106 | Cap_In、Price_Frontier、SRC_Price、Tech_Registry | c | Cap_In、Price_Frontier、Tech_Registry | Cap_In、SRC_Price、Tech_Registry |
| IF_PriceThink_Terra | 清單＋快照 | 0 | 12 | Interface!$C$407 | Cap_In、Price_Frontier、SRC_Price、Tech_Registry | c | Cap_In、Price_Frontier、Tech_Registry | Cap_In、SRC_Price、Tech_Registry |
| IF_ProdDerate | 程式 | 9 | 0 | Interface!$C$355 | Serving | b | — | — |
| IF_ProgGWyr_Astra | 程式 | 3 | 0 | Interface!$C$79:$Q$79 | Arch、Calib、DC_Cost、Inputs、Perf_Batch、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Train_In、Training、Unit_Cost | b | — | Unit_Cost |
| IF_ProgGWyr_Luna | 程式 | 3 | 0 | Interface!$C$61:$Q$61 | Arch、Calib、DC_Cost、Inputs、Perf_Batch、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Train_In、Training、Unit_Cost | b | — | Unit_Cost |
| IF_ProgGWyr_Sol | 程式 | 3 | 0 | Interface!$C$70:$Q$70 | Arch、Calib、DC_Cost、Inputs、Perf_Batch、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Train_In、Training、Unit_Cost | b | — | Unit_Cost |
| IF_PxEffMix | 程式 | 4 | 13 | Interface!$C$357 | Alloc_In、Cap_In、Price_Frontier、SRC_Price、Serving、Tech_Registry | c | Cap_In、Price_Frontier、Tech_Registry | Alloc_In、Cap_In、SRC_Price、Tech_Registry |
| IF_PxEffMix25 | 程式 | 2 | 0 | Interface!$C$358 | Alloc_In、Cap_In | c | Cap_In | Alloc_In、Cap_In |
| IF_PxEffMix25_Hi | 程式 | 1 | 0 | Interface!$E$358 | Alloc_In、Cap_In | c | Cap_In | Alloc_In、Cap_In |
| IF_PxEffMix25_Lo | 程式 | 1 | 0 | Interface!$D$358 | Alloc_In、Cap_In | c | Cap_In | Alloc_In、Cap_In |
| IF_RDMult | 程式 | 3 | 0 | Interface!$C$80 | Train_In | b | — | — |
| IF_RackPrice | 程式 | 5 | 8 | Interface!$C$364:$Q$364 | SRC_HW、Spec_Rack | b | — | — |
| IF_RacksPerGW | 程式 | 9 | 26 | Interface!$C$6:$Q$6 | DC_Cost、Inputs、SRC_HW、Spec_Rack | b | — | Inputs |
| IF_RevGWFleet | 程式 | 5 | 20 | Interface!$C$143:$Q$143 | Arch、Calib、Cap_In、DC_Cost、Fleet_1GW、Inputs、Perf、Price_Frontier、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Unit_Cost | c | Calib、Cap_In、Fleet_1GW、Perf、Price_Frontier、Tech_Registry、Theory_Rev | Calib、Cap_In、Fleet_1GW、Inputs、Perf、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| IF_RevGW_Astra | 程式 | 4 | 0 | Interface!$C$137:$Q$137 | Arch、Calib、Cap_In、DC_Cost、Inputs、Perf、Price_Frontier、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Unit_Cost | c | Calib、Cap_In、Perf、Price_Frontier、Tech_Registry、Theory_Rev | Calib、Cap_In、Inputs、Perf、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Theory_Rev、Unit_Cost |
| IF_RevGW_Luna | 程式 | 4 | 0 | Interface!$C$101:$Q$101 | Arch、Calib、Cap_In、DC_Cost、Inputs、Perf、Price_Frontier、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Unit_Cost | c | Calib、Cap_In、Perf、Price_Frontier、Tech_Registry、Theory_Rev | Calib、Cap_In、Inputs、Perf、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Theory_Rev、Unit_Cost |
| IF_RevGW_Sol | 程式 | 4 | 0 | Interface!$C$119:$Q$119 | Arch、Calib、Cap_In、DC_Cost、Inputs、Perf、Price_Frontier、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Unit_Cost | c | Calib、Cap_In、Perf、Price_Frontier、Tech_Registry、Theory_Rev | Calib、Cap_In、Inputs、Perf、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Theory_Rev、Unit_Cost |
| IF_RevGW_Terra | 程式 | 1 | 0 | Interface!$C$420:$Q$420 | Arch、Calib、Cap_In、DC_Cost、Inputs、Perf、Price_Frontier、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Theory_Rev | c | Calib、Cap_In、Perf、Price_Frontier、Tech_Registry、Theory_Rev | Calib、Cap_In、Inputs、Perf、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Theory_Rev |
| IF_ScaleOutShare | 程式 | 4 | 6 | Interface!$C$365:$Q$365 | Inputs、SRC_DC | c | Inputs | Inputs、SRC_DC |
| IF_ServeShare | 程式 | 1 | 0 | Interface!$C$148 | Cap_In | b | — | Cap_In |
| IF_StaffSW | 清單＋快照 | 0 | 20 | Interface!$C$226:$Q$226 | DC_Cost、Inputs | b | — | Inputs |
| IF_StoragePerGPU | 程式 | 4 | 6 | Interface!$C$366:$Q$366 | Inputs | b | — | Inputs |
| IF_TaskLen | 程式 | 14 | 17 | Interface!$C$155:$G$155 | Har_In | b | — | Har_In |
| IF_TaskSucc_Astra | 清單＋快照 | 0 | 13 | Interface!$C$176:$G$176 | Har_In、Harness、Tech_Registry | c | Har_In、Harness | Har_In、Tech_Registry |
| IF_TaskSucc_Luna | 清單＋快照 | 0 | 13 | Interface!$C$162:$G$162 | Har_In、Harness、Tech_Registry | c | Har_In、Harness | Har_In、Tech_Registry |
| IF_TaskSucc_Sol | 程式 | 1 | 13 | Interface!$C$169:$G$169 | Har_In、Harness、Tech_Registry | c | Har_In、Harness | Har_In、Tech_Registry |
| IF_TaskSucc_Terra | 程式 | 12 | 30 | Interface!$C$425:$G$425 | Har_In、Harness、Tech_Registry | c | Har_In、Harness | Har_In、Tech_Registry |
| IF_TaskTokCached | 程式 | 41 | 35 | Interface!$C$157:$G$157 | Har_In、Harness、Tech_Registry、Workload | c | Har_In、Harness、Workload | Har_In、Tech_Registry、Workload |
| IF_TaskTokDec | 程式 | 41 | 35 | Interface!$C$158:$G$158 | Har_In、Harness、Tech_Registry、Workload | c | Har_In、Harness、Workload | Har_In、Tech_Registry、Workload |
| IF_TaskTokFresh | 程式 | 44 | 35 | Interface!$C$156:$G$156 | Har_In、Harness、Tech_Registry、Workload | c | Har_In、Harness、Workload | Har_In、Tech_Registry、Workload |
| IF_TaskTokMult | 程式 | 17 | 37 | Interface!$C$331:$G$331 | Har_In、Tech_Registry、Workload | c | Har_In、Workload | Har_In、Tech_Registry、Workload |
| IF_TaxIns | 清單＋快照 | 0 | 20 | Interface!$C$227:$Q$227 | DC_Cost、Inputs、SRC_DC、SRC_HW、Spec_Rack | b | — | Inputs |
| IF_TokGWPaidMix | 程式 | 2 | 0 | Interface!$C$361:$Q$361 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Perf、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| IF_TokGW_Astra | 程式 | 3 | 0 | Interface!$C$41:$Q$41 | Arch、Calib、Cap_In、DC_Cost、Inputs、Perf、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Calib、Perf、Tech_Registry | Calib、Cap_In、Inputs、Perf、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| IF_TokGW_Luna | 程式 | 14 | 0 | Interface!$C$21:$Q$21 | Arch、Calib、Cap_In、DC_Cost、Inputs、Perf、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Calib、Perf、Tech_Registry | Calib、Cap_In、Inputs、Perf、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| IF_TokGW_Sol | 程式 | 10 | 0 | Interface!$C$31:$Q$31 | Arch、Calib、Cap_In、DC_Cost、Inputs、Perf、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Calib、Perf、Tech_Registry | Calib、Cap_In、Inputs、Perf、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| IF_TrainCost_Astra | 程式 | 3 | 0 | Interface!$C$73:$Q$73 | Arch、Calib、DC_Cost、Inputs、Perf_Batch、SRC_DC、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Train_In、Training、Unit_Cost | c | Unit_Cost | Unit_Cost |
| IF_TrainCost_Luna | 程式 | 3 | 0 | Interface!$C$55:$Q$55 | Arch、Calib、DC_Cost、Inputs、Perf_Batch、SRC_DC、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Train_In、Training、Unit_Cost | c | Unit_Cost | Unit_Cost |
| IF_TrainCost_Sol | 程式 | 3 | 0 | Interface!$C$64:$Q$64 | Arch、Calib、DC_Cost、Inputs、Perf_Batch、SRC_DC、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Train_In、Training、Unit_Cost | c | Unit_Cost | Unit_Cost |
| IF_TrainGenDefault | 程式 | 3 | 0 | Interface!$C$81 | Train_In | b | — | — |
| IF_Util | 程式 | 23 | 20 | Interface!$C$48 | Serving | b | — | — |
| IF_UtilActual | 程式 | 7 | 0 | Interface!$C$354 | Alloc_In | b | — | Alloc_In |
| IF_UtilActual_Hi | 程式 | 2 | 0 | Interface!$E$354 | Alloc_In | b | — | Alloc_In |
| IF_UtilActual_Lo | 程式 | 2 | 0 | Interface!$D$354 | Alloc_In | b | — | Alloc_In |
| IF_WarrantyYrs | 清單＋快照 | 0 | 4 | Interface!$C$315 | Inputs、SRC_DC | c | Inputs | SRC_DC |
| L1_Ans3 | 程式 | 11 | 0 | L1!$D$39 | Alloc、Alloc_In、Arch、Calib、DC_Cost、Inputs、Interface、Perf_Batch、SRC_DC、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Train_In、Training、Unit_Cost | c | Alloc、Interface | Alloc、Alloc_In、Inputs、L1、Unit_Cost |
| L1_Ans3_Hi | 程式 | 3 | 0 | L1!$F$39 | Alloc、Alloc_In、Arch、Calib、DC_Cost、Inputs、Interface、Perf_Batch、SRC_DC、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Train_In、Training、Unit_Cost | c | Alloc、Interface | Alloc、Alloc_In、Inputs、L1、Unit_Cost |
| L1_Ans3_Lo | 程式 | 3 | 0 | L1!$E$39 | Alloc、Alloc_In、Arch、Calib、DC_Cost、Inputs、Interface、Perf_Batch、SRC_DC、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Train_In、Training、Unit_Cost | c | Alloc、Interface | Alloc、Alloc_In、Inputs、L1、Unit_Cost |
| L1_FacCapexMW | 程式 | 6 | 20 | L1!$D$10 | DC_Cost、Inputs | b | — | L1 |
| L1_GPUhr_GB200 | 清單＋快照 | 0 | 13 | L1!$D$16 | DC_Cost、Inputs、Interface、SRC_DC、SRC_HW、Spec_Rack | c | Interface | L1 |
| L1_GPUhr_GB200_vsCW | 程式 | 1 | 7 | L1!$D$30 | DC_Cost、Inputs、Interface、SRC_DC、SRC_HW、Spec_Rack | c | Interface | L1 |
| L1_GPUhr_GB300 | 清單＋快照 | 0 | 14 | L1!$D$17 | DC_Cost、Inputs、Interface、SRC_DC、SRC_HW、Spec_Rack | c | Interface | L1 |
| L1_GPUhr_GB300_vsBE | 清單＋快照 | 0 | 7 | L1!$D$31 | DC_Cost、Inputs、Interface、SRC_DC、SRC_HW、Spec_Rack | c | Interface | L1 |
| L1_GPUhr_Hopper | 清單＋快照 | 0 | 13 | L1!$D$15 | DC_Cost、Inputs、Interface、SRC_DC、SRC_HW、Spec_Rack | c | Interface | L1 |
| L1_GPUhr_VR200 | 清單＋快照 | 0 | 14 | L1!$D$18 | DC_Cost、Inputs、Interface、SRC_DC、SRC_HW、Spec_Rack | c | Interface | L1 |
| L1_GapISL | 程式 | 3 | 0 | L1!$D$72 | Alloc_In | b | — | Alloc_In、L1 |
| L1_GapISL_Hi | 程式 | 1 | 0 | L1!$F$72 | Alloc_In | b | — | Alloc_In、L1 |
| L1_GapISL_Lo | 程式 | 1 | 0 | L1!$E$72 | Alloc_In | b | — | Alloc_In、L1 |
| L1_GapProduct | 程式 | 3 | 0 | L1!$D$74 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Cap_In、Interface、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| L1_GapProduct_Hi | 程式 | 2 | 0 | L1!$F$74 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Cap_In、Interface、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| L1_GapProduct_Lo | 程式 | 2 | 0 | L1!$E$74 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Cap_In、Interface、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| L1_GapPrompt | 程式 | 3 | 0 | L1!$D$70 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Cap_In、Interface、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| L1_GapPrompt_Hi | 程式 | 1 | 0 | L1!$F$70 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Cap_In、Interface、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| L1_GapPrompt_Lo | 程式 | 1 | 0 | L1!$E$70 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Cap_In、Interface、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| L1_GapSpendBasis | 程式 | 4 | 0 | L1!$D$71 | Alloc_In | b | — | Alloc_In、L1 |
| L1_GapSpendBasis_Hi | 程式 | 2 | 0 | L1!$F$71 | Alloc_In | b | — | Alloc_In、L1 |
| L1_GapSpendBasis_Lo | 程式 | 2 | 0 | L1!$E$71 | Alloc_In | b | — | Alloc_In、L1 |
| L1_GapUnexplained | 程式 | 4 | 0 | L1!$D$111 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Cap_In、Interface、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| L1_GapUnexplained_Hi | 程式 | 2 | 0 | L1!$F$111 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Cap_In、Interface、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| L1_GapUnexplained_Lo | 程式 | 2 | 0 | L1!$E$111 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Cap_In、Interface、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| L1_GapUtil | 程式 | 2 | 0 | L1!$D$73 | Alloc_In、Interface、Serving | c | Interface | Alloc_In、L1 |
| L1_GapUtil_Hi | 程式 | 1 | 0 | L1!$F$73 | Alloc_In、Interface、Serving | c | Interface | Alloc_In、L1 |
| L1_GapUtil_Lo | 程式 | 1 | 0 | L1!$E$73 | Alloc_In、Interface、Serving | c | Interface | Alloc_In、L1 |
| L1_GenPxThr_Pay_VR200 | 清單＋快照 | 0 | 4 | L1!$D$101 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Sens_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Interface、Perf、Sens_Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Sens_Perf、Tech_Registry、Unit_Cost |
| L1_GenPxThr_Pay_VR200_Hi | 清單＋快照 | 0 | 4 | L1!$F$101 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Sens_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Interface、Perf、Sens_Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Sens_Perf、Tech_Registry、Unit_Cost |
| L1_GenPxThr_Pay_VR200_Lo | 清單＋快照 | 0 | 4 | L1!$E$101 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Sens_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Interface、Perf、Sens_Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Sens_Perf、Tech_Registry、Unit_Cost |
| L1_GenPxThr_Rev_VR200 | 清單＋快照 | 0 | 4 | L1!$D$98 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Sens_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Interface、Perf、Sens_Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Sens_Perf、Tech_Registry、Unit_Cost |
| L1_GenPxThr_Rev_VR200_Hi | 清單＋快照 | 0 | 4 | L1!$F$98 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Sens_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Interface、Perf、Sens_Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Sens_Perf、Tech_Registry、Unit_Cost |
| L1_GenPxThr_Rev_VR200_Lo | 清單＋快照 | 0 | 4 | L1!$E$98 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Sens_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Interface、Perf、Sens_Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Sens_Perf、Tech_Registry、Unit_Cost |
| L1_HoldEconGW_GB200 | 清單＋快照 | 0 | 13 | L1!$D$12 | DC_Cost、Inputs、Interface、SRC_DC、SRC_HW、Spec_Rack | c | Interface | Inputs、L1 |
| L1_HoldEconGW_GB300 | 清單＋快照 | 0 | 13 | L1!$D$13 | DC_Cost、Inputs、Interface、SRC_DC、SRC_HW、Spec_Rack | c | Interface | Inputs、L1 |
| L1_HoldEconGW_Hopper | 清單＋快照 | 0 | 13 | L1!$D$11 | DC_Cost、Inputs、Interface、SRC_DC、SRC_HW、Spec_Rack | c | Interface | Inputs、L1 |
| L1_HoldEconGW_VR200 | 清單＋快照 | 0 | 15 | L1!$D$14 | DC_Cost、Inputs、Interface、SRC_DC、SRC_HW、Spec_Rack | c | Interface | Inputs、L1 |
| L1_HoldEconGW_VR200_Hi | 清單＋快照 | 0 | 2 | L1!$F$14 | DC_Cost、Inputs、Interface、SRC_DC、SRC_HW、Spec_Rack | c | Interface | Inputs、L1 |
| L1_HoldEconGW_VR200_Lo | 清單＋快照 | 0 | 2 | L1!$E$14 | DC_Cost、Inputs、Interface、SRC_DC、SRC_HW、Spec_Rack | c | Interface | Inputs、L1 |
| L1_HoldEconMW_GB200 | 清單＋快照 | 0 | 3 | L1!$D$55 | DC_Cost、Inputs、Interface、SRC_DC、SRC_HW、Spec_Rack | c | Interface | Inputs、L1 |
| L1_HoldEconMW_GB300 | 清單＋快照 | 0 | 3 | L1!$D$56 | DC_Cost、Inputs、Interface、SRC_DC、SRC_HW、Spec_Rack | c | Interface | Inputs、L1 |
| L1_HoldEconMW_Hopper | 清單＋快照 | 0 | 3 | L1!$D$54 | DC_Cost、Inputs、Interface、SRC_DC、SRC_HW、Spec_Rack | c | Interface | Inputs、L1 |
| L1_HoldEconMW_VR200 | 清單＋快照 | 0 | 3 | L1!$D$57 | DC_Cost、Inputs、Interface、SRC_DC、SRC_HW、Spec_Rack | c | Interface | Inputs、L1 |
| L1_LReqFleet_Full | 清單＋快照 | 0 | 2 | L1!$D$140 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Cap_In、Interface、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| L1_LReqFleet_Full_Hi | 清單＋快照 | 0 | 2 | L1!$F$140 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Cap_In、Interface、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| L1_LReqFleet_Full_Lo | 程式 | 2 | 2 | L1!$E$140 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Cap_In、Interface、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| L1_LTotalDisc | 程式 | 4 | 2 | L1!$D$114 | Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、Price_Frontier、SRC_DC、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Calib、Cap_In、Interface、Perf、Price_Frontier、Tech_Registry | Calib、Cap_In、Inputs、L1、Perf、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| L1_LTotalDisc_Hi | 清單＋快照 | 0 | 2 | L1!$F$114 | Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、Price_Frontier、SRC_DC、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Calib、Cap_In、Interface、Perf、Price_Frontier、Tech_Registry | Calib、Cap_In、Inputs、L1、Perf、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| L1_LTotalDisc_Lo | 清單＋快照 | 0 | 2 | L1!$E$114 | Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、Price_Frontier、SRC_DC、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Calib、Cap_In、Interface、Perf、Price_Frontier、Tech_Registry | Calib、Cap_In、Inputs、L1、Perf、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| L1_LTotalFleetVDisc | 清單＋快照 | 0 | 2 | L1!$D$116 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、Price_Frontier、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Cap_In、Interface、Perf、Price_Frontier、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| L1_LTotalFleetVDisc_Hi | 清單＋快照 | 0 | 2 | L1!$F$116 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、Price_Frontier、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Cap_In、Interface、Perf、Price_Frontier、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| L1_LTotalFleetVDisc_Lo | 清單＋快照 | 0 | 2 | L1!$E$116 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、Price_Frontier、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Cap_In、Interface、Perf、Price_Frontier、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| L1_M | 程式 | 5 | 2 | L1!$D$121 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、Price_Frontier、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Cap_In、Interface、Perf、Price_Frontier、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| L1_M_FY2026 | 程式 | 1 | 0 | L1!$D$120 | Alloc_In、Cap_In、Interface、Price_Frontier、SRC_Demand、SRC_Price、Serving、Tech_Registry | c | Cap_In、Interface、Price_Frontier、Tech_Registry | Alloc_In、Cap_In、L1、SRC_Demand、SRC_Price、Tech_Registry |
| L1_NvContentGW_VR200 | 清單＋快照 | 0 | 13 | L1!$D$9 | DC_Cost、Inputs、SRC_HW、Spec_Rack | b | — | Inputs、L1 |
| L1_PayRatio25 | 清單＋快照 | 0 | 2 | L1!$D$138 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Cap_In、Interface、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| L1_PayRatio25_Hi | 清單＋快照 | 0 | 2 | L1!$F$138 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Cap_In、Interface、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| L1_PayRatio25_Lo | 清單＋快照 | 0 | 2 | L1!$E$138 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Cap_In、Interface、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| L1_PriceReqBE | 程式 | 1 | 0 | L1!$D$93 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、Price_Frontier、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Cap_In、Interface、Perf、Price_Frontier、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| L1_RevGW_Fleet_VR200 | 清單＋快照 | 0 | 7 | L1!$D$29 | Arch、Calib、Cap_In、DC_Cost、Fleet_1GW、Inputs、Interface、Perf、Price_Frontier、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Sens_Rev、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Unit_Cost | c | Calib、Cap_In、Fleet_1GW、Interface、Perf、Price_Frontier、Tech_Registry、Theory_Rev | Calib、Cap_In、Fleet_1GW、Inputs、L1、Perf、SRC_HW、SRC_Perf、SRC_Price、Sens_Rev、Tech_Registry、Unit_Cost |
| L1_RevGW_PQ_VR200 | 程式 | 13 | 18 | L1!$D$129 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Fleet_1GW、Fleet_1GW_Prod、Inputs、Interface、Interface_Prod、Perf、Perf_Prod、Price_Frontier、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Theory_Rev_Prod、Unit_Cost | c | Alloc、Calib、Cap_In、Fleet_1GW、Fleet_1GW_Prod、Interface、Interface_Prod、Perf、Perf_Prod、Price_Frontier、Tech_Registry、Theory_Rev、Theory_Rev_Prod | Alloc、Alloc_In、Calib、Cap_In、Fleet_1GW、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| L1_RevGW_PQ_VR200_FY | 程式 | 1 | 0 | L1!$D$130 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Fleet_1GW、Fleet_1GW_Prod、Inputs、Interface、Interface_Prod、Perf、Perf_Prod、Price_Frontier、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Theory_Rev_Prod、Unit_Cost | c | Alloc、Calib、Cap_In、Fleet_1GW、Fleet_1GW_Prod、Interface、Interface_Prod、Perf、Perf_Prod、Price_Frontier、Tech_Registry、Theory_Rev、Theory_Rev_Prod | Alloc、Alloc_In、Calib、Cap_In、Fleet_1GW、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| L1_RevGW_PQ_VR200_FY_Hi | 程式 | 1 | 0 | L1!$F$130 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Fleet_1GW、Fleet_1GW_Prod、Inputs、Interface、Interface_Prod、Perf、Perf_Prod、Price_Frontier、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Theory_Rev_Prod、Unit_Cost | c | Alloc、Calib、Cap_In、Fleet_1GW、Fleet_1GW_Prod、Interface、Interface_Prod、Perf、Perf_Prod、Price_Frontier、Tech_Registry、Theory_Rev、Theory_Rev_Prod | Alloc、Alloc_In、Calib、Cap_In、Fleet_1GW、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| L1_RevGW_PQ_VR200_FY_Lo | 程式 | 1 | 0 | L1!$E$130 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Fleet_1GW、Fleet_1GW_Prod、Inputs、Interface、Interface_Prod、Perf、Perf_Prod、Price_Frontier、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Theory_Rev_Prod、Unit_Cost | c | Alloc、Calib、Cap_In、Fleet_1GW、Fleet_1GW_Prod、Interface、Interface_Prod、Perf、Perf_Prod、Price_Frontier、Tech_Registry、Theory_Rev、Theory_Rev_Prod | Alloc、Alloc_In、Calib、Cap_In、Fleet_1GW、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| L1_RevGW_PQ_VR200_Hi | 程式 | 3 | 18 | L1!$F$129 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Fleet_1GW、Fleet_1GW_Prod、Inputs、Interface、Interface_Prod、Perf、Perf_Prod、Price_Frontier、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Theory_Rev_Prod、Unit_Cost | c | Alloc、Calib、Cap_In、Fleet_1GW、Fleet_1GW_Prod、Interface、Interface_Prod、Perf、Perf_Prod、Price_Frontier、Tech_Registry、Theory_Rev、Theory_Rev_Prod | Alloc、Alloc_In、Calib、Cap_In、Fleet_1GW、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| L1_RevGW_PQ_VR200_Life | 程式 | 3 | 2 | L1!$D$131 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Fleet_1GW、Fleet_1GW_Prod、Inputs、Interface、Interface_Prod、Perf、Perf_Prod、Price_Frontier、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Theory_Rev_Prod、Unit_Cost | c | Alloc、Calib、Cap_In、Fleet_1GW、Fleet_1GW_Prod、Interface、Interface_Prod、Perf、Perf_Prod、Price_Frontier、Tech_Registry、Theory_Rev、Theory_Rev_Prod | Alloc、Alloc_In、Calib、Cap_In、Fleet_1GW、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| L1_RevGW_PQ_VR200_Life_Hi | 程式 | 1 | 2 | L1!$F$131 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Fleet_1GW、Fleet_1GW_Prod、Inputs、Interface、Interface_Prod、Perf、Perf_Prod、Price_Frontier、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Theory_Rev_Prod、Unit_Cost | c | Alloc、Calib、Cap_In、Fleet_1GW、Fleet_1GW_Prod、Interface、Interface_Prod、Perf、Perf_Prod、Price_Frontier、Tech_Registry、Theory_Rev、Theory_Rev_Prod | Alloc、Alloc_In、Calib、Cap_In、Fleet_1GW、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| L1_RevGW_PQ_VR200_Life_Lo | 程式 | 1 | 2 | L1!$E$131 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Fleet_1GW、Fleet_1GW_Prod、Inputs、Interface、Interface_Prod、Perf、Perf_Prod、Price_Frontier、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Theory_Rev_Prod、Unit_Cost | c | Alloc、Calib、Cap_In、Fleet_1GW、Fleet_1GW_Prod、Interface、Interface_Prod、Perf、Perf_Prod、Price_Frontier、Tech_Registry、Theory_Rev、Theory_Rev_Prod | Alloc、Alloc_In、Calib、Cap_In、Fleet_1GW、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| L1_RevGW_PQ_VR200_Lo | 程式 | 3 | 18 | L1!$E$129 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Fleet_1GW、Fleet_1GW_Prod、Inputs、Interface、Interface_Prod、Perf、Perf_Prod、Price_Frontier、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Theory_Rev_Prod、Unit_Cost | c | Alloc、Calib、Cap_In、Fleet_1GW、Fleet_1GW_Prod、Interface、Interface_Prod、Perf、Perf_Prod、Price_Frontier、Tech_Registry、Theory_Rev、Theory_Rev_Prod | Alloc、Alloc_In、Calib、Cap_In、Fleet_1GW、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| L1_RevPerGW25 | 清單＋快照 | 0 | 2 | L1!$D$139 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Cap_In、Interface、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| L1_RevPerGW25_Hi | 清單＋快照 | 0 | 2 | L1!$F$139 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Cap_In、Interface、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| L1_RevPerGW25_Lo | 清單＋快照 | 0 | 2 | L1!$E$139 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Cap_In、Interface、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| L1_ScaleServe2000 | 程式 | 1 | 0 | L1!$D$90 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Cap_In、Interface、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| L1_TokGW_PaidCap_VR200 | 程式 | 5 | 0 | L1!$D$127 | Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Calib、Interface、Perf、Tech_Registry | Calib、Cap_In、Inputs、L1、Perf、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| L1_TokGW_PaidPQ_VR200 | 程式 | 4 | 0 | L1!$D$128 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Fleet_1GW、Fleet_1GW_Prod、Inputs、Interface、Interface_Prod、Perf、Perf_Prod、Price_Frontier、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Theory_Rev_Prod、Unit_Cost | c | Alloc、Calib、Cap_In、Fleet_1GW、Fleet_1GW_Prod、Interface、Interface_Prod、Perf、Perf_Prod、Price_Frontier、Tech_Registry、Theory_Rev、Theory_Rev_Prod | Alloc、Alloc_In、Calib、Cap_In、Fleet_1GW、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| L1_TokGW_PaidPQ_VR200_Hi | 程式 | 1 | 0 | L1!$F$128 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Fleet_1GW、Fleet_1GW_Prod、Inputs、Interface、Interface_Prod、Perf、Perf_Prod、Price_Frontier、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Theory_Rev_Prod、Unit_Cost | c | Alloc、Calib、Cap_In、Fleet_1GW、Fleet_1GW_Prod、Interface、Interface_Prod、Perf、Perf_Prod、Price_Frontier、Tech_Registry、Theory_Rev、Theory_Rev_Prod | Alloc、Alloc_In、Calib、Cap_In、Fleet_1GW、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| L1_TokGW_PaidPQ_VR200_Lo | 程式 | 1 | 0 | L1!$E$128 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Fleet_1GW、Fleet_1GW_Prod、Inputs、Interface、Interface_Prod、Perf、Perf_Prod、Price_Frontier、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Theory_Rev_Prod、Unit_Cost | c | Alloc、Calib、Cap_In、Fleet_1GW、Fleet_1GW_Prod、Interface、Interface_Prod、Perf、Perf_Prod、Price_Frontier、Tech_Registry、Theory_Rev、Theory_Rev_Prod | Alloc、Alloc_In、Calib、Cap_In、Fleet_1GW、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| L1_TokLedger_2026Q2 | 程式 | 6 | 0 | L1!$D$133 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、Price_Frontier、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Cap_In、Interface、Perf、Price_Frontier、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、SRC_Price、Tech_Registry、Unit_Cost |
| L1_TokMW_Gen_ratio_GB200 | 清單＋快照 | 0 | 1 | L1!$D$58 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Interface、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| L1_TokMW_Gen_ratio_GB300 | 清單＋快照 | 0 | 1 | L1!$D$59 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Interface、Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Tech_Registry、Unit_Cost |
| L1_TokMW_Gen_ratio_VR200 | 清單＋快照 | 0 | 7 | L1!$D$60 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Sens_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Interface、Perf、Sens_Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Sens_Perf、Tech_Registry、Unit_Cost |
| L1_TokMW_Gen_ratio_VR200_Hi | 清單＋快照 | 0 | 7 | L1!$F$60 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Sens_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Interface、Perf、Sens_Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Sens_Perf、Tech_Registry、Unit_Cost |
| L1_TokMW_Gen_ratio_VR200_Lo | 清單＋快照 | 0 | 7 | L1!$E$60 | Alloc、Alloc_In、Arch、Calib、Cap_In、DC_Cost、Inputs、Interface、Perf、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、Sens_Perf、Serving、Spec_Rack、Tech_Registry、Unit_Cost | c | Alloc、Calib、Interface、Perf、Sens_Perf、Tech_Registry | Alloc、Alloc_In、Calib、Cap_In、Inputs、L1、Perf、SRC_Demand、SRC_HW、SRC_Perf、Sens_Perf、Tech_Registry、Unit_Cost |
| RNG_IF_AllocQ1_Hi | 程式 | 1 | 0 | Alloc!$C$194 | （無；常數格） | b | — | Alloc |
| RNG_IF_AllocQ1_Lo | 程式 | 1 | 0 | Alloc!$C$192 | （無；常數格） | b | — | Alloc |
| RNG_IF_AllocRDGW_Hi | 程式 | 1 | 0 | Alloc!$C$203 | （無；常數格） | b | — | Alloc |
| RNG_IF_AllocRDGW_Lo | 程式 | 1 | 0 | Alloc!$C$201 | （無；常數格） | b | — | Alloc |
| RNG_StaleFlag | 程式 | 2 | 0 | Alloc!$C$180 | Alloc_In、Amortize、Amortize_Prod、Arch、Cache_Store、Calib、Cap_In、Checks、DC_Cost、Energy、Fleet_1GW、Fleet_1GW_Prod、Har_In、Inputs、Interface、Interface_Prod、L1、Perf、Perf_Batch、Perf_Batch_Prod、Perf_Prod、Price_Frontier、README、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Sens_Train、Serving、Spec_Rack、Tech_Registry、Theory_Rev、Theory_Rev_Prod、Train_In、Training、Training_Prod、Unit_Cost、Unit_Cost_Prod | c | Amortize、Amortize_Prod、Cache_Store、Calib、Cap_In、Checks、Fleet_1GW、Fleet_1GW_Prod、Har_In、Interface、Interface_Prod、L1、Perf、Perf_Batch、Perf_Batch_Prod、Perf_Prod、Price_Frontier、Sens_Train、Tech_Registry、Theory_Rev、Theory_Rev_Prod、Training_Prod、Unit_Cost、Unit_Cost_Prod | Alloc、Alloc_In、Amortize、Cache_Store、Calib、Cap_In、Checks、Energy、Fleet_1GW、Har_In、Inputs、Perf、Perf_Batch、README、SRC_DC、SRC_Demand、SRC_HW、SRC_Model、SRC_Perf、SRC_Price、Sens_Train、Tech_Registry、Unit_Cost |
| SRC_DEM_004 | 程式 | 5 | 0 | SRC_Demand!$C$8 | （無；常數格） | b | — | SRC_Demand |
| SRC_DEM_005 | 程式 | 3 | 0 | SRC_Demand!$C$9 | （無；常數格） | b | — | SRC_Demand |
| SRC_DEM_006 | 程式 | 3 | 0 | SRC_Demand!$C$10 | （無；常數格） | b | — | SRC_Demand |
| SRC_DEM_007 | 程式 | 4 | 0 | SRC_Demand!$C$11 | （無；常數格） | b | — | SRC_Demand |
| SRC_DEM_008 | 程式 | 4 | 0 | SRC_Demand!$C$12 | （無；常數格） | b | — | SRC_Demand |
| SRC_DEM_009 | 程式 | 3 | 0 | SRC_Demand!$C$13 | （無；常數格） | b | — | SRC_Demand |
| SRC_DEM_010 | 程式 | 3 | 0 | SRC_Demand!$C$14 | （無；常數格） | b | — | SRC_Demand |
| SRC_DEM_011 | 程式 | 4 | 0 | SRC_Demand!$C$15 | （無；常數格） | b | — | SRC_Demand |
| SRC_DEM_012 | 程式 | 3 | 0 | SRC_Demand!$C$16 | （無；常數格） | b | — | SRC_Demand |
| SRC_DEM_013 | 程式 | 3 | 0 | SRC_Demand!$C$17 | （無；常數格） | b | — | — |
| SRC_DEM_013_Hi | 程式 | 3 | 0 | SRC_Demand!$E$17 | （無；常數格） | b | — | SRC_Demand |
| SRC_DEM_013_Lo | 程式 | 3 | 0 | SRC_Demand!$D$17 | （無；常數格） | b | — | SRC_Demand |
| SRC_HW_001 | 程式 | 1 | 0 | SRC_HW!$C$5 | （無；常數格） | b | — | SRC_HW |
| SRC_HW_008 | 程式 | 1 | 0 | SRC_HW!$C$12 | （無；常數格） | b | — | — |
| SRC_PRC_001 | 程式 | 1 | 0 | SRC_Price!$C$5 | （無；常數格） | b | — | SRC_Price |

## 3. 覆蓋率

- 「已搬的格」怎麼認：
  - Perf：`tests/calc/perf_rowmap.csv` 的 98 列 × C:R 16 欄（前 4 世代 × 4 層級），加上第 1–9 列表頭；S:V（Rubin Ultra 4 欄）沒搬，共 400 個公式格未搬（另有 32 個表頭格算已搬）。
  - Training：`tests/calc/training_rowmap.csv` 的資料列與維度列 × C:V 20 欄（全部 2,240 個公式格）；Train_In 整頁（測試驗過每個數值格都有對應輸入）。
  - Spec_Rack、DC_Cost、Arch、Serving：`tests/calc/upstream_cellmap.csv` 列出的格（狀態 ok 或 text），四頁公式格全數在內；這四頁與 Training 的常數格也算已搬（已在 `data/inputs/*.csv`）。
  - 過渡橋接 `data/inputs/_bridge_*.csv` 的 167 格（Perf_Batch 80、DC_Cost 23、Arch 18、Inputs 15、Calib 12、Tech_Registry 9、Spec_Rack 7、Serving 3）**不算已搬**：它們是凍結的複本，上游一改就不同步。另以「橋接也算」重算一次，三類的計數完全不變（橋接格都在已搬格的上游，遞迴本來就停在已搬格，不會走到它們）。
- 三類定義（遞迴往上找，遇到已搬的格就停）：
  - (a) 名稱所指的格本身已搬。
  - (b) 名稱所在頁沒搬，但遞迴碰到的未搬**公式**格都在名稱自己那一頁（只差同頁的彙總）；可能還要把幾個常數搬進輸入 CSV（列在大表「尚需的輸入頁」）。
  - (c) 遞迴還碰到別頁的未搬公式格。

| 類別 | 名稱數 | 程式／設定檔引用加總 | 名稱清單＋程式檔加總 | 現行快照引用加總 |
|---|---|---|---|---|
| (a) | 0 | 0 | 0 | 0 |
| (b) | 91 | 633 | 882 | 693 |
| (c) | 168 | 599 | 1463 | 1309 |
| 合計 | 259 | 1232 | 2345 | 2002 |

（「引用加總」是把每個名稱的檔數相加；同一檔讀多個名稱會重複計。）

- (b) 類 91 個裡，完全不需要再搬任何輸入值的只有 12 個；其餘要補的輸入頁（名稱數）：Inputs 20、NonNV 14、Cap_In 11、SRC_Demand 11、Alloc_In 9、L1 8、Alloc 4、Unit_Cost 3、Interface 2、Workload、Har_In、SRC_HW、SRC_Price 各 1。Inputs 的主要一格是 CTL_GW（Inputs!E5），幾乎每個 IF_ 每 GW 名稱都除以它。
- (c) 類 168 個卡在哪些頁（一個名稱可卡多頁；數字＝依賴它的 c 類名稱數）：Tech_Registry 122、Perf（Rubin Ultra）100、Calib 97、Cap_In 88、Interface 77、Alloc 63、Price_Frontier 62、Theory_Rev 30、Fleet_1GW 28、Unit_Cost 25、Perf_Prod／Interface_Prod／Fleet_1GW_Prod／Theory_Rev_Prod 各 16、Cache_Store 13、Har_In 13、Harness 11、Amortize 9、Sens_Perf 9、Workload 8、L1 8、Inputs 4、Gov_Map 3、SRC_Index 3，其餘各 1。
- 敏感度試算（同一套程式）：只把 Perf 的 Rubin Ultra 4 欄補搬，(b) 由 91 增為 94、(c) 由 168 減為 165。這 4 欄本身不是主要瓶頸，因為卡在 Perf 的名稱同時也卡在 Unit_Cost、Tech_Registry 等頁。

## 4. 活頁簿每一頁：公式格數、是否已搬、下游依賴

- 「下游名稱（全部上游）」＝259 個名稱中，往上遞迴（不在已搬格停）會碰到這頁的名稱數；「下游名稱（搬家所需）」＝遇到已搬格就停時，仍碰到這頁未搬格的名稱數。後者決定搬家的優先順序；前者顯示已搬頁的重要性。「引用加總」＝前者那些名稱的程式／設定檔數相加。
- 依「搬家所需」由多到少排。

| 頁 | 公式格 | 常數格 | 已搬公式格 | 狀態 | 下游名稱（全部上游） | 下游名稱（搬家所需） | 引用加總 | 備註 |
|---|---|---|---|---|---|---|---|---|
| Interface | 5981 | 1905 | 0 | 未搬 | 232 | 232 | 1165 | 對外名稱頁，但也被計算頁回讀 |
| Cap_In | 657 | 1675 | 0 | 未搬 | 135 | 135 | 390 |  |
| Tech_Registry | 48 | 260 | 0 | 未搬 | 140 | 130 | 576 |  |
| Inputs | 24 | 198 | 0 | 未搬 | 155 | 124 | 734 |  |
| Unit_Cost | 675 | 137 | 0 | 未搬 | 109 | 109 | 274 |  |
| Perf | 2000 | 269 | 1600 | 部分 | 100 | 100 | 227 | Rubin Ultra 4 欄（S:V）未搬 |
| SRC_HW | 408 | 2184 | 0 | 未搬 | 143 | 99 | 597 |  |
| Calib | 921 | 747 | 0 | 未搬 | 107 | 97 | 272 |  |
| SRC_Perf | 356 | 1965 | 0 | 未搬 | 105 | 95 | 270 |  |
| L1 | 730 | 2329 | 0 | 未搬 | 92 | 92 | 130 | 對外名稱頁（L1 閱讀層） |
| Alloc_In | 22 | 196 | 0 | 未搬 | 83 | 83 | 181 |  |
| SRC_Demand | 368 | 1980 | 0 | 未搬 | 75 | 75 | 154 |  |
| Alloc | 3691 | 5572 | 0 | 未搬 | 68 | 68 | 142 |  |
| SRC_Price | 392 | 2194 | 0 | 未搬 | 64 | 64 | 238 |  |
| Price_Frontier | 414 | 124 | 0 | 未搬 | 62 | 62 | 236 |  |
| Theory_Rev | 1325 | 271 | 0 | 未搬 | 30 | 30 | 112 |  |
| Fleet_1GW | 615 | 140 | 0 | 未搬 | 28 | 28 | 99 |  |
| Har_In | 88 | 350 | 0 | 未搬 | 16 | 16 | 178 |  |
| Perf_Prod | 884 | 38 | 0 | 未搬 | 16 | 16 | 38 | Perf 的複本（生產折減） |
| Interface_Prod | 487 | 31 | 0 | 未搬 | 16 | 16 | 38 | Interface 的複本（生產折減） |
| Fleet_1GW_Prod | 604 | 35 | 0 | 未搬 | 16 | 16 | 38 | Fleet_1GW 的複本（生產折減） |
| Theory_Rev_Prod | 739 | 48 | 0 | 未搬 | 16 | 16 | 38 | Theory_Rev 的複本（生產折減） |
| NonNV | 21 | 85 | 0 | 未搬 | 16 | 16 | 32 |  |
| Cache_Store | 210 | 76 | 0 | 未搬 | 13 | 13 | 56 |  |
| Workload | 87 | 144 | 0 | 未搬 | 11 | 11 | 154 |  |
| Harness | 655 | 348 | 0 | 未搬 | 11 | 11 | 139 |  |
| Sens_Perf | 3245 | 314 | 0 | 未搬 | 9 | 9 | 0 | Perf 的敏感度複本（15 情境） |
| Amortize | 690 | 149 | 0 | 未搬 | 9 | 9 | 56 |  |
| SRC_DC | 108 | 600 | 0 | 未搬 | 96 | 6 | 448 |  |
| SRC_Cap | 168 | 912 | 0 | 未搬 | 6 | 6 | 16 |  |
| SRC_Model | 424 | 2258 | 0 | 未搬 | 111 | 4 | 276 |  |
| Sens_Train | 3662 | 374 | 0 | 未搬 | 3 | 3 | 8 | Training 的敏感度複本（16 情境） |
| Gov_Map | 13491 | 11572 | 0 | 未搬 | 3 | 3 | 7 | 治理對照（IFC_ 欄位來源） |
| SRC_Harness | 64 | 367 | 0 | 未搬 | 3 | 3 | 7 |  |
| SRC_Index | 5280 | 4736 | 0 | 未搬 | 3 | 3 | 7 | 來源索引 |
| Sensitivity | 1261 | 158 | 0 | 未搬 | 2 | 2 | 6 | NVL72 單變數敏感度 |
| Perf_Batch | 2218 | 302 | 0 | 未搬 | 23 | 1 | 122 |  |
| README | 0 | 146 | 0 | — | 1 | 1 | 2 |  |
| Sens_Rev | 59 | 49 | 0 | 未搬 | 1 | 1 | 0 | Block 4 營收敏感度（封閉式） |
| Perf_Batch_Prod | 764 | 32 | 0 | 未搬 | 1 | 1 | 2 | Perf_Batch 的複本（生產折減） |
| Training_Prod | 764 | 33 | 0 | 未搬 | 1 | 1 | 2 | Training 的複本（生產折減） |
| Unit_Cost_Prod | 574 | 35 | 0 | 未搬 | 1 | 1 | 2 | Unit_Cost 的複本（生產折減） |
| Amortize_Prod | 604 | 36 | 0 | 未搬 | 1 | 1 | 2 | Amortize 的複本（生產折減） |
| Energy | 0 | 15 | 0 | — | 1 | 1 | 2 |  |
| Checks | 255 | 878 | 0 | 未搬 | 1 | 1 | 2 |  |
| DC_Cost | 780 | 135 | 780 | 已搬 | 152 | 0 | 726 |  |
| Spec_Rack | 74 | 177 | 74 | 已搬 | 142 | 0 | 596 |  |
| Serving | 9 | 114 | 9 | 已搬 | 124 | 0 | 375 |  |
| Arch | 61 | 155 | 61 | 已搬 | 110 | 0 | 275 |  |
| Train_In | 20 | 230 | 20 | 已搬 | 25 | 0 | 128 |  |
| Training | 2240 | 304 | 2240 | 已搬 | 23 | 0 | 122 |  |
| Sens_Har | 612 | 64 | 0 | 未搬 | 0 | 0 | 0 | Harness 敏感度；**無下游依賴** |
| Load_Bearing | 673 | 131 | 0 | 未搬 | 0 | 0 | 0 | 承重盤點；**無下游依賴** |
| Decisions | 0 | 3602 | 0 | — | 0 | 0 | 0 | **無下游依賴** |
| Sources_Legacy | 0 | 435 | 0 | — | 0 | 0 | 0 | **無下游依賴** |
| DB_Evidence | 0 | 8355 | 0 | — | 0 | 0 | 0 | **無下游依賴** |

- 完全沒有下游依賴、可以不搬或最後搬的頁：**Sens_Har、Load_Bearing**（有公式），以及 Decisions、Sources_Legacy、DB_Evidence（純文字或資料，沒有公式）。另外幾頁只有 1–3 個名稱依賴，且多半是治理旗標或區間：Perf_Batch_Prod、Training_Prod、Unit_Cost_Prod、Amortize_Prod、Checks、README、Energy、Sens_Rev（各 1，主要是 RNG_StaleFlag，這是 openai／zhipu 讀的契約外名稱）；Sensitivity 2；Gov_Map、SRC_Index、SRC_Harness、Sens_Train 各 3（IFC_Conf／IFC_Use／IFC_Updated 等）。
- 注意 Perf_Batch：搬家所需只有 1 個名稱，但全部上游有 23 個，因為已搬的 training 模組目前透過橋接讀它 80 格。Perf_Batch 不搬，這些橋接就一直是凍結值。

### 4.1 「另一頁的複本」

（查到的：各頁第 1–3 列的說明文字與公式；沒有逐格驗證「其餘公式真的與本尊相同」，只核對了說明與抽樣格。）

- **_Prod 組（8 頁：Perf_Prod、Perf_Batch_Prod、Training_Prod、Unit_Cost_Prod、Interface_Prod、Fleet_1GW_Prod、Amortize_Prod、Theory_Rev_Prod；v5.19 X1「生產折減並列輸出」）**。各頁 A2 說明：「同位置鏡像：公式逐格同本尊，只改兩處」：
  1. 唯一不同的輸入：Perf_Prod 與 Perf_Batch_Prod 的第 50 列（實測→生產效率折減）讀 `CTL_ProdDerate`（Serving!C28），本尊讀 Serving!C18。
  2. 鏈上的其他格改讀同組的 *_Prod 頁；不在鏈上的格直接寫 `=本尊!格`（例 Perf_Prod!C4 =Perf!C4）。
  3. 只含「從兩個第 50 列算到七個 _Prod 輸出」所需的列；右側 X:AQ（或 X:AL）是自我檢查副本，第 50 列改回 Serving!C18，供 Checks X1 比對本尊。Theory_Rev_Prod 第 90–96 列是自我檢查列，不鏡像本尊的 _Life 列。
  - 因此在文字資料庫裡，_Prod 組本質上是「同一套算式、CTL_ProdDerate 取代一個輸入」的情境，不必另外搬一份算式。計算器已有 `Model.compute(overrides=…)`（規格 v0.2 第 6 節），但目前只在記憶體試算、不寫結果表；要不要用情境產出 _Prod 名稱屬設計判斷（第 6 節）。
- **Sens_Perf**（Perf 的敏感度複本）：每組兩欄（左 VR200、右 GB300），版面與 Perf 列位相同，算式是 Perf 的同欄自我引用。與本尊的差異只在被改動的輸入（黃底藍字），15 個情境：VR η_d ×0.5／×1.5、VR 每層延遲 ×0.7／×1.5、VR 峰值 50 PF（J2 高情境）、SLO 40／100 tok/s、MTP 接受率 0.60／0.80、ISL 4K／64K、生產折減 0.7（兩世代）、Astra KV 情境 1（混合）／2（全層 MLA，基準）／3（GQA-8）。不含 Terra（v21.11 設計 R11）。下游有 9 個 L1 名稱讀它（L1_GenPxThr_*_VR200 與 L1_TokMW_Gen_ratio_VR200 的低／高端）。
- **Sens_Train**（Training 的敏感度複本）：VR200，每組左 Sol、右 Astra，16 個情境：預訓練 MFU 基準 0.18／0.35、NVFP4 訓練峰值（J7 替代）、預訓練 token ×0.5／×1.67、RL rollout token ×0.3／×3、rollout 效率 0.6／0.95、rollout 精度 FP8（J12 替代）、合成資料 token ×0／×3、研發倍數 4.4（MiniMax）／10.4（OpenAI）、goodput 0.80；L 節為對基準欄的比值。下游 3 個名稱經它（IFC_Conf、IFC_Use、RNG_StaleFlag）。
- 另有三頁是敏感度但不是複本：Sensitivity（NVL72 單變數，資本支出與持有成本）、Sens_Rev（Block 4 封閉式重算，不改 Cap_In）、Sens_Har（Harness R 與每成功任務成本）。

## 5. 建議的搬家順序

- 目標：讓最多下游名稱儘早可由文字資料庫產生，同時遵守「模組之間不得循環引用」。
- 排法：把搬家所需的未搬格依頁分組，Interface、Interface_Prod、L1 不當模組，只當名稱對應（算式穿過它們直接接到來源格）；Cap_In 的公式格依是否回讀 Alloc 拆成 A、B 兩段。依頁之間的依賴分層，同層之間互不依賴，可並行。每批的格數只算「下游名稱需要的格」，不是整頁；名稱的「可產生」＝它需要的所有未搬格都已在之前各批。
- 第 4b 節的限制照舊：同一模組同時只能一個代理寫；`data/` 下不同模組可並行（CLAUDE.md 第 0 節第 7 條）。

| 批 | 頁（括號為需要的公式格數） | 公式格 | 輸入格 | Interface／L1 對應格 | 新增可產生名稱 | 新增名稱的程式檔引用 | 累計名稱 | 累計引用 |
|---|---|---|---|---|---|---|---|---|
| 0 輸入頁的輸入值＋名稱彙總層（Interface／L1 只做對應） | 各輸入頁的常數（見下） | 0 | 2572 | 502 | 103 | 625 | 103/259 | 625 |
| 1 上游公式（四頁可並行） | Tech_Registry（47）、Calib（604）、Inputs（8）、Har_In（41） | 700 | 0 | 16 | 2 | 4 | 105/259 | 629 |
| 2 （四段可並行） | Cap_In-A（183）、Price_Frontier（235）、Perf（356）、Workload（85） | 859 | 11 | 39 | 31 | 177 | 136/259 | 806 |
| 3 | Unit_Cost（388） | 388 | 15 | 290 | 23 | 64 | 159/259 | 870 |
| 4 （兩頁可並行） | Fleet_1GW（420）、Cache_Store（180） | 600 | 45 | 0 | 0 | 0 | 159/259 | 870 |
| 5 （兩頁可並行） | Amortize（465）、Harness（85） | 550 | 15 | 55 | 11 | 139 | 170/259 | 1009 |
| 6 | Theory_Rev（375） | 375 | 30 | 270 | 15 | 74 | 185/259 | 1083 |
| 7 | Alloc（3152）、Cap_In-B（77）、Checks（95） | 3324 | 2729 | 71 | 45 | 104 | 230/259 | 1187 |
| 8 生產折減鏡像組＋Perf_Batch | Perf_Prod（360）、Unit_Cost_Prod（240）、Fleet_1GW_Prod（240）、Amortize_Prod（240）、Theory_Rev_Prod（135）、Interface_Prod（180）、Perf_Batch（1444）、Perf_Batch_Prod（300）、Training_Prod（300） | 3439 | 48 | 105 | 15 | 36 | 245/259 | 1223 |
| 9 治理與敏感度 | Gov_Map（4344）、SRC_Index（3612）、Sens_Perf（274）、Sens_Train（172） | 8402 | 4397 | 2184 | 14 | 9 | 259/259 | 1232 |

各批說明：

- **第 0 批（不需搬任何公式頁）**：把 Inputs、Cap_In、Tech_Registry、Calib、Alloc_In、Har_In、NonNV、Workload 與 8 個 SRC_ 頁中「下游名稱用得到的常數」搬進輸入 CSV（2,572 格；SRC 頁要連同列紀錄一起搬，快照需要），再把 Interface／L1 上 502 個只是「轉接」的格寫成名稱對應。完成後 103 個名稱可產生（IF_Capex*、IF_HoldEcon、IF_GPUsPerGW、IF_OpexGW、IF_Util、IF_NonNV_*、SRC_DEM_* 等，即大部分引用最多的名稱）。這批內部各頁互不依賴，可多代理並行。
- **第 1 批**：Tech_Registry（47）、Calib（604）、Inputs（8）、Har_In（41），四頁互不依賴，可並行。本批本身只多解 2 個名稱，但後面每一批都要它。完成後 perf、training 兩模組讀的 Tech_Registry、Calib、Inputs 橋接也能改成跨模組引用。
- **第 2 批**：Cap_In A 段（183）＋Price_Frontier（235）同一段（Price_Frontier 讀 Cap_In A 段）；Perf 的 Rubin Ultra 4 欄（356）；Workload（85）。三段互不依賴，可並行。多解 31 個（IF_Price{Fresh,Cached,Think,Out,Ref}_* 牌價、IF_FrontRef_*、IF_PxEffMix*、IF_TaskTokMult 等）。
- **第 3 批**：Unit_Cost（388）。多解 23 個（IF_TokGW_*、IF_Cost{Pre,Cache,Dec}_*、IF_ProgGWyr_*、IF_TrainCost_* 等；這些名稱在 Interface 上依 Unit_Cost 第 6 列的世代索引展開成 15 欄）。
- **第 4 批**：Fleet_1GW（420）、Cache_Store（180），可並行。本批不直接解任何名稱，是第 5、6 批的前提。
- **第 5 批**：Amortize（465）、Harness（85），可並行。多解 11 個（IF_TaskTok{Fresh,Cached,Dec}、IF_TaskSucc_*、IF_CostSuccVR_*；IF_TaskTokFresh 一個就被 44 個程式檔讀）。
- **第 6 批**：Theory_Rev（375）。多解 15 個（IF_FullCost*_*、IF_RevGW_*、IF_RevGWFleet、IFW_RevGWFleet_100／_Util）。
- **第 7 批**：Alloc（3,152 公式格＋2,680 常數格，是最大的一批）、Cap_In B 段（77）、Checks（95；Alloc 讀 CHK_VerifyFail）。多解 45 個（IF_Alloc*、L1_Ans*、L1_Gap* 等）。依第 4b 節單段 2 小時的預算，Alloc 應再拆段；拆點本盤點沒有找。
- **第 8 批（生產折減鏡像組）**：若照搬是 3,439 公式格（含 Perf_Batch 1,444），多解 15 個 _Prod 相關名稱；若改用「CTL_ProdDerate 情境」重算（第 4.1 節），算式不必再搬一份，只需讓計算器把情境結果寫成結果表。Perf_Batch 需要搬（training 的橋接也靠它），與 _Prod 組可分開做。
- **第 9 批（治理與敏感度）**：Gov_Map（4,344）、SRC_Index（3,612）、Sens_Perf（274）、Sens_Train（172）。只多解 14 個名稱（IFC_Conf／IFC_Use／IFC_Updated、RNG_StaleFlag、Sens_Perf 推出的 L1 低／高端），但格數最多，CP 值最低。IFC_ 欄是文字標註（信心、用途、層級、更新），可以考慮改成名稱對照表的欄位，而不是照搬 Gov_Map 的公式（屬判斷）。
- 可並行的組合整理：第 0 批內部全部；第 1 批四頁；第 2 批三段；第 4 批兩頁；第 5 批兩頁；第 8 批的 _Prod 組與 Perf_Batch；第 9 批的 Gov_Map＋SRC_Index（兩頁互相引用，須同一段）與 Sens_Perf、Sens_Train。第 9 批的 Sens_Perf 只依賴第 1–2 批，可提前與第 3 批之後任何一批並行。
- 第二、第三方案（依原則列出）：
  - 方案二「先 Interface 直接依賴的上游」：照第 4 節「搬家所需」排序逐頁搬。好處是單純；缺點是會撞上 Alloc／Cap_In／Price_Frontier／Theory_Rev 的頁層循環，必須同一段搬完，段太大。
  - 方案三「先求名稱一個不少、再逐步換掉」：先做一支「從活頁簿值產生快照」的程式（等於把 import_tokenomics.py 搬到 Tokenomics 端），讓已搬模組的名稱改由文字資料庫出值、其餘仍讀 v22.6 的值，逐批替換。下游名稱立刻一個不少，但兩套並存的期間要有對帳（第 0 節第 4 條要求不得長期並存）。

## 6. 沒做到或無法確認的事

1. **動態組名**：38 個建置程式用 f 字串或字串相加組名稱（多數在 software_ai/，另有 openai、anthropic、nebius、oracle 的 legacy 程式）。tk_link 三檔已用靜態方式展開；其餘 35 檔沒展開，所以「程式檔」數對 67 個「清單＋快照」名稱是低估。這些名稱都在快照與名稱清單裡，所以不影響「下游名稱一個不少」的清單本身。
2. **二進位檔沒掃**：company-models 的 639 個 xlsx 沒有掃。若有 xlsx 用外部連結直接讀 Tokenomics 具名範圍，本盤點會漏（tk_link 的說明寫「不用 Excel 外部連結」，但沒逐檔證實）。
3. **範圍依賴是保守估計**：`INDEX(範圍, 索引)` 一律當依賴整個範圍。例如 Interface 的 IF_TokGW_* 依賴整列 Perf C:V，所以被算成依賴 Rubin Ultra 欄；這是正確的（Interface 有 Rubin Ultra 世代欄），但對個別欄位可能高估。
4. **沒有重算**：只讀公式與具名範圍，沒有用 LibreOffice 重算或比值；「已搬」以 repo 內的對照表與測試為準，沒有重跑 `tests/calc`。
5. **Perf 的「已搬」只到 4 世代**：`data/names/perf.csv` 註明 Rubin Ultra 4 欄未搬；本盤點照此計。下游快照的 Interface 名稱有 5 世代（含 RU），所以即使第 0 批完成，RU 世代的值仍要等第 2 批。
6. **Cap_In A／B 段與 Alloc 拆段**：A／B 段是依「這格往上遞迴是否碰到 Alloc」機械切出來的（A 183 格、B 77 格），沒有檢查這樣切在閱讀上是否合理；Alloc 本身該怎麼拆段沒有做。
7. **_Prod 組與敏感度頁是否改成情境**、**IFC_ 欄是否改成對照表欄位**、**RNG_ 與 IFC_Updated 等契約外或治理名稱要不要照舊提供**：都屬判斷類，列給 chat 端決定。下游契約只允許 IF_／IFW_／IFC_／L1_／SRC_；openai 與 zhipu 的 tk_link 讀了 5 個 RNG_ 名稱，屬現況與契約不一致。
8. **舊版快照**：現行快照多數停在 v22.0（43 個），有些更舊（v18.0、v19.0、v21.x）。本盤點以 v22.6 活頁簿的名稱為準；快照裡的 153 個名稱在 v22.6 都還存在，但沒有逐一比對值。
9. 時間：在 45 分鐘停損內完成全部 6 題。
