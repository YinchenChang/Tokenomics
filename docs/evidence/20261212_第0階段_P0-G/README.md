> 查證日期：2026-12-12
> 性質：唯讀查證，未改模型
> 讀取等級說明：外部網頁多為摘要工具讀一次（等級 3），未逐字複核
# P0-G 查證報告：訓練一個頂級模型要多少算力（由下而上證據）

本報告適用「高不確定性預估工作原則」（company-models/docs/plan/高不確定性預估工作原則.md）。本輪只做查證，沒有改任何檔案。讀取方式的寫法：「摘要一次」指 WebFetch 摘要讀一次；「摘要兩次相符」指讀兩次、內容一致。WebFetch 只給 125 字元以內的短引，所以沒有一筆是逐字全文。

## 0. 先講結論（證據邊界）

- **預訓練**：Astra 預訓練 6.84e25 FLOP、最終訓練合計 1.008e26 FLOP。這和 Anthropic「今年發布的多數 Claude 模型低於 1e26」的說法相容；但比 Epoch 對 GPT-6 Astra 的 9.4e26 低 9.3 倍。兩者都只有一條獨立路徑，分不出哪一個對。另外，Anthropic 原文**沒有說明 1e26 是否包含 RL**。
- **RL**：活頁簿 Astra「RL ÷ 預訓練 GPU 小時＝1.13」，只有 xAI 對 Grok 4 的說法（RL 約達預訓練規模，利害關係方）支持。開源與論文的點都落在 0.01–0.15。由下而上拆解後，Astra 的 9.6T rollout token 等於 1,830 萬次「題目 × 16 樣本 × 32K」。公開的 RL 題庫大約 8.5 萬到 10 萬題，所以這個數字等於每題要重複約 180–215 輪，否則題庫必須大 100 倍以上。這是本輪最大的未解點。
- **rollout 對 trainer 的算力比**：活頁簿 1.23 倍，Olmo 3 實測是 2.5 倍（以 GPU 數計）到約 5 倍（以算力計）。活頁簿可能低估 rollout 的比重。
- **環境 CPU**：找到一個直接量測（Amazon Sandman：每個沙盒 2 vCPU、8 GiB；沙盒資源成本是 GPU 成本的 1.7–4.0%）。照這個比例，Astra 的 RL 環境 CPU 約 50–120 萬美元。這是很小的一項，但活頁簿目前完全沒有這一列。
- **發布前評測**：沒有任何公司公布評測的總 token 量，只能從「題數 × 次數 × 每題 token」拼湊，無法核對 Astra 的 0.1T。
- **正式訓練以外的實驗**：Epoch 的三家公司數字已回到原文（Epoch 自家 Substack 版）確認，研發倍數 8 落在 4.4–10.4 的區間內。但這只是一條路徑，而且是以支出為口徑，不是 FLOP。「每位研究員分到多少算力」「一年訓練多少內部模型」都**找不到數字**，唯一的近似是 METR 說 OpenAI 自 GPT-3.5 起公布了 13 個模型的損失。

---

## 1. 預訓練

### 1.1 公開的訓練算力、參數、token

