> 查證日期：2026-12-12
> 性質：唯讀查證，未改模型
> 讀取等級說明：外部網頁多為摘要工具讀一次（等級 3），未逐字複核
# P0-B：Google TPU 由下而上產出模型的輸入查證（唯讀；2026-12-12）

適用「高不確定性預估工作原則」（company-models/docs/plan/高不確定性預估工作原則.md）。本輪只量測，不改值。沒有改 repo、沒有 commit，也沒跑 LibreOffice 或 pytest。試算用暫存 Python 重做 Perf 頁的公式，放在 /tmp/p0b/。這份公式重做已對 v22.6 Perf 第 98 列 20 欄逐格核過，全部一致（比值都是 1.000000）。
讀法標記：「摘要1」＝WebFetch 摘要讀一次；「摘要2」＝讀兩次，結果相符；「搜尋」＝只看到搜尋結果。WebFetch 都是摘要模型的轉述，沒有一則是逐字全文。

## 0. 先講結論（白話）

1. **規格的證據夠用，效率和功率不夠。** 有官方證據的是 TPU v7 單顆算力（FP8 4,614 TF）、記憶體（192 GiB、7.37 TB/s）、互連（1.2 TB/s 雙向，3D torus）、每架 64 顆、9,216 顆一個 pod、pod 約 10 MW。**單顆功率和單架功率 Google 從沒公布。** 每 GW 能裝幾顆，只能用「10 MW ÷ 9,216 顆」攤出來：每顆 1.085 kW，一 GW 約 84.8 萬顆。
2. **用 Tokenomics 同一套推論引擎，直接代入 TPU v7 規格：** 一 GW 一年的產出（100% 利用率、總 token、快取命中 55%）如下：
   - Luna 約 38–45 京 token
   - Sol 約 9.5–11.3 京
   - Astra 約 1.9–2.2 京
   - Terra 約 15–18 京
   - 換算成比例，相當於 VR200 的 **0.27–0.37 倍**。
3. **活頁簿現值（產出比基準 0.66）換成絕對數：** Luna 81 京、Sol 21 京、Astra 4.6 京、Terra 34 京。**大約是由下而上試算的 2 倍。** 差別在精度：基準 0.66 是「VR200 也只用 FP8」的口徑；TK 引擎的 VR200 用 NVFP4，而且在所有層級都由算力綁定。所以引擎跑出來的值，正好落在 NonNV 的低端 0.35。
4. **最關鍵的缺口是 TPU 自己的推論效率係數。** 包括 decode 每序列算力效率 η_d、每層固定延遲、prefill 效率 η_p。目前試算只能借 GB300 或 Hopper 的校準值（屬 Analogy）。唯一能直接比對的實測（InferenceX，Qwen3.5 397B、FP8、每用戶 20 tok/s）是每顆每秒 9,364 token，比引擎同條件試算低約 20–40%。
5. **訓練端證據比推論強。** Google 官方部落格公布 DeepSeek-V3 671B 在 2,048／4,096／8,192 顆上，每顆每秒 4,997／4,790／3,689 token。換成 TK 的 MFU 口徑（分母用 FP8 峰值）約 0.28／0.27／0.21，與 TK 給 VR200 的 MFU 0.225 同一量級。換成每 GW 一年，約 1.0–1.3×10^17 個 DeepSeek-V3 級訓練 token（Derived）。

單位說明：1 京＝10^16 token＝10^10 M tok。Perf 頁「M tok/年」的值除以 10^10 就是京。

---

## 1. 規格表

