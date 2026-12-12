> 查證日期：2026-12-12
> 性質：唯讀查證，未改模型
> 讀取等級說明：外部網頁多為摘要工具讀一次（等級 3），未逐字複核
# P0-A 查證報告：NVIDIA 各世代「晶片 → 機櫃 → 1 GW」token 產出，與外部實測對照

（唯讀查證，2026-12-12。本工作適用 company-models/docs/plan/高不確定性預估工作原則.md：證據到哪裡判斷到哪裡；追求真理也要追求 CP 值。本報告只做量測，不建議直接改值。）

## 0. 先講結論（五句話）

1. **模型的 GB200、GB300、VR200 互動服務數字，有外部量測支持「量級」**：同條件下模型大約是公開實測的 0.6–0.9 倍，偏保守。這些實測多半由 NVIDIA 送測，或在 NVIDIA 參與的條件下測得，**沒有一筆是完全獨立的實測**。GB300 的點本身就是校準點，所以不算驗證。
2. **Hopper「模型只有實測 0.26–0.27 倍」，只在「低每用戶速度（10–21 tok/s）、大批次、只算 decode」的條件下成立。** GB200 在同樣條件下也只有 0.30 倍（Checks V8），所以這不是 Hopper 特有的問題，是模型的效率係數 η_d 在大批次下偏低（GB300 擬合點是 72／130 tok/s 的小批次）。在互動速度（45–100 tok/s/user）下，用模型公式算 DeepSeek-R1 的 H100 值，結果非常不穩定：**有 MTP 時比 InferenceX 高 2.4–4.2 倍，沒有 MTP 時直接「達不到 SLO」**（產出 0）。所以 Hopper 欄不該只標「保守下界」，應改標「方向不定」。
3. **跨世代的比值比絕對值可靠。** SemiAnalysis AgentX 在 100 tok/s/user、DeepSeek V4-Pro、同一種 token 計法下量到：VR200 是 GB300 的 2.09 倍（每 MW），GB300 是 H200 的 12.6 倍。模型 Sol 層（43 tok/s/user）每 GW 的比值是：VR200 對 GB300 1.50 倍，GB300 對 H100 6.3 倍。方向一致，模型偏保守；落差是否來自互動速度不同，目前分不出來。
4. **「每度電效能 2 倍」和模型「每 GW 5 倍」不是同一種口徑。** 2 倍接近「同精度峰值算力每瓦」或「不限延遲的離線吞吐」：MLPerf Llama 2 70B Offline 每 GW 約 2.7 倍。5 倍是「互動 SLO 下的 token」：NVIDIA 自己的 GTC 2025 投影片，在相同互動性下約 4.6 倍。就互動服務而言，5 倍比較站得住；2 倍若指的是峰值或離線吞吐，也成立。
5. **最划算的補證**：GB200、GB300 用 InferenceX 免費頁面上 DeepSeek-R1 FP8 8k/1k 的同條件曲線（含 H100、H200、B200、GB200），由模型公式逐點重算，比 0.5–2.0 帶（下面第 4 節有試算）。VR200 等 MLPerf v6.2 的正式（非預覽）結果，或 InferenceX 公開 VR200 R1 8k/1k 曲線。

---

## 1. 表一：模型現值（v22.6，互動服務口徑＝Perf 頁；100% 利用率；1 GW＝IT 電力）

口徑說明：
- 「總 token」＝輸入＋輸出；輸入中 55% 為快取命中（Cap_In!C13 B4_CacheHit＝0.55，Assumed）。
- 參考任務的輸入／輸出長度（Serving 第 23–24 列）：Luna 8K/1K、Sol 16K/2K、Terra 16K/2K、Astra 32K/4K。因此總 token 約 89% 是輸入。
- 每 GW 機櫃數＝920 MW（扣 8% 機櫃外 IT 電力）÷ 每櫃配電設計功率（DC_Cost 第 9–12 列）。
- 各層級的每用戶速度下限：Luna 84.3、Sol 43.3、Terra 67.4、Astra 40.8 tok/s（Serving!C21:F21）。

### 1a. 硬體與機櫃

