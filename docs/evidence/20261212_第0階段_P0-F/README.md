> 查證日期：2026-12-12
> 性質：唯讀查證，未改模型
> 讀取等級說明：外部網頁多為摘要工具讀一次（等級 3），未逐字複核
P0-F 查證底稿：三家模型商現行模型規格卡與四級對應建議（2026-12-12，唯讀、未寫檔、未用 email）

適用「高不確定性預估工作原則」：下面每個數字都標證據等級與獨立路徑數；「找不到」和「不存在」分開寫；沒查的題目列在最後。

## 0. 先講結論

1. 活頁簿候選表有三處過期。
   - Claude Fable 5.1（10／0.25／50，指數 50）已被 Fable 5.2 取代：牌價 8／0.20／40，AA 指數最高檔 65，2026-11-09 發布。
   - GPT-6.3 Astra 已在 12-11 上市，牌價與 6.2 相同（8／0.40／40）。
   - Sonnet 5.5、Haiku 5.5、Mythos 5.2、Gemini 3.8 Flash 不在候選表。
2. 牌價與指數沒有變、活頁簿仍正確的部分：
   - GPT-6.2 Astra 8／0.40／40，指數 62。
   - GPT-6.2 Sol 2／0.10／10，指數 57。
   - GPT-6.1 Terra 1／0.05／5，指數 51。
   - GPT-6 Luna 0.10／0.01／0.50，指數 28。
   - Opus 5.5 4／0.20／20，指數 59。
   - Gemini 4 的四款也相符，但 Google 官方定價頁這次讀不到（見第 5 節）。
3. 實測輸出速度與活頁簿 Serving 頁（2026-09 讀數）有明顯差距：
   - Astra 現為 AA 36–38 tok/s（Serving 用 40.8）。
   - Sol 現為 AA 52–56（Serving 用 43.3）。
   - Luna 現為 AA 116–150（Serving 用 84.3）。
   - Terra 現為 AA 55–60（Serving 用 67.4）。
4. Google 現行只有三個檔位（Carbon、Neon、Hydrogen）。Argon 在 12-15 轉址到 Carbon。Gemini 3.8 Flash 被 Hydrogen 取代，但我沒有讀到官方關停日。
5. 等級建議（詳見第 3 節）：
   - OpenAI：Astra＝一級，Sol＝二級，Terra＝三級，Luna＝四級。
   - Anthropic：Fable＝一級，Opus 5.5＝二級，Sonnet 5.5＝三級，Haiku 5.5＝四級。
   - Google：Carbon＝一級，Neon＝二級，Hydrogen＝三級，四級空缺。
   - 這個分法有幾個不好放的案例，另有一種按能力分數分的分法。

## 1. 讀法與等級說明

- 我的 WebFetch 回傳的是「存檔副本」，每筆都帶 retrieved_at。下文的「讀取日」就是這個日期，不是我即時重抓的時間。
- 讀法代碼：
  - 全文＝工具回傳頁面原文（Anthropic 官方文件的 .md 與模型頁屬於此）。
  - 摘要1＝WebFetch 摘要一次。
  - 搜尋＝搜尋結果摘錄。
- 性質代碼：
  - V＝官方頁（Verified）。
  - V-m＝第三方量測（Artificial Analysis 簡稱 AA、OpenRouter 簡稱 OR）。
  - IP＝利害關係方自述，或二手媒體轉述。
  - D＝推導。
- 獨立路徑數的說明：
  - 牌價：AA、OR、各比價站都是照抄官方價，不算獨立證據。每個牌價的獨立路徑數＝1（官方頁）。OpenAI 另有發布文與模型頁，但屬同一發布者。
  - 能力指數：全部來自 AA 一家，獨立路徑數＝1。我沒有找到第二家以同一指數口徑量測的來源。
  - 速度：AA 與 OR 兩條路徑是獨立量測。兩者差 1.2–2 倍（和 Serving 頁記載的「兩家系統性相差 1.5–2 倍」一致）。
- AA 指數版本一律是 v5.0.2。AA 的速度與延遲是「近 5 天平均」，頁面沒有給單一量測日。
- 「首答案 token」是 AA 的「Time to first answer token」，包含推理時間，所以最高檔動輒 100–350 秒。它不是一般意義的首字延遲。OR 的 latency 是 P50 整趟往返，也不是首字延遲。

## 2. 模型卡

### 2.1 OpenAI（官方牌價單位：美元／百萬 token，輸入／快取讀／輸出）

共同規格（官方模型頁）：
- 上下文 1,050,000，最大輸入 922,000，最大輸出 128,000。
- 超過 272K 輸入的請求，整筆按輸入與快取 2 倍、輸出 1.5 倍計價。
- 批次與 Flex 為標準價的 50%。Fast 模式為 2 倍。
- 來源：
  - Astra：https://developers.openai.com/docs/models/gpt-6-astra
  - Terra：https://developers.openai.com/api/docs/models/gpt-6.1-terra.md
  - Luna：https://developers.openai.com/api/docs/models/gpt-6-luna.md
  - Sol：https://developers.openai.com/api/docs/models/gpt-6.1-sol.md