| 項目 | TPU v6e Trillium | TPU v7 Ironwood | 下一代 TPU 8t（訓練） | TPU 8i（推論） |
|---|---|---|---|---|
| 峰值算力 | BF16 918 TF；INT8 1,836 TOPS；**FP8 未列** [V-a] | **FP8 4,614 TF；BF16 2,307 TF**；FP4 無 [V-b] | FP4 12.6 PF；FP8／BF16 未公布 [IP-g] | FP4 10.1 PF；FP8／BF16 未公布 [IP-g] |
| HBM 容量 | 32 GB（可用 31.25 GiB）[V-a] | 192 GiB [V-b] | 216 GB [IP-g] | 288 GB [IP-g] |
| HBM 頻寬 | 1,638 GB/s [V-a] | 7,380 GB/s（文中寫約 7.37 TB/s）[V-b] | 6,528 GB/s [IP-g] | 8,601 GB/s [IP-g] |
| 晶片上 SRAM | 找不到 | 找不到 | 128 MB [IP-g] | 384 MB [IP-g] |
| 單顆功耗（晶片） | **找不到**。Google 生命週期論文：機群**平均**每顆 153 W（不含主機）[V-c] | **找不到**（Google 未公布；The Register 推測 700 W–1 kW）[證據原稿 T02] | 找不到 | 找不到 |
| 單顆功耗（含系統） | 機群平均：每台 8 顆、2,173 W → 每顆約 272 W（含主機，屬平均值，不是設計上限）[V-c] | **1.085 kW**＝pod「nearly 10 MW」÷ 9,216 顆（含 pod 內主機與網路）[V／Derived，T01–T03] | 找不到；只有「約 2 倍每瓦效能 vs Ironwood」[IP-g、h] | 同左 |
| 每架／每 pod 顆數 | 每主機 8 顆；pod 256 顆 [V-a]；每架顆數找不到 | 每架 64 顆（4×4×4 cube）；pod 9,216 顆＝144 個 cube [V-b、IP-e] | superpod 9,600 顆 [IP-g]；每托盤 4 顆、superpod 300 架 → 每架約 32 顆（STH 推算）[h] | 最多 1,152 顆（啟用 1,024）；8 托盤 × 4 顆 × 36 組 [IP-g、h] |
| 每架／每 pod 功耗 | 找不到 | pod 約 10 MW → 每架平均約 69 kW（10 MW ÷ 144，含網路）[Derived]；冷卻設計能力「每架 >100 kW」[T03] | 找不到 | 找不到 |
| 互連 | ICI 800 GB/s 雙向、4 埠、2D torus [V-a] | **ICI 1,200 GB/s 雙向**（6 條鏈路，每條 200 GB/s）、3D torus；DCN 每顆 100 Gb/s [V-b] | 3D torus；ICI 為前代 2 倍（未給絕對值）[IP-g] | Boardfly，最多 7 跳 [IP-g] |
| 冷卻 | 找不到（推定氣冷，未核） | 液冷 [T01、V-b 的 pod 說明] | 液冷（光學元件也改液冷）[h] | 找不到 |
| 每 GW（IT）可裝顆數 | 只能假設：920 MW ÷ 0.43–0.86 kW＝107–214 萬顆 [Assumed，見註 1] | **920 MW ÷ 1.085 kW＝84.8 萬顆**（區間 0.99–1.30 kW → 70.8–92.9 萬）[Derived] | 找不到 | 假設每顆 1.19 kW → 77.3 萬顆（1.5 kW → 61.3 萬）[Assumed] |
| 上市時間 | GA（Google 頁面標示「Generally available」）[IP-i] | 2025-11-06 GA [搜尋：SiliconANGLE、insideHPC、TechNews 2025-11-06] | 「Coming soon」[IP-i] | 「Coming soon」[IP-i] |
| 牌價（每顆·時） | 隨需 $2.70；1 年 $1.89；3 年 $1.22（us-east1）[V-j] | 隨需 $12.00；1 年 $8.40；3 年 $5.40（us-central1）[V-j]。Anthropic 實付約 $1.60（SemiAnalysis 估）；Google 內部 TCO $1.03 [IP-k] | 找不到 | 找不到 |
| 單價 | 找不到 | 約 $25K／顆，含機架（SemiAnalysis「首批 40 萬顆完工機架約 $10B」÷ 40 萬）[Derived from IP-k] | 找不到 | 找不到 |