| 世代 | 每顆 GPU 功耗（Spec_Rack 第 33 列，只供能量估算） | 每櫃 GPU | 每櫃配電設計功率 基準（低–高）（Spec_Rack 第 8–10 列） | 每 GW 機櫃數（Interface 第 6 列） | 每 GW GPU 數（Interface 第 7 列） |
|---|---|---|---|---|---|
| H100（4 台 HGX 視為一櫃） | 700 W | 32 | 41 kW（38–44） | 22,439 | 718,048 |
| GB200 NVL72 | 1,200 W | 72 | 132 kW（120–140） | 6,969 | 501,768 |
| GB300 NVL72 | 1,400 W | 72 | 136 kW（132–140） | 6,764 | 487,008 |
| VR200 NVL72 | 1,800 W | 72 | 227 kW（188–230） | 4,052 | 291,744 |

注意：機櫃數按「設計功率」計，平均用電只有設計功率的 80%（Perf 第 115 列：H100 32.8 kW、GB200 105.6 kW）。

### 1b. token 產出

- 每櫃總 tok/s 來源：Perf 第 95 列＝Interface IF_TokRack_*（第 19、29、39、386 列）。
- 每顆 tok/s＝每櫃 ÷ 每櫃 GPU 數（Derived）。
- 每 GW 每年來源：Perf 第 98 列＝IF_TokGW_*（Interface 第 21、31、41、388 列）。
- 括號內為其中的輸出（decode）token：Perf 第 96、99 列。
- 「每 MW 每秒」＝每 GW 每年 ÷ 3,153.6 萬秒 ÷ 1,000，用來與外部數字對照。

| 世代 | 層級 | 每顆每秒 總（輸出） | 每櫃每秒 總（輸出） | 每 GW 每年 總（輸出） | 每 MW 每秒 總 |
|---|---|---|---|---|---|
| H100 | Luna | 5,835（648） | 186,717（20,746） | 1.32×10^17（1.47×10^16） | 419 萬 |
| H100 | Sol | 1,485（165） | 47,531（5,281） | 3.36×10^16（3.74×10^15） | 107 萬 |
| H100 | Terra | 2,322（258） | 74,315（8,257） | 5.26×10^16（5.84×10^15） | 167 萬 |
| H100 | Astra | 301（33） | 9,622（1,069） | 6.81×10^15（7.57×10^14） | 22 萬 |
| GB200 | Luna | 41,533（4,615） | 2,990,375（332,264） | 6.57×10^17（7.30×10^16） | 2,084 萬 |
| GB200 | Sol | 10,346（1,150） | 744,927（82,770） | 1.64×10^17（1.82×10^16） | 519 萬 |
| GB200 | Terra | 16,642（1,849） | 1,198,210（133,134） | 2.63×10^17（2.93×10^16） | 835 萬 |
| GB200 | Astra | 2,128（236） | 153,224（17,025） | 3.37×10^16（3.74×10^15） | 107 萬 |
| GB300 | Luna | 55,485（6,165） | 3,994,903（443,878） | 8.52×10^17（9.47×10^16） | 2,702 萬 |
| GB300 | Sol | 13,825（1,536） | 995,428（110,603） | 2.12×10^17（2.36×10^16） | 673 萬 |
| GB300 | Terra | 22,206（2,467） | 1,598,824（177,647） | 3.41×10^17（3.79×10^16） | 1,081 萬 |
| GB300 | Astra | 2,556（284） | 184,042（20,449） | 3.93×10^16（4.36×10^15） | 124 萬 |
| VR200 | Luna | 133,610（14,846） | 9,619,924（1,068,880） | 1.23×10^18（1.37×10^17） | 3,898 萬 |
| VR200 | Sol | 34,671（3,852） | 2,496,284（277,365） | 3.19×10^17（3.54×10^16） | 1,011 萬 |
| VR200 | Terra | 55,523（6,169） | 3,997,668（444,185） | 5.11×10^17（5.68×10^16） | 1,620 萬 |
| VR200 | Astra | 7,568（841） | 544,867（60,541） | 6.96×10^16（7.74×10^15） | 221 萬 |

補充：
- 物理量不隨成本情境變，所以 Interface 低／基準／高三欄同值，15 格實際上是 5 個數。
- Interface 第 2 列（v15.0／v15.1）原文：Hopper 欄是「保守下界（模型約為獨立實測的 0.26–0.27 倍）」；GB200、GB300、VR200、Rubin Ultra 欄「亦屬『未獨立驗證』（Calib D67:G67 倍數沿用 1）」。

