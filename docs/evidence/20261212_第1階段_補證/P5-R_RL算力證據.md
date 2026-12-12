> 查證日期：2026-12-12　性質：唯讀查證，未改任何 repo、未 commit
> 適用「高不確定性預估工作原則」（company-models/docs/plan/高不確定性預估工作原則.md，已讀）
> 讀法標記：「摘要一次」＝WebFetch 小模型摘要讀一次（附短引，非逐字全文）；「兩次相符」＝兩個不同來源或兩次讀取內容一致；「沿用 P0-G」＝本輪未重讀。WebFetch 回傳的都是快取副本（stored copy），擷取日早於今天。
> 環境限制：curl 直連 arxiv.org 被工作環境網路擋下（403），所以全部經 WebFetch；nature.com 主文抓取失敗（client_error），改讀 Springer 補充資料 PDF 與 arXiv 2501.12948 最新版。

# P5-R：強化學習後訓練中 rollout 與 trainer 的算力（原始量蒐集）

## 0. 先講結論（證據邊界）

1. **GPU 顆數比（rollout：trainer）**：公開的分離式（rollout 與 trainer 用不同 GPU）設定落在 **1：1 到 5：1**。
   - 1：1：Meta LlamaRL 405B（512／512）、SemiAnalysis 自己的 GLM-5 實驗（128／128）。
   - 2.5：1：Olmo 3 Think 32B（160／64）。2.75：1：INTELLECT-3（44／16 節點）。3：1：SemiAnalysis 的 Qwen3-235B Thinking 實驗（192／64）。3.5：1：Olmo 3 7B（56／16）。
   - **5：1：Alibaba RollArt 的生產叢集（超過 3,000 顆 GPU、數千億參數 MoE）**。這是目前唯一的「生產規模」數字，單一來源，Interested-party（Alibaba）。
2. **顆數比不等於算力需求比**：1：1 的設定裡 trainer 也有 74% 的時間在等資料（SemiAnalysis GLM-5 例）。Olmo 3 的 learner 有約 75% 時間在等；RollArt 生產環境的 trainer「get_batch 阻塞占迭代時間最多 62%」。也就是說，**trainer 真正需要的 GPU 時間大約只有它被分配到的 25–50%**。
3. **以 FLOP 計，rollout 反而是小頭**：R1-Zero 由下而上的粗算（Derived），rollout 前向只占總 FLOP 約 20%（rollout 2N、參考模型 2N、訓練 6N）。但 rollout 是逐 token 解碼，受記憶體頻寬限制，Olmo 3 32B 推得 rollout 有效 MFU 約 0.9%，trainer 約 30%。**所以 rollout 的 GPU 小時必須用 roofline（記憶體頻寬與 KV 快取）去算，不能用 FLOP ÷ MFU 的單一比例去算**。這是本輪對公式設計最重要的一點。
4. **時間占比（同步、共用 GPU 的設定）**：引用最多的是「rollout 占 70–90% 步驟時間」（ROLL Flash、RLBoost、AReaL、APRIL 等）。但一篇 2026-09 的綜述用生產 trace 自己量，只得到 **49%（基本）與 58%（長思考鏈）**；RollArt 的 SWE 代理實驗是生成 54%、訓練 23%、環境初始化 15%。「90%」是長輸出情境的上緣，不是常態。
5. **可以由下而上重算 GPU 小時的驗證點**：只有 **Olmo 3 Think 32B** 接近齊全；**DeepSeek R1-Zero** 只缺平均回應長度（只能從圖讀，屬第三方讀數）。其餘都缺一到三格（見 (c)）。
6. **離峰／可搶占產能**：沒有任何模型商揭露「rollout 用了多少離峰推論產能」。新增的間接證據：DeepSeek V4 §5.2.3 的 rollout 支援被搶占後用預寫日誌與保存的 KV 快取續跑（機制，不是比例）；SemiAnalysis 說「至少一家實驗室」在利用率低的推論叢集上跑合成資料（未具名，付費牆內只讀到片段）；RLBoost 的 spot 價格每 GPU 小時約為隨需的 25%。

---

## (a) 各系統卡片

### A1. Olmo 3／3.1 Think（Ai2，arXiv 2512.13961）——開放報告，主要驗證點

讀法：HTML 版分四段讀（0–10 萬、10–20 萬、30–40 萬、40 萬字元以後），各摘要一次。Table 49 摘要一次。

1. **模型**：32B 稠密；7B 稠密。層數本輪沒有讀到（32B 依 Olmo 2 架構應為 64 層，**Assumed，未核對**）。
2. **硬體**：H100（Table 49 圖說「GPU hours assume NVIDIA H100」）。
   - 32B：learner 64 顆、actor 160 顆（每個 actor TP8，即 20 個 vLLM 引擎）。正文：「8 H100 nodes for training and 20 nodes for inference」，兩者一致（**兩次相符**：Table 49 與 §4.4.3）。
   - 7B：learner 16 顆、actor 56 顆（TP1）；正文「7 nodes for inference and 2 for the learner」，一致。
   - 不共用 GPU（集中式 learner＋獨立的 actor 池），完全非同步、off-policy；最大非同步步數 32B 為 8、7B Think 為 1。
