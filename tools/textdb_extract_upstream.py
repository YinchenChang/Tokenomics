"""從 v22.6 活頁簿抽出 Spec_Rack、DC_Cost、Arch、Serving 四頁，寫成文字資料庫輸入表（段 1D，搬家用）。

用法：python3 tools/textdb_extract_upstream.py [活頁簿路徑] [模組 …]
      （模組預設為 spec_rack dc_cost arch serving 全部）

產出（每個模組）：
  data/inputs/<模組>.csv                  常數格、直接引用 SRC_ 的格、從他頁複製的常數
  data/inputs/_bridge_<頁>.csv            本模組讀取、但在尚未搬家的頁上是算式的格（目前只有 Inputs）
  data/names/<模組>.csv                   活頁簿具名範圍 → name 對照
  tests/calc/upstream_cellmap.csv         活頁簿每一格 → 模組、name、維度鍵（驗收測試用）

算式表 data/formulas/<模組>.csv 是對照活頁簿公式文字逐列手寫，不由本工具產生。

本檔只含「哪一格對應哪個名稱」的位址表與欄位配置，不含任何參數值；所有數值都從活頁簿讀出。
分類規則沿用規格 docs/plan/20261212_文字資料庫規格_v0.1.md 第 8 節，並補充兩條（報告第一節）：
  (1) 一列裡有算式格也有常數格（「混合列」）時，name 為算式，常數格各自成為純量輸入 <name>_<鍵>；
  (2) 從尚未搬家的頁（Inputs）複製一整列時，只要有一格是算式，整個名稱放橋接檔（避免同名分散在
      橋接檔與模組檔：perf 模組登記為讀取全部橋接檔，只有部分格的名稱會讓 perf 缺格）。
  四個模組之間的讀取用跨模組引用（規格 v0.2 第 7.4 節），寫在算式表，不複製。
"""
import csv
import os
import re
import sys

import openpyxl

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools"))
from textdb_extract_perf import clean, num, range_from_text, src_tag, tag_from_text  # noqa: E402

DEFAULT_WB = os.path.join(REPO, "model", "20261212_Tokenomics_v22.6.xlsx")
VER = "v22.6"
TODAY = "2026-12-12"
COLS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

# ---------------------------------------------------------------- 維度（追加到 data/dims.csv 檔尾）
GENS = [("H100", "h100", "Hopper H100"), ("GB200", "gb200", "GB200 NVL72"),
        ("GB300", "gb300", "GB300 NVL72"), ("VR200", "vr200", "VR200 NVL72"),
        ("RubinUltra", "ru", "Rubin Ultra（MGX NVL 單架，72 GPU）")]
COSTS = [("Low", "low", "低成本"), ("Base", "base", "基準"), ("High", "high", "高成本")]
NEW_DIMS = ([("gen", k, i, lab, f"v22.6 Spec_Rack／DC_Cost 世代第 {i} 欄（含 Rubin Ultra）")
             for i, (k, _, lab) in enumerate(GENS, 1)] +
            [("cost", k, i, lab, f"v22.6 DC_Cost 成本情境；Inputs 第 {c} 欄")
             for i, ((k, _, lab), c) in enumerate(zip(COSTS, "DEF"), 1)])
SUFFIX = {k: s for k, s, _ in GENS + COSTS}
SUFFIX.update({"Luna": "luna", "Sol": "sol", "Astra": "astra", "Terra": "terra"})

# ---------------------------------------------------------------- 欄位配置：[(座標, 欄)]
L_GEN = [({"gen": k}, COLS[2 + i]) for i, (k, _, _) in enumerate(GENS)]            # Spec_Rack C:G
L_TIER = [({"tier": t}, c) for t, c in [("Luna", "C"), ("Sol", "D"), ("Astra", "E"), ("Terra", "F")]]
L_COST = [({"cost": k}, c) for (k, _, _), c in zip(COSTS, "DEF")]                  # Inputs D:F
L_GENCOST = [({"gen": g, "cost": c}, COLS[2 + 3 * gi + ci])                         # DC_Cost C:Q
             for gi, (g, _, _) in enumerate(GENS) for ci, (c, _, _) in enumerate(COSTS)]


def L_ONE(col):
    return [({}, col)]


# ---------------------------------------------------------------- 各模組的列表
# 列：(列號, name, 單位, 種類, 配置)
#   in    ：全部是常數或 =SRC_ 的輸入
#   fx    ：算式（手寫在算式表）；同列的常數格成為純量輸入 <name>_<鍵>
#   cells ：只有部分欄有值的輸入列；每格一個純量輸入 <name>_<鍵>
#   ref   ：本頁格只是 =他頁!格（DC_Cost）；複製為輸入（被引用格是算式時整名放橋接檔）
#   text  ：文字列（v0.1 輸入只收數值），不搬
# 運算元：(name, 引用, 單位, 配置)；引用＝"SRC_xxx" 或 ("頁", 列號)；配置為 None 表示單格 ("頁", "格")