| 模型 | 數字 | 來源與讀法 | 性質 |
|---|---|---|---|
| Llama 3 405B | 3.8e25 FLOP、15.6T token、最多 16K H100、BF16 MFU 38–43%、有效訓練時間 >90%、54 天內 466 次中斷 | Meta〈The Llama 3 Herd of Models〉arXiv 2407.21783（ar5iv 鏡像 https://ar5iv.labs.arxiv.org/html/2407.21783），摘要一次；短引 "pre-trained using 3.8×10^25 FLOPs" | Interested-party（Meta 自揭） |
| DeepSeek V3 | 14.8T token；預訓練 2.664M H800 GPU 小時（全部 2.788M） | 活頁簿 SRC_MOD_039–041（已讀原文，2026-11-01）；本輪沒有重讀 | Interested-party（DeepSeek） |
| DeepSeek V4-Flash／Pro | 32T／33T token | Hugging Face Papers 鏡像 https://huggingface.co/papers/2606.19348.md（2026-06-19），摘要一次；短引 "DeepSeek-V4-Flash on 32T tokens and DeepSeek-V4-Pro on 33T tokens" | Interested-party。該文沒有 GPU 小時與成本 |
| Olmo 3 32B | 5.5T token 先在 512 GPU 上跑 9.5 天，再在 1,024 GPU 上跑 35 天；Think 版全程約 56 天 × 1,024 H100，約 275 萬美元（每小時 2 美元） | Ai2，arXiv 2512.13961，摘要一次；短引 "this would cost $2.75M" | Verified 級的開放報告（Ai2 揭露）；GPU 小時約 97.7 萬是 Derived（9.5×24×512＋35×24×1024） |
| MiniMax-M1 | 總參數 456B、啟用 45.9B | arXiv 2506.13585 摘要一次 | Interested-party |
| Grok-3 | 4.6e26（Epoch 估計） | 活頁簿 SRC_MOD_033；本輪沒有重讀 | Analogy |
| GPT-6 Astra | 9.4e26（區間 5e26–2e27；100,000 顆 GB200；信度 Likely） | 活頁簿 SRC_MOD_055（2026-12-06 讀取 Epoch CSV）；本輪想重新下載 epoch.ai/data/frontier_ai_models.csv，被工作環境的網路設定擋下（HTTP 403），**沒有重讀** | Analogy（Epoch 由硬體數量推估） |
| GPT-4.5 | 預訓練約 2 億美元、後訓練約 200 萬美元（Epoch 舉例用的數字） | Epoch〈Why GPT-5 used less training compute than GPT-4.5〉2025-09-26，https://epoch.ai/gradient-updates/why-gpt5-used-less-training-compute-than-gpt45-but-gpt6-probably-wont，摘要一次 | Analogy（Epoch 估計） |
| Google Gemini、Mistral、Llama 4 | 沒有查到數字 | Llama 4 的 Azure 模型頁「Training disclosure」底下是空的（摘要一次）；Gemini 與 Mistral 本輪**沒有查** | 找不到／未查 |

Epoch 的「超過 1e25 FLOP 模型」頁（https://epoch.ai/data-insights/models-over-1e25-flop）只更新到 2025-06，而且 WebFetch 讀出的表格欄位錯位，**不採用**。

### 1.2 Anthropic〈Measuring model capabilities for pacing the frontier〉

- 出處：https://www.anthropic.com/research/measuring-capabilities-pacing-frontier，Jared Kaplan（共同創辦人兼首席科學長），2026-12-04。摘要兩次相符；用 curl 讀原始 HTML 被網路設定擋下（403）。
- 措辭（本人說）："were trained with less compute than 1e26 FLOPs"、"In many cases they used considerably less."
  - 適用範圍是「Anthropic 今年發布的多數 Claude 模型，包含一些推進前緣的模型」，不是全部模型，也不是其他公司的模型。
  - 該文另有一句 "training compute for our models has typically been overestimated in public discussions"。
- **是否包含 RL：原文沒有定義。** 唯一的定義是 FLOPs＝"the number of calculations in a training run"。另一句 "it does not depend on the second stage of training, reinforcement learning (RL)" 說的是預訓練損失，不是算力。
- 第二來源：共同創辦人 Sam McCandlish 2026-12-04 在 X 發文，WebProNews 轉述（https://www.webpronews.com/anthropic-mccandlish-claude-models-under-1e26-flops/，2026-12-08，Matt Milano），摘要一次。措辭與 Kaplan 相同，也**沒有說是否含 RL**。他另外說 "we think we train more efficiently than our peers"，這表示 Anthropic 的數字不能直接套到 OpenAI 或 GPT-6 Astra。
  - 這兩條是同一家公司的說法，有效獨立路徑只算 1 條。性質：Interested-party（Anthropic；該文同時在主張以損失取代算力門檻，有政策立場）。
- **圖一**（摘要一次）：左右兩張折線圖，縱軸是預訓練損失（對數刻度），橫軸是 2022 到 2027。
  - 左圖是 Anthropic：損失約 0.22–0.32，圖例分「已發布（當時最低損失）／其他已發布／內部模型」。標名的點有 Claude 1、Claude 3 Opus、3.5 Sonnet、Opus 4、Mythos Preview。
  - 右圖是 OpenAI：損失約 0.70–1.00，圖例分「已發布／未發布內部模型」。標名的點有 GPT-3.5、GPT-4、GPT-4.5、GPT-5／5.1、GPT-6.2 Astra（未發布內部模型）。
  - 圖說："The datasets and units differ, so heights are not comparable"。
  - **已發布與內部模型各有幾個點：讀不到。** 頁面文字沒有點數，圖檔也抓不下來。
  - 另一句："The lowest-loss internal Anthropic model on this plot is our most capable internally deployed model."