- 讀法：摘要1，讀取日 12-10 至 12-11。性質 V。
- 這些頁面只涵蓋 GPT-6 Astra 與 6.1 Sol／Terra、Luna。我沒找到 6.2 與 6.3 的獨立模型頁。6.2 與 6.3 的上下文與最大輸出是沿用 6 Astra 的頁面，也是 D。
- 引文：「Batch and Flex are priced at 50% of Standard rates.」

| 項目 | GPT-6.3 Astra | GPT-6.2 Astra | GPT-6.2 Sol | GPT-6.1 Terra | GPT-6 Luna |
|---|---|---|---|---|---|
| 牌價 | 8／0.40／40 | 8／0.40／40 | 2／0.10／10 | 1／0.05／5 | 0.10／0.01／0.50 |
| 快取寫入 | 未找到 | 未找到 | 未找到 | 1.25（30 分鐘保留） | 未找到 |
| 價格性質 | IP（媒體轉述，見下） | V | V | V | V |
| 發布日 | 2026-12-11（推出中；API 同日，據 stockanalysis） | 2026-11-17 | 2026-11-17 | 2026-10-26（AA） | 2026-09-22（AA） |
| 推理強度 | 未找到 | low／medium／high／xhigh／max（6 Astra 頁） | low 至 max（6.1 Sol 頁） | none／low／medium（預設）／high／xhigh／max | none 至 max，medium 為預設 |
| 知識截止 | 未找到 | 未找到 | 未找到（6.1 Sol 為 Apr 30, 2026） | Jun 01, 2026 | May 18, 2026 |
| 參數量／架構 | 未找到 | 未找到 | 未找到 | 未找到 | 未找到 |

- 6.3 與 6.2 的牌價來源：
  - 6.2 Astra：官方定價頁與發布文逐句寫「$8 for input, $0.40 for cached input, and $40 for output」。
    - 定價頁：https://developers.openai.com/api/docs/pricing（摘要1，12-11，V）。
    - 發布文：https://openai.com/index/introducing-gpt-6-2-astra-sol/（摘要1，12-11，V）。
  - 6.2 Sol：同兩頁，維持 2／0.10／10。
  - 6.3 Astra：定價頁沒有列。我只讀到 VentureBeat 轉述「$8／$40，快取 $0.40，並說 6.2 的 272K 加價可能也適用，請自行核實」。
    - 網址：https://venturebeat.com/technology/openai-launches-gpt-6-3-astra-with-native-audio-video-perception-and-24-hour-persistent-mode
    - 讀法：摘要1，12-11。性質 IP（二手）。MacRumors 與 stockanalysis 也寫 $8／$40，但仍是媒體轉述，同一源頭，不增加獨立路徑。
    - OR 的 6.2 頁也把 6.3 列為同價（$8／$40，1.1M 上下文，批次版 $4／$20），但沒有速度數字。
- OpenAI 官方定價頁的 Terra 與 Luna 數字：
  - 該頁「All models」表出現 Terra 0.50／2.50、Luna 0.05／0.25。
  - 這與各自模型頁的標準價 1／5、0.10／0.50 差一半。依「批次與 Flex 為標準價 50%」，我判斷那是批次或 Flex 表，不是改價。
  - 但工具說該頁表格沒有標籤，所以這是我的判斷（D），不是原文確認。
- 其他價格細項：
  - 6.2 Astra 與 Sol 的 Ultrafast 為標準價 3 倍，到 2027-02-28，3-01 起 6 倍（定價頁，摘要1）。
  - Fast＝2 倍：OR 顯示 Astra 6.2 為 16／80，Ultrafast 為 24／120。
  - 背景請求在 2 小時窗口低於標準價 30%、8 小時窗口低於標準價 40%（定價頁）。
  - 離峰價：OpenAI 頁面未提。這是「沒讀到」，不是「確認沒有」。

**速度與延遲（AA 量測的是 OpenAI 自家 API 端點）：**

| 模型 | 輸出速度 tok/s | 首答案 token（秒） | 備註 |
|---|---|---|---|
| 6.2 Astra | max／xhigh 38，high／medium／low 36 | max 200.7，high 28.9，medium 4.4，low 3.9 | AA 頁，12-11 存檔 |
| 6.2 Sol | 52–56 | max 131.2，medium 5.2，low 2.4 | https://artificialanalysis.ai/models/gpt-6-2-sol |
| 6.1 Terra | 55–60 | max 205.0，medium 6.1，low 3.8 | https://artificialanalysis.ai/ja/models/gpt-6-1-terra |
| Luna | 116–150（max 150，non-reasoning 116） | max 46.9，medium 4.3 | https://artificialanalysis.ai/models/gpt-6-luna |
| 6.3 Astra | 未找到 | 未找到 | AA 與 OR 都沒有它的速度頁 |

- AA 的 6.2 Astra 頁：https://artificialanalysis.ai/models/gpt-6-2-astra（摘要1，12-11，V-m）。
- OR 對 6.2 Astra 的量測（https://openrouter.ai/openai/gpt-6.2-astra?view=activity，摘要1，12-11，近 1 週）：

| 端點 | 吞吐量 | P50 延遲 |
|---|---|---|
| Vertex | 50 tok/s | 1.95 秒 |
| OpenAI | 36 tok/s | 3.99 秒 |
| Azure | 48 tok/s | 6.41 秒 |
| Bedrock | 46 tok/s | 2.45 秒 |