3. **規模（Table 49）**：

| 列 | 7B Think | 32B Think | 7B Instruct | 7B RL-Zero |
|---|---|---|---|---|
| 題庫大小 | 104,869 | 104,869 | 171,950 | 13,314 |
| 訓練步數 | 1,400 | 750（3.1 版延長到 2,300） | 450 | 2,000 |
| 每步題數 | 64 | 128 | 64 | 32 |
| 每題樣本數 | 8 | 8 | 8 | 8 |
| 最大提示長度 | 2,048 | 2,048 | 2,048 | 2,048 |
| 最大回應長度 | 32,768 | 32,768 | 8,192 | 16,384 |
| minibatch 數 | 1 | 1 | 4 | 1 |
| learner GPU | 16 | 64 | 8 | 8 |
| actor GPU | 56 | 160 | 56 | 64 |

   - 平均回應長度：正文「推理模型平均超過 1 萬 token」；連續批次一段舉例「32K 生成長度、平均 14,628 token，靜態批次最多浪費 54% 算力」。14,628 屬於哪一次執行沒有寫明。
   - 牆鐘：32B 第一次 RL 約 5 天（含至少 1 天因穩定性問題損失）；3.1 版再跑 21 天 × 224 顆。
   - 多輪／工具：無（單輪 RLVR）。
   - Derived：
     - 32B 樣本數 750×128×8＝76.8 萬；rollout 輸出 token 0.77–1.12 兆（以平均 1 萬–14,628 計）。延長到 2,300 步：235.5 萬樣本、2.36–3.45 兆 token。
     - GPU 小時：5 天×224×24＝26,880；3.1 版 21×224×24＝112,896；合計約 14 萬（與 P0-G 一致）。
     - rollout 占 GPU 小時（以分配計）＝160/224＝**71%**；trainer 29%。
4. **效率**：
   - §4.4.3：「推論用的算力約為訓練的 5 倍（32B）、約 14 倍（7B）」；learner「約 75% 時間在等資料」。
   - 註 41：「代表性的一次執行，每步平均約 1,000 秒，其中約 125 秒是訓練」，生成是瓶頸。
   - Table 23（吞吐，tok/s）：OLMo 2 基準 881 → 連續批次 975 → 執行緒改善 1,358 → 飛行中權重更新 2,949。此量測是兩台 8×A100（一台訓練、一台推論），每步 64 題 × 2 樣本。MFU／MBU 欄位 0.30／12.90 到 1.01／43.21（%），**欄名有歧義，摘要工具提醒要對原文**。
   - 沒有 KL 項（KL loss 已移除），所以沒有參考模型前向；沒有價值模型（GRPO 類）。
   - 重用：每批 1 個 minibatch，即每份軌跡只用 1 次；off-policy 以截斷重要性抽樣（TIS 上限 2.0）處理。
   - 飛行中權重更新：「不暫停推論引擎、不讓 KV 快取失效」。
   - Derived 推算（以每步 12,000 token × 1,024 樣本、每步 576 秒＝5 天÷750 步）：
     - trainer：6×32e9×1,229 萬 token ÷（64 顆×125 秒）≈ **30% BF16 MFU**。
     - rollout：2×32e9×1,229 萬 ÷（160 顆×576 秒）≈ **0.9% BF16 MFU**；每個 TP8 引擎約 1,070 tok/s。
     - 「5 倍」的一種讀法：顆數比 2.5 ÷ learner 實際忙碌比例 0.5 ＝ 5；7B 是 3.5 ÷ 0.25 ＝ 14。這個讀法能同時對上兩個數字，但**原文沒有說明算法**，是我的推論。
5. **環境**：數學、程式、指令遵循的驗證器；沒有沙盒數字。
6. **作者原話**：「approximately 5x as much for inference」（沿用 P0-G 讀到的短引）。

### A2. DeepSeek-R1-Zero 與 R1（DeepSeek，Nature 2025；arXiv 2501.12948 最新版；補充資料 PDF）

讀法：成本表與牆鐘在補充資料 PDF 與 arXiv 版各讀一次，**兩次相符**；超參數只在 arXiv 版讀到。補充資料讀出的超參數被摘要工具標成「R1-Zero-Qwen-32B」，與 arXiv 版（基底為 DeepSeek-V3-Base）衝突，學習率也不同（2e-6 對 3e-6）。我採用 arXiv 版，理由見 (d)。

