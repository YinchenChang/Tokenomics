> 查證日期：2026-12-12
> 性質：唯讀查證，未改模型
> 讀取等級說明：外部網頁多為摘要工具讀一次（等級 3），未逐字複核
# P0-C：AWS Trainium 由下而上產出模型的輸入查證（唯讀；2026-12-12）

適用「高不確定性預估工作原則」（company-models/docs/plan/高不確定性預估工作原則.md）。本工作只量測，不改值。沒有改任何 repo 檔，也沒有跑 LibreOffice 或 pytest。引擎試算用 Python 重寫 Perf 頁的公式（放在 /tmp/p0c/，在 repo 之外）；拿 VR200 四個層級驗證，逐列與活頁簿的值一致（decode tok/s、每 GW 產出比值都是 1.000000）。

## 0. 先看這裡（結論）

1. **規格（有證據）**：Trainium3 每顆 FP8＝MXFP4 2.517 PF，BF16 0.671 PF，HBM3E 144 GB，4.9 TB/s，NeuronLink 2.56 TB/s。AWS 官方文件都有寫，這一欄規格頁原本缺的 HBM 已補齊。**每顆功耗與機架功率 AWS 仍未公布**：這是把「每顆」換算成「每 GW」時唯一缺的承重輸入。
2. **Trainium4 已公布倍數，沒有絕對值**：AWS 2026-12-01 說相對 Trainium3 是 10 倍 MXFP4、5 倍 MXFP8、9 倍 BF16、2 倍容量、5 倍頻寬，2027 下半年上市。換算後約 25.2 PF MXFP4、12.6 PF MXFP8、288 GB、24.5 TB/s（Derived）。功耗沒有公布，所以算不出每 GW。
3. **用 TK 引擎同一套方法，直接把 Trn3 規格代進去**（效率係數借 GB300 的校準值、每顆攤 1.29 kW）：每 GW 產出約為 VR200 的 0.14–0.17（Luna 0.165、Sol 0.152、Astra 0.136、Terra 0.153）。這和活頁簿的低端 0.14 幾乎一樣，比現行基準 0.28 低一半左右。
4. **第三方實測方向相反**：SemiAnalysis 2026-11-27 的 InferenceX/AgentX 結果（GLM-5.3 744B）說 Trn3 的「每 TCO 效能」贏 GB300。換回每顆吞吐，Trn3 約為 GB300 每顆的 0.30–1.04 倍；引擎算出來是 0.156 倍。差距至少 2 倍。原因和 TPU 查核（20261104）相同：引擎把 decode 當成「算力受限」，Trn3 的 FP4 峰值只有 GB300 的 17%，但頻寬有 61%。照此換算，Trn3 對 VR200 的每 GW 產出比是 0.29–1.01，中心值約 0.44（Derived，只有單一機構一條路徑）。
5. **現行 0.28 落在兩條路徑之間**：引擎直算 0.15，實測換算 0.29–1.01。兩條路徑差 2–7 倍，所以「0.28 是對的」或「0.28 是錯的」目前都講不出來。決定它的資料只有兩項：Trn3 的**絕對**每顆吞吐（InferenceX 原始數據，在付費牆內）和每顆功耗。
6. **更正一則先前結論**：AWS 2024-12-03 Trn2 正式上市新聞稿原文寫「Trn2 offers 30-40% better price performance than the current generation of GPU-based EC2 instances」（比的是 P5e／P5en）。所以「30–40% 性價比」**確實也是 Trainium2 的說法**（Interested-party，AWS），不只是 Graviton 的說法。先前「講的是 Graviton」的查核請 chat 端複核：可能兩者都有類似說法，被混成一則。

## 1. 規格表（每一代一欄）

讀取方式代號：S＝搜尋結果摘錄；F1＝WebFetch 摘要一次；F2＝WebFetch 兩次相符；L＝本機證據檔（原取得方式見該檔）。

