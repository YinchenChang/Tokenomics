# P1-X：InferenceX 校準點查證（唯讀；2026-12-12）

適用「高不確定性預估工作原則」（/home/claude/company-models/docs/plan/高不確定性預估工作原則.md）。本輪只做量測，沒有改值，沒有改任何 repo 檔，也沒有 commit。下載的公開庫都放在 /tmp/p1x_src/（不可信資料，只讀；唯一執行過的是我自己寫的 Python 解析指令，用 `-I` 跑）。

先讀了 P0-A、P0-B、P0-C。先做最便宜的查法：直接讀 InferenceX 的開源程式碼。這比看網頁摘要強，因為原始定義就寫在程式裡。

---

## 0. 重點摘要

1. **吞吐的定義已經從原始碼確認（證據強）。**
   - 預設的「tok/s/chip」＝（輸入＋輸出 token）÷ 秒數 ÷ 部署裡**全部**的晶片數。分離式部署時，prefill 和 decode 的晶片都算進分母。
   - 「每用戶 tok/s」（interactivity）＝ 1000 ÷ TPOT（毫秒）。TPOT＝（請求延遲－TTFT）÷（輸出長度－1）。
   - 8K/1K 固定長度測試的預設統計量是 median；AgentX 用 p90，算法是 1／ITL。
   - AgentX 的「總 token」**包含快取命中的輸入**。TPU v7 一顆晶片算一顆，雖然它對框架露出兩個裝置。
   - P0-A 用一致性推得「預設是總 token」，這個推論**正確**。
2. **P0 說的「非官方鏡像、資料可能過期」是誤讀。** 那段警告文字寫在每一頁的 HTML 裡，但只有網域不是 inferencex.semianalysis.com 時才會顯示（原始碼 `unofficial-domain-notice.tsx`）。WebFetch 摘要模型讀不到 CSS，所以把它當成頁面內容。我們讀的都是官方網域。
3. **P0-A 發現的「同站 H100 兩頁差約 4 倍」，原因找到了（Derived，依原始碼）。**
   - `/run/` 頁只取社群引擎（vLLM、SGLang 系列），每一檔速度依「MTP＋FP4 → MTP＋FP8 → FP4 → FP8」的順序挑配置。所以相鄰兩檔可能來自不同精度、不同配置。
   - `/compare/` 頁固定一種精度，兩顆晶片同一條內插曲線。
   - **要校準請用 `/compare/` 頁，不要用 `/run/` 頁。** 本輪 GB300 的 `/run/` 頁在 100 tok/s/user 讀到 1,576，同條件的 `/compare/` 頁是 5,528（FP8，97 tok/s/user），也是約 3.5 倍。
4. **新取得的同模型多點資料：**
   - DeepSeek-R1 8K/1K FP8：GB300、GB200、H200、H100 各 3–6 點。
   - DeepSeek-R1 8K/1K FP4：GB300、GB200 各 3 點。
   - Qwen3.5-397B 8K/1K FP8：GB300、H100、B200、H200 各 3 點。
   - TPU v7：Qwen3.5 8K/1K FP8 兩點（一點直接寫在文中，一點由成本反推）。AgentX（Qwen3.5、Kimi K3）各 5–6 點，由每美元 token 數反推，並用文中直接寫出的峰值核對，誤差在 0.1% 以內。
5. **Trainium3：沒有任何公開的絕對每顆 tok/s。** InferenceX 的網站原始碼沒有 Trn3 的文章，資料 API 被 robots.txt 擋下，SemiAnalysis 的 Trn3 文章數字在付費牆後，AWS 和 Neuron 文件也沒有效能表，MLPerf v6.1 沒有 Trainium 提交。唯一可用的是比值：每美元 2.28 倍 × 成本比（1.05÷2.31）＝**每顆約 1.04 倍 GB300**（Derived）。這和二手報導的「4% 領先」吻合。但對應的互動度與 GB300 絕對值都不知道。
6. **校準夠不夠：**
   - **夠：** GB300、GB200、H200、H100，都有同模型、同精度、≥3 個互動度的點。限制是都是內插值，框架與日期沒有顯示。
   - **勉強夠：** TPU v7 在 8K/1K 只有兩點，其中一點是 Derived。AgentX 點很多，但含快取輸入，不能直接比。
   - **沒有：** Trainium3。

