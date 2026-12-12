> 查證日期：2026-12-12
> 性質：唯讀查證，未改模型
> 讀取等級說明：外部網頁多為摘要工具讀一次（等級 3），未逐字複核
# P0-H 查證報告：模型商用離峰產能跑不趕時間工作的假設（唯讀；未改任何檔案）

適用「高不確定性預估工作原則」（已讀全文）。讀法標記：「摘要一次」＝WebFetch 小模型摘要讀一次；「逐字」＝摘要內附原文引句，非整頁全文；「本機已讀」＝本機既有證據包已讀過原文。所有 WebFetch 回傳都註明是「stored copy」（快取副本，擷取日早於今天），不是即時頁面。

## 0. 先講結論（一句話）
- 「離峰有閒置容量」有多條獨立證據支持。
- 「模型商把閒置容量實際挪去訓練、RL、評測」只有零散的間接證據：一條 Interested-party 自揭（DeepSeek）、一條二手轉述（Anthropic 工程師演講）、兩條類比（Runway、Alibaba）。OpenAI、Anthropic 自己沒有公開過挪用比例。
- 一 GW 按時段拆開，「尖峰服務」與「離峰閒置（時間平均）」能給區間，「實際被挪用的比例」與「不可用比例」找不到公開數字。

## 1. 用量的日夜與週間起伏

| # | 數字 | 來源與日期 | 讀法 | 性質 |
|---|---|---|---|---|
| 1.1 | Azure 生產 trace：Conversation 尖峰是平均的 1.7 倍、谷底的 3.3 倍；Coding 尖峰是平均的 2.8 倍、谷底的 34.6 倍。換算平均÷尖峰：對話 0.59、程式 0.36 | DynamoLLM（UIUC＋Microsoft Azure Research，HPCA 2025）https://arxiv.org/html/2408.00741v1 ；原文引句：「peak load of Coding is 2.8× and 34.6× higher than its average and valley loads」 | 本機已讀（20261023_利用率服務占比_A段 證據表第 1 列）；本輪未重讀 | Verified（學術／廠商自家 trace）；單位是請求負載，不是 token 吞吐 |
| 1.2 | 影像／影片模型服務：尖峰約美東 9 點、谷底約 20 點，「谷底可低於尖峰一半」；平日 8:30–12:30 ET 單獨一個擴縮時段；另有週末日夜共五組排程 | Runway 工程部落格，2026-07-02，https://runway.com/news/engineering/borrowing-the-night-reclaiming-idle-inference-gpus-for-research | WebFetch 摘要一次；引句「The trough can be less than half the peak」 | Analogy（影像模型、以美東為主的客群，非文字 LLM） |
| 1.3 | 平均÷尖峰節點占用 0.816（日均 226.75 節點／尖峰 278） | DeepSeek open-infra-index，2025-02-27／28 | 本機已讀原文（抽查報告 U4：三句引文逐字一致）；本輪 GitHub 原頁被權限擋住，未重讀 | Interested-party；這是「離峰已縮減節點」之後的比值，不是未縮減的負載比 |
| 1.4 | 週間與日內形狀（只有定性）：Alibaba 百煉流量「UTC 下午與傍晚最高、平日更高」；ChatGPT trace「工作時段高、夜間低、週末低」；離線推論「週末使用率明顯下降」 | ServeGen（arXiv 2505.09999v2；Alibaba；摘要一次）；BurstGPT（arXiv 2401.17644；摘要一次）；Alibaba ASI（OSDI26，見 4.3） | 摘要一次 | Verified（學術）；沒有尖谷比數字，圖內數值取不到 |
| 1.5 | 廠商自己劃的「尖峰時段」：Anthropic 平日太平洋時間 5–11 點（每週 30 小時，占 168 小時 18%），在尖峰收緊 5 小時工作階段額度，Claude Code 工程師 Thariq Shihipar 說「約 7% 用戶會撞到新上限」；Anthropic 另在 3/13–3/27 對「平日美東 8–14 點以外」的用量加倍。DeepSeek 尖峰為每週 35 小時（本機 Cap_In C17） | TechRadar 2026-03-27（摘要一次）；Yahoo 轉述 Anthropic 官方 @claudeai 貼文 2026-03-14（摘要一次）；The Register 2026-03-26 被權限擋住，未讀 | 如左 | Interested-party。「7%」是本人（工程師）說，TechRadar 註明並非 Anthropic 官方帳號正式公告；「與政治糾紛有關」是 Yahoo 文章的推測，不是 Anthropic 說的 |