註 1：v6e 的功率區間是推出來的，條件很強。Google 稱 Ironwood 每瓦效能是 Trillium 的 2 倍；若以 Ironwood 每顆 1.085 kW、FP8 4.25 TF/W 為基準，再看 Trillium 是用 BF16 918 TF 還是 INT8 1,836 TOPS 來比：前者得每顆約 0.43 kW，後者約 0.86 kW。Google 沒說比較用哪個精度，所以這兩個數都標 Assumed。
「Anthropic 的次世代 TPU」：Broadcom 申報只寫「approximately 3.5 gigawatts」（從 2027 年起），沒有寫是第幾代、也沒有規格 [IP-l]。所以 8t／8i 是不是這批合約的晶片，「找不到」證據。

### 來源清單（規格）
- [V-a] https://docs.cloud.google.com/tpu/docs/v6e。Google Cloud 文件，日期未標，存檔 2026-12-11；摘要1。短引「Peak compute per chip (bf16): 918 TFLOPs」。Verified（官方規格表）。
- [V-b] https://docs.cloud.google.com/tpu/docs/tpu7x。Google Cloud 文件，存檔 2026-12-11；摘要1。另與 Google Developers Blog Part 1 的規格段相符（等於摘要2）。短引「1200 GBps bidirectional」「BF16 2307 TFLOPs; FP8 4614 TFLOPs」。Verified。註：cloud.google.com/tpu/docs/tpu7x 的權限請求逾時，沒有送出；改讀 docs. 網域的同一份文件。
- [V-c] https://arxiv.org/html/2502.01671v1。Google 作者群（Schneider 等人），2025-02，〈Life-Cycle Emissions of AI Hardware〉表 1；摘要1。短引「Mean power per TPU, excluding host (W) … v6e 153」。屬 Verified-measured，但這是機群平均功率，不是 TDP。論文也說 TDP 可能是實測值的 2–3 倍。
- T01–T03：見 tokenomics/docs/evidence/20261025_NonNV_TPU_Trainium/證據原稿.md。Google 官方部落格 2025-04-09「spanning nearly 10 MW」；The Register「Google didn't say what the per-chip TDP is」；ServeTheHome 轉述 Hot Chips 2025「64 TPUs per rack」。本輪另讀 Hot Chips 2025 Google 簡報（https://www.hc2025.hotchips.org/assets/program/tutorials/HC2025.T1DCRacks.S7.Pankaj.pdf，講者 Pankaj Makhija，Google TPU 系統架構師，2025-08-24；摘要1）：只看到「4x4x4 building block … fits in a single Google TPU rack」，**沒有任何 kW 數字**。
- [IP-e] https://newsletter.semianalysis.com/p/tpuv7-google-takes-a-swing-at-the。SemiAnalysis，2025-11-28；摘要1，只讀公開段，後段有付費牆。短引「Each 4x4x4 cube of 64 TPUs maps to one physical rack」。第三方；公開段沒有 TDP。
- [IP-g] https://cloud.google.com/blog/products/compute/tpu-8t-and-tpu-8i-technical-deep-dive。Google Cloud（Diwakar Gupta、Sabastian Mugazambi），2026-04-22；摘要1。短引「Peak FP4 PFLOPs 12.6 / 10.1」「up to 2x better performance-per-watt」。Interested-party（Google）。沒有功率、FP8 峰值或上市日期。
- [h] https://www.servethehome.com/googles-tpuv8s-for-training-and-inference-at-hot-chips-2026/。ServeTheHome，2026-08-25；摘要1。短引「the 8t superpod will have 9600 chips」。媒體轉述 Google 的 Hot Chips 2026 簡報。**每架 32 顆是我依 9,600 ÷ 300 算的，不是原文數字。**
- [IP-i] https://cloud.google.com/tpu。Google，存檔 2026-10-27；摘要1。短引「TPU 8t … Coming soon」「Ironwood … Generally available」。
- [V-j] https://cloud.google.com/tpu/pricing?hl=he。Google 牌價頁，存檔 **2026-10-25**；摘要1。短引「Ironwood us-central1 12.00 / 8.40 / 5.40」。屬 Verified（官方牌價），但存檔較舊，可能已經改價。英文版 cloud.google.com/tpu/pricing 的權限請求逾時，未讀。另一則 Techi（2026-07-24）寫「no rate on the public pricing page」，表示 Ironwood 的牌價是 7 月以後才公布。
- [IP-k] SemiAnalysis。Anthropic 實付「$1.60 per TPU-hour」為**記者推估**（TPUv7 文，2025-11-28）。Google 內部「$1.03/chip-hour」出自 https://newsletter.semianalysis.com/p/tpu-inferencex-full-steam（2026-09-07；摘要1）。
- [IP-l] https://www.theregister.com/2026/04/07/broadcom_google_chip_deal_anthropic_customer/。The Register，2026-04-07；摘要1。短引 Broadcom 申報「will access through Broadcom approximately 3.5 gigawatts」。沒有代別或規格。