- OpenAI 的審核帳號端點為 38 tok/s。
- AA 與 OR 對 Astra 相符（約 36–50）。

**能力與跑完指數的成本（AA v5.0.2，V-m，獨立路徑 1）：**

| 模型 | 指數（最高檔／高檔） | 最高檔每任務輸出 token | 最高檔每任務成本 |
|---|---|---|---|
| 6.3 Astra | 64.0（最高檔）；中檔 57.2 | 未找到 | 6.13 美元（中檔 1.01） |
| 6.2 Astra | max 62、xhigh 62、high 60、medium 57、low 46 | 41k | 4.00 美元 |
| 6.2 Sol | max 57、xhigh 56、high 55、medium 52、low 41 | 40.4k | 1.01 美元 |
| 6.1 Terra | max 51、xhigh 45、high 43、medium 38、low 29 | 59.9k | 0.96 美元 |
| Luna | max 28、xhigh 23、high 21、medium 18、low 10 | 75.3k | 0.20 美元 |

- 6.3 Astra 的數字只見於 VentureBeat 對 AA 表的轉述（IP，二手），我沒讀到 AA 自己的頁面。同一表寫 Fable 5.2 為 64.8，而 AA 自己的 Fable 5.2 頁顯示 65，兩者差 0.2，原因不明（可能是小數 vs 四捨五入）。
- 6.2 Astra 的 AA 頁寫「Max 62，Xhigh 62」，與 AA 指數整表一致。
- AA 沒有公布「跑完整套指數」的總成本與總 token，只公布每任務數字。我不自己乘出總數。

**其他指標：**
- 6.3 Astra 的 Vals Index v2.3 為 71.7%，Terminal-Bench 4.1 為 67.3%。來源是 VentureBeat，IP，二手，未交叉驗證。
- 6.2 發布文（https://openai.com/index/introducing-gpt-6-2-astra-sol/）有 GDPval v2、Harvey LAB-AA、FrontierCode 2.0 等自家宣稱，我沒有逐項抄錄。

**可取得的雲（OR 列出的端點；牌價相同）：**

| 模型 | 雲端點 | 來源與讀法 |
|---|---|---|
| 6.2 Astra | OpenAI、Azure、Bedrock、Google Vertex | OR，摘要1，12-11 |
| 6.3 Astra | OpenAI、Azure OpenAI | TeamoRouter：https://teamorouter.com/models/gpt-6.3-astra，摘要1，IP |
| 6 Astra | 另見 AA：Bedrock、Azure、OpenAI | AA，摘要1 |
| 6.2 Sol／6.1 Terra | AA 只列 OpenAI | AA |
| Luna | Azure 與 OpenAI | AA |

- OpenAI 官方發布文說 6.2 只經 ChatGPT Work、Codex 與 OpenAI API 提供，沒提雲。
- 所以「6.2 Astra 在 Azure、Bedrock、Vertex 可用」目前只有 OR 一條路徑（V-m）。
- 用什麼晶片服務：未找到，這次沒有讀。

### 2.2 Anthropic

**官方來源（全文＝工具回傳原文）：**
- 模型總覽：https://platform.claude.com/docs/en/about-claude/models.md
- Fable 5.2 模型頁：https://platform.claude.com/docs/en/models/fable-5-2/overview.md
- Opus 5.5、Sonnet 5.5、Haiku 5.5 的 /overview 頁：摘要1。
- 定價頁：https://platform.claude.com/docs/en/about-claude/pricing?m=1（摘要1，頁面沒有日期）。
- 讀取日 12-11 至 12-12。性質 V。

| 項目 | Claude Fable 5.2 | Opus 5.5 | Sonnet 5.5 | Haiku 5.5 |
|---|---|---|---|---|
| 牌價 輸入／輸出 | 8／40 | 4／20 | 2／10 | 0.10／0.50（提示 100K 以內）；0.50／2.50（超過 100K） |
| 快取讀 | 0.20 | 0.20 | 0.10 | 0.01；超過 100K 為 0.05 |
| 快取寫 5 分鐘／1 小時 | 10／16 | 5／8 | 2.50／4 | 0.125／0.20；超過 100K 為 0.625／1 |
| 批次 | 5 折 | 5 折 | 5 折 | 5 折 |
| 快速模式（輸入／輸出） | 16／80 | 8／40 | 未列 | 未列 |
| 發布日 | 2026-11-09 | 2026-09-22 | 2026-09-28 | 2026-10-07 |
| 上下文 | 100 萬 | 100 萬 | 100 萬 | 100 萬 |
| 最大輸出 | 12.8 萬 | 12.8 萬 | 12.8 萬 | 12.8 萬 |
| 批次最大輸出（測試版） | 未列 | 30 萬 | 30 萬 | 30 萬 |
| 思考 | 適應式，不可關 | 適應式，不可關 | 適應式 | 適應式 |
| 預設強度 | high | medium | high | medium |
| 知識／訓練截止 | 2026-06 | 2026-06 | 2026-06 | 2026-06 |
| 最早退役 | 2027-11-09 | 2027-09-22 | 2027-09-28 | 2027-10-07 |

