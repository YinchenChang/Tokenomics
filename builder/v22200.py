# v22.2 (= 工作單 docs/workorders/20261204_v22.2_GPT-6.2層級牌價與v22.1收尾.md; branch claude/v22-2-gpt62-tiers).
# Module name v22200 (= v22.2.00): same five-digit rule as v22100／v22000.
# Andy's instruction (2026-12-04 15:14「照建議繼續」): J1 Astra tier prices -> GPT-6.2 Astra 8／0.40／40; J2 Sol tier renamed GPT-6.2 Sol (price unchanged).
# Standing decision (2026-09-30): the tiers follow "the currently most representative mainstream model".
#
# MINOR version (SRC Active values change): no contract name is added or removed. Architecture and cost-side parameters, mixes, discount and
# 2025-basis inputs do NOT change (no 6.2 evidence; Assumed carried over).
#   A   Astra tier (Cap_In row 48): label GPT-6 Astra -> GPT-6.2 Astra, K price date -> 2026-11-17; new SRC_PRC_093–095 (8／0.40／40); Cap_In E48／F48／G48 and the
#       section-A cells E6／E7／E8 (the model's tier price inputs) link to them; SRC_PRC_009／010／011 -> Superseded (original values kept).
#   B   Sol tier (row 47): label GPT-6.1 Sol -> GPT-6.2 Sol, K -> 2026-11-17; new SRC_PRC_096–098 (2／0.10／10); E47／F47／G47 and D6／D7／D8 link to them;
#       SRC_PRC_006／049／008 -> Superseded (same values, new source).
#   C   Capability index (AA v5.0.2): new SRC_CAP_041 (Sol 57) and SRC_CAP_042 (Astra 62); Cap_In I47／I48 link to them; SRC_CAP_025／026 -> Superseded.
#   D   v22.1 follow-up: D-1 source grade of SRC_CAP_024–042 (G0-7), D-2 stale text, D-3 Gov_Map GM477／GM478, D-4 Decisions SL71-01 scope, D-5 DB_Evidence E568,
#       D-6 contract document (docs), D-7 new DB_Evidence E571–E574 and Decisions SL72-01 (+ Interface note for IF_GMDefault_Astra).
# Input values are Excel-owned: Cap_In K47／K48 are written only while they still hold the old value; the SRC links come from the gov formula map (asserted old links).
from copy import copy
import re

from common import put, F_CALC, F_NOTE
import v1410
import v22100

VERSION = "20261204_Tokenomics_v22.2"      # single source of the version string: README!B5 and README!A1 (finish.readme); Load_Bearing!C3
DATE = "2026-12-04"
PRICE_DATE = "2026-11-17"
DASH = "—"
V = "v22.2"
WO = "v22.2 工作單：docs/workorders/20261204_v22.2_GPT-6.2層級牌價與v22.1收尾.md（chat 端派工）"
EVD = "docs/evidence/20261204_GPT-6.2_Astra_Sol/README.md"
DEC_ID = "SL72-01"
DEC_BY = ("Andy 2026-12-04 15:14「照建議繼續」（對 12-03 回覆所列判斷題：J1 Astra 層級改用 GPT-6.2 Astra 8／40＝預設「改」；J2 Sol 層級改名 GPT-6.2 Sol＝預設「改名、價不變」）；"
          "層級追蹤「現行最具代表性主流模型」（2026-09-30 決定）")
EID = ["E571", "E572", "E573", "E574"]
OAI_URL = "https://openai.com/index/introducing-gpt-6-2-astra-sol/"
AA_BASE = v22100.AA_BASE
AA_READ = "（2026-12-04 讀取，WebFetch 摘頁，非逐字原文）"
G07 = "1＝一手且已讀原文；2＝二手且已讀，或一手文件轉載；3＝模型內建知識、只見搜尋摘錄、或查核狀態為「待查核」"
SECOND = "免（C1 官方牌價／規格表；Andy 2026-10-20 17:17）"

ROW_SOL, ROW_ASTRA = 47, 48
NAME_OLD = {"Sol": ("GPT-6.1 Sol", "GPT-6.2 Sol"), "Astra": ("GPT-6 Astra", "GPT-6.2 Astra")}

# ---------------------------------------------------------------- labels: the Excel values follow the label back to the builder's key (as v2130.SNAP_MOVES)
SNAP_MOVES = ([(("Cap_In", ("GPT-6.2 Sol", 0), c), ("Cap_In", ("GPT-6 Sol", 0), c)) for c in range(2, 40)]
              + [(("Cap_In", ("GPT-6.2 Astra", 0), c), ("Cap_In", ("GPT-6 Astra", 0), c)) for c in range(2, 40)])