- 「數千個 RL 環境」：原文是 "Anthropic has thousands of RL environments"（摘要兩次相符），出現在「環境設計錯誤會教壞模型」的段落，不是講算力。

### 1.3 OpenAI〈Perplexity and Intelligence〉與 METR

- OpenAI：https://openai.com/index/perplexity-and-intelligence/，Jakub Pachocki（首席科學家），2026-11-22，摘要一次。
  - 原文只說圖中是 "starting with GPT‑3.5" 的模型，**沒有寫明數量**。
  - 原文沒有任何 FLOP、RL 算力或每年模型數。
  - 註 5 說 2026 年的加速主要來自 "long term research and compute investments"。
- METR：https://metr.org/blog/2026-11-24-interpreting-a-recent-acceleration-in-pretraining-loss/，Ajeya Cotra、Jean-Stanislas Denain、Tom Cunningham，2026-11-24（11-30、12-04 更新），摘要一次。
  - 短引 "the base-model log-perplexity of 13 models it has trained since GPT-3.5"，範圍 "from GPT-3.5 (2022) to GPT-6.2 Astra (late 2026)"。
  - 「13 個」是 **METR 的說法（數 OpenAI 的圖）**，OpenAI 原文沒有寫數字。
  - METR 列出的待補資料包括 "experiment compute changed over time"，可見 METR 自己也沒有實驗算力的數字。

---

## 2. 強化學習