分型：消費型、企業 API 型、程式代理型的分拆只有 1.1（對話 vs 程式）一組。ServeGen 只定性說 API 型「可能有批次湧入」（作者推測，非實測）。企業 API 型單獨的尖谷比、代理型的尖谷比：沒找到。

找不到的：OpenRouter「State of AI」（arXiv 2601.10088）只用週為單位彙總，無時段資料；Cloudflare Radar 查到的是 AI 爬蟲流量，不是模型服務負載，不能用。

## 2. 定價上的線索（賣方牌價，皆 Interested-party）

| 項目 | 數字 | 來源與讀法 |
|---|---|---|
| OpenAI Batch | 比同步 API 便宜 50%；完成窗口目前只能設 24 小時；有自己的排隊額度，不占標準額度 | https://developers.openai.com/api/docs/guides/batch ，快取副本擷取 2026-12-11，摘要一次；引句「50% cost discount compared to synchronous APIs」 |
| OpenAI Flex | 以 Batch 價計費；「slower response times and occasional resource unavailability」，缺容量時回 429 且不收費；GPT-6.2 Astra 與 Sol 不提供，且「測試版正在收尾、不會加到未來模型」 | https://developers.openai.com/api/docs/guides/flex-processing.md ，擷取 2026-12-08，摘要一次。Flex 對最新模型下架，可能是離峰容量不夠、或不值得另設產品，這是我的讀法，頁面沒說原因 |
| OpenAI Priority（現名 Fast mode，2026-07-30 改名） | GPT-5.6 Sol 為標準價的 2 倍；GPT-6 Astra 的 Fast「不含延遲 SLA」；流量衝高時可能降到標準速度並照標準價收費 | https://developers.openai.com/api/docs/guides/priority-processing ，擷取 2026-12-10，摘要一次 |
| Google Gemini | Priority 比標準貴 75–100%；Flex 5 折、目標 1–15 分鐘、「Best-effort（Sheddable）」；Batch 5 折、最長 24 小時；溢出的 Priority 請求降級並按標準價 | https://ai.google.dev/gemini-api/docs/generate-content/priority-inference ，擷取 2026-11-01，摘要一次；Batch 5 折另見 developers.googleblog.com 2025-07-07，摘要一次 |
| Anthropic | Batch 5 折（本機登錄 E382、E420 讀自官方頁；本輪直接抓取 platform.claude.com 批次頁被權限擋住，沒重讀）。服務層級頁（platform.claude.com/docs/en/api/service-tiers，摘要一次）：Priority Tier 需先有容量承諾、承諾期 1／3／6／12 個月、目標 99.5% 可用、超過承諾量自動退回標準層，頁面不列加價，並寫「承諾目前不再開放購買」；Batch 的定位是「可以等、或可利用你正常容量以外的產能」 | 同左 |
| DeepSeek | 離峰（UTC 平日 01–04、06–10 為尖峰，其餘離峰）半價 | 本機 E422–E424，一手牌價頁 |
| Kimi K3 | batch 為標準價的 60%（即 4 折折扣） | 本機 E426；價格表前端渲染抓不到，只有文字 |

這些折扣說明什麼：各家在願意賣出「可延後、可被甩掉」的產能時，普遍標在標準價的 4–6 成，代表賣方認為這種產能的機會成本約半價上下。它不告訴我們閒置有多少，也不證明模型商把這些產能留給自用。批次與離峰各折扣占 API token 的比例：找不到（本機 E334、E359 已三輪搜尋）。

## 3. 直接證據：有沒有用閒置或離峰推論產能跑訓練／RL／評測／合成資料