# ---------------------------------------------------------------- A／B data (evidence file section 1)
# (SRC_PRC id, tier, price kind, value, model cells (section A, F section), superseded id, superseded old text)
PRC = [
    ("SRC_PRC_093", "Astra", "新鮮輸入", 8.0, ("E6", "E48"), "SRC_PRC_009"),
    ("SRC_PRC_094", "Astra", "快取輸入", 0.40, ("E7", "F48"), "SRC_PRC_010"),
    ("SRC_PRC_095", "Astra", "輸出（含思考）", 40.0, ("E8", "G48"), "SRC_PRC_011"),
    ("SRC_PRC_096", "Sol", "新鮮輸入", 2.0, ("D6", "E47"), "SRC_PRC_006"),
    ("SRC_PRC_097", "Sol", "快取輸入", 0.10, ("D7", "F47"), "SRC_PRC_049"),
    ("SRC_PRC_098", "Sol", "輸出（含思考）", 10.0, ("D8", "G47"), "SRC_PRC_008"),
]
PRC_IDS = [p[0] for p in PRC]
PRC_SUPERSEDED = {p[5]: p[0] for p in PRC}
CAP = [("SRC_CAP_041", "Sol", 57, "gpt-6-2-sol", "SRC_CAP_025", "Cap_In!I47"), ("SRC_CAP_042", "Astra", 62, "gpt-6-2-astra", "SRC_CAP_026", "Cap_In!I48")]
CAP_SUPERSEDED = {c[4]: c[0] for c in CAP}
GRADE_IDS = [f"SRC_CAP_{i:03d}" for i in range(24, 43)]      # D-1: SRC_CAP_024–040 (v22.1) and the two new records


def _tn(tier):
    return NAME_OLD[tier][1]


# ================================================================== formula map (gov._fm chain): old links asserted, then replaced
LINKS = {}
for _id, _t, _k, _v, (_a, _b), _old in PRC:
    LINKS[f"Cap_In!{_a}"] = (f"={_old}", f"={_id}")
    LINKS[f"Cap_In!{_b}"] = (f"={_old}", f"={_id}")
for _id, _t, _v, _slug, _old, _cell in CAP:
    LINKS[_cell] = (f"={_old}", f"={_id}")


def formula_map(fm):
    fm = dict(fm)
    for k, (old, new) in LINKS.items():
        assert fm.get(k) == old, (k, fm.get(k), old)
        fm[k] = new
    return fm


# ================================================================== SRC records (gov.src_append: only while the ID is absent)
def src_new_records(wb):
    from v1720 import _rec
    recs = []
    for sid, tier, kind, v, (ca, cb), old in PRC:
        n = _tn(tier)
        extra = ("；快取價沿用 GPT-6.1 Sol（SRC_PRC_049 的短上下文 0.10；證據檔未列長上下文價）" if (tier, kind) == ("Sol", "快取輸入") else "")
        why = ("官方公告：輸入與輸出比 GPT-6 Astra 低 20%、快取輸入折扣 60%（10／1／50 → 8／0.40／40）" if tier == "Astra"
               else "官方公告：GPT-6.2 Sol 價格沿用 GPT-6.1 Sol（2／0.10／10）；本筆只換模型名與出處")
        rec = _rec(sid, "SRC_Price", f"{n} {kind}", v, None, None, "$/M", "Standard", n, PRICE_DATE, OAI_URL + "（2026-11-17 發布；2026-12-04 chat 端讀取）", 1, "利害關係方",
                   "OpenAI 牌價（牌價本身即事實，誤報誘因低）", "一手（OpenAI 官方公告；搜尋結果摘錄原句，非逐字全文）", f"Cap_In!{ca}｜直接；Cap_In!{cb}｜直接",
                   f"{V} {'J1' if tier == 'Astra' else 'J2'}：{why}{extra}；取代 {old}（Superseded，原值保留）；二手一致：lindy.ai、computingforgeeks、cloudzero、runelab、"
                   f"cloudinsight、aitokenprice｜來源等級 1 依工作單；證據檔載明讀取方式為搜尋結果摘錄原句，依 G0-7 字面可能為 3（見報告「待 Project 判斷」）｜證據檔 {EVD} 第 1 節｜{WO}")
        rec.update(status="Active", s="U-V2220", ev=EID[0])
        recs.append(rec)
    for sid, tier, v, slug, old, cell in CAP:
        n = _tn(tier)
        rec = _rec(sid, "SRC_Cap", f"AA Intelligence Index v5.0.2：{n}", v, None, None, "指數", "v5.0.2（Max）", n, DATE, AA_BASE + slug + AA_READ, 2, "中立",
                   "Artificial Analysis：獨立評測", "一手（WebFetch 讀取，非逐字原文）", f"{cell}｜直接",
                   f"{V} C：模型頁（12-04）＋排行榜（12-03）各兩次讀數；{'Xhigh 62、High 60、Medium 57、Low 46' if tier == 'Astra' else 'Xhigh 56、High 55、Medium 52、Low 41'}；"
                   f"取代 {old}（Superseded；原 v5.0.2 值 {55 if tier == 'Sol' else 57} 為 deprecated 的 GPT-6.1 Sol／GPT-6 Astra）｜來源等級 2：G0-7 的 1 級須「已讀原文」，"
                   f"本筆為 WebFetch 摘頁（見 D-1）｜證據檔 {EVD} 第 2 節｜{WO}")
        rec.update(status="Active", s="U-V2220", ev=EID[0])
        recs.append(rec)
    return recs


