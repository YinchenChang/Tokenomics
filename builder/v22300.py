# v22.3 (= 工作單 docs/workorders/20261205_v22.2修補版_來源等級規則與文字更正.md; branch claude/v22-2-patch-grades).
# Module name v22300 (= v22.3.00): same five-digit rule as v22200／v22100.
# Version precedent: the repo's patch versions take the next minor number (v17.1 text-only patch, v17.2 SRC-only patch; CHANGELOG), so this patch is v22.3, not v22.2.1.
# Andy's instruction (2026-12-05 16:33「照预设继续做」): the source-grade rule G0-7a (docs/stage2_source_check_rules.md) applied to the SRC records, four text corrections,
# and the 12-05 monthly evidence (DB_Evidence E575–E577, Decisions SL73-01).
#
# GOVERNANCE / TEXT ONLY: no model value, formula, defined name or blue input changes. Only SRC grade cells (column K), notes, DB_Evidence, Decisions, version strings.
#   A   SRC grade (column K): SRC_PRC_078–080 and 093–098 1 -> 2; SRC_CAP_025／026 2 -> 3 (old-value guards; the old grade stays verbatim in the same row's column W with the correction noted).
#       SRC_CAP_027／028／034 stay 2 (note: 12-05 second reading agrees).
#   B   Text: DB_Evidence E573 K (retracted inference), Cap_In M51／M58 (stray ；), Cap_In G282 (old sentence restored verbatim from v22.1).
#   C   DB_Evidence E575–E577 and Decisions SL73-01.
from common import put, F_CALC

import v22200

VERSION = "20261205_Tokenomics_v22.3"      # single source of the version string: README!B5 and README!A1 (finish.readme); Load_Bearing!C3
DATE = "2026-12-05"
DASH = "—"
V = "v22.3"
WO = "v22.3 工作單：docs/workorders/20261205_v22.2修補版_來源等級規則與文字更正.md（chat 端派工；分支 claude/v22-2-patch-grades）"
EVD = "docs/evidence/20261205_來源等級與月度補登/README.md"
DEC_ID = "SL73-01"
DEC_BY = ("Andy 2026-12-05 16:33「照预设继续做」（對 12-04 回覆的兩題：下游快照「各模型下次改版時換」＝本單不動 company-models；"
          "來源等級規則「官方頁的搜尋摘錄與網頁摘要工具的讀數都給 2；只有一次讀數的給 3」）")
EID = ["E575", "E576", "E577"]
RULE = ("G0-7a：以工具讀頁時的等級——(i) 官方或一手頁面的句子，經搜尋結果的逐字摘錄讀到：2；(ii) 以網頁摘要工具（WebFetch 等，回傳的是摘要、非逐字原文）讀到，"
        "且有兩次獨立讀數相符（不同頁面或不同日期）：2；(iii) 摘要工具只有一次讀數：3；(iv) 1 只給直接讀到原文全文者（下載的原檔、逐字頁面文字）")

# (sheet, SRC_ID, old grade, new grade, reason)
R_I = "G0-7a (i)：官方公告的搜尋結果逐字摘錄"
R_II = "G0-7a (ii)：官方定價頁，WebFetch 摘頁，12-01、12-03 兩次讀數相符"
R_III = "G0-7a (iii)：WebFetch 摘頁只有 12-03 一次讀數（12-05 未再讀；已 Superseded）"
GRADES = ([("SRC_Price", f"SRC_PRC_{i:03d}", 1, 2, R_II) for i in (78, 79, 80)]
          + [("SRC_Price", f"SRC_PRC_{i:03d}", 1, 2, R_I) for i in range(93, 99)]
          + [("SRC_Cap", "SRC_CAP_025", 2, 3, R_III), ("SRC_Cap", "SRC_CAP_026", 2, 3, R_III)])
# stays 2; note only
SECOND_READ = [("SRC_Cap", "SRC_CAP_027"), ("SRC_Cap", "SRC_CAP_028"), ("SRC_Cap", "SRC_CAP_034")]
SECOND_TXT = {"SRC_CAP_027": "Xhigh 50、Max 49，其餘 High 47、Medium 43、Low 39（頁面快照 12-04 18:32 UTC）", "SRC_CAP_028": "Max 44，其餘設定無分數",
              "SRC_CAP_034": "34（預設 xhigh，唯一設定；頁面快照 12-04 22:42 UTC）"}


def _find(ws, sid):
    for r in range(5, ws.max_row + 1):
        if ws.cell(r, 1).value == sid:
            return r
    raise KeyError(sid)