### 1c. 這些數字怎麼來的（只列承重環節）

- **唯一的實測錨點**：GB300 上 InferenceX 的兩點（DeepSeek V4-Pro、FP4、8K/1K）。
  - 72 tok/s/user 時 9,342 tok/s/GPU，130 tok/s/user 時 3,405 tok/s/GPU。
  - 兩點聯立解出 η_d＝3.58%、每層固定延遲 161 µs（Calib 第 14–17、60–62 列）。
- **其他世代**：都是「GB300 擬合值 × 世代倍數」（Calib 第 67–69 列）。
  - Hopper：η_d 倍數 1.2（Derived，粗略）、每層延遲倍數 1.5（v5.5 建檔時倒推，Excel 內沒有公式關聯）、η_p 倍數 0.5（倒推）。
  - GB200：η_d 倍數 1.15（MLPerf v6.0 同軟體配對，E389）。
  - VR200：沿用 1（Analogy）。
- **峰值算力**（Spec_Rack 第 23 列）：H100 FP8 1.979 PF、GB200 NVFP4 10 PF、GB300 15 PF、VR200 35 PF（dense，NVIDIA 規格，Interested-party）。

---

## 2. 表二：外部實測

標記：V＝Verified，IP＝Interested-party，D＝Derived。
「讀法」：本機＝活頁簿或本機證據檔已登錄（沿用其讀取等級）；WF1＝本次 WebFetch 摘要一次。

### 2a. 活頁簿已登錄（先列）

| # | 世代 | 實測 | 模型／精度／條件 | token 口徑 | 來源與讀法 | 標記 |
|---|---|---|---|---|---|---|
| A1 | GB300 | 9,342／3,405 tok/s/GPU @72／130 tok/s/user | DS V4-Pro、FP4、8K/1K、MTP | 總 token（Calib 第 21 列判讀） | InferenceX compare-per-dollar（E202／E203；本機，chat 端內插值） | IP（SemiAnalysis；廠商捐贈機台）——**校準點，不是驗證** |
| A2 | GB300 | 11,200 @50 | 同上，SGLang | 總 | SRC_PERF_004（E474 同源 11,812 @41） | IP |
| A3 | GB300／GB200 | 6,182／2,189 @27（舊軟體，無 MTP） | V4-Pro、FP4、vLLM | 總 | InferenceX 部落格（E475 確認） | IP |
| A4 | GB300 | 3,521 輸出 tok/s/GPU（interactive，TPOT p99 15 ms） | DeepSeek-R1、MLPerf v6.1 | 輸出 | MLCommons（Calib C120；Checks V4） | IP（NVIDIA 送測；MLCommons 稽核） |
| A5 | GB200 | 3,338 輸出（interactive） | R1、MLPerf v6.0 | 輸出 | Calib D120；V5 | IP |
| A6 | VR200 | 9,066 輸出（interactive，預覽類） | R1、MLPerf v6.1 | 輸出 | Calib E120；V6；E245 讀 summary.csv 原文 | IP（NVIDIA；Nebius 為第二提交者） |
| A7 | GB300／GB200 | server 5,562／4,668；offline 8,987／6,752 | R1、MLPerf v6.0 | 輸出 | V2、V3、V20、V21 | IP |
| A8 | H200 | server 556 | R1、NVIDIA 自測，未經 MLCommons | 輸出 | SRC_PERF_060（SL46-23 更正） | IP |
| A9 | H100 | decode 2,785 tok/s/GPU（ITL 約 100 ms＝10 tok/s/user） | DS-V3 規模、96×H100、輸入 2K | 只算 decode GPU | LMSYS（V7） | IP（Atlas Cloud） |
| A10 | H800 | decode 1,850（24 小時平均，約 21 tok/s/user）；校準點 2,324（批次 128） | DS V3/R1 線上 | decode | DeepSeek 一手（V15、E460） | IP（DeepSeek 自揭） |
| A11 | GB200 | decode 13,386（NVFP4，無 TPOT 限制）；vLLM 10.1K | R1、2K 輸入 | decode | LMSYS（V8）；vLLM（E470） | IP |
| A12 | VR200 | 每 GPU 170 萬 tok/s @387 tok/s/user（P90）；GB300 同模型 95.4 萬 @196 | DS V4.1-Flash、AgentX、前綴命中 96.5–97% | **含快取輸入**（「counts cached input, uncached input and output tokens」） | vLLM 部落格 2026-11-12（E582）；本次 WF1 重讀確認「1.7M tokens/s per GPU」是每 GPU，不是每櫃 | IP（Inferact／vLLM；NVIDIA 提供機台並參與優化） |