def price_tier_cols(wb):
    ws = wb["SRC_Price"]
    n = 0
    for r in range(5, ws.max_row + 1):
        if ws.cell(r, 1).value in PRC_IDS and ws[f"X{r}"].value is None:
            put(ws, f"X{r}", "隨需牌價（token）", F_CALC)
            put(ws, f"AB{r}", "token", F_CALC)
            n += 1
    return n


def price_second_source(wb):
    """R column of the six new records: 免（C1 官方牌價／規格表）— the same wording the SRC_PRC_009–011 records carry (work order: 與 SRC_PRC_009–011 相同)."""
    ws = wb["SRC_Price"]
    n = 0
    for r in range(5, ws.max_row + 1):
        if ws.cell(r, 1).value in PRC_IDS and ws[f"R{r}"].value in (DASH, None, ""):
            ws[f"R{r}"].value = SECOND
            n += 1
    return n


# ================================================================== SRC status: Superseded chains, grades
def _find(ws, sid):
    for r in range(5, ws.max_row + 1):
        if ws.cell(r, 1).value == sid:
            return r
    raise KeyError(sid)


def src_supersede(wb, append_text):
    n = 0
    sp = wb["SRC_Price"]
    for old, new in PRC_SUPERSEDED.items():
        r = _find(sp, old)
        cur = sp.cell(r, 15).value
        if cur == "Superseded":
            continue
        assert cur == "Active", (old, cur)
        old_use = sp.cell(r, 22).value
        sp.cell(r, 15).value = "Superseded"
        sp.cell(r, 16).value = new
        sp.cell(r, 22).value = f"—（v22.2 起由 {new} 取代；原：{old_use}）"
        append_text(sp.cell(r, 23), f" ｜{V}：狀態 Active → Superseded，取代者 {new}（GPT-6.2 官方牌價 2026-11-17；原值 {sp.cell(r, 3).value} 與適用對象「{sp.cell(r, 8).value}」保留在本列；{EID[0]}；{WO}）")
        n += 1
    sc = wb["SRC_Cap"]
    for old, new in CAP_SUPERSEDED.items():
        r = _find(sc, old)
        cur = sc.cell(r, 15).value
        if cur == "Superseded":
            continue
        assert cur == "Active", (old, cur)
        old_use = sc.cell(r, 22).value
        sc.cell(r, 15).value = "Superseded"
        sc.cell(r, 16).value = new
        sc.cell(r, 22).value = f"—（v22.2 起由 {new} 取代；原：{old_use}）"
        append_text(sc.cell(r, 23), f" ｜{V}：狀態 Active → Superseded，取代者 {new}（Astra／Sol 層級改取 GPT-6.2；原值 {sc.cell(r, 3).value} 與版本「{sc.cell(r, 7).value}」保留在本列；{EID[0]}；{WO}）")
        n += 1
    return n


def cap_grades(wb, append_text):
    """D-1: SRC_CAP_024–040 grade 1 -> 2 (G0-7: 1 needs 已讀原文; WebFetch 摘頁 is not verbatim; repo rule: WebFetch-read records at most 2)."""
    ws = wb["SRC_Cap"]
    n = 0
    for sid in GRADE_IDS:
        r = _find(ws, sid)
        if ws.cell(r, 11).value == 1:
            ws.cell(r, 11).value = 2
            append_text(ws.cell(r, 23), f" ｜{V} D-1：來源等級 1 → 2（G0-7「{G07}」；本筆讀取方式為 WebFetch 摘頁、非逐字原文，不符 1 級「已讀原文」；"
                                        f"本 repo 慣例 WebFetch 讀取者最高 2；原等級 1 保留於此；{WO}）")
            n += 1
    return n


# ================================================================== Cap_In inputs (old-value guards) and text; runs after restore, before gov_all
def _chk_label(ws, row, tier):
    ok = {NAME_OLD[tier][0], NAME_OLD[tier][1], "GPT-6 Sol" if tier == "Sol" else NAME_OLD[tier][0]}
    assert ws.cell(row, 1).value in ok, (row, ws.cell(row, 1).value)