---

## (a) 吞吐定義：結論與證據強度

| 項目 | 結論 | 證據 | 強度 |
|---|---|---|---|
| tok/s/chip 算哪些 token | 輸入＋輸出（總 token） | `inferencex-e2e/infx/bench_serving/benchmark_serving.py` 第 484 行：`total_token_throughput=(total_input + sum(actual_output_lens)) / dur_s`；`results/fixed_sequence.py` 第 188、224 行：`"tput_per_gpu": ... total_token_throughput ... / total_gpus`。網站說明文字：「total tokens (input + output)」（`axis-metric-explanations.ts` 第 29 行） | **原始檔直接讀**；Interested-party（SemiAnalysis 自己的程式），但這就是定義本身，不需要獨立路徑 |
| 每 GPU 還是每系統 | 每顆晶片。分母是部署中所有晶片（分離式部署＝prefill＋decode） | `fixed_sequence.py` 第 169、188 行；網站說明「divided across every chip serving it」 | 原始檔直接讀 |
| 只算輸出的版本 | 另有 `output_tput_per_gpu`。分離式部署時，它的分母**只有 decode 晶片**（`output_tput_denominator = decode_gpus`）；輸入版本的分母只有 prefill 晶片 | `fixed_sequence.py` 第 175、189–193 行；`chip-basis.ts` 註解「`pool` is the stored basis」 | 原始檔直接讀 |
| 互動度 | `intvty = 1000 / tpot_ms`。TPOT＝（延遲－TTFT）÷（輸出長度－1）。固定長度測試的預設 x 軸用 median。AgentX 用 p90，算法是 1/ITL（有完整回應 ITL 時用完整回應 ITL） | `fixed_sequence.py` 第 236–237 行；`benchmark_serving.py` 第 440–442 行；`published_metrics.py` 的 `interactivity()`、`x_axes()` | 原始檔直接讀 |
| AgentX 的總 token 是否含快取 | 含。網站另有 uncached 口徑可以切換，預設是 total | TPU 硬體頁原文：「Throughput counts input tokens, including KV-cache hits」；`benchmark-transform.ts` 的 `applyUncachedTokenBasis`，`tokenBasis` 預設 'total' | 原始檔直接讀（官方文章 mdx） |
| TPU 怎麼算一顆 | 一顆實體晶片算一顆，不是一個裝置 | 原文「A TPU v7 chip is counted as one chip even though it exposes two devices」；ETL 有 `normalizeLegacyTpuRow`，專門修正一次舊 TPU 跑測（run 30864013158）的晶片數 | 原始檔直接讀 |
| 網站預設 y 軸 | 預設指標是「每美元 token 數」（`DEFAULT_METRIC_CONFIG_KEY = 'y_tokensPerDollarH'`），不是 tok/s/chip | `metric-registry.ts` 第 529 行 | 原始檔直接讀 |

**對模型的意義：**
- InferenceX 8K/1K 的總 token 裡，輸出只占 1024／9216＝11.1%。TPU 原始資料檔（見 (b) 表 T-F）的輸出÷總＝407.7／3674.8＝0.111，吻合（Derived）。
- 模型如果用輸出 tok/s 校準 η_d，要乘 0.111，或改讀 `output_tput_per_gpu`。注意分離式部署的輸出分母只有 decode 晶片，不能直接拿 tput×0.111 來代替。
- 來源庫：github.com/SemiAnalysisAI/InferenceX（commit 00334910，2026-12-11）、github.com/SemiAnalysisAI/InferenceX-app（commit e01287d1，2026-12-12；就是網站原始碼）。

---

## (b) 資料點總表

欄位說明：
- 「性質」：所有 InferenceX 數字都屬 **Interested-party（SemiAnalysis 自己量測；硬體多由廠商捐贈或提交）**。TPU 與 Trn3 的結果是 Google、Amazon 自己提交的「official preview」。
- 「值型」：內插＝頁面註明「Interpolated from real benchmark data」；原始＝實測點；Derived＝我由頁面數字換算。
- 「讀法」：摘要一次＝WebFetch 摘要讀一次；兩次相符＝兩個不同頁面讀到同一曲線的值一致；原始檔＝直接讀 repo 檔案。
- 所有 `/compare/` 頁都沒有顯示框架與日期。

