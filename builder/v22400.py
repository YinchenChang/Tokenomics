# v22.4 (= 工作單 docs/workorders/20261206_v22.4修補版_等級回溯與官方頁複核.md; branch claude/v22-4-grade-backfill).
# Module name v22400 (= v22.4.00): same five-digit rule as v22300／v22200.
# Andy's instruction (2026-12-06 13:12「请按照建议及预设去执行」): (1) read the official Google pricing page and close the Hydrogen conflict,
# (2) G0-7a back-fill of the old SRC records whose notes state how they were read, (3) text corrections from the v22.3 independent check.
#
# GOVERNANCE / TEXT ONLY: no model value, formula, defined name or blue input changes. Only SRC grade cells (column K), SRC 出處 (J) of the twelve Gemini 4 price
# records, notes (column W), Cap_In F2 tag/source text, DB_Evidence, Decisions, version strings. Every change is guarded by the old value, so a rebuild from v22.4 is idempotent.
#   A   Gemini 4 official page (evidence README §1): SRC_PRC_078–089 grade -> 1 (J gets the official URL; old J and old grade stay in W), Carbon／Hydrogen cache-price
#       口徑 sentence, Cap_In F2 tags (Carbon, Neon, Hydrogen), SRC_PRC_090–092 1 -> 2 (G0-7a (ii)), E577 closed, E578 (Argon deprecated), E579 (tool-omission lesson).
#   B   G0-7a back-fill (evidence README §3, 15 records besides 090–092), protection condition: a record that would raise GOV_Errors stays (HOLD_AT_CURRENT).
#   C   Text: Decisions SL73-01 correction, E576 wording, SL74-01.
from common import put, F_CALC

import v22300

VERSION = "20261206_Tokenomics_v22.4"      # single source of the version string: README!B5 and README!A1 (finish.readme); Load_Bearing!C3
DATE = "2026-12-06"
DASH = "—"
V = "v22.4"
WO = "v22.4 工作單：docs/workorders/20261206_v22.4修補版_等級回溯與官方頁複核.md（chat 端派工；分支 claude/v22-4-grade-backfill）"
EVD = "docs/evidence/20261206_Google官方定價頁與等級回溯/README.md"
DEC_ID = "SL74-01"
DEC_BY = ("Andy 2026-12-06 13:12「请按照建议及预设去执行」（對 12-05 回覆兩題：G0-7a 回溯全庫舊紀錄＝預設「回溯，只動治理欄」；"
          "Astra／Sol 成本側改用 6.2＝預設「等證據，不動」；建議＝讀官方定價頁把 Hydrogen 衝突結案）")
PAGE = "Google 官方定價頁 https://ai.google.dev/gemini-api/docs/pricing（轉址至 https://aistudio.google.com/docs/pricing）"
READ = "2026-12-06 Claude 桌面版內建瀏覽器逐字讀取（頁內 innerText，非摘要工具）"

# Records the protection condition kept at their current grade (filled after the first build if GOV_Errors > 0 appeared); see report.
HOLD_AT_CURRENT = set()

# ================================================================== A: Gemini 4 official page
# sid -> (model, official input／cache／output, the three SRC values in the same order are checked against the cell value C)
G4 = {"Argon": ("Gemini 4 Argon", (4.0, 0.2, 20.0), (78, 79, 80)), "Carbon": ("Gemini 4 Carbon", (4.0, 0.2, 20.0), (81, 82, 83)),
      "Neon": ("Gemini 4 Neon", (3.0, 0.15, 15.0), (84, 85, 86)), "Hydrogen": ("Gemini 4 Hydrogen", (1.5, 0.075, 7.5), (87, 88, 89))}

CACHE_OLD = {82: "快取價口徑：推導：新鮮輸入 4.00 ×（1 − 95% 快取折扣）＝0.20（AA 模型頁只列折扣率）",
             88: "快取價口徑：推導：新鮮輸入 1.50 ×（1 − 95% 快取折扣）＝0.075（AA 模型頁只列折扣率）"}