1. **模型**：DeepSeek-V3-Base，671B MoE、啟用 37B、61 層（架構數字沿用活頁簿既有登錄，本輪沒有重讀）。
2. **硬體**：H800。R1-Zero「64*8 H800 GPUs」、約 198 小時；R1 同一批硬體、約 80 小時。
   - 共用同一批 GPU、分時：四個模組（rollout、inference〔獎勵模型與參考模型〕、規則獎勵、training）輪流使用，每個模組用完後「offloaded from VRAM to either system memory or disk storage」。
   - rollout 用 vLLM、跨節點專家並行，並以 MTP 做自我推測解碼。
3. **規模**：
   - R1-Zero：10,400 步（約 1.6 個 epoch）；每步 32 題 × 16 樣本＝512；最大長度在第 8.2k 步前為 32,768，之後為 65,536。
   - R1 第一階段：與 R1-Zero 相同的設定（32×16、32,768）；步數沒有讀到。第二階段：1,700 步，溫度 0.7。
   - GPU 小時（補充資料 Table 4／arXiv Table 7，以每小時 2 美元計）：R1-Zero 101K；SFT 資料產生 5K；R1 41K；合計 147K（29.4 萬美元）。
   - Derived：512×198＝101,376 GPU 小時，與 101K 吻合；512×80＝40,960，與 41K 吻合（同一來源內部一致，**不算獨立驗證**）。
   - 平均回應長度：**原文沒有給數字**，只有訓練曲線圖。LessWrong（joshbuild10，2026-11-07）從圖讀出約 6,100–7,000 token（沿用 P0-G，Analogy）。
   - Derived：樣本 532 萬；rollout 輸出 0.032–0.037 兆 token。
   - rollout 與 trainer 的 GPU 小時拆分：**未揭露**。
4. **效率**：
   - 重用：「每次 rollout 產生 8,192 個輸出，隨機切成 16 個 minibatch，訓練 1 個內層 epoch」。也就是每份軌跡用 1 次，但一次 rollout 供 16 次梯度更新（16 步），策略最多落後 15 次更新。
   - 參考模型：KL 係數 0.001，每 400 步把參考模型換成最新策略，所以**有參考模型前向**。
   - 規則獎勵（程式執行、答案比對）非同步執行，與 rollout 重疊。
   - Derived：每步約 68.5 秒（198 小時÷10,400 步）。
   - Derived FLOP 粗算（以平均 6,500 token、每 token rollout 2N＋參考 2N＋訓練 6N、N＝37B，不計注意力）：約 1.3e22。這相當於 101K GPU 小時的 BF16 峰值 3.6%、FP8 峰值 1.8%。其中 rollout 前向只占約 20%。
5. **環境**：規則式獎勵模組（程式執行器、答案比對、格式檢查），不需 GPU；沒有沙盒數字。
6. **作者原話**：沒有 rollout 對 trainer 的比例說法。

### A3. DeepSeek-V3.2（arXiv 2512.02556）——沿用 P0-G

- 後訓練預算「exceeding 10% of the pre-training cost」。若以 V3 預訓練 2.664M GPU 小時為分母，大於 26.6 萬 GPU 小時（Derived；V3.2 的「預訓練成本」是否就是 V3 的數字，原文未說，**Assumed**）。
- 1,827 個合成環境、約 8.5 萬題（各類題數見 P0-G）。
- rollout／trainer 拆分、樣本數、長度：本輪**未查**（P0-G 也沒有）。

### A4. DeepSeek-V4（HF Papers 鏡像 2606.19348，本輪讀到第 5.2 節全文）

1. **模型**：V4-Pro 1.6T、啟用 49B、61 層；V4-Flash 284B、啟用 13B、43 層（§4.2.1，摘要一次）。
2. **硬體**：GPU 數與拆分**未揭露**（第 5.2 節全文已在讀取範圍內，確認沒有）。
3. **規模**：步數、批次、樣本數、GPU 小時**未揭露**。512K 上下文與 500 步屬評測設定（§5.3.1），不是 RL 設定。
4. **效率**：
   - §5.2.1：rollout 直接用原生 FP4 量化權重。索引器分數由 FP32 改 BF16，top-k 選擇器加速 2 倍、KV 項召回 99.7%。
   - §5.2.2：蒸餾（OPD）只把教師最後一層隱藏狀態存進集中緩衝。
   - §5.2.3：**rollout 可被搶占**，恢復時用「persisted WALs and saved KV cache」繼續解碼，並說從頭重生成未完成請求「mathematically incorrect」。這是「rollout 可放在可搶占產能上」的機制證據，但沒有比例。
5. **環境**：§5.2.5「a single DSec cluster manages hundreds of thousands of concurrent sandbox instances」；每沙盒資源、啟動時間、失敗率**未揭露**。
6. **作者原話**：無。

### A5. Kimi K2（arXiv 2507.20534v2，本輪讀到第 3.3 節）與 K3（第三方）