| 項目 | Trainium2 | Trainium3 | Trainium4（已公布部分） |
|---|---|---|---|
| FP8 峰值 | 1.299 PF（Neuron 文件「1,299 FP8 TFLOPS」，沒標 dense；16 顆 20.8 PF、64 顆 83.2 PF 與之相符）[Verified 官方] | 2.517 PF（Neuron 文件「2,517 MXFP8/MXFP4 TFLOPS」；AWS 新聞「2.52 petaflops… of FP8」）；The Register 寫 dense [Verified 官方] | 約 12.6 PF＝5×2.517（AWS 產品頁「5x MXFP8」）[Derived from Interested-party] |
| FP4 峰值 | 無 FP4 | MXFP4＝MXFP8 同速 2.517 PF（Neuron 文件；SemiAnalysis「same performance as OCP MXFP8」）；沒有 NVFP4 [Verified] | 約 25.2 PF＝10×2.517（AWS「10x MXFP4」）[Derived] |
| BF16 dense | 0.667 PF（Neuron；SemiAnalysis「667 TFLOP/s of dense BF16」）[Verified] | 0.671 PF（Neuron「671 BF16/FP16/TF32 TFLOPS」）[Verified] | 約 6.0 PF＝9×0.671 [Derived] |
| 稀疏峰值 | 2.563 PF（FP8/BF16 sparse） | BF16 sparse 2.517 PF；The Register：16:4 稀疏約 10 PF | — |
| HBM 容量 | 96 GiB（約 103 GB；AWS 產品頁寫 96 GB）[Verified] | 144 GB HBM3E 12-high（AWS 新聞「144 GB of HBM3e」；Neuron 寫 144 GiB）[Verified] | 約 288 GB＝2×（AWS「2x memory capacity」）[Derived] |
| HBM 頻寬 | 2.9 TB/s [Verified] | 4.9 TB/s [Verified] | 約 24.5 TB/s＝5×4.9 [Derived] |
| 晶片間互連 | NeuronLink 1.28 TB/s/顆；UltraServer 64 顆 4×4×4 3D torus | NeuronLink 2.56 TB/s/顆；NeuronSwitch-v1，UltraServer 144 顆全互連 | NeuronLink 2×；scale-up 域「over 1,000 chips」（Amazon Science）；SemiAnalysis 寫最多 1,152 顆；支援 NVLink Fusion |
| 每顆功耗 | 約 500 W（SemiAnalysis 公開段「a ~500W chip」；KGI 500 W）[Interested-party 第三方，兩條路徑] | **AWS 未公布**。KGI 700 W；DCD 推論約 1 kW（AWS 副總裁本人沒給瓦數）；Naddod 500 W（品質低）[L，衝突] | **找不到** |
| 每伺服器／每櫃顆數 | 標準 Trn2 伺服器 16 顆，每櫃 2 台＝32 顆；Trn2-Ultra 64 顆跨 2 櫃 [SemiAnalysis 公開段] | Teton3 Max 每櫃 72 顆（18 托盤×4，液冷），兩櫃 144 顆；Teton3 PDS 每櫃 32 顆（氣冷）[SemiAnalysis 公開段＋KGI] | 找不到（只知 scale-up >1,000 顆） |
| 每櫃功率 | 標準櫃約 27 kW（32 顆）；Ultra 每櫃約 24 kW，每台 UltraServer 48 kW（64 顆）[SemiAnalysis 公開段] | **未公布**。電源裝置容量 153 kW（3 層×6×8.5 kW），是裝置容量不是耗電 [KGI]；SemiAnalysis 功率預算在圖片／付費段 | 找不到 |
| 冷卻 | 氣冷（熱通道封閉） | Max 液冷（冷板）；PDS 氣冷 | 找不到 |
| 每 GW（IT）可裝顆數 | 919.8 MW÷0.84 kW＝約 109.5 萬顆（標準櫃）；÷0.75 kW＝約 122.6 萬顆（Ultra）[Derived] | 919.8 MW÷每顆攤 1.29 kW＝約 71.2 萬顆（區間 0.94–1.75 kW → 97.9 萬–52.6 萬）；下限 919.8 MW÷153 kW×72＝43.3 萬顆 [Derived，含 Analogy] | 算不出（缺功耗） |
| 上市 | 2024-12-03 正式上市 | 2025-12-02 正式上市 | 2027 下半年（AWS 2026-12-01） |
| 價格／性價比 | AWS：比 P5e／P5en「30-40% better price performance」[Interested-party AWS] | KGI：Teton3 Max 每櫃 $1.4–1.6M；SemiAnalysis TCO $1.05／顆小時（GB300 $2.31；經 Magica、FourWeekMBA 兩個二手轉述，同源）；SemiAnalysis 深度文又說「about 30% the TCO」了 GB300（與 1.05/2.31＝45% 不一致）；AWS 客戶說法「up to 50%」降成本 [Interested-party] | 找不到 |

