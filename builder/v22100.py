# v22.1 (= 工作單 docs/workorders/20261203_v22.1_AA_v5換版與Gemini4四列.md; branch claude/v22-1-aa-v5-gemini4).
# Module name v22100 (= v22.1.00): same five-digit rule as v22000／v21120.
# Andy's instruction (2026-12-03 18:07): confirm whether Gemini's new models (Hydrogen, Neon, Carbon) are in Tokenomics; if not, build them in.
# Standing decision (2026-11-16 20:18, handover 1.7): non-OpenAI models enter Cap_In F only as frontier candidates, no tier of their own.
#
# MINOR version (SRC Active values change): no contract name is added or removed; the Astra-tier frontier moves (work order section 3).
#   A1  Cap_In F section: the capability index of the 14 existing rows switches to Artificial Analysis Intelligence Index v5.0.2 through new
#       SRC_CAP_024–040 records (formula map: Cap_In I column); J column (index version) -> v5.0.2 (old-value guards); M column text; Kimi K3 stays blank.
#       Superseded (old values kept in place): SRC_CAP_001／002／003／005／006／007／008／009／010／011 and SRC_CAP_022.
#   A2  Cap_In F2 section (below the R section; nothing above moves): four Google candidates, prices SRC_PRC_078–092 (Argon promo prices Alt, not linked),
#       names B4_Mkt2Model … B4_Mkt2China (1×4 columns).
#   A3  Price_Frontier A2 block (below the last row; nothing moves): four rows with the A-section formulas; the B-section MIN／INDEX／MATCH／COUNTIF
#       cover A and A2 (A first on ties, then the smaller row).
#   A4  Records: DB_Evidence E566–E570 (+ E564 note), Decisions SL71-01, Gov_Map GM477／GM478 source follow-up and the F2 rows, README, Load_Bearing!C3.
# Input values are Excel-owned: J column (index version) is written only while it still holds the old value; links come from the formula map.
from copy import copy
import re

from openpyxl.utils import get_column_letter as L
from openpyxl.workbook.defined_name import DefinedName

from common import put, section, F_IN, F_CALC, F_NOTE, F_BOLD, F_LINK
import tiers
import v1410
import v22000

VERSION = "20261203_Tokenomics_v22.1"      # single source of the version string: README!B5 and README!A1 (finish.readme); Load_Bearing!C3
DATE = "2026-12-03"
DASH = "—"
V = "v22.1"
WO = "v22.1 工作單：docs/workorders/20261203_v22.1_AA_v5換版與Gemini4四列.md（chat 端派工）"
DEC_ID = "SL71-01"
DEC_BY = ("Andy 2026-12-03 18:07：「请帮我确认一下那个 Gemini 出的新模型，像是 Hydrogen、Neon 或者是 Carbon，是不是都已经有放到我们的 Tokenomics？"
          "如果没有的话，请把它建置进去。」；Andy 2026-11-16 20:18 已定「非 OpenAI 模型只進 Cap_In F 前緣比較，不另建層級」（交接 1.7）")
EID = ["E566", "E567", "E568", "E569", "E570"]
EV_OLD = "E564"
AA_BASE = "https://artificialanalysis.ai/models/"
AA_READ = "（2026-12-03 讀取，WebFetch 摘頁，非逐字原文）"

# ---------------------------------------------------------------- A1 data: AA Intelligence Index v5.0.2 (evidence file section 1; 2026-12-03)
# (Cap_In column-A label, SRC_CAP id, index, setting, AA model-page slug, note appended to the SRC record)
AA = [
    ("GPT-6 Luna", "SRC_CAP_024", 28, "Max", "gpt-6-luna", "模型頁＋排行榜兩次讀數；舊值 37（v4.3.2，SRC_CAP_009）"),
    ("GPT-6.1 Sol", "SRC_CAP_025", 55, "Max", "gpt-6-1-sol", "模型頁一次讀數；AA 頁標 deprecated（已由 GPT-6.2 Sol 57 取代，只登錄不採用）；舊值 48（v4.3.2，SRC_CAP_008；可能是 GPT-6 Sol 的分數，E564）"),
    ("GPT-6 Astra", "SRC_CAP_026", 57, "Max", "gpt-6-astra", "模型頁一次讀數；AA 頁標 deprecated（已由 GPT-6.2 Astra 62 取代，只登錄不採用）；舊值 53（v4.3，SRC_CAP_001）"),
    ("Claude Fable 5.1", "SRC_CAP_027", 50, "Xhigh（Max＝49）", "claude-fable-5-1", "模型頁一次讀數；取最高設定（J-C）；deprecated；舊值 53（v4.3，SRC_CAP_002）"),
    ("Claude Opus 5", "SRC_CAP_028", 44, "Max", "claude-opus-5", "模型頁一次讀數；deprecated；舊值 51（v4.3，SRC_CAP_003）"),
    ("Claude Opus 5.5", "SRC_CAP_029", 59, "Max", "claude-opus-5-5", "模型頁＋排行榜兩次讀數；舊值空白（v4.3 未取得）；AA 列價 4／20"),
    ("DeepSeek V4.1-Flash", "SRC_CAP_030", 32, "Max（1017 版快照）", "deepseek-v4-1-flash",
     "原版在 v5.0.2 無分數（N/A、deprecated）；32 是同產品線 1017 快照的分數（模型頁連結卡＋排行榜 V4.1 Flash 1017 Max），Cap_In A 欄模型名不改（判斷 J-B）；舊值 39（v4.3.2，SRC_CAP_010）"),
    ("DeepSeek V4-Pro-0813", "SRC_CAP_031", 23, "Max", "deepseek-v4-pro", "模型頁＋排行榜兩次讀數；舊值 36（v4.3，SRC_CAP_007，Cap_In 為寫死值）"),
    ("GLM-5.3", "SRC_CAP_032", 32, "Max", "glm-5-3", "模型頁＋排行榜兩次讀數；舊值 45（v4.3.2，SRC_CAP_011）"),
    ("GLM-5.3-Flash", "SRC_CAP_033", 28, "Max", "glm-5-3-flash", "模型頁＋排行榜兩次讀數；舊值 42（v4.3，SRC_CAP_005）"),
    ("Qwen3.8-Max", "SRC_CAP_034", 34, "Xhigh（預設）", "qwen3-8-max", "模型頁一次讀數；deprecated；舊值 40（v4.3，SRC_CAP_006，Cap_In 為寫死值）"),
    ("MiniMax M3", "SRC_CAP_035", 19, "單一設定", "minimax-m3", "模型頁＋排行榜兩次讀數；舊值空白（v4.3 未取得）"),
    ("GPT-6.1 Terra", "SRC_CAP_036", 51, "Max", "gpt-6-1-terra", "模型頁＋排行榜兩次讀數；J7 (b) 的空白理由（版本混用）已消失，v5.0.1 的 51（SRC_CAP_022）由本筆取代（判斷 J-A）"),
]
KIMI = ("Kimi K3", "v5.0.2 模型頁只有 Low＝17，Max 未列：不拿 Low 代替，能力指數維持空白、J 欄維持「待查」（v22.1）")
# Cap_In F-section rows whose old SRC records become Superseded: old id -> (new id, old 使用位置 text)
SUPERSEDED = {
    "SRC_CAP_001": "SRC_CAP_026", "SRC_CAP_002": "SRC_CAP_027", "SRC_CAP_003": "SRC_CAP_028", "SRC_CAP_005": "SRC_CAP_033",
    "SRC_CAP_006": "SRC_CAP_034", "SRC_CAP_007": "SRC_CAP_031", "SRC_CAP_008": "SRC_CAP_025", "SRC_CAP_009": "SRC_CAP_024",
    "SRC_CAP_010": "SRC_CAP_030", "SRC_CAP_011": "SRC_CAP_032", "SRC_CAP_022": "SRC_CAP_036",
}