---

## 2. 實測表

### 2a. 推論（TPU v7）
| # | 實測 | 模型／精度 | 條件 | 來源 | 性質 |
|---|---|---|---|---|---|
| I1 | **每顆每秒 9,364 total token**（B200 8,903、B300 8,925） | Qwen3.5 397B（17B 啟用）／FP8 對 FP8、aggregated | 8k 輸入／1k 輸出；**每用戶 20 tok/s**（高批次、重吞吐） | SemiAnalysis InferenceX，2026-09-07（上列網址）；摘要1，且與 2025-10 證據原稿 T05 相符（摘要2） | 第三方實測，單一機構 |
| I2 | 每百萬 total token $0.181（B200 $0.222、B300 $0.276） | 同 I1 | 每用戶 100 tok/s | 同上 | 第三方；TCO 口徑未說明 |
| I3 | 每顆每秒 3,707 total token（prefill-heavy）；677（decode-heavy） | Qwen3.5-397B-A17B；FP8 啟用值量化 | 8K/1K 與 1K/8K；併發 64；單主機 4 顆 | Google for Developers，〈Systems Engineering Playbook… Ironwood〉，2026-07-14，https://developers.googleblog.com/systems-engineering-playbook-optimizing-qwen-35-397b-moe-on-ironwood-tpu7x/ ；摘要1。短引「actual throughput of 3,707 tokens/s/chip」 | Interested-party（Google） |
| I4 | TPU 的每美元 token 是 GB300 FP4 的 1.67 倍（Qwen3.5、FP8）；Kimi K3（MXFP4 權重）改由 GB300 FP4 領先 1.5–2.6 倍；GLM-5.x 在每用戶 100 tok/s 時，GB300 FP4 的每美元 token 是 TPU 的 3.6 倍 | 多模型 | AgentX 多輪長上下文；每個結果用 24–32 顆 | SemiAnalysis〈The Iron(wood) Throne〉，2026-11-05，https://newsletter.semianalysis.com/p/tpu-strikes-the-king ；摘要1；**絕對吞吐只在圖上，讀不到** | 第三方；只有比例 |
| I5 | 16 顆 TPU v7 跑單一用戶 709 tok/s（16 顆 GB200 為 452）；Qwen 3.8 27B 在 4 顆上，單用戶 1,515 tok/s | Kimi K3（2.8T 參數）；精度未說明 | 低批次、單用戶；有推測解碼 | OfficeChai，2026-09-28，轉述 SemiAnalysis 對 Inferact 量測的評論；摘要1 | 新創自測，經記者轉述 |

### 2b. 訓練（TPU v7，DeepSeek-V3 671B 預訓練，FP8）
| 顆數 | Part 1（2026-11-30）每顆 tok/s → EMFU | Part 2（2026-12-02）每顆 tok/s → EMFU | 我換算的 TK 口徑 MFU（分母 FP8 峰值）[Derived] |
|---|---|---|---|
| 2,048 | 2,057 → 3,736；42.8%（概述段另寫 56%，原文自相矛盾） | **4,997；57%** | 0.279 |
| 4,096 | 1,971 → 3,084；34.9% | **4,790；55%** | 0.268 |
| 8,192 | 1,568 → 2,501；28.9% | **3,689；45%** | 0.206 |