支持（挪用）：
1. DeepSeek（自揭，2025-03）：「During low-load nighttime periods, we reduce inference nodes and allocate resources to research and training.」尖峰日間全部節點服務推論。本機已讀原文（20261023 證據包第 4 列、抽查報告 U4 逐字一致），本輪被權限擋住沒重讀。Interested-party，一手，是少數明說「夜間節點轉研究與訓練」的來源，但只有 DeepSeek 一家，也只有 2025-02 一天的統計窗。
2. Anthropic 基礎設施工程師（二手）：Google Cloud Next 2026（2026-04-23，場次 BRK2-124「How Anthropic uses GKE and TPUs to scale resilient AI」，我讀到的場次頁沒列講者）。ZenML 的摘要寫「Anthropic 自訂排程器決定要驅逐哪些工作負載」，涵蓋「從推論工作移到研究工作，或反向」，依「內部需求」決定，並提到「軟切片讓排程器在工作負載類型間移動容量」。來源是 ZenML 對演講的摘要頁，非演講原文，講者未具名，我只讀一次；同站另一篇頁面則寫 Anthropic 用的是「相當靜態的容量配置，而非彈性自動擴縮」，兩篇方向不完全一致。我讀為：技術上有能力在推論與研究間搬容量，搬動比例與頻率沒有數字。Interested-party（二手轉述）。
3. Meta CFO Susan Li（Q3 2026 財報電話會議，已發表逐字稿，摘要一次，本人說）：在答 Muse 每用戶成本時，列「用離峰或閒置運算容量跑一部分工作、用較小模型、推論效率提升以提高 GPU 利用率」。本機 E499 另有原句「leveraging off-peak or spare computing capacity to run some sets of jobs using smaller models」。這是講降成本的做法，沒說是訓練或 RL，也不是模型商對外服務的產能。Interested-party。
4. Runway（2026-07-02，Analogy）：生產推論 GPU 在夜間借給研究叢集，搬一次要 20–60 分鐘，借出的節點可被搶回；研究任務是可被先占的訓練。公司是影像模型商，規模與客群不同。
5. Alibaba ASI（HKUST／Alibaba／復旦，OSDI 2026；155,410 張 GPU、81 個部門、六個月 trace；摘要讀兩次相符）：高優先使用者可把任務標成 Standby 釋出閒置預留 GPU 給低優先 spot 任務，換財務回饋；平均 90% 的 Standby GPU 小時被收割；spot 任務被收回時平均 13 秒（P95 48 秒）撤離。這是雲內部的機制，不是模型商；Standby 是否屬推論任務論文沒明說。Analogy。
6. 學術：RLBoost（NSDI 2026，UC Berkeley、Michigan、CMU、UW、Google）寫「production clusters generally have unused GPUs reserved for online workloads」，並用先占型機器跑 RL rollout，吞吐 1.51–1.97 倍、成本效率 +28–49%；摘要讀兩次相符。這是方法論文，不是某模型商的揭露。Analogy。

相反或限制：
- xAI Colossus 1（Bloomberg 2026-06-12，TNW 轉述，摘要一次）：新舊世代晶片混合、與另外兩個園區有延遲，無法用來訓練 Grok，改租給 Anthropic 做推論。這說明「晶片混雜與網路拓樸」會讓叢集只能做推論，是記者報導，不是 Musk 說的；Musk 唯一被引的是「算力太緊時可能要收回」。
- 搬動成本：Alibaba Aegaeon（SOSP 2025，摘要讀一次）：13B 模型未優化的擴縮要數十秒、初始化最長 26.9 秒，優化後切換多半在 1 秒內；PlexRL（2605.20863，摘要一次）：RL 權重同步 7.6–9.8 秒、優化器狀態載入 19 秒。換言之 rollout 型任務（無狀態）搬動成本是秒到分鐘級；預訓練型任務才需要穩定的大型同構叢集。
- 「訓練與推論叢集分開」的明確聲明（OpenAI、Anthropic、Google 說「不能混用」及理由）：沒找到。我只找到 Tom's Hardware／TNW 對 xAI 的報導這一個方向的例子。
- 未取得：OpenAI 對「閒置推論產能是否挪給研究」的任何說法。Epoch 的 OpenAI 算力分配文章只談研發與最終訓練支出，不談閒置。

## 4. 利用率的直接揭露（訓練與推論分開）