# ---------------------------------------------------------------- A2 data: Gemini 4 candidates (evidence file sections 1–2)
# name, vendor row values, in／cache／out $/M, index (v5.0.2), setting, slug, price date, tag, grade, price source text, short basis for the cache price
GEM = [
    dict(name="Gemini 4 Argon", p=(4.00, 0.20, 20.00), idx=51, setting="High（Medium 48）", slug="gemini-4-argon", date="2026-12-01", tag="Verified", grade=1,
         src=("Google 官方定價頁 https://aistudio.google.com/docs/pricing（2026-12-01 與 2026-12-03 兩次讀取）", "一手（WebFetch 讀取，非逐字原文）", "利害關係方",
              "Google 牌價（牌價本身即事實，誤報誘因低）"),
         m="官方定價頁（12-01、12-03 兩次讀）；至 11-30 為推廣價 2／0.10／10（Alt 登錄，不作 L 反方證據）；指數 v5.0.2 High 51（SRC_CAP_037）",
         cache_note="官方頁列值", promo=(2.00, 0.10, 10.00)),
    dict(name="Gemini 4 Carbon", p=(4.00, 0.20, 20.00), idx=60, setting="High（Medium 58、Low 54）", slug="gemini-4-carbon", date="2026-12-01", tag="Verified（待官方頁複核）", grade=2,
         src=(AA_BASE + "gemini-4-carbon（AA 模型頁列價 4／20，快取折扣 95%）；oodaloop、aihypedia 等二手一致（2026-12-03 讀取）", "二手（AA 模型頁＋多源轉述）", "中立",
              "第三方（AA 模型頁與二手）轉述 Google 牌價；官方頁 12-03 只讀到 Argon，待複核"),
         m="AA 模型頁＋二手多源（官方定價頁 12-03 未列，待複核）；快取 0.20＝4.00×(1−95%) 推導；至 11-30 為推廣價 2／10；指數 v5.0.2 High 60（SRC_CAP_038）",
         cache_note="推導：新鮮輸入 4.00 ×（1 − 95% 快取折扣）＝0.20（AA 模型頁只列折扣率）", promo=None),
    dict(name="Gemini 4 Neon", p=(3.00, 0.15, 15.00), idx=62, setting="Xhigh（High 60、Medium 55、Low 44）", slug="gemini-4-neon", date="2026-11-18", tag="Verified（待官方頁複核）", grade=2,
         src=(AA_BASE + "gemini-4-neon（AA 模型頁列價 3／15，快取折扣 95%）；marktechpost 2026-11-18、4geeks 等多個二手明列快取 0.15（2026-12-03 讀取）", "二手（AA 模型頁＋多源轉述）", "中立",
              "第三方（AA 模型頁與二手）轉述 Google 牌價；官方頁 12-03 未讀到，待複核"),
         m="AA 模型頁＋二手多源（0.15 明列；官方定價頁 12-03 未列，待複核）；指數 v5.0.2 Xhigh 62（SRC_CAP_039）",
         cache_note="二手多源明列 0.15（與 3.00×(1−95%) 一致）", promo=None),
    dict(name="Gemini 4 Hydrogen", p=(1.50, 0.075, 7.50), idx=54, setting="Xhigh（High 51、Medium 41、Low 27）", slug="gemini-4-hydrogen", date="2026-11-12", tag="Verified（待官方頁複核）", grade=2,
         src=(AA_BASE + "gemini-4-hydrogen（AA 模型頁列價 1.50／7.50，快取折扣 95%）；oodaloop、aiagentskit 等二手一致（2026-12-03 讀取）", "二手（AA 模型頁＋多源轉述）", "中立",
              "第三方（AA 模型頁與二手）轉述 Google 牌價；官方頁 12-03 未讀到，待複核"),
         m="AA 模型頁＋二手多源（官方定價頁 12-03 未列，待複核）；快取 0.075＝1.50×(1−95%) 推導；指數 v5.0.2 Xhigh 54（SRC_CAP_040）",
         cache_note="推導：新鮮輸入 1.50 ×（1 − 95% 快取折扣）＝0.075（AA 模型頁只列折扣率）", promo=None),
]
GEM_CAP_IDS = ["SRC_CAP_037", "SRC_CAP_038", "SRC_CAP_039", "SRC_CAP_040"]
# SRC_PRC ids: models in order (in, cache, out) = 078–089; Argon promo (in, cache, out) = 090–092
GEM_PRC_IDS = [[f"SRC_PRC_{78 + 3 * i + j:03d}" for j in range(3)] for i in range(4)]
PROMO_IDS = ["SRC_PRC_090", "SRC_PRC_091", "SRC_PRC_092"]
F2_ROW_VALUES = ("Google", "美國", "否")      # vendor, country, open weights (work order 2.2)


