# A：三個單步驗證點的原文設定（V5、V6、V8）

數字代入 `data/inputs/rl_validate_step.csv`；每格的標記與區間以該檔為準。

## V5 INTELLECT-3（Prime Intellect，arXiv 2512.16144v1；WebFetch 快取副本 2026-11-15，摘要一次）

- §3.3：「We use 60 nodes in total for our RL training, each with 8 H200s」「16 nodes for training and 44 nodes for inference」→ trainer 128 顆、rollout 352 顆（**Verified**，開放報告）。
- §3.3：「batch size of 256 prompts with 16 rollouts per prompt」「maximum context length of 65536」「max_off_policy_steps is set to 8」。
- §3.3：「step time of ∼1500s per step when training at 65,536 sequence length with in-flight weight updating」；沒有飛行中權重更新時每步「more than 2×」。**Interested-party（Prime Intellect）**：宣傳自家框架（prime-rl）的效率。
- §2.1.8：訓練端「enabling EP led to worse training throughput」，所以訓練沒開 EP；推論端 EP 未寫。
- 讀不到：平均回應長度、rollout 精度、推論 TP／EP、總步數、trainer 閒置。部落格（primeintellect.ai/blog/intellect-3）也沒有這些數字。
- 架構：GLM-4.5-Air（Hugging Face `zai-org/GLM-4.5-Air` config.json，逐字，快取 2026-10-24）：46 層、hidden 4096、heads 96、KV heads 8、head_dim 128、稠密 FFN 10,944（只有第 1 層，first_k_dense_replace 1）、專家中間維度 1,408、routed experts 128、每 token 8 個、共享專家 1、詞表 151,552、MTP 1 層、bfloat16。
  - 本 repo 由 config 推算總參數 106.85B（公布 106B，比值 1.008）；啟用 12.8B（含輸出 LM head；公布 12B 不含詞嵌入）。

## V6 LlamaRL 405B（Meta，arXiv 2505.24034v2；WebFetch 快取副本 2026-11-17，摘要一次）

- §8：「We use 256 GPUs for both the 8B model and 70B model, and 1024 GPUs for the 405B model」「512 unique prompts per training batch, yielding a consistent global batch size of 2048」；資料集 MATH；學習率 2e-7。
- Table 3（摘要）：405B 基準 635.8 秒；LlamaRL 240.8、100.5、59.5 秒；最快一組「FP8 generator」。512／512、生成端 mp8、trainer bf16 mp16 沿用 P5-R A9 的讀法。
- Table 4：405B 權重同步 2.31 秒。
- **Interested-party（Meta）**：論文主旨是宣傳 10.7 倍加速。
- 讀不到：回應長度、最大生成長度。
- 架構：`neuralmagic/Meta-Llama-3.1-405B-Instruct-FP8` config（Meta 原權重的 FP8 轉檔；摘要列出欄位）：126 層、hidden 16,384、heads 128、KV heads 8、FFN 53,248、詞表 128,256、bfloat16；head_dim 未列，以 16,384 ÷ 128＝128 推得（Derived）。由 config 推算 405.85B（比值 1.002）。

## V8 RollArt Qwen3-8B SWE（Alibaba，arXiv 2512.22560；WebFetch 快取副本 2026-09-23，摘要一次）

- §3.1：「We train Qwen3-8B/32K on 32 H800 GPUs using the SWE-bench environment (batch size 128)」「average iteration time is 366 seconds, with LLM generation accounting for only 54%」「training (23%), environment initialization (15%), and other overheads」；含失敗的平均 513 秒；失敗約每 10 次迭代 1 次。
- §3.1（獎勵模型一段）：「four H800 GPUs to a dedicated 7B reward LLM and 28 H800 GPUs to rollouts」；獎勵 GPU 平均利用率 7.4%。是否就是 366 秒那次執行，原文沒有寫。
- Table 1：SWE-bench 30–50 回合。Table 2：H800「989.5 TFLOPS」、「3.35TB/s」。
- **Interested-party（Alibaba）**。
- 讀不到：rollout 與訓練各用幾顆、同步或非同步、每回合長度、精度。
- 架構：Hugging Face `Qwen/Qwen3-8B` config.json（逐字，快取 2026-12-08）：36 層、hidden 4,096、heads 32、KV heads 8、head_dim 128、FFN 12,288、詞表 151,936、不共用詞嵌入、bfloat16。推算 8.19B（比值 0.999）。