- 長上下文：除 Haiku 5.5 外，4.6 以後各模型 100 萬上下文都用標準價；Haiku 5.5 是唯一按提示長度分級計價的模型（超過 10 萬 token 約為 5 倍）。
- 推理強度檔位（強度頁，摘要1）：max 檔涵蓋全部四款；xhigh 檔也涵蓋全部四款；high 為預設，Opus 5.5 與 Haiku 5.5 例外預設 medium。
- 離峰價：未見（沒讀到，不等於確認沒有）。
- Fable 5.2 與 Opus 5.5 的快取讀價是基價 2.5% 與 5%（官方註）。Fable 5.1 的快取讀 0.25 現在在官方頁可見，可用來核對活頁簿 Cap_In 第 49 列的「單一二手來源」備註。
- Mythos 5.2：
  - 規格與價格與 Fable 5.2 相同（8／40，快取讀 0.20，批次 4／20，快速 16／80）。
  - 只開放給經 Anthropic 驗證計畫（如 Cyber Verification Program）核可的組織，屬「限量供應」。
  - 官方模型頁原文：「offers the same capabilities only to organizations verified through Anthropic's verification programs」。
  - AA 沒有列出 Mythos，所以無獨立能力分數。活頁簿可把 Mythos 與 Fable 視為同一個能力與價格點，並註明沒有獨立證據。
- 舊世代仍在官方價目表：Fable 5.1、Mythos 5.1（10／50，快取讀 0.25）、Fable 5 與 Mythos 5（10／50，快取讀 1）、Opus 5（5／25）、Sonnet 5（2／10）。
- 參數量與架構：官方模型頁沒有；系統卡我沒讀。標「未找到（本次未讀系統卡）」，不是「公司未揭露」。

**雲（官方模型頁，V，全文）：** Claude API、Amazon Bedrock、Google Cloud 的 Claude 服務（Google 代管與 Anthropic 代管兩種）、Microsoft Foundry、Claude Platform on AWS。Fable 5.2 的 Bedrock 識別碼為 global.anthropic.claude-fable-5-2（走 bedrock-runtime）。晶片：未找到。

**AA 實測（v5.0.2，V-m，最高檔／高檔，Anthropic 自家 API；速度為近 5 天平均）：**

| 模型 | 指數（最高檔→低檔） | 輸出速度 tok/s | 首答案 token（秒）：最高檔／高檔 | 最高檔每任務輸出 token | 最高檔每任務成本 |
|---|---|---|---|---|---|
| Fable 5.2 | 65／62／62／56／54 | 106–109 | 241.7／24.8 | 274k | 26.54 美元 |
| Opus 5.5 | 59／58／52／48／35 | 107–117 | 347.1／19.8 | 173k | 10.04 美元 |
| Sonnet 5.5 | 55／50／41／31／26 | 137–145 | 263.7／9.4 | 285k | 10.02 美元 |
| Haiku 5.5 | 37／35／30／25／19 | 214–258 | 169.5／17.8 | 226k | 1.87 美元（AA 提供者表另寫 0.41） |

- 網址：
  - Fable 5.2：https://artificialanalysis.ai/models/claude-fable-5-2
  - Opus 5.5：https://artificialanalysis.ai/models/claude-opus-5-5
  - Sonnet 5.5：https://artificialanalysis.ai/models/claude-sonnet-5-5-high
  - Haiku 5.5：https://artificialanalysis.ai/zh/models/claude-haiku-5-5-medium
  - 另見比較頁：https://artificialanalysis.ai/models/comparisons/claude-fable-5-2-vs-claude-opus-5-5
- 全部摘要1，12-11 至 12-12 讀。
- 兩處自相矛盾，沒有解掉：
  1. Haiku 5.5 的發布當天 AA 文章（https://artificialanalysis.ai/articles/claude-haiku-5-5）寫指數 43，而 AA 提供者表與模型頁現在是 37（最高檔）。我猜是後續改版或換檔位，但沒有證據，所以是「分不出來」，不是「沒找到」。
  2. Haiku 5.5 最高檔每任務成本，模型頁寫 1.87，AA 提供者表寫 0.41。AA 文章也說暫列成本「未計入分級加價」。
- Opus 5.5 只列 Anthropic 一個端點時，速度才可比；Max 與 Low 檔 AA 另列 Bedrock、Google、Azure。

**OR 速度（近 1 週，P50，摘要1，12-11，V-m）：**

| 模型 | Anthropic | Vertex | Azure | Bedrock | 其他 |
|---|---|---|---|---|---|
| Opus 5.5 | 91 tok/s，延遲 2.20 秒 | 78 | 92 | 52 | |
| Sonnet 5.5 | 130 tok/s，延遲 1.36 秒 | 115 | 121 | 104 | Claude Platform on AWS 113 |

- Opus 5.5 網址：https://openrouter.ai/anthropic/claude-opus-5.5。
- Sonnet 5.5 網址：https://openrouter.ai/anthropic/claude-sonnet-5.5。
- AA 與 OR 對 Opus 5.5 相差約 20%（AA 107–117，OR 91）；Sonnet 約 10%（AA 140，OR 130）。

**跑完指數用的 token 與錢：** 見上表（每任務數字）。AA 沒公布整套總量。

### 2.3 Google