# ================================================================== A2 Cap_In F2 section (builder-owned structure; inputs seeded from GEM)
def cap_in_f2(wb):
    ws = wb["Cap_In"]
    r = max(c.row for row in ws.iter_rows() for c in row if c.value is not None) + 2
    section(ws, r, "F2. 市場價格與能力候選表（續）：v22.1 新增候選（Gemini 4 Argon／Carbon／Neon／Hydrogen；與 F 節同欄位、同規則；具名範圍 B4_Mkt2*；"
                   "能力指數＝Artificial Analysis Intelligence Index v5.0.2）", 14); r += 1
    h = ["模型", "廠商", "國別", "開放權重", "新鮮輸入 $/M", "快取輸入 $/M", "輸出 $/M", "尖峰離峰（1＝有）",
         "能力指數", "指數版本", "價格日期", "標記", "來源", "中國廠商（1＝是）"]
    for i, t in enumerate(h):
        put(ws, f"{L(i + 1)}{r}", t, F_BOLD, wrap=True)
    r += 1
    a = r
    for g in GEM:
        row = (g["name"], F2_ROW_VALUES[0], F2_ROW_VALUES[1], F2_ROW_VALUES[2], g["p"][0], g["p"][1], g["p"][2], 0, g["idx"], "v5.0.2", g["date"], g["tag"], g["m"])
        for i, v in enumerate(row):
            fmt = "#,##0.000" if i in (4, 5, 6) else ("0" if i in (7, 8) else None)
            put(ws, f"{L(i + 1)}{r}", v, F_IN if i < 12 else F_NOTE, fmt=fmt, wrap=(i == 12))
        put(ws, f"N{r}", f'=IF($C{r}="中國",1,0)', F_CALC, fmt="0")
        r += 1
    b = r - 1
    assert a == F2_ROW0 and [ws.cell(rr, 1).value for rr in range(a, b + 1)] == [g["name"] for g in GEM], (a, F2_ROW0)
    put(ws, f"A{r}", "註：本節與 F 節同表（F 節第 1–14 列為 OpenAI 層級模型與既有候選；本節四列為 v22.1 新增，只作前緣比較候選，不建層級，不改任何層級門檻）。"
                    "價格與能力指數藍字格在建置後改為連結 SRC_PRC_078–089、SRC_CAP_037–040；Argon 推廣價（至 2026-11-30：2／0.10／10）為促銷，以標準價為基準（SRC_PRC_090–092，Alt，不連結，"
                    "不作 L 反方證據）。Carbon／Neon／Hydrogen 的官方定價頁列尚未讀到（標記「待官方頁複核」）。每任務成本與每 token 前緣結論相反，見 DB_Evidence E568", F_NOTE)
    for col, n in zip("ABCDEFGHI", ["B4_Mkt2Model", "B4_Mkt2Vendor", "B4_Mkt2Country", "B4_Mkt2Open", "B4_Mkt2In",
                                    "B4_Mkt2Cache", "B4_Mkt2Out", "B4_Mkt2Peak", "B4_Mkt2Index"]):
        wb.defined_names[n] = DefinedName(n, attr_text=f"Cap_In!${col}${a}:${col}${b}")
    wb.defined_names["B4_Mkt2China"] = DefinedName("B4_Mkt2China", attr_text=f"Cap_In!$N${a}:$N${b}")
    return {"title": a - 2, "a": a, "b": b, "note": r}


# ================================================================== A3 Price_Frontier A2 block
def price_frontier_a2(wb, P, F2):
    import block4
    ws = wb["Price_Frontier"]
    NTA = tiers.NT
    TC4 = tiers.TC
    MIX, QUA, CHN = [L(8 + i) for i in range(NTA)], [L(8 + NTA + i) for i in range(NTA)], [L(8 + 2 * NTA + i) for i in range(NTA)]
    a0, a1 = P["t0"], P["t1"]
    pos = P["pos"]
    last = max(c.row for row in ws.iter_rows() for c in row if c.value is not None)
    r = last + 2
    n = F2["b"] - F2["a"] + 1
    section(ws, r, "A2. 候選模型（續）：v22.1 新增候選（Cap_In F2 節；欄位與公式同 A 節；B 節的最低值與對應模型同時涵蓋 A 與 A2）", 7 + 3 * NTA); r += 1
    hdr = ["模型", "國別", "能力指數", "時段係數", "新鮮輸入", "快取輸入", "輸出"] + [f"混合 {k}" for k, _ in tiers.TIERS] + [f"合格 {k}" for k, _ in tiers.TIERS] + [f"中國合格 {k}" for k, _ in tiers.TIERS]
    for i, t in enumerate(hdr):
        put(ws, f"{L(i + 1)}{r}", t, F_BOLD, wrap=True)
    ws.row_dimensions[r].height = 30; r += 1
    b0 = r
    for k in range(n):
        j = F2["a"] + k
        put(ws, f"A{r}", f"=Cap_In!A{j}", F_LINK); put(ws, f"B{r}", f"=Cap_In!C{j}", F_LINK)
        put(ws, f"C{r}", f"=IF(ISNUMBER(Cap_In!I{j}),Cap_In!I{j},\"—\")", F_LINK, fmt="0")
        put(ws, f"D{r}", f"=IF(Cap_In!H{j}=1,IF(B4_PeakMode=1,1,(B4_PeakHrs+(168-B4_PeakHrs)*B4_OffPeak)/168),1)", fmt="0.000")
        put(ws, f"E{r}", f"=Cap_In!E{j}*D{r}", F_LINK, fmt="#,##0.000")
        put(ws, f"F{r}", f"=IF(ISNUMBER(Cap_In!F{j}),Cap_In!F{j},Cap_In!E{j})*D{r}", F_LINK, fmt="#,##0.000")
        put(ws, f"G{r}", f"=Cap_In!G{j}*D{r}", F_LINK, fmt="#,##0.000")
        for t in range(NTA):
            put(ws, f"{MIX[t]}{r}", f"=(INDEX(B4_ISL,1,{t + 1})*((1-B4_CacheHit)*E{r}+B4_CacheHit*F{r})+INDEX(B4_OSL,1,{t + 1})*G{r})"
                                    f"/(INDEX(B4_ISL,1,{t + 1})+INDEX(B4_OSL,1,{t + 1}))", fmt="#,##0.000")
            thr = f"INDEX($C${a0}:$C${a1},${TC4[t]}${pos})"      # the tier's threshold stays in the A section (OpenAI tier models are A rows 1, 2, 3, 14)
            put(ws, f"{QUA[t]}{r}", f"=IF(AND(ISNUMBER(C{r}),ISNUMBER({thr})),IF(C{r}>={thr},{MIX[t]}{r},1E9),1E9)", fmt="#,##0.000")
            put(ws, f"{CHN[t]}{r}", f"=IF(Cap_In!N{j}=1,{QUA[t]}{r},1E9)", fmt="#,##0.000")
        r += 1
    b1 = r - 1
    put(ws, f"A{r}", "A2 節為續表：合格欄 1E9＝不合格（同 A 節）；B 節各列的最低值取 A、A2 兩節的最小值，並列時 A 節在前、同節取列號小者", F_NOTE)
    # ---- section B: MIN／INDEX／MATCH／COUNTIF cover A and A2
    cols = [L(c) for c in range(1, 8 + 3 * NTA)]
    rowsB = [P[k] for k in ("fr", "frm", "frin", "frc", "frout", "cn", "cnm", "cnk")]
    pat_idx = re.compile(r"INDEX\((\$([A-Z])\$%d:\$\2\$%d),MATCH\(([A-Z]+\d+),(\$([A-Z])\$%d:\$\5\$%d),0\)\)" % (a0, a1, a0, a1))
    pat_rng = re.compile(r"\$([A-Z])\$%d:\$\1\$%d" % (a0, a1))
    n_cells = 0
    for rr in rowsB:
        for t in range(NTA):
            c = ws[f"{TC4[t]}{rr}"]
            f = c.value
            assert isinstance(f, str) and f.startswith("="), (c.coordinate, f)

            def idx(m):
                col1, val, col2 = m.group(2), m.group(3), m.group(5)
                return (f"IFERROR(INDEX(${col1}${a0}:${col1}${a1},MATCH({val},${col2}${a0}:${col2}${a1},0)),"
                        f"INDEX(${col1}${b0}:${col1}${b1},MATCH({val},${col2}${b0}:${col2}${b1},0)))")
            g = pat_idx.sub(idx, f)
            # MIN(range) -> MIN(range, A2 range); COUNTIF(range,"<1E9") -> COUNTIF(range,"<1E9")+COUNTIF(A2 range,"<1E9")
            g = re.sub(r"MIN\((\$([A-Z])\$%d:\$\2\$%d)\)" % (a0, a1), lambda m: f"MIN({m.group(1)},${m.group(2)}${b0}:${m.group(2)}${b1})", g)
            g = re.sub(r'COUNTIF\((\$([A-Z])\$%d:\$\2\$%d),"<1E9"\)' % (a0, a1), lambda m: f'COUNTIF({m.group(1)},"<1E9")+COUNTIF(${m.group(2)}${b0}:${m.group(2)}${b1},"<1E9")', g)
            if g != f:
                c.value = g; n_cells += 1
    # sanity: every remaining A-range reference in these cells is an own-position INDEX (OpenAI tier model) or the A-side half of a pair
    for rr in rowsB:
        for t in range(NTA):
            f = ws[f"{TC4[t]}{rr}"].value
            for m in pat_rng.finditer(f):
                col = m.group(1)
                assert f"${col}${b0}:${col}${b1}" in f or f"INDEX(${col}${a0}:${col}${a1},{TC4[t]}{pos})" in f, (TC4[t], rr, f)
    note = ws[f"A{a1 + 1}"]
    if "A2 節為續表" not in str(note.value):
        note.value = f"{note.value}；A2 節為續表（v22.1：Cap_In F2 節四列，位於本頁最後一列之下，B 節同時涵蓋）"
    return {"a2_title": b0 - 2, "a2_first": b0, "a2_last": b1, "b_cells": n_cells}