SPEC_RACK = dict(
    sheet="Spec_Rack", layout=L_GEN,
    rows=[
        (4, None, "", "text", "表頭（世代名稱）"),
        (5, None, "", "text", "平台／出貨說明文字"),
        (6, "sr_gpus_per_rack", "顆", "in", None),
        (7, None, "", "text", "冷卻方式文字"),
        (8, "sr_rack_kw_lo", "kW", "in", None),
        (9, "sr_rack_kw_base", "kW", "in", None),
        (10, "sr_rack_kw_hi", "kW", "in", None),
        (11, "sr_rack_price_lo", "$M", "fx", None),
        (12, "sr_rack_price_base", "$M", "fx", None),
        (13, "sr_rack_price_hi", "$M", "fx", None),
        (14, None, "", "text", "價格涵蓋範圍說明文字"),
        (15, None, "", "text", "功率來源文字（已帶入第 8–10 列輸入的 source）"),
        (16, None, "", "text", "價格來源文字（已帶入第 11–13 列輸入的 source）"),
        (17, None, "", "text", "標記文字（已帶入第 6–13 列輸入的 tag）"),
        (22, None, "", "text", "服務精度文字（FP8／NVFP4）；不進任何算式"),
        (23, "sr_peak_pf_base", "PF/GPU", "in", None),
        (24, "sr_peak_pf_hi", "PF/GPU", "fx", None),
        (25, "sr_hbm_gb", "GB/GPU", "in", None),
        (26, "sr_hbm_bw_tbs", "TB/s/GPU", "in", None),
        (27, "sr_ep_bw_tbs", "TB/s/GPU", "fx", None),
        (28, "sr_scaleup_gpus", "GPU", "in", None),
        (29, "sr_ep_width_base", "GPU", "in", None),
        (30, "sr_expert_bpp", "B", "in", None),
        (31, "sr_nonexp_bpp", "B", "in", None),
        (32, "sr_prefill_gpus", "GPU", "in", None),
        (33, "sr_gpu_power_w", "W", "fx", None),
        (34, "sr_hbm_pj_per_b", "pJ/B", "fx", None),
        (35, "sr_peak_pf", "PF/GPU", "fx", None),
        (36, "sr_ridge_flop_per_b", "FLOP/B", "fx", None),
        (39, "sr_bf16_pf", "PF/GPU", "fx", None),
        (40, "sr_fp8_pf", "PF/GPU", "fx", None),
        (41, "sr_nvfp4_train_pf", "PF/GPU", "fx", None),
        (44, "sr_scale_gen", "x", "in", None),
        (45, "sr_scale_gen_lo", "x", "in", None),
        (46, "sr_scale_gen_hi", "x", "in", None),
        (49, "sr_ru_px_mult_lo", "x", "in", L_ONE("C")),
        (50, "sr_ru_px_mult_hi", "x", "in", L_ONE("C")),
    ],
    operands=[
        ("sr_peak_case", ("Serving", "C16"), "選擇", None),
        ("sr_hopper_ib_gbps", "SRC_HW_060", None, None),
        ("sr_vr200_gpu_kw", "SRC_HW_046", None, None),
        ("sr_hbm4_pj_per_bit", "SRC_HW_034", None, None),
        ("sr_vr_rack_bf16_pf", "SRC_HW_039", None, None),
        ("sr_vr_rack_fp8_pf", "SRC_HW_038", None, None),
        ("sr_vr_rack_nvfp4_pf", "SRC_HW_037", None, None),
        ("sr_nvl72_gpus", "SRC_HW_047", None, None),
    ],
)

