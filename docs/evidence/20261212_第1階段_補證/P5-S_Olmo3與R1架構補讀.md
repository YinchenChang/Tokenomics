# P5-S Olmo 3 與 DeepSeek-R1 架構補讀（唯讀查證，2026-12-12）

適用「高不確定性預估工作原則」：只記讀到的；沒查到的列在最後。

## 取得方式與限制
- 沙盒 proxy 對 huggingface.co、arxiv.org、ar5iv、allenai.org 直連一律 403（curl 失敗，未繞過）。
- 改用 WebFetch：回傳的是「儲存副本 + 小模型依提問摘要」，不是原文逐字。故多數數字的讀法為「摘要讀一次」；config.json 為 WebFetch 回傳的 JSON 全文（接近原文直接讀，但仍經工具轉述）。
- raw.githubusercontent.com 可直連（原始碼為 main 分支現況，不一定等於 Olmo 3 發布當時）。
- 兩次獨立讀到相同值者標「兩次相符」。
- 未使用任何使用者 email；未改 repo。

## 1. 架構（Hugging Face config.json）
來源：
- 32B Think：https://huggingface.co/allenai/Olmo-3-32B-Think/raw/main/config.json（WebFetch 存檔 2026-11-07）
- 7B Think：https://huggingface.co/allenai/Olmo-3-7B-Think/raw/main/config.json（WebFetch 存檔 2026-09-25；layer_types 只回報筆數 32）

| 欄位 | 32B | 7B |
|---|---|---|
| num_hidden_layers | 64 | 32 |
| hidden_size | 5120 | 4096 |
| num_attention_heads | 40 | 32 |
| num_key_value_heads | 8（GQA） | 32（MHA） |
| head_dim（未列於 config；5120/40、4096/32 推算） | 128 | 128 |
| intermediate_size | 27648 | 11008 |
| vocab_size | 100278 | 100278 |
| max_position_embeddings | 65536（YaRN factor 8，original 8192） | 同 |
| sliding_window | 4096；3 層滑窗 : 1 層全注意力（最後一層為全注意力；32B 的 layer_types 共 64 項，16 層 full） | 同（32 層） |
| rope_theta | 500000 | 500000 |
| dtype | bfloat16 | bfloat16 |
| 稠密／MoE | 稠密（model_type olmo3，無 MoE 欄位；論文與部落格皆稱 dense） | 同 |
| tie_word_embeddings | false | false |

論文 Table 33（arXiv 2512.13961，摘要讀一次）：層數 32/64、hidden 4096/5120、Q 頭 32/40、KV 頭 32/8、SwiGLU、QK-Norm、RMSNorm、RoPE θ=5e5。與 config 相符（兩次相符：HF config + 論文表）。
FFN 32B=27648 另由 OLMo-core 原始碼佐證（兩次相符）：https://raw.githubusercontent.com/allenai/OLMo-core/main/src/olmo_core/nn/transformer/config.py 的 olmo2_32B（d_model 5120、n_layers 64、n_heads 40、n_kv_heads 8、hidden_size_multiplier=27648/(8*d_model/3)）；olmo3_32B 由 olmo2_32B 加滑窗 pattern [4096,4096,4096,-1] 而來。
- 總參數量：兩份 config 與論文可見文字都沒寫數字（只寫 7B、32B）；可由 config 自行推算（未驗證，不屬查到的值）。
- 論文：「decoder-only」、「closely follow OLMo 2」、預訓練 8192 context、長上下文延伸到 65K；tokenizer 源自 cl100k。

## 2. 強化學習設定（Olmo 3 論文 arXiv 2512.13961，https://arxiv.org/html/2512.13961 ；WebFetch 存檔 2026-09-26，摘要讀）