def inputs_update(wb):
    import v518
    ws = wb["Cap_In"]
    log = []
    for tier, row in (("Sol", ROW_SOL), ("Astra", ROW_ASTRA)):
        _chk_label(ws, row, tier)
        c = ws.cell(row, 11)
        if c.value == "2026-09-25":
            c.value = PRICE_DATE
            log.append(f"v22.2 Cap_In!K{row} [{_tn(tier)}]: '2026-09-25' -> '{PRICE_DATE}'")
        txt = (f" ｜{V}：牌價改取 GPT-6.2（{OAI_URL}，2026-11-17 發布；SRC_PRC_{'093／094／095' if tier == 'Astra' else '096／097／098'}）、能力指數改取 "
               f"AA v5.0.2 {'Astra 62（SRC_CAP_042）' if tier == 'Astra' else 'Sol 57（SRC_CAP_041）'}；模型名 {NAME_OLD[tier][0]} → {NAME_OLD[tier][1]}；"
               f"舊價 {'10／1／50（SRC_PRC_009／010／011）' if tier == 'Astra' else '2／0.10／10（SRC_PRC_006／049／008，值相同，只換出處）'} 與舊指數 "
               f"{'57（SRC_CAP_026）' if tier == 'Astra' else '55（SRC_CAP_025）'} 的 SRC 紀錄保留（Superseded）；架構與成本側參數仍為 {NAME_OLD[tier][0]} 的估計（無 6.2 證據，Assumed 沿用）")
        if v518._append_text(ws.cell(row, 13), txt):
            log.append(f"v22.2 note Cap_In!M{row}")
    if v518._append_text(ws["A4"], f" ｜{V}：Sol、Astra 欄起取 GPT-6.2（2026-11-17；SRC_PRC_093–098）；Luna、Terra 欄仍為原紀錄"):
        log.append("v22.2 note Cap_In!A4")
    if v518._append_text(ws["H6"], f" ｜{V}：Sol／Astra 欄＝GPT-6.2 Sol／GPT-6.2 Astra（SRC_PRC_096／093；OpenAI 官方公告 2026-11-17）；原 GPT-6.1 Sol／GPT-6 Astra 的 SRC_PRC_006／009 已 Superseded"):
        log.append("v22.2 note Cap_In!H6")
    # D-2 (stale text): current wording first, the old sentence moved to the end of the same cell as 「｜原（v22.1 前）：…」
    MARK = "｜原（v22.1 前）："
    groups = {}
    for ref, old, new in D2_TEXT:
        groups.setdefault(ref, []).append((old, new))
    for ref, reps in groups.items():
        sh, cell = ref.split("!")
        c = wb[sh][cell]
        s = str(c.value)
        if MARK not in s and all(old in s for old, _ in reps):
            for old, new in reps:
                s = s.replace(old, new, 1)
            c.value = s + MARK + " … ".join(old for old, _ in reps)
            log.append(f"v22.2 D-2 text {ref}")
    # G282: the 2025-basis comparison text names the current Astra list price (10／50 -> 8／40); old sentence kept at the end
    c = ws["G282"]
    old = "GPT-6 Astra（10／50）比 2025 下半年的頂層"
    if old in str(c.value) and MARK not in str(c.value):
        c.value = str(c.value).replace(old, "GPT-6.2 Astra（8／40）比 2025 下半年的頂層", 1) + f"{MARK}{old}（v22.2 起現行 Astra 牌價為 GPT-6.2 的 8／40；本句其餘論斷不變）"
        log.append("v22.2 text Cap_In!G282")
    return log


D2_TEXT = [
    ("Cap_In!M51", "；指數未取得（Anthropic 自稱達 Fable 5.1 水準，未經獨立評測前不納入前緣）", "；指數已取得（AA v5.0.2 Max 59；SRC_CAP_029；v22.1 起納入前緣）"),
    ("Cap_In!M58", "；指數未取得 ", "；指數已取得（AA v5.0.2 單一設定 19；SRC_CAP_035；v22.1 起） "),
    ("Cap_In!A60", "Terra 能力指數暫空白（J7 (b)：v4.3.2 的 48 與 Sol 打平為版本混用，同版本 v5.0.1 Terra 51 < Sol 55；12-01 月度 1-C 以 v5.0 重基準時填入），Terra 自身前緣＝Terra 自身混合價。",
     "Terra 能力指數＝51（AA v5.0.2 Max；SRC_CAP_036；v22.1 起填入，J7 (b) 的空白理由已消失），Opus 5.5 59、MiniMax M3 19 也已取得；Terra 前緣見 Price_Frontier B 節。"),
    ("Cap_In!A60", "本表全部取 v4.3／v4.3.2（S55、S56）；", "本表自 v22.1 起全部取 AA v5.0.2（SRC_CAP_024–042；v22.2 起 Sol 57、Astra 62 取 GPT-6.2 的值，SRC_CAP_041／042）；"),
    ("Price_Frontier!A2", "（Terra 能力指數空白，J7 (b)）", "（Terra 能力指數 51，AA v5.0.2；v22.1 起）"),
]


