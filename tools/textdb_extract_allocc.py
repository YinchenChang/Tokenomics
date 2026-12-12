"""從 v22.6 活頁簿抽出 Alloc 頁 G 節（敏感度表，第 78–111 列），寫成文字資料庫模組 alloc_sens（段 C，搬家用；不改任何數值）。

用法：python3 tools/textdb_extract_allocc.py [活頁簿路徑]

G 節的版面：第 81–95 列＝15 個情境（基準＋一次動一個輸入的低與高＋兩個「全部用同一世代」）；第 97–111 列＝同樣 15 列的
「檢查列」（同一套公式，輸入全部改回基準）。每列 C–L 欄是該列用的輸入，M–W 欄是推導鏈（以閉式公式重寫 Alloc A–D 節），
X 欄（只有情境列）是自我檢查：同情境的檢查列算出的 Q1、Q2 要等於 Alloc D 節的 Q1、Q2。
折法：兩個維度 alscn（情境，15 鍵）× alrow（列別：scn＝情境列、chk＝檢查列），服務世代四欄（I–L）用既有的 chip。
  - C–H 欄（6 個輸入）：每欄一條「這個情境讀低／高端，否則讀基準」的算式，端點讀 alloc_in；
  - I–L 欄（世代占比）：一條帶 chip 的算式，「全 GB200」「全 VR200」兩個情境讀本模組輸入表的常數（8 格），其餘讀 alloc；
  - M–W 欄（推導鏈 11 欄）：每欄一條。與 Alloc 核心同一條公式的 4 欄（O、P、U、V）以 `@alloc.名稱` 沿用算式文字；
    其餘 7 欄是活頁簿在 G 節另寫的閉式公式（與核心的寫法不同），照 G 節的公式明列；
  - X 欄：一條（只帶 alscn）。
L1 頁上最下游來源在 G 節的格（FACES）公式就地翻成本模組的算式（對照表 status=face；段 2F、段 A 的慣例）。

寫檔前的核對（任何一項不成立就停，不寫檔）：
  1. C–L 欄每格只是一個具名範圍的引用（=AL_…）或常數；檢查列每格都讀基準；
  2. M–X 欄每格的公式＝本檔的樣式（{r}＝自己的列號）；
  3. 標為沿用的 4 欄：把 G 節公式裡的欄位換回 Alloc 核心的格之後，與核心那一格的公式逐字相同；
  4. L1 的格公式＝本檔的樣式；第 78–111 列每個數值或公式格都有對應。
本檔只含位址表、名稱與公式樣式，不含任何參數值；所有數值都從活頁簿讀出。
"""
import csv
import os
import re
import sys

import openpyxl

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools"))
from textdb_extract_perf import append_dims, clean  # noqa: E402
from textdb_extract_2d2 import set_rows  # noqa: E402

DEFAULT_WB = os.path.join(REPO, "model", "20261212_Tokenomics_v22.6.xlsx")
VER = "v22.6"
PAGE, MOD, UP = "Alloc", "alloc_sens", "alloc"
DIMS = "alscn,alrow"
CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_c_cellmap.csv")
FIRST_ROW, LAST_ROW = 78, 111
HDR_ROW = 80

# 情境鍵（第 81–95 列；標籤從活頁簿 A 欄讀）
SCN = [(81, "base"), (82, "nmajor_lo"), (83, "nmajor_hi"), (84, "nrefresh_lo"), (85, "nrefresh_hi"), (86, "k_lo"),
       (87, "k_hi"), (88, "tokperprompt_lo"), (89, "tokperprompt_hi"), (90, "apiratio_lo"), (91, "apiratio_hi"),
       (92, "freeshare_lo"), (93, "freeshare_hi"), (94, "mix_all_gb200"), (95, "mix_all_vr200")]
ROWKIND = [("scn", 0, "情境列", "v22.6 Alloc G 節第 81–95 列：該情境的輸入取區間端點（或指定的世代組合），其餘輸入為基準"),
           ("chk", 16, "檢查列（輸入全為基準）", "v22.6 Alloc G 節第 97–111 列：同一套公式、輸入全部改回基準；供 X 欄自我檢查")]
BASE_ROW = 81

# C–H 欄：欄 → 名稱（單位與說明取 alloc_in 輸入表的同名基準輸入）
IN_COLS = {"C": "scn_nmajor", "D": "scn_nrefresh", "E": "scn_k", "F": "scn_apiratio", "G": "scn_tokperprompt",
           "H": "scn_freeshare"}