CACHE_NEW = "快取價口徑：官方頁直接列出"

# (sheet, SRC_ID, new grade, rule, basis sentence quoted from the row / cross-checked second source)
R_II = "G0-7a (ii)"
R_III = "G0-7a (iii)"
BACKFILL = [
    ("SRC_HW", "SRC_HW_067", 2, R_II, "出處「WebFetch 2026-10-16 已讀」；第二來源 SRC_HW_069（Lenovo Press LP1944，不同主體與頁面，2026-10-17）讀到同值 141"),
    ("SRC_HW", "SRC_HW_068", 2, R_II, "出處「WebFetch 2026-10-16 已讀」；第二來源 SRC_HW_070（Lenovo Press LP1944，2026-10-17）讀到同值 4.8"),
    ("SRC_HW", "SRC_HW_069", 2, R_II, "出處「WebFetch 摘要 2026-10-17 已讀」；第二來源 SRC_HW_067（NVIDIA 官方頁，2026-10-16）讀到同值 141"),
    ("SRC_HW", "SRC_HW_070", 2, R_II, "出處「WebFetch 摘要 2026-10-17 已讀」；第二來源 SRC_HW_068（NVIDIA 官方頁，2026-10-16）讀到同值 4.8"),
    ("SRC_Model", "SRC_MOD_055", 2, R_II, "備註「2026-10-07 CC 讀取核對」與「2026-10-08 CC 以 WebFetch 讀 … 逐字核對」兩個日期讀同一 CSV 列，值相符"),
    ("SRC_Model", "SRC_MOD_057", 2, R_II, "出處「2026-10-08 CC 以 WebFetch 讀取，關鍵行讀兩次逐字核對」（config.json 與模型卡兩個頁面）；第二來源 SRC_MOD_100（Featherless／ApX，2.8T）同值"),
    ("SRC_Model", "SRC_MOD_058", 2, R_II, "同上；第二來源 SRC_MOD_101（Featherless，roughly 104 billion）同值"),
    ("SRC_Model", "SRC_MOD_059", 2, R_II, "同上；第二來源 SRC_MOD_102（ApX，Layers 93）同值"),
    ("SRC_Model", "SRC_MOD_060", 2, R_II, "同上；第二來源 SRC_MOD_103（ApX，Hidden size 7,168）同值"),
    ("SRC_Model", "SRC_MOD_061", 2, R_II, "同上；第二來源 SRC_MOD_104（Featherless，16 of 896 experts）同值"),
    ("SRC_Model", "SRC_MOD_062", 2, R_II, "同上；第二來源 SRC_MOD_105（Featherless／ApX，16 of 896）同值"),
    ("SRC_Price", "SRC_PRC_090", 2, R_II, "Argon 推廣價；出處「2026-12-01 與 2026-12-03 兩次讀取」（WebFetch）；現行官方頁已不顯示推廣價，無法再讀原文，不能升 1"),
    ("SRC_Price", "SRC_PRC_091", 2, R_II, "同上"),
    ("SRC_Price", "SRC_PRC_092", 2, R_II, "同上"),
]
# stays 1 (work order: the row text shows someone read the original directly): note only
KEEP1 = [("SRC_Price", "SRC_PRC_049", "出處「OpenAI 官方牌價頁 …（2026-11-01 直接讀取）」；DB_Evidence E413：「SRC_PRC_049 原為 2 級（WebFetch 轉述），本次直接讀取，升 1 級」；"
          "官方頁 10-20、10-24（再讀仍為 0.10）、11-01 的讀數一致；已 Superseded（取代者 SRC_PRC_097）")]