| 項目 | 數字 | 來源與讀法 | 性質 |
|---|---|---|---|
| DeepSeek R1 後訓練 | 合計 14.7 萬 H800 GPU 小時、29.4 萬美元；其中 R1-Zero 的 RL 10.1 萬 GPU 小時；R1 在 512 顆 H800 上跑「80 多小時」 | GPU 小時：LessWrong〈DeepSeek R1-Zero's RL training used 30× less compute…〉，joshbuild10，2026-11-07，摘要一次，短引 "post-training costs totalling at 147K GPU-hours"。512 顆與 80 小時：TechSpot，Skye Jacobs，2025-09-19，摘要一次（引 Nature 論文） | Interested-party（DeepSeek）；轉述屬二手。Nature 補充資料 PDF（https://media.springernature.com/...MOESM1_ESM.pdf）**沒有讀** |
| R1-Zero rollout 形狀 | 10,400 步、每步 32 題、每題 16 個樣本、每次重複使用 1 次、平均回應約 6,100–7,000 token；RL 算力約 2e22 FLOP（1.5e22–3e22），約為 V3 預訓練 3e24 的 0.7% | 同上 LessWrong（作者引 R1 論文附錄 B.4.4，並從圖讀數） | 形狀：Interested-party；FLOP：Analogy（作者自估） |
| 由此推得的 rollout token | 10,400×32×16×6,100 ≈ **0.032T** | Derived | Derived |
| 由此推得的 RL 有效 MFU | 2e22 ÷（10.1 萬 GPU 小時 × 3,600 × 1.979e15 FP8 dense）≈ **2.8%**（區間 2.1–4.2%） | Derived；分母 1.979 PF 沿用活頁簿 Hopper 的值 | Derived |
| DeepSeek-V3.2 | 後訓練預算「超過預訓練成本的 10%」；代理任務合成 "over 1,800 distinct environments and 85,000 complex prompts"；題數分別為程式代理 24,667、搜尋代理 50,275、通用代理 4,417（1,827 個合成環境）、程式直譯器 5,908 | arXiv 2512.02556v1，摘要一次；短引 "a post-training computational budget exceeding 10% of the pre-training cost" | Interested-party（DeepSeek） |
| DeepSeek V4 | OPD 用 "more than ten teacher models"；程式代理每次最多 500 步、最長 512K 上下文；單一 DSec 叢集管理 "hundreds of thousands of concurrent sandbox instances" | HF Papers 鏡像 2606.19348（後半段），摘要一次 | Interested-party。**沒有** RL GPU 小時、每題樣本數或環境數 |
| MiniMax-M1 | 完整 RL 在 512 顆 H800 上跑 3 週，租金 534,700 美元 | arXiv 2506.13585 摘要，摘要一次；短引 "full RL training on 512 H800 GPUs to complete in only three weeks" | Interested-party。Derived：約 25.8 萬 GPU 小時、每小時約 2.07 美元 |
| MiniMax M2.5（Forge） | "over a hundred thousand distinct real-world agent scaffolds and environments"；上下文最長 200K；每日處理「數百萬樣本」；前綴樹合併訓練加速 40 倍 | https://minimax.io/news/forge-scalable-agent-rl-framework-and-algorithm（2026-02-13），摘要一次 | Interested-party。「環境」的定義比 Anthropic 寬，不能直接比 |
| Kimi K2 | 3,000+ 個真實 MCP 工具、20,000+ 個合成工具、"thousands of distinct agents"；沙盒 "over 10,000 concurrent sandbox instances"；預訓練 15.5T token | arXiv 2507.20534v2，摘要一次（只讀到前 10 萬字元，RL 基礎設施段落沒讀到） | Interested-party（Moonshot） |
| Olmo 3 Think 32B | 第一次 RL 約 5 天（28 節點＝224 GPU）；3.1 版再跑 21 天 × 224 GPU；共 750 步，延長到 2,300 步；約 10 萬題；rollout 最長 32K、推理模型平均超過 1 萬 token；"8 H100 nodes for training and 20 nodes for inference"；"approximately 5x as much for inference as for training"；learner "spends 75% of the time waiting for data"；RL 效率提升 4 倍（881→2,949 tok/s） | arXiv 2512.13961，摘要一次（兩段）；Ai2 部落格 https://allenai.org/blog/olmo3，摘要一次 | 開放報告。Derived：RL 約 14 萬 GPU 小時 ÷ 預訓練約 97.7 萬 ≈ **0.14**（未含中段訓練，偏高估） |
| xAI Grok 4 | 在 20 萬顆 GPU 的 Colossus 上做 RL，規模約達預訓練；訓練算力效率提升 6 倍；算力比前代多一個數量級以上 | x.ai/news/grok-4 轉址到 spacexsi.com/news/grok-4（2025-07-09），摘要一次（只能轉述，不能逐字） | Interested-party（xAI）；「約達預訓練規模」的口徑不明 |
| GPT-4.5 | 後訓練約為預訓練的 1%（200 萬美元對 2 億美元） | Epoch，2025-09-26，摘要一次；同文說過去 "100× more pre-training than post-training compute"，後訓練可 "scaled up 10× every 4 months" | Analogy |
| RL 環境價格與每題算力 | 每題 200–2,000 美元；UI 仿站每個約 2 萬美元；高品質 Slack 仿製約 30 萬美元；Anthropic 曾討論一年內在 RL 環境花 10 億美元以上（The Information，2025-09，經 Epoch 轉述）；可用門檻：64 或 128 次 rollout 至少成功 1 次 | Epoch〈State of RL envs〉2026-01-12，Denain 與 Chris Barber，https://epoch.ai/gradient-updates/state-of-rl-envs，摘要一次（18 人訪談） | Analogy（訪談）；10 億美元屬記者報導、二手 |
| Mechanize 每題算力 | 每題 64 次 rollout × 50 萬 token × 每百萬 token 15 美元（Grok 4 API 價）＝每次 480 美元；重複使用 5 次＝2,400 美元 | https://www.mechanize.work/blog/cheap-rl-tasks-will-waste-compute/，Erdil、Barnett、Besiroglu，2025-08-18，摘要一次 | Assumed（50 萬 token 是外推值；以 API 售價計，不是 GPU 成本） |
| 非同步 RL 效率 | 活頁簿已收錄 1.5–2.7 倍（S45–S49，T10）。本輪新增 Olmo 3 的 4 倍（是整體工程改善，不只非同步） | 同上 Olmo | 開放報告 |

**OpenAI、Anthropic、Google 都沒有公布 RL 的 GPU 小時、環境數以外的題數、每題樣本數或 rollout 長度。** 這些是**找不到**，不是已確認不存在。

---

## 3. 環境用的 CPU