def grades(wb, append_text):
    """A: grade corrections (old-value guard on K; original stays in W with the correction)."""
    n = 0
    for sh, sid, old, new, why in GRADES:
        ws = wb[sh]
        r = _find(ws, sid)
        if ws.cell(r, 11).value == old:
            ws.cell(r, 11).value = new
            append_text(ws.cell(r, 23), f" ｜{V} G0-7a：來源等級 {old} → {new}（{why}；原等級 {old} 保留於此；Decisions {DEC_ID}；{EVD}；{WO}）")
            n += 1
        else:
            assert ws.cell(r, 11).value == new, (sid, ws.cell(r, 11).value)      # already corrected (rebuild from v22.3)
    for sh, sid in SECOND_READ:
        ws = wb[sh]
        r = _find(ws, sid)
        assert ws.cell(r, 11).value == 2, (sid, ws.cell(r, 11).value)
        n += int(append_text(ws.cell(r, 23), f" ｜{V} G0-7a：來源等級維持 2——12-05 第二次讀數相符（WebFetch 摘頁；{SECOND_TXT[sid]}），符合 (ii)；Decisions {DEC_ID}；{EVD} 第 1 節"))
    # DB_Evidence P (grade) of the v22.2 rows that carry the changed price grade: append, never overwrite
    return n


def evidence_grade_note(wb, append_text):
    ws = wb["DB_Evidence"]
    n = 0
    for r in range(5, ws.max_row + 1):
        if ws.cell(r, 1).value == "E571" and ws.cell(r, 16).value is not None:
            n += int(append_text(ws.cell(r, 16), f"｜{V} G0-7a：牌價等級 1 → 2（(i) 搜尋結果逐字摘錄；SRC_PRC_093–098；Decisions {DEC_ID}）；指數等級 2 不變"))
    return n


# ================================================================== B: text corrections (all guarded by the old text)
E573_OLD = "官方稱 6.2 token 效率較高（E572，未量化），若屬實則成本側應下降、毛利不會轉負那麼多。"
E573_NEW = "官方稱 6.2 token 效率較高（E572，未量化）；token 效率是每任務 token 數，與每百萬 token 的毛利不同口徑，不能據此推論成本側。"
E573_MARK = "｜原（v22.2，已撤回）："
STRAY = "｜原（v22.1 前）：；"
G282_V221 = "主要差距來自 Astra：GPT-6 Astra（10／50）比 2025 下半年的頂層（GPT-5，1.25／10）貴得多；Luna、Sol 兩層差不到 10%"
G282_FIX_BAD_TAIL = "｜原（v22.1 前）：GPT-6 Astra（10／50）比 2025 下半年的頂層（v22.2 起現行 Astra 牌價為 GPT-6.2 的 8／40；本句其餘論斷不變）"
G282_NOTE = f"｜{V} 註：v22.2 起現行 Astra 牌價為 GPT-6.2 的 8／40，故上句改寫為「GPT-6.2 Astra（8／40）」；本句其餘論斷不變；原句逐字取自 v22.1 檔（model/archive/20261203_Tokenomics_v22.1.xlsx）"


def text_fixes(wb):
    log = []
    ws = wb["DB_Evidence"]
    for r in range(5, ws.max_row + 1):
        if ws.cell(r, 1).value == "E573":
            s = str(ws.cell(r, 11).value)
            if E573_MARK not in s:
                assert E573_OLD in s, s
                ws.cell(r, 11).value = s.replace(E573_OLD, E573_NEW, 1) + E573_MARK + E573_OLD
                log.append(f"{V} text DB_Evidence!K{r} (E573)")
    ci = wb["Cap_In"]
    for ref in ("M51", "M58"):
        s = str(ci[ref].value)
        if STRAY in s:
            ci[ref].value = s.replace(STRAY, "｜原（v22.1 前）：", 1)
            log.append(f"{V} text Cap_In!{ref}")
    s = str(ci["G282"].value)
    if G282_FIX_BAD_TAIL in s:
        head = s.split("｜原（v22.1 前）：", 1)[0]
        assert head == "主要差距來自 Astra：GPT-6.2 Astra（8／40）比 2025 下半年的頂層（GPT-5，1.25／10）貴得多；Luna、Sol 兩層差不到 10%", head
        ci["G282"].value = head + "｜原（v22.1 前）：" + G282_V221 + G282_NOTE
        log.append(f"{V} text Cap_In!G282")
    return log


# ================================================================== C: DB_Evidence E575–E577, Decisions SL73-01
def _ev(eid, claim, src, tag, param, then, new, verdict, note, status, sids, affected, grade, stance, d15):
    return [eid, DATE, claim, src, tag, param, then, new, verdict, V, note + "｜" + WO, status, sids, DASH, affected, grade, stance, d15]