- 來源：https://developers.googleblog.com/benchmarking-moe-training-on-ironwood-part-1-scaling-to-8k-chips/ （Google，Ran Ran 等 9 人；摘要2，第二次專問 EMFU 的定義）。https://developers.googleblog.com/benchmarking-moe-training-on-ironwood-part-2-pursuing-peak-performance/ （Google，Kevin Wang 等；摘要1）。Part 2 短引「4,997, 4,790, and 3,689」「57%, 55%, and 45%」。性質 Interested-party（Google 自測）。條件：序列長 4,096，全域批次 16,384 序列；FP8 用 E4M3／E5M2；全部跑在單一 ICI 域內。
- MLPerf Training v6.1 的旁證：「8,192 Ironwood TPUs reached … target quality in 1.70 minutes」（blog.google，2026-11-16；摘要1）。與 Part 1 是同一次結果，**不算獨立來源**。
- **EMFU 分母原文沒有定義**（第二次讀仍然沒有）。我的反推：DeepSeek-V3 訓練每 token 約 258 GFLOP（6×37B＝222 GFLOP，加上 MLA 注意力約 31 GFLOP，再加約 2% 的 MTP）。4,997 × 258 GFLOP ÷ 2,307 TF＝0.559，與原文 57% 相符；Part 1 的 3,736 → 0.418，對原文 42.8% 也接近。**所以 EMFU 的分母應是 BF16 峰值**（Derived；每 token FLOPs 是我估的，可能有 ±5% 誤差）。換成 TK 的 J7 口徑（分母 FP8），MFU 約 0.21–0.28。

### 2c. 已搜尋，沒找到
- MLPerf Inference 的 Ironwood 提交：搜「MLPerf 2026 Google Ironwood TPU7x submission」，只找到 Training v6.1，沒有 Inference 數字。
- TPU v6e 的絕對推論吞吐：Google 2025-05 部落格只給 Llama 3.1 405B「1703 token/s」（多主機，沒寫顆數與精度）。Artificial Analysis 的 v6e 數據（Llama 3.3 70B 每百萬 token $5.13）出自 20261104 外部查核，本輪沒有重核。
- TPU 8t／8i 的任何實測：找不到。
- Gemini 在 TPU 上的每顆吞吐：Google 沒公布（搜尋與上述官方頁面都沒有）。

---

## 3. 用 Tokenomics 引擎（Perf 頁）算 TPU：還缺什麼、能先算什麼

### 3a. Perf 頁的推導鏈（v22.6；我用 Python 重做，20 欄逐格一致）
Perf 頁一路推到每 GW 產出，步驟如下：
1. **輸入：** 規格（Spec_Rack）、架構（Arch：各層級的啟用參數、層數等）、服務設定（Serving：SLO、ISL／OSL、MTP），以及**校準係數**（Calib 第 70–72 列：η_d、每層延遲、η_p）。
2. **prefill：** 每顆 prefill tok/s ＝ η_p × 峰值 ÷ 每 token FLOPs。
3. **decode：** 每步時間＝固定延遲（權重讀取÷頻寬＋層數×每層延遲）＋ B ×（算力、KV 讀取、EP 通訊三項中最大者）。在每用戶速度 SLO 下解出批次 B*，並受 HBM 容量限制。
4. **每顆總 tok/s：**（ISL＋OSL）÷ 每請求 GPU 秒。prefill 只計新鮮輸入，快取命中 55%。
5. **每 GW：** ×每 GW 顆數 × 8,760 小時 × 3,600 秒。

### 3b. TPU v7 代入值與標記
| 輸入 | 代入值 | 性質 |
|---|---|---|
| 峰值 | FP8 4.614 PF | Verified |
| HBM | 192 GB（官方是 GiB，約 206 GB；取保守值） | Verified |
| 頻寬 | 7.37 TB/s | Verified |
| EP 通訊頻寬（單向） | 0.6 TB/s＝1.2 雙向 ÷ 2 | 口徑比照 TK 把 NVLink5 1.8 雙向記為 0.9。Derived；3D torus 上 all-to-all 的有效值**找不到** |
| 專家權重 | 每參數 1 B（FP8）；變體 0.5625 B（MXFP4 權重，W4A8，偏樂觀） | Assumed |
| 每架顆數 | 64 | Verified |
| 每 GW 顆數 | 920 MW ÷ 1.085 kW＝847,926 | Derived |
| decode EP 基準寬度、prefill 實例顆數 | 32、4 | Analogy（GB300） |
| **η_d、每層延遲、η_p** | **甲：GB300 校準值**（0.0358、161 µs、0.30）；**乙：Hopper 值**（0.0429、242 µs、0.15） | **Analogy——這是最大的缺口** |

