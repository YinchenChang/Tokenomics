# v22.6 (= 工作單 docs/workorders/20261212_v22.6修補版_OpenAI營收證據登錄.md; branch claude/v22-6-openai-evidence).
# Module name v22600 (= v22.6.00): same five-digit rule as v22500／v22400／v22300.
# Andy's instruction (2026-12-12 08:25「…若沒有太大的問題，請更新我們的個股模型以及 Tokenomics」): register the evidence of OpenAI's 2026 Q3 actuals, the November
# revenue shortfall against OpenAI's internal target (WSJ 2026-12-11) and GPT-6.3 Astra. EVIDENCE ONLY.
#
# PATCH VERSION: only DB_Evidence rows E583–E586, one Decisions row (SL76-01) and version strings are added. No model value, formula, defined name, blue input or
# SRC value changes (all IF_／IFW_／IFC_／L1_ names stay cell-for-cell identical to v22.5). Idempotent: rows already present are skipped, and the base-workbook
# guards (the "Tokenomics 當時值" figures below were read from the LibreOffice-recalculated v22.5 workbook) run only when a row is actually added.
from common import put, F_CALC

import v22500

VERSION = "20261212_Tokenomics_v22.6"      # single source of the version string: README!B5 and README!A1 (finish.readme); Load_Bearing!C3
DATE = "2026-12-12"
DASH = "—"
V = "v22.6"
WO = "v22.6 工作單：docs/workorders/20261212_v22.6修補版_OpenAI營收證據登錄.md（chat 端派工；分支 claude/v22-6-openai-evidence）"
EVD = "docs/evidence/20261212_OpenAI_Q4營收落後內部目標/README.md"
DEC_ID = "SL76-01"
DEC_BY = "Andy 2026-12-12 08:25「…若沒有太大的問題，請更新我們的個股模型以及 Tokenomics」"
TAIL = f"｜{WO}｜{V} 新增列"

# ---- values read from the LibreOffice-recalculated v22.5 workbook (model/archive/20261206_Tokenomics_v22.5.xlsx) ----
CUR = {"L1_M": 1.68717434481552, "L1_M_Lo": 1.01766071592047, "L1_M_Hi": 2.00351953446843, "L1_M_2026Q1": 1.49767886331521,
       "L1_M_FY2026": 1.79833455689992, "L1_M_Sub": 6.7811430397393, "L1_RevGW_PQ_VR200_FY": 55.160410315521}
# constant (non-formula) input cells that are guarded in the base workbook: (sheet, cell, value)
GUARD = [("Cap_In", "F185", 36), ("Cap_In", "F186", 1), ("Cap_In", "C226", -0.09), ("Cap_In", "D226", -0.2), ("Cap_In", "E226", 0.05),
         ("Cap_In", "C31", 0.4), ("Cap_In", "D31", 0.3), ("Cap_In", "E31", 0.15), ("Cap_In", "F31", 0.15)]
SRC_GUARD = [("SRC_Demand", "SRC_DEM_042", 6.7), ("SRC_Demand", "SRC_DEM_069", 5.7), ("SRC_Demand", "SRC_DEM_062", 50),
             ("SRC_Price", "SRC_PRC_093", 8), ("SRC_Price", "SRC_PRC_094", 0.4), ("SRC_Price", "SRC_PRC_095", 40), ("SRC_Cap", "SRC_CAP_042", 62)]

# FY2026 derived from the new evidence (evidence README §2): Q1 5.7 + Q2 6.7 + Q3 10 + Q4 about 12.5 (all revenue including advertising)
FY_DERIVED, FY_LO, FY_HI = 34.9, 34.4, 35.3
RULE = 0.05


def _guards(wb):
    for sh, ref, want in GUARD:
        got = wb[sh][ref].value
        assert isinstance(got, (int, float)) and abs(got - want) < 1e-12, (sh, ref, got, want)
    for sh, sid, want in SRC_GUARD:
        ws = wb[sh]
        r = next(r for r in range(5, ws.max_row + 1) if ws.cell(r, 1).value == sid)
        assert abs(float(ws.cell(r, 3).value) - want) < 1e-12, (sid, ws.cell(r, 3).value)
    assert str(wb["Cap_In"]["A187"].value).startswith("m 分子營收＝營收 − 廣告"), wb["Cap_In"]["A187"].value
    assert wb["Cap_In"]["F187"].value == "=F185-F186", wb["Cap_In"]["F187"].value


