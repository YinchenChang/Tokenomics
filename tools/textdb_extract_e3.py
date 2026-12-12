"""段 E3：Sens_Rev 頁（營收敏感度）搬成文字模組 sens_rev；L1 上讀 Sens_Rev 的格就地翻成算式
（搬家用；不改任何數值）。

用法：python3 tools/textdb_extract_e3.py [活頁簿路徑]

一、Sens_Rev 的版面（VR200 × Sol、基準成本；封閉式重算，不改動 Cap_In）：
  - 第 5–17 列：13 個情境，一列一個。B 欄＝情境值；D 欄＝Sol 營收相對基準的倍數；C 欄＝Theory_Rev 的
    「Sol 營收 ÷ 持有成本」× D；F 欄＝機隊營收相對基準的倍數；E 欄＝Theory_Rev 的「機隊營收 ÷ 持有成本」× F。
  - 第 18 列 B 欄：量級情境的指數 ε（具名範圍 CST_Eps；常數）。
  - 第 20–21 列：Sol 自下而上攤提對商業壽命（低、高）。B＝壽命、C＝攤提、D＝相對基準。
折法：
  - 維度 srscn（13 個情境）；每個情境經 dims.csv 的 map 對應到情境類別 srkind（8 類：基準、利用率、折扣、
    快取命中、對外服務占比、免費占比、前緣單價、量級）。B、C、D、E、F 五欄各折成一條算式，
    同一類的兩個情境（低、高）共用同一段寫法。
  - 維度 srlife（壽命低、壽命高）：第 20–21 列 B、C、D 各一條算式。
  - 情境常數（黃底藍字，10 格）放輸入表；B8、B9（折扣低、高）與 B20、B21（壽命低、高）在活頁簿就是讀 Cap_In，照樣讀 cap_in。
  - 文字常數「—」（B5、B16、E10、F10、E11、F11、E16、F16）由算式的最後一支給出，逐字比對。
  - A 欄 5 個用 TEXT 組字的標籤（A8、A9、A17、A20、A21）只供顯示：取 v22.6 算出的文字當 dims.csv 的標籤，不另寫算式。
上游全部是已搬家的模組（theory_rev、amortize、price_frontier、cap_in、serving），而且讀到的格都是算式或輸入，
不是凍結值；本頁沒有凍結格，不建 sens_rev_bridge.csv。

二、L1 上讀 Sens_Rev 的格（不另成模組；跟著最下游的來源模組 sens_rev 走）：
  第 26、27、28、151 列（Luna、Sol、Astra、Terra 單一層級滿載）與第 29 列（1 GW 參考機隊）的低、高兩格
  ＝基準值 ×（利用率情境值 ÷ 基準利用率）。

產出：
  data/inputs/sens_rev.csv、data/formulas/sens_rev.csv、data/names/sens_rev.csv
  data/dims.csv、data/modules.csv、data/names/_sheet_owner.csv   只在檔尾追加缺少的列
  tests/calc/textdb_e3_cellmap.csv   每一格 → 模組、name、維度鍵、狀態

寫檔前的核對（任何一項不成立就停，不寫檔）：
  1. Sens_Rev 每一個公式格與本檔列的活頁簿公式樣式逐字相同；常數格是數值常數；文字常數格是「—」；
  2. 具名範圍（IF_Util、B4_*、CST_Eps）指向本檔預期的格；
  3. L1 各格的公式與本檔列的原算式逐字相同；
  4. 頁上每一個數值或公式格都有對應。
本檔只含位址表（列號、名稱、情境鍵）與上游名稱，不含任何參數值；所有數值都從活頁簿讀出。
"""
import os
import sys

import openpyxl

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools"))
from textdb_extract_perf import append_dims, clean  # noqa: E402
from textdb_extract_2d2 import set_rows  # noqa: E402
from textdb_extract_sensperf import is_formula, write_csv  # noqa: E402

DEFAULT_WB = os.path.join(REPO, "model", "20261212_Tokenomics_v22.6.xlsx")
VER, TODAY, SEG = "v22.6", "2026-12-12", "段 E3"
PAGE, MOD = "Sens_Rev", "sens_rev"
CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_e3_cellmap.csv")
DASH = "—"