| 項目 | 數字 | 來源與讀法 | 性質 |
|---|---|---|---|
| 每個沙盒的資源 | "each sandbox requests 2 vCPUs and 8 GiB of memory" | Amazon〈Sandman: A Sandbox Service for Production Agentic RL〉arXiv 2610.39711（預印本，2026-10 下旬），摘要一次 | Verified 級量測（生產系統），單一來源 |
| 沙盒成本占 GPU 成本 | "sandbox resource costs at 1.7–4.0% of GPU costs"（以隨需牌價計） | 同上 | 同上 |
| 並發規模 | 峰值 11,858 個沙盒，同時最多 432 顆 B200；沙盒存活時間有 74–91% 在等模型生成；建立時間中位數 5–7 秒；SWE 映像檔 1.25–8.4 GB | 同上 | 同上。Derived：約每顆 GPU 27 個沙盒（兩個峰值不一定同時發生） |
| 其他並發規模 | Kimi K2 超過 1 萬；DeepSeek V4「數十萬」；Kimi 在阿里雲的目標是「數十萬」並發、每分鐘可開「數萬」個 | 見第 2 節；阿里雲部落格 2026-03-12，摘要一次 | Interested-party |
| SWE-bench 評測執行 | 500 題 Verified 在 32 核、128 GB 的單機上跑 62–73 分鐘 | Epoch〈swebench-docker〉2025-07-10，摘要一次 | Derived：約 33–39 核心小時，每題約 4–5 核心分鐘（**只算測試執行，不含代理多步互動期間**） |
| 資源對評測分數的影響 | Terminal-Bench 2.0：資源從 1 倍到不設上限，分數差約 6 個百分點，基礎設施錯誤率 5.8%→0.5%；SWE-bench 記憶體加到 5 倍，分數只多 1.54 個百分點 | Anthropic〈Infrastructure noise〉Gian Segato，2026-02-05，摘要一次 | Interested-party；**沒有每題 CPU 數字** |
| 產業 CPU 比例（質性與宣稱） | Intel 財務長：CPU 對 GPU 由 1:8 變 1:4，可能接近 1:1；Arm 執行長：每 GW 約 3,000 萬核心，代理工作負載下約 1.2 億 | Tom's Hardware，Luke James，2026-04-29，摘要一次（記者轉述兩位執行長） | Interested-party（CPU 廠商） |
| CPU 採購與合約 | Meta 與 AWS 簽多年、數十億美元合約，採用「數千萬」個 Graviton5 核心做代理工作負載（金額未揭露，至少 3 年） | 同上 | 報導；Interested-party（AWS） |
| Vera CPU 交付 | NVIDIA 2026-05 起交付 Vera CPU 伺服器給 Anthropic、OpenAI、SpaceXAI（各一套，沒有數量）；只有 SpaceXAI 被寫明在評估 RL 與代理模擬；OCI 計畫部署「數十萬顆」 | NVIDIA 部落格 https://blogs.nvidia.com/blog/vera-cpu-delivery/（2026-05-18，08-27 更新），摘要一次 | Interested-party（NVIDIA） |

**找不到**：任何一家模型商公布「每次 rollout 用多少 CPU 核心小時」。也找不到 OpenAI 或 Anthropic 有數量或金額的 CPU 合約；HPCwire 的相關報導抓取失敗。

---

## 4. 發布前評測與安全測試

- Claude Opus 5.5 系統卡：只讀到 Zvi Mowshowitz 的整理（https://thezvi.substack.com/p/claude-opus-55-the-system-card，2026-09-23），摘要一次，是二手。系統卡 PDF 本身**沒有讀**。
  - 紅隊時數：10a Labs 56 小時、82 段對話；Trajectory Labs 95 小時、約 29,000 次請求。
  - 隨機行動測試 4,000 個樣本；約 500 份內部 Claude Code 對話紀錄；訓練中獎勵投機 0.63% 的 episode。
  - **沒有評測數量總數、token 預算或評測算力。**