- **K2**：1T 總參數、啟用 32B（沿用既有登錄）。§3.3「colocated architecture」：訓練與推論「live on the same workers」，一方工作時另一方「releases or offloads its GPU resources」，即**共用、分時**。完整權重更新「less than 30 seconds」。長尾任務以 partial rollout 暫停，下一輪續跑。GPU 數、批次、長度**未揭露**。沙盒並發「over 10,000」（沿用 P0-G）。摘要一次。
- **K3**：Moonshot 自己的技術報告**本輪沒有讀**（只搜到 Medium、TDS 等二手解讀）。第三方：
  - Applied Compute（Raymond Feng、Lucca Bertoncini，2026-08-28，摘要一次，只能轉述）：總參數不到 3T、每 token 啟用約 104B；MXFP4 推論引擎 2 個 B300 節點（bf16 要 4 個）；完整 checkpoint 約 28 TB。它是用 K3 做 RL 的客戶，**不是 Moonshot 的設定**。
  - Fireworks（2026-10-12，摘要一次）：K3「2.8T-parameter」。rollout 基準測試在 16 顆 GB300 上，128 條並行軌跡、每條 50 回合，平均 2,834 輸出 tok/s（Derived：每顆約 177 tok/s）；前綴快取命中約 99%。原話「often accounts for most RL iteration time」。Interested-party（推論服務商）。
  - 兩家對 K3 參數量的說法（不到 3T／2.8T）大致相符，但都不是 Moonshot 一手。

### A6. MiniMax-M1（arXiv 2506.13585）與 Forge

1. **模型**：456B、啟用 45.9B、32 個專家；每 7 個 lightning attention 區塊接 1 個 softmax 區塊。層數沒有讀到。
2. **硬體**：「512 H800 GPUs」跑 3 週，租金 534,700 美元。共用與否**未揭露**。
3. **規模**：生成長度先 40K，再分段延長到 48K、56K、64K、72K、80K。批次、樣本數、步數**未揭露**（CISPO 只說「用 DAPO 50% 的步數」）。Derived：約 25.8 萬 GPU 小時、每 GPU 小時約 2.07 美元。
4. **效率**：100K 生成長度時 FLOP 是 R1 的 25%，64K 時不到 50%（lightning attention 的效果）。訓練與推論核心的 token 機率不一致，LM head 改 FP32 後相關係數由約 0.9x 升到 0.99x。原話：rollout「is often the primary bottleneck」。
5. **Forge（M2.5）**：沿用 P0-G（十萬以上環境、200K 上下文、前綴樹合併加速 40 倍），本輪沒有重讀。
6. **作者原話**：「primary bottleneck in RL training」（指 rollout）。

### A7. GLM-5（Z.ai，arXiv 2602.15763v2，讀到第 4.2 節）

1. **模型**：744B、啟用 40B、80 層、256 個專家（§2.1）。
2. **硬體**：§4.1.1「decouple the training engine and the inference engine onto different GPU devices」，每 K 次梯度更新推一次權重（K 未給）。rollout 部署舉例「EP64 and DP64 over 8 nodes」（§3.6.2）。GPU 總數與拆分**未揭露**。
3. **規模**：推理 RL 全程 on-policy，「group size of 32 and a batch size of 32」（§3.2）；蒸餾 RL 群組 1、批次 1,024（§3.5）。步數、長度、GPU 小時**未揭露**。評測的最大生成 131,072 與 202,752 不是 RL 設定。
4. **效率**：rollout 用 FP8，MTP 在 RL 的小批次解碼「especially effective」。同步 RL 在長程代理 rollout「severe GPU idle time」（無數字）。
5. **環境**：SWE「over 10k verifiable environments」；終端任務「thousands」；編排器「over 1k concurrent rollouts」；Docker 建置正確率「exceeding 90%」；環境崩潰的樣本剔除，群組內有效樣本超過一半就用重複樣本補齊，否則整組丟棄。失敗比例**未揭露**。
6. **作者原話**：無比例。

### A8. INTELLECT-3（Prime Intellect，arXiv 2512.16144）

1. **模型**：106B MoE、啟用 12B（GLM-4.5-Air 基底）。
2. **硬體**：512 顆 H200（64 節點）。RL 用 60 節點：「16 nodes for training and 44 nodes for inference」，即 **1：2.75**，不共用。
3. **規模**：每步 256 題 × 16 樣本＝4,096；最大上下文 65,536；每步約 1,500 秒（含飛行中權重更新；沒有的話超過 2 倍）。總步數、平均長度、RL 的 GPU 小時**未揭露**。SFT 與 RL（含消融）合計「over the course of two months」在 512 顆上，上限約 73.7 萬 GPU 小時（Derived，是上限不是 RL 量）。
4. **效率**：max_off_policy_steps＝8。trainer 閒置**未揭露**。部落格只有示意圖的「trainer step time equals the inference step time」，不是量測。
5. **環境**：程式環境「over 4000 concurrent sandboxes」；每節點 256 個沙盒的打包係數；冷啟動 10 秒內；2 萬多個映像檔。每沙盒 CPU 不固定（Burstable QoS）。
6. **作者原話**：無比例。