# 情境：(列, 鍵, 類別, B 欄的來源)。B 欄來源："const"＝黃底藍字常數；"dash"＝文字「—」；其他＝活頁簿公式（讀 Cap_In）
SCN = [
    (5, "base", "base", "dash"),
    (6, "util_40", "util", "const"),
    (7, "util_80", "util", "const"),
    (8, "disc_lo", "disc", "=Cap_In!D12"),
    (9, "disc_hi", "disc", "=Cap_In!E12"),
    (10, "cachehit_30", "cachehit", "const"),
    (11, "cachehit_75", "cachehit", "const"),
    (12, "serve_30", "serve_share", "const"),
    (13, "serve_60", "serve_share", "const"),
    (14, "free_35", "free_share", "const"),
    (15, "free_60", "free_share", "const"),
    (16, "frontier_px", "frontier", "dash"),
    (17, "cap_x7", "cap_mult", "const"),
]
KIND_LABEL = [   # 情境類別（srkind）：鍵、標籤、說明
    ("base", "基準", "Cap_In 基準；兩個倍數都是 1"),
    ("util", "利用率", "營收與服務 token 同比；持有成本不變。倍數＝情境利用率 ÷ 基準利用率"),
    ("disc", "折扣", "倍數＝（1 − 情境折扣）÷（1 − 基準折扣）"),
    ("cachehit", "快取命中 χ", "只算 Sol 混合牌價：倍數＝情境命中率下的混合牌價 ÷ 基準命中率下的混合牌價；機隊欄不算（文字「—」）"),
    ("serve_share", "對外服務占機隊", "單一層級滿載不受影響（Sol 倍數 1）；機隊倍數＝情境占比 ÷ 基準占比"),
    ("free_share", "免費占服務", "單一層級滿載不受影響（Sol 倍數 1）；機隊倍數＝（1 − 情境免費占比）÷（1 − 基準免費占比）"),
    ("frontier", "前緣單價取代 OpenAI", "Sol 倍數＝前緣有效單價 ÷ OpenAI 有效單價；機隊欄不算（文字「—」）"),
    ("cap_mult", "有效算力量級（能力 ∝ 有效算力^ε）", "倍數＝情境有效算力倍數^ε ÷ Sol 現行的能力單價倍數；不入基準"),
]
# 情境常數（B 欄；第 18 列是 ε）：鍵 → (輸入名稱, 單位, 說明)
CONST = {
    "util_40": ("scn_util_40", "%", "利用率情境（低）"),
    "util_80": ("scn_util_80", "%", "利用率情境（高）"),
    "cachehit_30": ("scn_cachehit_30", "%", "快取命中率情境（低）"),
    "cachehit_75": ("scn_cachehit_75", "%", "快取命中率情境（高）"),
    "serve_30": ("scn_serve_30", "%", "對外服務占機隊情境（低）"),
    "serve_60": ("scn_serve_60", "%", "對外服務占機隊情境（高）"),
    "free_35": ("scn_free_35", "%", "免費占服務情境（低）"),
    "free_60": ("scn_free_60", "%", "免費占服務情境（高）"),
    "cap_x7": ("scn_cap_compute_mult", "x", "量級情境的有效算力倍數（J8 缺口全數轉為能力）"),
}
EPS_ROW, EPS_NAME = 18, "scn_cap_eps"
LIFE = [(20, "life_lo", "=Cap_In!D23", "cap_in.ci_r23[tier=Sol]"), (21, "life_hi", "=Cap_In!D24", "cap_in.ci_r24[tier=Sol]")]
TEXT_LABEL = {8: "A8", 9: "A9", 17: "A17", 20: "A20", 21: "A21"}     # 用 TEXT 組字的標籤格（只供顯示）
TEXT_LABEL_XL = {
    "A8": '="折扣 "&TEXT(B8,"0%")', "A9": '="折扣 "&TEXT(B9,"0%")',
    "A17": '="ε＝"&TEXT(CST_Eps,"0.0#")&"、有效算力 ×"&B17&"（J8 缺口全數轉為能力）"',
    "A20": '="壽命 "&TEXT(B20,"0")&" 個月"', "A21": '="壽命 "&TEXT(B21,"0")&" 個月"',
}
# 具名範圍 → 預期位址（核對用）
NAMED = {"IF_Util": "Interface!$C$48", "B4_Disc": "Cap_In!$C$12", "B4_ISL": "Serving!$C$23:$F$23",
         "B4_OSL": "Serving!$C$24:$F$24", "B4_PriceIn": "Cap_In!$C$6:$F$6", "B4_PriceCache": "Cap_In!$C$7:$F$7",
         "B4_PriceOut": "Cap_In!$C$8:$F$8", "B4_CacheHit": "Cap_In!$C$13", "B4_Serve": "Cap_In!$C$28",
         "B4_Free": "Cap_In!$C$29", "B4_FrontRef": "Price_Frontier!$C$46:$F$46", "B4_EffRef": "Price_Frontier!$C$45:$F$45",
         "B4_Life": "Cap_In!$C$22:$F$22", "CST_Eps": "Sens_Rev!$B$18"}