### B1. DeepSeek-R1，8K/1K，FP8（每顆總 tok/s）

| 晶片 | 每用戶 tok/s → 每顆 tok/s | 來源頁 | 值型 | 讀法 |
|---|---|---|---|---|
| GB300 NVL72 | 45→8,703；57→8,552；71→7,167；94→5,667；97→5,528；130→3,404 | /compare/deepseek-r1-gb300-vs-h100/8k-1k；/compare/deepseek-r1-gb300-vs-h200/8k-1k | 內插 | 兩頁各摘要一次，曲線單調、相互銜接 |
| GB200 NVL72 | 54→6,310；65→6,057；77→5,707；99→4,759；100→4,728；133→2,941 | /compare/deepseek-r1-gb200-vs-h200/8k-1k（本輪）；54／77／100 三點取自 P0-A B1 | 內插 | 兩頁相符（不同頁、不同時間，數值銜接） |
| H200 | 57→1,338；65→1,059；94→749；99→712；130→515；133→489 | 上列兩個 H200 頁 | 內插 | 兩頁相符 |
| H100 | 45→739；54→554；71→281；77→224；97→154；100→149 | /compare/deepseek-r1-gb300-vs-h100/8k-1k（本輪）與 P0-A B2（b200 頁）**逐字相同**；54／77／100 三點取自 P0-A B1 | 內插 | **兩次相符**（不同頁面，同值） |
| H100（不建議用） | 30→231；50→148；75→99；100→51.4 | /run/deepseek-r1-on-h100（P0-A B3） | 每檔挑不同配置 | 見 (a) 與第 0 節第 3 點 |
| GB300（不建議用） | 50→6,079（fp8）；75→5,129（fp4）；100→1,576（fp4）；150→252（fp4） | /run/deepseek-r1-on-gb300-nvl72；頁面寫資料期間 2026-02-03 至 2026-06-17，126 個配置 | 同上 | 摘要一次 |

R1 的 `/compare/` 頁數值也可以換算成每美元成本（頁面有列）。例：H200 在 99 tok/s/user 為 $0.48／M。

### B2. DeepSeek-R1，8K/1K，FP4

| 晶片 | 每用戶 tok/s → 每顆 tok/s | 來源 | 值型 | 讀法 |
|---|---|---|---|---|
| GB300 NVL72 | 93→12,534；162→5,394；231→1,065 | /compare/deepseek-r1-gb300-vs-gb200/8k-1k | 內插 | 摘要一次 |
| GB200 NVL72 | 93→11,532；162→4,192；231→1,012 | 同上 | 內插 | 摘要一次 |

### B3. Qwen3.5-397B-A17B，8K/1K，FP8（與 TPU 同一模型）

| 晶片 | 每用戶 tok/s → 每顆 tok/s | 來源 | 值型 | 讀法 |
|---|---|---|---|---|
| GB300 NVL72 | 84→11,097；121→6,462；158→3,579 | /compare/qwen-3-5-gb300-vs-h100/8k-1k | 內插 | 摘要一次 |
| H100 | 84→1,807；121→1,378；158→1,075 | 同上 | 內插 | 摘要一次 |
| B200 | 60→9,041；103→6,719；145→5,163 | /compare/qwen-3-5-b200-vs-h200/8k-1k | 內插 | 摘要一次 |
| H200 | 60→1,688；103→1,266；145→966 | 同上 | 內插 | 摘要一次 |

注意：Qwen3.5 在網站上已列為 deprecated（`models.ts`：category 'deprecated'），之後不會再更新。

### B4. TPU v7 Ironwood