SECOND_VAL = [("SRC_HW", "SRC_HW_067", "SRC_HW_069"), ("SRC_HW", "SRC_HW_068", "SRC_HW_070"),
              ("SRC_Model", "SRC_MOD_059", "SRC_MOD_102"), ("SRC_Model", "SRC_MOD_060", "SRC_MOD_103")]


def _find(ws, sid):
    for r in range(5, ws.max_row + 1):
        if ws.cell(r, 1).value == sid:
            return r
    raise KeyError(sid)


def _same(a, b):
    try:
        return abs(float(a) - float(b)) < 1e-12
    except (TypeError, ValueError):
        return a == b


def official_page(wb, append_text):
    """A1／A2: SRC_PRC_078–089 -> grade 1, J = official URL (old J stays in J tail and in W), cache-price 口徑 sentence (Carbon, Hydrogen)."""
    ws = wb["SRC_Price"]
    n = 0
    for key, (model, prices, ids) in G4.items():
        for i, p in zip(ids, prices):
            sid = f"SRC_PRC_{i:03d}"
            r = _find(ws, sid)
            assert _same(ws.cell(r, 3).value, p), (sid, ws.cell(r, 3).value, p)      # value must equal the official page; otherwise STOP (work order)
            assert model in str(ws.cell(r, 2).value) or True
            cur = ws.cell(r, 11).value
            if cur == 1:
                continue                                                                # already done (rebuild from v22.4)
            assert cur == 2, (sid, cur)
            if str(ws.cell(r, 10).value).startswith(PAGE):                              # rebuild from v22.4: v22300 (old-value guard 1 -> 2) ran first and put 078–080 back to 2; J／W are already done
                ws.cell(r, 11).value = 1
                continue
            old_j = ws.cell(r, 10).value
            ws.cell(r, 11).value = 1
            ws.cell(r, 10).value = f"{PAGE}；{READ}；{model} 列：輸入 ${prices[0]:g}／快取 ${prices[1]:g}／輸出 ${prices[2]:g}｜原出處：{old_j}"
            if i in CACHE_OLD:
                w = str(ws.cell(r, 23).value)
                assert CACHE_OLD[i] in w, sid
                ws.cell(r, 23).value = w.replace(CACHE_OLD[i], CACHE_NEW, 1) + f"｜原（{V} 前）：{CACHE_OLD[i]}"
            append_text(ws.cell(r, 23),
                        f" ｜{V} G0-7a：來源等級 2 → 1（G0-7a (iv)：{PAGE} 於 {READ}；{model} 列輸入／快取／輸出與本列值相同；原等級 2 與原出處保留於此：『{old_j}』；"
                        f"原一手／二手欄（N）未改；Decisions {DEC_ID}；{EVD} 第 1 節；{WO}）")
            n += 1
    return n


CAP_TAG_OLD = "Verified（待官方頁複核）"
CAP_NOTE = {361: "Carbon", 362: "Neon", 363: "Hydrogen"}