EVID = [
    _ev(EID[0], "Gemini 3.8 Flash 的 2027-01-01 牌價（輸入 0.75 → 1.50、輸出 3.75 → 7.50，共兩個價）是推廣價（introductory price）到期，不是調價",
        "Google 官方部落格 blog.google/innovation-and-ai/models-and-research/gemini-models/3-8-flash-and-3-8-flash-cyber/（搜尋結果逐字摘錄原句；2026-12-05 chat 端讀取）；"
        f"二手一致：lindy.ai、eesel.ai、codersera、digitalapplied、layer3labs、techjacksolutions、hejlsvigconsulting、felloai；證據檔 {EVD} 第 2 節",
        "Interested-party（Google 官方牌價與腳註）", "不進模型（Gemini 3.8 Flash 不在 Cap_In 候選列；Block 5 對照與 L 反方證據的分類）",
        "—", "3.8 Flash 以與 3.7 Flash 相同的 introductory price 0.75／3.75 上市；腳註：introductory price 於 2026-12-31 到期，2027-01-01 起 1.50／7.50",
        "促銷到期（類 d），不作 L 反方證據",
        "12-01 月度 A 段第 3 節第 2 點的待查事項結案。官方腳註明寫 introductory price 到期，與 12-01 月度所列 Argon 推廣價到期（SRC_PRC_090–092，Alt）同類。"
        "hejlsvigconsulting 另稱 3.6 Flash 於 7-21 以 1.50／7.50 上市、8 月隨 3.7 Flash 減半並稱 introductory price（只此一源，未核，不採）。不改任何值",
        "已處理", DASH, DASH, 2, "利害關係方", "只並列（不改值）｜v22.3 新增列"),
    _ev(EID[1], "Gemini 4 Argon 每任務輸出 token 約 62K（AA 2026-09-30 文章；當時為指數 v4.x 口徑）；同文 GPT-6 Astra max 27K",
        f"Artificial Analysis 文章 artificialanalysis.ai/articles/gemini-4-argon-google-top-three-labs（2026-09-30；12-01 月度 A 段已讀；證據檔 {EVD} 第 3 節）",
        "Verified-measured（第三方；指數 v4.x 口徑）", "Block 5 每任務成本（對照）；不進模型", "—",
        "Argon 約 62K 輸出 token／任務（v4.x 口徑）；v5.0.2 口徑只有「跑完指數 113M」", "只並列（Block 5 對照）",
        "不可與 v5.0.2 的 113M 直接相比：v4.x 的 62K 是每任務、v5.0.2 的 113M 是跑完整個指數，且指數版本不同、任務集不同。與 E574 並列即可，不推論成本，不進基準、不改 L、m",
        "已處理", "SRC_CAP_037", DASH, 2, "中立", "只並列｜v22.3 新增列"),
    _ev(EID[2], "Gemini 4 Hydrogen 輸出牌價 7.50 與 9.00 衝突：AA 模型頁（12-03、12-05 兩次讀數）與 layer3labs、felloai 為 1.50／7.50；justinmckelvey.com（約 11 月中）寫輸出 9.00",
        f"Artificial Analysis 模型頁（WebFetch 摘頁，12-03、12-05）；justinmckelvey.com Gemini API Pricing 文（「3.8 Flash is still cheaper on output ($7.50 against $9.00)」）；官方定價頁本次仍未讀到 Hydrogen 列；證據檔 {EVD} 第 4 節",
        "Analogy（二手；官方定價頁未列）", "Cap_In F2 節 Gemini 4 Hydrogen 列、SRC_PRC_087–089", "輸出 7.50（SRC_PRC_089）", "另有一記載輸出 9.00（justinmckelvey.com；單一二手）",
        "未解；維持 7.50；兩值皆不改變任何前緣",
        "Hydrogen 不是任何層級的前緣（指數 54 低於 Sol 門檻 57；在 Luna、Terra 層級比該層自身貴），輸出價取 7.50 或 9.00 都不改變任何前緣與契約數值，故不改值、不新增 Alt 紀錄。"
        "待官方定價頁讀到 Hydrogen 列，或有第二個獨立來源再判斷",
        "待判定", "SRC_PRC_087–089", DASH, 2, "中立", "未解｜v22.3 新增列"),
]