註：VR200 對照的 919.8 MW＝活頁簿 4,052 架×227 kW（DC_Cost 第 11–12 列）。

**Trainium3SR**（2026-12-01 新發表，decode 專用 SRAM 晶片，與 Trn3 搭配）：AWS 說服務兆參數的 Amazon Ergo 時「up to 2,200 OTPS」，比 Trn3 快約 5 倍。這是每用戶的輸出速度，不是每顆吞吐。Amazon Science 寫「a variety of models exceeding 2,500 output tokens per second」。SemiAnalysis 公開段：每封裝 4 GB SRAM、約 400 TB/s，每櫃 128 顆。功耗、價格都找不到。目前是有限預覽。

**來源（第 1 節）**
- Neuron Trainium3 架構文件 awsdocs-neuron.readthedocs-hosted.com/en/v2.28.1/_sources/about-neuron/arch/neuron-hardware/trainium3.rst（AWS；日期未標；F1）
- Neuron Trainium2 架構文件 …/en/v2.32.0/_sources/about-neuron/arch/neuron-hardware/trainium2.rst（AWS；F1）
- AWS What's New「Announcing Amazon EC2 Trn3 UltraServers」aws.amazon.com/about-aws/whats-new/2025/12/amazon-ec2-trn3-ultraservers（AWS，2025-12-02；F1）
- Trainium 產品頁 aws.amazon.com/ai/machine-learning/trainium/（AWS；存檔 2026-12-10；F1；頁面寫「2.52 MXFP8 TFLOPs」，應為 PFLOPs 的筆誤）
- aboutamazon「Trainium3SR」www.aboutamazon.com/news/aws/aws-trainium3sr-ai-inference-chip（AWS，2026-12-01；F1）：「on track for 10x the compute, 5x the memory bandwidth」
- Amazon Science「AWS Trainium4 delivers the full value of 4-bit AI, with almost nothing wasted」www.amazon.science/blog/aws-trainium4-delivers-the-full-value-of-4-bit-ai-with-almost-nothing-wasted（Ron Diamant，2026-12-03；F1）← 這就是技術週讀提到的 4-bit 文章
- The Register 2025-12-02 theregister.com/2025/12/02/amazon_nvidia_trainium/（記者；F1）：Trn3 dense FP8、16:4 稀疏約 10 PF
- SemiAnalysis Trn3 規格公開段 newsletter.semianalysis.com/i/180683426/…（2025-12-04；F1；付費牆）
- SemiAnalysis Trn2 公開段 newsletter.semianalysis.com/i/174558474/aws-trainium2-specifications-overview（2024-12-03；F1；付費牆）：「a ~500W chip」、每櫃約 27 kW
- SemiAnalysis「The Everything Store now sells Annapurna」（2026-12-04；F1；付費牆）：Trn3SR 4 GB SRAM、128 顆／櫃；Trn4 最多 1,152 顆 scale-up
- AWS Trn2 GA 新聞稿 press.aboutamazon.com/2024/12/aws-trainium2-instances-now-generally-available（AWS，2024-12-03；F1）：「30-40% better price performance」
- KGI 2026-07-07、DCD 2024-06-28：見本機 docs/evidence/20261025_NonNV_TPU_Trainium/證據原稿.md T10、T11（L）

## 2. 實測表（各方說法分開列）