# ================================================================== Gov_Map (GM477／GM478): D-3 tag correction and range-width note
def _gm(cell, old_i, model):
    return ("Cap_In", cell, {
        "F": ("Analogy", "原始數據"),
        "M": (None, None),      # filled below (needs the v22.1 text)
    })


_M_ADD = "｜v22.2：區間寬度 ±3 為 v22.1 建置端所設，chat 端 v22.2 追認；AA 同版重測差異的量級"
_O_ADD = ("｜v22.2 更正（CLAUDE.md 第 6 節更正例外；Decisions SL72-01）：F 欄類別 Analogy → 原始數據（I 欄自 v22.1 起直接連結 SRC_CAP，與其他連結 SRC 格的類別一致；"
          "原類別 Analogy 與原標記變更說明保留在本欄）")
_N_ADD = "｜v22.2：F 欄 Analogy → 原始數據（原值 Analogy，保留於 O 欄；依據同 O 欄）"
_M_V221 = {"I53": "20–26（±3 點；v22.1 依舊規則以新值 23 重設，待 Project 確認）｜原：33–39（±3 點）（Claude 提議，Andy 2026-10-03 確認）",
           "I56": "31–37（±3 點；v22.1 依舊規則以新值 34 重設，待 Project 確認）｜原：37–43（±3 點）（Claude 提議，Andy 2026-10-03 確認）"}
_O_V221 = {"I53": "Verified→Analogy（版本未確認）", "I56": "Interested-party→Analogy（模型未確認）"}
_N_V221 = {
    "I53": ("v22.1：I 欄改為直接連結 AA v5.0.2（舊 v4.3 寫死值 36 與 SRC_CAP_007 保留為 Superseded）；區間 33–39 是舊 v4.3 口徑，新值 23 落在其外（Checks E10 ERROR），"
            "故依舊規則（±3 點）重設為 20–26｜原：值等於可比對象，但版本未確認，不直接連結（G0-2 選取）"),
    "I56": ("v22.1：I 欄改為直接連結 AA v5.0.2（舊 v4.3 寫死值 40 與 SRC_CAP_006 保留為 Superseded）；區間 37–43 是舊 v4.3 口徑，新值 34 落在其外（Checks E10 ERROR），"
            "故依舊規則（±3 點）重設為 31–37｜原：值等於可比對象，但模型未確認，不直接連結（G0-2 選取）"),
}
GOV_MAP_UPD = [("Cap_In", c, {"F": ("Analogy", "原始數據"), "M": (_M_V221[c], _M_V221[c] + _M_ADD), "N": (_N_V221[c], _N_V221[c] + _N_ADD),
                             "O": (_O_V221[c], _O_V221[c] + _O_ADD)}) for c in ("I53", "I56")]


# ================================================================== DB_Evidence / Decisions
def _ev(eid, claim, src, tag, param, then, new, verdict, note, status, sids, affected, grade, stance, d15):
    return [eid, DATE, claim, src, tag, param, then, new, verdict, V, note + "｜" + WO, status, sids, DASH, affected, grade, stance, d15]