- Artificial Analysis 智慧指數，每題輸出 token（最高推理檔）：Claude Opus 5.5 約 11.9 萬、Opus 5 約 7.3 萬、GPT-6 Astra 約 2.7 萬（https://artificialanalysis.ai/articles/claude-opus-5-5，2026-09-22，摘要一次）。性質：Verified 級第三方量測，但這是外部基準，不是公司內部的評測。
- 其他規模的例子：Anthropic 的 SWE-bench 實驗是 227 題 × 10 個樣本；DeepSeek V4 的 Codeforces 是 114 題 × 32 個候選、內部研發程式題 30 題。
- **能否估出 token 量：不能直接估。** 反推成立條件：Astra 的評測 0.1T，以每題 10 萬 token 計，需要約 100 萬次「題目 × 試次」；以 2.7 萬 token 計，需要約 370 萬次。沒有任何公開資料能證實或否定這個量級。OpenAI 與 Google 最新的系統卡**沒有查**。

---

## 5. 正式訓練以外的實驗

- **Epoch 三家公司的原文**：〈Final training runs account for a minority of R&D compute spending〉，JS Denain 與 Cheryl Wu，2026-03-24，Epoch 自家 Substack 版 https://epochai.substack.com/p/final-training-runs-account-for-a，摘要一次。epoch.ai 的同一篇（https://epoch.ai/gradient-updates/r-and-d-vs-training-compute）請求權限時逾時，**沒有讀到**。
  - 短引："9.6% for OpenAI"、"22.6% for MiniMax"、"12.3% for Z.ai"。
  - 期間：OpenAI 為 2024 年（研發算力約 50 億美元、最終訓練約 5 億美元）；MiniMax 為 2024Q4–2025Q3（研發算力 1.41 億美元）；Z.ai 為 2024H2–2025H1（2.16 億美元，以 1 美元兌 7.2 元人民幣換算）。
  - 資料源：MiniMax 與 Z.ai 是香港招股書（2026-01 初）；OpenAI 是 Epoch 先前的估計。最終訓練的算力是 Epoch 資料庫的估計，不是公司揭露。
  - 定義：最終訓練包含預訓練與後訓練（含 RL），與活頁簿 J10 口徑相同。
  - 方法假設：MFU 0.15–0.35；RL 的 MFU 正文寫 0.05–0.20、附錄寫 0.01–0.10，原文前後不一致；每 GPU 小時 1.5–3 美元。
  - 注意：這是**支出**口徑。MiniMax 扣掉 Hailuo 02 後只有 12.2%（6.4–23.5%）。作者自己說三家樣本太少。
  - 性質：Analogy。有效獨立路徑：1 條（Epoch）。
- **OpenAI 2024 算力**：約 70 億美元，其中研發約 50 億、推論約 20 億；"most" 的研發用在研究、降風險實驗與未發布模型（Epoch〈OpenAI compute spend〉，Josh You，2025-10-10，摘要一次）。研發算力 2025 年預計約 90 億美元（Epoch 2025-09-26 引 The Information）。性質：Analogy；原始資料來自記者報導，屬二手。
- **Epoch 三家公司整體**：研發加推論算力占總成本 54–62%，人事占不到 25%（https://epoch.ai/data-insights/company-spending-breakdown，2026-02-04，摘要一次）。
- **一年訓練多少內部模型**：唯一的近似是 METR 的「13 個模型，2022 到 2026 年底」，平均每年約 2.9 個（Derived）。但這 13 個只是 OpenAI 選來畫圖的預訓練模型，不等於全部內部模型。Anthropic 圖一點數讀不到。
- **每位研究員分到多少算力**：**找不到任何數字。** 搜到的只有 Zuckerberg 類「研究員看重算力」的質性說法，原文沒有核對。

---

## 6. 用 Astra 參數逐項對照（VR200，Training 頁 Q 欄）