def _fy_check():
    """E584 rule (work order): FY2026 value on the same basis (incl. advertising) vs the derived 34.9; within 5% -> only list side by side, else 待判定."""
    total, ads = 36.0, 1.0                       # Cap_In F185, F186 (guarded)
    m_num = total - ads                          # Cap_In F187 (excludes advertising)
    d_total = total / FY_DERIVED - 1
    d_m = m_num / FY_DERIVED - 1
    d_m_vs_ex_ads = m_num / (FY_DERIVED - ads) - 1
    ok = abs(d_total) <= RULE
    return total, ads, m_num, d_total, d_m, d_m_vs_ex_ads, ok


def _ev(eid, claim, src, tag, param, then, new, verdict, note, status, sids, affected, grade, stance, d15):
    return [eid, DATE, claim, src, tag, param, then, new, verdict, V, note + TAIL, status, sids, DASH, affected, grade, stance, d15]


def _rows():
    total, ads, m_num, d_total, d_m, d_m_ex, ok = _fy_check()
    pct = lambda x: f"{x * 100:+.1f}%"
    cur_m = CUR["L1_M"]
    e583 = _ev("E583",
        "OpenAI 2026 Q3 營收 100 億美元（較 Q2 增近 50%）；企業業務季增一倍（為 Q2 的 2 倍）；營收企業與消費各半；消費端季增 20%；訂閱數逾 1 億（週活 12 億）",
        f"財務長 Friar 受訪，Yahoo Finance 2026-11-10 https://finance.yahoo.com/technology/article/openai-cfo-q3-was-a-blockbuster-quarter-revenue-jumped-50-225023234.html（搜尋結果逐字摘錄）；Dataconomy 2026-11-11、NewsLantern 2026-11-10 一致；證據檔 {EVD} A1、A2；WSJ 原文在付費牆後未讀",
        "Interested-party（管理層口述經媒體；搜尋結果逐字摘錄，非官方頁）",
        "Cap_In 第 187–223 列 2026 欄（L1_M_2026Q1／Q2／FY2026 的分子與分母）；SRC_DEM_042（Q2 6.7）、SRC_DEM_069（Q1 5.7）",
        f"主口徑 L1_M＝2026 Q2 年化 {cur_m:.4f}（區間 {CUR['L1_M_Lo']:.4f}–{CUR['L1_M_Hi']:.4f}；分子＝Cap_In 第 187 列 E 欄 m 分子營收 26.3 $B/年＝Q2 季營收 6.7×4 − 廣告 0.5）；"
        f"現有 m 欄只有 2025 年度、2026 Q1 年化（L1_M_2026Q1 {CUR['L1_M_2026Q1']:.4f}）、2026 Q2 年化、FY2026 預測（L1_M_FY2026 {CUR['L1_M_FY2026']:.4f}），無 Q3 欄",
        "Q3 季營收 10 $B（年化 40；較 Q2 的 6.7 增 49%）；企業 Q3 季增一倍（為 Q2 的 2 倍）、企業與消費各 50%、消費端季增 20%；訂閱 >1 億；週活 12 億",
        "只並列",
        "Q3 的分子（季營收 10）已有，Q3 付費 token（分母）未揭露；新增 L1_M_2026Q3 屬機制新增（新欄、新具名範圍），列下一個次版待辦，不在修補版做。"
        "10 是否含廣告、是否為 OpenAI 自身營收口徑，來源未寫；所有數字為管理層口述，利害關係方。受影響 IF_／L1_：—",
        "已處理", "SRC_DEM_042；SRC_DEM_069", DASH, 2, "利害關係方", "只並列（不改值）｜新欄 L1_M_2026Q3 列下一個次版待辦｜v22.6 新增列")
    if ok:
        verdict, status = "只並列（現值在推得區間附近，不改值）", "已處理"
    else:
        verdict, status = f"待判定（差 {abs(d_total) * 100:.1f}%）", "待判定"
    e584 = _ev("E584",
        "11 月底年化營收約 500 億美元，與 9 月底大致相同，比內部 Q4 目標低近 20%；11 月營收較 10 月合計 +3%、企業 +1%、消費 +6%",
        f"WSJ 2026-12-03 經 CNBC 2026-12-04 https://www.cnbc.com/2026/12/04/openai-revenue-target-wsj.html；WSJ 2026-12-11（內部文件）經 Investing.com 2026-12-12 "
        f"https://uk.investing.com/news/company-news/openai-misses-revenue-targets-as-new-ai-model-disappoints--wsj-5033258（皆搜尋結果逐字摘錄）；證據檔 {EVD} A3、A4；WSJ 原文未讀",
        "Interested-party（外流內部文件經媒體；公司未證實也未否認）",
        "Cap_In 第 187 列 FY2026 營收假設（L1_M_FY2026、L1_RevGW_PQ_VR200_FY）；SRC_DEM_062（2026-10 年化 50）",
        f"Cap_In 第 187 列 F 欄（FY2026 m 分子營收，Assumed）＝{m_num:g} $B/年（＝第 185 列 F 欄營收 {total:g} − 第 186 列 F 欄廣告 {ads:g}；已排除廣告）；"
        f"換成含廣告的總營收同口徑＝第 185 列 F 欄 {total:g} $B/年；L1_M_FY2026＝{CUR['L1_M_FY2026']:.4f}；L1_RevGW_PQ_VR200_FY＝{CUR['L1_RevGW_PQ_VR200_FY']:.2f} $B/GW/年；SRC_DEM_062（2026-10 年化）＝50",
        f"FY2026 推得約 {FY_DERIVED}（{FY_LO}–{FY_HI}）$B＝Q1 5.7＋Q2 6.7＋Q3 10＋Q4 約 12.5（11 月＝50 ÷ 12；10 月＝11 月 ÷ 1.03；12 月假設月增 0–6%）；Derived。區間的三個來源：Q3 取 9.9–10.05、11 月底年化取 49–51、12 月月增假設 0–6%，三者同向組合得 34.4–35.3；只動 12 月月增（0–6%）時為 34.8–35.0。口徑視為含廣告（Q3 與年化營收是否含廣告，來源未寫）",
        verdict,
        f"5% 規則（工作單）：口徑換算——推得值由 Q1 5.7、Q2 6.7（SRC_DEM_069、042，OpenAI 季營收，含廣告）加 Q3 10 與 Q4 推估合成，視為含廣告的總營收（Q3 與年化營收的口徑是否含廣告，來源未寫）；"
        f"Cap_In 第 187 列＝第 185 列營收 − 第 186 列廣告（列標籤只寫「− 廣告」），F 欄 {m_num:g}＝{total:g} − {ads:g}。同口徑比較：含廣告 {total:g} 對 {FY_DERIVED}＝({total:g} − {FY_DERIVED}) ÷ {FY_DERIVED}＝{pct(d_total)}（≤ 5%）；"
        f"{total:g} 高於推得區間上緣 {FY_HI} 約 {(total / FY_HI - 1) * 100:.1f}%。對照：第 187 列原值 {m_num:g} 對推得值 {FY_DERIVED}＝{pct(d_m)}；把推得值也扣廣告 {ads:g}（{FY_DERIVED - ads:.1f}）對 {m_num:g}＝{pct(d_m_ex)}。"
        f"三種比法皆在 5% 內，{'判定「只並列」，不改值' if ok else '但依同口徑讀數超過 5%，判待判定'}。"
        "(1) 「年化營收約 500 億」是年化（現有訂閱營收＋近期用量推估一整年），不是已認列營收；(2) 落後的是 OpenAI 內部 Q4 目標，不是本模型的假設；"
        "(3) 推得 Q4 約 12.5 取 12 月月增 1.03 倍的中間情境，其餘為證據檔區間，非公司揭露。受影響 IF_／L1_：—",
        status, "SRC_DEM_062", DASH, 2, "利害關係方", ("只並列（不改值）" if ok else "待判定（不改值）") + "｜v22.6 新增列")
    e585 = _ev("E585",
        "企業產品落後內部季度營收目標 42%；廣告低於季度目標近 20%；GitHub、Jane Street、OpenRouter 在 GPT-6.2 Astra 發布近兩週的支出比前代同階段少 95%（約占該型號營收缺口一半）；"
        "報導稱先前降價也拖累營收成長；OpenRouter 資料顯示 Gemini 4 Neon 上市後 OpenAI 份額流失",
        f"WSJ 2026-12-11（內部文件）經 Investing.com 2026-12-12；Bloomberg 2026-12-11 https://www.bloomberg.com/news/articles/2026-12-11/openai-misses-product-revenue-goal-by-42-wsj-says（42% 為搜尋結果逐字摘錄＝2；廣告 20% 為摘要工具一次讀數＝3，Andy 轉述一致）；證據檔 {EVD} A5–A7；WSJ 原文未讀",
        "Interested-party（外流內部文件經媒體；公司未證實）；廣告 20% 一項來源等級 3",
        "Cap_In 付費組合 Astra 占比（IF_MixPaid_Astra，Assumed）；L 的 g（Cap_In C226；每月追蹤）；Cap_In F 節前緣比較（Astra 層級前緣＝Gemini 4 Neon）",
        "IF_MixPaid_Astra＝0.15（Cap_In 第 31 列 E 欄，Assumed；付費 token 組合 Luna 0.40／Sol 0.30／Astra 0.15／Terra 0.15）；g（Cap_In C226）＝−0.09（低 −0.20、高 +0.05）",
        "無可直接對應的數值（−95% 是三家客戶在單一型號的支出，不是占比）；42%、約 20% 為對內部季度目標的落後幅度",
        "只並列",
        "(1) 42% 是單一產品（企業產品）對季度目標的進度落後（季度尚有一個月），不是整個企業端，也不是對本模型的落差；"
        "(2) −95% 只指 GPT-6.2 Astra 這個型號、三家客戶，客戶可能留在舊型號或其他層級，不足以推出 Astra 占比，不改 IF_MixPaid_Astra；"
        "(3)「降價後營收成長放慢」是報導的歸因，方向與「降價不會被用量完全補回」（L < 1）一致，不作為改 g 的依據；v22.2 已記 GPT-6.2 Astra 牌價比 GPT-6 Astra 低 20%、Astra 前緣為 Gemini 4 Neon，本列是需求面的對應觀察。"
        "廣告 20% 一項為 3 級（摘要工具一次讀數）；OpenRouter 份額流失一項部分為摘要工具讀數（等級 3）；不單獨作為依據。受影響 IF_／L1_：—",
        "已處理", DASH, DASH, 2, "利害關係方", "只並列（不改值）｜v22.6 新增列")
    e586 = _ev("E586",
        "GPT-6.3 Astra 2026-12-11 上市：API 牌價 8.00／0.40／40.00（輸入／快取輸入／輸出，$/M），與 GPT-6.2 Astra 相同；ChatGPT 付費方案（Plus、Pro、Business 等）的 Astra 用量上限為 GPT-6.2 Astra 的 3 倍、不加價；API 速度快 25%",
        f"OpenRouter 模型頁 https://openrouter.ai/openai/gpt-6.3-astra；LiteLLM https://models.litellm.ai/models/gpt-6.3-astra；Stock Analysis https://stockanalysis.com/news/openai-launches-gpt-6-3-astra（皆搜尋結果逐字摘錄，多家一致）；OpenAI 官方頁未讀；證據檔 {EVD} A8",
        "Interested-party（公司公告經轉述）",
        "SRC_Price 的 Astra 層級牌價三列（SRC_PRC_093／094／095；Cap_In 第 6–8 列 E 欄）；SRC_Cap Astra 能力指數（SRC_CAP_042）；L1_M_Sub",
        f"8.00／0.40／40.00（GPT-6.2 Astra；SRC_PRC_093／094／095）；Astra 能力指數 62（SRC_CAP_042，AA Intelligence Index v5.0.2，GPT-6.2 Astra）；L1_M_Sub＝{CUR['L1_M_Sub']:.4f}（2026 Q2 消費訂閱路線 m）",
        "8.00／0.40／40.00（GPT-6.3 Astra）；用量上限 3 倍（不加價）；API 速度 +25%",
        "只並列（牌價相同，不改值）",
        "(1) Astra 層級的型號名稱與能力指數是否換成 GPT-6.3，等 Artificial Analysis 評分與 OpenAI 官方定價頁逐字讀取，於下次月度處理；"
        "(2) 訂閱不加價而用量上限 3 倍：若實際用量上升，消費訂閱路線每 token 實收單價（m_Sub）下降，方向性、未量化；"
        "(3) 速度快 25% 是公司說法，與 TK 吞吐無直接對應，不採用。受影響 IF_／L1_：—",
        "已處理", "SRC_PRC_093–095", DASH, 2, "利害關係方", "只並列（不改值）｜v22.6 新增列")
    return [e583, e584, e585, e586]