EVID = [
    _ev(EID[0], "GPT-6.2 牌價與 AA 能力指數（J1／J2）：Astra 層級牌價改 GPT-6.2 Astra 8／0.40／40；Sol 層級改名 GPT-6.2 Sol（2／0.10／10，價不變）；兩層級能力指數換 6.2 的值（Astra 62、Sol 57）",
        f"OpenAI 官方公告 {OAI_URL}（2026-11-17 發布；2026-12-04 chat 端讀取，搜尋結果摘錄原句）；Artificial Analysis 模型頁 gpt-6-2-astra／gpt-6-2-sol（2026-12-04）與排行榜（12-03，WebFetch 摘頁）；證據檔 {EVD}",
        "Verified（牌價，Interested-party 一手）；Verified-measured（指數，第三方）", "Cap_In 第 47、48 列 A／E／F／G／I／K 欄與第 6–8 列 D／E 欄（層級牌價輸入）",
        "GPT-6 Astra 10／1／50、指數 57；GPT-6.1 Sol 2／0.10／10、指數 55",
        "GPT-6.2 Astra 8／0.40／40、指數 62（Max；Xhigh 62、High 60、Medium 57、Low 46）；GPT-6.2 Sol 2／0.10／10、指數 57（Max；Xhigh 56、High 55、Medium 52、Low 41）",
        "採納（Andy 2026-12-04 15:14「照建議繼續」；J1 改、J2 改名價不變；可撤回＝回 v22.1 值）",
        "二手一致：lindy.ai、computingforgeeks、cloudzero、runelab、cloudinsight、aitokenprice。架構（參數量、SLO、每任務 token、商業壽命、訓練成本）與成本側、付費／免費組合、折扣、2025 口徑不動：只有牌價與能力指數有 6.2 的證據，其餘沿用 GPT-6 Astra／GPT-6.1 Sol 的估計（Assumed）。"
        "牌價等級 1 依工作單、能力指數等級 2（G0-7，D-1）。連帶（機械性）：IF_PriceRef_Astra 8.0356 → 6.272；IF_PxEffMix 1.8255 → 1.5609；L1_M 1.4427 → 1.6872（m＝實收單價 ÷ 有效牌價，分母變小；L1_M × IF_PxEffMix 不變）；"
        "L1_RevGW_PQ_* 不變；IF_GMDefault_Astra 見 E573",
        "已處理", "SRC_PRC_093–098、SRC_CAP_041／042（取代 SRC_PRC_006／008／009／010／011／049、SRC_CAP_025／026）",
        "IF_Price*_Astra、IF_PriceRef_Astra、IF_PxEffMix、L1_M*、IF_RevGW*、IFW_RevGW*、IF_GMDefault_Astra、IF_AmortRev*、L1_FleetBreakeven、L1_LReqFleet_VR200（見預期變動 CSV 與契約 v22.2 條目）",
        "1（牌價，依工作單）；2（指數，G0-7）", "利害關係方（牌價）／中立（指數）", "採納｜v22.2 新增列"),
    _ev(EID[1], "OpenAI 官方稱 GPT-6.2 Astra 每任務成本明顯低於 GPT-6 Astra（token 效率較高＋降價）",
        f"OpenAI 官方公告 {OAI_URL}（證據檔 {EVD} 第 1 節末段）", "Interested-party（OpenAI 自述；未量化）", "Block 5 每成功任務成本（對照）；不進模型", "—",
        "官方稱每任務成本明顯較低；無數字", "只並列（不改值、不進基準）",
        "OpenAI 自己的說法，未量化，不進模型。可與 AA 的第三方每任務成本對照：GPT-6.2 Astra Max 4.00（E568）。若日後有量化數字，再判斷是否影響 Astra 層級的每任務 token 或成本側參數（本版不動）",
        "已處理", "SRC_PRC_093–095", DASH, 3, "利害關係方", "只並列｜v22.2 新增列"),
    _ev(EID[2], "IF_GMDefault_Astra 由約 0.070 轉為約 −0.191：這是「牌價換新（GPT-6.2 Astra 8／40）、架構與成本側沿用 GPT-6 Astra」的結果，不是對 OpenAI Astra 毛利的判斷",
        f"Tokenomics v22.2 預檢與建置（證據檔 {EVD} 第 3 節）；Theory_Rev 第 60 列、Interface IF_GMDefault_Astra", "Derived（模型推導；非外部證據）", "Interface IF_GMDefault_Astra（Astra 層級理論毛利率，全成本口徑）",
        "約 0.0704（首格）／0.7515（末格）", "約 −0.1909（首格）／0.6817（末格）", "只並列（讀法註記；不改值）",
        "牌價降到 8／40（有效牌價 −21.9%），但 Astra 的成本側（參數量、SLO、每任務 token、商業壽命、訓練成本）沿用 GPT-6 Astra 的估計，沒有 6.2 的證據；官方稱 6.2 token 效率較高（E572，未量化），若屬實則成本側應下降、毛利不會轉負那麼多。"
        "因此該毛利轉負不得讀成 OpenAI Astra 賠錢或毛利判斷，只是『新牌價 × 舊成本』的機械結果。可撤回：回 v22.1 值即恢復約 0.070",
        "已處理", "SRC_PRC_093–095", "IF_GMDefault_Astra", 1, "中立", "只並列｜v22.2 新增列"),
    _ev(EID[3], "AA 跑完指數的輸出 token：GPT-6.2 Astra Max 65.8M（Xhigh 27.1M）、GPT-6.2 Sol Max 60.9M，對 Gemini 4 Neon Xhigh 283M；同為 62 分，Neon 的輸出 token 約為 GPT-6.2 Astra Max 的 4.3 倍",
        f"artificialanalysis.ai/models/gpt-6-2-astra、gpt-6-2-sol（2026-12-04）與排行榜（12-03）；證據檔 {EVD} 第 2 節", "Verified-measured（第三方；WebFetch 摘頁）", "Block 5 對照（每任務成本）；Price_Frontier 判讀", "—",
        "GPT-6.2 Astra Max 65.8M、Sol Max 60.9M；Neon Xhigh 283M（12-03 證據檔）", "只並列（Block 5 對照）",
        "補強 E568：Neon 每 token 牌價較低、但跑完同一指數用的輸出 token 多得多，因此每任務成本反而較高（Neon 6.44 對 GPT-6.2 Astra 4.00）。不進基準、不改 L、m",
        "已處理", "SRC_CAP_041／042、SRC_CAP_039", "IF_FrontRef_Astra（判讀）", 2, "中立", "只並列｜v22.2 新增列"),
]
E568_OLD = "反方證據（必登）：Gemini 4 的每任務成本高於 OpenAI 同級——每 token 前緣與每任務成本結論相反"
E568_NEW = "AA 每任務成本：Gemini 4 四款高於 GPT-6.2 Astra／Sol（GPT-6 Astra、GPT-6.1 Sol 未讀到）"