### 2b. 本次新補

| # | 世代 | 實測 | 條件 | 口徑 | 來源（發布者、日期）、讀法、短引 | 標記 |
|---|---|---|---|---|---|---|
| B1 | GB200 對 H100 | GB200 NVL72：6,310／5,707／4,728 tok/s/chip；H100：554／224／149（@54／77／100 tok/s/user） | DeepSeek-R1、FP8、8k/1k | 頁面沒寫（見第 3 節推論：應為總 token） | https://inferencex.semianalysis.com/compare/deepseek-r1-gb200-vs-h100/8k-1k （SemiAnalysis，頁面只標 ©2026；讀法 WF1；頁面自稱「Interpolated from real benchmark data」，且是「Unofficial Deployment…may be out of date」） | IP（SemiAnalysis）。頁面上 GB200 的 tok/s/MW（約 2,300 萬）換算成每顆只有 0.27 kW，明顯不合理，**MW 欄不採用** |
| B2 | B200 對 H100 | B200：5,215／2,846／1,429；H100：739／281／154（@45／71／97） | 同上 | 同上 | https://inferencex.semianalysis.com/compare/deepseek-r1-b200-vs-h100/8k-1k （WF1）。H100 tok/s/MW 539,778 ⇒ 每顆全口徑約 1.37 kW（Derived） | IP |
| B3 | H100 | 231／148／99／51.4 @30／50／75／100 | R1、FP8、8k/1k、Dynamo SGLang；跑測日期 2026-02-08～02-13 | 沒寫 | https://inferencex.semianalysis.com/run/deepseek-r1-on-h100 （WF1）。**與 B2 同站，但在 50 tok/s 附近差約 4 倍**（148 對約 600），推測是框架子集不同 | IP；同站內不一致，降為低信度 |
| B4 | VR200／GB300／B200／H200 | 每 MW 每秒總 token（@100 tok/s/user）：VR200 5,940 萬；GB300 2,850 萬（SGLang）、2,110 萬（TRT-LLM）；B200 695 萬；H200 FP8 226 萬。@150：VR200 約 3,700 萬，約為 GB300 的 7.2 倍 | DS V4-Pro、AgentX 代理型工作負載、InferenceX Preview、預發布軟體、部分點內插 | 「total tok/s/MW」，公開段落沒寫是否含快取 | https://newsletter.semianalysis.com/p/vera-rubin-nvl72-agentic-inference （SemiAnalysis，2026-09-14；WF1，只讀公開段落，付費牆後沒讀）。短引「Rubin delivers approximately 59.4 million total tok/s/MW」 | IP（SemiAnalysis，自己量測；同文否認 NVIDIA 的「3x」說法） |
| B5 | VR200 對 GB300 | 每 MW：@110 tok/s/user 2 倍、@130 10 倍、@160 30 倍；GB300 對 H200 NVL8「up to 15x」每 MW（V4 Pro） | AgentX；「pending SemiAnalysis review」 | 沒寫 | https://developer.nvidia.com/blog/nvidia-vera-rubin-and-blackwell-set-a-new-standard-for-agentic-ai-performance-per-watt/ （NVIDIA，2026-08-24，2026-10-29 修改；WF1） | IP（NVIDIA 本人說） |
| B6 | Blackwell 對 Hopper | H100 約每 MW 200 萬 tok/s；Blackwell 同「smartness」920 萬 ⇒ 4.6 倍（Derived）。投影片另稱推理模型 40 倍 | GTC 2025 主題演講投影片 | 沒寫 | https://blog.glennklockwood.com/2025/03/gtc-2025-recap.html （Glenn Lockwood 轉述，2025-03；WF1）。作者評論：25–40 倍用的是「goofy metric」，「overstates…by a power of two」 | IP（NVIDIA 投影片）；轉述者有評論，屬作者推論 |
| B7 | GB300 對 Hopper | 每 MW「up to 50 times」 | 代理／程式助理；未寫模型與互動性 | — | https://futuretimeline.net/blog/2026/02/17-nvidia-50x-ai-performance-blackwell-ultra.htm （2026-02-17 轉述 NVIDIA；WF1） | IP（NVIDIA，經媒體轉述） |
| B8 | H100／GB200／GB300 | Llama 2 70B Offline 每顆：H100 3,066（MLPerf v4.1，已驗證 ID 4.1-0043）；GB200 12,022；GB300 15,200（每櫃 1,100,948，**未經 MLCommons 驗證**，Signal65 見證） | dense 70B、FP4（Blackwell）、無延遲限制 | 輸出 token | https://techcommunity.microsoft.com/blog/azurehighperformancecomputingblog/-/4466080 （Microsoft Azure，2025-11-03；WF1） | IP（Microsoft／NVIDIA）；H100 值為 MLCommons 已驗證 |