### A9. Meta LlamaRL（arXiv 2505.24034v2）——反面例：1：1

- 模型：8B、70B、405B（稠密）。硬體：H100；8B 與 70B 用 256 顆，405B 用 1,024 顆。
- 拆分：基準是全部共用；LlamaRL 分成 128／128（8B、70B，另一組 70B 為 120／136）與 **512／512（405B）**。
- 每步 512 題 × 4 樣本＝2,048。回應長度與總步數**未揭露**。
- 每步秒數（Table 3）：405B 基準 635.8 秒（共用、mp64）→ 59.5 秒（512／512，生成端 fp8 mp8，trainer bf16 mp16），**10.7 倍**。70B 82.32 → 20.67 秒；8B 22.45 → 8.90 秒。
- 權重更新約 2 秒。
- 讀法：摘要一次。注意每題只有 4 樣本、長度未揭露，所以這是短回應、稠密大模型的情境，和推理型長回應不同。

### A10. Alibaba RollArt（arXiv 2512.22560）——生產規模的拆分比

- 實驗：Qwen3-8B、32K、32 顆 H800、批次 128 的 SWE-bench：成功的步驟平均 366 秒，「LLM generation dominating (54%), followed by training (23%) and environment initialization (15%)」。環境出錯的步驟平均 513 秒，其中 env.reset 占 rollout 時間 78%。環境失敗約每 10 次迭代 1 次。
- 硬體實驗：96 顆 H800＋32 顆 H20；非同步設定中 32 顆 H800 訓練，其餘 rollout。混用硬體比只用 H20 快 1.30–1.68 倍。
- **生產**：超過 3,000 顆 GPU、「1:5 training-to-generation GPU ratio」、數千億參數 MoE、一週只故障一次；每任務 1–48 回合。trainer 的 get_batch 阻塞「up to 62% of the iteration time」。
- 無伺服器獎勵：GPU 利用率 6% → 88%，rollout 時間 158 → 77 秒。
- 性質：Interested-party（Alibaba）。讀法：摘要一次。

### A11. SemiAnalysis〈RL Systems Mind the Gap〉（Kimbo Chen、Cheang Kang Wen、Dylan Patel，2026-06-16，付費牆，只讀免費段）

SemiAnalysis 自己跑的 RL 實驗（不是模型商的正式訓練）：

| 設定 | 生成：訓練 GPU | trainer 閒置 | 其他 |
|---|---|---|---|
| Qwen3-235B Thinking | 192：64（3：1） | 等待 30% 的牆鐘時間，MFU 10.5% | 生成端算力是 trainer 的 3 倍；trainer 每秒消耗 2.75 樣本，生成端只供 1.95 |
| GLM-5 | 128：128（1：1） | 74% 在等 | trainer 消耗速度是生成供給的 5 倍；55% 題目 100% 解出 |
| Qwen3-235B Instruct（沙盒） | 24：32 → 24：48（0.75：1 → 0.5：1） | 30–60% | 3–8% 樣本撞到 128K 上限；尾端延遲 7,500 秒 |
| Qwen3-235B Thinking-FP8（partial rollout） | 64：32（2：1） | 60% | 超量抽樣丟掉 60% 的 rollout |

讀法：摘要一次。性質：Analogy（第三方實驗）。TCO 一節在付費牆內，沒有讀。

### A12. 系統論文（各摘要一次）