| 說話者 | 內容 | 模型／精度／條件 | 性質 | 來源 |
|---|---|---|---|---|
| AWS | Trn3 UltraServer 比 Trn2「over 5× higher output tokens per megawatt at similar latency per user」（Bedrock） | 模型、精度未說明 | Interested-party（AWS） | AWS What's New 2025-12-02（F1） |
| AWS | GPT-OSS 測試：每顆吞吐 3 倍、回應快 4 倍（對 Trn2） | GPT-OSS；精度未說明 | Interested-party | aboutamazon 2025-12-02（F1） |
| AWS | 能效「4x」（重點摘要）vs「40%」（內文）同頁矛盾 | — | Interested-party，自相矛盾，不採用 | 同上（F1；與本機 T09 相符＝F2） |
| AWS | 對 GB300 每美元效能 2 倍（經 FourWeekMBA 轉述） | — | Interested-party，二手 | fourweekmba.com（F1） |
| Anthropic | Claude 3.5 Haiku 在 Trn2 上「up to 60% faster inference speed」（latency-optimized）；Trn2 版本價 $1／$5 每 M | Haiku；精度未說明 | Interested-party（Anthropic） | claude.com/resources/articles/trainium2-and-distillation（2024-12-03；F1） |
| Anthropic | 「over one million Trainium2 chips to train and serve Claude」 | — | Interested-party | anthropic.com/news/anthropic-amazon-compute（2026-04-20；F1） |
| SemiAnalysis（第三方，但也是 TCO 模型的賣方） | Trn3 在 TCO 對 p90 互動度曲線上「better than every other accelerator besides Vera Rubin」；135 tok/s/user 時毛利 73.5%，GB300＋SGLang 53% | GLM-5.3（744B）；vLLM；3 年租價、60% 利用率、Z.ai 牌價；**每顆 tok/s 在付費牆內** | Interested-party（第三方賣方研究）；單一來源 | newsletter.semianalysis.com/p/trainium3-inferencex（2026-11-27；F2：兩次讀取一致） |
| SemiAnalysis（X 貼文，經 FourWeekMBA 轉述） | 9 天內每 TCO 的 token 最多提升 1.85 倍（1.73、1.10）；「better perf per dollar than even the GB300 NVL72, B300, and MI355」；早先預覽 2.28 倍 | GLM-5.2/5.3、agentic | 二手轉述；記者算式另列 | fourweekmba.com（2026-12-05 之後；F1）；Magica 2026-11-26 也有 2.28 倍、FP4（F1） |
| InferenceX 排行頁（鏡像站） | GB300 NVL72 52,305 tok/s/GPU（$0.012/M）；GB200 24,804；B300 17,282；B200 14,724；MI355X 10,101。**Trn2、Trn3、TPU 不在這頁** | GLM-5.3 744B、fp4、AgentX、125 tok/s/user；資料到 2026-12-10 | 頁面自稱「unofficial mirror」 | inferencex.semianalysis.com/rankings/fastest-gpu-for-glm-5-3（F1） |
| SemiAnalysis（訓練，第三方） | Qwen3-32B 在 16 顆 Trn2 上：eager 11,099 tok/s（MFU 23.89%），compiled 14,156 tok/s（30.47%）。每顆約 885 tok/s，換算約 174 TF，佔 BF16 峰值約 26%：**這個 MFU 以 BF16 為分母** | TorchTitan；Trn3 64 顆只說有試、沒給數字 | 第三方（單一來源） | newsletter.semianalysis.com/p/amazons-trainium-takes-a-strike-at（2026-10-23；F1；付費牆） |
| AWS 部落格 | Trn2 上 Qwen3-32B 推測解碼，結構化提示每 token 約 15 ms，開放式約 45 ms；沒有吞吐 | trn2.48xlarge | Interested-party | aws.amazon.com/blogs/machine-learning/accelerating-decode-heavy-…（2026-04-15；F1） |
| Ron Diamant（AWS）對 Semafor | Rainier 約 100 萬顆 Trn2 對應「1,300 exaflops」＝100 萬×1.3 PF FP8，與規格互相印證 | — | Interested-party | semafor.com 2025-10-29（F1） |

**找不到的實測**：Trn3（或 Trn2）在任何 MoE 模型上公開的**絕對**每顆 tok/s；MLPerf 沒有 Trainium 提交（沿用 20261104 查核；這次沒有重搜 MLPerf v6.x）；Trn3 訓練 MFU。搜過的關鍵字：「InferenceX Trainium3 GLM tokens per second per chip」「inferencex.semianalysis.com Trainium3 GLM-5.3 run」「Trainium3 inference throughput tokens per second per chip DeepSeek OR Qwen OR gpt-oss measured」「Neuron inference performance trn2 Llama 3.3 70B throughput」。搜過的站：semianalysis、inferencex 鏡像、AWS 部落格／Neuron 文件、Magica、FourWeekMBA、dev.to（未讀）。Neuron 的 Llama 3 recipe 頁只讀到選單，效能表沒讀到。

## 3. 用 TK 引擎方法算 Trn3「各等級每顆每秒 token」