def evidence_append(wb, append_text):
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
    for r in range(5, ws.max_row + 1):
        eid = ws.cell(r, 1).value
        if eid == "E568" and ws.cell(r, 3).value == E568_OLD:
            ws.cell(r, 3).value = f"{E568_NEW}｜原（v22.1）：{E568_OLD}"
            n += 1
        if eid == "E569":
            n += int(append_text(ws.cell(r, 11), f"｜{V}：本筆「只登錄不採用」已由 {EID[0]} 採納（J1／J2，Andy 2026-12-04）；狀態欄維持原值（待 Project 判斷是否改為已處理）"))
    return n


def _decisions():
    return [[DEC_ID, V, "v22.2：Astra 層級牌價改 GPT-6.2 Astra（8／0.40／40）、Sol 層級改名 GPT-6.2 Sol（價不變）、兩層級能力指數換 6.2 的值；v22.1 收尾（次版）",
             "依據：" + DEC_BY + "。(1) J1：Cap_In 第 48 列 GPT-6 Astra → GPT-6.2 Astra，新鮮輸入／快取輸入／輸出 10／1／50 → 8／0.40／40（SRC_PRC_093–095；OpenAI 官方公告 2026-11-17；"
             "SRC_PRC_009／010／011 Superseded，原值保留）。(2) J2：第 47 列 GPT-6.1 Sol → GPT-6.2 Sol，價 2／0.10／10 不變（SRC_PRC_096–098；SRC_PRC_006／049／008 Superseded）。"
             "第 6–8 列（層級牌價輸入）同步改連新紀錄。(3) 能力指數：Sol 57（SRC_CAP_041）、Astra 62（SRC_CAP_042），AA v5.0.2 Max；SRC_CAP_025／026 Superseded；Astra 前緣仍為 Gemini 4 Neon（門檻 62，Neon 62 剛好合格）。"
             "(4) 不動：Astra／Sol 的架構與成本側參數（參數量、SLO、每任務 token、商業壽命、訓練成本）——只有牌價與能力指數有 6.2 的證據，其餘沿用 GPT-6 Astra／GPT-6.1 Sol 的估計（Assumed）（高不確定性預估工作原則：證據到哪裡判斷到哪裡）；"
             "付費／免費組合、B4_Disc、2025 口徑（B4_MixPaid25 等）、L 的 g、Google 與其他候選列的值、不建新層級。"
             "(5) IF_GMDefault_Astra 由約 0.070 轉為約 −0.191，是「牌價換新、架構沿用舊」的機械結果，不是對 OpenAI Astra 毛利的判斷（DB_Evidence E573；Interface 該列說明欄）；L1_M 上升 +16.9% 屬機械性"
             "（m＝實收單價 ÷ 有效牌價，分母變小；L1_M × IF_PxEffMix 不變），L1_RevGW_PQ_* 不變。"
             "(6) 可撤回：撤回＝回 v22.1 值（牌價與指數連結改回 SRC_PRC_009／010／011／006／049／008、SRC_CAP_025／026，模型名改回）。"
             "(7) v22.1 收尾：SRC_CAP_024–042 來源等級依 G0-7 由 1 改 2（讀取方式為 WebFetch 摘頁，非逐字原文）；過時說明文字（Cap_In M51、M58、A60、Price_Frontier A2）改為現況、舊句移到同格末尾；"
             "Gov_Map GM477／GM478 類別 Analogy → 原始數據（與 SRC 連結格一致，原值保留於 O 欄；更正例外 CLAUDE.md 第 6 節），區間 ±3 由 chat 端追認；Decisions SL71-01 影響範圍補 GM720、GM721；DB_Evidence E568 標題更正。",
             DATE, DEC_BY, "v22.2 已建",
             "Cap_In 第 6–8、47、48 列與 A4／H6／G282／M51／M58／A60；Price_Frontier A2；Arch A2；Interface IF_GMDefault_Astra 說明欄；SRC_Price 006／008／009／010／011／049／093–098；SRC_Cap 024–042；"
             "Gov_Map GM477／GM478；DB_Evidence E568／E569／E571–E574；Decisions SL71-01／SL72-01；README；Load_Bearing!C3",
             WO, "否"]]