| 系統 | 原始量 |
|---|---|
| RLBoost（NSDI 2026，UC Berkeley 等） | Qwen3 在共用式 veRL 下「Rollout accounts for up to 73% of the overall time」；引 He et al.「up to 90%」。訓練叢集 8×H100 隨需 83.79 美元／小時（每 GPU 10.47）；rollout 用 2×H100 spot 5.32 美元／小時（每 GPU 2.66，約隨需的 25%）。吞吐 1.51–1.97 倍、每元訓練 token 多 28–49%。模型 8B–32B。 |
| AReaL（arXiv 2505.24298） | 只讀到摘要：同 GPU 數下比同步快「up to 2.77×」。拆分、長度**未讀到**。 |
| StreamRL（arXiv 2504.15930） | 訓練叢集 128 顆 H800；跨資料中心生成叢集 32 顆 H20；每台成本 H20：H800＝1：2.85。吞吐最多 2.66 倍；成本效益摘要寫「up to 1.33×」，第 7.3 節寫 1.23–1.31 倍（自相矛盾）。最長輸出 20K。時間占比只在圖中，**讀不到**。 |
| ROLL Flash（arXiv 2510.11345） | rollout「accounts for over 70% of total training time」；最長回應超過中位數 20 倍；非同步 RLVR 2.24 倍、代理 2.72 倍；128 顆 GPU 上 2.12 倍。拆分比**未讀到**。 |
| 2026-09 rollout 效率綜述（arXiv 2609.25463） | 引 RollPacker 約 70%、TLT 85%、AReaL 與 APRIL 超過 90%。**作者自己用生產 trace 量測：基本 49%、長思考鏈 58%**（同步、前 60 步平均）。 |
| PlexRL（arXiv 2605.20863） | 只讀到摘要：使用者 GPU 小時成本最多減 37.58%。P0-H 已讀到權重同步 7.6–9.8 秒、優化器狀態載入 19 秒。 |
| llm-d 協作式分時（Google，Poonam Lamba 等，2026-06-28） | 單台 8×H100、Qwen2.5-7B、veRL GRPO、批次 512、提示與回應各最長 1,024：RL 叢集「sit completely idle for 40% to 60% of their lifecycle」；兩個 RL 工作交錯後，工作週期 40% → 70%；快照與還原約 5% 開銷。閒置來自 CPU 獎勵計算、緩衝處理、權重同步。Interested-party（Google）。 |
| Amazon Sandman（arXiv 2610.39711） | 本輪只讀到摘要：兩週 122 次程式代理訓練建立 310 萬個沙盒；峰值並發 11,858；1 萬個請求的突發，半數 116 秒內可用，全部 308 秒。每沙盒 2 vCPU／8 GiB、沙盒成本為 GPU 成本的 1.7–4.0%、存活時間 74–91% 在等模型、最多 432 顆 B200：**沿用 P0-G**，本輪摘要頁沒有這些數字。 |
| Magistral（Mistral，arXiv 2506.10910） | 分成 trainer、generator、verifier 三種角色；權重「mid-generation」更換，不丟棄進行中的序列；廣播「below 5 seconds」。Small（24B）批次 2,048 序列；Medium 批次 8K → 4K → 2K；最長完成時間可達最短的 5 倍。GPU 數**未讀到**。 |
| verl（HybridFlow）、OpenRLHF、SkyRL | 本輪**未查**（時間停損）。 |

### A13. 其他（沿用 P0-G，本輪未重讀）

- xAI Grok 4：在 20 萬顆 GPU 的 Colossus 上做 RL，規模約達預訓練（Interested-party，口徑不明）。
- Qwen3：SemiAnalysis（2025-06-08，付費牆片段）說推理 RL 階段用「less than 4 thousand query-answer pairs」。Qwen 自家 RL 基礎設施數字：**沒找到**。

---

## (b) 總表

「—」＝未揭露。比值都是 rollout：trainer。

| 系統 | 模型（總／啟用） | GPU 數比 | GPU 小時比 | 每樣本 token（輸出） | 重用次數 | trainer 閒置 | 環境閒置 |
|---|---|---|---|---|---|---|---|
| Olmo 3 Think 32B | 32B 稠密 | 2.5（160／64） | 2.5（分配；Derived）；作者「約 5 倍」 | 平均 >1 萬（例：14,628），上限 32,768 | 1 | 約 75%（作者）；Derived 約 78% | — |
| Olmo 3 Think 7B | 7B 稠密 | 3.5（56／16） | 作者「約 14 倍」 | 上限 32,768 | 1 | — | — |
| DeepSeek R1-Zero | 671B／37B | 共用、分時 | — | 約 6,100–7,000（第三方讀圖）；上限 32K→65K | 1（一次 rollout 供 16 次更新） | — | 規則獎勵非同步重疊 |
| DeepSeek R1 | 671B／37B | 共用、分時 | — | 上限 32,768 | 同上 | — | — |
| DeepSeek V4 | 1.6T／49B | — | — | — | — | — | — |
| Kimi K2 | 1T／32B | 共用、分時 | — | — | — | — | — |
| MiniMax-M1 | 456B／45.9B | — | — | 上限 40K→80K | — | — | — |
| GLM-5（Z.ai） | 744B／40B | 分離，比例 — | — | — | 每 K 次更新推權重 | — | — |
| INTELLECT-3 | 106B／12B | 2.75（44／16 節點） | — | 上限 65,536 | 最多落後 8 步 | — | — |
| LlamaRL 405B | 405B 稠密 | 1.0（512／512） | — | — | — | — | — |
| RollArt 生產 | 數千億 MoE | **5.0** | — | — | — | get_batch 最多占 62% | 實驗中環境初始化占 15% |
| SemiAnalysis Qwen3-235B Thinking | 235B／22B | 3.0 | 作者：算力 3 倍 | — | — | 30% | — |
| SemiAnalysis GLM-5 | 744B／40B | 1.0 | — | — | — | 74% | — |
| SemiAnalysis Qwen3-235B 沙盒 | 235B／22B | 0.5–0.75 | — | 3–8% 撞 128K | — | 30–60% | 尾端 7,500 秒 |
| Amazon Sandman | — | — | — | — | — | — | 沙盒存活時間 74–91% 在等模型（沿用 P0-G） |
| llm-d（7B 小實驗） | 7B 稠密 | 共用 | — | 上限 1,024 | — | 整個叢集 40–60% 完全閒置 | — |