DC_COST = dict(
    sheet="DC_Cost", layout=L_GENCOST,
    rows=[
        (4, None, "", "text", "表頭（=Spec_Rack!C4 等世代名稱）"),
        (5, None, "", "text", "表頭（成本情境名稱）"),
        (8, "dcc_it_mw", "MW", "fx", None),
        (9, "dcc_offrack_frac", "%", "ref", ()),
        (10, "dcc_rack_avail_mw", "MW", "fx", None),
        (11, "dcc_rack_design_kw", "kW", "fx", None),
        (12, "dcc_racks", "架", "fx", None),
        (13, "dcc_gpus_per_rack", "顆", "fx", None),
        (14, "dcc_gpus", "顆", "fx", None),
        (15, "dcc_pue", "x", "ref", ("cost",)),
        (16, "dcc_facility_mw", "MW", "fx", None),
        (18, "dcc_rack_price", "$M", "fx", None),
        (19, "dcc_rack_capex_b", "$B", "fx", None),
        (20, "dcc_net_frac", "%", "ref", ("cost",)),
        (21, "dcc_net_capex_b", "$B", "fx", None),
        (22, "dcc_storage_per_gpu", "$/GPU", "ref", ("cost",)),
        (23, "dcc_storage_capex_b", "$B", "fx", None),
        (24, "dcc_it_capex_b", "$B", "fx", None),
        (25, "dcc_land_b", "$B", "fx", None),
        (26, "dcc_building_b", "$B", "fx", None),
        (27, "dcc_power_fac_b", "$B", "fx", None),
        (28, "dcc_mech_b", "$B", "fx", None),
        (29, "dcc_fiber_b", "$B", "fx", None),
        (30, "dcc_soft_rate", "%", "ref", ("cost",)),
        (31, "dcc_soft_b", "$B", "fx", None),
        (32, "dcc_facility_capex_b", "$B", "fx", None),
        (33, "dcc_capex_b", "$B", "fx", None),
        (34, "dcc_capex_per_gpu_k", "$K", "fx", None),
        (35, "dcc_capex_per_mw", "$M", "fx", None),
        (36, "dcc_facility_capex_per_mw", "$M", "fx", None),
        (38, "dcc_it_life_yr", "年", "ref", ("cost",)),
        (39, "dcc_it_depr_b", "$B", "fx", None),
        (40, "dcc_facility_depr_b", "$B", "fx", None),
        (41, "dcc_avg_draw_frac", "%", "ref", ("cost",)),
        (42, "dcc_elec_price", "$/kWh", "ref", ("cost",)),
        (43, "dcc_power_cost_b", "$B", "fx", None),
        (44, "dcc_it_maint_b", "$B", "fx", None),
        (45, "dcc_facility_maint_b", "$B", "fx", None),
        (46, "dcc_site_opex_b", "$B", "fx", None),
        (47, "dcc_tax_ins_b", "$B", "fx", None),
        (48, "dcc_opex_b", "$B", "fx", None),
        (49, "dcc_hold_acct_b", "$B", "fx", None),
        (51, "dcc_wacc", "%", "ref", ("cost",)),
        (52, "dcc_it_crf", "x", "fx", None),
        (53, "dcc_it_capital_b", "$B", "fx", None),
        (54, "dcc_facility_capital_b", "$B", "fx", None),
        (55, "dcc_hold_econ_b", "$B", "fx", None),
        (57, "dcc_gpu_hr_acct", "$/GPU-hr", "fx", None),
        (58, "dcc_gpu_hr_econ", "$/GPU-hr", "fx", None),
        (59, "dcc_rack_hr_econ", "$/rack-hr", "fx", None),
        (60, "dcc_energy_twh", "TWh", "fx", None),
        (61, "dcc_capital_share", "%", "fx", None),
        (62, "dcc_power_share", "%", "fx", None),
    ],
    operands=[
        ("dcc_ctl_gw", ("Inputs", "E5"), "GW", None),
        ("dcc_power_case", ("Inputs", "E6"), "選擇", None),
        ("dcc_land_per_mw", ("Inputs", 16), "$M/MW", L_COST),
        ("dcc_building_per_mw", ("Inputs", 17), "$M/MW", L_COST),
        ("dcc_power_fac_per_mw", ("Inputs", 18), "$M/MW", L_COST),
        ("dcc_mech_per_mw", ("Inputs", 19), "$M/MW", L_COST),
        ("dcc_fiber_per_mw", ("Inputs", 20), "$M/MW", L_COST),
        ("dcc_building_life_yr", ("Inputs", 24), "年", L_COST),
        ("dcc_power_fac_life_yr", ("Inputs", 25), "年", L_COST),
        ("dcc_mech_life_yr", ("Inputs", 26), "年", L_COST),
        ("dcc_fiber_life_yr", ("Inputs", 27), "年", L_COST),
        ("dcc_it_maint_rate", ("Inputs", 30), "% IT 資本/年", L_COST),
        ("dcc_facility_maint_rate", ("Inputs", 31), "% 廠房資本/年", L_COST),
        ("dcc_staff_per_gw", ("Inputs", 32), "$M/GW/年", L_COST),
        ("dcc_software_per_gw", ("Inputs", 33), "$M/GW/年", L_COST),
        ("dcc_water_per_mw", ("Inputs", 34), "$M/MW/年", L_COST),
        ("dcc_tax_ins_rate", ("Inputs", 35), "% 總資本/年", L_COST),
    ],
)

