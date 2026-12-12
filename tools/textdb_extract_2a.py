"""從 v22.6 活頁簿抽出 Tech_Registry、Har_In、Calib 三頁，寫成文字資料庫（段 2A，搬家用）。

用法：python3 tools/textdb_extract_2a.py [活頁簿路徑] [模組 …]
      模組：tech_registry har_in calib_v22（預設三個全部，依此順序）

產出（每個模組）：
  data/inputs/<模組>.csv           常數格、直接引用 SRC_ 的格、算式用到的 SRC_ 運算元、文字分類欄的 0／1 編碼
  data/inputs/<模組>_bridge.csv    計算器表達不了的格（活頁簿值凍結；tag Derived；只有 har_in、calib_v22 有）
  data/formulas/<模組>.csv         算式（由活頁簿公式逐格翻譯；同一列各格翻出不同算式時以 where(維度 == 鍵, …) 選擇）
  data/names/<模組>.csv            活頁簿具名範圍與 L1 引用 → name 對照
  tests/calc/textdb_2a_cellmap.csv 活頁簿每一格 → 模組、name、維度鍵、狀態（驗收測試用）
  data/dims.csv、data/modules.csv  只在檔尾追加（已有的 dim+key、module 不重複寫）

本檔只含「哪一格對應哪個名稱」的位址表；所有數值都在執行時從活頁簿讀出。
公式翻譯見 tools/xl_translate.py；Tech_Registry 的四條算式（K、P、T 欄與掛鉤彙總）因為讀文字欄，手寫在 TR_FORMULAS。
"""
import csv
import os
import re
import sys

import openpyxl

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools"))
from textdb_extract_perf import clean, num, range_from_text, src_tag, tag_from_text  # noqa: E402
from xl_translate import Translator, Untranslatable, split_ref  # noqa: E402

DEFAULT_WB = os.path.join(REPO, "model", "20261212_Tokenomics_v22.6.xlsx")
VER = "v22.6"
TODAY = "2026-12-12"
COLS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
UPSTREAM_CELLMAP = os.path.join(REPO, "tests", "calc", "upstream_cellmap.csv")
CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_2a_cellmap.csv")
GEN_KEYS = ["H100", "GB200", "GB300", "VR200", "RubinUltra"]
ORDER = ["tech_registry", "har_in", "calib_v22"]
SHEET = {"tech_registry": "Tech_Registry", "har_in": "Har_In", "calib_v22": "Calib"}
PREFIX = {"tech_registry": "tr", "har_in": "hi", "calib_v22": "cal"}
MOD_NOTE = {
    "tech_registry": "v22.6 Tech_Registry 頁搬家（段 2A）：技術登錄、有效倍數與掛鉤彙總；不讀橋接檔",
    "har_in": "v22.6 Har_In 頁搬家（段 2A）：harness 檔案、成功率參數與證據；T12 開關以跨模組引用 tech_registry 讀取；"
              "LN 算式格讀 har_in_bridge",
    "calib_v22": "v22.6 舊校準（Calib 頁原樣搬家，段 2A），供基線與下游相容；新校準見 calib_bench。"
                 "Spec_Rack、Arch、Serving 以跨模組引用讀取；名稱層級循環的一格讀 calib_v22_bridge",
}


def cols(a, b):
    return COLS[COLS.index(a):COLS.index(b) + 1]


# ================================================================ 維度
def tr_dims(ws):
    out = []
    for i, r in enumerate(range(5, 17), 1):
        k = ws[f"A{r}"].value
        note = "｜".join(f"{h}：{clean(ws[f'{c}{r}'].value)}" for c, h in
                        [("A", "ID"), ("D", "作用物理量"), ("Q", "證據標記"), ("R", "來源／說明"), ("S", "下次檢查觸發")])
        out.append(("tech", k, i, clean(ws[f"B{r}"].value), f"v22.6 Tech_Registry 第 {r} 列｜" + note))
    for i, r in enumerate(range(20, 31), 1):
        out.append(("hook", ws[f"A{r}"].value, i, clean(ws[f"B{r}"].value),
                    f"v22.6 Tech_Registry 第 {r} 列｜作用位置：{clean(ws[f'D{r}'].value)}"))
    for i, (k, lab) in enumerate([("main", "主流"), ("early", "早期採用"), ("research", "研究"),
                                  ("tracking", "追蹤中")], 1):
        out.append(("trstat", k, i, lab, "Tech_Registry I 欄「狀態」的分類（段 2A；以 0／1 輸入 tr_status_is 表示）"))
    return out


TASKS = [("chat", "C"), ("rchat", "D"), ("agent1", "E"), ("multiagent", "F"), ("coding", "G")]
METR = [("gpt5", 77), ("gpt52", 78), ("gpt54", 79), ("gem31", 80)]
CALPT = [("f_fit1", "C"), ("f_fit2", "D"), ("f_sglang", "E"), ("f_vllm_gb300", "F"), ("f_vllm_gb200", "G"),
         ("f_cmp_gb200", "H"), ("f_cmp_gb300", "I")]
ETAPC = [("ep_lo", "C"), ("ep_base", "D"), ("ep_hi", "E")]
MLPT = [("m_gb300_int", "C"), ("m_gb200_int", "D"), ("m_vr200_int", "E"), ("m_gb300_srv", "F"),
        ("m_h200_srv", "G"), ("m_gb200_srv", "H")]
JPT = [("j_hopper_cal", "C"), ("j_gb200_cal", "D"), ("j_v15", "E"), ("j_v7", "F"), ("j_v8", "G")]
LPT = [("l_v20", "C"), ("l_v21", "D"), ("l_v22", "E")]


def hi_dims(wbv):
    wl, ws = wbv["Workload"], wbv["Har_In"]
    out = []
    for i, (k, c) in enumerate(TASKS, 1):
        out.append(("task", k, i, clean(wl[f"{c}4"].value),
                    f"v22.6 Workload 第 {c} 欄任務（Har_In 欄頭）｜任務期程類別：{clean(ws[f'{c}54'].value)}"))
    for i, (k, r) in enumerate(METR, 1):
        out.append(("metrm", k, i, clean(ws[f"A{r}"].value), f"v22.6 Har_In 第 {r} 列：METR TH1.1 證據模型"))
    return out