| # | 數字 | 來源 | 口徑與可用度 |
|---|---|---|---|
| 4.1 | Aegaeon：長尾模型專屬實例的 GPU 利用率 13.3–33.9%，優化後 48.1%；94.1% 的模型（779 個）只收 1.35% 的請求，GPU 由 1,192 張 H20 降到 213 張（−82%） | SOSP 2025 PDF，摘要一次；本機證據包也讀過 | Verified（廠商自家量測）；長尾低流量模型，不代表主流模型 |
| 4.2 | Alibaba ASI：GPU 分配率 68%（只算高優先）→ 93%（加上 spot）；線上推論 SM 利用率中位數 6%、顯存利用率中位數 30%；Standby 預留量在午夜最高、約 1 萬 GPU 小時 | OSDI 2026，摘要兩次相符 | SM 利用率不是 token 吞吐÷產能，口徑不同，不可直接換算；用途只是「閒置確實大量存在」的旁證 |
| 4.3 | Google 訓練側：68% 模型 FLOPs 利用率、最高 97% goodput（預訓練） | ZenML 對 Anthropic／Google 演講的摘要 | 預訓練側，不是推論；二手摘要 |
| 4.4 | 一個 co-located RL 的小型實驗：叢集空轉「40–60% 的生命週期」、工作時間占用從約 40% 提到 70% | Google Cloud 部落格（llm-d co-operative time slicing，摘要一次）；作者是廠商，標明「初始基準測試」 | RL 叢集，不是推論機隊，Interested-party |
| 4.5 | 企業 K8s 叢集 GPU 平均利用率 5% | Cast AI 2026（本機已讀，不採用） | 口徑差太大，維持不採用 |

OpenAI、Anthropic、Google 的 token 吞吐÷容量實測：找不到。結論與本機既有判斷一致：現行 AL_UtilActual 0.41（0.30–0.65）沒有任何來源直接支持，也沒被推翻。

## 5. 預留產能與不可用比例
- 為尖峰預留的餘裕：沒找到公開數字。本機現值是 Assumed：OpenAI 模型閒置保留 0.10、訓練最低占比 0.30（Inputs INP_232／233，無區間）；Anthropic 模型 0.10（0.05–0.2）、0.30（0.2–0.4），標 Analogy，區間是模型端自己補的。Runway 提到排隊理論「95% 利用率時等待約為服務時間的 20 倍」，說明服務端不會跑到滿載，但沒給它自己的預留百分比。
- 故障、維護、換版造成的不可用比例：沒找到推論側數字。Anthropic Priority Tier 的「99.5% 可用」是服務層級目標（Interested-party），不是硬體不可用比例。Llama 3 論文的訓練中斷數據我這輪只抓到摘要頁，未核實，不引用。

## 6. 結論與一 GW 的時段拆法

證據強度（有效獨立路徑）：
- 「離峰時有閒置、尖谷比大」：獨立路徑約 4 條（Azure trace、Runway、Alibaba ASI、DeepSeek 縮減節點），其中只有 Azure trace 是文字 LLM 的請求負載，且年代是 2023 前後。這條可信度中等。
- 「模型商實際把閒置挪去內部非即時工作」：獨立路徑 1 條 Interested-party 一手（DeepSeek）＋1 條二手（Anthropic 演講摘要）＋Meta 的泛泛說法（不一定是訓練）。對 OpenAI 與 Anthropic 本身，沒有量化揭露。這條不能當點值用。
- 區間內可說的邊界：技術上 RL rollout 這類無狀態、可先占的工作適合搬（搬動成本是秒到分鐘）；預訓練不適合用零散離峰窗口。Flex 對最新模型下架，反而提示離峰容量對外賣不如留著自用或根本不夠，但這是推論，頁面沒說。

按時段拆一 GW（以服務側已建好的容量為 1；以下是 Derived，算式與輸入列在表內，不是新量測）：