### 3.1 Perf 頁怎麼算（我重寫並驗證過）
- decode 每步時間＝固定延遲（每顆權重 ÷ HBM 頻寬＋（層數＋MTP）× 每層延遲）＋批次 B × 每序列時間。每序列時間取「算力項、KV 讀取項、EP 通訊項」三者的最大值；算力項＝（MTP+1）×FLOPs/token ÷（峰值 × η_d）。
- 在 SLO（每用戶速度下限）下解出 B*，再受 HBM 容量限制。
- prefill tok/s＝η_p × 峰值 ÷ FLOPs/token；cache 命中 0.55。
- 每架 tok/s → × 每 GW 架數 × 8,760 小時（100% 利用率）。
- 承重的三個效率係數（η_d 3.58%、每層延遲 161 µs、η_p 0.30）**只在 GB300 上用 InferenceX 校準**（Calib 頁）。其他世代用倍數套（Hopper：延遲 1.5 倍、η_p 0.5 倍、η_d 1.2 倍）。

### 3.2 Trn3 需要的輸入與證據狀態
| 輸入 | Trn3 值 | 狀態 |
|---|---|---|
| 計算用峰值 | 2.517 PF（FP8＝MXFP4） | 有（官方） |
| HBM 容量／頻寬 | 144 GB／4.9 TB/s | 有（官方） |
| EP 通訊頻寬（單向） | 1.28 TB/s（＝2.56 的一半，比照 TK 把 NVLink5 讀成 0.9） | 讀法是 Assumed；敏感度 0：降到 0.64 結果不變 |
| decode EP 基準寬度 | 32（比照 GB300） | Analogy；改 64 時 Sol +6% |
| 專家權重 bytes/param | MXFP4 0.53125（4 bit＋每 32 值 8 bit scale） | 格式有（官方）；**實際服務是否用 4 bit 權重：找不到** |
| 每架顆數 | 72 | 有（KGI＋SemiAnalysis） |
| **每顆攤功率（決定每 GW 顆數）** | 1.29 kW（0.94–1.75） | **缺**：Analogy（PR #172 推導） |
| **η_d、每層延遲、η_p** | 借 GB300 校準值 | **缺**：沒有 Trn3 絕對實測可校準，這是最大缺口 |

### 3.3 試算結果（100% 利用率）
| 層級 | 每顆 decode tok/s | 每顆總 tok/s（輸入＋輸出） | 每 GW M tok/年（基準） | 對 VR200 | 低（Hopper 級延遲與 prefill、1.75 kW）～高（0.94 kW） |
|---|---|---|---|---|---|
| Luna | 1,190 | 9,031 | 2.03×10^11 | 0.165 | 1.12–2.79×10^11（0.09–0.23） |
| Sol | 283 | 2,157 | 4.85×10^10 | 0.152 | 2.79–6.66×10^10（0.09–0.21） |
| Astra | 52 | 421 | 9.45×10^9 | 0.136 | 4.83–13.0×10^9（0.07–0.19） |
| Terra | 450 | 3,471 | 7.80×10^10 | 0.153 | 4.26–10.7×10^10（0.08–0.21） |

算式（Sol）：每顆 2,157 tok/s × 712,103 顆 × 31,536,000 秒 ÷ 10^6＝4.85×10^10 M tok。四層都是「算力」綁定，權重佔 HBM 46.5/129.6 GB（Sol），容量不是瓶頸。權重改 FP8：Sol 0.136。

對照（同引擎）：GB300 每顆 Sol 13,825、VR200 34,671。Trn2（FP8、0.84 kW）：Sol 每顆 967、對 VR200 0.105。Trn4（以 AWS 倍數推得、其他同 Trn3）：每顆 Sol 約 25,061 tok/s，但每 GW 算不出。