def evidence_append(wb):
    ws = wb["DB_Evidence"]
    have = {ws.cell(r, 1).value for r in range(5, ws.max_row + 1)}
    n = 0
    for row in EVID:
        if row[0] in have:
            continue
        r = max(rr for rr in range(5, ws.max_row + 1) if ws.cell(rr, 1).value not in (None, "")) + 1
        for i, v in enumerate(row):
            put(ws, f"{chr(65 + i)}{r}", v, F_CALC, wrap=i in (2, 3, 4, 5, 6, 7, 8, 10, 14, 17))
        n += 1
    return n


def _decisions():
    return [[DEC_ID, V, "v22.3：來源等級規則 G0-7a 明文化並套用到 SRC 紀錄；文字更正（E573、Cap_In M51／M58／G282）；12-05 月度補登（修補版，不動任何模型數值）",
             "依據：" + DEC_BY + "。(1) 規則：" + RULE + "；等級之外，官方牌價頁免第二來源的規定（W1）不變。文件：docs/stage2_source_check_rules.md。"
             "(2) 套用（只改 SRC 的來源等級欄 K，數值欄不動；原等級逐字保留在同列備註欄 W）：SRC_PRC_078–080（Gemini 4 Argon 牌價）1 → 2；SRC_PRC_093–098（GPT-6.2 Astra／Sol 牌價）1 → 2；"
             "SRC_CAP_025／026（GPT-6.1 Sol 55、GPT-6 Astra 57；Superseded）2 → 3；SRC_CAP_027／028／034 維持 2（備註補 12-05 第二次讀數相符）；其餘 SRC_CAP_024–042、SRC_PRC_081–092 不變（已符合 (ii)）。"
             "(3) 文字更正：DB_Evidence E573 K 刪去「若屬實則成本側應下降、毛利不會轉負那麼多」這個推論，改為「token 效率是每任務 token 數，與每百萬 token 的毛利不同口徑，不能據此推論成本側」，原句移到格末；"
             "Cap_In M51、M58「原（v22.1 前）：」後多出的分號刪除；Cap_In G282 舊句恢復為 v22.1 檔逐字原文，新註另起。"
             "(4) 月度補登：DB_Evidence E575（Gemini 3.8 Flash 2027-01-01 牌價＝推廣價到期，類 d，不作 L 反方證據）、E576（Argon 每任務 62K 輸出 token，v4.x 口徑，只並列）、E577（Hydrogen 輸出牌價 7.50 對 9.00，未解，維持 7.50）。"
             "(5) 不動：所有 IF_／IFW_／L1_ 名稱的值、全部 SRC 值欄、Cap_In 與 Price_Frontier 的數值格、company-models 下游快照（各模型下次改版時換）。",
             DATE, DEC_BY, "v22.3 已建",
             "SRC_Price K（078–080、093–098）／W；SRC_Cap K（025／026）／W（025／026／027／028／034）；DB_Evidence E571 P、E573 K、E575–E577；Cap_In M51／M58／G282；Decisions SL73-01；README；Load_Bearing!C3；docs/stage2_source_check_rules.md",
             WO, "否"]]


def decisions_append(wb):
    import v1410
    ws = wb["Decisions"]
    have = {ws.cell(r, 1).value for r in range(5, ws.max_row + 1)}
    return v1410.decisions_append(wb, [x for x in _decisions() if x[0] not in have])


def apply(wb, append_text):
    log = {"grades": grades(wb, append_text), "evidence_p": evidence_grade_note(wb, append_text), "text": text_fixes(wb),
           "evidence": evidence_append(wb), "decisions": decisions_append(wb)}
    return log


# ================================================================== Load_Bearing!C3, README
def load_bearing_date(wb):
    ws = wb["Load_Bearing"]
    assert str(ws["A3"].value).startswith("建置日"), ws["A3"].value
    d = VERSION.split("_", 1)[0]
    put(ws, "C3", f"{d[:4]}-{d[4:6]}-{d[6:]}", F_CALC)


_prev = v22200.README_VERSION.split("_Tokenomics_", 1)[1]
README_VERSION = (VERSION + "（修補版，底版 v22.2：" + WO + "——v22.3：只動治理欄、說明文字與 DB_Evidence，不動任何模型數值：來源等級規則 G0-7a 明文化並套用（SRC_PRC_078–080、093–098 1 → 2；SRC_CAP_025／026 2 → 3；"
                  "原等級保留於同列備註欄）；DB_Evidence E573 K 撤回一個推論（原句移到格末）、Cap_In M51／M58 分號與 G282 舊句逐字還原；DB_Evidence E575–E577（12-05 月度補登）；Decisions SL73-01。）以下為 " + _prev)
README_TITLE = V + v22200.README_TITLE[len(v22200.V):]