def decisions_update(wb, append_text):
    ws = wb["Decisions"]
    n = 0
    for r in range(5, ws.max_row + 1):
        if ws.cell(r, 1).value == "SL71-01":
            n += int(append_text(ws.cell(r, 8), f"；Gov_Map GM720／GM721（F2 節 H、N 欄群組登錄）｜{V} 補（SL72-01 (7)：v22.1 建置時漏列）"))
    return n


# ================================================================== labels, notes, Interface note
def labels(wb, append_text):
    """Cap_In A47／A48 current model names (tier labels). Old names are kept in the M-column note (inputs_update). Every other sheet shows them by formula."""
    ws = wb["Cap_In"]
    n = 0
    for tier, row in (("Sol", ROW_SOL), ("Astra", ROW_ASTRA)):
        old, new = NAME_OLD[tier]
        if ws.cell(row, 1).value == old:
            ws.cell(row, 1).value = new
            n += 1
        assert ws.cell(row, 1).value == new, (row, ws.cell(row, 1).value)
    return n


ARCH_NOTE = (f" ｜{V}：牌價與能力指數自 v22.2 起取 GPT-6.2（Astra 8／0.40／40、指數 62；Sol 2／0.10／10、指數 57）；"
             "架構與成本側參數仍為 GPT-6 Astra／GPT-6.1 Sol 的估計，無 6.2 的證據（Assumed 沿用）")
IF_NOTE = ("v22.2：IF_GMDefault_Astra 由約 0.070 轉為約 −0.191，是「牌價換新（GPT-6.2 Astra 8／40）、架構與成本側沿用 GPT-6 Astra」的結果，不是對 OpenAI Astra 毛利的判斷"
           "（DB_Evidence E573；Decisions SL72-01）；官方稱 6.2 token 效率較高（E572，未量化），成本側未更新")


def notes(wb, append_text):
    n = int(append_text(wb["Arch"]["A2"], ARCH_NOTE))
    ws = wb["Interface"]
    ref = wb.defined_names["IF_GMDefault_Astra"].attr_text.split("!")[1].split(":")[0].replace("$", "")
    r = int(re.sub(r"\D", "", ref))
    c = ws.cell(r, 26)
    if c.value in (None, ""):
        put(ws, f"Z{r}", IF_NOTE, F_NOTE, wrap=True)
        n += 1
    else:
        n += int(append_text(c, "｜" + IF_NOTE))
    return n


def apply(wb, append_text):
    log = {"superseded": src_supersede(wb, append_text), "tier_cols": price_tier_cols(wb), "second_source": price_second_source(wb), "cap_grades": cap_grades(wb, append_text),
           "labels": labels(wb, append_text), "notes": notes(wb, append_text), "evidence": evidence_append(wb, append_text)}
    ws = wb["Decisions"]
    have = {ws.cell(r, 1).value for r in range(5, ws.max_row + 1)}
    log["decisions"] = v1410.decisions_append(wb, [x for x in _decisions() if x[0] not in have])
    log["decisions_sl71"] = decisions_update(wb, append_text)
    return log


# ================================================================== Load_Bearing!C3, README
def load_bearing_date(wb):
    ws = wb["Load_Bearing"]
    assert str(ws["A3"].value).startswith("建置日"), ws["A3"].value
    d = VERSION.split("_", 1)[0]
    put(ws, "C3", f"{d[:4]}-{d[4:6]}-{d[6:]}", F_CALC)


_prev = v22100.README_VERSION.split("_Tokenomics_", 1)[1]
README_VERSION = (VERSION + "（次版，底版 v22.1：" + WO + "——v22.2：Astra、Sol 層級牌價與能力指數改取 GPT-6.2（OpenAI 官方公告 2026-11-17）：Astra 8／0.40／40（原 GPT-6 Astra 10／1／50；SRC_PRC_093–095）、"
                  "Sol 2／0.10／10（價不變，只換模型名與出處；SRC_PRC_096–098）；AA v5.0.2 指數 Astra 62、Sol 57（SRC_CAP_041／042）；Cap_In 第 47、48 列改名 GPT-6.2 Sol／GPT-6.2 Astra；"
                  "舊 SRC 紀錄 Superseded 並保留原值；架構與成本側參數、付費／免費組合、折扣、2025 口徑不變（無 6.2 證據，Assumed 沿用）；IF_GMDefault_Astra 轉負是牌價換新、架構沿用舊的結果，不是毛利判斷；"
                  "v22.1 收尾：SRC_CAP_024–042 來源等級依 G0-7 改 2、過時說明改現況、Gov_Map GM477／GM478 類別更正、Decisions SL71-01 補範圍、DB_Evidence E568 標題；"
                  "DB_Evidence E571–E574；Decisions SL72-01。）以下為 " + _prev)
README_TITLE = V + v22100.README_TITLE[len(v22100.V):]