**找不到的項目**：
- **不屬任何廠商或其合作方的 GB200、GB300、VR200 互動吞吐**：找不到。搜過的關鍵字：InferenceMAX DeepSeek R1 H100 H200 tok/s per GPU；InferenceMAX token throughput definition；AgentX token ratio cache；Vera Rubin throughput per GPU。搜過的站：inferencex、newsletter.semianalysis、vllm.ai、developer.nvidia.com、techcommunity.microsoft。
  - 所有外部點的提交者或測試方，不是 NVIDIA，就是與 NVIDIA 合作的軟體方、雲廠商，或 SemiAnalysis（廠商捐贈機台）。
  - 這是資料本身的性質（目前就是如此），不等於永遠不存在。
- **InferenceX 預設吞吐究竟算總 token 還是只算輸出**：頁面沒有寫。glossary 頁只定義兩種都有。
  - 我沒有讀到原始定義，屬「沒找到」。
  - 用一致性推回去的結果見第 3 節。
- （此處一段涉及非公開文件，已移除，不進公開 repo）

---

## 3. 表三：對照（換到同口徑）

### 3a. 換算方法

**方法甲**：用活頁簿的同一套 Perf 公式（Perf 第 75–95 列），在外部實測的條件下逐點重算。
- 模型與工作負載：DeepSeek-R1 架構，取 Calib 第 100–114 列。
- 精度：H100 FP8，峰值 1.979 PF；GB200 FP8，峰值 5 PF（Spec_Rack 第 40 列）；GB200 FP4，峰值 10 PF。
- 長度與快取：8K/1K，快取命中 0（InferenceX 為隨機資料，Assumed）。
- 效率係數照採用值：η_d、每層延遲、η_p 取 Calib 第 70–72 列。
- MTP 有／無各算一次。
- 我是在本機用 Python 重寫公式來算，不是跑 LibreOffice。程式抽查：Perf!C80（Hopper Luna 每序列算力項 1.546 ms）重算相符。
- 限制：Calib 的 GB200 η_d 是在 FP4 峰值下擬合的，套到 FP8 峰值上屬 Assumed。

**方法乙**：只比「跨世代比值」。同一工作負載下，token 計法、快取命中率都會抵銷。

### 3b. 方法甲結果（模型公式重算值 ÷ InferenceX，以每顆總 tok/s 計）

| 世代 | 每用戶速度 | InferenceX | 模型重算（有 MTP） | 比值 | 模型重算（無 MTP） |
|---|---|---|---|---|---|
| H100 FP8 | 54 | 554 | 1,327 | **2.4** | 達不到 SLO（0） |
| H100 FP8 | 77 | 224 | 937 | **4.2** | 達不到 SLO |
| H100 FP8 | 100 | 149 | 380 | **2.6** | 達不到 SLO |
| GB200 FP8 | 54 | 6,310 | 4,958 | **0.79** | 3,077（0.49） |
| GB200 FP8 | 77 | 5,707 | 4,227 | **0.74** | 達不到 SLO |
| GB200 FP8 | 100 | 4,728 | 3,408 | **0.72** | 達不到 SLO |

**InferenceX 口徑的推論（Derived）**：若把 InferenceX 當成「只算輸出 token」，GB200 的比值會掉到 0.08–0.09。這和 MLPerf interactive（輸出口徑，模型 ÷ 實測 0.57）矛盾。當成「總 token」則前後一致。所以判斷 InferenceX 預設為總 token，與 Calib 第 21 列的既有讀法相同。
- 證據等級：Derived，只有 1 條路徑。