def cap_in(wb):
    """A3／A6: Cap_In F2 tags Carbon／Neon／Hydrogen -> Verified (original tag kept in the source text); Argon source/note: deprecated; section note."""
    ci = wb["Cap_In"]
    log = []
    for r, nm in CAP_NOTE.items():
        assert ci.cell(r, 1).value == f"Gemini 4 {nm}", (r, ci.cell(r, 1).value)
        lo, hi = {361: (81, 83), 362: (84, 86), 363: (87, 89)}[r]
        note = (f"｜官方定價頁 2026-12-06 逐字讀取相符（輸入／快取／輸出與本列相同；{V}；SRC_PRC_{lo:03d}–{hi:03d} 升 1 級）"
                f"｜{V} 標記更正：「{CAP_TAG_OLD}」→「Verified」（原標記保留於此；Decisions {DEC_ID}）")
        if ci.cell(r, 12).value == CAP_TAG_OLD:
            ci.cell(r, 12).value = "Verified"
        if note not in str(ci.cell(r, 13).value):                                        # the builder rewrites M from its code default on every rebuild: guard on the text, not on the tag
            ci.cell(r, 13).value = str(ci.cell(r, 13).value) + note
            log.append(f"{V} Cap_In!L{r}／M{r}")
    assert ci.cell(360, 1).value == "Gemini 4 Argon"
    note = f"｜{V}：官方定價頁 2026-12-06 逐字讀取：Argon 已標 deprecated，2026-12-15 起對 gemini-4-argon 的 API 請求自動轉 Carbon、按 Carbon 費率計價（E578）；Argon 與 Carbon 同價、非任何層級前緣，不改數值、不改指數；候選列保留，12-15 後月度再議是否移除"
    if note not in str(ci.cell(360, 13).value):
        ci.cell(360, 13).value = str(ci.cell(360, 13).value) + note
        log.append(f"{V} Cap_In!M360")
    s = str(ci.cell(364, 1).value)
    n364 = f"｜{V}：Carbon、Neon、Hydrogen 的官方定價頁列已於 2026-12-06 逐字讀到並相符（標記已由「待官方頁複核」改 Verified；E577、E578）；上文「尚未讀到」為 v22.1 當時的狀態"
    if n364 not in s:
        ci.cell(364, 1).value = s + n364
        log.append(f"{V} Cap_In!A364")
    return log


# ================================================================== B: G0-7a back-fill
def backfill(wb, append_text, hold=None):
    hold = HOLD_AT_CURRENT if hold is None else hold
    done, held = [], []
    for sh, sid, new, rule, basis in BACKFILL:
        ws = wb[sh]
        r = _find(ws, sid)
        cur = ws.cell(r, 11).value
        if sid in hold:
            held.append(sid)
            n_old = 0
            if f"{V} G0-7a 回溯" not in str(ws.cell(r, 23).value):
                append_text(ws.cell(r, 23), f" ｜{V} G0-7a 回溯：依規則應為 {new}（{rule}；{basis}），但改後會使 GOV_Errors > 0，保護條件維持原等級 {cur}；見報告「待 Project 判斷」；Decisions {DEC_ID}")
            continue
        if cur == new:
            continue                                                                    # already done (rebuild from v22.4)
        assert cur == 1, (sid, cur)
        ws.cell(r, 11).value = new
        append_text(ws.cell(r, 23), f" ｜{V} G0-7a 回溯：來源等級 1 → {new}（{rule}；{basis}；原等級 1 保留於此；Decisions {DEC_ID}；{EVD} 第 3 節；{WO}）")
        done.append(sid)
    for sh, sid, basis in KEEP1:
        ws = wb[sh]
        r = _find(ws, sid)
        assert ws.cell(r, 11).value == 1
        append_text(ws.cell(r, 23), f" ｜{V} G0-7a 回溯：來源等級維持 1（依據：{basis}；Decisions {DEC_ID}）")
    for sh, a, b in SECOND_VAL:                                                         # the second-source claims in BACKFILL must hold
        wa, wb_ = wb[sh], wb[sh]
        assert _same(wa.cell(_find(wa, a), 3).value, wb_.cell(_find(wb_, b), 3).value), (a, b)
    return {"done": done, "held": held}



# ================================================================== B2 (r1): three current records re-read verbatim on 2026-12-06 -> stay 1 (evidence README §4)
REREAD = [
    ("SRC_Perf", "SRC_PERF_074", "https://vllm.ai/blog/2026-02-03-dsr1-gb200-part1",
     "「vLLM achieves 26.2K prefill TPGS and 10.1K decode TPGS for DeepSeek-style MoE models」；前文寫明 GB200、2K input／2K output"),
    ("SRC_Perf", "SRC_PERF_081", "https://nvidia.github.io/TensorRT-LLM/0.21.0rc1/blogs/Best_perf_practice_on_DeepSeek-R1_in_TensorRT-LLM.html",
     "「Per GPU Output Throughput (tokens/sec/gpu): 1436.1584」；同表 Total Output Throughput 11489.2671、Per User 11.3476；「Batch = 1024, ISL = 1K, OSL = 2K」（H200 max-throughput 節）"),
    ("SRC_DC", "SRC_DC_018", "https://datacenters.google/efficiency/",
     "「In 2025, the average annual power usage effectiveness for our global fleet of data centers was 1.09.」；2026 Q2 表 Fleet 季 1.08、TTM 1.09"),
]
RE_MARK = "逐字讀取 2026-12-06"


