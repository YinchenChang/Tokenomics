# 證據：OpenAI 2026 Q3 實績、11 月營收落後內部目標、GPT-6.3 Astra（2026-12-12 讀）

讀取者：chat 端（AI供應鏈 專案，L0＋S1 線），2026-12-12 08:30–09:30（台北）。觸發：Andy 2026-12-12 08:25 交辦以 WSJ 2026-12-11 報導對照 OpenAI 個股模型並更新 Tokenomics。

讀取方式與等級（G0-7a）：WSJ 原文在付費牆後，未讀到原文。下列各筆依轉述媒體；「搜尋結果逐字摘錄」給 2，「摘要工具一次讀數」給 3。沒有任何一筆是等級 1。

## 1. 各筆主張

| # | 主張 | 值 | 出處 | 等級 | 立場 |
|---|---|---|---|---|---|
| A1 | OpenAI 2026 Q3 營收，較 Q2 增加近 50% | 100 億美元 | 財務長 Friar 受訪，Yahoo Finance 2026-11-10 https://finance.yahoo.com/technology/article/openai-cfo-q3-was-a-blockbuster-quarter-revenue-jumped-50-225023234.html （搜尋結果逐字摘錄）；Dataconomy 2026-11-11 一致 | 2 | 利害關係方（管理層口述） |
| A2 | Q3 企業業務季增一倍；營收企業與消費各半；消費端季增 20%；訂閱數逾 1 億；週活 12 億 | 2 倍／0.5／0.2／>100 百萬／1,200 百萬 | 同 A1；Dataconomy、NewsLantern 2026-11-10 | 2 | 利害關係方 |
| A3 | 11 月底年化營收約 500 億美元（以某一口徑），與兩個月前大致相同；比內部 Q4 目標低近 20%；主因 GPT-6.2 反應平淡 | 50／「近 20%」 | WSJ 2026-12-03，經 CNBC 2026-12-04 https://www.cnbc.com/2026/12/04/openai-revenue-target-wsj.html （搜尋結果逐字摘錄）；Seeking Alpha、MACCUS 一致 | 2 | 外流資訊經媒體（公司未證實也未否認） |
| A4 | 11 月營收較 10 月：合計 +3%、企業 +1%、消費 +6% | 0.03／0.01／0.06 | WSJ 2026-12-11（內部文件），經 Investing.com 2026-12-12 https://uk.investing.com/news/company-news/openai-misses-revenue-targets-as-new-ai-model-disappoints--wsj-5033258 （搜尋結果逐字摘錄） | 2 | 同上 |
| A5 | 企業產品（business product）落後內部季度營收目標 42%；廣告低於季度目標近 20% | 0.42／約 0.2 | 同 A4；Bloomberg 2026-12-11 https://www.bloomberg.com/news/articles/2026-12-11/openai-misses-product-revenue-goal-by-42-wsj-says （42% 逐字摘錄＝2；廣告 20% 為摘要工具一次讀數＝3，Andy 轉述一致） | 2／3 | 同上 |
| A6 | GitHub、Jane Street、OpenRouter 三家在 GPT-6.2 Astra 發布近兩週時的支出，比前代發布後同階段少 95%；此項約占該型號營收缺口的一半 | −0.95 | 同 A4（搜尋結果逐字摘錄，多語版本一致） | 2 | 同上 |
| A7 | 報導稱「先前的降價也拖累營收成長」；OpenRouter 資料顯示 Gemini 4 Neon 上市後 OpenAI 流失份額給 Google | 文字 | 同 A4（摘錄與摘要） | 2／3 | 同上 |
| A8 | GPT-6.3 Astra 2026-12-11 上市：API 牌價 8.00／0.40／40.00（與 GPT-6.2 Astra 相同）；ChatGPT Plus、Pro、Business 等付費方案的 Astra 用量上限為 GPT-6.2 Astra 的 3 倍，不加價；API 速度快 25% | 8／0.4／40；3 倍 | OpenRouter 模型頁 https://openrouter.ai/openai/gpt-6.3-astra 、LiteLLM https://models.litellm.ai/models/gpt-6.3-astra 、Stock Analysis https://stockanalysis.com/news/openai-launches-gpt-6-3-astra （搜尋結果逐字摘錄，多家一致）；OpenAI 官方頁未讀 | 2 | 利害關係方（公司公告經轉述） |

口徑提醒：
- A3 的「年化營收」是年化，不是已認列營收；媒體說明其算法為「現有訂閱營收＋近期用量推估一整年」。
- A5 的 42% 是「企業產品」一項對「季度目標」的進度落後，季度還有一個月；不是整個企業端，也不是對本專案模型的落差。
- A6 是三家客戶在「這一個型號」上的支出，不是三家對 OpenAI 的總支出（可能留在舊型號或其他層級）。

## 2. 與 Tokenomics 現值的關係（v22.5）

| 現值 | 與新證據 | 判定 |
|---|---|---|
| Astra 層級牌價 8／0.4／40（SRC_PRC，v22.2 起為 GPT-6.2 Astra） | GPT-6.3 Astra 同價（A8） | 不改值。層級旗艦型號由 6.2 改 6.3、能力指數換列，等 Artificial Analysis 評分後於下次月度處理 |
| `L1_M`（主口徑＝2026 Q2 年化） | Q3 季營收 10（A1）可作新的分子；分母（Q3 付費 token）沒有揭露 | 不改值。新增 `L1_M_2026Q3` 需要 Q3 token 假設，屬機制新增，列下一個次版待辦 |
| FY2026 營收假設（Cap_In 第 187 列 F 欄，Assumed；`L1_M_FY2026`） | 由 A1、A3、A4 推得 FY2026 約 34.9（34.4–35.3；Q1 5.7＋Q2 6.7＋Q3 10＋Q4 約 12.5）。區間的三個來源：Q3「近 50%」取 9.9–10.05、11 月底年化「約 500 億」取 49–51、12 月月增假設 0–6%；只動 12 月月增時區間為 34.8–35.0（2026-12-12 補註，建置代理指出原文未寫全） | 建置時讀出現值寫進 E 列「Tokenomics 當時值」。相差在 5% 內則只並列；超過則列「待判定」，不自行改值 |
| L（壽命期價格係數；g 每月追蹤） | A7：降價（GPT-6.2 Astra 比 GPT-6 Astra 低 20%）後營收成長反而放慢。這是報導的歸因，不是量化的彈性 | 只並列。方向上與「降價不會被用量完全補回」一致，不作為改 g 的依據 |
| m_Sub（消費訂閱路線） | A8：訂閱價不變、Astra 用量上限 3 倍。若用量跟著上升，每 token 實收單價下降；實際用量未知 | 只並列（方向性：m_Sub 向下） |
| 付費組合中 Astra 占比 0.15（Assumed，區間見 Cap_In） | A6：大客戶在新 Astra 型號的採用遠低於前代 | 只並列；不足以推出占比數字 |

## 3. 建議登錄（DB_Evidence 四列＋Decisions 一列；全部不改任何模型數值）
見工作單 `docs/workorders/20261212_v22.6修補版_OpenAI營收證據登錄.md`。