**官方來源：**
- DeepMind 模型卡（摘要1，12-08 至 12-12，V）：
  - https://deepmind.google/models/model-cards/gemini-4-carbon/
  - https://deepmind.google/models/model-cards/gemini-4-neon/
  - https://deepmind.google/models/model-cards/gemini-4-hydrogen/
  - https://deepmind.google/models/model-cards/gemini-4-argon/?hl=vi
- 官方定價頁：本次讀不到（見下）。牌價採 2026-12-06 內部證據 Tokenomics/docs/evidence/20261206_Google官方定價頁與等級回溯/README.md。該證據是 chat 端以內建瀏覽器逐字讀頁（同一出處，不是我讀的）。

| 項目 | Gemini 4 Carbon | Gemini 4 Neon | Gemini 4 Hydrogen | Gemini 4 Argon | Gemini 3.8 Flash |
|---|---|---|---|---|---|
| 牌價（輸入／快取／輸出） | 4／0.20／20 | 3／0.15／15 | 1.50／0.075／7.50 | 4／0.20／20（已棄用） | 0.75／0.075／3.75 至 12-31；2027-01-01 起 1.50／0.15／7.50 |
| 牌價性質 | V（12-06 內部逐字證據，我未重讀） | 同左 | 同左 | 同左 | 同左；AA 另標 0.75／3.75 |
| 快取 | 隱含快取，不支援顯式快取 | 同 | 同 | 同 | 未見 |
| 發布日 | 卡面：Published 10 Nov 2026；AA 頁寫 2026-10-28 | 2026-11-18 | 2026-11-12 | 2026-10-13 | 2026-09-02 |
| 上下文 | 輸入加輸出合計 100 萬 | 100 萬（含 64K 預設同步輸出、背景長解碼可達 100 萬） | 同 Neon | 輸入加輸出合計 100 萬 | AA 寫 100 萬 |
| 知識截止 | 2026-03 | 2026-03 | 2026-03 | 2026-03 | 未讀 |
| 思考檔位 | 「configurable thinking levels」 | 卡面未提；AA 顯示 low／medium／high／xhigh | 卡面「four thinking levels」 | AA 顯示 high／medium | AA 顯示 high／medium／low |
| 架構 | 「based on Gemini 4 Argon」 | 「adapted from Gemini 4 Carbon」 | 「adapted from Gemini 4 Carbon」 | 大規模稀疏混合專家（MoE），參數未揭露，TPU 訓練（JAX 與 ML Pathways） | 未讀 |

- 牌價的 12-06 逐字證據同時寫：Argon 在 2026-12-15 起對 gemini-4-argon 的 API 請求自動轉到 Carbon，按 Carbon 費率計價。
- 3.8 Flash 的牌價也來自該證據；AA 頁寫 0.75／3.75（「based on Google's API」）。
- 發布日衝突：Carbon 卡面是 11-10，AA 寫 10-28。是卡面公開日對 AA 收錄日，我無法分辨。活頁簿 Cap_In 第 361 列的「價格日期 2026-12-01」是牌價生效日，不衝突。
- 參數量：
  - Google 沒有公布任何 Gemini 4 款的參數量，已確認（讀過 Carbon、Neon、Hydrogen、Argon 四張卡，都沒有）。這是「公司未揭露」。
  - 3.8 Flash 我沒讀模型卡。
- 離峰價、批次折扣、長上下文加價：Google 部分我沒讀到（官方定價頁被擋）。OR 有 gemini-4-neon:batch 的連結，但我沒開。這是「沒讀到」，不是「沒有」。

**AA 實測（v5.0.2，V-m，摘要1）：**

| 模型 | 指數 | 輸出速度 tok/s | 首答案 token（秒） | 每任務輸出 token | 每任務成本 |
|---|---|---|---|---|---|
| Neon | xhigh 62、high 60、medium 55、low 44 | 107–114 | xhigh 53.9 | xhigh 142k | xhigh 6.44 美元 |
| Carbon | high 60、medium 58、low 54（AA 最新讀數沒有 xhigh／max） | 12-11 存檔：high 80、medium 71、low 68；12-08 存檔：60–62 | high 68.2 | high 123k | high 7.76 美元 |
| Hydrogen | xhigh 54、high 51、medium 41、low 27 | 156–173（12-08 存檔） | xhigh 40.3（12-11 存檔）或 44.6（12-08 存檔） | 未讀 | xhigh 3.16 美元 |
| Argon | high 51、medium 48 | 未讀（現存檔只有舊版 v4.3.2 頁，不採用） | 43.5（AI Studio） | 未讀 | 7.06 美元 |
| 3.8 Flash | high 31、medium 30、low 22 | 103–111 | high 21.2 | high 98.9k | high 3.02 美元 |

- 網址：
  - Neon：https://artificialanalysis.ai/models/gemini-4-neon
  - Carbon：https://artificialanalysis.ai/models/releases/gemini-4-carbon
  - 比較頁（Hydrogen 與 Carbon 速度）：https://artificialanalysis.ai/models/comparisons/gemini-4-hydrogen-vs-gemini-4-carbon-low
  - 提供者總表：https://artificialanalysis.ai/providers/google
  - 3.8 Flash：https://artificialanalysis.ai/models/gemini-3-8-flash