| 輸入或結果（Astra） | 活頁簿值 | 外部證據 | 判定 | 最划算的補證法（首選／次佳／第三） |
|---|---|---|---|---|
| 預訓練 FLOP | 6.84e25（最終合計 1.008e26） | Anthropic：自家今年多數模型 <1e26（不知是否含 RL）；Epoch：GPT-6 Astra 9.4e26（5e26–2e27） | **兩條證據互相衝突**，差 9.3–13.7 倍；活頁簿站在 Anthropic 那一側。分不出哪一個對：一條是利害關係方、只講自家；另一條是由硬體數量推估 | 首選：在 epoch.ai 開放的瀏覽器重讀 GPT-6 Astra 的 CSV 列與 notes，確認 10 萬顆 GB200 與訓練天數的依據，並看 Epoch 是否因 Anthropic 文章修正估計（低成本）。次佳：找叢集規模 × 天數的報導，例如 SemiAnalysis（可能有付費牆）。第三：等 OpenAI 系統卡或監管申報 |
| 預訓練 token 60T | 60T | 開源最大的是 33T（V4-Pro）、15.5T（K2）、15.6T（Llama 3） | 沒有閉源證據；比開源上緣大 1.8 倍，屬 Assumed 的合理延伸 | 首選：讀 Kimi K3 的技術報告（活頁簿已登錄架構，未登錄 token 數）。次佳：Epoch 對 GPT-6 的資料量估計。第三：沒有 |
| MFU 0.25、goodput 0.9 | — | Llama 3：BF16 MFU 38–43%（折成 FP8 約 19–22%）、>90% 有效時間，**本輪已讀原文** | 有證據支持（Train_In 第 6、7 列可把「S37 待查」更新為已讀） | 已足，停損 |
| RL ÷ 預訓練（GPU 小時）1.13；FLOP 0.38 | — | R1 0.055；R1-Zero FLOP 約 0.007；V3.2 >0.1；Olmo 3.1 約 0.14；MiniMax-M1 約 25.8 萬 GPU 小時（缺預訓練分母）；GPT-4.5 約 0.01；Grok 4 約 1（宣稱） | **大多數證據不符**，只有 Grok 4 的利害關係方說法支持。Anthropic 的「預訓練被限制就會多做 RL」只是質性說法 | 首選：彙整開源報告的 RL 超參數（V4 第 5.2 節、Olmo 3 Table 49、GLM-5、K2 後半段、M1），算「題數 × 樣本 × 長度 × 輪數」，成本低、可得性高。次佳：用 Epoch／Mechanize 的每題成本 × 環境數反推上限。第三：等閉源揭露 |
| rollout 輸出 9.6T（倒推值） | 9.6T＝1,830 萬次 ×16×32,768 | R1-Zero 約 0.032T（Astra 是它的 296 倍）；V3.2 代理題 8.5 萬題、Olmo 約 10 萬題；Mechanize：每題每次 3,200 萬 token | **沒有證據支持。** 成立條件是：題庫約 10 萬題時要重複約 180–215 輪，或題庫約 1,800 萬題。MiniMax「十萬以上環境」與 Anthropic「數千個環境」都遠小於 1,800 萬 | 同上一列 |
| 每題 16 個樣本 | 16 | R1-Zero 16（Interested-party）；Mechanize 假設 64；Epoch 訪談說可用門檻是 64 或 128 次至少成功 1 次 | 部分支持；前緣代理任務可能偏高（32–64） | 首選：開源論文的超參數表。次佳：Epoch 的環境 FAQ。第三：沒有 |
| rollout 輸出 32,768、輸入 16,384 | — | Olmo 平均 >1 萬、最長 32K；R1-Zero 約 6–7 千；V4 程式代理最長 512K、500 步；Mechanize 外推 50 萬；AA：Opus 5.5 每題 11.9 萬 | 量級合理，但代理任務的長尾可能更長 | 首選：DeepSeek V4／GLM-5 RL 段落的平均長度。次佳：AA 的 token 數。第三：沒有 |
| rollout 效率 0.85 | — | Olmo learner 有 75% 時間在等資料（這是 trainer 閒置，活頁簿沒有對應項）；非同步 1.5–2.7 倍、Olmo 4 倍 | 方向有支持；但**活頁簿沒有把 trainer 的閒置算成 GPU 小時** | 首選：從 Olmo 3 推導 trainer 閒置率，列為新輸入的提案（屬判斷類，交 Project）。次佳：Sandman 的時間分解。第三：沒有 |
| rollout ÷ trainer GPU 小時 | 1.23 倍 | Olmo 3：GPU 數 2.5 倍、算力約 5 倍 | **不符**，活頁簿偏低（同時可能高估 trainer 的 MFU） | 同上 |
| RL 有效 MFU 6.8%（FP8） | — | R1-Zero 推得約 2.8%（2.1–4.2%）；Epoch 的 RL MFU 假設 0.05–0.20 或 0.01–0.10 | 有落差，活頁簿偏高約 2.4 倍，但 R1-Zero 的 FLOP 是第三方自估 | 首選：讀 Nature 補充資料表，確認 GPU 小時與步數。次佳：用 Olmo 的 tok/s × 參數量推算。第三：沒有 |
| 環境 CPU | **活頁簿沒有這一列** | Sandman：GPU 成本的 1.7–4.0%；每沙盒 2 vCPU、8 GiB | 沒有輸入。照比例算，Astra RL 約 2,890 萬美元 × 1.7–4% ≈ **49–116 萬美元**（Derived），對總額影響很小 | 首選：以 Sandman 的比例列為 Analogy 對照列，不進推導（是否新增屬判斷類）。次佳：Terminal-Bench 每題規格 × 平均存活時間。第三：Arm「每 GW 1.2 億核心」只作上限參考 |
| 評測 0.1T | — | 沒有總量資料 | **沒有證據**；只能給成立條件（約 100 萬–370 萬次題目 × 試次） | 首選：讀 Opus 5.5 系統卡 PDF，數評測項目 × 試次，再乘 AA 的每題 token。次佳：OpenAI 與 Google 系統卡。第三：維持 Assumed |
| 合成資料 3T、SFT 0.1T、蒸餾 0.2T、長上下文 2T | — | V4：OPD 教師超過 10 個；其他沒有數字 | 沒有證據 | 對總量影響小，依原則二暫不查（停損） |
| 研發倍數 8 | — | Epoch 4.4–10.4（扣掉 Hailuo 後 MiniMax 約 8.2）；OpenAI 2024 約 10 倍 | 有證據支持，但只有 1 條獨立路徑、支出口徑 | 首選：在 epoch.ai 讀原文（附錄、Monte Carlo 設定）。次佳：MiniMax／Z.ai 招股書的研發算力原始科目。第三：OpenAI 2025 數字（The Information 有付費牆，不登入） |
| 計畫數 N_major 1、N_refresh 2；J8 落差 6.33 | — | METR：13 個模型 ÷ 約 4.5 年 ≈ 2.9 個／年 | 方向一致，但只是已畫出的預訓練模型，下限性質 | 首選：讀不到圖一點數，等 Anthropic 或 OpenAI 公布資料。次佳：數 Epoch 資料庫中各家每年模型數。第三：沒有 |