### 3.4 與實測對照（Derived，單一機構）
- **SemiAnalysis 換算**：Trn3 每顆 tok/s ÷ GB300 每顆 tok/s ＝（Trn3 TCO ÷ GB300 TCO）×（每 TCO 效能比 R）。TCO 比用 0.45（1.05/2.31）或 0.30（深度文「about 30%」）；R＝1（「better perf per dollar」，取下界）到 2.28（預覽）。結果是 **0.30–1.04 倍**。**引擎算出 0.156 倍**（Sol 2,157÷13,825），低了 2–6.7 倍。
- 用 AgentX 絕對數換算：GB300 52,305 tok/s/GPU →Trn3 約 15,700–54,200 tok/s/顆（125 tok/s/user；但 R 沒有綁在 125 這個點上，鏡像站也標明資料可能過期）。
- **AWS 自述**：每 MW 輸出 token 比 Trn2 多 5 倍以上；引擎 Trn3÷Trn2 每 GW 只有 1.45 倍（Sol）。每顆吞吐 3 倍（GPT-OSS）；引擎約 2.2 倍。兩者方向一致：引擎低估 Trn3。
- 兩個來源都指向同一個機制：Trn3 的峰值只有 GB300 的 17%，頻寬有 61%。引擎用 GB300 的 η_d（3.6%）乘上 Trn3 的峰值，等於假設 decode 時間和峰值成反比。實測顯示 decode 主要跟頻寬、延遲、軟體走。
- **要讓引擎與 SemiAnalysis 一致，必須成立什麼**：Trn3 的有效 η_d 約為 GB300 的 2–6.7 倍（約 7%–24%）。這等於說 Trn3 的「每序列時間」主要不受峰值限制。目前沒有任何 Trn3 的 MFU／MBU 絕對數可以驗證。SemiAnalysis 副標寫「High MFU and MBU」，但數字在付費牆內。

### 3.5 訓練（Training 第 10–18 列同法：峰值 × MFU × goodput 0.9 ÷ 每 token 訓練 FLOPs）
| 情境 | Luna | Sol | Astra | Terra |
|---|---|---|---|---|
| Trn3 FP8、MFU 0.25（同 TK GB300） 每顆 tok/s | 5,028 | 1,444 | 497 | 2,321 |
| 每 GW 訓練 token/年（71.2 萬顆） | 1.13×10^17 | 3.24×10^16 | 1.12×10^16 | 5.21×10^16 |
| Trn3 BF16、MFU 0.30（Trn2 實測級） 每顆 | 1,609 | 462 | 159 | 742 |
| 每 GW | 3.61×10^16 | 1.04×10^16 | 3.57×10^15 | 1.67×10^16 |
| VR200（TK：FP8 17.5 PF、MFU 0.225）每 GW | 2.90×10^17 | 8.31×10^16 | 2.86×10^16 | 1.34×10^17 |

訓練的關鍵缺口是 **Trn3 實際用 FP8 還是 BF16 訓練**。兩者差 3.75 倍（2.517 vs 0.671 PF）。唯一實測（Trn2，Qwen3-32B）的 MFU 是 BF16 口徑。Trn3 對 VR200 的每 GW 訓練產出比：FP8 口徑 0.39，BF16 口徑 0.125。

## 4. 活頁簿現值換成絕對數（1 GW IT、Trainium3、一年）

活頁簿只有一個比值，四個層級共用（Interface IF_NonNV_Out_Trn＝0.14／0.28／0.50；持有比 0.45／0.61／0.70）。乘上 VR200 的 Perf 第 98 列：

| 層級 | VR200 每 GW（100%） | Trn3 低 0.14 | 基準 0.28 | 高 0.50 | 基準 × 利用率 0.6 | 隱含每顆總 tok/s（基準；71.2 萬顆） |
|---|---|---|---|---|---|---|
| Luna | 1.229×10^18 token | 1.72×10^17 | **3.44×10^17** | 6.15×10^17 | 2.07×10^17 | 15,327 |
| Sol | 3.19×10^17 | 4.47×10^16 | **8.93×10^16** | 1.59×10^17 | 5.36×10^16 | 3,977 |
| Astra | 6.96×10^16 | 9.75×10^15 | **1.95×10^16** | 3.48×10^16 | 1.17×10^16 | 868 |
| Terra | 5.11×10^17 | 7.15×10^16 | **1.43×10^17** | 2.55×10^17 | 8.58×10^16 | 6,369 |

（1.72×10^17 token＝1.72×10^11 M tok；10^16＝1 京。）

持有成本：VR200 經濟口徑基準 $12.23B／GW／年 × 0.61＝**約 $7.46B**（0.45–0.70 → $5.50–8.56B）；會計口徑 $8.99B × 0.61＝約 $5.49B。

**三條路徑並列（Sol，100% 利用率，每 GW 每年 token）**
| 路徑 | 值 | 對 VR200 | 證據 |
|---|---|---|---|
| 活頁簿現值（FP8 對齊每 kW 峰值比 × f 0.80） | 8.93×10^16 | 0.28 | Assumed（PR #172 E 節） |
| 引擎直算（本報告 3.3） | 4.85×10^16（2.79–6.66） | 0.15（0.09–0.21） | Derived；η 借 GB300（Analogy）、功率 Analogy |
| SemiAnalysis 換算（3.4） | 1.40×10^17（9.3×10^16–3.23×10^17） | 0.44（0.29–1.01） | Derived；單一機構、二手 TCO、付費牆 |