### 3c. 試算結果（100% 利用率；每 GW 一年；單位「京 token」＝10^16）
| 層級 | 每顆每秒 total token（甲 FP8／甲 W4／乙 FP8） | 每 GW 一年（京） | 對 VR200 引擎值 | 綁定項 |
|---|---|---|---|---|
| Luna | 16,645／16,993／14,225 | 44.5／45.4／38.0 | 0.36／0.37／0.31 | 算力 |
| Sol | 3,958／4,209／3,536 | 10.6／11.3／9.46 | 0.33／0.35／0.30 | 算力 |
| Astra | 838／840／693 | 2.24／2.25／1.85 | 0.32／0.32／0.27 | 算力（HBM 容量上限只剩 40 序列，接近邊界） |
| Terra | 6,469／6,764／5,523 | 17.3／18.1／14.8 | 0.34／0.35／0.29 | 算力 |

- **每顆功率敏感度（Sol，甲）：** 0.99 kW → 0.36；1.085 → 0.33；1.30 → 0.28；1.56 kW（以冷卻上限 100 kW ÷ 64 顆計）→ 0.23。
- **含義：** 引擎認為每一層級都由算力綁定。權重改成 4 bit 幾乎沒有幫助（+1–6%）。所以 TPU 對 VR200 的比，基本上就是「每 kW FP8 峰值 ÷ 每 kW NVFP4 峰值 × 效率」。

### 3d. 與實測對照（只有 I1 可以直接比）
- **做法：** 把引擎設成 Luna 架構（13B 啟用，最接近 Qwen3.5 的 17B 啟用；ISL 8K／OSL 1K 剛好相同），每用戶 20 tok/s、快取 0、不用 MTP。
- **引擎結果：** 甲（GB300 效率）每顆 20,892；乙（Hopper 效率）15,042；甲加 MTP 為 17,038。
- **按啟用參數 13/17 折算到 Qwen3.5：** 約 11,500–16,000。
- **對照：** 實測 9,364，是引擎的 0.6–0.8 倍。換句話說，引擎借用 NVIDIA 的效率，**可能高估 TPU 20–40%**。
- **限制：** 實測時間是 2026-09。Google 自稱 4–6 月間軟體讓吞吐提升 3.1–4.7 倍，SemiAnalysis 11 月又有更新的結果；而且只有單一機構、單一速度點。這一點**不足以擬合 TPU 自己的 η**（Calib 的方法要兩個點）。
- **另一個方向相反的旁證：** AgentX 說 TPU FP8 的每 TCO 效能是 GB300 FP4 的 1.42–1.67 倍（Qwen3.5）。引擎每顆比 TPU÷GB300 是 0.30；若 GB300 租價約 $5／顆·時、TPU 約 $1.6，每 TCO 效能的比約 0.94，比實測低約 1.5–1.8 倍。這表示在 Qwen3.5 這一點上，**引擎可能低估 TPU**。兩個對照的方向互相矛盾。結論是：**用借來的效率，誤差可能有 ±50%，而且方向分不出來**（這是資料本身的性質）。

### 3e. 其他代別（只作量級參考）
- **v6e**（INT8 1.836 PT、32 GB、1.64 TB/s、ICI 單向 0.4）
  - 每顆：Luna 4,721、Sol 1,553、Astra 353、Terra 2,085 tok/s。Sol 以上需要很寬的 EP 和 TP（32 GB 裝不下）。
  - 每 GW：依 Assumed 功率 0.43–0.86 kW，對 VR200 比 0.13–0.34。**功率沒有證據**，所以每 GW 的值只能給區間。