- Carbon 速度兩次讀數不同（同一頁在不同存檔日），說明存檔副本的量測日不能互換比較。
- Carbon 的 AA 指數只列到 high 60，沒有 xhigh。活頁簿的 60 與 AA 現況一致，但 Neon（62）與 Hydrogen（54）用的是 xhigh，檔位不同。
- 3.8 Flash 的 AA 頁寫「這個模型已被棄用，所以每 18 小時而不是每 6 小時重跑一次，建議改用 Gemini 4 Hydrogen」，這是 AA 頁面上的說法，不是 Google 公告。
- 另一邊，Google 棄用頁的存檔（讀取日 11-02，早於 Hydrogen 上市）寫 3.8 Flash「No shutdown date announced」，已經過時，不能用來證明「沒有」關停日。我沒有讀到 Google 官方宣布 3.8 Flash 的關停。
- 「Hydrogen replaces Gemini 3.8 Flash across Google's products」是 Ars Technica 轉述（透過 letsdatascience，IP，二手）：https://letsdatascience.com/news/google-rolls-out-gemini-4-hydrogen-to-replace-38-flash-9f7eddb6。

**OR 速度（摘要1，近 1 週，V-m）：**
- Neon：Vertex 67 tok/s、延遲 4.22 秒；AI Studio 79 tok/s、延遲 3.89 秒。網址 https://openrouter.ai/google/gemini-4-neon/providers。
- Hydrogen：ZenMux（不是 OR）寫 Vertex 110 tok/s、延遲 3.39 秒，24 小時指標，頁面發布日 2026-11-13。
- Google 官方說 Hydrogen 在預設檔位「runs 2.5 times faster than 3.8 Flash」，IP。

**雲：**
- Vertex 與 AI Studio 兩端點（OR，V-m）。
- Carbon 卡面列的管道有 Gemini API、AI Studio、Gemini for business、Antigravity，並說 Vertex 在 Google Cloud 文件。
- 未見 Azure 或 Bedrock 上架（沒讀到，不等於沒有）。
- 晶片：Argon 是 TPU 訓練（官方卡）。推論用什麼晶片，卡面寫「見 Argon 卡」，我沒找到推論端的說明。

## 3. 總表（最高檔指數、牌價、速度；一眼比較）

指數取 AA v5.0.2 各家「最高檔」，Google 取 AA 目前有的最高檔（括號內寫檔位）。速度取 AA 範圍。

| 模型 | 牌價 輸入／快取讀／輸出 | AA 指數 | AA 速度 tok/s | 每任務輸出 token（最高檔） | 上下文／最大輸出 | 發布日 |
|---|---|---|---|---|---|---|
| GPT-6.3 Astra | 8／0.40／40（IP） | 64.0（IP，二手） | 未找到 | 未找到 | 1.05M／128K（沿用 6.2） | 12-11 |
| GPT-6.2 Astra | 8／0.40／40 | 62 | 36–38 | 41k | 1.05M／128K | 11-17 |
| GPT-6.2 Sol | 2／0.10／10 | 57 | 52–56 | 40.4k | 1.05M／128K | 11-17 |
| GPT-6.1 Terra | 1／0.05／5 | 51 | 55–60 | 59.9k | 1.05M／128K | 10-26 |
| GPT-6 Luna | 0.10／0.01／0.50 | 28 | 116–150 | 75.3k | 1.05M／128K | 09-22 |
| Claude Fable 5.2 | 8／0.20／40 | 65 | 106–109 | 274k | 1M／128K | 11-09 |
| Claude Opus 5.5 | 4／0.20／20 | 59 | 107–117 | 173k | 1M／128K | 09-22 |
| Claude Sonnet 5.5 | 2／0.10／10 | 55 | 137–145 | 285k | 1M／128K | 09-28 |
| Claude Haiku 5.5 | 0.10／0.01／0.50（≤100K） | 37（發布日文章寫 43） | 214–258 | 226k | 1M／128K | 10-07 |
| Claude Mythos 5.2 | 同 Fable 5.2，限量供應 | AA 無 | AA 無 | — | 1M／128K | 同 Fable（未單獨讀發布日） |
| Gemini 4 Carbon | 4／0.20／20 | 60（high） | 60–80 | 123k（high） | 合計 1M | 卡面 11-10／AA 10-28 |
| Gemini 4 Neon | 3／0.15／15 | 62（xhigh） | 107–114 | 142k | 1M／64K 預設 | 11-18 |
| Gemini 4 Hydrogen | 1.50／0.075／7.50 | 54（xhigh） | 156–173 | 未讀 | 1M／64K 預設 | 11-12 |
| Gemini 4 Argon | 4／0.20／20（12-15 轉址 Carbon） | 51（high） | 未讀 | 未讀 | 合計 1M | 10-13 |
| Gemini 3.8 Flash | 0.75／0.075／3.75 至 12-31；2027 起 1.50／0.15／7.50 | 31（high） | 103–111 | 98.9k（high） | 1M | 09-02 |

## 4. 等級對應建議

### 4.1 我的建議（方案 A：照各家自己的產品線位置）

| 級 | OpenAI | Anthropic | Google |
|---|---|---|---|
| 一級旗艦 | GPT-6.3／6.2 Astra | Fable 5.2（Mythos 5.2 同價同規格） | Carbon |
| 二級主力 | GPT-6.2 Sol | Opus 5.5 | Neon |
| 三級中階 | GPT-6.1 Terra | Sonnet 5.5 | Hydrogen |
| 四級輕量 | GPT-6 Luna | Haiku 5.5 | 空缺（3.8 Flash 只是過渡） |