def evidence_append(wb):
    ws = wb["DB_Evidence"]
    have = {ws.cell(r, 1).value for r in range(5, ws.max_row + 1)}
    new = [row for row in _rows() if row[0] not in have]
    if not new:
        return 0
    assert "E582" in have and "E583" not in have, "E583–E586 must follow E582"
    _guards(wb)
    n = 0
    for row in new:
        r = max(rr for rr in range(5, ws.max_row + 1) if ws.cell(rr, 1).value not in (None, "")) + 1
        for i, v in enumerate(row):
            put(ws, f"{chr(65 + i)}{r}", v, F_CALC, wrap=i in (2, 3, 4, 5, 6, 7, 8, 10, 14, 17))
        n += 1
    return n


def _decisions():
    total, ads, m_num, d_total, d_m, d_m_ex, ok = _fy_check()
    return [[DEC_ID, V, "v22.6：OpenAI 2026 Q3 實績、11 月營收落後內部目標、GPT-6.3 Astra——只登錄證據（不動任何模型值）",
             "依據：" + DEC_BY + "。chat 端判定：報導的落差是對 OpenAI 內部目標，不是對本模型；FY2026 營收推得值約 34.9（34.4–35.3），"
             f"與現行假設相近（含廣告同口徑 {total:g}，差 {d_total * 100:+.1f}%，在 5% 內）；GPT-6.3 Astra 牌價 8.00／0.40／40.00 不變。"
             "處置：E583–E586 只並列，不改任何值；全部 IF_／IFW_／IFC_／L1_ 名稱與 SRC 值欄、藍字輸入與 v22.5 相同。"
             "待辦（下一個次版）：新增 L1_M_2026Q3（需 Q3 付費 token 假設）；月度：Astra 層級換 GPT-6.3 的型號名與能力指數（等 AA 評分與 OpenAI 官方定價頁逐字讀取）。"
             "限制：WSJ 原文在付費牆後未讀，全部來源等級 2（廣告 20% 一項為 3）、立場利害關係方，沒有等級 1。",
             DATE, DEC_BY, "v22.6 已建", "DB_Evidence E583–E586；README；Load_Bearing!C3", WO, "否"]]