### Table 49（摘要讀一次；欄位：7B Think｜32B Think｜7B Instruct｜7B RL-Zero）
| 設定 | 7B Think | 32B Think | 7B Instruct | 7B RL-Zero |
|---|---|---|---|---|
| 資料集題數 | 104,869 | 104,869 | 171,950 | 13,314 |
| 學習率 | 1e-6 | 2e-6 | 1e-6 | 1e-6 |
| Minibatches | 1 | 1 | 4 | 1 |
| 訓練步數 | 1,400 | 750 | 450 | 2,000 |
| 最大 prompt 長度 | 2,048 | 2,048 | 2,048 | 2,048 |
| 回應長度上限 | 32,768 | 32,768 | 8,192 | 16,384 |
| 每批不重複題數 | 64 | 128 | 64 | 32 |
| Group size（每題樣本數） | 8 | 8 | 8 | 8 |
| TIS cap | – | 2.0 | – | 2.0 |
| 溫度 | 1.0 | 1.0 | 1.0 | 1.0 |
| Clip-lower／higher | 0.2／0.272 | 同 | 同 | 同 |
| Learner GPU 數 | 16 | 64 | 8 | 8 |
| Actor GPU 數 | 56 | 160 | 56 | 64 |
| 每 actor GPU 數（TP） | 1 | 8 | 1 | 1 |
| Max asynchrony | 1 | 8 | 8 | 8 |
表無 KL 係數、精度、節點數欄；說明 GPU 時數以 H100 計。
推算（我方算術，非原文）：32B Think 每步 128 題×8=1,024 條回應；learner 64+actor 160=224 GPU（=28 節點，與下文 8+20 節點吻合）。部落格另述 Olmo 3.1 的 32B RL「additional 21 days on 224 GPUs」（https://allenai.org/blog/olmo3，WebFetch 摘要）。

### 4.4.3 OlmoRL 基礎設施（摘要讀一次；短引 ≤15 字）
- 節點：「8 H100 nodes for training and 20 nodes for inference」（32B）。每個 actor 用一整節點（TP 8，與 Table 49 相符，兩次相符）；7B 為 7 節點推論、2 節點 learner，每 actor 單 GPU。
- 推論引擎：vLLM（actor）；learner 為 DeepSpeed 集中式。
- 推論算力倍數原話：32B「approximately 5x as much for inference」（接 as for training）；7B「approximately 14x」。算法：論文把它與「learner 75% 時間在等資料」與節點配置連在一起；兩次摘要都說沒有明示 token 數或平均長度的計算式（40 對 160 GPU = 4 倍，與 5x 不完全相符，原因未寫；此為我方對照，非原文）。
- 等資料原話：「learner spends 75% of the time waiting」（for data）。
- 腳註 41（每步時間）：每個訓練步平均 1000 秒，其中 125 秒在跑訓練（短引：「averaged 1000 seconds」）。→ 125/1000 = 12.5%，與 75% 等待並非同一個口徑（我方註記：75% 應是該文另一段的整體說法，未見兩者調和說明）。
- 總步數：Think 32B 750 步（Table 49，且 4.4 文字相符，兩次相符）；Olmo 3.1 Think 32B 腳註稱最多 2300 步。
- 牆鐘：7B 原約 15 天、重做 6 天；舊 32B 規模 checkpoint「14 天、9 節點」vs 新架構「5 節點、7 天」（腳註 43，摘要讀）。32B Think 750 步本身的牆鐘：沒找到明確句子。
- 回應長度：上限 32K；平均「more than 10K」（reasoner 模型）；腳註出現 14628（摘要稱為 32K 設定下的平均，語意未能確認）。
- 其他：continuous batching、inflight updates（「up to 4x faster」）、active sampling（持續取樣直到湊滿非零梯度的批量）。

### Table 23（881 → 2,949 tok/s）
- 論文列：OLMo 2 基線 881 tok/s；加入 inflight updates 的 Olmo 3 為 2949 tok/s；MFU 0.30%→1.01%、MBU 12.90%→43.21%（僅對單一推論節點計）；總 token 約 9.8→21.2 Mtok（摘要讀，來自兩次不同提問，數字一致）。
- 口徑：這是單一 benchmark——「2 8xA100 nodes，一個訓練、一個推論」，2 小時，每步 64 題×2 樣本=128 條，最大輸出 32,000、最大輸入 2,048。論文未說 tok/s 是每 GPU、每節點或整體；依設定判讀最可能是「整個系統（1 個推論節點）」的整體吞吐，但此為推論，非原文。它不是 32B 正式 RL 的吞吐，也不是 H100。