**差在哪**
1. 引擎 vs 現值：現值 0.28 是把 VR200 降成 FP8（17.5 PF）來比。引擎的 VR200 用 NVFP4 35 PF 跑，而且全程算力受限，所以 Trn3 吃 2 倍精度懲罰，回到 0.15 左右（等於原生精度口徑的 0.14）。
2. 實測 vs 引擎：實測說 decode 沒有那麼受峰值限制。Trn3 的頻寬每 kW 約為 VR200 的 0.54（20261104 查核的數字），第三方實測也支持「每顆約 GB300 的 0.3–1 倍」。
3. 層級差異：引擎顯示 Trn3 對 VR200 的比例隨層級遞減（Luna 0.165 → Astra 0.136）。活頁簿用單一比值，沒有反映這一點。

## 5. 結論：哪些有證據、哪些只能假設

| 輸入 | 等級 | 獨立路徑數 | 缺什麼 |
|---|---|---|---|
| Trn2／Trn3 峰值（各精度）、HBM、互連 | Verified（官方） | 1（官方規格免第二來源）；Rainier 1,300 EF 另外印證 Trn2 | — |
| Trn4 規格 | Derived（AWS 倍數） | 1 | 絕對值、功耗、每櫃顆數 |
| Trn2 每顆約 500 W、每櫃 24–27 kW | Interested-party（第三方） | 2（SemiAnalysis、KGI；可能同業互引） | AWS 官方值 |
| **Trn3 每顆功耗／每櫃功率** | Analogy／衝突（500／700／1,000 W） | 0 條直接 | AWS 官方 TDP 或機架 kW；SemiAnalysis 功率預算（付費） |
| **Trn3 decode／prefill 效率（η_d、延遲、η_p）** | Assumed（借 GB300） | 0 | Trn3 絕對 tok/s 與測試條件（InferenceX 原始數據） |
| Trn3 每 TCO 效能 vs GB300 | Interested-party（第三方） | 1（SemiAnalysis；Magica、FourWeekMBA 只是轉述） | 第二家獨立實測 |
| Trn3 服務用 4 bit 權重與否 | 找不到 | 0 | — |
| 訓練精度（FP8／BF16）與 MFU | Trn2 BF16 MFU 24–30%（第三方，1 條） | 1 | Trn3 訓練 MFU |

「分不出來」與「沒找到」：
- **分不出來**：0.28 是否正確。三條路徑 0.15／0.28／0.44 的分歧，超過原則裡的判定門檻（1.35 倍）。
- **沒找到**：Trn3 絕對吞吐與功耗。這是工作沒做完，不是資料本身的性質。

**補證方法（CP 值排序）**
1. **首選：讀 InferenceX 的 Trn3 原始資料點**（tok/s/chip 對 tok/s/user，GLM-5.3，含精度與框架）。InferenceX 主站或 GitHub 公開的結果檔可能有，這次沒找到公開頁。成本低（一次查證），影響最大：可以直接校準 Trn3 的 η_d，並和 GB300 同口徑比較，取代「借 GB300 係數」。證據強度：第三方實測，單一來源。
2. **次佳：取得 Trn3 每櫃或每顆功耗**。可能管道：AWS re:Invent 2026 技術 session 投影片、OCP 送件（Teton3 機架規格）、SemiAnalysis 付費段、ODM（如 Wiwynn、Accton）法說。成本中等。影響：每 GW 顆數 ±35%（0.94–1.75 kW）。
3. **第三：Epoch 站點反推**。New Carlisle 1,037 MW IT 對應的 Trn2 顆數（約 50 萬顆是 AWS CEO 說的），可反推每顆全攤功率。成本低，但 Epoch 的 MW 本身是估計值，而且它是 Trn2，對 Trn3 只能類比。

停損點：如果第 1 項取得的 Trn3 絕對吞吐落在引擎值的 1.35 倍以內，就不必再查第 2、3 項的效率面，只補功率。

重判觸發：InferenceX 公開 Trn3 絕對數據；AWS 公布 Trn3 或 Trn4 TDP；MLPerf 出現 Trainium 提交。