- **TPU 8i**（FP4 10.1 PF、288 GB、8.6 TB/s；每顆功率 1.19 kW，Assumed）
  - 每顆：Luna 37,492、Sol 9,386、Astra 1,773、Terra 15,071 tok/s。
  - 對 VR200 比：Luna 0.74、Sol 0.72、Astra 0.62、Terra 0.72；功率改用 1.5 kW 時為 0.49–0.59。
  - **功率、FP8 峰值、ICI 都沒有證據。**

### 3f. 訓練（Training 頁方法：FLOPs ÷（FP8 峰值 × MFU × goodput））
- **TK 方法代入 TPU v7：** Luna（每 token 112.6 GFLOP）在 MFU 0.225 時，每顆每秒訓練 8,296 token；MFU 0.28 時 10,324。
- **實測換成 TK 口徑：** MFU 0.21–0.28（見 2b），可以直接作為 TPU 的 MFU 證據。它是 Interested-party，只有一條路徑。
- **每 GW 一年（DeepSeek-V3 級，實測 × 84.8 萬顆）：**
  - 2,048 顆規模 1.34×10^17 token；8,192 顆規模 0.99×10^17 token（Derived；未扣 goodput）。

---

## 4. 活頁簿現值的比例，換成絕對數
VR200 的 Perf 引擎值（每 GW 一年，100% 利用率；第 98 列）：Luna 122.9、Sol 31.9、Astra 6.96、Terra 51.1 京。

| 層級 | 現值 0.35／**0.66**／0.84 × VR200（京／年） | 現值 0.66 隱含的 TPU 每顆 tok/s（84.8 萬顆／GW） | 由下而上（京；每顆 tok/s） | 差多少 |
|---|---|---|---|---|
| Luna | 43.0／**81.1**／103.3 | 30,341 | 38.0–45.4；14,225–16,993 | 現值基準約 1.8–2.1 倍 |
| Sol | 11.2／**21.1**／26.8 | 7,873 | 9.46–11.3；3,536–4,209 | 1.9–2.2 倍 |
| Astra | 2.44／**4.60**／5.85 | 1,718 | 1.85–2.25；693–840 | 2.0–2.5 倍 |
| Terra | 17.9／**33.7**／42.9 | 12,608 | 14.8–18.1；5,523–6,764 | 1.9–2.3 倍 |

- 持有比（0.65／0.70／0.90）不涉及 token，這次沒有換算。
- **差在哪：**
  1. **精度口徑。** 0.66 是「VR200 也用 FP8」的口徑（PR #172 E 節）。引擎裡的 VR200 用 NVFP4，35 PF。20261104 查核已量過：VR200 改用 FP8 時，引擎產出剛好減半。所以 0.66 ≈ 0.33 × 2，數學上自洽。但如果引擎的 VR200 維持 NVFP4，TPU 的引擎值就是 0.33。
  2. **外部證據是兩面的。** Qwen3.5 上 TPU FP8 勝過 GB300 FP4；Kimi K3、GLM 上 GB300 FP4 大幅領先。也就是說，「VR200 拿不拿得到 4 bit 的好處」要看模型。
  3. **效率係數是借來的**，影響 ±50%（見 3d）。
  4. 功率口徑：1.085 kW 是 pod 平均；若用設計值，結果再低 0–30%。
- **要讓現值 0.66 成立，哪個可觀測量必須是多少？** 在 TK 的 VR200 NVFP4 口徑下，TPU v7 的 Sol 每顆總吞吐要約 7,900 tok/s（每用戶 43 tok/s、快取 55%）。也就是 TPU 的有效 decode 效率要約為 GB300 校準值的 2 倍。或者，前沿模型在 NVIDIA 上實際也用 FP8 服務。

---

## 5. 結論：哪些有證據、哪些只能假設、怎麼補