# I–L 欄：服務世代占比；對應 Alloc 第 18 列 C–F 欄（alloc.al_gen_share，chip 維度）
GEN_COLS = [("I", "C", "H100"), ("J", "D", "GB200"), ("K", "E", "GB300"), ("L", "F", "VR200")]
GEN_SHARE, GEN_SHARE_ROW = "al_gen_share", 18
MIX_INPUT = {"mix_all_gb200": "scn_share_all_gb200", "mix_all_vr200": "scn_share_all_vr200"}

# 上游值（不是 G 節的一列）：沿用的 alloc 算式以同名讀取。(名稱, 維度, 算式, 說明)
HELPERS = [
    ("al_gen_ok", "chip", "alloc.al_gen_ok", "Alloc 第 26 列（各世代可服務旗標；供 O、P 欄）"),
    ("al_cap_paid", "chip", "alloc.al_cap_paid", "Alloc 第 29 列（各世代每 GW 年產能，付費；供 O 欄）"),
    ("al_cap_free", "chip", "alloc.al_cap_free", "Alloc 第 30 列（各世代每 GW 年產能，免費；供 P 欄）"),
    ("al_hold_gen", "chip", "alloc.al_hold_gen", "Alloc 第 39 列（各世代每 GW 年經濟持有成本；供 W 欄）"),
    ("al_hold_train", "", "alloc.al_hold_train", "Alloc C52（AL_HoldTrain，研發世代每 GW 年經濟持有成本；供 T、U 欄）"),
]
# 沿用 alloc 算式、但不是 G 節某一欄的中間量（活頁簿把它們直接寫進 O、P、V 欄的公式裡）
REUSE_HELPERS = [
    ("al_gen_share_ok", "al_gen_share_ok", "Alloc C31（可服務世代的占比合計）；G 節 O、P 欄的公式把這一段直接寫在式子裡"),
    ("al_d_total", "al_d_total", "Alloc C11（D 合計＝付費 D＋免費 D）；G 節 V 欄的公式把這一段直接寫在式子裡"),
]
NA, SLO = '"整代不可達"', '"SLO 不可達"'
_S = "+".join(f"IF(AND({g}{{r}}>0,${c}$26=1),{g}{{r}},0)" for g, c, _ in GEN_COLS)
_NA = ",".join(f"AND({g}{{r}}>0,${c}$26=0)" for g, c, _ in GEN_COLS)
_W = lambda row: "+".join(f"IF(AND({g}{{r}}>0,${c}$26=1),{g}{{r}}*${c}${row},0)" for g, c, _ in GEN_COLS)  # noqa: E731
_H = "+".join(f"{g}{{r}}*${c}$39" for g, c, _ in GEN_COLS)
_HOLD = "sum_over(al_gen_share * al_hold_gen, chip)"
# M–W 欄：欄 → (名稱, 算式；以 @ 開頭＝沿用 alloc 的算式, 活頁簿公式樣式, 說明)
CHAIN = {
    "M": ("al_d_paid",
          "alloc.al_src_dem_010 * 1000000000 * 525600 * scn_apiratio / 1000000 + "
          "alloc.al_src_dem_012 * 1000000000 * scn_tokperprompt * 365 / 1000000 * (1 - scn_freeshare)",
          "=SRC_DEM_010*1000000000*525600*F{r}/1000000+SRC_DEM_012*1000000000*G{r}*365/1000000*(1-H{r})",
          "付費 D（API＋ChatGPT 付費）；G 節另寫的閉式（核心分成 C5–C9 五格）"),
    "N": ("al_d_free", "alloc.al_src_dem_012 * 1000000000 * scn_tokperprompt * 365 / 1000000 * scn_freeshare",
          "=SRC_DEM_012*1000000000*G{r}*365/1000000*H{r}", "免費 D（ChatGPT 免費）；G 節另寫的閉式（核心為 C6、C7、C10）"),
    "O": ("al_blend_cap_paid", "@alloc.al_blend_cap_paid",
          f'=IF(OR({_NA}),"整代不可達",IF(({_S})>0,({_W(29)})/({_S}),"SLO 不可達"))',
          "付費產能（世代組合後每 GW 年產能）"),
    "P": ("al_blend_cap_free", "@alloc.al_blend_cap_free",
          f'=IF(OR({_NA}),"整代不可達",IF(({_S})>0,({_W(30)})/({_S}),"SLO 不可達"))',
          "免費產能（世代組合後每 GW 年產能）"),
    "Q": ("al_serve_gw",
          f"where(al_blend_cap_paid == {NA}, {NA}, where(and(isnum(al_blend_cap_paid), isnum(al_blend_cap_free)), "
          f"where(and(al_blend_cap_paid > 0, al_blend_cap_free > 0), al_d_paid / al_blend_cap_paid + al_d_free / al_blend_cap_free, "
          f"{SLO}), {SLO}))",
          '=IF(O{r}="整代不可達","整代不可達",IF(AND(ISNUMBER(O{r}),ISNUMBER(P{r})),IF(AND(O{r}>0,P{r}>0),M{r}/O{r}+N{r}/P{r},'
          '"SLO 不可達"),"SLO 不可達"))',
          "服務 GW（token 路線）＝付費 D ÷ 付費產能＋免費 D ÷ 免費產能；G 節另寫的閉式（核心為 C35–C37）"),
    "R": ("al_rd_gw",
          f"where(and(isnum(alloc.al_fam_gwyr_total), isnum(alloc.al_ref_gwyr_total)), "
          f"scn_k * (scn_nmajor * alloc.al_fam_gwyr_total + scn_nrefresh * alloc.al_ref_gwyr_total), {SLO})",
          '=IF(AND(ISNUMBER(AL_FamGWyr),ISNUMBER(AL_RefGWyr)),E{r}*(C{r}*AL_FamGWyr+D{r}*AL_RefGWyr),"SLO 不可達")',
          "研發 GW 年＝k ×（N_major × 家族計畫＋N_refresh × 改版計畫）；與核心 C50 同式，三個輸入換成本列的情境值"),
    "S": ("al_q1",
          f"where(al_serve_gw_spend == {NA}, {NA}, where(and(isnum(al_serve_gw_spend), isnum(al_rd_gw)), "
          f"al_rd_gw / (al_rd_gw + al_serve_gw_spend), {SLO}))",
          '=IF(W{r}="整代不可達","整代不可達",IF(AND(ISNUMBER(W{r}),ISNUMBER(R{r})),R{r}/(R{r}+W{r}),"SLO 不可達"))',
          "Q1（R1）研發算力占比＝研發 GW ÷（研發 GW＋支出路線服務 GW）；G 節另寫的閉式（核心為 C56）"),
    "T": ("al_q2",
          f"where(al_serve_gw_spend == {NA}, {NA}, where(and(isnum(al_serve_gw_spend), isnum(al_rd_gw)), "
          f"al_rd_gw * al_hold_train / (al_rd_gw * al_hold_train + alloc.al_src_dem_004), {SLO}))",
          '=IF(W{r}="整代不可達","整代不可達",IF(AND(ISNUMBER(W{r}),ISNUMBER(R{r})),R{r}*AL_HoldTrain/(R{r}*AL_HoldTrain+SRC_DEM_004),'
          '"SLO 不可達"))',
          "Q2 研發算力成本占比＝研發算力成本 ÷（研發算力成本＋推論支出 SRC_DEM_004）；G 節另寫的閉式（核心為 C58）"),
    "U": ("al_rd_cost", "@alloc.al_rd_cost", '=IF(ISNUMBER(R{r}),R{r}*AL_HoldTrain,"SLO 不可達")',
          "研發算力成本＝研發 GW 年 × 研發世代持有成本"),
    "V": ("al_d_daily_ttok", "@alloc.al_d_daily_ttok", "=(M{r}+N{r})/365/1000000", "每日 token 合計"),
    "W": ("al_serve_gw_spend",
          f"where(al_blend_cap_paid == {NA}, {NA}, where({_HOLD} > 0, alloc.al_src_dem_004 / {_HOLD}, {SLO}))",
          f'=IF(O{{r}}="整代不可達","整代不可達",IF(({_H})>0,SRC_DEM_004/({_H}),"SLO 不可達"))',
          "服務 GW（支出路線）＝SRC_DEM_004 ÷ Σ（世代占比 × 各世代持有成本）；G 節另寫的閉式（核心為 C70）"),
}
# 沿用的欄：把 G 節公式換回核心的格之後，要與核心這一格的公式逐字相同。(核心格, [(樣式, 換成)])
_GEN_BACK = [(f"{g}{{r}}", f"{c}$18") for g, c, _ in GEN_COLS] + [(f"${c}${n}", f"{c}${n}") for _, c, _ in GEN_COLS for n in (26, 29, 30)]
REUSE_CHECK = {
    "O": ("C33", _GEN_BACK, "C31"),
    "P": ("C34", _GEN_BACK, "C31"),
    "U": ("C53", [("R{r}", "AL_RDGW")], None),
    "V": ("C12", [("(M{r}+N{r})", "AL_D")], "C11"),
}
CHECK = ("sens_self_check",
         "where(and(isnum(al_q1[alrow=chk]), isnum(al_q2[alrow=chk]), isnum(alloc.al_q1), isnum(alloc.al_q2)), "
         "where(and(abs(al_q1[alrow=chk] - alloc.al_q1) <= 0.000000000001, abs(al_q2[alrow=chk] - alloc.al_q2) <= 0.000000000001), 0, 1), "
         "where(and(not(isnum(al_q1[alrow=chk])), not(isnum(alloc.al_q1))), 0, 1))",
         "=IF(AND(ISNUMBER(S{k}),ISNUMBER(T{k}),ISNUMBER(AL_Q1),ISNUMBER(AL_Q2)),IF(AND(ABS(S{k}-AL_Q1)<=0.000000000001,"
         "ABS(T{k}-AL_Q2)<=0.000000000001),0,1),IF(AND(NOT(ISNUMBER(S{k})),NOT(ISNUMBER(AL_Q1))),0,1))",
         "自我檢查：同情境檢查列（輸入全為基準）的 Q1、Q2 須等於 Alloc D 節的 Q1、Q2（容差 1e-12）；0＝通過")