# ================================================================== formula map (gov._fm chain): Cap_In I column and F2 links
# Cap_In F section rows follow builder/block4.PRICE_ROWS + the Terra row (row 46 = first candidate); F2 rows follow the R section (row 360 = first F2 row).
F_LABELS = ["GPT-6 Luna", "GPT-6.1 Sol", "GPT-6 Astra", "Claude Fable 5.1", "Claude Opus 5", "Claude Opus 5.5", "DeepSeek V4.1-Flash", "DeepSeek V4-Pro-0813",
            "GLM-5.3", "GLM-5.3-Flash", "Qwen3.8-Max", "Kimi K3", "MiniMax M3", "GPT-6.1 Terra"]
F_ROW0 = 46
F2_ROW0 = 360
ROW_OF = {lab: F_ROW0 + i for i, lab in enumerate(F_LABELS)}
ROW_OF.update({g["name"]: F2_ROW0 + i for i, g in enumerate(GEM)})
# old links of the F-section index column (gov_seed2.FORMULA_MAP) that this version replaces
OLD_I = {46: "=SRC_CAP_009", 47: "=SRC_CAP_008", 48: "=SRC_CAP_001", 49: "=SRC_CAP_002", 50: "=SRC_CAP_003", 52: "=SRC_CAP_010", 54: "=SRC_CAP_011", 55: "=SRC_CAP_005"}


def _links():
    out = {}
    for lab, sid, *_ in AA:
        out[f"Cap_In!I{ROW_OF[lab]}"] = f"={sid}"
    for g, cap, prc in zip(GEM, GEM_CAP_IDS, GEM_PRC_IDS):
        r = ROW_OF[g["name"]]
        out[f"Cap_In!I{r}"] = f"={cap}"
        for col, sid in zip("EFG", prc):
            out[f"Cap_In!{col}{r}"] = f"={sid}"
    return out


def formula_map(fm):
    fm = dict(fm)
    for k, f in _links().items():
        row = int(re.sub(r"\D", "", k.split("!")[1]))
        old = OLD_I.get(row) if k.split("!")[1].startswith("I") and row < F2_ROW0 else None
        assert fm.get(k) == old, (k, fm.get(k), old)
    fm.update(_links())
    return fm


# ================================================================== Cap_In text / index-version inputs (guards; after restore, before gov_all)
def _row(ws, lab):
    r = ROW_OF[lab]
    ok = {lab, "GPT-6 Sol"} if lab == "GPT-6.1 Sol" else {lab}      # v21.3 renames A47 (GPT-6 Sol -> GPT-6.1 Sol) during the build, after this call in some orders
    assert ws.cell(r, 1).value in ok, (lab, r, ws.cell(r, 1).value)
    return r