ARCH = dict(
    sheet="Arch", layout=L_TIER,
    rows=[
        (4, None, "", "text", "表頭（層級名稱）"),
        (5, None, "", "text", "代表架構文字"),
        (6, "ar_total_params", "B", "in", None),
        (7, "ar_active_params", "B", "in", None),
        (8, "ar_layers", "層", "in", None),
        (9, "ar_d_model", "", "in", None),
        (10, "ar_q_heads", "", "in", None),
        (11, "ar_head_dim", "", "in", None),
        (12, "ar_routed_experts", "", "in", None),
        (13, "ar_active_experts", "", "in", None),
        (14, "ar_shared_experts", "", "in", None),
        (15, "ar_vocab", "", "in", None),
        (16, "ar_full_attn_frac", "%", "in", None),
        (17, "ar_full_attn_span", "tok", "fx", None),
        (18, "ar_other_compress", "x", "in", None),
        (19, "ar_other_window", "tok", "in", None),
        (20, "ar_astra_kv_case", "選擇", "in", L_ONE("E")),
        (21, "ar_kv_bpt_s1", "B", "fx", None),
        (22, "ar_kv_bpt_s2", "B", "fx", None),
        (23, "ar_kv_bpt_s3", "B", "fx", None),
        (25, "ar_kv_bpt", "B", "fx", None),
        (27, "ar_expert_params", "B", "fx", None),
        (28, "ar_nonexp_params", "B", "fx", None),
        (29, "ar_exp_params", "B", "fx", None),
        (30, "ar_attn_flops_per_tok", "FLOP", "fx", None),
        (32, "ar_ctx_len", "tok", "in", L_ONE("C")),
        (34, "ar_kv_bpl", "B", "cells", [({"tier": "Luna"}, "C"), ({"tier": "Sol"}, "D"),
                                         ({"tier": "Terra"}, "F")]),
        (35, "ar_mla_kv_elems", "元素", "in", L_ONE("E")),
        (36, "ar_mla_layer_frac", "%", "in", L_ONE("E")),
        (37, "ar_gqa_kv_heads", "個", "in", L_ONE("E")),
        (38, "ar_kv_elem_bytes", "B", "in", L_ONE("C")),
    ],
    operands=[
        ("ar_csa_topk_flash", "SRC_MOD_106", None, None),
        ("ar_csa_topk_pro", "SRC_MOD_018", None, None),
        ("ar_csa_block_tok", "SRC_MOD_019", None, None),
        ("ar_csa_window_tok", "SRC_MOD_017", None, None),
    ],
)

SERVING = dict(
    sheet="Serving", layout=L_TIER,
    rows=[
        (4, None, "", "text", "表頭（「值」）"),
        (5, None, "", "text", "服務架構文字"),
        (6, "sv_mtp_drafts", "tok", "in", L_ONE("C")),
        (7, "sv_draft_accept", "%", "in", L_ONE("C")),
        (8, "sv_accept_per_step", "tok", "fx", L_ONE("C")),
        (9, "sv_hbm_reserve", "%", "in", L_ONE("C")),
        (10, "sv_nonexp_hbm_cap", "%", "in", L_ONE("C")),
        (11, "sv_exp_hbm_cap", "%", "in", L_ONE("C")),
        (12, "sv_ep_bytes_per_elem", "B", "in", L_ONE("C")),
        (13, "sv_kv_read_eff", "%", "in", L_ONE("C")),
        (14, "sv_ep_link_eff", "%", "in", L_ONE("C")),
        (15, "sv_cache_load_tbs", "TB/s/GPU", "in", L_ONE("C")),
        (16, "sv_peak_case", "選擇", "in", L_ONE("C")),
        (17, "sv_base_util", "%", "in", L_ONE("C")),
        (18, "sv_prod_derate", "x", "in", L_ONE("C")),
        (20, None, "", "text", "表頭（=Arch!C4 等層級名稱）"),
        (21, "sv_slo_tps", "tok/s", "fx", None),
        (22, "sv_ttft_max_s", "s", "in", None),
        (23, "sv_isl", "tok", "in", None),
        (24, "sv_osl", "tok", "in", None),
        (28, "sv_prod_derate_x1", "x", "in", L_ONE("C")),
    ],
    operands=[
        ("sv_slo_aa_luna", "SRC_PERF_066", None, None),
        ("sv_slo_or_luna", "SRC_PERF_067", None, None),
        ("sv_slo_aa_sol", "SRC_PERF_068", None, None),
        ("sv_slo_or_sol", "SRC_PERF_069", None, None),
        ("sv_slo_aa_astra", "SRC_PERF_070", None, None),
        ("sv_slo_or_astra", "SRC_PERF_071", None, None),
    ],
)

MODULES = {"spec_rack": SPEC_RACK, "dc_cost": DC_COST, "arch": ARCH, "serving": SERVING}
ORDER = ["spec_rack", "dc_cost", "arch", "serving"]
# 段 1A perf 模組的既有橋接檔（本工具不得改寫）
PERF_BRIDGE_PAGES = {"Spec_Rack", "Arch", "Serving", "DC_Cost", "Calib", "Tech_Registry"}

