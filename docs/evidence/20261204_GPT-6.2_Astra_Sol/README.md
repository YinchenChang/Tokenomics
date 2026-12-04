# 證據：GPT-6.2 Astra／Sol 牌價與能力指數（2026-12-04 讀）

讀取者：chat 端（AI供應鏈 專案，L0 線），2026-12-04 15:20–15:40（台北）。

## 1. 牌價（美元／百萬 token；新鮮輸入／快取輸入／輸出；Standard）
| 模型 | 牌價 | 等級 | 來源 |
|---|---|---|---|
| GPT-6.2 Astra | **8.00／0.40／40.00** | 1（OpenAI 官方公告，搜尋結果摘錄原句） | https://openai.com/index/introducing-gpt-6-2-astra-sol/ （2026-11-17 發布）；原句要點：輸入與輸出比 GPT-6 Astra 低 20%，快取輸入折扣 60%。二手一致：lindy.ai、computingforgeeks、cloudzero、runelab、cloudinsight、aitokenprice |
| GPT-6.2 Sol | **2.00／0.10／10.00**（沿用 GPT-6.1 Sol） | 1（同上） | 同上 |
| （舊）GPT-6 Astra | 10／1／50 | — | TK v22.1 SRC_PRC_009–011 |

官方公告另稱：GPT-6.2 Astra 每任務成本明顯低於 GPT-6 Astra（token 效率較高＋降價）。這是 OpenAI 自己的說法（Interested-party），未量化，不進模型。

## 2. 能力指數（AA Intelligence Index v5.0.2；WebFetch 摘頁，各兩次讀數）
| 模型 | Max | 其他設定 | 每任務成本 | 跑完指數的輸出 token | 來源 |
|---|---|---|---|---|---|
| GPT-6.2 Astra | **62** | Xhigh 62、High 60、Medium 57、Low 46 | 4.00 | Max 65.8M、Xhigh 27.1M | artificialanalysis.ai/models/gpt-6-2-astra（12-04）＋排行榜（12-03） |
| GPT-6.2 Sol | **57** | Xhigh 56、High 55、Medium 52、Low 41 | 1.01（Max） | Max 60.9M | artificialanalysis.ai/models/gpt-6-2-sol（12-04）＋排行榜（12-03） |

對照（12-03 證據檔）：Gemini 4 Neon Xhigh 62，每任務 6.44，輸出 token 283M。**同為 62 分，Neon 跑完指數用的輸出 token 約為 GPT-6.2 Astra Max 的 4.3 倍。**

## 3. 預檢（chat 端，12-04；在 v22.1 上只改 5 個來源值後以 LibreOffice 重算）
改動：SRC_PRC_009 10 → 8、SRC_PRC_010 1 → 0.4、SRC_PRC_011 50 → 40、SRC_CAP_025 55 → 57、SRC_CAP_026 57 → 62。
結果：IF_／IFW_／L1_ 名稱 80 個數值變動，全表見同資料夾 `prerun_contract_diff.json`（每個名稱：首格舊值、首格新值、末格舊值、末格新值）。重點：
| 名稱 | v22.1 → 預檢 | 讀法 |
|---|---|---|
| `IF_PriceRef_Astra` | 8.0356 → 6.272（−21.9%） | Astra 有效混合價（快取降 60% 使降幅大於 20%） |
| `IF_PxEffMix`／`L1_PxEff_2026` | 1.8255 → 1.5609（−14.5%） | 付費組合有效牌價 |
| `L1_M`（及 `_2026Q1`、`_2026Q2`、`_FY2026`、API／Sub／Seat） | 1.4427 → 1.6872（+16.9%） | **機械性**：m＝實收單價 ÷ 有效牌價，分母變小；`L1_M × IF_PxEffMix` 不變（兩版同為 2.63358；原稿寫 2.6337 → 2.6335 為四捨五入誤植，12-04 獨立查核更正） |
| `IF_RevGW_Astra`、`L1_RevGW_Astra_VR200` | −21.9% | 以牌價計的 Astra 每 GW 營收 |
| `IF_RevGWFleet`、`L1_RevGW_Fleet_VR200`、`L1_RevGWFleet_OAI2025` | −14.5% | 以牌價計的機隊每 GW 營收 |
| `IF_GMDefault_Astra` | 0.0704 → **−0.1909** | Astra 預設毛利轉負：牌價降了，但架構（成本側）沿用 GPT-6 Astra，沒有 6.2 的證據 |
| `L1_FleetBreakeven` | 0.1123 → 0.1314（+16.9%） | |
| `L1_LReqFleet_VR200` | 0.3322 → 0.3356（+1.0%） | |
| `IFW_RevGWFront_*_LifeSelf`（四層級）、`IF_AmortRevShare` | +16.9% | 隨 m |
**預檢中沒有變的：** 全部 `L1_RevGW_PQ_*`、`L1_LReqFleet_Full`、`L1_LTotalFleetVDisc`、`L1_M_2025`、`IF_HoldEcon*`、`IF_TokGW_*`、`IF_FullCost*`、四層級前緣模型與 `IF_FrontRef_*`（Astra 前緣仍為 Gemini 4 Neon 2.352；門檻 62，Neon 62 剛好合格）、`GOV_Errors`。