| # | 條件 | 每用戶 tok/s → 每顆 tok/s | 來源 | 值型與性質 | 讀法 |
|---|---|---|---|---|---|
| T-A | Qwen3.5 397B，FP8，8K/1K，vLLM（TorchTPU），聚合式部署、無 MTP；文章日期 2026-09-07 | **20→9,364**（同條件 B200 8,903、B300 8,925） | 網站原始碼 content/blog/tpu-inferencex-full-steam.mdx（＝ newsletter.semianalysis.com/p/tpu-inferencex-full-steam 全文）。原句「reaching 9,364 total tokens/s/chip」 | 原始（文章明寫）；IP（SemiAnalysis，Google 提交） | 原始檔直接讀；與 P0-B 摘要相符（兩次相符） |
| T-B | 同上 | **100→約 1,857**（同法：B200 約 2,165，B300 約 2,275） | 同文：「$0.181 per million total tokens」（外部 TCO）。以 $1.21／chip-hr 反推：1.21÷3600÷0.181e-6 | **Derived**。成本基準用 20 tok/s 那一點驗證過：TPU 對 B200 每美元 1.504 倍、對 B300 1.960 倍，文中寫 50.4%、96.0%，完全吻合 | 原始檔直接讀＋換算 |
| T-C | Qwen3.5，FP8，**AgentX**（含快取輸入），vLLM，單一 4 晶片主機，聚合式；文章 2026-10-19 | 100→39,997；150→37,275；200→34,418；300→25,276；400→20,200；峰值 **81→40,363**（文章明寫，32 agents，前綴快取命中 88.8%） | content/hardware/tpu-v7-ironwood-vs-gb300-nvl72-agentx-results.mdx | 峰值是原始值；其他是 Derived（每美元 M token × 1e6 × 1.21 ÷ 3600）。以峰值核對：120.1→40,367，與文中的 40,363 差 0.01%。表內數值本身是「沿 Pareto 前緣內插」 | 原始檔直接讀 |
| T-C' | 同場 GB300 NVL72 FP8（Dynamo SGLang，最多 32 顆分離式） | 100→77,770；150→56,852；200→35,612；300→23,870；400→17,197；峰值 68→101,367（文章明寫） | 同上（×2.31） | 同上。每顆比值 200 時 0.97、100 時 0.51，與文中 FAQ「0.51x and 0.97x」吻合 | 原始檔直接讀 |
| T-D | Kimi K3（MXFP4 權重／MXFP8 activation），AgentX，vLLM，32 晶片，16 顆 prefill＋16 顆 decode 分離式，KV 卸載到主機 | 30→6,551；50→6,437；80→5,452；100→4,662；150→2,739；200→1,563；峰值 6,567（72 agents，無 MTP；其他點有 MTP） | 同上 | 同上。峰值換算 19.5→6,554，與文中 6,567 差 0.2% | 原始檔直接讀 |
| T-D' | 同場 GB300 NVL72（Dynamo vLLM，8–32 顆） | 30→19,410；50→15,240；80→10,947；100→9,131；150→6,192；200→4,376；峰值 20,143（56 agents，8 顆聚合式） | 同上 | 同上 | 原始檔直接讀 |
| T-F | Qwen3.5 FP8 8K/1K，vLLM，run 30864013158（舊跑測，日期欄空白） | 中位互動度 104→882；85→1,444；64→2,180；42→2,901；33→3,675；26→3,706（輸出 tok/s 是總的 0.111） | app/packages/db/src/etl/fixtures/tpu-manual-sweep.json（測試用資料，經 `normalizeLegacyTpuRow` 修正後） | 原始，但**是測試夾具，不是公開發布值**；與 T-B 在約 100 tok/s/user 時差約 2.1 倍（882 對 1,857）。分不出原因是晶片與裝置的口徑（1 顆＝2 個裝置），還是之後的軟體優化 | 原始檔直接讀 |

另有兩篇 TPU 文章只給每美元比值，沒有絕對值：「tpu-strikes-the-king」（2026-11-05，GLM-5.2、Muse Spark、Kimi）與 2026-12-06 的 Kimi K3.1 Pro 新聞。

### B5. Trainium3