def cal_dims(wbv):
    ws = wbv["Calib"]
    out = []

    def notes(c, rows):
        return "｜".join(f"{clean(ws[f'A{r}'].value)}：{clean(ws[f'{c}{r}'].value)}" for r in rows
                        if ws[f"{c}{r}"].value is not None)
    for i, (k, c) in enumerate(CALPT, 1):
        out.append(("calpt", k, i, clean(ws[f"{c}20"].value),
                    "v22.6 Calib B 節錨點｜" + notes(c, [9, 12, 18, 19, 21, 87])))
    for i, (k, c) in enumerate(ETAPC, 1):
        out.append(("etapc", k, i, f"η_p＝{ws[f'{c}90'].value}", "v22.6 Calib G 節 η_p 敏感度欄"))
    for i, (k, c) in enumerate(MLPT, 1):
        out.append(("mlpt", k, i, clean(ws[f"{c}116"].value), "v22.6 Calib H 節 MLPerf 驗證點｜" + notes(c, [121, 123])))
    for i, (k, c) in enumerate(JPT, 1):
        out.append(("jpt", k, i, clean(ws[f"{c}159"].value), "v22.6 Calib J 節 η 校準與條件對齊點"))
    for i, (k, c) in enumerate(LPT, 1):
        out.append(("lpt", k, i, clean(ws[f"{c}210"].value), "v22.6 Calib L 節大批次驗證點"))
    return out


# ================================================================ 位址表
# 每個區塊：("rows", 第一列→name 的 dict, [(欄, 座標)], 單位來源) 或 ("cols", 欄→(name, 單位), [(列, 座標)])
#          ("cell", 格, name, 單位)
def by(dim, pairs):
    return [(c, {dim: k}) for k, c in pairs]


TR = dict(
    sheet="Tech_Registry", orient={"tech": "row", "hook": "row"},
    blocks=[
        ("cols", {"E": ("tr_mult_lo", "x"), "F": ("tr_mult_base", "x"), "G": ("tr_mult_hi", "x"),
                  "H": ("tr_case", "選擇"), "J": ("tr_labs", "家"), "K": ("tr_mainstream", ""),
                  "N": ("tr_adopt", "%"), "O": ("tr_switch", "0／1"), "P": ("tr_eff_mult", "x"),
                  "T": ("tr_check", "")},
         [(r, {"tech": f"T{r - 4:02d}"}) for r in range(5, 17)]),
        ("cell", "J17", "tr_main_min", "家"),
        ("rows", {r: "tr_hook_mult" for r in range(20, 31)}, [("E", None)], "x"),
    ],
    text_cols={"A": "tech", "B": "tech", "D": "tech", "Q": "tech", "R": "tech", "S": "tech"},
    region=[(range(5, 17), cols("A", "T")), (range(17, 18), ["J"]), (range(20, 31), ["E"])],
)

HI = dict(
    sheet="Har_In", orient={"task": "col", "tier": "col", "metrm": "row"},
    blocks=[
        ("cell", "C5", "hi_profile", None), ("cell", "C6", "hi_profile_name", None),
        ("cell", "C7", "hi_w", None), ("cell", "C8", "hi_p_min", None),
        ("rows", {12: "hi_p2_turns", 13: "hi_p2_rho", 14: "hi_p2_think", 15: "hi_p2_hist", 16: "hi_p2_cache_dpp",
                  17: "hi_p2_subagents", 18: "hi_p2_ret_hr", 19: "hi_p2_horizon",
                  24: "hi_p3_turns", 25: "hi_p3_rho", 26: "hi_p3_think", 27: "hi_p3_hist", 28: "hi_p3_cache_dpp",
                  29: "hi_p3_subagents", 30: "hi_p3_ret_hr", 31: "hi_p3_horizon",
                  36: "hi_sel_turns", 37: "hi_sel_rho", 38: "hi_sel_think", 39: "hi_sel_hist", 40: "hi_sel_cache_dpp",
                  41: "hi_sel_subagents", 42: "hi_sel_ret_hr", 43: "hi_sel_horizon", 53: "hi_task_len_hr"},
         by("task", TASKS), "B"),
        ("rows", {48: "hi_h50_hr", 49: "hi_h50_lo_hr", 50: "hi_h50_hi_hr"},
         by("tier", [("Luna", "C"), ("Sol", "D"), ("Astra", "E"), ("Terra", "F")]), "B"),
        ("cell", "C51", "hi_beta", "x"), ("cell", "D51", "hi_beta_lo", "x"), ("cell", "E51", "hi_beta_hi", "x"),
        ("cell", "C61", "hi_sens_turns_lo", "x"), ("cell", "D61", "hi_sens_turns_hi", "x"),
        ("cell", "C62", "hi_sens_think_lo", "x"), ("cell", "D62", "hi_sens_think_hi", "x"),
        ("cell", "C63", "hi_sens_rho_lo", "%"), ("cell", "D63", "hi_sens_rho_hi", "%"),
        ("cell", "C64", "hi_sens_hist_lo", "x"), ("cell", "D64", "hi_sens_hist_hi", "x"),
        ("cell", "C65", "hi_sens_horizon_lo", "x"), ("cell", "D65", "hi_sens_horizon_hi", "x"),
        ("cell", "C66", "hi_sens_ret_lo_hr", "hr"), ("cell", "D66", "hi_sens_ret_hi_hr", "hr"),
        ("cell", "C70", "hi_arc_astra_std_succ", "%"), ("cell", "D70", "hi_arc_astra_std_cost", "$"),
        ("cell", "C71", "hi_arc_astra_pa_succ", "%"), ("cell", "D71", "hi_arc_astra_pa_cost", "$"),
        ("cell", "C72", "hi_arc_astra_pah_succ", "%"), ("cell", "D72", "hi_arc_astra_pah_cost", "$"),
        ("cell", "E72", "hi_arc_astra_pah_tok_ratio", "x"),
        ("cell", "C73", "hi_arc_opus5_std_succ", "%"), ("cell", "C74", "hi_arc_opus5_nv_succ", "%"),
        ("cell", "E75", "hi_anth_multi_tok_ratio", "x"),
        ("cols", {"C": ("hi_metr_h50_hr", "hr"), "D": ("hi_metr_h80_hr", "hr"), "E": ("hi_metr_ratio", "x"),
                  "F": ("hi_metr_beta", "x")}, [(r, {"metrm": k}) for k, r in METR]),
    ],
    labels={**{f"{c}{r}": ("task", k) for r in (11, 23, 35, 52) for k, c in TASKS},
            **{f"{c}47": ("tier", t) for t, c in [("Luna", "C"), ("Sol", "D"), ("Astra", "E"), ("Terra", "F")]},
            **{f"{c}54": ("task", k) for k, c in TASKS}},
    headers=["C60", "D60", "C69", "D69", "E69", "C76", "D76", "E76", "F76"],
    region=[(range(5, 81), cols("C", "G"))],
)