| 項目 | 數字或區間 | 算式與輸入 | 缺什麼 |
|---|---|---|---|
| 預留餘裕 h | 0.05–0.20，基準 0.10 | 本機 Assumed／Analogy，無外部來源 | 公開的服務端餘裕：沒找到 |
| 尖峰服務 | 0.80–0.95（容量扣餘裕）| 1 − h | 同上 |
| 時間平均服務負載 | 0.29–0.56 | a×(1−h)，a＝平均÷尖峰：程式 0.36、對話 0.59（DynamoLLM）；h 取 0.05–0.20 | a 缺 2026 年代理式與批次流量、缺全球多時區混合的 a；實際值可能更平（時區互補）或更陡 |
| 離峰閒置（時間平均，理論可回收） | 0.31–0.61，中間約 0.4–0.6 | (1−h)×(1−a)：最低＝h 0.20、a 0.59；最高＝h 0.05、a 0.36 | 同上；與本機純利用率區間 0.30–0.65 對照，閒置 0.35–0.70，兩種算法大致吻合，但都出自同一組 Azure 類比，不算獨立 |
| 實際被挪用做訓練／RL／評測 | 找不到 | 若假設可回收部分的 X% 被用：Alibaba spot 收割率 90% 是雲內的上限旁證，不是模型商數據 | 缺 OpenAI／Anthropic 的挪用比例；最缺 |
| 不可用（故障、維護、換版） | 找不到 | — | 推論側公開數字：沒找到 |

停損與穩健性：把可回收的 0.31–0.61 乘上任何 0.3–0.9 的挪用率，結果跨一倍以上，對「訓練最低占比 0.3、閒置保留 0.1」的決定很可能翻不了方向，但我沒有做決策敏感度，因為不改值。

最划算的補證方法（原則二：先便宜）：
1. 首選（便宜、中等強度）：用公開的時區流量分布（ChatGPT／Claude 的網站流量按時段、或 OpenRouter 的時段資料，若取得）加權算全球混合的 a，補上現行只靠 Azure 單區 trace 的缺口。成本低，直接收斂最大的不確定項（a）。
2. 次佳：從 OpenAI／Anthropic 的公開算力分配報導（如 The Information 的推論 vs 訓練支出）反推：若「訓練支出」中有一塊其實用的是服務機隊閒置時段，支出比不會顯示；因此這條只能做上下限檢查，強度弱，成本低。
3. 第三：持續追蹤上述 Anthropic 演講的原始影片或逐字稿（Google Cloud Next 2026 BRK2-124），直接確認「驅逐推論去跑研究」的實際比例與頻率；成本中等，若講者自揭比例，是整題最直接的證據，但很可能只談機制不談比例。
不建議：為 h（預留餘裕）或不可用比例單獨花工夫，公開資料極不可能有，且對結論的影響小於 a 與挪用率。

觸發重判條件（事先寫定）：任何模型商揭露「離峰推論產能被用於訓練／RL／評測的占比」，或 OpenAI／Anthropic 平日尖峰與離峰的 token 量比。

## 7. 沒做到、無法核對的事
- 被權限擋住、未讀：platform.claude.com 與 docs.anthropic.com 的批次頁、DeepSeek GitHub 原文（兩種網址）、The Register（轉到 tollbit 後被擋）。DeepSeek 與 Anthropic Batch 的內容靠本機已讀記錄與搜尋摘要，不是本輪重讀。
- DynamoLLM（1.1）與 Aegaeon 的數字沿用本機證據包，本輪只重讀了 Aegaeon，沒重讀 DynamoLLM。
- Llama 3 的故障／有效訓練時間：只抓到摘要頁，未核實，未引用。
- Anthropic 演講只有 ZenML 的第三方摘要，講者與原話無法核對。
- Splitwise 內文的 diurnal 數字、OpenRouter 時段資料、Cloudflare 的模型服務流量：找不到（不等於不存在）。
- 所有 WebFetch 內容都是快取副本，且多半只讀一次摘要，無逐字全文核對。

本機資料來源（本輪直接讀取）：Tokenomics v22.6 的 Alloc_In C24:E24（0.41／0.30／0.65，Assumed）、Interface C48（IF_Util 0.6）與 C354（IF_UtilActual）、Serving C17／C18／C28（0.6／1.0／0.85）、Cap_In C16–C18（尖峰口徑 2、尖峰 35 小時、離峰價 0.5）、Cap_In C28:E28（服務占機隊 0.41，0.3–0.6）、DB_Evidence E222、E334、E352、E382、E420、E424、E426、E499；OpenAI v0.6.7 與 Anthropic v0.2.5 的 Inputs；`Tokenomics/docs/evidence/20261023_利用率服務占比_A段/利用率證據_原稿.md`。
