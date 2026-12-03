# 證據：AA Intelligence Index v5.0.2 全表與 Gemini 4 四款（2026-12-03 讀）

讀取者：chat 端（AI供應鏈 專案，L0 線），2026-12-03 18:10–19:00（台北），以 WebFetch 逐頁讀 artificialanalysis.ai 各模型頁與排行榜頁、Google 官方定價頁。
限制：WebFetch 由小模型摘頁，非逐字原文；因此承重數字都取兩次讀數（模型頁＋排行榜頁或另一模型頁），只有一次讀數者在表內標明。

## 1. 能力指數（AA Intelligence Index **v5.0.2**；取各模型頁列出的最高推理設定）

| 模型 | v5.0.2 | 設定 | 舊值（TK v22.0） | 模型頁網址（artificialanalysis.ai/models/…） | 讀數 | 備註 |
|---|---|---|---|---|---|---|
| GPT-6 Luna | 28 | Max | 37（v4.3.2） | gpt-6-luna | 模型頁＋排行榜 | |
| GPT-6.1 Sol | 55 | Max | 48（v4.3.2；可能是 GPT-6 Sol 分數，E564） | gpt-6-1-sol | 模型頁 | 頁面標 deprecated（已由 GPT-6.2 Sol 57 取代） |
| GPT-6 Astra | 57 | Max | 53（v4.3） | gpt-6-astra | 模型頁 | 頁面標 deprecated（已由 GPT-6.2 Astra 62 取代） |
| GPT-6.1 Terra | 51 | Max | 空白（J7 (b)；SRC_CAP_022 v5.0.1＝51） | gpt-6-1-terra | 模型頁＋排行榜 | |
| Claude Fable 5.1 | 50 | Xhigh（Max＝49） | 53（v4.3） | claude-fable-5-1 | 模型頁 | deprecated；取最高設定 |
| Claude Opus 5 | 44 | Max | 51（v4.3） | claude-opus-5 | 模型頁 | deprecated |
| Claude Opus 5.5 | 59 | Max | 空白 | claude-opus-5-5 | 模型頁＋排行榜 | AA 列價 4／20 |
| DeepSeek V4.1-Flash | 32 | Max（**1017 版**） | 39（v4.3.2） | deepseek-v4-1-flash | 模型頁（原版 N/A、deprecated；連結卡 1017 版 32）＋排行榜（V4.1 Flash 1017 Max 32） | **原版在 v5 無分數；32 是 1017 快照的分數（同產品線現行快照）→ 判斷題 J-B** |
| DeepSeek V4-Pro-0813 | 23 | Max | 36（v4.3，寫死） | deepseek-v4-pro | 模型頁＋排行榜 | |
| GLM-5.3 | 32 | Max | 45（v4.3.2） | glm-5-3 | 模型頁＋排行榜 | |
| GLM-5.3-Flash | 28 | Max | 42（v4.3） | glm-5-3-flash | 模型頁＋排行榜 | |
| Qwen3.8-Max | 34 | Xhigh（預設） | 40（v4.3，寫死） | qwen3-8-max | 模型頁 | deprecated |
| Kimi K3 | 未取得 | 只有 Low＝17 | 空白 | kimi-k3 | 模型頁 | Max 未列 → 維持空白（不拿 Low 分數代替） |
| MiniMax M3 | 19 | （單一設定） | 空白 | minimax-m3 | 模型頁＋排行榜 | |
| **Gemini 4 Argon** | 51 | High（Medium 48） | — | gemini-4-argon | 模型頁＋排行榜 | 9-30 發布 |
| **Gemini 4 Carbon** | 60 | High（Medium 58、Low 54） | — | gemini-4-carbon | 模型頁＋排行榜 | 11-10 GA |
| **Gemini 4 Neon** | 62 | Xhigh（High 60、Medium 55、Low 44） | — | gemini-4-neon | 模型頁＋排行榜 | 11-18 發布 |
| **Gemini 4 Hydrogen** | 54 | Xhigh（High 51、Medium 41、Low 27） | — | gemini-4-hydrogen | 模型頁＋排行榜 | 11-12 GA |