### 3c. 各世代對照摘要

| 世代 | 已有點（模型 ÷ 實測） | 我的判讀 |
|---|---|---|
| H100 | 低速大批次：V7 0.27、V15 0.27、V22 0.50（批次口徑）；MLPerf server V1 1.22（H200，NVIDIA 自測）；互動速度（方法甲）：有 MTP 2.4–4.2、無 MTP 為 0 | **方向不定**：低速低估約 4 倍，互動速度可能高估 2–4 倍或歸零。「保守下界」標籤只在低速成立 |
| GB200 | 互動：MLPerf V5 0.57、InferenceX（方法甲）0.72–0.79；server V2 0.82；低速大批次 V8 0.30；舊軟體 V14 4.49 | 互動口徑模型偏保守 0.6–0.8 倍，**2 條路徑**（MLPerf、InferenceX），都屬 IP |
| GB300 | 校準點 A1（擬合，比值 1.00）；樣本外 V12 0.99（同平台）；MLPerf V4 0.70、V3 0.90；offline V21 0.65 | 校準點不算驗證；能算獨立的只有 MLPerf（NVIDIA／Nebius 提交），比值 0.70–0.90 |
| VR200 | MLPerf v6.1 預覽 V6 0.69；VR200 ÷ GB300 比值：模型 2.53，MLPerf 2.57（Calib 第 150–151 列） | 只有預覽類（NVIDIA、Nebius 提交）。比值吻合，絕對值偏保守 |

### 3d. 方法乙：跨世代每 MW 比值

| 比較 | 外部 | 模型（每 GW 總 token） |
|---|---|---|
| VR200 ÷ GB300 | AgentX @100 tok/s/user 2.09（B4）；NVIDIA @110 2 倍、@160 30 倍（B5）；MLPerf v6.1 每 GPU interactive 2.575，換成每瓦約 1.54（Derived：每顆 IT 功率比 227/72 ÷ 136/72＝1.67） | Luna 1.44、Sol 1.50、Astra 1.77 |
| GB300 ÷ Hopper | AgentX GB300 ÷ H200 @100 12.6（H200 比 H100 強）；NVIDIA「up to 15x」（對 H200）、「up to 50x」 | Luna 6.4、Sol 6.3、Astra 5.8 |
| GB200 ÷ H100 | InferenceX R1 FP8 每顆 11 倍（@54）至 32 倍（@100）；換每瓦約 7–20 倍（Derived，H100 全口徑 1.37 kW、GB200 約 1.8–2.1 kW）；GTC 2025 投影片 4.6 倍（每 MW）；MLPerf Llama 70B Offline 每顆 3.9 倍，換每 GW 2.7 倍 | Luna 4.97、Sol 4.87、Astra 4.95 |

**落差在哪**：
- 模型的世代比值在互動口徑下偏小，在離線口徑下偏大。
- 外部比值隨每用戶速度急升；模型的 SLO 只有 40–84 tok/s，落在曲線較平的一段。

**數字是否該修**：VR200 Sol 1.50 倍，和 MLPerf 換成每瓦的 1.54 倍接近；與 AgentX 2.09 倍差 1.4 倍，但兩者互動速度不同（43 對 100）。依原則二的停損點，目前沒有改值的理由。

### 3e. 三個特別問題

**(a) Hopper 只有實測 0.26–0.27 倍：根據與原因**

- **根據**：
  - Decisions SL46-13（v15.0，2026-10-17，Andy 13:39「照預設」）原文要點：「Hopper 的 η 倍數 1.2（Derived）與獨立驗證失敗（V7、V8、V15、V14）已被揭露與計數；對外引用 Hopper 吞吐標『保守下界』，另找獨立依據……數值不改」。
  - 0.26–0.27 這個數字來自 Calib 第 195 列：V15 0.266（DeepSeek H800 線上服務 1,850）、V7 0.267（LMSYS H100 2,785）。