| # | 內容 | 來源 | 性質 | 讀法 |
|---|---|---|---|---|
| R-A | 沒有絕對每顆 tok/s | 見 (e) 搜過的地方 | — | — |
| R-B | 每美元比 GB300 NVL72 高 2.28 倍（GLM-5.2／5.3 744B，AgentX，wide EP，FP4，vLLM；2026-11-25 上線） | 網站原始碼 news.ts（id 'trainium3-results'）；二手報導 cryptobriefing、fourweekmba | IP（SemiAnalysis；Amazon 提交） | 原始檔直接讀 |
| R-C | 換成每顆：2.28 × 1.05 ÷ 2.31＝**1.04 倍 GB300**（Derived） | 成本取 gpu-keys.ts（trn3 costh 1.05、gb300 2.31）；cryptobriefing 寫「marginal 4% performance lead」 | Derived；兩條讀法相符，但同源（都出自 SemiAnalysis），只算 1 條獨立路徑 | 原始檔＋摘要一次 |
| R-D | 9 天內再提升到最高 1.85 倍（跑測日 11-25 與 12-04；1.10／1.73／1.85 倍分布在不同互動度） | fourweekmba 轉述 SemiAnalysis 12-05 的 X 貼文 | IP，二手 | 摘要一次 |

GB300 在 GLM-5.3 AgentX FP4、125 tok/s/user 的值是 52,305 tok/s/GPU（P0-C 讀的排行頁）。如果把 R-C 的 1.04 倍硬套在這一點，Trn3 約 54,000。**但 2.28 倍對應哪個互動度不知道**，所以這只能當成立條件，不能當校準點。

---

## (c) 每種晶片「現在夠不夠校準」

| 晶片 | 判定 | 有什麼 | 缺什麼 |
|---|---|---|---|
| GB300 | **夠** | R1 FP8 6 點（45–130）、R1 FP4 3 點、Qwen3.5 FP8 3 點；AgentX 多點 | 框架與日期（compare 頁沒顯示）；分離式部署占多少。另：Calib 現用錨點 3,405 @130（標為 DS V4-Pro FP4），和本輪 R1 FP8 的 3,404 @130 幾乎一樣，**請 chat 端核對 E202／E203 的原頁到底是哪個模型、哪個精度**（可能是巧合，也可能標錯） |
| GB200 | **夠** | R1 FP8 6 點、R1 FP4 3 點 | 同上 |
| H200 | **夠** | R1 FP8 6 點、Qwen3.5 FP8 3 點 | 同上；是否用了 MTP 不知道 |
| H100 | **夠（限 compare 頁）** | R1 FP8 6 點（兩頁相符）、Qwen3.5 FP8 3 點 | 是否用 MTP 或分離式不知道，但 P0-A 指出 MTP 會決定結果。必須另外讀配置。run 頁不可用 |
| TPU v7 | **只有兩點（8K/1K），可做粗校準** | T-A（20 tok/s，原始）、T-B（100 tok/s，Derived）；AgentX 大量點，但含快取輸入，且是 Pareto 內插 | 8K/1K 中段（40–80 tok/s）的點；AgentX 的輸出 tok/s 或 uncached 口徑；T-F 與 T-B 差 2 倍的原因 |
| Trainium3 | **沒有** | 只有每美元比值與換算的每顆 1.04 倍（互動度不明） | 任何絕對 tok/s/chip，以及它對應的 tok/s/user；每顆功耗 |

---

## (d) 讀法標記彙整

- **原始檔直接讀**：吞吐與互動度定義；TPU 兩篇官方文章（T-A 至 T-D、T-D'）；T-F；Trn3 新聞條目；MLPerf v6.1 檔案清單。
- **兩次相符**：H100 R1 FP8 曲線（gb300 頁與 P0-A 的 b200 頁逐字相同）；GB200、H200 曲線（兩個不同頁面數值銜接）；T-A（原始檔與 P0-B 摘要）。
- **摘要讀一次**：B2、B3 全部；GB300 R1 FP8（兩頁，但沒有重疊的同一點）；Trn3 二手報導。

---

## (e) 沒做到或無法核對的事