_F = {9: None, 10: "gen_idx", 13: "mtp", 14: "spd_tps", 15: "isl", 16: "osl", 17: "meas_tps",
      23: "peak_pf", 24: "hbm_gb", 25: "hbm_bw_tbs", 26: "ep_bw_tbs", 27: "ep_width_base", 28: "exp_bpp",
      29: "nonexp_bpp", 30: "active_params", 31: "layers", 32: "d_model", 33: "active_experts",
      34: "nonexp_params", 35: "exp_params", 36: "kv_bpt", 37: "attn_flops_per_tok", 38: "full_attn_frac",
      39: "full_attn_span", 40: "other_compress", 41: "other_window", 42: "ctx_dec", 43: "att_tok_dec",
      44: "flops_dec_g", 45: "pos_pre", 46: "att_tok_pre", 47: "flops_pre_g", 48: "hbm_avail_gb",
      49: "attn_tp", 50: "ep_width", 51: "w_per_gpu_gb", 52: "drafts", 53: "accept", 54: "pre_tps_base",
      55: "t_comp1_ms", 56: "meas_dec_tps", 57: "meas_batch", 75: "eta_d", 76: "tl_us", 77: "eta_p",
      78: "pre_tps", 79: "t_fixed_ms", 80: "t_seq_ms", 81: "b_slo", 82: "b_cap", 83: "b_star",
      84: "dec_tps", 85: "model_tps", 86: "ratio"}
_H = {117: "gen_idx", 118: "spd_min_tps", 119: "mtp", 120: "meas_out_tps", 124: "peak_pf", 125: "hbm_gb",
      126: "hbm_bw_tbs", 127: "ep_bw_tbs", 128: "ep_width_base", 129: "exp_bpp", 130: "nonexp_bpp",
      131: "hbm_avail_gb", 132: "attn_tp", 133: "ep_width", 134: "w_per_gpu_gb", 135: "ctx_dec",
      136: "flops_dec_g", 137: "flops_pre_g", 138: "drafts", 139: "accept", 140: "eta_d", 141: "tl_us",
      142: "eta_p", 143: "pre_tps", 144: "t_fixed_ms", 145: "t_seq_ms", 146: "b_star", 147: "dec_tps",
      148: "model_out_tps", 149: "ratio"}
_J = {160: "gen_idx", 161: "isl", 162: "osl", 163: "ep_set", 164: "spd_min_tps", 165: "batch_fix", 166: "mtp",
      167: "target_tps", 169: "peak_pf", 170: "hbm_gb", 171: "hbm_bw_tbs", 172: "ep_bw_tbs",
      173: "ep_width_base", 174: "exp_bpp", 175: "nonexp_bpp", 176: "hbm_avail_gb", 177: "attn_tp",
      178: "ep_width", 179: "w_per_gpu_gb", 180: "ctx_dec", 181: "flops_dec_g", 182: "drafts", 183: "accept",
      184: "eta_d", 185: "tl_us", 186: "t_fixed_ms", 187: "t_comp_ms", 188: "t_kv_ms", 189: "t_ep_ms",
      190: "t_seq_ms", 191: "b_cap", 192: "b_slo", 193: "b_star", 194: "dec_tps", 195: "ratio",
      196: "eff_pf", 197: "t_noncomp_ms", 198: "t_need_ms", 199: "dec_cap_tps", 200: "cap_ratio",
      201: "need_mult", 202: "need_eta_d"}
_L = {211: "gen_idx", 212: "isl", 213: "osl", 214: "ep_set", 215: "batch_fix", 216: "mtp", 217: "target_tps",
      219: "peak_pf", 220: "hbm_gb", 221: "hbm_bw_tbs", 222: "ep_bw_tbs", 223: "ep_width_base", 224: "exp_bpp",
      225: "nonexp_bpp", 226: "hbm_avail_gb", 227: "attn_tp", 228: "ep_width", 229: "w_per_gpu_gb",
      230: "ctx_dec", 231: "flops_dec_g", 232: "drafts", 233: "accept", 234: "batch_mult", 235: "eta_d",
      236: "tl_us", 237: "t_fixed_ms", 238: "t_comp_ms", 239: "t_kv_ms", 240: "t_ep_ms", 241: "t_seq_ms",
      242: "b_cap", 243: "b_star", 244: "dec_tps", 245: "eta_p", 246: "flops_pre_g", 247: "pre_tps",
      248: "model_out_tps", 249: "ratio", 250: "eff_pf", 251: "t_noncomp_ms", 252: "need_dec_tps",
      253: "t_need_ms", 254: "need_mult"}
_GENC = list(zip("CDEFG", GEN_KEYS))