- **原因**（Calib 第 197–204 列、BB-G2 已有記錄，我補判讀）：
  - 在 Hopper 參數下，**EP 通訊項 0.30 ms／序列、每層延遲 242 µs（倒推值 1.5 倍）設下天花板**。Calib C199–C200：η_d 再大，產出上限也只有目標的 0.94（DeepSeek 校準點）、0.46（V15）、0.61（V7）。也就是說，問題出在 Hopper 的通訊與延遲假設，不是算力效率。
  - **GB200 在同類條件也只有 0.30（V8）**，顯示「小批次擬合的 η_d 套到大批次」是跨世代的共同偏差。Perf_Batch 已另設批次倍數 CAL_BatchEtaD（GB200 2.05）處理，但服務側 Perf 沒有。
- **新發現**：在互動速度下，Hopper 的結果幾乎完全由 MTP 決定（有 MTP 是 InferenceX 的 2.4–4.2 倍，沒有 MTP 是 0）。所以「保守下界」只對低速大批次成立；在 Luna、Sol 這類互動 SLO 下，方向不定。

**(b) GB200、GB300、VR200 有沒有獨立實測**

- **嚴格意義的獨立（非 NVIDIA、非其合作方）**：三者都沒有。
- **可用的「非 NVIDIA 本人」量測**：
  - GB200：SemiAnalysis InferenceX（B1）、CoreWeave MLPerf（V2 第二來源 4,868）、LMSYS。
  - GB300：Nebius MLPerf 72 GPU 7,994、9,360；SemiAnalysis（但 GB300 是校準來源，與模型不獨立）。
  - VR200：Nebius MLPerf v6.1 預覽、SemiAnalysis AgentX Preview（B4，預發布軟體、部分點內插）、vLLM（A12，含 97% 快取，無法換成模型口徑）。

**(c)「新晶片每度電約 2 倍」對模型「GB200 每 GW 約 H100 的 5 倍」**

| 口徑 | GB200 ÷ H100（每單位電力） | 算法與來源 |
|---|---|---|
| 同精度（FP8）峰值算力每瓦 | 每 GW 1.77 倍 | 每 GW 峰值 FP8：50.2 萬顆 × 5 PF＝2.51 EF，對 71.8 萬顆 × 1.979 PF＝1.42 EF；Spec_Rack 第 40 列，Derived |
| 晶片功耗口徑 | 1.47 倍 | 5 PF ÷ 1,200 W 對 1.979 PF ÷ 700 W |
| 含 FP4 的峰值算力 | 每 GW 3.5 倍 | 同上，GB200 改用 FP4 峰值 |
| 不限延遲的離線吞吐（Llama 2 70B） | 每 GW 約 2.7 倍 | 每顆 12,022 ÷ 3,066＝3.92，× 每 GW GPU 數比 0.70（B8） |
| 互動 SLO 下的 token | GTC 投影片 4.6 倍（B6）；InferenceX 每瓦約 7 倍以上（B1，Derived）；模型 4.9–5.0 倍 | 模型拆解：每顆 7.1 倍＝峰值 5.05 倍（FP4 對 FP8）× 其他 1.4 倍（NVLink 72 顆域：EP 頻寬 0.9 對 0.05 TB/s、每層延遲 161 對 242 µs、HBM 186 對 80 GB），再 × 每 GW GPU 數 0.70 |

判讀：
- 「2 倍」最接近「同精度峰值每瓦」或「離線吞吐」（1.5–2.7 倍）。
- 模型「5 倍」是互動 SLO 下的 token 產出，外部 IP 證據在 4.6 倍到 20 倍以上，所以 5 倍偏中間保守。
- 兩者不是互相矛盾，而是量的東西不同。用於「每 GW token 營收」時，5 倍比較站得住。
- （此處一段涉及非公開文件，已移除，不進公開 repo）

---

## 4. 結論：哪些格子有支持、哪些只是推算、哪些該修