IF_UTIL_FWD = ("Interface", "C48", "=Serving!$C$17")      # IF_Util 只是轉接 Serving 的基準利用率

# ---------------------------------------------------------------- 上游名稱（跨模組引用）
UTIL = "serving.sv_base_util"
ISL, OSL = "serving.sv_isl[tier=Sol]", "serving.sv_osl[tier=Sol]"
PIN, PCACHE, POUT = "cap_in.b4_pricein[tier=Sol]", "cap_in.b4_pricecache[tier=Sol]", "cap_in.b4_priceout[tier=Sol]"
SOL_ROH = "theory_rev.tr_rev_over_hold[gen=VR200, cost=Base, tier=Sol]"
FLEET_ROH = "theory_rev.tr_fleet_rev_over_hold[gen=VR200, cost=Base]"
AMORT = "amortize.am_amort_bu[gen=VR200, cost=Base, tier=Sol]"


def _blend(hit):
    return f"({ISL} * ((1 - {hit}) * {PIN} + {hit} * {PCACHE}) + {OSL} * {POUT}) / ({ISL} + {OSL})"


def _xl_blend(hit):
    return ("((INDEX(B4_ISL,1,2)*((1-{h})*INDEX(B4_PriceIn,1,2)+{h}*INDEX(B4_PriceCache,1,2))+INDEX(B4_OSL,1,2)*INDEX(B4_PriceOut,1,2))"
            "/(INDEX(B4_ISL,1,2)+INDEX(B4_OSL,1,2)))").format(h=hit)


# 各類別 D 欄（Sol 倍數）與 F 欄（機隊倍數）的活頁簿公式樣式（{r}＝列號）；None＝文字常數「—」
XL_D = {"base": "=1", "util": "=B{r}/IF_Util", "disc": "=(1-B{r})/(1-B4_Disc)",
        "cachehit": "=" + _xl_blend("B{r}") + "/" + _xl_blend("B4_CacheHit"),
        "serve_share": "=1", "free_share": "=1",
        "frontier": "=INDEX(B4_FrontRef,1,2)/INDEX(B4_EffRef,1,2)",
        "cap_mult": "=EXP(CST_Eps*LN(B{r}))/Price_Frontier!D38"}
XL_F = {"base": "=1", "util": XL_D["util"], "disc": XL_D["disc"], "cachehit": None,
        "serve_share": "=B{r}/B4_Serve", "free_share": "=(1-B{r})/(1-B4_Free)", "frontier": None,
        "cap_mult": XL_D["cap_mult"]}
XL_C, XL_E = "=Theory_Rev!M33*D{r}", "=Theory_Rev!M73*F{r}"
XL_LIFE_C = "=IF(ISNUMBER(Amortize!M22),Amortize!M22*INDEX(B4_Life,1,2)/B{r},Amortize!M22)"
XL_LIFE_D = "=IF(ISNUMBER(C{r}),C{r}/Amortize!M22,C{r})"


def _kind(k):
    return f'srkind == "{k}"'


def _chain(pairs, last):
    """[(條件, 值), …] → 巢狀 where；last＝都不成立時的值。"""
    expr = last
    for cond, val in reversed(pairs):
        expr = f"where({cond}, {val}, {expr})"
    return expr


# ---------------------------------------------------------------- L1 上的格
L1_TIERS = [(26, "Luna"), (27, "Sol"), (28, "Astra"), (151, "Terra")]
L1_FLEET_ROW = 29
L1_ENDS = [("E", "lo", "低", "util_40", 6), ("F", "hi", "高", "util_80", 7)]

MOD_NOTE = ("v22.6 Sens_Rev 頁搬家（段 E3）：營收敏感度（VR200 × Sol、基準成本；封閉式重算），13 個情境（維度 srscn，經 map 對應到"
            "情境類別 srkind）與商業壽命兩列（維度 srlife）；讀 theory_rev（Sol 與機隊的營收 ÷ 持有成本）、amortize、price_frontier、"
            "cap_in、serving；情境常數在 sens_rev.csv；另含 L1 第 26–29、151 列的低、高兩格（利用率 40%、80%）；不讀橋接檔")