1. **InferenceX 資料 API 讀不到。**
   - 用 curl 抓 inferencex.semianalysis.com：被本工作階段的網路設定擋下（代理 403）。
   - 用 WebFetch 抓 `/api/v1/pareto`：被網站 robots.txt 禁止（robots_disallowed）。依指示停下，沒有換工具繞過。
   - 頁面本身改用 WebFetch 讀。**請 chat 端判斷：curl 被擋後再用 WebFetch 讀同網域的頁面，算不算「換工具繞過」**。我的理解是：派工指示明列可用 WebFetch，P0-A 也這樣做；被網站本身拒絕的 API 則沒有再試。
   - GitHub Actions 的結果 artifact 要用 GitHub API，本工作階段沒有權限（403）；add_repo 只提供 git 讀取。沒有申請 push 權限。
   - 因此：**沒有任何一個 8K/1K 原始（非內插）點，能看到框架、並行配置、MTP 與否和日期**。
2. compare 頁不顯示框架、日期、是否分離式部署。R1 的資料可能停在 2026-06（GB300 run 頁寫的期間）。
3. TPU 的 T-F 與 T-B 差約 2 倍：分不出來（測試夾具；可能是晶片與裝置口徑，可能是早期跑測）。
4. **Trainium3：**
   - InferenceX 網站原始碼裡沒有 Trn3 的文章或數字。
   - SemiAnalysis 文章 newsletter.semianalysis.com/p/trainium3-inferencex 的數字在付費牆後（P0-C），本輪沒有重讀。
   - 搜過：「Trainium3 InferenceX AgentX GLM-5.3 tokens per second per chip」「AWS blog Trainium3 UltraServer AgentX InferenceX results vLLM throughput」「awsdocs-neuron inference performance benchmarks trn3 vLLM …」。
   - 讀過：AWS trn3 產品頁，只有倍數，例如「over 5× higher output tokens per megawatt」；Neuron GPT-OSS 120B Trn3 教學（v2.32.0 原始 rst），只有設定、沒有結果；fourweekmba、cryptobriefing。
   - **「沒找到」不等於不存在**：InferenceX 儀表板的 JS 圖表裡有資料，只是本工作階段的工具讀不到。
5. **MLPerf 作為第二條路徑：**
   - MLPerf Inference v6.1（2026-09-16）的 Google 提交全部是 NVIDIA 系統。已從 github.com/mlcommons/inference_results_v6.1 的 closed/Google/systems 清單直接確認：B200、B300、GB200、GB300 等。
   - 整個結果庫沒有 TPU 或 Trainium 的系統檔。
   - v6.0 也沒有 TPU（Tae Kim 2026-04-01 文章，摘要一次）。
   - 所以 TPU 與 Trn3 **沒有 MLPerf 路徑**。
6. Google 的 vLLM TPU 公開 benchmark 沒有另外搜。依 CP 值排序，InferenceX 的 TPU 資料已由 Google 自己提交，它和 vLLM TPU 很可能同源（同一 TorchTPU 團隊），算不上獨立路徑。
7. DeepSeek V4-Pro 的 compare 頁 WebFetch 失敗（client_error），所以沒有核對 GB300 現有錨點。

---

## 下一步建議（依 CP 值）

1. **首選：請 Andy 在瀏覽器打開官方儀表板下載 CSV。** 例如 Qwen3.5 8K/1K、tpuv7 與 b200、b300、h100 同框；GLM-5.3 AgentX 加 trn3，並切換 uncached／output 口徑。成本：Andy 約 10 分鐘。這樣能補齊 Trn3 絕對值、TPU 中段點，以及框架與日期。證據強度：原始資料，同樣是 IP。
2. **次佳：在模型端先用 B1（R1 FP8，四種 NVIDIA 晶片各 6 點）做方法甲驗證**，不重擬合。重點看 H100 在 45–100 tok/s/user 是否仍落在 2.4–4.2 倍。成本約 1 小時。
3. **第三：TPU 用 T-A、T-B 兩點做粗校準**，並把 T-F 的 2 倍差異列為區間下緣（Analogy／IP）。

**重判觸發：**
- InferenceX 網站原始碼出現 Trn3 文章；
- Andy 取得儀表板 CSV；
- MLPerf v6.2 出現 TPU 或 Trainium；
- AWS 公布 Trn3 TDP。