---

## 7. 沒做到或無法核對的事

1. Anthropic 圖一的點數：頁面文字沒有；用 curl 讀原始 HTML 被網路擋下（403）。沒有讀到。
2. epoch.ai 的 r-and-d-vs-training-compute 原頁：權限請求逾時，改讀同篇的 Epoch 自家 Substack 版。Epoch CSV 被網路擋下（403），GPT-6 Astra 9.4e26 沒有重讀。
3. DeepSeek V4 的 arXiv 原頁：權限請求未發出，改讀 Hugging Face Papers 鏡像。
4. DeepSeek R1 的 Nature 補充資料 PDF 沒有讀，14.7 萬與 10.1 萬 GPU 小時來自二手轉述。The Register 的報導轉到 tollbit 付費閘門，沒有讀。
5. xAI 頁面轉址到 spacexsi.com，只能取得轉述，不能逐字引用。
6. HPCwire 的 Vera CPU 報導抓取失敗。
7. 沒有查：Google Gemini、Mistral 的訓練算力；OpenAI 與 Google 的最新系統卡；GLM-5 的 RL 細節；Kimi K2 後半段（RL 基礎設施）；Olmo 3 Table 49（每題樣本數）。
8. 活頁簿只讀了 Train_In、Training、Alloc_In、Alloc、SRC_Model、Tech_Registry T10、DB_Evidence 與 Checks 的相關列；Decisions 與 Gov_Map 沒有讀。技術週讀沒有讀，三篇文章都直接讀原頁。
9. 全部外部讀取都是 WebFetch 摘要，除了 Anthropic 文章讀兩次以外，其餘各讀一次；沒有逐字全文核對。

## 給 chat 端的判斷事項（只列出，不決定）

- Astra 的 RL ÷ 預訓練 1.13 與 rollout 9.6T：證據多數在 0.01–0.15，只有 Grok 4 支持約 1。是否要做「題數 × 樣本 × 長度 × 輪數」的由下而上重建，屬判斷類。
- 是否新增「環境 CPU」與「trainer 閒置」兩項輸入。
- 怎麼解讀 Anthropic 1e26 與 Epoch 9.4e26 的衝突（J8）。