# 具名範圍 → alloc 的名稱（樣式裡出現的；核對用：範圍必須就是這一格）
AL_NAMES = {"AL_FamGWyr": ("F46", "al_fam_gwyr_total"), "AL_RefGWyr": ("F49", "al_ref_gwyr_total"),
            "AL_HoldTrain": ("C52", "al_hold_train"), "AL_Q1": ("C56", "al_q1"), "AL_Q2": ("C58", "al_q2"),
            "AL_RDGW": ("C50", "al_rd_gw"), "AL_RDCost": ("C53", "al_rd_cost"), "AL_D": ("C11", "al_d_total"),
            "AL_ServeGWSpend": ("C70", "al_serve_gw_spend"), "AL_UnavailTxt": ("C123", "al_unavail_txt")}


def _mm(fn, x, guard):
    """Excel 的 MIN／MAX 會略過文字格（例：某情境「整代不可達」）。本規格的 min_over／max_over 遇文字會報錯，
    所以把文字格換成基準值 guard：基準情境本身就在範圍裡，換成基準值不影響最小、最大。"""
    return f'where(isnum({guard}), {fn}(where(isnum({x}), {x}, {guard}), alscn), "—")'


_Q1, _Q2, _RC, _SG = "al_q1[alrow=scn]", "al_q2[alrow=scn]", "al_rd_cost[alrow=scn]", "al_serve_gw[alscn={k}, alrow=scn]"
_SERVE = ("where(and(isnum(" + _SG + "), isnum(alloc.al_serve_gw_spend)), alloc.al_serve_gw_spend / " + _SG +
          ", alloc.al_unavail_txt)")