def inputs_update(wb):
    import v518
    ws = wb["Cap_In"]
    log = []
    J_OLD = {"GPT-6 Luna": "v4.3.2", "GPT-6.1 Sol": "v4.3.2", "GPT-6 Astra": "v4.3", "Claude Fable 5.1": "v4.3", "Claude Opus 5": "v4.3",
             "Claude Opus 5.5": "待查", "DeepSeek V4.1-Flash": "v4.3.2", "DeepSeek V4-Pro-0813": "v4.3", "GLM-5.3": "v4.3.2", "GLM-5.3-Flash": "v4.3",
             "Qwen3.8-Max": "v4.3", "MiniMax M3": "待查", "GPT-6.1 Terra": "—（J7 (b)）"}
    for lab, sid, idx, setting, slug, note in AA:
        r = _row(ws, lab)
        c = ws.cell(r, 10)
        if c.value == J_OLD[lab]:
            c.value = "v5.0.2"
            log.append(f"v22.1 A1 Cap_In!J{r} [{lab}]: {J_OLD[lab]!r} -> 'v5.0.2'")
        txt = (f" ｜v22.1：能力指數整表改 AA Intelligence Index v5.0.2（{setting}；{sid}；{AA_BASE}{slug}）；舊版 v4.3／v4.3.2 的值與 SRC 紀錄保留（Superseded）"
               + ("；指數為 1017 快照（J-B）" if lab == "DeepSeek V4.1-Flash" else ""))
        if v518._append_text(ws.cell(r, 13), txt):
            log.append(f"v22.1 A1 note Cap_In!M{r}")
    r = _row(ws, KIMI[0])
    if v518._append_text(ws.cell(r, 13), f" ｜{KIMI[1]}"):
        log.append(f"v22.1 A1 note Cap_In!M{r}")
    # the F-section note row (the row after the last candidate row) and the F2 pointer
    rn = _row(ws, "GPT-6.1 Terra") + 1
    assert str(ws.cell(rn, 1).value).startswith("註：OpenAI 層級模型"), ws.cell(rn, 1).value
    if v518._append_text(ws.cell(rn, 1), "；候選表續見本頁 F2 節（Gemini 4 四款，v22.1）；v22.1 起本表能力指數整表改 AA Intelligence Index v5.0.2（上文「v4.3／v4.3.2」為舊版說明，保留供追溯；"
                                          "舊版與 v5.0.2 不可混比）"):
        log.append(f"v22.1 A1 note Cap_In!A{rn}")
    return log


# ================================================================== SRC records (gov.src_append: only while the ID is absent)
def _cap_url(slug):
    return AA_BASE + slug + AA_READ


def src_new_records(wb):
    from v1720 import _rec
    recs = []
    for lab, sid, idx, setting, slug, note in AA:
        rec = _rec(sid, "SRC_Cap", f"AA Intelligence Index v5.0.2：{lab}", idx, None, None, "指數", f"v5.0.2（{setting}）", lab, DATE, _cap_url(slug), 1, "中立",
                   "Artificial Analysis：獨立評測", "一手（WebFetch 讀取，非逐字原文）", f"Cap_In!I{ROW_OF[lab]}｜直接", f"{V} A1：{note}｜{WO}")
        rec.update(status="Active", s="U-V2210", ev=EID[0])
        recs.append(rec)
    for g, sid in zip(GEM, GEM_CAP_IDS):
        rec = _rec(sid, "SRC_Cap", f"AA Intelligence Index v5.0.2：{g['name']}", g["idx"], None, None, "指數", f"v5.0.2（{g['setting'].split('（')[0]}）", g["name"], DATE,
                   _cap_url(g["slug"]), 1, "中立", "Artificial Analysis：獨立評測", "一手（WebFetch 讀取，非逐字原文）", f"Cap_In!I{ROW_OF[g['name']]}｜直接",
                   f"{V} A2：設定與其他設定的分數：{g['setting']}；只進前緣比較候選（Cap_In F2 節），不建層級｜{WO}")
        rec.update(status="Active", s="U-V2210", ev=EID[1])
        recs.append(rec)
    for g, ids in zip(GEM, GEM_PRC_IDS):
        for k, (lab, sid, v) in enumerate(zip(("新鮮輸入", "快取輸入", "輸出（含思考）"), ids, g["p"])):
            note = f"{V} A2：{g['m']}"
            if k == 1:
                note += f"｜快取價口徑：{g['cache_note']}"
            rec = _rec(sid, "SRC_Price", f"{g['name']} {lab}", v, None, None, "$/M", "標準價；Developer API paid tier", g["name"], g["date"], g["src"][0], g["grade"],
                       g["src"][2], g["src"][3], g["src"][1], f"Cap_In!{'EFG'[k]}{ROW_OF[g['name']]}｜直接", note + f"｜{WO}")
            rec.update(status="Active", s="U-V2210", ev=EID[1])
            recs.append(rec)
    argon = GEM[0]
    for k, (lab, sid, v) in enumerate(zip(("新鮮輸入", "快取輸入", "輸出（含思考）"), PROMO_IDS, argon["promo"])):
        rec = _rec(sid, "SRC_Price", f"{argon['name']} {lab}（推廣價，至 2026-11-30）", v, None, None, "$/M", "推廣價（促銷）；至 2026-11-30；Developer API paid tier", argon["name"],
                   "2026-11-30", argon["src"][0], 1, "利害關係方", argon["src"][3], argon["src"][1], DASH + "（未連結模型格；促銷價）",
                   f"{V} A2：2026-12-01 起回標準價 4.00／0.20／20.00（SRC_PRC_078–080）；依 11-16 決定以標準價為基準，推廣價到期屬促銷，不作 L 反方證據｜{WO}")
        rec.update(status="Alt", s="U-V2210", ev=EID[1])
        recs.append(rec)
    return recs


PRICE_IDS = [s for ids in GEM_PRC_IDS for s in ids] + PROMO_IDS


# ================================================================== Gov_Map
def _gm(cell, old_sid, new_sid, model, old_idx, new_idx, setting, slug, old_i, old_m, old_n, lo, hi, c_old):
    new_lo, new_hi = new_idx - 3, new_idx + 3
    return ("Cap_In", cell, {
        "H": (old_sid, new_sid),
        "I": (old_i, f"直接連結（v22.1 起；AA v5.0.2 模型頁 {slug} 的 {setting} {new_idx}）｜原：{old_i}；{old_sid}"),
        "K": (lo, new_lo), "L": (hi, new_hi),
        "M": (old_m, f"{new_lo}–{new_hi}（±3 點；v22.1 依舊規則以新值 {new_idx} 重設，待 Project 確認）｜原：{old_m}"),
        "N": (old_n, f"v22.1：I 欄改為直接連結 AA v5.0.2（舊 v4.3 寫死值 {old_idx} 與 {old_sid} 保留為 Superseded）；區間 {lo}–{hi} 是舊 v4.3 口徑，新值 {new_idx} 落在其外"
                     f"（Checks E10 ERROR），故依舊規則（±3 點）重設為 {new_lo}–{new_hi}｜原：{old_n}"),
    })


