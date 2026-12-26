# Rubin Ultra 是否由四顆運算晶粒改成兩顆：查證與影響試算

查證日 2026-12-26。只讀；試算在本 repo 的複本做，沒有改任何資料庫。

## 1. 結論

1. **說法可信，但 NVIDIA 未證實。** 「改成兩顆運算晶粒」是 SemiAnalysis 的主張；工商時報在 2026-04-01 更早報導，瑞銀（UBS）4 月報告也同向（二手）。我的信心：量產版是兩顆晶粒約八成五（判斷值，不是算出來的）。
2. **「TrendForce 也這樣說」要打折。** TrendForce 04-01 那篇是新聞轉述工商時報。它自己的 2026-08-04 新聞稿只談 HBM，沒有提晶粒數，並寫「最終規格尚未決定」。所以不是兩個獨立證據。
3. **同時改的還有記憶體。** SemiAnalysis 稱 HBM 由 1 TB 降到 192 GB（8 疊、8 層 HBM4），比現行 Rubin 的 288 GB 還少。這件事比晶粒數更未定：10-26 韓媒仍說 HBM4 與 HBM4E 混用。
4. **對模型：每顆封裝大約減半，但每 GW 不是減半。** 每 GW 的 IT 資本支出 50.1→37.6（−25%）、持有成本 15.35→12.23（−20%）、token 產出 −26%，每百萬 token 成本反而 +7%。兩晶粒版幾乎等於 VR200。
5. **「下游基準都用 VR200，所以不會動」不成立。** Siliconomics、Wattonomics、OpenAI 的 2027 或 2028 年以後基準都有用到 Rubin Ultra（第 6 節）。

## 2. 來源