CAL = dict(
    sheet="Calib", orient={"calpt": "col", "gen": "col", "etapc": "col", "mlpt": "col", "jpt": "col", "lpt": "col"},
    blocks=[
        ("cell", "C5", "cal_eta_p_base", None),
        ("rows", {r: f"cf_{n}" for r, n in _F.items() if n}, by("calpt", CALPT), "B"),
        ("cell", "C60", "cd_eta_d_fit", None), ("cell", "C61", "cd_t_fixed_fit_ms", None),
        ("cell", "C62", "cd_tl_fit_us", None), ("cell", "C63", "cd_fit_check", None),
        ("rows", {67: "ce_eta_d_mult", 68: "ce_tl_mult", 69: "ce_eta_p_mult", 70: "ce_eta_d", 71: "ce_tl_us",
                  72: "ce_eta_p"}, [(c, {"gen": k}) for c, k in _GENC], "B"),
        ("rows", {90: "cg_eta_p", 91: "cg_pre_tps_fit1", 92: "cg_pre_tps_fit2", 93: "cg_batch_fit1",
                  94: "cg_batch_fit2", 95: "cg_eta_d", 96: "cg_tl_us"}, by("etapc", ETAPC), "B"),
        *[("cell", f"C{r}", f"ch_r1_{n}", None) for r, n in
          [(100, "total_params"), (101, "active_params"), (102, "layers"), (103, "d_model"), (104, "routed_experts"),
           (105, "active_experts"), (106, "shared_experts"), (107, "vocab"), (108, "kv_bpt"),
           (109, "attn_flops_per_tok"), (110, "isl"), (111, "osl"), (112, "per_expert_params"),
           (113, "nonexp_params"), (114, "exp_params")]],
        ("rows", {r: f"ch_{n}" for r, n in _H.items()}, by("mlpt", MLPT), "B"),
        ("cell", "C150", "ch_vr_gb300_model", None), ("cell", "C151", "ch_vr_gb300_mlperf", None),
        ("cell", "C152", "ch_gb300_gb200_model", None), ("cell", "D152", "ch_gb300_gb200_mlperf", None),
        ("rows", {156: "ci_batch_eta_mult"}, [(c, {"gen": k}) for c, k in _GENC], "B"),
        ("rows", {r: f"cj_{n}" for r, n in _J.items()}, by("jpt", JPT), "B"),
        ("cell", "C203", "cj_ref_eff_pf", None),
        ("cell", "C207", "ck_judge_tol", None),
        ("rows", {r: f"cl_{n}" for r, n in _L.items()}, by("lpt", LPT), "B"),
        ("cell", "C257", "cm_softcap_fail", None),
    ],
    labels={**{f"{c}{r}": ("gen", k) for r in (66, 155) for c, k in _GENC},
            **{f"{c}20": ("calpt", k) for k, c in CALPT}},
    idx_labels={11: ("calpt", 10), 122: ("mlpt", 117), 168: ("jpt", 160), 218: ("lpt", 211)},
    textrows={9: "calpt", 12: "calpt", 18: "calpt", 19: "calpt", 21: "calpt", 87: "calpt", 116: "mlpt",
              121: "mlpt", 123: "mlpt", 159: "jpt", 210: "lpt"},
    meta_cells={"H156"},
    untranslated={"C204": "文字狀態列：公式用 TEXT(…,\"0.00\") 把數值格式化成文字，計算器沒有數字格式化函式",
                  "D204": "同 C204"},
    # 名稱層級循環（活頁簿靠 IF 短路才不循環）：值凍結在橋接，另以 <name>_recalc 重算比對
    cycle_cells={"D156": "ci_batch_eta_mult_gb200"},
    etap_lohi=("C90", "E90"),
    region=[(range(5, 258), cols("C", "I"))],
)
PAGES = {"tech_registry": TR, "har_in": HI, "calib_v22": CAL}

# Tech_Registry：讀文字欄（是／否、狀態、覆寫、掛鉤代碼）的四條算式，手寫（文字欄改成 0／1 輸入）
_HOOK_TERMS = " * ".join(f"where(tr_hook_is[tech=T{i:02d}] == 1, tr_eff_mult[tech=T{i:02d}], 1)" for i in range(1, 13))
TR_FORMULAS = {
    "tr_mainstream": ("tech", 'where(tr_labs >= tr_main_min, "主流", "非主流")'),
    "tr_eff_mult": ("tech", "where(tr_in_base == 1, 1, 1 + tr_switch * tr_adopt * "
                            "(where(tr_case == 1, tr_mult_lo, where(tr_case == 2, tr_mult_base, tr_mult_hi)) - 1))"),
    "tr_judged": ("tech", 'where(tr_override_main == 1, "主流", where(tr_override_nonmain == 1, "非主流", tr_mainstream))'),
    "tr_check": ("tech", 'where(and(tr_judged == "主流", tr_in_base == 0), "主流但未入基準：須 Andy 判定", '
                         'where(and(tr_judged == "非主流", tr_in_base == 1, tr_status_is[trstat=early] == 0), '
                         '"非主流卻在基準", "一致"))'),
    "tr_hook_mult": ("hook", _HOOK_TERMS),
}
TR_NOTES = {
    "tr_judged": "v22.6 Tech_Registry T 欄公式內的子式 IF(L=\"\",K,L)（L＝Andy 覆寫；空白＝用 K 欄主流判定）；活頁簿沒有獨立的格",
    "tr_hook_mult": "v22.6 Tech_Registry 第 20–30 列 E 欄：=EXP(SUMPRODUCT(($C$5:$C$16=\"<代碼>\")*LN($P$5:$P$16)))，"
                    "即掛鉤代碼相同的各條目有效倍數相乘；計算器沒有 exp／ln，改寫成 12 個條目的明列乘積"
                    "（有效倍數 > 0 時數學上相同）。新增條目時要加一項（待 Project 判斷：是否在規格新增連乘函式）",
}