GOV_MAP_UPD = [
    _gm("I53", "SRC_CAP_007", "SRC_CAP_031", "DeepSeek V4-Pro-0813", 36, 23, "Max", "deepseek-v4-pro",
        "可比（AA v4.3 的「DeepSeek V4 Pro」；與 V4-Pro-0813 是否同版待查）", "33–39（±3 點）（Claude 提議，Andy 2026-10-03 確認）",
        "值等於可比對象，但版本未確認，不直接連結（G0-2 選取）", 33, 39, None),
    _gm("I56", "SRC_CAP_006", "SRC_CAP_034", "Qwen3.8-Max", 40, 34, "Xhigh", "qwen3-8-max",
        "可比（AA v4.3 的「Qwen3.8 2.4T」；與 Qwen3.8-Max 是否同一模型待查）", "37–43（±3 點）（Claude 提議，Andy 2026-10-03 確認）",
        "值等於可比對象，但模型未確認，不直接連結（G0-2 選取）", 37, 43, None),
]


def gov_map_rows(wb):
    out = []
    sc = "v22.1（Gemini 4 候選，Cap_In F2 節）"
    ws = wb["Cap_In"]
    a = [r for r in range(44, ws.max_row + 1) if ws.cell(r, 1).value == GEM[0]["name"]]
    if not a:
        return out
    r0 = a[0]
    r1 = r0 + len(GEM) - 1
    out.append({'scope': sc, 'sheet': "Cap_In", 'cell': f"H{r0}:H{r1}", 'label': GEM[0]["name"], 'check': GEM[0]["name"], 'cls': "原始數據（切片二）", 'role': "群組",
                'src': "SRC_PRC_078", 'rel': "屬性（是否有尖峰離峰價）", 'dec': "K12", 'lo': None, 'hi': None, 'rtext': "結構選擇（無數值區間）",
                'reason': "牌價結構屬性：Gemini 4 四款無尖峰離峰價（0）；同 F 節 H 欄規則", 'retag': '', 'seg': '無'})
    out.append({'scope': sc, 'sheet': "Cap_In", 'cell': f"N{r0}:N{r1}", 'label': GEM[0]["name"], 'check': GEM[0]["name"], 'cls': "Derived（公式）", 'role': "群組",
                'src': DASH, 'rel': DASH, 'dec': "K13", 'lo': None, 'hi': None, 'rtext': "結構選擇（無數值區間）",
                'reason': "中國廠商旗標＝C 欄國別是否為中國（同 F 節 N 欄；Google＝美國，旗標 0）", 'retag': '', 'seg': '無'})
    return out


# ================================================================== apply (end of build): SRC status, evidence, decisions, text
SRC_V_NEW = "—（v22.1 起由 {new} 取代；原：{old}）"


def src_supersede(wb, append_text):
    n = 0
    ws = wb["SRC_Cap"]
    rows = {ws.cell(r, 1).value: r for r in range(5, ws.max_row + 1) if ws.cell(r, 1).value}
    for old, new in SUPERSEDED.items():
        r = rows[old]
        cur = ws.cell(r, 15).value
        if cur == "Superseded":
            continue
        assert cur in ("Active", "Alt"), (old, cur)
        old_use = ws.cell(r, 22).value
        ws.cell(r, 15).value = "Superseded"
        ws.cell(r, 16).value = new
        ws.cell(r, 22).value = SRC_V_NEW.format(new=new, old=old_use)
        append_text(ws.cell(r, 23), f" ｜{V}：狀態 {cur} → Superseded，取代者 {new}（AA v5.0.2 整表換版；原值 {ws.cell(r, 3).value} 與版本「{ws.cell(r, 7).value}」保留在本列；{EID[0]}；{WO}）")
        n += 1
    return n


def price_tier_cols(wb):
    ws = wb["SRC_Price"]
    n = 0
    for r in range(5, ws.max_row + 1):
        sid = ws.cell(r, 1).value
        if sid in PRICE_IDS and ws[f"X{r}"].value is None:
            put(ws, f"X{r}", "隨需牌價（token）", F_CALC)
            put(ws, f"AB{r}", "token", F_CALC)
            n += 1
    return n


def _ev(eid, claim, src, tag, param, then, new, verdict, note, status, sids, affected, grade, stance, d15):
    return [eid, DATE, claim, src, tag, param, then, new, verdict, V, note + "｜" + WO, status, sids, DASH, affected, grade, stance, d15]