## 6. Project Rainier 等 Anthropic 專用叢集（只列事實，不推估用量）

| 事實 | 說話者／性質 | 來源（日期；讀法） |
|---|---|---|
| 「nearly half a million Trainium2 chips」；Claude 年底前會用到「more than 1 million Trainium2 chips」；St. Joseph County（Indiana）是 Rainier 站點之一；算力是 Anthropic 先前訓練用量的 5 倍以上；10 月到 3 月不用水冷卻 | AWS（Interested-party） | aboutamazon Rainier 頁（日期未標，推測 2025-10；F1） |
| New Carlisle（Indiana）$11B、1,200 英畝、7 棟運轉、規劃 30 棟、「up to 2.2 gigawatts」（沒寫是誰說的） | 媒體 | convergedigest.com（2025-10-29；F1） |
| Rainier 分布在 Pennsylvania、Indiana、Mississippi 三州（匿名消息人士）；約 100 萬顆 Trn2；約 1 GW；Diamant 說潛在 1,300 exaflops | 記者引匿名人士／AWS 工程師 | semafor.com（2025-10-29；F1） |
| Epoch：New Carlisle IT 1,037 MW（2026-10-19，估計）；2028 Q1 預估 1,925 MW；空氣許可證寫設施 2.3 GW；規劃 32 棟；「about 500,000 chips in Indiana」（AWS CEO，2025-10） | Epoch 估計＋報導 | epoch.ai/data/ai-data-centers/directory/anthropic-amazon-new-carlisle（F1） |
| Epoch：Madison Mega Site（Canton, Mississippi）IT 284 MW（估），預估 683 MW（2028-03）；Anthropic 使用標「speculative」 | Epoch 估計 | epoch.ai/…/amazon-madison-mega-site（2026-07-15；F1） |
| 「over one million Trainium2 chips」；「up to 5 GW」；涵蓋 Trainium2 到 Trainium4；「nearly 1GW total of Trainium2 and Trainium3 capacity coming online by the end of 2026」；10 年 >$100B | Anthropic（Interested-party） | anthropic.com/news/anthropic-amazon-compute（2026-04-20；F1；與本機 20261104 查核相符＝F2） |
| Wccftech 標題「6GW」是記者把 5 GW 與 1 GW 相加；Anthropic 原文是「nearly 1GW total」 | 記者推論，不採用 | wccftech.com（2026-04-21；F1） |
| 「Anthropic's Claude models run on more than 1 million Trainium2 chips」；「OpenAI has committed to 2 gigawatts of Trainium capacity starting in 2027」 | AWS | aboutamazon Trn3SR（2026-12-01；F1） |

Pennsylvania 站點名稱、各站 MW 的官方數字：找不到。搜過「Project Rainier sites Mississippi North Carolina Trainium Anthropic second site 2026」。

## 7. 沒做到或無法核對的事
- **被擋**：aws.amazon.com/ec2/instance-types/trn3/（權限請求逾時，依指示不重試）。nextplatform.com 兩篇（Trn4 2025-12-03、Trn3SR 2026-12-02）與 theregister.com Rainier 深度文都轉址到 tollbit 收費閘，沒有跟進。SemiAnalysis 多篇只讀公開段（付費牆，沒有登入）。
- Trn3 絕對吞吐、Trn3 TDP：找不到（見第 2、5 節的搜尋紀錄）。
- InferenceX 排行頁是鏡像站，頁面自己說資料可能修改或過期，沒有和主站逐筆核對。
- TCO 比 30% 與 45% 的不一致沒有解決：前者是 SemiAnalysis 深度文原句，後者是二手轉述的 $1.05／$2.31。
- 沒有重搜 MLPerf v6.x 有沒有 Trainium 提交。
- 引擎試算只動了規格與效率係數。Workload 配比、層級價格與活頁簿其他頁的連動都沒有做，Sens_Perf、Calib 也沒有改。
- 「30–40% 是 Graviton」的先前結論，沒有回頭找原查核檔比對，只列出與 Trn2 新聞稿原文的衝突。
- 本報告的數字沒有經過未參與的代理獨立核對。依原則，要入模之前需要獨立核對。
- 引用的短句都是 WebFetch 摘要模型回傳的引文，不是我逐字讀全文。只有 SemiAnalysis Trn3 InferenceX 頁讀了兩次並相符。