OWNER_NOTE = "段 E3（第 5–17 列 13 個情境、第 20–21 列商業壽命；沒有凍結格；A 欄 5 個 TEXT 標籤只供顯示，放維度標籤）"
INPUT_HDR = ["name", "value", "unit", "tag", "low", "high", "source", "date", "note_zh"]
FORMULA_HDR = ["name", "dims", "expr", "unit", "note_zh"]
NAMES_HDR = ["ext_name", "name", "select", "note_zh"]
CELLMAP_HDR = ["module", "sheet", "cell", "name", "coords", "status", "note_zh"]


def build(wb_path):
    wbf = openpyxl.load_workbook(wb_path)
    wbv = openpyxl.load_workbook(wb_path, data_only=True)
    ws, wv, l1 = wbf[PAGE], wbv[PAGE], wbf["L1"]
    errs = []
    inputs, formulas, cellmap = [], [], []

    def expect(cell, want, sheet=ws, sname=PAGE):
        if sheet[cell].value != want:
            errs.append(f"{sname}!{cell} 公式與預期不符：{sheet[cell].value!r} vs {want!r}")

    for n, addr in NAMED.items():
        if wbf.defined_names[n].attr_text != addr:
            errs.append(f"具名範圍 {n} 指向 {wbf.defined_names[n].attr_text}，不是 {addr}")
    expect(IF_UTIL_FWD[1], IF_UTIL_FWD[2], wbf[IF_UTIL_FWD[0]], IF_UTIL_FWD[0])

    def add_const(cell, name, unit, what):
        v = ws[cell].value
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            errs.append(f"{PAGE}!{cell} 不是數值常數：{v!r}")
            return
        inputs.append([name, repr(float(v)), unit, "", "", "", f"{VER} 活頁簿 {PAGE}!{cell}", "",
                       f"{what}（黃底藍字常數）；Sens_Rev 沒有標記欄，tag 留空；單位欄為搬家時依所取代的上游輸入填寫"])
        cellmap.append([MOD, PAGE, cell, name, "", "input", ""])

    # ---------------- 第 5–17 列
    label, val_pairs = {}, []
    for row, key, kind, bsrc in SCN:
        co = f"srscn={key}"
        a = f"A{row}"
        label[key] = clean(wv[a].value)
        if row in TEXT_LABEL:
            expect(a, TEXT_LABEL_XL[a])
            cellmap.append([MOD, PAGE, a, "", co, "label", f"dims:srscn:{key}"])
        elif is_formula(ws[a].value):
            errs.append(f"{PAGE}!{a} 是公式但不在 TEXT 標籤清單")
        # B 欄
        b = f"B{row}"
        if bsrc == "const":
            name, unit, what = CONST[key]
            add_const(b, name, unit, f"情境「{label[key]}」的情境值：{what}")
            val_pairs.append((f'srscn == "{key}"', name))
            cellmap.append([MOD, PAGE, b, "scn_value", co, "input_echo", f"算式在這一格取到的就是輸入 {name}"])
        elif bsrc == "dash":
            if ws[b].value != DASH:
                errs.append(f"{PAGE}!{b} 不是文字常數「—」：{ws[b].value!r}")
            cellmap.append([MOD, PAGE, b, "scn_value", co, "const_text", "文字常數「—」（這個情境沒有情境值）"])
        else:
            expect(b, bsrc)
            up = {"=Cap_In!D12": "cap_in.b4_disc_lo", "=Cap_In!E12": "cap_in.b4_disc_hi"}[bsrc]
            val_pairs.append((f'srscn == "{key}"', up))
            cellmap.append([MOD, PAGE, b, "scn_value", co, "ok", ""])
        # C、D 欄
        expect(f"C{row}", XL_C.format(r=row))
        expect(f"D{row}", XL_D[kind].format(r=row))
        cellmap.append([MOD, PAGE, f"C{row}", "sol_rev_over_hold", co, "ok", ""])
        cellmap.append([MOD, PAGE, f"D{row}", "sol_rev_vs_base", co, "ok", ""])
        # E、F 欄
        if XL_F[kind] is None:
            for col in "EF":
                if ws[f"{col}{row}"].value != DASH:
                    errs.append(f"{PAGE}!{col}{row} 不是文字常數「—」：{ws[f'{col}{row}'].value!r}")
            cellmap.append([MOD, PAGE, f"E{row}", "fleet_rev_over_hold", co, "const_text", "文字常數「—」（這個情境不算機隊）"])
            cellmap.append([MOD, PAGE, f"F{row}", "fleet_rev_vs_base", co, "const_text", "文字常數「—」（這個情境不算機隊）"])
        else:
            expect(f"E{row}", XL_E.format(r=row))
            expect(f"F{row}", XL_F[kind].format(r=row))
            cellmap.append([MOD, PAGE, f"E{row}", "fleet_rev_over_hold", co, "ok", ""])
            cellmap.append([MOD, PAGE, f"F{row}", "fleet_rev_vs_base", co, "ok", ""])

    # ---------------- 第 18 列：ε
    add_const(f"B{EPS_ROW}", EPS_NAME, "x",
              "量級情境的指數 ε（能力 ∝ 有效算力^ε；活頁簿具名範圍 CST_Eps；K4 (a) 情境值）")

    formulas += [
        ["scn_value", "srscn", _chain(val_pairs, f'"{DASH}"'), "",
         f"情境值。{VER} Sens_Rev B5:B17；利用率、快取命中、對外服務占比、免費占比、量級情境讀本模組的情境常數，"
         "折扣情境讀 cap_in 的折扣低、高端（原算式 =Cap_In!D12、=Cap_In!E12）；基準與前緣單價情境沒有情境值（文字「—」）"],
        ["sol_list_blend_px_base", "", _blend("cap_in.b4_cachehit"), "$/M",
         "Sol 在基準快取命中率下的參考請求混合牌價（不是頁上的格；D10、D11 公式的分母）："
         "（輸入長度 ×（（1 − 命中率）× 輸入牌價 ＋ 命中率 × 快取牌價）＋ 輸出長度 × 輸出牌價）÷（輸入長度 ＋ 輸出長度）"],
        ["sol_rev_vs_base", "srscn", _chain([
            (_kind("util"), f"scn_value / {UTIL}"),
            (_kind("disc"), "(1 - scn_value) / (1 - cap_in.b4_disc)"),
            (_kind("cachehit"), f"({_blend('scn_value')}) / sol_list_blend_px_base"),
            (_kind("frontier"), "price_frontier.b4_frontref[tier=Sol] / price_frontier.b4_effref[tier=Sol]"),
            (_kind("cap_mult"), f"exp({EPS_NAME} * ln(scn_value)) / price_frontier.pf_cap_mult[tier=Sol]"),
        ], "1"), "x",
         f"Sol 營收相對基準的倍數。{VER} Sens_Rev D5:D17；依情境類別：" + "；".join(
             f"{lab}：{XL_D[k].format(r='n')}" for k, lab, _ in KIND_LABEL) + "（n＝該列列號）"],
        ["sol_rev_over_hold", "srscn", f"{SOL_ROH} * sol_rev_vs_base", "x",
         f"Sol 營收 ÷ 持有成本（VR200、基準成本）。{VER} Sens_Rev C5:C17；原算式：{XL_C.format(r='n')}"],
        ["fleet_rev_vs_base", "srscn", _chain([
            (f'or({_kind("base")}, {_kind("util")}, {_kind("disc")}, {_kind("cap_mult")})', "sol_rev_vs_base"),
            (_kind("serve_share"), "scn_value / cap_in.b4_serve"),
            (_kind("free_share"), "(1 - scn_value) / (1 - cap_in.b4_free)"),
        ], f'"{DASH}"'), "x",
         f"機隊營收相對基準的倍數。{VER} Sens_Rev F5:F17；基準、利用率、折扣、量級四類的公式與 D 欄同列逐字相同（沿用 sol_rev_vs_base）；"
         f"對外服務占比：{XL_F['serve_share'].format(r='n')}；免費占比：{XL_F['free_share'].format(r='n')}；"
         "快取命中與前緣單價情境不算機隊（文字「—」）"],
        ["fleet_rev_over_hold", "srscn", f'where(isnum(fleet_rev_vs_base), {FLEET_ROH} * fleet_rev_vs_base, "{DASH}")', "x",
         f"機隊營收 ÷ 持有成本（VR200、基準成本）。{VER} Sens_Rev E5:E17；原算式：{XL_E.format(r='n')}；"
         "快取命中與前緣單價情境不算機隊（文字「—」）"],
    ]

    # ---------------- 第 20–21 列（攤提對商業壽命）
    life_label, life_pairs = {}, []
    for row, key, bxl, up in LIFE:
        co = f"srlife={key}"
        a = f"A{row}"
        life_label[key] = clean(wv[a].value)
        expect(a, TEXT_LABEL_XL[a])
        cellmap.append([MOD, PAGE, a, "", co, "label", f"dims:srlife:{key}"])
        expect(f"B{row}", bxl)
        expect(f"C{row}", XL_LIFE_C.format(r=row))
        expect(f"D{row}", XL_LIFE_D.format(r=row))
        life_pairs.append((f'srlife == "{key}"', up))
        cellmap.append([MOD, PAGE, f"B{row}", "life_scn_months", co, "ok", ""])
        cellmap.append([MOD, PAGE, f"C{row}", "sol_amort_bu_at_life", co, "ok", ""])
        cellmap.append([MOD, PAGE, f"D{row}", "sol_amort_bu_vs_base", co, "ok", ""])
    formulas += [
        ["life_scn_months", "srlife", _chain(life_pairs[:-1], life_pairs[-1][1]), "月",
         f"商業壽命情境值（Sol）。{VER} Sens_Rev B20、B21；原算式：=Cap_In!D23、=Cap_In!D24（Cap_In 商業壽命低、高的 Sol 欄）"],
        ["sol_amort_bu_at_life", "srlife",
         f"where(isnum({AMORT}), {AMORT} * cap_in.b4_life[tier=Sol] / life_scn_months, {AMORT})", "$/M",
         f"Sol 自下而上攤提（VR200、基準成本）在情境壽命下的值＝基準攤提 × 基準壽命 ÷ 情境壽命。{VER} Sens_Rev C20、C21；"
         f"原算式：{XL_LIFE_C.format(r='n')}"],
        ["sol_amort_bu_vs_base", "srlife",
         f"where(isnum(sol_amort_bu_at_life), sol_amort_bu_at_life / {AMORT}, sol_amort_bu_at_life)", "x",
         f"上一列相對基準攤提的倍數。{VER} Sens_Rev D20、D21；原算式：{XL_LIFE_D.format(r='n')}"],
    ]

    # ---------------- 沒對到的數值或公式格
    mapped = {r[2] for r in cellmap}
    for rw in ws.iter_rows():
        for cell in rw:
            v = cell.value
            if ((isinstance(v, (int, float)) and not isinstance(v, bool)) or is_formula(v)) and cell.coordinate not in mapped:
                errs.append(f"{cell.coordinate} 有數值或公式但沒有對應：{v!r}")

    # ---------------- L1 上的格
    names = []
    unit = clean(l1[f"G{L1_FLEET_ROW}"].value)
    for col, end, zh, key, srow in L1_ENDS:
        cname = CONST[key][0]
        ratio = f"({cname} / {UTIL})"
        # 單一層級滿載（Luna、Sol、Astra、Terra）
        name = f"l1_rev_gw_vr200_util_{end}"
        xls = []
        for row, t in L1_TIERS:
            xl = f"=INDEX(IF_RevGW_{t},1,11)*(Sens_Rev!$B${srow}/IF_Util)"
            expect(f"{col}{row}", xl, l1, "L1")
            if l1[f"A{row}"].value != f"L1_RevGW_{t}_VR200" or clean(l1[f"G{row}"].value) != unit:
                errs.append(f"L1 第 {row} 列不是 L1_RevGW_{t}_VR200 或單位不同")
            xls.append(xl)
            cellmap.append([MOD, "L1", f"{col}{row}", name, f"tier={t}", "face",
                            f"L1 上另有運算的格：公式已就地翻成 {MOD}.{name}，算出的值須等於此格"])
            names.append([f"L1_RevGW_{t}_VR200_{end.capitalize()}", name, f"tier={t}",
                          f"L1!{col}{row}（1 格；L1 頁上另有運算，公式已就地翻成算式，{SEG}）"])
        formulas.append([name, "tier", f"theory_rev.tr_rev_gw[gen=VR200] * {ratio}", unit,
                         f"{VER} L1 {'、'.join(f'{col}{r}' for r, _ in L1_TIERS)}（L1 頁上另有運算的格，公式就地翻成算式，{SEG}）："
                         f"單一層級滿載的每 GW 理論營收（VR200）在利用率{zh}端情境（{label[key]}）下的值＝基準值 ×（情境利用率 ÷ 基準利用率）；"
                         f"原算式（Luna 列）：{xls[0]}"])
        # 1 GW 參考機隊
        name = f"l1_rev_gw_fleet_vr200_util_{end}"
        xl = f"=INDEX(IF_RevGWFleet,1,11)*(Sens_Rev!$B${srow}/IF_Util)"
        expect(f"{col}{L1_FLEET_ROW}", xl, l1, "L1")
        cellmap.append([MOD, "L1", f"{col}{L1_FLEET_ROW}", name, "", "face",
                        f"L1 上另有運算的格：公式已就地翻成 {MOD}.{name}，算出的值須等於此格"])
        names.append([f"L1_RevGW_Fleet_VR200_{end.capitalize()}", name, "",
                      f"L1!{col}{L1_FLEET_ROW}（1 格；L1 頁上另有運算，公式已就地翻成算式，{SEG}）"])
        formulas.append([name, "", f"theory_rev.tr_fleet_rev_total[gen=VR200] * {ratio}", unit,
                         f"{VER} L1 {col}{L1_FLEET_ROW}（L1 頁上另有運算的格，公式就地翻成算式，{SEG}）："
                         f"1 GW 參考機隊付費營收（VR200）在利用率{zh}端情境（{label[key]}）下的值＝基準值 ×（情境利用率 ÷ 基準利用率）；"
                         f"原算式：{xl}"])
    if l1[f"A{L1_FLEET_ROW}"].value != "L1_RevGW_Fleet_VR200":
        errs.append(f"L1 第 {L1_FLEET_ROW} 列不是 L1_RevGW_Fleet_VR200")
    if errs:
        raise SystemExit("核對失敗，未寫檔：\n" + "\n".join(errs))

    kinds = {k: (lab, note) for k, lab, note in KIND_LABEL}
    new_dims = [["srkind", k, i, lab, f"{VER} Sens_Rev 的情境類別（{SEG}）：{note}", ""]
                for i, (k, lab, note) in enumerate(KIND_LABEL, 1)]
    new_dims += [["srscn", key, i, label[key],
                  f"{VER} Sens_Rev 第 {row} 列（類別：{kinds[kind][0]}）"
                  + ("；標籤是活頁簿用 TEXT 組出的文字，這裡取 v22.6 算出的結果，不隨情境值更新" if row in TEXT_LABEL else ""),
                  f"srkind={kind}"] for i, (row, key, kind, _) in enumerate(SCN, 1)]
    new_dims += [["srlife", key, i, life_label[key],
                  f"{VER} Sens_Rev 第 {row} 列（Sol 攤提對商業壽命）；標籤是活頁簿用 TEXT 組出的文字，這裡取 v22.6 算出的結果，不隨情境值更新",
                  ""] for i, (row, key, _, _) in enumerate(LIFE, 1)]
    return dict(inputs=inputs, formulas=formulas, names=names, cellmap=cellmap, dims=new_dims)