### 精度
- RL 推論精度：論文可見文字（0–200K 字元範圍）沒找到 FP8／量化；RL 原始碼 open-instruct main：`vllm_utils.py` 啟動 vLLM 時 `dtype="bfloat16"`，`grpo_fast.py` 的 policy 載入 `dtype=torch.bfloat16`（https://raw.githubusercontent.com/allenai/open-instruct/main/open_instruct/vllm_utils.py 、 .../grpo_fast.py；直接讀原始碼，但是 main 現況而非發布版）。grep 該兩檔未見 fp8／quantization 字樣。
- 訓練精度：論文 3.2 預訓練「using bfloat16 precision throughout」（摘要讀）；RL 學習器精度論文沒明寫（只有 policy 以 bf16 載入的程式碼）。
- TIS（truncated importance sampling）用於修正推論與訓練引擎的 log-prob 差異（cap 2.0）。

## 3. DeepSeek-R1（arXiv 2501.12948 v2，2026-01-04 修訂；Nature 645:633–638, 2025）
來源：https://arxiv.org/html/2501.12948v2 （WebFetch 存檔 2026-11-05，摘要讀）
- 每步樣本：每題 16 個輸出（G=16）、每步 32 題 → 每步 512 條；學習率 3e-6、KL 係數 0.001、溫度 1。
- 原話：「each rollout generates 8,192 outputs」，「randomly split into 16 mini-batches」（短引，兩次相符：兩個不同提問皆得到同句）；每批只訓練 1 個 inner epoch（摘要說法）。→ 8,192/16 = 每個 mini-batch 512 條，每個 rollout 16 次梯度更新（我方算術）。注意 8,192 與 512×16 不同：論文意指一次 rollout 8,192 條，等於 512 條（32 題×16）的 16 倍——兩處數字的關係論文未解釋，需看原文確認。
- 總步數：10,400 步（約 1.6 epoch）。最大長度：8.2k 步前 32,768，之後 65,536。
- 參考模型：有。每 400 步換成最新 policy；inference module 載入 reward 與 reference 模型做前向（附錄 B.1）。
- 平均回應長度：沒有逐步數字；只有「hundreds to thousands of tokens」（2.3 節）與在 8.2k 步長度與表現跳升；Figure 1(b) 為曲線圖，圖說無數值。要曲線數值需從圖讀（未做）。
- 引擎：rollout 由多個 vLLM worker 分派（附錄 B.1）。
- 共用 GPU：文字只說模型在各模組完成後「offloaded from VRAM to system memory or disk」，暗示同組 GPU 分時切換，但沒有明寫「推論與訓練共用同一批 GPU」，不得當成已證實。
- 推論精度：沒找到。
- 訓練成本：R1-Zero 用 64×8 H800、約 198 小時，約 101K H800 GPU 小時（附錄 B.4.4，Table 7；摘要讀）。

## 沒查到／待補清單
1. 總參數量（32B、7B）的官方精確數字：config 與論文可見文字都沒有。
2. Table 33 其他欄位（若有）：論文 FFN、head dim 在 HTML 摘要中未出現；FFN 以 config 與 OLMo-core 為準。
3. 32B Think 正式 RL（750 步）的牆鐘時間；每步 1000 秒是否即 32B 數字（腳註 41 對象是哪個模型沒確認）。
4. 5x 倍數的明確算式；75% 等待與 125/1000 秒兩個口徑如何調和。
5. Table 23 的 tok/s 是每 GPU／每節點／整體：論文未明寫。
6. RL 推論精度（論文）、learner 訓練精度：論文可見文字皆無；僅有 open-instruct main 程式碼的 bfloat16。
7. Olmo 3 部落格（allenai.org/blog/olmo3）無架構細節、無步數與精度；Hugging Face 模型卡本身（Olmo-3-32B-Think README）未取得。
8. 論文僅讀到 0–100K、100–200K、200–300K、300–400K、400K 後；Table 49 取自 400K 後，4.4.3 取自 100–200K。未逐段閱讀全文，上述「沒找到」只代表在這些摘要中沒出現。
9. 論文 PDF／原文逐字比對：因網域被擋沒做；所有論文數字均須在採用前由有權限者對照原文（尤其 Table 49 與 Table 23）。
10. R1：平均回應長度曲線數值、推論與訓練是否共用 GPU、推論精度、Nature 版與 arXiv v2 的差異（Nature 版未讀）。
11. 腳註「14628」的語意（是否為 Think 32B 平均回應長度）未能確認。