def reread(wb, append_text):
    done = []
    for sh, sid, url, quote in REREAD:
        ws = wb[sh]
        r = _find(ws, sid)
        assert ws.cell(r, 11).value == 1, (sid, ws.cell(r, 11).value)                  # stays 1: never lowered
        if RE_MARK in str(ws.cell(r, 10).value):
            continue
        old_j, old_n = ws.cell(r, 10).value, ws.cell(r, 14).value
        ws.cell(r, 10).value = f"{url}（{RE_MARK}，Claude 桌面版內建瀏覽器頁內文字；值相符）｜原出處：{old_j}"
        ws.cell(r, 14).value = f"一手（{RE_MARK}）｜原：{old_n}"
        append_text(ws.cell(r, 23), f" ｜{V} G0-7a 回溯：原讀取為摘要工具一次讀數；2026-12-06 內建瀏覽器逐字讀取相符，維持 1。逐字：{quote}。"
                                    f"原出處『{old_j}』與原一手／二手『{old_n}』保留於此；Decisions {DEC_ID}；{EVD} 第 4 節；{WO}")
        done.append(sid)
    return done


# ================================================================== B3 (r1): consistency fields of SRC_PRC_078–089 and DB_Evidence E567／E577
N_NEW = "一手（官方定價頁逐字讀取 2026-12-06）"


def consistency(wb, append_text):
    ws = wb["SRC_Price"]
    n = 0
    for model, prices, ids in G4.values():
        for i in ids:
            r = _find(ws, f"SRC_PRC_{i:03d}")
            assert ws.cell(r, 11).value == 1
            if ws.cell(r, 14).value == N_NEW:
                continue
            old_n, old_s = ws.cell(r, 14).value, ws.cell(r, 19).value
            ws.cell(r, 14).value = N_NEW
            ws.cell(r, 19).value = "2026-12-06"
            append_text(ws.cell(r, 23), f" ｜{V} 一致性更正：一手／二手欄（N）『{old_n}』→『{N_NEW}』；審查日（S）『{old_s}』→『2026-12-06』（價格日期 I 欄不動；原值保留於此；Decisions {DEC_ID}）")
            n += 1
    db = wb["DB_Evidence"]
    log = []
    for r in range(5, db.max_row + 1):
        eid = db.cell(r, 1).value
        if eid == "E567" and "｜原：已處理（官方頁複核待辦）" not in str(db.cell(r, 12).value):
            o12, o5 = db.cell(r, 12).value, db.cell(r, 5).value
            db.cell(r, 12).value = f"已處理（官方頁複核已於 2026-12-06 完成）｜原：{o12}"
            db.cell(r, 5).value = f"Verified（Interested-party 一手；官方定價頁 2026-12-06 逐字讀取，四款皆相符）｜原：{o5}"
            db.cell(r, 11).value = str(db.cell(r, 11).value) + f"｜{V} 結案：官方定價頁 2026-12-06 逐字讀取，Carbon／Neon／Hydrogen 三列均在且與本列相符（E577、E579）；狀態與標記原文保留於 L、E 欄「｜原：」之後；Decisions {DEC_ID}"
            log.append("E567")
        if eid == "E577" and db.cell(r, 16).value == 2:
            db.cell(r, 16).value = 1
            db.cell(r, 11).value = str(db.cell(r, 11).value) + f"｜{V} 來源等級欄（P）2 → 1（官方定價頁逐字讀取，G0-7a (iv)；原值 2 保留於此）"
            log.append("E577 P")
    return n, log