# ================================================================ 抽取
class Ex:
    def __init__(self, wb_path):
        self.wbf = openpyxl.load_workbook(wb_path)
        self.wbv = openpyxl.load_workbook(wb_path, data_only=True)
        self.dn = self.wbf.defined_names
        self.cm = {}   # (sheet, cell) -> dict(module, name, coords, status)
        with open(UPSTREAM_CELLMAP, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                co = dict(p.split("=") for p in r["coords"].split(";")) if r["coords"] else {}
                self.cm[(r["sheet"], r["cell"])] = dict(module=r["module"], name=r["name"], coords=co,
                                                        status=r["status"])
        self.tr = Translator(self.r_ref, self.r_name, self.r_index)

    # ------------------------------------------------------------ 參照解析
    def r_ref(self, sheet, col, row, ac, ar, ctx):
        hit = self.cm.get((sheet, f"{col}{row}"))
        if not hit or hit["status"] != "ok" or not hit["name"]:
            raise Untranslatable(f"{sheet}!{col}{row} 沒有對應的名稱")
        same = hit["module"] == ctx["module"]
        pre = "" if same else hit["module"] + "."
        sel = []
        for d, k in hit["coords"].items():
            axis_abs = ac if ctx["orient"].get(d) == "col" else ar
            if same and ctx["coords"].get(d) == k and not axis_abs:
                continue
            sel.append(f"{d}={k}")
        return pre + hit["name"] + (f"[{', '.join(sel)}]" if sel else "")

    def defined(self, n):
        d = self.dn.get(n)
        if d is None:
            raise Untranslatable(f"找不到具名範圍 {n}")
        return split_ref(d.attr_text)

    def r_name(self, n, ctx):
        if n.startswith("SRC_"):
            return self.src_operand(n, ctx)
        sheet, parts = self.defined(n)
        if len(parts) != 1:
            raise Untranslatable(f"具名範圍 {n} 是範圍")
        ac, c, ar, r = parts[0]
        return self.r_ref(sheet, c, r, True, True, ctx)

    def r_index(self, rng, ixnode, emit, ctx):
        if rng[0] == "name":
            sheet, parts = self.defined(rng[1])
        else:
            sheet, parts = split_ref(rng[1])
            sheet = sheet or ctx["sheet"]
        (_, c1, _, r1), (_, c2, _, r2) = parts
        assert r1 == r2, rng
        cells = cols(c1, c2)
        if ixnode[0] == "num":
            i = int(ixnode[1])
            return self.r_ref(sheet, cells[i - 1], r1, True, True, ctx)
        ix = emit(ixnode)
        s = self.r_ref(sheet, cells[-1], r1, True, True, ctx)
        for i in range(len(cells) - 1, 0, -1):
            s = f"where({ix} == {i}, {self.r_ref(sheet, cells[i - 1], r1, True, True, ctx)}, {s})"
        return s

    # ------------------------------------------------------------ SRC
    def src_info(self, sid):
        sheet, parts = self.defined(sid)
        _, c, _, r = parts[0]
        ws = self.wbf[sheet]
        g = lambda col: ws[f"{col}{r}"].value  # noqa: E731
        v = num(self.wbv[sheet][f"{c}{r}"].value)
        lo = hi = ""
        if c == "C":   # 只有值欄（C）才帶 SRC 表的低／高；_MTP、_Spd 等附屬欄不帶
            lo = "" if g("D") in (None, "", "—") else repr(num(g("D")))
            hi = "" if g("E") in (None, "", "—") else repr(num(g("E")))
        return sheet, f"{c}{r}", v, g, lo, hi

    def src_operand(self, sid, ctx):
        name = f"{PREFIX[ctx['module']]}_{sid.lower()}"
        if name not in ctx["operands"]:
            sheet, addr, v, g, lo, hi = self.src_info(sid)
            tag = src_tag(g("L"), g("K"))
            note = (f"{sid}（{clean(g('B'))}）為 {ctx['sheet']} 頁算式的運算元；SRC 來源等級 {g('K')}、立場 {g('L')}、"
                    f"狀態 {g('O')}；tag 由 SRC 立場／等級機械對應（規格 8.3，待 Project 確認）")
            if not tag:
                note += "；此等級無對應，tag 留空"
            ctx["operands"][name] = dict(name=name, coords={}, value=repr(v), unit=clean(g("F")), tag=tag,
                                         low=lo, high=hi,
                                         source=f"{sid}（SRC 表 {VER} 活頁簿 {sheet}!{addr}）：{clean(g('J'))}",
                                         date=clean(g("I")), note_zh=note)
        return name

    # ------------------------------------------------------------ 常數格的標記、區間、來源
    def meta(self, mod, cell, value):
        ws, vs = self.wbf[SHEET[mod]], self.wbv[SHEET[mod]]
        col, row = re.match(r"([A-Z]+)(\d+)", cell).groups()
        row = int(row)
        notes, lo, hi = [], "", ""
        if mod == "tech_registry":
            ttext, stext = ws[f"Q{row}"].value, ws[f"R{row}"].value
            tag = tag_from_text(ttext)
            text = clean(f"證據標記 Q{row}：{clean(ttext)}｜{clean(stext)}")
            notes.append(f"tag 取自同列 Q 欄「證據標記」（整列共用）")
            if col == "F":
                a, b = vs[f"E{row}"].value, vs[f"G{row}"].value
                if a != b:
                    lo, hi = repr(float(a)), repr(float(b))
                    notes.append(f"low／high 取自同列 E、G 欄（倍數 低／高）")
        elif mod == "har_in":
            ttext, ntext = ws[f"H{row}"].value, ws[f"I{row}"].value
            tag = tag_from_text(ttext)
            text = clean(f"{clean(ttext)}｜{clean(ntext)}")
            if row == 48:
                a, b = vs[f"{col}49"].value, vs[f"{col}50"].value
                lo, hi = repr(float(a)), repr(float(b))
                notes.append(f"low／high 取自同欄第 49、50 列（50% 時間範圍 低／高）")
            elif cell == "C51":
                lo, hi = repr(float(vs["D51"].value)), repr(float(vs["E51"].value))
                notes.append("low／high 取自 D51、E51（斜率 β 低／高）")
            else:
                rg = range_from_text(ntext, value)
                if rg:
                    lo, hi = repr(rg[0]), repr(rg[1])
                    notes.append("low／high 取自活頁簿說明欄文字「區間…」")
                elif "區間" in clean(ntext):
                    notes.append("說明欄含區間文字，但數值不在區間內或無法確定對應，未帶入 low／high")
        else:
            src_col = "H" if row == 156 else "J"
            ttext = ws[f"{src_col}{row}"].value
            tag = tag_from_text(ttext)
            text = clean(ttext)
            if row == 156:
                text = clean(f"{clean(ws['H156'].value)}｜{clean(ws['J156'].value)}")
            rg = range_from_text(ttext, value)
            if rg:
                lo, hi = repr(rg[0]), repr(rg[1])
                notes.append(f"low／high 取自活頁簿說明欄 {src_col}{row} 文字「區間…」")
            elif "區間" in text:
                notes.append("說明欄含區間文字，但數值不在區間內或無法確定對應，未帶入 low／high")
            if row == 67:
                notes.append("擬合性質：η_d 世代倍數 k ≈ 峰值比 ÷ 實測比（擬合對象：MLPerf v5.1／v6.0、LMSYS、InferenceX "
                             "實測比；E67 為被沿用的基準欄，與其校準點同為擬合），活頁簿為手填值，原樣當輸入搬")
            if cell == "F156":
                notes.append("擬合性質：VR200 批次口徑倍數＝MLPerf v6.1 Offline 比值 ÷ 模型高批次比值（擬合對象："
                             "MLPerf v6.1 Offline VR200÷GB300），活頁簿為手填值，原樣當輸入搬")
        if not tag:
            notes.insert(0, f"活頁簿標記欄為「{clean(ttext)[:50]}」，無法對應到單一標記，tag 留空" if ttext
                         else "活頁簿此列沒有標記，tag 留空")
        if tag in ("Analogy", "Assumed") and not (lo and hi):
            notes.append("區間待補")
        return tag, text, lo, hi, notes

    def input_from_cell(self, mod, name, coords, cell, unit, via=""):
        sheet = SHEET[mod]
        f, v = self.wbf[sheet][cell].value, self.wbv[sheet][cell].value
        ref = f"{VER} 活頁簿 {sheet}!{cell}"
        m = re.match(r"^=(SRC_[A-Z]+_\d+(?:_[A-Za-z]+)?)$", f) if isinstance(f, str) else None
        if m:
            sid = m.group(1)
            ss, sa, sv, g, lo, hi = self.src_info(sid)
            assert sv == num(v), (cell, sv, v)
            tag = src_tag(g("L"), g("K"))
            note = (f"引用 {sid}（{clean(g('B'))}）；SRC 來源等級 {g('K')}、立場 {g('L')}、狀態 {g('O')}；"
                    f"tag 由 SRC 立場／等級機械對應（規格 8.3，待 Project 確認）")
            if not tag:
                note += "；此等級無對應，tag 留空"
            if tag in ("Analogy", "Assumed") and not (lo and hi):
                note += "；SRC 無低／高，區間待補"
            if mod == "har_in":
                note += f"；Har_In 標記欄 H：{clean(self.wbf[sheet][f'H{cell[1:]}'].value)}"
            if via:
                note += "；" + via
            return dict(name=name, coords=coords, value=repr(num(v)), unit=unit, tag=tag, low=lo, high=hi,
                        source=f"{sid}（{ref}；SRC 表 {ss}!{sa}）：{clean(g('J'))}", date=clean(g("I")),
                        note_zh=note)
        tag, text, lo, hi, notes = self.meta(mod, cell, num(v))
        if via:
            notes.append(via)
        return dict(name=name, coords=coords, value=repr(num(v)), unit=unit, tag=tag, low=lo, high=hi,
                    source=ref + (f"；來源欄：{text}" if text else ""), date="", note_zh="；".join(notes))

    def bridge_row(self, mod, name, coords, cell, unit, why):
        sheet = SHEET[mod]
        f, v = self.wbf[sheet][cell].value, self.wbv[sheet][cell].value
        return dict(name=name, coords=coords, value=repr(num(v)), unit=unit, tag="Derived", low="", high="",
                    source=f"{VER} 活頁簿 {sheet}!{cell}", date=TODAY,
                    note_zh=f"過渡期橋接（{why}）；活頁簿算式 {f}")

    # ------------------------------------------------------------ 一頁
    def assignments(self, mod):
        spec = PAGES[mod]
        sheet = spec["sheet"]
        ws = self.wbf[sheet]
        out = []   # (cell, name, coords, unit)
        for b in spec["blocks"]:
            if b[0] == "cell":
                _, cell, name, unit = b
                if unit is None:
                    unit = clean(ws[f"B{cell[1:]}"].value)
                out.append((cell, name, {}, unit))
            elif b[0] == "rows":
                _, rows, layout, usrc = b
                for r, name in rows.items():
                    unit = clean(ws[f"B{r}"].value) if usrc == "B" else usrc
                    for c, co in layout:
                        if co is None:
                            co = {"hook": ws[f"A{r}"].value}
                        if ws[f"{c}{r}"].value is not None:
                            out.append((f"{c}{r}", name, co, unit))
            else:
                _, cmap, layout = b
                for c, (name, unit) in cmap.items():
                    for r, co in layout:
                        if ws[f"{c}{r}"].value is not None:
                            out.append((f"{c}{r}", name, co, unit))
        return out

    def module(self, mod):
        spec = PAGES[mod]
        sheet = spec["sheet"]
        wsf, wsv = self.wbf[sheet], self.wbv[sheet]
        asg = self.assignments(mod)
        for cell, name, co, unit in asg:
            self.cm[(sheet, cell)] = dict(module=mod, name=name, coords=co, status="ok")
        cellmap = [(mod, sheet, cell, name, co, "ok", "") for cell, name, co, unit in asg]
        groups = {}
        for cell, name, co, unit in asg:
            groups.setdefault(name, []).append((cell, co, unit))
        inputs, formulas, bridges, operands = [], [], [], {}
        for name, cells in groups.items():
            unit = cells[0][2]
            dims = sorted({d for _, co, _ in cells for d in co})
            if mod == "tech_registry" and name in TR_FORMULAS:
                d, expr = TR_FORMULAS[name]
                f0 = wsf[cells[0][0]].value
                formulas.append(dict(name=name, dims=d, expr=expr, unit=unit,
                                     note_zh=TR_NOTES.get(name, f"v22.6 Tech_Registry {cells[0][0][0]} 欄；"
                                                          f"原算式（{cells[0][0]}）：{f0}；文字欄（是／否、狀態、覆寫）改讀 0／1 輸入")))
                continue
            kinds = []
            for cell, co, _ in cells:
                f = wsf[cell].value
                ctx = dict(module=mod, sheet=sheet, coords=co, orient=spec["orient"], operands=operands)
                if cell in spec.get("cycle_cells", {}):
                    kinds.append(("cycle", cell, co, None))
                elif not (isinstance(f, str) and f.startswith("=")):
                    kinds.append(("in", cell, co, None))
                elif re.match(r"^=SRC_[A-Z]+_\d+(?:_[A-Za-z]+)?$", f):
                    kinds.append(("in", cell, co, None))
                else:
                    try:
                        kinds.append(("fx", cell, co, self.tr.translate(f, ctx)))
                    except Untranslatable as e:
                        kinds.append(("br", cell, co, str(e)))
            ks = {k[0] for k in kinds}
            f0 = next((wsf[c].value for k, c, _, _ in kinds if k != "in"), None)
            row_label = clean(wsf[f"A{cells[0][0][1:]}"].value) if spec["sheet"] != "Tech_Registry" else ""
            base_note = f"v22.6 {sheet} {cells[0][0]}" + (f"（{row_label}）" if row_label else "")
            if ks == {"in"}:
                for _, cell, co, _ in kinds:
                    inputs.append(self.input_from_cell(mod, name, co, cell, unit))
                continue
            if "br" in ks:   # 整個名稱放橋接
                why = next(x for k, _, _, x in kinds if k == "br")
                for _, cell, co, _ in kinds:
                    bridges.append(self.bridge_row(mod, name, co, cell, unit, f"計算器表達不了：{why}"))
                for i, row in enumerate(cellmap):
                    if row[3] == name:
                        cellmap[i] = row[:5] + ("bridge", why)
                continue
            exprs = {x for k, _, _, x in kinds if k == "fx"}
            if ks == {"fx"} and len(exprs) == 1:
                formulas.append(dict(name=name, dims=",".join(dims), expr=exprs.pop(), unit=unit,
                                     note_zh=f"{base_note}；原算式：{f0}"))
                continue
            # 混合列：依鍵選擇
            assert len(dims) == 1, (name, dims)
            d = dims[0]
            parts = []
            for k, cell, co, x in kinds:
                key = co[d]
                sname = f"{name}_{key.lower()}"
                if k == "fx":
                    parts.append((key, x))
                elif k == "in":
                    inputs.append(self.input_from_cell(mod, sname, {}, cell, unit,
                                                       via=f"混合列：{name} 為算式，本格在活頁簿為常數，以純量輸入 {sname} 表示"))
                    parts.append((key, sname))
                else:  # cycle
                    bname = spec["cycle_cells"][cell]
                    bridges.append(self.bridge_row(mod, bname, {}, cell, unit,
                                                   "計算器以名稱為單位排序，本格造成名稱層級循環；活頁簿靠 IF 短路不循環；"
                                                   f"另以 {bname}_recalc 重算比對"))
                    ctx = dict(module=mod, sheet=sheet, coords=co, orient=spec["orient"], operands=operands)
                    formulas.append(dict(name=f"{bname}_recalc", dims="",
                                         expr=self.tr.translate(wsf[cell].value, ctx), unit=unit,
                                         note_zh=f"v22.6 {sheet} {cell} 的原算式重算（{wsf[cell].value}）；"
                                                 f"驗收測試檢查它等於橋接值 {bname}"))
                    parts.append((key, bname))
            # 分組：同一算式的鍵合併
            uniq = []
            for key, x in parts:
                for u in uniq:
                    if u[1] == x:
                        u[0].append(key)
                        break
                else:
                    uniq.append(([key], x))
            s = uniq[-1][1]
            for keys, x in reversed(uniq[:-1]):
                conds = [f'{d} == "{k}"' for k in keys]
                cond = conds[0] if len(conds) == 1 else "or(" + ", ".join(conds) + ")"
                s = f"where({cond}, {x}, {s})"
            formulas.append(dict(name=name, dims=d, expr=s, unit=unit,
                                 note_zh=f"{base_note}；各格算式不同或部分為常數，依 {d} 選擇；原算式（首格）：{f0}"))
        inputs += list(operands.values())
        if mod == "tech_registry":
            d, expr = TR_FORMULAS["tr_judged"]
            formulas.insert(0, dict(name="tr_judged", dims=d, expr=expr, unit="", note_zh=TR_NOTES["tr_judged"]))
            inputs += self.tr_codes(cellmap)
        # 文字格、標籤格
        cellmap += self.text_cells(mod)
        return inputs, formulas, bridges, cellmap

    def tr_codes(self, cellmap):
        ws = self.wbf["Tech_Registry"]
        rows = []
        hooks = [ws[f"A{r}"].value for r in range(20, 31)]
        stat = {"主流": "main", "早期採用": "early", "研究": "research", "追蹤中": "tracking"}
        for r in range(5, 17):
            t = f"T{r - 4:02d}"
            c, i, m, lv = ws[f"C{r}"].value, ws[f"I{r}"].value, ws[f"M{r}"].value, ws[f"L{r}"].value
            assert lv is None, f"L{r} 有值，需要更新覆寫編碼"
            base = f"{VER} 活頁簿 Tech_Registry!"
            for h in hooks:
                rows.append(dict(name="tr_hook_is", coords={"tech": t, "hook": h}, value=repr(1.0 if c == h else 0.0),
                                 unit="0／1", tag="", low="", high="", source=f"{base}C{r}；來源欄：掛鉤代碼「{c}」",
                                 date="", note_zh=f"文字欄 C（掛鉤代碼）改以 0／1 表示歸屬（規格 3.8）：1＝本條目掛在 {h}；"
                                                  f"活頁簿原文「{c}」；掛鉤歸屬是模型設計，活頁簿無標記，tag 留空"))
            for k in stat.values():
                rows.append(dict(name="tr_status_is", coords={"tech": t, "trstat": k},
                                 value=repr(1.0 if stat[i] == k else 0.0), unit="0／1", tag="", low="", high="",
                                 source=f"{base}I{r}；來源欄：狀態「{i}」", date="",
                                 note_zh=f"文字欄 I（狀態）改以 0／1 表示（規格 3.8）；活頁簿原文「{i}」；活頁簿無標記，tag 留空"))
            rows.append(dict(name="tr_in_base", coords={"tech": t}, value=repr(1.0 if m == "是" else 0.0), unit="0／1",
                             tag="", low="", high="", source=f"{base}M{r}；來源欄：已在基準「{m}」", date="",
                             note_zh=f"文字欄 M（已在基準）改以 0／1 表示（1＝是、0＝否；規格 3.8）；活頁簿原文「{m}」；"
                                     f"活頁簿無標記，tag 留空"))
            for nm, lab in [("tr_override_main", "主流"), ("tr_override_nonmain", "非主流")]:
                rows.append(dict(name=nm, coords={"tech": t}, value="0.0", unit="0／1", tag="", low="", high="",
                                 source=f"{base}L{r}；來源欄：Andy 覆寫（空白）", date="",
                                 note_zh=f"文字欄 L（Andy 覆寫）為空白；以 0／1 表示「覆寫為{lab}」，0＝未覆寫（空白）。"
                                         f"活頁簿此格無值，本列只是讓 T 欄公式的覆寫機制保留；tag 留空"))
            for col, st in [("C", f"code:hook:{c}"), ("I", f"code:trstat:{stat[i]}"), ("M", f"code:inbase:{m}")]:
                cellmap.append(("tech_registry", "Tech_Registry", f"{col}{r}", "", {"tech": t}, "code", st))
        return rows

    def text_cells(self, mod):
        spec = PAGES[mod]
        sheet = spec["sheet"]
        ws, vs = self.wbf[sheet], self.wbv[sheet]
        out = []
        if mod == "tech_registry":
            for c, d in spec["text_cols"].items():
                for r in range(5, 17):
                    if ws[f"{c}{r}"].value is not None:
                        out.append((mod, sheet, f"{c}{r}", "", {}, "text", f"dims:tech:T{r - 4:02d}"))
            return out
        for cell, (d, k) in spec.get("labels", {}).items():
            st = "text" if not str(ws[cell].value).startswith("=") else "label"
            out.append((mod, sheet, cell, "", {}, st, f"dims:{d}:{k}"))
        for cell in spec.get("headers", []):
            out.append((mod, sheet, cell, "", {}, "text", "header"))
        for row, (d, idxrow) in spec.get("idx_labels", {}).items():
            for k, c in {"calpt": CALPT, "mlpt": MLPT, "jpt": JPT, "lpt": LPT}[d]:
                if ws[f"{c}{row}"].value is not None:
                    gk = GEN_KEYS[int(vs[f"{c}{idxrow}"].value) - 1]
                    out.append((mod, sheet, f"{c}{row}", "", {}, "label", f"dims:gen:{gk}"))
        for row, d in spec.get("textrows", {}).items():
            for k, c in {"calpt": CALPT, "mlpt": MLPT, "jpt": JPT, "lpt": LPT}[d]:
                if ws[f"{c}{row}"].value is not None:
                    out.append((mod, sheet, f"{c}{row}", "", {}, "text", f"dims:{d}:{k}"))
        for cell in spec.get("meta_cells", ()):
            out.append((mod, sheet, cell, "", {}, "text", "meta"))
        for cell, why in spec.get("untranslated", {}).items():
            out.append((mod, sheet, cell, "", {}, "untranslated", why))
        if mod == "calib_v22":   # G 節 η_p 欄頭也是數值（已搬為 cg_eta_p），不另列
            pass
        return out

    def names(self, mod, cellmap):
        sheet = SHEET[mod]
        bycell = {c[2]: c for c in cellmap if c[5] in ("ok", "bridge")}
        out = []
        for dname, d in sorted(self.dn.items()):
            t = d.attr_text or ""
            m = re.match(rf"^'?{sheet}'?!\$?([A-Z]+)\$?(\d+)(?::\$?([A-Z]+)\$?(\d+))?$", t)
            if not m:
                continue
            c1, r1, c2, r2 = m.group(1), int(m.group(2)), m.group(3) or m.group(1), int(m.group(4) or m.group(2))
            addrs = [f"{c}{r}" for r in range(r1, r2 + 1) for c in cols(c1, c2)]
            out.append([dname] + self._map_cells(addrs, bycell, t))
        for ref_sheet in ("Interface", "L1"):
            seen = {}
            for row in self.wbf[ref_sheet].iter_rows():
                for c in row:
                    if isinstance(c.value, str) and f"{sheet}!" in c.value:
                        for a in re.findall(rf"{sheet}!\$?([A-Z]+)\$?(\d+)", c.value):
                            seen.setdefault(f"{a[0]}{a[1]}", []).append(c.coordinate)
            for a, users in sorted(seen.items()):
                out.append([f"{ref_sheet}!{'、'.join(users)}"] +
                           self._map_cells([a], bycell, f"{ref_sheet} 頁公式引用 {sheet}!{a}"))
        return out

    @staticmethod
    def _map_cells(addrs, bycell, t):
        hits = [bycell[a] for a in addrs if a in bycell]
        nm = sorted({h[3] for h in hits})
        if len(nm) != 1:
            return ["", "", f"{t}；未對應（範圍內對應到的名稱：{'、'.join(nm) or '無（空白、文字或編碼格）'}）"]
        common = None
        for h in hits:
            items = set(h[4].items())
            common = items if common is None else common & items
        sel = sorted(common or set())
        note = f"{t}（{len(addrs)} 格；對應到 {len(hits)} 格）"
        if len(hits) < len(addrs):
            note += "；範圍內有空白、文字或編碼格"
        return [nm[0], ",".join(f"{k}={v}" for k, v in sel), note]


# ================================================================ 寫檔
DIM_ORDER = ["chip", "tier", "gen", "tech", "hook", "trstat", "task", "metrm", "calpt", "etapc", "mlpt", "jpt", "lpt"]
FIX = ["value", "unit", "tag", "low", "high", "source", "date", "note_zh"]


def write_inputs(path, rows):
    used = set()
    for r in rows:
        used |= set(r["coords"])
    dims = [d for d in DIM_ORDER if d in used]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["name"] + dims + FIX)
        for r in rows:
            w.writerow([r["name"]] + [r["coords"].get(d, "") for d in dims] + [r[k] for k in FIX])