# L1 頁上就地翻成算式的格：(格, 名稱, 算式, 活頁簿公式, 說明)
FACES = [
    ("E37", "l1_q1_sens_min", _mm("min_over", _Q1, "alloc.al_q1"), '=IF(ISNUMBER(IF_AllocQ1),MIN(AL_SensQ1),"—")',
     "問 1（Q1 研發算力占比）的低端＝15 個情境的最小 Q1"),
    ("F37", "l1_q1_sens_max", _mm("max_over", _Q1, "alloc.al_q1"), '=IF(ISNUMBER(IF_AllocQ1),MAX(AL_SensQ1),"—")',
     "問 1（Q1 研發算力占比）的高端＝15 個情境的最大 Q1"),
    ("E38", "l1_q2_sens_min", _mm("min_over", _Q2, "alloc.al_q2"), '=IF(ISNUMBER(IF_AllocQ2),MIN(AL_SensQ2),"—")',
     "問 2（Q2 研發算力成本占比）的低端＝15 個情境的最小 Q2"),
    ("F38", "l1_q2_sens_max", _mm("max_over", _Q2, "alloc.al_q2"), '=IF(ISNUMBER(IF_AllocQ2),MAX(AL_SensQ2),"—")',
     "問 2（Q2 研發算力成本占比）的高端＝15 個情境的最大 Q2"),
    ("E39", "l1_rd_cost_sens_min", _mm("min_over", _RC, "alloc.al_rd_cost"), '=IF(ISNUMBER(AL_RDCost),MIN(AL_SensCost),"—")',
     "問 3（研發算力成本，L1_Ans3）的低端＝15 個情境的最小研發算力成本"),
    ("F39", "l1_rd_cost_sens_max", _mm("max_over", _RC, "alloc.al_rd_cost"), '=IF(ISNUMBER(AL_RDCost),MAX(AL_SensCost),"—")',
     "問 3（研發算力成本，L1_Ans3）的高端＝15 個情境的最大研發算力成本"),
    ("D68", "l1_scale_rd", 'where(isnum(alloc.al_rd_cost), alloc.al_src_dem_006 / alloc.al_rd_cost, "—")',
     '=IF(ISNUMBER(L1_Ans3),SRC_DEM_006/L1_Ans3,"—")',
     "研發端規模係數（基準）＝訓練支出 SRC_DEM_006 ÷ 研發算力成本；基準欄只讀 alloc，與低／高放在同一個模組"),
    ("E68", "l1_scale_rd_lo", 'where(isnum(l1_rd_cost_sens_max), alloc.al_src_dem_006 / l1_rd_cost_sens_max, "—")',
     '=IF(ISNUMBER(L1_Ans3_Hi),SRC_DEM_006/L1_Ans3_Hi,"—")', "研發端規模係數（低）＝SRC_DEM_006 ÷ 研發算力成本的高端"),
    ("F68", "l1_scale_rd_hi", 'where(isnum(l1_rd_cost_sens_min), alloc.al_src_dem_006 / l1_rd_cost_sens_min, "—")',
     '=IF(ISNUMBER(L1_Ans3_Lo),SRC_DEM_006/L1_Ans3_Lo,"—")', "研發端規模係數（高）＝SRC_DEM_006 ÷ 研發算力成本的低端"),
    ("E69", "l1_scale_serve_lo", _SERVE.replace("{k}", "tokperprompt_hi"),
     "=IF(AND(ISNUMBER(Alloc!$Q$89),ISNUMBER(AL_ServeGWSpend)),AL_ServeGWSpend/Alloc!$Q$89,AL_UnavailTxt)",
     "服務端落差（低；L1_ScaleServe_Lo）＝支出路線服務 GW ÷「每則提示 token 數 高」情境的 token 路線服務 GW"),
    ("F69", "l1_scale_serve_hi", _SERVE.replace("{k}", "tokperprompt_lo"),
     "=IF(AND(ISNUMBER(Alloc!$Q$88),ISNUMBER(AL_ServeGWSpend)),AL_ServeGWSpend/Alloc!$Q$88,AL_UnavailTxt)",
     "服務端落差（高；L1_ScaleServe_Hi）＝支出路線服務 GW ÷「每則提示 token 數 低」情境的 token 路線服務 GW"),
]
# L1／Interface 上被 FACES 樣式引用的轉接格：名稱 → 必須等於這個公式（核對用）
FORWARDS = {"IF_AllocQ1": "=AL_Q1", "IF_AllocQ2": "=AL_Q2", "L1_Ans3": "=AL_RDCost"}
SENS_RANGES = {"AL_SensQ1": "S", "AL_SensQ2": "T", "AL_SensCost": "U", "AL_SensDaily": "V", "AL_SensCheck": "X"}
MOD_NOTE = ("v22.6 Alloc 頁 G 節（敏感度表）搬家（段 C）：15 個情境 × 情境列／檢查列（維度 alscn × alrow），服務世代四欄用 chip；"
            "輸入端點讀 alloc_in，核心的中間量讀 alloc；與核心同一條公式的欄以 @alloc.名稱 沿用算式；"
            "「全 GB200」「全 VR200」兩個情境的世代占比常數在 alloc_sens.csv；另含 L1 上讀 G 節的低／高端；不讀橋接檔；排在 alloc 之後")