def main(argv):
    wb = argv[0] if argv else DEFAULT_WB
    out = build(wb)
    append_dims(os.path.join(REPO, "data", "dims.csv"), out["dims"])
    write_csv(os.path.join(REPO, "data", "inputs", f"{MOD}.csv"), INPUT_HDR, out["inputs"])
    write_csv(os.path.join(REPO, "data", "formulas", f"{MOD}.csv"), FORMULA_HDR, out["formulas"])
    write_csv(os.path.join(REPO, "data", "names", f"{MOD}.csv"), NAMES_HDR, sorted(out["names"]))
    write_csv(CELLMAP, CELLMAP_HDR, out["cellmap"])
    set_rows(os.path.join(REPO, "data", "modules.csv"), [(MOD, "", "", MOD_NOTE)], lambda r: r[0])
    set_rows(os.path.join(REPO, "data", "names", "_sheet_owner.csv"), [(PAGE, MOD, OWNER_NOTE)], lambda r: (r[0], r[1]))
    st = {}
    for r in out["cellmap"]:
        st[(r[1], r[5])] = st.get((r[1], r[5]), 0) + 1
    print(f"sens_rev 算式 {len(out['formulas'])} 條；情境常數 {len(out['inputs'])} 格；下游名稱 {len(out['names'])} 個；對照表 {st}")


if __name__ == "__main__":
    main(sys.argv[1:])