def decisions_append(wb):
    import v1410
    ws = wb["Decisions"]
    have = {ws.cell(r, 1).value for r in range(5, ws.max_row + 1)}
    return v1410.decisions_append(wb, [x for x in _decisions() if x[0] not in have])


def apply(wb, append_text):
    return {"evidence": evidence_append(wb), "decisions": decisions_append(wb)}


# ================================================================== Load_Bearing!C3, README
def load_bearing_date(wb):
    ws = wb["Load_Bearing"]
    assert str(ws["A3"].value).startswith("建置日"), ws["A3"].value
    d = VERSION.split("_", 1)[0]
    put(ws, "C3", f"{d[:4]}-{d[4:6]}-{d[6:]}", F_CALC)


_prev = v22500.README_VERSION.split("_Tokenomics_", 1)[1]
README_VERSION = (VERSION + "（修補版，底版 v22.5：" + WO + "——v22.6：只新增 DB_Evidence E583–E586（OpenAI 2026 Q3 實績、11 月營收落後內部目標、內部目標落差細項、GPT-6.3 Astra）與 Decisions SL76-01，"
                  "全部只並列、不改任何模型數值、公式、具名範圍、藍字輸入與 SRC 值欄；待辦：L1_M_2026Q3 列下一個次版。）以下為 " + _prev)
README_TITLE = V + v22500.README_TITLE[len(v22500.V):]