Qwen3-235B 的啟用 22B 是既有公開規格，本輪沒有重讀。

---

## (c) 驗證點：能不能由下而上重算 GPU 小時

門檻：模型大小、晶片、樣本數與長度、GPU 小時（或顆數×天數）四項都要有。

| # | 系統 | 已有 | 缺的格 | 能驗證什麼 |
|---|---|---|---|---|
| V1 | **Olmo 3 Think 32B（750 步）** | 32B 稠密；H100；160＋64 顆；約 5 天（26,880 GPU 小時，含約 1 天損失）；750×128×8；上限 32K、平均 >1 萬 | 本次執行的確切平均長度（1 萬或 14,628 只能給區間）；1 天損失的確切時數；每步秒數有兩個互相矛盾的值（見 d1）；層數 | **最佳驗證點**。可以同時驗證 rollout 的解碼吞吐（每引擎約 1,070 tok/s、MFU 約 0.9%）、trainer MFU（約 30%）與 trainer 閒置（約 75–78%） |
| V2 | **Olmo 3.1 Think 32B（到 2,300 步）** | 同上；再加 21 天×224 顆＝112,896 GPU 小時 | 延長段的平均長度（推理長度通常隨訓練變長） | 同上，第二個點；能檢查長度變長後吞吐是否下降 |
| V3 | **DeepSeek R1-Zero** | 671B／37B；H800；512 顆 × 198 小時＝101K；10,400×512；上限 32K→65K；有參考模型；一次 rollout 供 16 次更新 | **平均長度**（只有第三方讀圖 6.1–7K）；rollout 與 trainer 的時間拆分（共用、分時） | 驗證「共用分時」情境的總 GPU 小時；用公式推 rollout 時間後，trainer 時間就是剩餘項，可以和 6N 的 FLOP 對照 |
| V4 | DeepSeek R1（第二階段） | 512 顆 × 80 小時＝41K（含兩階段）；第二階段 1,700 步 | 第一階段步數、兩階段平均長度 | 部分驗證，需要假設第一階段步數 |
| V5 | INTELLECT-3 | 106B／12B；H200；352＋128 顆；4,096 樣本／步；上限 65K；每步約 1,500 秒 | 總步數、平均長度 | 能驗證**每步**的 GPU 秒數（480 顆 × 1,500 秒），不能驗證總量 |
| V6 | LlamaRL 405B | 405B 稠密；H100；512＋512；2,048 樣本／步；每步 59.5 秒 | 回應長度、總步數 | 只能驗證每步；若回應 2,000 token，每顆 GPU 約 67 tok/s（Derived，長度是假設） |
| V7 | MiniMax-M1 | 456B／45.9B；H800；512 顆×3 週≈25.8 萬 GPU 小時；上限 40K→80K | 步數、批次、樣本數、平均長度 | 不能重算；只能做「總 token 上限」的反推 |
| V8 | RollArt Qwen3-8B SWE | 8B；32 顆 H800；批次 128；每步 366 秒，生成 54%／訓練 23%／環境 15% | 平均長度、回合數；rollout 用的 GPU 數 | 能驗證單步的時間分解比例，尤其是環境時間 |
| V9 | Olmo 3 7B Think | 7B；56＋16 顆 H100；1,400×64×8；上限 32K | 牆鐘天數 | 不能驗證總量；作者「14 倍」可以驗證 trainer 閒置的推法 |

**能全部重算的只有 V1（V2 次之）。** V3 只差一格，而且那一格（R1-Zero 平均長度）可以從論文圖 1 的曲線積分得到；目前只有第三方的讀數。

---

## (d) 互相矛盾的說法與可能原因

1. **Olmo 3 32B 的每步時間**：註 41「每步約 1,000 秒、訓練約 125 秒」，對比「5 天、750 步」推得每步 576 秒。可能原因：註 41 是「代表性的一次執行」，不一定是 32B 主線（可能是 7B 或另一組設定）；或 5 天不含前段。兩個推法下 trainer 閒置分別是 87.5% 與約 78%，都和「75% 在等」量級一致。
2. **Olmo「5 倍算力」對顆數比 2.5 倍**：口徑不同。5 倍不是顆數比，可能是「顆數 × 忙碌時間」（見 A1 的推論）。以 FLOP 計，rollout 反而只有 trainer 的約三分之一（2N 對 6N）。所以「推論用多少算力」至少有三種口徑：**GPU 顆數、GPU 忙碌時間、FLOP**，互差可達 10 倍以上。
3. **rollout 時間占比 49% 到 90%**：
   - 共用 GPU 的同步系統裡，量的是牆鐘時間占比；分離式系統裡沒有這個概念，只有顆數比與閒置比。
   - 長度分布決定一切：最長回應超過中位數 20 倍（ROLL Flash）時，同步系統被長尾拖住，占比可到 90%；2026-09 綜述用生產 trace 量到的 49–58%，以及 RollArt 的 54%，比較接近常態。
   - 70–90% 多出自要推銷 rollout 加速的系統論文，有選樣偏差（Interested-party 方向）。