| 輸入 | 證據狀態 | 有效獨立路徑 |
|---|---|---|
| 峰值、HBM、頻寬、ICI、每架顆數、pod 顆數 | Verified（官方規格表） | 1（官方表，依規則不需要第二來源） |
| 每顆所攤功率 1.085 kW | Verified 的 pod 數字 ÷ 顆數；口徑含網路，是否含冷卻不明 | 1 |
| 單顆 TDP、單架功率 | **找不到**（Google 從未公布） | 0 |
| 推論效率 η_d／延遲／η_p | **只能假設（Analogy）**；缺 TPU 在同一模型、兩個以上互動度的實測點 | 0（I1 只有單一點） |
| EP（ICI all-to-all）有效頻寬 | Derived；缺實測 | 0 |
| 生產精度（FP8 或 4 bit 權重） | 找不到（閉源三家都未公開） | 0 |
| 訓練 MFU | Interested-party 實測；分母是我反推的 | 1 |
| 價格 | 牌價 Verified（存檔 2026-10-25）；實付價為 SemiAnalysis 估計 | 牌價 1；實付 1 |
| TPU 8t／8i | 只有 FP4 峰值與記憶體（IP）；功率、FP8、ICI 都找不到 | 1 |

**補證方法（依 CP 值排序）：**
1. **首選：InferenceX 公開儀表板上 TPU v7 的整條吞吐–互動度曲線**（Qwen3.5 397B、GLM-5.x、DeepSeek；網站上的原始數據，不需登入）。
   - 做法：取同一設定下兩個以上互動度的點，照 Calib 第 59–62 列的聯立法擬合 TPU 自己的 η_d 與每層延遲，再用第三個點做樣本外驗證。
   - 證據強度：中（單一機構，常與 NVIDIA 合作；軟體版本敏感）。成本低，約 1 小時。它會直接取代第 3 節最大的 Analogy。
2. **次佳：Google 自家可重現的數字。**
   - 做法：讀 2026-07 Playbook 的完整圖表，以及 vllm-project/tpu-inference repo 裡的 benchmark 設定和結果；找 Google 已公布的每用戶速度和併發，換算出第二個來源的單點。
   - 證據強度：中（Interested-party，但與 InferenceX 獨立，可湊成兩條路徑）。成本中，約 1–2 小時。
3. **第三：功率補證。**
   - 做法：等 Google 生命週期／CCI 論文的 Ironwood 版（2025 年版已列 v6e 機群平均功率），或找 Hot Chips 2025 Ironwood 主講投影片的原檔（本輪只讀到機架教學場）。
   - 證據強度：高（若有 Google 實測）。成本：資料可得性低，建議設觸發條件等待，不主動花大量時間。
- **停損：** 功率區間 0.99–1.30 kW 對產出比的影響約 ±15%，比效率係數（±50%）小。先做方法 1；η 定下來之前，不值得再追功率。
- **重判觸發：** InferenceX 或 MLPerf Inference 出現 TPU v7 同一模型多點數據；Google 公布 Ironwood 或 TPU 8 的單顆功率；TPU 8i 上市並有實測。

## 6. 沒做到或無法核對的事
- cloud.google.com/tpu/docs/tpu7x 與 cloud.google.com/tpu/pricing 的權限請求逾時，沒有送出。前者改讀 docs.cloud.google.com 的同一份文件；後者改讀 ?hl=he 版，存檔 2026-10-25，可能不是現價。
- SemiAnalysis 各篇的付費段沒讀（未登入）：TPU TDP、TCO 細節、AgentX 絕對吞吐。AgentX 的絕對數字只在圖上，讀不到。
- InferenceX 儀表板原始數據沒抓，所以沒能擬合 TPU 自己的 η。這是下一步的首選。
- EMFU 的分母是我反推的；DeepSeek-V3 每 token FLOPs 是估值，沒有原文。
- v6e 的上市日期、每架顆數、冷卻方式沒有核對原文；v6e 和 TPU 8i 的功率都是 Assumed。
- 沒有逐字讀過任何全文；所有外部引述都是 WebFetch 摘要模型的轉述。
- 試算假設 TPU 也用分離式 P/D、wide EP、MTP（比照 GB300）。TPU 實際的服務架構沒有核對。
- 本報告數字沒有經過未參與的代理獨立核對。若要給 Andy 判讀，依規則需要另派代理核對。