理由：OpenAI 與 Anthropic 都有明確的四層命名。Anthropic 官方模型總覽寫「start with Claude Opus 5.5 for most workloads」，代表 Opus 5.5 是主力；Fable 是「for demanding reasoning」，Sonnet 是「best combination of speed and intelligence」，Haiku 是「for high-volume, latency-sensitive tasks」。Google 只有三個現行檔位，而且 Neon 與 Hydrogen 的模型卡都寫是由 Carbon 調整而來，所以 Carbon 是一級。

### 4.2 不好放的案例

1. **Gemini 4 Neon：價格像二級，指數與 Astra 同分。** Neon 牌價 3／15，介於 Sol（2／10）與 Opus 5.5（4／20）之間；AA xhigh 指數 62，與 GPT-6.2 Astra 同為 62，而 Astra 牌價是 8／40。若以能力排，Neon 是一級；以價格與產品線位置排，Neon 是二級。
2. **Carbon 在 AA 上被 Neon 壓過。**
   - Carbon high 60，Neon xhigh 62，Neon 又比 Carbon 便宜（3／15 對 4／20）。
   - Neon 每任務成本 6.44 美元，Carbon 高檔 7.76 美元。
   - 要註明檔位不同（Neon 取 xhigh，Carbon 現存只到 high），所以「Neon 比 Carbon 強」在同檔位還沒被直接驗證，是「分不出來」。
3. **Opus 5.5 指數高於 Fable 5.1。**
   - 活頁簿的前提是舊的：Fable 5.1 指數 49，Opus 5.5 指數 59。
   - 現在 Fable 5.2 是 65，高於 Opus 5.5 的 59，Opus 5.5 排在 Fable 5.2 之下，順序恢復。
   - 但 Fable 5.1 仍在官方價目表上（10／50）。這是新舊版本並存，不是等級錯置。
   - 另一面：Opus 5.5（59）離 GPT-6.2 Astra（62）很近，牌價只有它的一半（4／20 對 8／40）。以能力排它是一級。
4. **Sonnet 5.5 與 Sol 同價。** Sonnet 5.5 與 Sol 都是 2／10，指數 55 對 57（最高檔）。價格上 Sonnet 5.5 像二級，但 Anthropic 自家線上它在 Opus 之下，所以放三級。
5. **Haiku 5.5 的指數（37 或 43）高於 Luna（28）。** 兩者牌價同為 0.10／0.50，速度 Haiku 快（214–258 對 116–150）。Haiku 5.5 超過 100K 輸入後價格變 5 倍（0.50／2.50）。
6. **Hydrogen 的角色衝突。**
   - 它是 3.8 Flash 的接班（Flash＝輕量線），位置該是低階。
   - 但牌價 1.50／7.50 比 Terra（1／5）貴，指數 54（xhigh）接近 Sol 的 57。
   - 若 Google 的低階線就是 Hydrogen，它是「三級」，四級空缺；若把 3.8 Flash 當四級，它是已被取代的過渡款。
7. **Google 是否只有三個現行檔位？** 依官方 12-06 證據：現行是 Carbon、Neon、Hydrogen；Argon 12-15 轉 Carbon；3.8 Flash 已被 Hydrogen 取代，但我讀不到 Google 對 3.8 Flash 的官方停用公告。所以「三檔」是我推論，不是 Google 官方明說，證據強度為中。
8. **Mythos 5.2。** 與 Fable 5.2 同規格同價，但限量供應，AA 無分數。不建議當獨立等級列，只當 Fable 的備註。
9. **GPT-6.3 Astra 與 6.2 Astra。** 牌價相同，指數 64.0 對 62，但 6.3 的 AA 數字是二手轉述，6.2 的 AA 值取代為 62 仍有 AA 一手頁。建議兩者都留在一級，6.3 先掛「待 AA 自己的頁面核對」。

### 4.3 另一種可行分法（方案 B：按 AA 能力分數與牌價分帶）

| 級 | 規則 | 放入 |
|---|---|---|
| 一級 | 指數 ≥ 60 | Fable 5.2（65）、6.3 Astra（64，二手）、6.2 Astra（62）、Neon（62）、Carbon（60） |
| 二級 | 指數 54–59 | Opus 5.5（59）、Sol（57）、Sonnet 5.5（55）、Hydrogen（54） |
| 三級 | 指數 40–53 | Terra（51）、（Argon 51，已轉址） |
| 四級 | 指數 < 40 | Haiku 5.5（37）、3.8 Flash（31）、Luna（28） |

- 優點：Neon、Opus 5.5、Hydrogen 的位置直接由分數決定，不需要判斷產品線角色。
- 缺點（兩項，影響大）：
  - 一是各家取的檔位不同，Anthropic 與 OpenAI 取最高檔，Google 取 xhigh 或 high，同檔位比較還沒做到。
  - 二是 Sonnet 5.5 的指數隨檔位變動極大（max 55、high 41、medium 31），放哪一級取決於選哪個檔，所以方案 B 對 Sonnet 5.5 特別不穩。