OWNER_NOTE = "段 C（G 節敏感度表，第 78–111 列；沒有凍結格）"
INPUT_HDR = ["name", "chip", "value", "unit", "tag", "low", "high", "source", "date", "note_zh"]
FORMULA_HDR = ["name", "dims", "expr", "unit", "note_zh"]
CELLMAP_HDR = ["module", "sheet", "cell", "name", "coords", "status", "note_zh"]


def is_formula(v):
    return isinstance(v, str) and v.startswith("=")


def read_rows(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path, header, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def build(wb_path):
    wbf = openpyxl.load_workbook(wb_path)
    ws, l1 = wbf[PAGE], wbf["L1"]
    names = {n: d.attr_text for n, d in wbf.defined_names.items()}
    ain_ext = {r["ext_name"]: r["name"] for r in read_rows(os.path.join(REPO, "data", "names", "alloc_in.csv")) if r["name"]}
    ain_in = {}
    for r in read_rows(os.path.join(REPO, "data", "inputs", "alloc_in.csv")):
        ain_in.setdefault(r["name"], r)
    up_formulas = {r["name"]: r for r in read_rows(os.path.join(REPO, "data", "formulas", f"{UP}.csv"))}
    up_inputs = {r["name"] for r in read_rows(os.path.join(REPO, "data", "inputs", f"{UP}.csv"))}
    errs = []
    rows = [(r + off, k, rk) for rk, off, _, _ in ROWKIND for r, k in SCN]          # (列號, 情境鍵, 列別)
    scn_label = {k: clean(ws[f"A{r}"].value) for r, k in SCN}

    def co(k, rk, chip=None):
        return f"alscn={k};alrow={rk}" + (f";chip={chip}" if chip else "")

    for n, (cell, name) in AL_NAMES.items():
        if names.get(n) != f"Alloc!${cell[0]}${cell[1:]}" or (name not in up_formulas):
            errs.append(f"具名範圍 {n} 不是 Alloc!{cell} 或 alloc 沒有算式 {name}")
    for n in ("al_src_dem_004", "al_src_dem_006", "al_src_dem_010", "al_src_dem_012"):
        if n not in up_inputs:
            errs.append(f"alloc 的輸入表沒有 {n}")
    for n, col in SENS_RANGES.items():
        if names.get(n) != f"Alloc!${col}${SCN[0][0]}:${col}${SCN[-1][0]}":
            errs.append(f"具名範圍 {n} 不是 {col}{SCN[0][0]}:{col}{SCN[-1][0]}")

    inputs, formulas, cellmap = [], [], []
    for r, k in SCN:
        cellmap.append([MOD, PAGE, f"A{r}", "", f"alscn={k}", "label", f"dims:alscn:{k}"])
    for name, hd, expr, note in HELPERS:
        formulas.append([name, hd, expr, up_formulas[name]["unit"],
                         f"上游值（{note}），供沿用的 alloc 算式與本模組算式以同名讀取；不是 G 節的一格"])
    for name, src, note in REUSE_HELPERS:
        formulas.append([name, DIMS, f"@{UP}.{src}", up_formulas[src]["unit"],
                         f"{note}；算式沿用 alloc.{src}（{up_formulas[src]['expr']}），名稱在本模組解析（讀本列情境的值）；不是 G 節的一格"])

    # ---------------- C–H 欄：每格＝一個 alloc_in 具名範圍
    for col, name in IN_COLS.items():
        ref = {}
        for r, k, rk in rows:
            v = ws[f"{col}{r}"].value
            if not (is_formula(v) and v[1:] in ain_ext):
                errs.append(f"{col}{r} 不是單一 alloc_in 具名範圍的引用：{v!r}")
                continue
            ref[(k, rk)] = ain_ext[v[1:]]
            cellmap.append([MOD, PAGE, f"{col}{r}", name, co(k, rk), "ok", ""])
        if errs:
            continue
        base = ref[("base", "scn")]
        if any(ref[(k, "chk")] != base for _, k in SCN):
            errs.append(f"{col} 欄的檢查列不是全部讀基準 {base}")
        expr, moved = f"alloc_in.{base}", []
        for _, k in reversed(SCN):
            if ref[(k, "scn")] != base:
                expr = f'where(and(alrow == "scn", alscn == "{k}"), alloc_in.{ref[(k, "scn")]}, {expr})'
                moved.insert(0, f"「{scn_label[k]}」讀 {ref[(k, 'scn')]}")
        hdr = clean(ws[f"{col}{HDR_ROW}"].value)
        formulas.append([name, DIMS, expr, ain_in[base]["unit"],
                         f"本列用的 {hdr}。{VER} Alloc {col}{SCN[0][0]}:{col}{rows[-1][0]}；{'、'.join(moved)}，"
                         f"其餘情境與檢查列讀基準 alloc_in.{base}"])

    # ---------------- I–L 欄：世代占比（chip）
    const = {}
    for g, c, chip in GEN_COLS:
        core = ws[f"{c}{GEN_SHARE_ROW}"].value
        for r, k, rk in rows:
            v = ws[f"{g}{r}"].value
            if is_formula(v):
                if v != core:
                    errs.append(f"{g}{r} 的公式 {v} 與 Alloc {c}{GEN_SHARE_ROW}（{core}）不同")
                cellmap.append([MOD, PAGE, f"{g}{r}", GEN_SHARE, co(k, rk, chip), "ok", ""])
            elif isinstance(v, (int, float)) and not isinstance(v, bool) and rk == "scn" and k in MIX_INPUT:
                const.setdefault(k, {})[chip] = (f"{g}{r}", v)
                cellmap.append([MOD, PAGE, f"{g}{r}", MIX_INPUT[k], f"chip={chip}", "input", co(k, rk, chip)])
            else:
                errs.append(f"{g}{r} 不是預期的公式或情境常數：{v!r}")
    expr = f"{UP}.{GEN_SHARE}"
    share_unit = up_formulas[GEN_SHARE]["unit"]
    for _, k in reversed(SCN):
        if k not in const:
            continue
        if len(const[k]) != len(GEN_COLS):
            errs.append(f"情境 {k} 的世代占比不是四欄都是常數")
        expr = f'where(and(alrow == "scn", alscn == "{k}"), {MIX_INPUT[k]}, {expr})'
    if set(const) != set(MIX_INPUT):
        errs.append(f"世代占比為常數的情境 {sorted(const)} 與預期 {sorted(MIX_INPUT)} 不同")
    for k, iname in MIX_INPUT.items():
        for _, _, chip in GEN_COLS:
            cell, v = const.get(k, {}).get(chip, ("?", 0))
            inputs.append([iname, chip, repr(float(v)), share_unit, "", "", "", f"{VER} 活頁簿 {PAGE}!{cell}", "",
                           f"情境「{scn_label[k]}」指定的服務世代占比（G 節的常數格；{chip}）；其他情境與檢查列讀 alloc.{GEN_SHARE}；"
                           "G 節沒有標記欄，tag 留空"])
    formulas.append([GEN_SHARE, DIMS + ",chip", expr, share_unit,
                     f"本列用的服務世代占比。{VER} Alloc I{SCN[0][0]}:L{rows[-1][0]}（I–L 欄＝Hopper、GB200、GB300、VR200）；"
                     f"「{scn_label['mix_all_gb200']}」「{scn_label['mix_all_vr200']}」讀本模組輸入表的常數，"
                     f"其餘情境與檢查列讀 alloc.{GEN_SHARE}（Alloc 第 {GEN_SHARE_ROW} 列，公式逐字相同）"])

    # ---------------- M–W 欄：推導鏈
    n_reuse = 0
    for col, (name, expr, xl, note) in CHAIN.items():
        for r, k, rk in rows:
            if ws[f"{col}{r}"].value != xl.replace("{r}", str(r)):
                errs.append(f"{col}{r} 公式與預期樣式不符：{ws[f'{col}{r}'].value}")
            cellmap.append([MOD, PAGE, f"{col}{r}", name, co(k, rk), "ok", ""])
        raw = ws[f"{col}{BASE_ROW}"].value
        hdr = clean(ws[f"{col}{HDR_ROW}"].value)
        where = f"{VER} Alloc {col}{SCN[0][0]}:{col}{rows[-1][0]}（{hdr}）"
        if expr.startswith("@"):
            n_reuse += 1
            src = expr[1:].split(".", 1)[1]
            core, subs, inline = REUSE_CHECK[col]
            back = raw
            for a, b in subs:
                back = back.replace(a.replace("{r}", str(BASE_ROW)), b)
            want = ws[core].value
            if inline:      # 核心把一段中間量放在另一格（inline）；G 節直接寫在式子裡 → 換回那一格再比
                body = ws[inline].value[1:]
                ref = [n for n, (cell, _) in AL_NAMES.items() if cell == inline]
                back = back.replace(body if body.startswith("(") else f"({body})", inline)
                for n in ref:
                    want = want.replace(n, inline)
                    back = back.replace(n, inline)
                if col == "V":      # AL_D＝C11＝AL_DPaid+AL_DFree；G 節寫成 (M+N)
                    if ws[inline].value != "=AL_DPaid+AL_DFree" or names.get("AL_DPaid") != "Alloc!$C$9" or \
                            names.get("AL_DFree") != "Alloc!$C$10":
                        errs.append("Alloc C11 不是 =AL_DPaid+AL_DFree")
            if back != want:
                errs.append(f"{col} 欄（沿用 alloc.{src}）換回核心的格之後與 Alloc {core} 不同：\n  {back}\n  {want}")
            formulas.append([name, DIMS, expr, up_formulas[src]["unit"],
                             f"{note}。{where}；算式沿用 alloc.{src}（公式與 Alloc {core} 逐字相同，只是欄位換成本列的格），"
                             f"名稱在本模組解析（讀本列情境的值）；原算式（第 {BASE_ROW} 列）：{raw}"])
        else:
            unit = up_formulas[name]["unit"] if name in up_formulas else ""
            formulas.append([name, DIMS, expr, unit, f"{note}。{where}；原算式（第 {BASE_ROW} 列）：{raw}"])

    # ---------------- X 欄：自我檢查（只有情境列）
    name, expr, xl, note = CHECK
    for r, k in SCN:
        if ws[f"X{r}"].value != xl.replace("{k}", str(r + ROWKIND[1][1])):
            errs.append(f"X{r} 公式與預期樣式不符：{ws[f'X{r}'].value}")
        cellmap.append([MOD, PAGE, f"X{r}", name, f"alscn={k}", "ok", ""])
    formulas.append([name, "alscn", expr, "旗標", f"{note}。{VER} Alloc X{SCN[0][0]}:X{SCN[-1][0]}；原算式（第 {BASE_ROW} 列）：{ws[f'X{BASE_ROW}'].value}"])

    # ---------------- L1 上讀 G 節的格
    for n, f in FORWARDS.items():
        sh, cell = names[n].replace("$", "").split("!")
        if wbf[sh][cell].value != f:
            errs.append(f"{n}（{sh}!{cell}）不是 {f}：{wbf[sh][cell].value}")
    for cell, name, expr, xl, note in FACES:
        if l1[cell].value != xl:
            errs.append(f"L1!{cell} 公式與預期樣式不符：{l1[cell].value}")
        row = cell[1:]
        formulas.append([name, "", expr, clean(l1[f"G{row}"].value),
                         f"{note}。{VER} L1 {cell}（{clean(l1[f'A{row}'].value)}）；L1 頁上另有運算的格，公式就地翻成本模組的算式；"
                         f"原算式：{xl}" + ("；Excel 的 MIN／MAX 略過文字格，這裡把文字格換成基準值（基準情境本身在範圍內，不影響結果）"
                                        if "_over(" in expr else "")])
        cellmap.append([MOD, "L1", cell, name, "", "face",
                        f"L1 頁上的格：公式已就地翻成 {MOD}.{name}，算出的值須等於此格"])

    # ---------------- 第 78–111 列沒對到的數值或公式格
    mapped = {r[2] for r in cellmap if r[1] == PAGE}
    for rw in ws.iter_rows(min_row=FIRST_ROW, max_row=LAST_ROW):
        for cell in rw:
            v = cell.value
            if ((isinstance(v, (int, float)) and not isinstance(v, bool)) or is_formula(v)) and cell.coordinate not in mapped:
                errs.append(f"{cell.coordinate} 有數值或公式但沒有對應：{v!r}")
    if errs:
        raise SystemExit("核對失敗，未寫檔：\n" + "\n".join(errs))

    new_dims = [["alscn", k, i, scn_label[k], f"{VER} Alloc G 節第 {r} 列（情境列）與第 {r + ROWKIND[1][1]} 列（檢查列）", ""]
                for i, (r, k) in enumerate(SCN, 1)]
    new_dims += [["alrow", rk, i, lab, note, ""] for i, (rk, _, lab, note) in enumerate(ROWKIND, 1)]

    # ---------------- 下游名稱對照：具名範圍的每一格都對到本模組同一個名稱
    bycell = {(r[1], r[2]): r for r in cellmap if r[5] in ("ok", "face")}
    name_rows = []
    for dn, text in sorted(names.items()):
        m = re.fullmatch(r"'?([A-Za-z0-9_]+)'?!\$([A-Z]+)\$(\d+)(?::\$([A-Z]+)\$(\d+))?", text or "")
        if not m or m.group(1) not in (PAGE, "L1"):
            continue
        sh, c1, r1, c2, r2 = m.groups()
        if c2 and c2 != c1:
            continue
        hits = [bycell.get((sh, f"{c1}{r}")) for r in range(int(r1), int(r2 or r1) + 1)]
        if not all(hits) or len({h[3] for h in hits}) != 1:
            continue
        common = None
        for h in hits:
            items = set(x for x in h[4].split(";") if x)
            common = items if common is None else common & items
        ref = f"{sh}!{c1}{r1}" + (f":{c2}{r2}" if r2 else "")
        how = "就在本模組的格" if sh == PAGE else "L1 頁上的格，公式已就地翻成本模組的算式"
        name_rows.append([dn, hits[0][3], ",".join(sorted(common)), f"{ref}（{len(hits)} 格；{how}）"])
    return dict(inputs=inputs, formulas=formulas, cellmap=cellmap, dims=new_dims, names=name_rows, n_reuse=n_reuse)


def main(argv):
    wb = argv[0] if argv else DEFAULT_WB
    out = build(wb)
    append_dims(os.path.join(REPO, "data", "dims.csv"), out["dims"])
    write_csv(os.path.join(REPO, "data", "inputs", f"{MOD}.csv"), INPUT_HDR, out["inputs"])
    write_csv(os.path.join(REPO, "data", "formulas", f"{MOD}.csv"), FORMULA_HDR, out["formulas"])
    write_csv(os.path.join(REPO, "data", "names", f"{MOD}.csv"), ["ext_name", "name", "select", "note_zh"], out["names"])
    write_csv(CELLMAP, CELLMAP_HDR, out["cellmap"])
    set_rows(os.path.join(REPO, "data", "modules.csv"), [(MOD, "", "", MOD_NOTE)], lambda r: r[0])
    set_rows(os.path.join(REPO, "data", "names", "_sheet_owner.csv"), [(PAGE, MOD, OWNER_NOTE)], lambda r: (r[0], r[1]))
    st = {}
    for r in out["cellmap"]:
        st[(r[1], r[5])] = st.get((r[1], r[5]), 0) + 1
    print(f"算式 {len(out['formulas'])} 條（沿用 alloc {out['n_reuse'] + len(REUSE_HELPERS)} 條）；情境常數 {len(out['inputs'])} 格；"
          f"下游名稱 {len(out['names'])} 個；對照表 {st}")


if __name__ == "__main__":
    main(sys.argv[1:])