SRC_REF = re.compile(r"^=(SRC_[A-Z]+_\d+(?:_Lo|_Hi)?)$")
XREF = re.compile(r"^=([A-Za-z_]+)!\$?([A-Z]+)\$?(\d+)$")
DIM_ORDER = ["chip", "tier", "gen", "cost"]


# ---------------------------------------------------------------- 標記、區間、來源文字（常數格）
def meta_const(wbf, wbv, sheet, col, row, value):
    """回傳 (tag, 來源欄原文, low, high, 說明清單)。規則見檔頭與報告第一節。"""
    ws, vs = wbf[sheet], wbv[sheet]
    tag, text, lo, hi, notes = "", "", "", "", []

    def rng(r_lo, r_hi, what):
        a, b = vs[f"{col}{r_lo}"].value, vs[f"{col}{r_hi}"].value
        if isinstance(a, (int, float)) and isinstance(b, (int, float)) and a != b:
            notes.append(f"low／high 取自同欄 {sheet}!{col}{r_lo}、{col}{r_hi}（{what}）")
            return repr(float(a)), repr(float(b))
        return "", ""

    if sheet == "Spec_Rack" and 5 <= row <= 7:
        notes.append("第 4–7 列沒有逐列標記欄，tag 留空")
    elif sheet == "Spec_Rack" and 8 <= row <= 16:
        ttext = ws[f"{col}17"].value
        tag = tag_from_text(ttext)
        stext = ws[f"{col}15"].value if 8 <= row <= 10 else ws[f"{col}16"].value if 11 <= row <= 13 else None
        text = clean(f"標記列 {col}17：{clean(ttext)}" + (f"｜{clean(stext)}" if stext else ""))
        notes.append(f"tag 取自同欄第 17 列「標記」（{clean(ttext)}）" if tag else
                     f"同欄第 17 列標記為「{clean(ttext)}」，無法對應到單一標記，tag 留空")
        if 8 <= row <= 10:
            lo, hi = rng(8, 10, "配電設計功率 低／高")
        elif 11 <= row <= 13:
            lo, hi = rng(11, 13, "機架價格 低／高")
    elif sheet == "Spec_Rack":
        ttext = ws[f"H{row}"].value
        tag, text = tag_from_text(ttext), clean(ttext)
        if not tag:
            notes.append(f"活頁簿標記欄為「{clean(ttext)[:50]}」，無法對應到單一標記，tag 留空")
        if row == 44:
            lo, hi = rng(45, 46, "ARCH_ScaleGen_Lo／Hi")
        elif row in (49, 50):
            rg = range_from_text(text, value)
            if rg:
                lo, hi = repr(rg[0]), repr(rg[1])
                notes.append("low／high 取自活頁簿說明欄文字「區間…」")
        elif "區間" in text:
            notes.append("說明欄含區間文字，但無法確定對應哪一格，未帶入 low／high")
    elif sheet == "Arch":
        ttext, ntext = ws[f"G{row}"].value, ws[f"H{row}"].value
        tag = tag_from_text(ttext)
        text = clean(f"{clean(ttext)}｜{clean(ntext)}")
        if not tag:
            notes.append(f"活頁簿標記欄為「{clean(ttext)[:50]}」，無法對應到單一標記，tag 留空")
        if "區間" in text:
            notes.append("說明欄含區間文字，但無法確定對應哪一格，未帶入 low／high")
    elif sheet == "Serving":
        tcol, ncol = ("G", "H") if 21 <= row <= 24 else ("D", "F")
        ttext, ntext = ws[f"{tcol}{row}"].value, ws[f"{ncol}{row}"].value
        tag = tag_from_text(ttext)
        text = clean(f"{clean(ttext)}｜{clean(ntext)}")
        if not tag:
            notes.append(f"活頁簿標記欄為「{clean(ttext)[:50]}」，無法對應到單一標記，tag 留空")
        if tcol == "D":
            rg = range_from_text(text, value)
            if rg:
                lo, hi = repr(rg[0]), repr(rg[1])
                notes.append("low／high 取自活頁簿說明欄文字「區間…」")
    elif sheet == "Inputs":
        ttext, ntext = ws[f"G{row}"].value, ws[f"H{row}"].value
        tag = tag_from_text(ttext)
        text = clean(f"{clean(ttext)}｜{clean(ntext)}")
        if not tag:
            notes.append(f"活頁簿標記欄為「{clean(ttext)[:50]}」，無法對應到單一標記，tag 留空")
        a, b = vs[f"D{row}"].value, vs[f"F{row}"].value
        if isinstance(a, (int, float)) and isinstance(b, (int, float)) and a != b:
            lo, hi = repr(float(a)), repr(float(b))
            notes.append(f"low／high 取自 Inputs!D{row}、F{row}（低成本／高成本欄）")
    else:
        notes.append("來源頁沒有標記欄，tag 留空")
    if tag in ("Analogy", "Assumed") and not (lo and hi):
        notes.append("區間待補")
    return tag, text, lo, hi, notes