| 來源 | 日期 | 說了什麼（引號內為原文；其餘為轉述） | 標記 |
|---|---|---|---|
| [NVIDIA GTC 展示，Tom's Hardware 報導](https://www.tomshardware.com/pc-components/gpus/nvidia-demonstrates-rubin-ultra-tray-worlds-1st-ai-gpu-with-1tb-of-hbm4e) | 2026-03-17 | "features four compute chiplets"、"1TB of HBM4E"；Kyber 一架 144 顆封裝。**最強的反面證據**，但早於後續報導 | Interested-party（二手） |
| [NVIDIA 技術部落格](https://developer.nvidia.com/blog/nvidia-vera-rubin-pod-seven-chips-five-rack-scale-systems-one-ai-supercomputer) | 03-16，08-21 修改 | NVL576＝8 個 MGX 機架、每架 72 顆 Rubin Ultra；"Kyber will first be introduced with Vera Rubin Ultra as a standalone NVL144 system"。沒有晶粒數、HBM、功耗 | Interested-party（一手） |
| [工商時報](https://www.ctee.com.tw/news/20260401700077-439901) | 04-01 | 「由市場預期的4顆GPU晶粒下修至2顆」；四顆需 7.5–8 倍光罩面積 | Interested-party（供應鏈匿名） |
| [TrendForce 新聞](https://www.trendforce.com/news/2026/04/01/news-nvidias-rubin-ultra-seen-sticking-to-dual-die-design-on-packaging-constraints-tsmc-3nm-demand-intact/) | 04-01 | "current foundry planning remains focused on a dual-die (2-die) architecture"（轉述上一列） | 同上，不獨立 |
| [Wccftech](https://wccftech.com/nvidias-rubin-ultra-reportedly-scaled-back-to-dual-die-design-instead-of-the-ambitious-four-die-one-amid-supply-chain-concerns/) | 04-01 | 改在電路板上做「2+2」，整體算力不減。若成立，機架總量不變、只是封裝的算法改變 | Interested-party（二手） |
| [SemiAnalysis，Tom's Hardware 報導](https://www.tomshardware.com/tech-industry/artificial-intelligence/nvidia-reportedly-cancels-quad-die-rubin-ultra-gpu-in-favor-of-dual-gpu-design-report-claims-complex-design-purportedly-scrapped-over-manufacturing-execution-concerns) | 06-30 | 四顆改兩顆；記憶體 16 疊改 8 疊（報導推論）；NVIDIA 未回覆 | Interested-party（二手） |
| [Tom's Hardware](https://www.tomshardware.com/pc-components/gpus/nvidias-kyber-rack-for-rubin-ultra-slips-to-2028) | 07-06 | SemiAnalysis：Kyber NVL144 延到 2028，NVL72x2 取消。NVIDIA："Our roadmap is intact"，不說明指哪一版 | Interested-party |
| [轉述 SemiAnalysis 07-29 報告](https://www.bitget.com/asia/amp/news/detail/12560605592001) | 08-03 | 主流版：2 顆晶粒、192 GB、約 21 TB/s、1,800 W；另有 2,600–2,800 W 版；峰值算力與 Rubin 相同（35 PF）；並稱 UBS 04-08 報告也判斷兩顆 | Interested-party（轉載，低可信） |
| [TrendForce 新聞稿](https://www.trendforce.com/presscenter/news/20260804-13166.html) | 08-04 | 評估 8 層 HBM4E、12 層 HBM4、8 層 HBM4；"The final specification has yet to be determined" | Interested-party（研調） |
| [SemiAnalysis 原文](https://newsletter.semianalysis.com/p/long-live-the-short-king-why-4-hi) | 09-13 | "4 compute dies vs only 2 now"；"Rubin Ultra will only feature 192GB of HBM per accelerator" | Interested-party（原文） |
| [TrendForce 轉述 ZDNet Korea](https://www.trendforce.com/news/2026/10/27/news-nvidias-memory-shake-up-rubin-ultra-rethinks-12-hi-hbm4e-for-8-hi-hbm4-rubin-gpu-bandwidth-cut-13/) | 10-27 | 可能混用 8 層 HBM4 與 HBM4E，2Q27 出貨 | Interested-party（二手） |
| [NVIDIA 法說逐字稿](https://singjupost.com/nvidia-q3-fy27-earnings-call-transcript/) | 11-17 | "We remain on track to launch Vera Rubin Ultra next year"。沒提晶粒數、HBM、Kyber。**目前找到的 NVIDIA 最新說法** | Interested-party（一手說法） |

- **已搜尋、未找到（不等於不存在）**：NVIDIA 對兩顆晶粒的確認或明確否認、最終規格表、Rubin Ultra 機架售價、NVIDIA 公布的單架功率。CES 2026 只查到 Rubin 發表資料，未逐字核對有無提到 Rubin Ultra。
- **反面證據**：NVIDIA 從未公開撤回四顆晶粒的展示；「路線圖不變」的說法是籠統回應，不能當成否認或承認。

## 3. 模型現行輸入（Tokenomics `data/inputs/spec_rack.csv` 等）

模型沒有「每封裝幾顆晶粒」這個輸入；四顆只寫在 `gov_map.csv` GM104 的說明（「4 die 對 Rubin 2 die」），數值則直接取 VR200 的兩倍。機架形式已經是「MGX NVL 單架，72 GPU」，不是 Kyber，所以 Kyber 延後不影響這一欄。

| 項目 | 現值 | 模型標記 |
|---|---|---|
| 峰值算力（NVFP4） | 70 PF（2×35） | Derived |
| HBM 容量／頻寬 | 1,024 GB／32 TB/s | 標記空白（來自 GTC 2025） |
| 封裝功率 | 3,600 W | Interested-party，說明欄寫「推估」 |
| 單架功率 低／基準／高 | 300／340／454 kW | Derived／Assumed |
| 單架價格 低／基準／高 | 12.6／16.8／21.0 百萬美元＝VR200 的 1.5／2／2.5 倍 | 低、高為 Assumed；2 倍直接寫在公式裡 |

## 4. 兩晶粒版的建議值（低／基準／高）

| 項目 | 低 | 基準 | 高 | 標記與理由 |
|---|---|---|---|---|
| 運算晶粒 | 2 | 2 | 4 | Interested-party；高＝GTC 展示版 |
| 峰值算力 PF | 35 | 35 | 35 | Analogy：與 Rubin 同為兩顆晶粒；四晶粒情境才用 70 |
| HBM GB | 192 | 192 | 384 | Interested-party；384＝12 層 HBM4E、8 疊 |
| HBM 頻寬 TB/s | 19.2 | 21 | 32 | 基準 Interested-party（轉載）；低＝類比 Rubin 下修後的值；高＝8 疊 × 2,048 條線 × 約 16 Gbps（Derived） |
| 封裝功率 W | 1,800 | 1,800 | 2,700 | Interested-party（轉載）；高＝2,600–2,800 中點 |
| 單架功率 kW | 188 | 227 | 256 | 低、基準 Analogy（VR200 省電／高效能設計）；高 Derived（非 GPU 約 61＋72×2.7） |
| 單架價格（VR200＝1） | 0.90 | 1.00 | 1.25 | Assumed：HBM 變少會壓低，NVL576 互連與高功耗版會拉高；沒有報價 |

算力另含 FP8 17.5 PF、BF16 4 PF（同樣減半）。功率基準用 227 kW，是為了跟模型的 VR200 基準同口徑；若採 1,800 W 省電設計，應看 188 kW 那欄。

## 5. 舊值與新值（複本重算；基準成本、Sol 層級）

未改輸入的複本，49 個模組重算後與現行結果檔完全相同；改 Rubin Ultra 後，其他世代的結果沒有變動。

| 輸出 | 現行 | 兩晶粒基準 | 188 kW、384 GB、32 TB/s | 256 kW、19.2 TB/s | 方向（基準） |
|---|---:|---:|---:|---:|---|
| 每封裝運算晶粒 | 4 | 2 | 2 | 2 | −50% |
| 每封裝 HBM GB | 1,024 | 192 | 384 | 192 | −81% |
| 每封裝功率 W | 3,600 | 1,800 | 1,800 | 2,700 | −50% |
| 每 GW 封裝數 | 194,760 | 291,744 | 352,296 | 258,696 | +50% |
| 每 IT GW 的 IT 資本支出（十億美元） | 50.09 | 37.59 | 45.39 | 33.33 | −25% |
| 含廠房 12.67 的合計 | 62.76 | 50.26 | 58.06 | 46.00 | −20% |
| 年持有成本（十億美元／GW） | 15.35 | 12.23 | 14.18 | 11.16 | −20% |
| 年 token 產出（10¹¹ 百萬 token／GW） | 4.344 | 3.222 | 3.929 | 2.849 | −26% |
| 服務成本（美元／百萬 token，輸入輸出混合） | 0.0590 | 0.0633 | 0.0602 | 0.0653 | +7% |
| 其中輸出 token（滿載） | 0.261 | 0.281 | 0.267 | 0.290 | +8% |

- 價格單獨變動（227 kW）：0.90 倍→資本支出 33.8、持有成本 11.3、每百萬 token 0.0585；1.25 倍→46.9、14.6、0.0754。價格是成本能否反轉的關鍵，而它完全是假設。
- 各層級 token 產出：Luna −25%、Terra −26%、Astra −25%。

**為什麼每 GW 會變（看比例，不看單顆）**

- **算力／瓦下降**：現行 70 PF×72÷340 kW＝14.8 PF/kW；兩晶粒 11.1，−25%。原因是舊值假設算力 2 倍，機架功率只有 1.5 倍。這個優勢本來就是推導出來的，沒有實測。
- **機架售價／瓦下降**：49.4→37.0 千美元/kW，−25%。同樣來自「價格 2 倍、功率 1.5 倍」。所以 50.09 不是證據支持的數字，四晶粒版本身也不穩。
- **HBM／瓦下降 72%**（217→61 GB/kW），但 token 產出幾乎不受影響：模型在這些設定下受算力與速度要求限制，不是記憶體容量。長上下文或快取很大的工作可能不同，本次沒試。
- **廠房 12.67 不變**：按每 MW 計，與晶片無關。
- 未計入：NVL576 大域互連的速度好處、電路板「2+2」方案、校準係數可能改變。

## 6. 誰在用 Rubin Ultra（company-models，非快照檔）

| 使用者 | 2027 年起基準用法 | 若改兩晶粒（一階估算，顆數不變） |
|---|---|---|
| Siliconomics | 顆數 2027／28／29＝0.196／2.0／2.3 百萬；每顆 IT 資本支出 257 千美元讀 Tokenomics；HBM 每顆 1,024 GB 是自己的輸入。**VR200 只是換算 GW 的分母** | 原始部署 GW：2027 30.5→29.8（−2%）、2028 52.8→46.0（−13%）、2029 60.1→52.3（−13%）；2028 HBM 出貨基準 6.71→約 5.46 EB（−19%，用 192 GB） |
| Wattonomics | 新增 GW 占比由 Siliconomics 顆數推出：2027 約 6%、2028–29 約 30%，2030 起沿用 | 2028–29 NVIDIA 每 GW IT 資本支出 41.3→37.6（−9%） |
| OpenAI | 「下一代」占實體 GW：2028／29／30＝5%／10%／20% | 小幅影響產能與成本，未重算 |
| NVIDIA | 模組售價＝Rubin 的 75/55 倍（自己的 Assumed） | 不會自動跟著改，要另外決定 |
| 台積電、網通、日月光、愛德萬、健策等 | 每片封裝 4 顆、測試時間 1.7 倍、「4 顆晶粒＋16 疊」等假設 | 需逐一改，方向多為每顆內容下降 |
| CoreWeave、Nebius、Oracle、Microsoft、Amazon、Meta | 自己的世代表只到 VR200 | 直接計算不動；讀 Wattonomics 數值的部分可能間接變動 |

Siliconomics 與 Wattonomics 讀的是固定版本的 Tokenomics 快照，更新快照前不會變。2028–29 的 GW 基準另有協調係數，實際變動要重建後才知道，上表不是正式結果。

## 7. 建議

1. **現在不改 Tokenomics 基準，先加「兩晶粒」情境**，用第 4 節的值並列。理由：價格沒有任何來源，它單獨就能讓每百萬 token 成本由 +7% 變成 −1% 或 +28%；NVIDIA 也未公布規格。
2. **但現行基準應標成「2026-03 展示版，可能過時」**，而且不宜再拿 50.09 當 Rubin Ultra 的可靠值。若必須只選一個值，我會選兩晶粒版，因為現有證據多數指向它。
3. **Siliconomics 的 1,024 GB 是最該先處理的一格**：TrendForce 與韓媒也支持 HBM 會縮水，且它直接影響 2028 年記憶體需求。建議先加低端 192、中間 384。
4. **改基準的條件**：NVIDIA 公布規格（下一個主要機會是 GTC 2027），或出現機架報價加上另一個獨立來源確認晶粒數。
5. 另發現：NVIDIA 網頁上的現行 Rubin HBM 頻寬據報已由 22 改為 19.2 TB/s（[TrendForce 10-27](https://www.trendforce.com/news/2026/10/27/news-nvidias-memory-shake-up-rubin-ultra-rethinks-12-hi-hbm4e-for-8-hi-hbm4-rubin-gpu-bandwidth-cut-13/)），模型仍用 22，應另案查證。