EVID = [
    _ev(EID[0], "Artificial Analysis Intelligence Index 整表換 v5.0.2：Cap_In F 節 14 列中 13 列取新值（Kimi K3 的 Max 未列，維持空白）；v5 與 v4.3 不是同一把尺，兩版不可混比",
        "artificialanalysis.ai 各模型頁與排行榜（2026-12-03，WebFetch 摘頁；證據檔 docs/evidence/20261203_AA_v5.0.2_Gemini4/README.md 第 1 節）", "Verified-measured（第三方）；多數為兩次讀數",
        "Cap_In I46:I59（能力指數）、J 欄（指數版本）",
        "v4.3／v4.3.2 混用：Luna 37、Sol 48、Astra 53、Fable 5.1 53、Opus 5 51、Opus 5.5 空白、DS V4.1-Flash 39、DS V4-Pro 36（寫死）、GLM-5.3 45、GLM-5.3-Flash 42、Qwen3.8-Max 40（寫死）、Kimi K3 空白、MiniMax M3 空白、Terra 空白",
        "v5.0.2：Luna 28、Sol 55、Astra 57、Fable 5.1 50（Xhigh；Max 49）、Opus 5 44、Opus 5.5 59、DS V4.1-Flash 32（1017 版快照）、DS V4-Pro 23、GLM-5.3 32、GLM-5.3-Flash 28、Qwen3.8-Max 34（Xhigh）、Kimi K3 空白（只有 Low 17）、MiniMax M3 19、Terra 51",
        "採納（整表換版；J-A／J-B／J-C 為 chat 端預設，可撤回）",
        "同一模型換版後下降 9–14 分（Luna 37→28、GLM-5.3 45→32、DS V4-Pro 36→23），GPT-6 Astra 反而 53→57：兩版不可混比，因此整表換版。Terra 的 v5.0.1＝51 已由 v5.0.2 的 51 取代，J7 (b) 的空白理由（版本混用）消失",
        "已處理", "SRC_CAP_024–036（取代 SRC_CAP_001／002／003／005／006／007／008／009／010／011／022）",
        "IF_FrontRef_Astra、IF_FrontModel_Astra、IF_RevGW*Front_Astra 等（見預期變動 CSV）", 1, "中立", "採納｜v22.1 新增列"),
    _ev(EID[1], "Gemini 4 四款（Argon、Carbon、Neon、Hydrogen）牌價與 v5.0.2 指數，進 Cap_In F2 節與 Price_Frontier A2 節作前緣比較候選（Andy 2026-12-03 18:07）",
        "Google 官方定價頁 aistudio.google.com/docs/pricing（Argon，12-01、12-03 兩次讀）；AA 模型頁與二手多源（Carbon、Neon、Hydrogen；官方頁 12-03 未列）", "Verified（Argon）／Verified 待官方頁複核（其餘三款）",
        "Cap_In F2 節（第 360–363 列）、Price_Frontier A2 節", "未收錄", "Argon 4.00／0.20／20.00（指數 51）；Carbon 4.00／0.20／20.00（60）；Neon 3.00／0.15／15.00（62）；Hydrogen 1.50／0.075／7.50（54）",
        "採納（只進前緣比較，不建層級）",
        "Argon 至 11-30 為推廣價 2／0.10／10，12-01 起回標準價；推廣價另登三筆 Alt（SRC_PRC_090–092），以標準價為基準。Carbon 與 Hydrogen 的快取價由 95% 折扣推導。官方頁複核待辦：Carbon、Neon、Hydrogen",
        "已處理（官方頁複核待辦）", "SRC_PRC_078–092、SRC_CAP_037–040", "IF_FrontRef_Astra、IF_FrontModel_Astra 及其下游（見預期變動 CSV）", 2, "中立（AA 與二手）／利害關係方（Argon 官方頁）", "採納｜v22.1 新增列"),
    _ev(EID[2], "反方證據（必登）：Gemini 4 的每任務成本高於 OpenAI 同級——每 token 前緣與每任務成本結論相反",
        "artificialanalysis.ai 模型頁與排行榜（2026-12-03；證據檔第 3 節）", "Verified-measured（第三方；GPT-6.2、Terra、Luna、Opus 5.5 為排行榜一次讀數）",
        "Price_Frontier B 節前緣（每 token 混合牌價）對照 Harness 每成功任務成本（Block 5）", "—",
        "AA 每任務成本：Neon Xhigh 6.44、Carbon High 7.76、Hydrogen Xhigh 3.16、Argon High 7.06；對照 GPT-6.2 Astra Max 4.00、GPT-6.2 Sol Max 1.01、Terra Max 0.96、Luna Max 0.15、Claude Opus 5.5 Max 10.04；"
        "跑完指數的輸出 token：Neon Xhigh 283M、Carbon High 205M、Hydrogen Xhigh 304M、Argon High 113M",
        "只並列（Block 5 對照）；每 token 前緣與每任務成本結論相反",
        "TK 前緣是「同能力下每 token 牌價最低者」，不是每任務成本最低者。Neon 的每 token 混合牌價約為 GPT-6 Astra 的 0.29 倍，但 Neon 每任務成本 6.44 高於 GPT-6.2 Astra 的 4.00（Neon 用的輸出 token 多）。"
        "判讀 Astra 層級前緣由 Fable 5.1 改為 Neon 時必須並列兩種比法；不進基準、不改 L、m",
        "已處理", "SRC_CAP_037–040、SRC_PRC_078–089", "IF_FrontRef_Astra（判讀）", 2, "中立", "只並列｜v22.1 新增列"),
    _ev(EID[3], "只登錄、不採用：GPT-6.2 Astra Max 62（牌價 8／0.40／40）、GPT-6.2 Sol Max 57（2／0.10／10）、Claude Fable 5.2 Max 65",
        "artificialanalysis.ai 排行榜與 gpt-6-astra 頁（2026-12-03；證據檔第 1 節末段）", "Verified-measured（第三方）；排行榜一次讀數", "Cap_In F 節（未收錄）", "GPT-6.1 Sol 55／GPT-6 Astra 57（本表現用）",
        "GPT-6.2 Astra 62、GPT-6.2 Sol 57、Fable 5.2 65", "只登錄不採用（待 Andy 判斷 J1／J2；本版 OpenAI 層級不動）",
        "OpenAI 四層級的模型名稱、牌價、架構、組合（J1 Astra 改 GPT-6.2 價 8／40、J2 Sol 改名）皆未定；本版不收錄這三款，也不建 SRC 紀錄", "待 Andy 判斷（J1／J2）", DASH,
        "—（值不變）", 2, "中立", "只登錄｜v22.1 新增列"),
    _ev(EID[4], "臨界：Gemini 4 Hydrogen（Xhigh 54）對 Sol 門檻 55 只差 1 分",
        "artificialanalysis.ai（證據檔第 1、2 節）；本表 Price_Frontier B 節", "Derived（由 SRC_CAP_025 與 SRC_CAP_040 比較）", "Price_Frontier D35 的 Sol 門檻（Cap_In I47）", "—",
        "若 Hydrogen ≥ 55 或 Sol 門檻 ≤ 54，Sol 層級前緣會由 GPT-6.1 Sol（混合約 1.96）變為 Hydrogen（約 1.47）", "只並列（不改值）",
        "Sol 前緣與 Hydrogen 的差距僅在 1 分；任何一方的 AA 版本更新或設定取法（J-C：取最高設定）都可能翻轉。列為判讀時的敏感點", "已處理", "SRC_CAP_025、SRC_CAP_040",
        "IF_FrontRef_Sol、IF_FrontModel_Sol（臨界）", 2, "中立", "只並列｜v22.1 新增列"),
]
E564_NOTE = ("v22.1 結案：AA v5.0.2 下 GPT-6.1 Sol Max＝55 已由模型頁（gpt-6-1-sol）直接讀到（SRC_CAP_025），Cap_In!I47 改連結該筆；SRC_CAP_008（v4.3.2 的 48，可能是 GPT-6 Sol 分數）"
             "改 Superseded 並保留原值。E564 待核事項結案")