class Extractor:
    def __init__(self, wb_path):
        self.wbf = openpyxl.load_workbook(wb_path)
        self.wbv = openpyxl.load_workbook(wb_path, data_only=True)
        self.dn = self.wbf.defined_names

    def src_meta(self, sid):
        sheet, addr = self.dn[sid].attr_text.split("!")
        addr = addr.replace("$", "")
        ws = self.wbf[sheet]
        r = int(re.sub(r"[A-Z]", "", addr))
        g = lambda c: ws[f"{c}{r}"].value  # noqa: E731
        return sheet, addr, g

    def cell(self, sheet, addr):
        return self.wbf[sheet][addr].value, self.wbv[sheet][addr].value

    def input_row(self, name, coords, sheet, addr, unit, via=""):
        """常數格或 =SRC_ 格 → 輸入列；是其他算式時回傳 None。"""
        f, v = self.cell(sheet, addr)
        m = SRC_REF.match(f) if isinstance(f, str) else None
        if isinstance(f, str) and f.startswith("=") and not m:
            return None
        v = num(v)
        ref = f"{VER} 活頁簿 {sheet}!{addr}"
        if m:
            sid = m.group(1)
            ss, sa, g = self.src_meta(sid)
            sv = num(self.wbv[ss][sa].value)
            assert sv == v, (name, addr, sv, v)
            tag = src_tag(g("L"), g("K"))
            lo = "" if g("D") in (None, "", "—") else repr(num(g("D")))
            hi = "" if g("E") in (None, "", "—") else repr(num(g("E")))
            note = (f"引用 {sid}（{clean(g('B'))}）；SRC 來源等級 {g('K')}、立場 {g('L')}、狀態 {g('O')}；"
                    f"tag 由 SRC 立場／等級機械對應（規格 8.3，待 Project 確認）")
            if not tag:
                note += "；此等級無對應，tag 留空"
            if tag in ("Analogy", "Assumed") and not (lo and hi):
                note += "；SRC 無低／高，區間待補"
            if via:
                note += f"；{via}"
            return dict(name=name, coords=coords, value=repr(v), unit=unit, tag=tag, low=lo, high=hi,
                        source=f"{sid}（{ref}；SRC 表 {ss}!{sa}）：{clean(g('J'))}",
                        date=clean(g("I")), note_zh=note)
        col, row = re.match(r"([A-Z]+)(\d+)", addr).groups()
        tag, text, lo, hi, notes = meta_const(self.wbf, self.wbv, sheet, col, int(row), v)
        if via:
            notes.append(via)
        return dict(name=name, coords=coords, value=repr(v), unit=unit, tag=tag, low=lo, high=hi,
                    source=ref + (f"；來源欄：{text}" if text else ""), date="", note_zh="；".join(notes))

    def src_operand(self, name, sid, unit, used_at):
        ss, sa, g = self.src_meta(sid)
        v = num(self.wbv[ss][sa].value)
        tag = src_tag(g("L"), g("K"))
        lo = "" if g("D") in (None, "", "—") else repr(num(g("D")))
        hi = "" if g("E") in (None, "", "—") else repr(num(g("E")))
        note = (f"{sid}（{clean(g('B'))}）為活頁簿算式 {used_at} 的運算元；SRC 來源等級 {g('K')}、立場 {g('L')}、"
                f"狀態 {g('O')}；tag 由 SRC 立場／等級機械對應（規格 8.3，待 Project 確認）")
        if not tag:
            note += "；此等級無對應，tag 留空"
        return dict(name=name, coords={}, value=repr(v), unit=unit or clean(g("F")), tag=tag, low=lo, high=hi,
                    source=f"{sid}（SRC 表 {VER} 活頁簿 {ss}!{sa}）：{clean(g('J'))}",
                    date=clean(g("I")), note_zh=note)

    def bridge_row(self, name, coords, sheet, addr, unit, why):
        f, v = self.cell(sheet, addr)
        return dict(name=name, coords=coords, value=repr(num(v)), unit=unit, tag="Derived", low="", high="",
                    source=f"{VER} 活頁簿 {sheet}!{addr}", date=TODAY,
                    note_zh=f"過渡期橋接：{why}；活頁簿格 {sheet}!{addr} " +
                            (f"為算式 {f}" if isinstance(f, str) and f.startswith("=") else f"為常數（原標記見來源頁）"))

    def copy_cells(self, name, cells, unit, via, bridge_why):
        """cells：[(座標, 頁, 格)]。全部是常數或 SRC → 輸入；有任何算式 → 整名進橋接。"""
        rows = [self.input_row(name, c, s, a, unit, via=via) for c, s, a in cells]
        if all(r is not None for r in rows):
            return rows, []
        return [], [self.bridge_row(name, c, s, a, unit, bridge_why) for c, s, a in cells]

    # ------------------------------------------------------------ 一個模組
    def module(self, mod):
        spec = MODULES[mod]
        sheet = spec["sheet"]
        inputs, bridges, cellmap = [], {}, []
        for row, name, unit, kind, extra in spec["rows"]:
            layout = spec["layout"] if extra is None or kind == "ref" else extra
            if kind == "text":
                for coords, col in spec["layout"] if sheet != "Serving" or row != 4 and row != 5 else L_ONE("C"):
                    if self.cell(sheet, f"{col}{row}")[0] is not None:
                        cellmap.append((mod, sheet, f"{col}{row}", "", "", "text", extra))
                continue
            if kind == "in":
                for coords, col in layout:
                    r = self.input_row(name, coords, sheet, f"{col}{row}", unit)
                    assert r is not None, f"{sheet}!{col}{row} 是算式，列 {row} 應標 fx"
                    inputs.append(r)
                    cellmap.append((mod, sheet, f"{col}{row}", name, coords, "ok", ""))
            elif kind == "cells":
                for coords, col in layout:
                    sname = f"{name}_{SUFFIX[list(coords.values())[0]]}"
                    r = self.input_row(sname, {}, sheet, f"{col}{row}", unit)
                    assert r is not None
                    inputs.append(r)
                    cellmap.append((mod, sheet, f"{col}{row}", sname, {}, "ok", ""))
            elif kind == "fx":
                for coords, col in layout:
                    addr = f"{col}{row}"
                    f, _ = self.cell(sheet, addr)
                    if not (isinstance(f, str) and f.startswith("=") and not SRC_REF.match(f)):
                        sname = name + "".join(f"_{SUFFIX[k]}" for k in coords.values())
                        r = self.input_row(sname, {}, sheet, addr, unit,
                                           via=f"混合列：{name} 為算式，本格在活頁簿為常數，以純量輸入 {sname} 表示")
                        inputs.append(r)
                    cellmap.append((mod, sheet, addr, name, coords, "ok", ""))
            elif kind == "ref":
                dims = extra
                cells, seen = [], {}
                for coords, col in layout:
                    addr = f"{col}{row}"
                    f, _ = self.cell(sheet, addr)
                    m = XREF.match(f) if isinstance(f, str) else None
                    assert m, f"{sheet}!{addr} 不是單純引用：{f}"
                    target = (m.group(1), f"{m.group(2)}{m.group(3)}")
                    proj = tuple((d, coords[d]) for d in dims)
                    if proj in seen:
                        assert seen[proj] == target, (addr, seen[proj], target)
                    else:
                        seen[proj] = target
                        cells.append((dict(proj), target[0], target[1]))
                    cellmap.append((mod, sheet, addr, name, coords, "ok", ""))
                via = f"{sheet} 第 {row} 列以 ={cells[0][1]}!… 引用本格"
                ins, brs = self.copy_cells(name, cells, unit, via,
                                           f"{sheet} 第 {row} 列引用 {cells[0][1]} 的值；被引用格含算式，整名放橋接")
                inputs += ins
                for b in brs:
                    bridges.setdefault(cells[0][1], []).append(b)
        for name, ref, unit, layout in spec["operands"]:
            if isinstance(ref, str):
                inputs.append(self.src_operand(name, ref, unit, f"（{sheet} 頁）"))
                continue
            osheet, where = ref
            if layout is None:
                cells = [({}, osheet, where)]
            else:
                cells = [(c, osheet, f"{col}{where}") for c, col in layout]
            via = f"{sheet} 頁的算式讀取 {osheet}!{cells[0][2]}" + ("…" if len(cells) > 1 else "")
            ins, brs = self.copy_cells(name, cells, unit, via,
                                       f"{sheet} 頁的算式讀取 {osheet} 的值；被引用格含算式，整名放橋接")
            inputs += ins
            for b in brs:
                bridges.setdefault(osheet, []).append(b)
        return inputs, bridges, cellmap

    def names(self, mod, cellmap):
        """活頁簿具名範圍中指向本頁的 → name 與固定維度。"""
        sheet = MODULES[mod]["sheet"]
        bycell = {c[2]: c for c in cellmap if c[1] == sheet and c[5] == "ok"}
        out = []
        for dname, d in sorted(self.dn.items()):
            t = d.attr_text or ""
            m = re.match(rf"^'?{sheet}'?!\$?([A-Z]+)\$?(\d+)(?::\$?([A-Z]+)\$?(\d+))?$", t)
            if not m:
                continue
            c1, r1, c2, r2 = m.group(1), int(m.group(2)), m.group(3) or m.group(1), int(m.group(4) or m.group(2))
            addrs = [f"{COLS[ci]}{r}" for r in range(r1, r2 + 1)
                     for ci in range(COLS.index(c1), COLS.index(c2) + 1)]
            hits = [bycell[a] for a in addrs if a in bycell]
            nm = sorted({h[3] for h in hits})
            if len(nm) != 1:
                out.append([dname, "", "", f"{t}；未對應（範圍內對應到的名稱：{'、'.join(nm) or '無'}）"])
                continue
            # 範圍內各格共同固定的維度
            common = None
            for h in hits:
                items = set(h[4].items()) if h[4] else set()
                common = items if common is None else common & items
            all_keys = set()
            for h in hits:
                all_keys |= set(h[4].items()) if h[4] else set()
            sel = sorted((k, v) for k, v in (common or set()))
            note = f"{t}（{len(addrs)} 格；對應到 {len(hits)} 格）"
            if len(hits) < len(addrs):
                note += "；範圍內有空白或文字格"
            out.append([dname, nm[0], ",".join(f"{k}={v}" for k, v in sel), note])
        return out