只登錄、不進候選表（J1／J2 未定）：GPT-6.2 Astra Max 62、GPT-6.2 Sol Max 57、Claude Fable 5.2 Max 65（排行榜＋gpt-6-astra 頁）。

**重點：v5 與 v4.3 不是同一把尺。** 同一模型換版後下降 9–14 分（Luna 37 → 28、GLM-5.3 45 → 32、DeepSeek V4 Pro 36 → 23），GPT-6 Astra 反而 53 → 57。兩版不可混比，所以必須整表換版。

## 2. 牌價（美元／百萬 token；新鮮輸入／快取輸入／輸出）

| 模型 | 牌價 | 等級 | 來源 |
|---|---|---|---|
| Gemini 4 Argon | 4.00／0.20／20.00（12-01 起；至 11-30 為 2／0.10／10） | 1（官方頁，12-01 與 12-03 兩次讀） | aistudio.google.com/docs/pricing |
| Gemini 4 Carbon | 4.00／0.20／20.00（12-01 起；至 11-30 為 2／10） | 2 | AA 模型頁（4／20，快取折扣 95% → 0.20 為推導）；oodaloop、aihypedia 等二手一致。**官方定價頁 12-03 只讀到 Argon，待複核** |
| Gemini 4 Neon | 3.00／0.15／15.00 | 2 | AA 模型頁（3／15，快取折扣 95%）；marktechpost 11-18、4geeks（稱 11-30 查官方頁）等多個二手明列 0.15。官方頁待複核 |
| Gemini 4 Hydrogen | 1.50／0.075／7.50 | 2 | AA 模型頁（1.50／7.50，快取折扣 95% → 0.075 為推導）；oodaloop、aiagentskit 等二手一致。官方頁待複核 |

## 3. 每任務成本（AA，跑完指數的每任務美元；Block 5 對照，不進基準）

| 模型（設定） | 每任務成本 | 跑完指數的輸出 token | 讀數 |
|---|---|---|---|
| Gemini 4 Neon（Xhigh） | 6.44 | 283M（High 123M） | 模型頁＋排行榜 |
| Gemini 4 Carbon（High） | 7.76 | 205M | 模型頁＋排行榜 |
| Gemini 4 Hydrogen（Xhigh） | 3.16 | 304M（High 110M） | 模型頁＋排行榜 |
| Gemini 4 Argon（High） | 7.06 | 113M（12-01 讀） | 模型頁＋排行榜 |
| GPT-6.2 Astra（Max） | 4.00 | 未讀 | 排行榜（一次讀數） |
| GPT-6.2 Sol（Max） | 1.01 | 未讀 | 排行榜（一次讀數） |
| GPT-6.1 Terra（Max） | 0.96 | 未讀 | 排行榜（一次讀數） |
| GPT-6 Luna（Max） | 0.15 | 未讀 | 排行榜（一次讀數） |
| Claude Opus 5.5（Max） | 10.04 | 未讀 | 排行榜（一次讀數） |

**最強反方證據：** 以每 token 混合牌價比，Neon（約 2.94）是 GPT-6 Astra（約 10.04）的 0.29 倍；但以每任務成本比，Neon Xhigh 6.44 高於 GPT-6.2 Astra Max 4.00（Neon 用的輸出 token 多）。TK 前緣是「同能力下每 token 牌價最低者」，不是每任務成本最低者；兩種比法結論相反，判讀時必須並列。

## 4. 沒讀到的
- 官方定價頁上 Carbon、Neon、Hydrogen 三款的列（頁面本次只回傳 Argon 與 3.8 Flash）。
- GPT-6 Astra、GPT-6.1 Sol 的每任務成本（已 deprecated，排行榜未列）。
- Kimi K3 的 Max 分數。