4. **GPU 數比 1：1 到 5：1**：
   - 回應短、樣本少（LlamaRL 每題 4 個）→ 1：1 就夠。長推理與代理任務 → 2.5–5：1。
   - 但 1：1 的 SemiAnalysis GLM-5 例中 trainer 仍有 74% 在等，所以它其實是 rollout 不足，不是 trainer 為瓶頸。**真正「trainer 是瓶頸」的例子：沒找到**。最接近的是 SemiAnalysis Qwen3-235B Thinking（3：1 時 trainer 只等 30%，消耗速度 2.75 對供給 1.95 樣本／秒），以及 LlamaRL 的 1：1 設定。
5. **R1-Zero 超參數的歸屬**：Springer 補充資料 PDF 的摘要說 2e-6 等超參數屬於「R1-Zero-Qwen-32B」；arXiv 最新版說 R1-Zero（基底 V3-Base）是 3e-6、10,400 步。採用 arXiv 版，理由：arXiv 版同段同時列出 R1 兩階段，結構完整；補充資料第 2.4.1 節可能是小模型的對照實驗。**沒有逐字核對兩份原文，這一點仍是一條路徑對一條路徑**。若補充資料才是對的，R1-Zero 的步數與批次要重查。
6. **StreamRL 成本效益**：摘要 1.33 倍，正文 1.23–1.31 倍，同一篇論文自相矛盾，可能是不同設定的最大值。
7. **Kimi K3 參數量**：Applied Compute「不到 3T」、Fireworks「2.8T」，方向一致；都不是 Moonshot 一手。
8. **成本口徑**：RLBoost 的 spot 每 GPU 小時約為隨需的 25%；DeepSeek、MiniMax 用每 GPU 小時約 2 美元的租金計。兩種口徑相差約 5 倍，用成本比回推 GPU 小時時要先統一。

---

## (e) 沒做到或無法核對的事

1. **Kimi K3 技術報告原文沒有讀**，只讀了兩篇第三方文章。
2. Kimi k1.5 的混合部署段（§2.6.3）沒有讀到（頁面截斷）。
3. Sandman 本輪只讀到摘要頁，P0-G 的細項（432 顆 B200、74–91%、1.7–4.0%）沒有重讀。
4. AReaL、PlexRL 只讀到摘要；verl（HybridFlow）、OpenRLHF、SkyRL **沒有查**。
5. DeepSeek-V3.2 的 RL 基礎設施段沒有重讀；V4 已確認第 5.2 節沒有 GPU 數與 GPU 小時。
6. Nature 主文抓取失敗；R1 的超參數只來自 arXiv 版（摘要一次），補充資料與它有衝突（d5）。
7. R1-Zero 的平均回應長度只有第三方讀圖，論文圖 1 的曲線沒有自己讀。
8. Olmo 3 的層數、Table 23 MFU／MBU 欄名、註 41 屬於哪一次執行，都沒有逐字核對。
9. SemiAnalysis 兩篇都在付費牆內，只讀了免費段，沒有登入或繞過。
10. **沒找到**：任何模型商（OpenAI、Anthropic、Google、xAI）揭露「RL 中推論占算力 X%」或「rollout 用了多少離峰產能」。搜過：Epoch、SemiAnalysis 免費段、各系統論文的引言。只找到：SemiAnalysis 說「至少一家實驗室」在利用率低的推論叢集上跑合成資料（未具名）；DeepSeek V4 的 rollout 可搶占續跑機制；RLBoost 引用「生產叢集通常有為線上工作保留的閒置 GPU」。這是「沒找到」，不是「確認不存在」。
11. 全部讀取都是 WebFetch 摘要（快取副本），只有 R1 成本表與 Olmo 的 GPU 拆分是兩次相符；其餘都只讀一次。

## 給 chat 端的判斷事項（只列出，不決定）

- 活頁簿 rollout ÷ trainer GPU 小時是 1.23 倍。證據：分配口徑 2.5–5 倍（生產規模 5 倍，單一來源），trainer 閒置 30–78%。要不要改公式，把 trainer 拆成「實際需要」與「閒置」兩項，屬判斷類。
- rollout 的 GPU 小時要不要改用 roofline（記憶體頻寬與 KV 快取）由下而上算，不再用 FLOP ÷ MFU。驗證點用 V1、V3。
- 要不要另外派代理補讀 Kimi K3 原報告、R1 論文圖 1 的長度曲線、verl／SkyRL。
- 重判觸發：任何前緣模型商揭露 RL 的 rollout／trainer 顆數或 GPU 小時拆分，或揭露 rollout 用離峰產能的比例。