def dims_of_rows(rows):
    used = set()
    for r in rows:
        used |= set(r["coords"])
    return [d for d in DIM_ORDER if d in used]


def write_inputs(path, rows):
    dims = dims_of_rows(rows)
    hdr = ["name"] + dims + ["value", "unit", "tag", "low", "high", "source", "date", "note_zh"]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(hdr)
        for r in rows:
            w.writerow([r["name"]] + [r["coords"].get(d, "") for d in dims] +
                       [r[k] for k in ["value", "unit", "tag", "low", "high", "source", "date", "note_zh"]])


def append_dims():
    path = os.path.join(REPO, "data", "dims.csv")
    with open(path, encoding="utf-8") as fh:
        rd = list(csv.reader(fh))
    have = {(r[0], r[1]) for r in rd[1:] if r}
    ncol = len(rd[0])
    add = [list(x) + [""] * (ncol - 5) for x in NEW_DIMS if (x[0], x[1]) not in have]
    if add:
        with open(path, "a", newline="", encoding="utf-8") as fh:
            csv.writer(fh, lineterminator="\n").writerows(add)
    return len(add)


def main(argv):
    wb = argv[0] if argv and argv[0].endswith(".xlsx") else DEFAULT_WB
    mods = [a for a in argv if not a.endswith(".xlsx")] or ORDER
    ex = Extractor(wb)
    n_dims = append_dims()
    cm_path = os.path.join(REPO, "tests", "calc", "upstream_cellmap.csv")
    old = []
    if os.path.exists(cm_path):
        with open(cm_path, encoding="utf-8") as fh:
            old = [r for r in csv.DictReader(fh) if r["module"] not in mods]
    allmap = []
    for mod in mods:
        inputs, bridges, cellmap = ex.module(mod)
        write_inputs(os.path.join(REPO, "data", "inputs", f"{mod}.csv"), inputs)
        for osheet, rows in bridges.items():
            assert osheet not in PERF_BRIDGE_PAGES, f"{osheet} 的橋接檔屬 perf 模組，不得改寫"
            write_inputs(os.path.join(REPO, "data", "inputs", f"_bridge_{osheet}.csv"), rows)
        os.makedirs(os.path.join(REPO, "data", "names"), exist_ok=True)
        with open(os.path.join(REPO, "data", "names", f"{mod}.csv"), "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(["ext_name", "name", "select", "note_zh"])
            w.writerows(ex.names(mod, cellmap))
        allmap += cellmap
        print(f"{mod}: 輸入 {len(inputs)} 列；橋接 " +
              ("、".join(f"{s} {len(r)} 列" for s, r in bridges.items()) or "無") +
              f"；對照 {len(cellmap)} 格")
    with open(cm_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["module", "sheet", "cell", "name", "coords", "status", "note_zh"])
        for r in old:
            w.writerow([r[k] for k in ["module", "sheet", "cell", "name", "coords", "status", "note_zh"]])
        for mod, sheet, cell, name, coords, status, note in allmap:
            cs = ";".join(f"{k}={v}" for k, v in coords.items()) if coords else ""
            w.writerow([mod, sheet, cell, name, cs, status, note or ""])
    print(f"dims.csv 追加 {n_dims} 列；對照表 {cm_path}")


if __name__ == "__main__":
    main(sys.argv[1:])