| 格子 | 狀態 | 證據等級／有效獨立路徑數 | 最划算補證（首選） | 次佳 | 第三 |
|---|---|---|---|---|---|
| GB300 各層級（IF_*_GB300） | **有實測支持，但含擬合成分**：校準點來自 InferenceX；MLPerf 的 0.70–0.90 偏保守 | IP；擬合外有 1 條路徑（MLPerf；NVIDIA 與 Nebius 算同一路徑的兩位提交者） | 讀 InferenceX 免費 GB300 R1 FP8／FP4 8k/1k 曲線，用方法甲逐點比 0.5–2.0 帶（不重擬合；成本約 1 小時） | MLPerf v6.1 Nebius 72 GPU interactive 列（已在 summary.csv，只需再讀一次） | AgentX 若公開每 GPU 與 token 組成，做同口徑對帳 |
| GB200 各層級 | **互動口徑有支持**：模型是實測的 0.6–0.8 倍 | IP；2 條路徑（MLPerf、InferenceX） | 把方法甲寫進 Calib 新驗證欄（工作單；B1 三點） | CoreWeave MLPerf v6.0 interactive 列 | LMSYS 帶 TPOT 的新測試 |
| VR200 各層級 | **只照規格推算，加上預覽類比值吻合**；絕對值偏保守約 0.69 | IP、預覽；1 條路徑 | 等 MLPerf v6.2（正式類，預計 2027 年第一季？日期未查）或 InferenceX 的 VR200 R1 8k/1k 曲線 | 讀 SemiAnalysis AgentX 公開圖的 GB300 ÷ VR200 比值，在 Sol 速度附近的點 | vLLM AgentX 的 token 組成（向作者確認輸出占比） |
| Hopper 各層級 | **該修標籤**：「保守下界」只在低速成立；在互動 SLO 下，結果取決於 MTP，可能高估 2–4 倍，也可能歸零 | 方向不定；1 條互動路徑（InferenceX，且站內不一致） | 把標籤改為「方向不定（低速低估、互動速度依 MTP 可能高估）」（判斷類，交 Project）；同時用 InferenceX H100、H200 R1 曲線做方法甲驗證欄 | 重新檢討 C68 每層延遲倍數 1.5（無來源倒推），用 InferenceX H100 互動點反推每層延遲（會把驗證點變成校準點，需另選驗證點） | 找 H100 有／無 MTP 的公開配置（SGLang 文件） |
| 服務側 η_d 跨批次一致性（全世代） | **明顯的模型結構缺口**：小批次擬合、大批次 0.27–0.30 | Derived；3 個點（V7、V8、V15） | 只量測：在 Calib 加一列「批次大小 ÷ 擬合點批次」與比值的關係，看是否單調 | 參考 Perf_Batch 的 CAL_BatchEtaD，評估服務側是否也要隨批次調整 | — |

**重判觸發**（事先寫定）：以下任一出現就重判。
- MLPerf 正式類 VR200 結果；
- InferenceX 公開 VR200 R1 8k/1k；
- InferenceX 明文定義預設 token 口徑。

---

## 5. 沒做到或無法核對的事

1. **InferenceX 吞吐口徑**（總 token 還是只算輸出）沒讀到原始定義，只用一致性推論（Derived）。若實為只算輸出，第 3b 節的 GB200 比值要除以約 9，結論會反轉。
2. InferenceX 頁面都是「非官方部署副本、可能過期、內插值」。同站 H100 兩頁在 50 tok/s 附近差約 4 倍，沒有逐點核對原始資料。用 Bash 下載被代理擋下（inferencex.semianalysis.com 403），只能靠 WebFetch 摘要。
3. 方法甲是我在本機用 Python 依活頁簿公式重寫重算，不是 LibreOffice 結果。EP 通訊項在 MTP 下的寫法沒有逐字核對（算力項主導，影響小）。GB200 FP8 套用 FP4 擬合的 η_d 屬 Assumed。
4. SemiAnalysis VR200 文章付費牆後的內容沒讀，不知道 total tok/s/MW 是否含快取，也不知道 MW 是 IT 還是設施口徑。
5. （此處一段涉及非公開文件，已移除，不進公開 repo）
6. vLLM VR200 170 萬 tok/s/GPU 無法換成模型口徑：AgentX 的輸入／輸出比與輸出占比沒有公開。只能寫成立條件：若輸出占比約 0.9% 以上，則每 GPU 輸出就超過模型 VR200 Luna 的 14,846（在更高的 387 tok/s/user 下）。
7. sec.gov 在這次對話中被代理擋過（efts.sec.gov 403），但本題不需要；沒有繞過。
8. 沒有用 Perf_Batch（批次口徑），也沒有做 Rubin Ultra。
9. 引用中的「NVIDIA 本人說」（B5、B6、B7）與「轉述者推論」（B6 的 Lockwood 評論、B7 的媒體描述）已分開標示。表二各筆都只讀一次（WF1），沒有第二次相符核對。