- 我偏好方案 A，因為它不被檔位選擇左右。若 Andy 要用於「前緣」比較，方案 B 的分帶更直接，但要先決定統一取哪個檔。

## 5. 與活頁簿候選表（Cap_In 第 44–60、355–365 列）不一致的地方

| 項目 | 活頁簿 | 這次查到 | 影響 |
|---|---|---|---|
| Claude Fable 5.1（第 49 列） | 10／0.25／50，指數 50（xhigh；Max 為 49） | 現行為 Fable 5.2：8／0.20／40，指數 65（max）。Fable 5.1 仍在官方價目表上 10／50，快取讀 0.25 已有官方頁可核 | 候選表需新增 Fable 5.2；5.1 的 Interested-party 標記可重審 |
| 2026-09 價格日期（第 49 列） | 2026-09 | 官方頁沒有生效日；只有發布日 | 建議改記發布日 |
| Sonnet 5.5、Haiku 5.5、Mythos 5.2（無） | 不在候選表 | 見 2.2 | 若需要三、四級，要新增 |
| GPT-6.3 Astra（無） | 不在候選表 | 8／0.40／40，指數 64.0 | 新增，AA 一手核對待補 |
| Opus 5 與 Opus 5.5 | 兩列都在 | Opus 5.5 數字相符；Opus 5（5／25）已是舊款 | 無需動 |
| Gemini 3.8 Flash（無） | 不在候選表 | 見 2.3 | 若 Hydrogen 當三級，需決定是否收 3.8 Flash |
| Argon 12-15 轉址 | 已記 | 與官方 12-06 證據一致；我沒獨立再讀官方頁 | 無 |
| Haiku 5.5 指數 | 無 | 43（發布日文章）與 37（現行表）衝突 | 若收錄，要先弄清楚哪一個是 v5.0.2 最高檔 |
| Serving 頁各層級每用戶速度 | Astra 40.8、Sol 43.3、Terra 67.4、Luna 84.3 | AA 現為 Astra 36–38、Sol 52–56、Terra 55–60、Luna 116–150；OR 另有 Astra 36–50 | 屬判斷類，建議月度重算，不在本次改 |
| Gemini 4 Neon／Hydrogen／Carbon 的指數檔位 | Neon xhigh 62、Hydrogen xhigh 54、Carbon high 60 | AA 現況相同 | 相符 |
| OpenAI 官方頁 Terra 0.50／2.50、Luna 0.05／0.25 | 活頁簿用 1／5 與 0.10／0.50 | 官方模型頁仍是 1／5 與 0.10／0.50 | 我判斷是批次或 Flex 表（D），建議之後讀到有標籤的頁面再確認 |

## 6. 我沒做到或無法核對的事

1. Google 官方定價頁（https://aistudio.google.com/docs/pricing）這次讀不到，轉址目標被擋。Google 的牌價、批次折扣、長上下文加價、離峰價都沒有重新確認，牌價沿用 2026-12-06 的內部證據。
2. OpenAI 官方定價頁主網址（openai.com/api/pricing）被擋，改讀 developers.openai.com 的定價頁。該頁的批次、Flex、Fast 表沒有標籤，我只確認了文字說明的規則。
3. GPT-6.3 Astra：
   - 沒讀到 OpenAI 自己的發布頁或模型頁。
   - 沒讀到 AA 自己的頁面（artificialanalysis.ai/models/gpt-6-3-astra 被擋），64.0 只是 VentureBeat 轉述。
   - 沒有速度與延遲。
   - 沒有知識截止日與 Azure 上架的獨立確認。
   - CNBC 頁面讀取失敗。
4. 6.2 Astra 與 Sol 的知識截止與最大輸出：沒找到 6.2 專屬的模型頁，數字沿用 6 Astra 與 6.1 Sol。
5. OpenAI 與 Anthropic 的參數量與架構：本次沒有讀系統卡或技術報告，只能寫「未找到」，不能寫「未揭露」。
6. 推論用什麼晶片（NVIDIA、Trainium、TPU 等）：三家都沒查。Argon 的訓練晶片是 TPU（官方卡）。
7. Gemini 3.8 Flash 的官方關停日與模型卡：沒讀到。
8. AA 的「跑完整套指數」總成本與總 token：AA 只公布每任務數字，我沒自己乘。
9. Carbon 的 AA 指數沒有 xhigh；Argon 的 AA 速度只有舊版（v4.3.2）頁，我沒採用。
10. 全部讀取都是存檔副本，不是我即時重抓；速度與延遲的實際量測日不明（只有「近 5 天」「近 1 週」）。
11. 沒查 Epoch、LMArena 等其他「常見指標」，只用 AA。6.2 發布文的自家基準也沒逐項抄。
12. 沒有檢查 Anthropic 或 OpenAI 是否有離峰價或限時活動價：Anthropic 與 OpenAI 頁面沒提（讀到的範圍內），但我沒有逐頁搜尋。
13. 依原則二排序：
    - 最值得再查（影響大、成本低）：Google 官方定價頁、GPT-6.3 Astra 在 AA 的頁面、Haiku 5.5 指數 43 對 37。
    - 次佳：6.2 與 6.3 的知識截止（改變不大）。
    - 第三：推論晶片（需要系統卡或揭露，取得成本高，且與四級對應無關，可停損）。