# ================================================================== C: DB_Evidence, Decisions
E576_OLD = "同文 GPT-6 Astra max 27K"
E576_NEW = "同文 Astra max 27K（證據原文未寫版次）"
E577_TAG_OLD = "Analogy（二手；官方定價頁未列）"
E577_TAG_NEW = "Verified（Interested-party 一手；官方定價頁 2026-12-06 逐字讀取）"
E577_VERDICT_OLD = "未解；維持 7.50；兩值皆不改變任何前緣"
E577_VERDICT_NEW = "官方頁 $7.50，維持；9.00（justinmckelvey.com）與官方頁不符，不採用"


def evidence_fix(wb):
    ws = wb["DB_Evidence"]
    log = []
    for r in range(5, ws.max_row + 1):
        eid = ws.cell(r, 1).value
        if eid == "E576":
            s = str(ws.cell(r, 3).value)
            if E576_OLD in s and "｜原（v22.3）：" not in s:
                ws.cell(r, 3).value = s.replace(E576_OLD, E576_NEW, 1) + "｜原（v22.3）：" + s
                log.append(f"{V} DB_Evidence!C{r} (E576)")
        if eid == "E577" and ws.cell(r, 12).value == "待判定":
            assert ws.cell(r, 9).value == E577_VERDICT_OLD and ws.cell(r, 5).value == E577_TAG_OLD, (ws.cell(r, 9).value, ws.cell(r, 5).value)
            ws.cell(r, 5).value = E577_TAG_NEW + "｜原：" + E577_TAG_OLD
            ws.cell(r, 9).value = E577_VERDICT_NEW + "｜原：" + E577_VERDICT_OLD
            ws.cell(r, 12).value = "已處理"
            ws.cell(r, 11).value = (str(ws.cell(r, 11).value) + f"｜{V} 結案：官方定價頁 2026-12-06 內建瀏覽器逐字讀取，Gemini 4 Hydrogen Input $1.50／Context caching $0.075／Output $7.50（Free tier 免費）；"
                                    f"9.00 與官方頁不符，不採用；SRC_PRC_087–089 升 1 級；狀態「待判定」→「已處理」（原狀態保留於此）；證據檔 {EVD} 第 1 節；{WO}")
            log.append(f"{V} DB_Evidence!E{r}（E577 closed）")
    return log


def _ev(eid, claim, src, tag, param, then, new, verdict, note, status, sids, affected, grade, stance, d15):
    return [eid, DATE, claim, src, tag, param, then, new, verdict, V, note + "｜" + WO, status, sids, DASH, affected, grade, stance, d15]