def write_formulas(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["name", "dims", "expr", "unit", "note_zh"])
        for r in rows:
            w.writerow([r["name"], r["dims"], r["expr"], r["unit"], r["note_zh"]])


def append_rows(path, rows, keyf):
    with open(path, encoding="utf-8") as fh:
        rd = list(csv.reader(fh))
    have = {keyf(r) for r in rd[1:] if r}
    ncol = len(rd[0])
    add = [list(x) + [""] * (ncol - len(x)) for x in rows if keyf(list(x)) not in have]
    if add:
        with open(path, "a", newline="", encoding="utf-8") as fh:
            csv.writer(fh, lineterminator="\n").writerows(add)
    return len(add)


def main(argv):
    wb = argv[0] if argv and argv[0].endswith(".xlsx") else DEFAULT_WB
    mods = [a for a in argv if not a.endswith(".xlsx")] or ORDER
    ex = Ex(wb)
    dims = {"tech_registry": tr_dims(ex.wbf["Tech_Registry"]), "har_in": hi_dims(ex.wbv),
            "calib_v22": cal_dims(ex.wbv)}
    old = []
    if os.path.exists(CELLMAP):
        with open(CELLMAP, encoding="utf-8") as fh:
            old = [r for r in csv.DictReader(fh)]
    # 依序處理（後面的頁讀前面的頁）；未要求重跑的模組也要先載入對照（供跨模組引用）
    allmap = []
    for mod in ORDER:
        if mod not in mods:
            for r in old:
                if r["module"] == mod:
                    co = dict(p.split("=") for p in r["coords"].split(";")) if r["coords"] else {}
                    ex.cm[(r["sheet"], r["cell"])] = dict(module=mod, name=r["name"], coords=co, status=r["status"])
                    allmap.append((mod, r["sheet"], r["cell"], r["name"], co, r["status"], r["note_zh"]))
            continue
        n = append_rows(os.path.join(REPO, "data", "dims.csv"), dims[mod], lambda r: (r[0], r[1]))
        inputs, formulas, bridges, cellmap = ex.module(mod)
        write_inputs(os.path.join(REPO, "data", "inputs", f"{mod}.csv"), inputs)
        write_formulas(os.path.join(REPO, "data", "formulas", f"{mod}.csv"), formulas)
        extra = ""
        if bridges:
            write_inputs(os.path.join(REPO, "data", "inputs", f"{mod}_bridge.csv"), bridges)
            extra = f"{mod}_bridge"
        os.makedirs(os.path.join(REPO, "data", "names"), exist_ok=True)
        with open(os.path.join(REPO, "data", "names", f"{mod}.csv"), "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(["ext_name", "name", "select", "note_zh"])
            w.writerows(ex.names(mod, cellmap))
        append_rows(os.path.join(REPO, "data", "modules.csv"), [(mod, "", extra, MOD_NOTE[mod])], lambda r: r[0])
        allmap += cellmap
        print(f"{mod}: 輸入 {len(inputs)} 列；算式 {len(formulas)} 個；橋接 {len(bridges)} 列；對照 {len(cellmap)} 格；"
              f"dims 追加 {n} 列")
    with open(CELLMAP, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["module", "sheet", "cell", "name", "coords", "status", "note_zh"])
        for mod, sheet, cell, name, co, status, note in allmap:
            w.writerow([mod, sheet, cell, name, ";".join(f"{k}={v}" for k, v in co.items()), status, note or ""])


if __name__ == "__main__":
    main(sys.argv[1:])