def evidence_append(wb):
    ws = wb["DB_Evidence"]
    have = {ws.cell(r, 1).value for r in range(5, ws.max_row + 1)}
    n = 0
    for row in EVID:
        if row[0] in have:
            continue
        r = max(rr for rr in range(5, ws.max_row + 1) if ws.cell(rr, 1).value not in (None, "")) + 1
        for i, v in enumerate(row):
            put(ws, f"{L(i + 1)}{r}", v, F_CALC, wrap=i in (2, 3, 4, 5, 6, 7, 8, 10, 14, 17))
        n += 1
    # E564: note appended, status closed (the old status text stays in the note)
    for r in range(5, ws.max_row + 1):
        if ws.cell(r, 1).value == EV_OLD:
            st = ws.cell(r, 12).value
            if E564_NOTE not in str(ws.cell(r, 11).value):
                ws.cell(r, 11).value = f"{ws.cell(r, 11).value}｜{E564_NOTE}（原狀態：{st}）"
                ws.cell(r, 12).value = "已處理"
                n += 1
    return n


def _decisions():
    return [[DEC_ID, V, "v22.1：AA Intelligence Index 整表換 v5.0.2；Gemini 4 四款（Argon、Carbon、Neon、Hydrogen）進 Cap_In F2 與 Price_Frontier A2 作前緣比較候選（次版）",
             "依據：" + DEC_BY + "。(1) Cap_In F 節 14 列的能力指數整表換 AA v5.0.2（新 SRC_CAP_024–036，J 欄「指數版本」v5.0.2；v4.3／v4.3.2 的 SRC 紀錄保留為 Superseded、原值不刪），"
             "理由：v5 與 v4.3 不是同一把尺（同一模型下降 9–14 分，Astra 反而上升），不可混比，必須整表換版。(2) 新增 Cap_In F2 節四列（Gemini 4 Argon 4.00／0.20／20.00 指數 51、Carbon 4.00／0.20／20.00 指數 60、"
             "Neon 3.00／0.15／15.00 指數 62、Hydrogen 1.50／0.075／7.50 指數 54；SRC_PRC_078–089、SRC_CAP_037–040；Argon 推廣價 SRC_PRC_090–092 Alt 不連結）與 Price_Frontier A2 節；"
             "Price_Frontier B 節的最低值、對應模型、中國廠商計數同時涵蓋 A 與 A2；名稱 B4_Mkt2*。不建 Google 層級。"
             "(3) chat 端預設、可撤回的判斷：J-A Terra 填 51（J7 (b) 空白理由已消失）；J-B DeepSeek V4.1-Flash 用 1017 版 32（原版在 v5 無分數，A 欄模型名不改）；"
             "J-C 多設定時取模型頁列出的最高設定（Fable 5.1 取 Xhigh 50、Qwen3.8-Max 取 Xhigh 34）；J-D 官方頁未列的三款（Carbon、Neon、Hydrogen）先用 AA 模型頁加二手多源、標「待官方頁複核」。"
             "(4) 不動：OpenAI 四層級的模型名稱、牌價、架構、組合（J1 Astra 改 GPT-6.2 價 8／40、J2 Sol 改名皆未定）；m、L、持有成本；Gemini 3.8 Flash 漲價分類。"
             "(5) 結果：Astra 層級前緣由 Claude Fable 5.1 變為 Gemini 4 Neon（Fable 5.1 的 v5.0.2 指數降為 50，低於 Astra 門檻 57）；每任務成本與每 token 前緣結論相反（DB_Evidence E568）。",
             DATE, DEC_BY, "v22.1 已建",
             "Cap_In I46:J59、F2 節（第 358–364 列）；Price_Frontier A2 節與 B 節第 25–29、31、32、34 列；SRC_Cap 024–040、SRC_Price 078–092；DB_Evidence E566–E570、E564；Gov_Map GM477／GM478；README；Load_Bearing!C3",
             WO, "否"]]


def apply(wb, append_text):
    log = {"superseded": src_supersede(wb, append_text), "tier_cols": price_tier_cols(wb), "evidence": evidence_append(wb)}
    ws = wb["Decisions"]
    have = {ws.cell(r, 1).value for r in range(5, ws.max_row + 1)}
    log["decisions"] = v1410.decisions_append(wb, [x for x in _decisions() if x[0] not in have])
    log["purpose"] = mark_a2_purpose(wb)
    return log


def mark_a2_purpose(wb):
    """A2 續表各列的「用途」標記（同 A 節各列的寫法；test_slim 的死格標記看守）。用途欄由標記步驟加在最後一欄之後，故此處依表頭找欄。"""
    ws = wb["Price_Frontier"]
    col = next(c for c in range(3, ws.max_column + 2) if ws.cell(3, c).value == "用途")
    n = 0
    for r in range(1, ws.max_row + 1):
        if str(ws.cell(r, 1).value).startswith("=Cap_In!A3") and r > 45:
            ws.cell(r, col).value = f"顯示用：B{r}:P{r}（同表其他世代／層級欄；A2 續表）"
            ws.cell(r, col)._style = copy(ws.cell(6, col)._style)
            n += 1
    assert n == 4, n
    return n


# ================================================================== Load_Bearing!C3, README
def load_bearing_date(wb):
    ws = wb["Load_Bearing"]
    assert str(ws["A3"].value).startswith("建置日"), ws["A3"].value
    d = VERSION.split("_", 1)[0]
    put(ws, "C3", f"{d[:4]}-{d[4:6]}-{d[6:]}", F_CALC)


_prev = v22000.README_VERSION.split("_Tokenomics_", 1)[1]
README_VERSION = (VERSION + "（次版，底版 v22.0：" + WO + "——v22.1：Cap_In F 節 14 列的能力指數整表換 Artificial Analysis Intelligence Index v5.0.2（SRC_CAP_024–036；v4.3／v4.3.2 紀錄 Superseded 並保留原值；"
                  "Kimi K3 的 Max 未列，維持空白）；新增 Cap_In F2 節 Gemini 4 Argon／Carbon／Neon／Hydrogen 四列前緣比較候選（SRC_PRC_078–092、SRC_CAP_037–040；具名範圍 B4_Mkt2*）與 Price_Frontier A2 節，"
                  "B 節前緣同時涵蓋 A、A2；Astra 層級前緣由 Claude Fable 5.1 變為 Gemini 4 Neon；OpenAI 四層級的名稱、牌價、組合、m、L、持有成本不變；非 OpenAI 模型只進前緣比較、不建層級；"
                  "DB_Evidence E566–E570；Decisions SL71-01。）以下為 " + _prev)
README_TITLE = V + v22000.README_TITLE[len(v22000.V):]