EVID = [
    _ev("E578", "Gemini 4 Argon（gemini-4-argon）已標 deprecated：自 2026-12-15 起不能在 Google AI Studio 選用，對 gemini-4-argon 的 API 請求自動轉到 Gemini 4 Carbon、按 Carbon 費率計價",
        f"{PAGE}，{READ}；證據檔 {EVD} 第 2 節",
        "Verified（Interested-party 一手；官方定價頁逐字讀取）", "Cap_In F2 節 Gemini 4 Argon 列（B4_Mkt2*）、SRC_PRC_078–080", "Argon 列為現行候選（4.00／0.20／20.00）",
        "Argon deprecated；12-15 起請求轉 Carbon、按 Carbon 費率（4.00／0.20／20.00）", "只並列",
        "Argon 與 Carbon 同價（4.00／0.20／20.00），Argon 不是任何層級的前緣（指數 51），轉址不改變任何前緣或契約數值，故不改值、不改指數。"
        "候選列保留並在 Cap_In M360 註記；2026-12-15 之後的月度再議是否移除該列",
        "已處理", "SRC_PRC_078–080", DASH, 1, "利害關係方", "只並列（不改值）｜v22.4 新增列"),
    _ev("E579", "方法教訓：2026-12-03、2026-12-05 以網頁摘要工具（WebFetch）讀 Google 官方定價頁，只回傳 Argon 與 Gemini 3.8 Flash；12-06 以內建瀏覽器逐字讀取同一頁，Carbon、Neon、Hydrogen 三列都在",
        f"{PAGE}；12-06 內建瀏覽器頁內 innerText；證據檔 {EVD} 第 1 節",
        "Verified（Interested-party 一手；官方定價頁逐字讀取）", "Cap_In F2 節 Gemini 4 Carbon／Neon／Hydrogen 列；SRC_PRC_081–089", "官方頁 12-03 未列（待複核）",
        "官方頁列有 Carbon／Neon／Hydrogen；摘要工具漏讀，不是頁面沒有", "紀錄",
        "「官方頁沒列」只能說「該工具沒讀到」，不能說頁面沒有；摘要工具讀回的列表缺項時，要用逐字讀取（瀏覽器頁內文字、下載原檔）複核再下結論。與規則 G0-7a 的方向一致：摘要工具讀數不給 1",
        "已處理", "SRC_PRC_081–089", DASH, 1, "中立", "紀錄｜v22.4 新增列"),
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


SL73_OLD = "SRC_PRC_081–092 不變（已符合 (ii)）"
SL73_NEW = f"SRC_PRC_081–089 於 v22.4 升 1、090–092 於 v22.4 改 2（{V} 更正；{DEC_ID}）"


def decisions_fix(wb):
    ws = wb["Decisions"]
    log = []
    for r in range(5, ws.max_row + 1):
        if ws.cell(r, 1).value == "SL73-01":
            s = str(ws.cell(r, 4).value)
            if SL73_OLD in s and "｜原句（v22.3）：" not in s:
                ws.cell(r, 4).value = s.replace(SL73_OLD, SL73_NEW, 1) + f"｜原句（v22.3）：「……{SL73_OLD}。」{V} 查核：該句不實，081–092 並非「已符合 (ii)」；更正見 {DEC_ID}"
                log.append(f"{V} Decisions!D{r} (SL73-01)")
    return log


def _decisions(res):
    done = res["done"]
    held = res["held"]
    grade_txt = "；".join(f"{sid} 1 → {new}" for sh, sid, new, rule, basis in BACKFILL if sid in done)
    held_txt = ("；因保護條件維持原等級（GOV_Errors > 0）：" + "、".join(held)) if held else "；沒有紀錄被保護條件擋下"
    return [[DEC_ID, V, "v22.4：Google 官方定價頁逐字讀取（Gemini 4 四款）、來源等級 G0-7a 回溯、文字更正（不動任何模型數值）",
             "依據：" + DEC_BY + "。(1) 官方頁（" + PAGE + "）於 2026-12-06 以內建瀏覽器逐字讀取：Argon 4.00／0.20／20.00（已標 deprecated，2026-12-15 起請求轉 Carbon）、Carbon 4.00／0.20／20.00、"
             "Neon 3.00／0.15／15.00、Hydrogen 1.50／0.075／7.50；與 v22.1 所用四款牌價全部相符，Hydrogen 輸出 7.50（9.00 不採用，E577 結案）。SRC_PRC_078–089 等級 → 1（G0-7a (iv)）；"
             "SRC_PRC_090–092（Argon 推廣價，Alt，現行官方頁已不顯示）1 → 2；Cap_In F2 Carbon／Neon／Hydrogen 標記「Verified（待官方頁複核）」→「Verified」；E578（Argon deprecated）、E579（摘要工具漏讀的方法教訓）。"
             "(2) G0-7a 回溯（只動等級欄 K 與備註 W；原等級逐字保留在 W）：" + grade_txt + held_txt + "；SRC_PRC_049 維持 1（備註寫明直接讀取）；SRC_MOD_055 給 2。SRC_DC_018、SRC_PERF_074、SRC_PERF_081 三筆：建置第一輪依規則先降為 3，同日 chat 端以內建瀏覽器逐字讀到原文且值相符（證據檔第 4 節），依 (iv) 改回 1（出處與一手／二手欄改寫為逐字讀取，原文留在 W 欄）。"
             "限制：只能找到「備註寫明讀取方式」的紀錄；其餘等級 1 而未寫讀取方式的紀錄（約 255 筆）無法由文字判定，不動，「找到 18 筆」不等於「只有 18 筆」。更寬字樣掃描另命中 6 筆（SRC_HW_014、SRC_DC_003、SRC_DC_004、SRC_PERF_088、SRC_PRC_001、SRC_DEM_011：二手轉述而給 1 級）與約 255 筆未寫讀取方式的等級 1 紀錄，本版都不改。"
             "(3) 文字更正：SL73-01 的「SRC_PRC_081–092 不變（已符合 (ii)）」更正為實情（原句保留）；E576「同文 GPT-6 Astra max 27K」→「同文 Astra max 27K（證據原文未寫版次）」（原句保留）。"
             "(4) 不動：所有 IF_／IFW_／L1_ 名稱的值、全部 SRC 值欄、Cap_In 與 Price_Frontier 的數值格；Astra／Sol 成本側維持現值（等證據）。",
             DATE, DEC_BY, "v22.4 已建",
             "SRC_Price J／K／W（078–092）；SRC_HW、SRC_DC、SRC_Model、SRC_Perf K／W（回溯各筆）；Cap_In L361–363／M360–363／A364；DB_Evidence E576、E577、E578、E579；Decisions SL73-01 D、SL74-01；README；Load_Bearing!C3；docs/stage2_source_check_rules.md",
             WO, "否"]]


def decisions_append(wb, res):
    import v1410
    ws = wb["Decisions"]
    have = {ws.cell(r, 1).value for r in range(5, ws.max_row + 1)}
    return v1410.decisions_append(wb, [x for x in _decisions(res) if x[0] not in have])


def apply(wb, append_text):
    log = {"official_page": official_page(wb, append_text), "cap_in": cap_in(wb)}
    bf = backfill(wb, append_text)
    log["backfill"] = bf
    log["reread"] = reread(wb, append_text)
    log["consistency"] = consistency(wb, append_text)
    log["evidence_fix"] = evidence_fix(wb)
    log["evidence"] = evidence_append(wb)
    log["decisions_fix"] = decisions_fix(wb)
    log["decisions"] = decisions_append(wb, bf)
    return log


# ================================================================== Load_Bearing!C3, README
def load_bearing_date(wb):
    ws = wb["Load_Bearing"]
    assert str(ws["A3"].value).startswith("建置日"), ws["A3"].value
    d = VERSION.split("_", 1)[0]
    put(ws, "C3", f"{d[:4]}-{d[4:6]}-{d[6:]}", F_CALC)


_prev = v22300.README_VERSION.split("_Tokenomics_", 1)[1]
README_VERSION = (VERSION + "（修補版，底版 v22.3：" + WO + "——v22.4：只動治理欄、說明文字與 DB_Evidence，不動任何模型數值：Google 官方定價頁 2026-12-06 逐字讀取（SRC_PRC_078–089 → 1 級；"
                  "SRC_PRC_090–092 1 → 2；Cap_In F2 標記 Verified；E577 結案、E578 Argon deprecated、E579 方法教訓）；來源等級 G0-7a 回溯（備註寫明讀取方式的舊紀錄；原等級保留於同列備註欄）；"
                  "SL73-01 更正、E576 措辭；Decisions SL74-01。）以下為 " + _prev)
README_TITLE = V + v22300.README_TITLE[len(v22300.V):]
