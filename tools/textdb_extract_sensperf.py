"""從 v22.6 活頁簿抽出 Sens_Perf 頁（效能敏感度），寫成文字資料庫模組 sens_perf（段 E，搬家用；不改任何數值）。

用法：python3 tools/textdb_extract_sensperf.py [活頁簿路徑]

Sens_Perf 的版面：C:AH 共 32 欄＝16 個情境 × 2 個世代（左 VR200、右 GB300）；每欄第 10–118 列與 Perf 頁同列、
同一條公式，只有「該情境改動的輸入」那一格改成常數（黃底藍字，共 19 格）或改讀 Arch 的另一格（第 34 列的 6 格）。
折法：兩個維度 spscn（情境，16 鍵；對應到層級 tier）× hgen（VR200、GB300；對應到 gen 與 chip，段 2E 已定義），
每一列折成一條算式：
  - 與 Perf 同一條公式的計算列 → `@perf.名稱`（沿用 perf 的算式文字，名稱在本模組解析）；
  - 連結上游頁的列 → 跨模組引用（spec_rack、dc_cost、arch、serving、calib_v22、tech_registry、inputs_global、perf）；
    該列有情境常數時，包一層 where(情境, 情境常數, 上游值)，情境常數放 data/inputs/sens_perf.csv；
  - 第 104、105 列（速覽 $/M；Perf 頁已刪）與第 120、121 列（VR200 ÷ GB300）另寫。

產出：
  data/inputs/sens_perf.csv        情境改動的常數（19 格；Sens_Perf 沒有標記欄，tag 留空）
  data/formulas/sens_perf.csv      算式表（由本檔的列表產生；寫檔前逐欄核對活頁簿公式）
  data/names/sens_perf.csv         下游名稱（沒有具名範圍指向 Sens_Perf；只有欄名列）
  data/dims.csv、data/modules.csv、data/names/_sheet_owner.csv   只在檔尾追加缺少的列
  tests/calc/textdb_e_cellmap.csv  Sens_Perf 每一格 → name、維度鍵、狀態（驗收測試用）

寫檔前的核對（任何一項不成立就停，不寫檔）：
  1. 每一列每一欄的公式，把自己的欄名換掉之後，與同列 C 欄逐字相同（常數格與第 34 列的情境格除外）；
  2. 標為沿用 perf 的列與連結列，公式與 Perf 頁同列 C 欄逐字相同（僅欄名不同）；
  3. 世代索引（第 6 列）＝ hgen 對應世代的順序；同一情境兩欄的層級索引（第 7 列）相同。
本檔只含位址表（列號、名稱、情境鍵）與上游名稱，不含任何參數值；所有數值都從活頁簿讀出。
"""
import csv
import os
import re
import sys

import openpyxl
from openpyxl.utils import get_column_letter

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools"))
from textdb_extract_perf import append_dims, clean  # noqa: E402
from textdb_extract_2d2 import set_rows  # noqa: E402

DEFAULT_WB = os.path.join(REPO, "model", "20261212_Tokenomics_v22.6.xlsx")
VER, TODAY = "v22.6", "2026-12-12"
PAGE, MOD = "Sens_Perf", "sens_perf"
DIMS = "spscn,hgen"
FIRST_COL, LAST_COL = 3, 34            # C:AH
TIERS = ["Luna", "Sol", "Astra", "Terra"]   # v22.6 Arch 的層級索引 1–4
HGEN = ["VR200", "GB300"]              # 每組左、右欄（dims.csv 的 hgen；對應 gen、chip）

# 情境鍵（依第 3 列由左到右；標籤從活頁簿讀）
SCN_KEYS = ["base", "vr_etad_x05", "vr_etad_x15", "vr_tl_x07", "vr_tl_x15", "vr_peak50", "slo40", "slo100",
            "mtp060", "mtp080", "isl4k", "isl64k", "derate07", "astra_kv1", "astra_kv2", "astra_kv3"]

# 連結上游頁的列：列號 → 上游值的算式（跨模組引用）。名稱取 tests/calc/perf_rowmap.csv（與 perf 同名）。
LINK = {
    10: "tech_registry.tr_hook_mult[hook=H_FLOP]", 11: "tech_registry.tr_hook_mult[hook=H_KV]",
    12: "tech_registry.tr_hook_mult[hook=H_WB]",
    14: "spec_rack.sr_peak_pf", 15: "spec_rack.sr_hbm_gb", 16: "spec_rack.sr_hbm_bw_tbs",
    17: "spec_rack.sr_ep_bw_tbs", 18: "spec_rack.sr_ep_width_base", 21: "spec_rack.sr_prefill_gpus",
    22: "spec_rack.sr_gpus_per_rack", 23: "spec_rack.sr_gpu_power_w", 24: "spec_rack.sr_hbm_pj_per_b",
    26: "dc_cost.dcc_rack_design_kw",
    29: "arch.ar_layers", 30: "arch.ar_d_model", 31: "arch.ar_active_experts", 35: "arch.ar_attn_flops_per_tok",
    36: "arch.ar_full_attn_frac", 37: "arch.ar_full_attn_span", 38: "arch.ar_other_compress",
    39: "arch.ar_other_window",
    41: "serving.sv_slo_tps", 42: "serving.sv_ttft_max_s", 43: "serving.sv_isl", 44: "serving.sv_osl",
    47: "serving.sv_mtp_drafts", 48: "serving.sv_draft_accept", 50: "serving.sv_prod_derate",
    52: "tech_registry.tr_hook_mult[hook=H_ETAD]", 54: "tech_registry.tr_hook_mult[hook=H_TL]",
    56: "serving.sv_hbm_reserve", 57: "serving.sv_nonexp_hbm_cap", 58: "serving.sv_exp_hbm_cap",
    59: "serving.sv_ep_bytes_per_elem", 60: "serving.sv_kv_read_eff", 61: "serving.sv_ep_link_eff",
    62: "serving.sv_cache_load_tbs",
}
# 上游值（不是 Sens_Perf 的一列）：沿用的 perf 算式用這些名稱讀上游。(名稱, 維度, 算式, 單位, 說明)
HELPERS = [
    ("spec_expert_bpp", "gen", "spec_rack.sr_expert_bpp", "B", "Spec_Rack 第 30 列（供第 19 列）"),
    ("spec_nonexp_bpp", "gen", "spec_rack.sr_nonexp_bpp", "B", "Spec_Rack 第 31 列（供第 20 列）"),
    ("dc_racks", "gen", "dc_cost.dcc_racks", "架", "DC_Cost 第 12 列（活頁簿讀基準成本情境欄；本名稱只隨世代變；供第 25 列）"),
    ("ctl_gw", "", "inputs_global.ig_ctl_gw", "GW", "Inputs!E5（CTL_GW；供第 25 列）"),
    ("arch_active_params", "tier", "arch.ar_active_params", "B", "Arch 第 7 列（供第 28 列）"),
    ("arch_nonexp_params", "tier", "arch.ar_nonexp_params", "B", "Arch 第 28 列（供第 32 列）"),
    ("arch_exp_params", "tier", "arch.ar_exp_params", "B", "Arch 第 29 列（供第 33 列）"),
    ("arch_scale_gen", "gen", "spec_rack.sr_scale_gen", "x", "Spec_Rack 第 44 列（ARCH_ScaleGen；供第 28、32、33 列）"),
    ("arch_kv_bpt", "tier", "arch.ar_kv_bpt", "B", "Arch 第 25 列（供第 34 列）"),
    ("calib_eta_p", "gen", "calib_v22.ce_eta_p", "%", "Calib 第 72 列（v22.6 舊校準；供第 51 列）"),
    ("calib_eta_d", "gen", "calib_v22.ce_eta_d", "%", "Calib 第 70 列（v22.6 舊校準；供第 53 列）"),
    ("calib_layer_lat_us", "gen", "calib_v22.ce_tl_us", "µs", "Calib 第 71 列（v22.6 舊校準；供第 55 列）"),
    # 快取命中率讀 perf 的那一份（來源同為 Cap_In!C13），不直接讀 cap_in：cap_in 第 246 列與 alloc_in 的 κ 推導表
    # 之後要回頭讀 sens_perf，sens_perf 若讀 cap_in 會形成模組循環（cap_in → sens_perf → cap_in）。
    ("cache_hit", "", "perf.cache_hit", "%", "Cap_In!C13（B4_CacheHit；值取 perf 輸入表的同一格，避免與 cap_in 互相引用；供第 76、93、94 列）"),
    ("energy_compute_frac", "", "perf.energy_compute_frac", "%", "Energy!C5（Energy 頁未另成模組，值在 perf 的輸入表；供第 107 列）"),
    ("ep_pj_nvlink", "", "perf.ep_pj_nvlink", "pJ/B", "Energy!C6（同上；供第 108 列）"),
    ("ep_pj_ib", "", "perf.ep_pj_ib", "pJ/B", "Energy!C7（同上；供第 108 列）"),
    ("power_util", "", "inputs_global.ig_avg_draw_frac[cost=Base]", "%", "Inputs!E10（供第 115 列）"),
]
# 另寫的列：列號 → (名稱, 算式, 說明)
KV_ALT = {"astra_kv1": "arch.ar_kv_bpt_s1", "astra_kv2": "arch.ar_kv_bpt_s2", "astra_kv3": "arch.ar_kv_bpt_s3"}
KV_ALT_CELL = {"astra_kv1": "Arch!$E$21", "astra_kv2": "Arch!$E$22", "astra_kv3": "Arch!$E$23"}
OWN = {
    104: ("quick_prefill_usd_m", "dc_cost.dcc_gpu_hr_econ[cost=Base] / 3600 * gpu_s_per_m_prefill",
          "Perf 頁 v10.1 已刪此列，只留在 Sens_Perf；每 GPU 小時持有成本讀 DC_Cost 第 58 列基準成本情境欄"),
    105: ("quick_decode_usd_m",
          "where(isnum(gpu_s_per_m_decode), dc_cost.dcc_gpu_hr_econ[cost=Base] / 3600 * gpu_s_per_m_decode, gpu_s_per_m_decode)",
          "Perf 頁 v10.1 已刪此列，只留在 Sens_Perf；每 GPU 小時持有成本讀 DC_Cost 第 58 列基準成本情境欄"),
}
OWN_XL = {  # 另寫的列在活頁簿的公式樣式（{c}＝自己的欄）；核對用
    104: "=INDEX(DC_Cost!$C$58:$Q$58,3*({c}$6-1)+2)/3600*{c}101",
    105: "=IF(ISNUMBER({c}103),INDEX(DC_Cost!$C$58:$Q$58,3*({c}$6-1)+2)/3600*{c}103,{c}103)",
}
RATIO = {  # 每個情境一格（左欄）：VR200 ÷ GB300
    120: ("vr_gb_tok_ratio",
          "where(and(isnum(tok_gw_year[hgen=GB300]), isnum(tok_gw_year[hgen=VR200])), "
          "where(tok_gw_year[hgen=GB300] > 0, tok_gw_year[hgen=VR200] / tok_gw_year[hgen=GB300], 0), \"SLO 不可達\")",
          "=IF(AND(ISNUMBER({r}98),ISNUMBER({c}98)),IF({r}98>0,{c}98/{r}98,0),\"SLO 不可達\")"),
    121: ("vr_gb_decode_cost_ratio",
          "where(and(isnum(quick_decode_usd_m[hgen=GB300]), isnum(quick_decode_usd_m[hgen=VR200])), "
          "where(and(quick_decode_usd_m[hgen=GB300] > 0, quick_decode_usd_m[hgen=VR200] > 0), "
          "quick_decode_usd_m[hgen=VR200] / quick_decode_usd_m[hgen=GB300], 0), \"SLO 不可達\")",
          "=IF(AND(ISNUMBER({r}105),ISNUMBER({c}105)),IF(AND({r}105>0,{c}105>0),{c}105/{r}105,0),\"SLO 不可達\")"),
}
MOD_NOTE = ("v22.6 Sens_Perf 頁搬家（段 E）：效能敏感度，16 個情境 × VR200、GB300（維度 spscn × hgen）；"
            "與 Perf 同一條公式的列以 @perf.名稱 沿用算式，上游以跨模組引用讀取 spec_rack、dc_cost、arch、serving、"
            "calib_v22、tech_registry、inputs_global、perf（Energy 與快取命中率）；情境改動的常數在 sens_perf.csv；不讀橋接檔")
OWNER_NOTE = "段 E（C:AH 共 32 欄＝16 情境 × VR200、GB300；沒有凍結格）"
INPUT_HDR = ["name", "hgen", "value", "unit", "tag", "low", "high", "source", "date", "note_zh"]
FORMULA_HDR = ["name", "dims", "expr", "unit", "note_zh"]
CELLMAP_HDR = ["module", "sheet", "cell", "name", "coords", "status", "note_zh"]


def is_formula(v):
    return isinstance(v, str) and v.startswith("=")


def norm(f, col, tag="{c}"):
    """把公式裡「自己的欄」的相對引用換成 {c}（絕對欄 $X 與其他頁的欄不動）。"""
    return re.sub(r"(?<![A-Za-z$!_])" + col + r"(?=\$?\d)", tag, f)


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
    wbv = openpyxl.load_workbook(wb_path, data_only=True)
    ws, wv, pf = wbf[PAGE], wbv[PAGE], wbf["Perf"]
    rowmap = {int(r["perf_row"]): r["name"] for r in read_rows(os.path.join(REPO, "tests", "calc", "perf_rowmap.csv"))}
    perf_formulas = {r["name"]: r for r in read_rows(os.path.join(REPO, "data", "formulas", "perf.csv"))}
    dims = read_rows(os.path.join(REPO, "data", "dims.csv"))
    gen_order = {r["key"]: int(float(r["order"])) for r in dims if r["dim"] == "gen"}
    errs = []

    # ---------------- 欄 → (情境, 世代)
    cols = {}
    scn_tier, scn_label = {}, {}
    assert (LAST_COL - FIRST_COL + 1) == 2 * len(SCN_KEYS)
    for i, key in enumerate(SCN_KEYS):
        left = FIRST_COL + 2 * i
        scn_label[key] = clean(ws.cell(3, left).value)
        if not scn_label[key]:
            errs.append(f"第 3 列 {get_column_letter(left)} 欄沒有情境標籤")
        tiers = set()
        for j, g in enumerate(HGEN):
            c = left + j
            cols[c] = (key, g)
            if ws.cell(6, c).value != gen_order[g]:
                errs.append(f"{get_column_letter(c)}6 世代索引 {ws.cell(6, c).value} ≠ {g} 的順序 {gen_order[g]}")
            tiers.add(ws.cell(7, c).value)
        if len(tiers) != 1:
            errs.append(f"情境 {key} 兩欄的層級索引不同：{tiers}")
        scn_tier[key] = TIERS[tiers.pop() - 1]

    def coords(c):
        k, g = cols[c]
        return f"spscn={k};hgen={g}"

    inputs, formulas, cellmap = [], [], []

    # ---------------- 表頭與索引列
    for c in cols:
        L = get_column_letter(c)
        k, g = cols[c]
        cellmap.append([MOD, PAGE, f"{L}4", "", coords(c), "label", f"dims:gen:{g}"])
        cellmap.append([MOD, PAGE, f"{L}5", "", coords(c), "label", f"dims:tier:{scn_tier[k]}"])
        cellmap.append([MOD, PAGE, f"{L}6", "", coords(c), "index", "gen_order"])
        cellmap.append([MOD, PAGE, f"{L}7", "", coords(c), "index", "tier_index"])
        if g == HGEN[0]:
            cellmap.append([MOD, PAGE, f"{L}3", "", f"spscn={k}", "label", f"dims:spscn:{k}"])

    for name, hd, expr, unit, note in HELPERS:
        formulas.append([name, hd, expr, unit, f"上游值（{note}），供沿用的 perf 算式以同名讀取；不是 Sens_Perf 的一列"])

    # ---------------- 第 10–118 列
    n_reuse = 0
    for row in range(10, 119):
        present = [c for c in cols if ws.cell(row, c).value is not None]
        if not present:
            continue
        if len(present) != len(cols):
            errs.append(f"第 {row} 列只有部分欄有值")
            continue
        label = clean(ws.cell(row, 1).value)
        unit = clean(ws.cell(row, 2).value)
        short = re.split(r"[（(]", label)[0].strip() or label
        const = {c: ws.cell(row, c).value for c in cols if not is_formula(ws.cell(row, c).value)}
        fcols = [c for c in cols if c not in const]
        base_f = norm(ws.cell(row, FIRST_COL).value, "C")
        alt = {}
        for c in fcols:
            f = norm(ws.cell(row, c).value, get_column_letter(c))
            if f != base_f:
                alt[c] = ws.cell(row, c).value
        perf_c = pf.cell(row, 3).value
        same_as_perf = is_formula(perf_c) and norm(perf_c, "C") == base_f

        if row in OWN:
            name, expr, note = OWN[row]
            if const or alt or base_f != OWN_XL[row]:
                errs.append(f"第 {row} 列（另寫）公式與預期樣式不符：{base_f}")
            formulas.append([name, DIMS, expr, unit, f"{short}。{VER} Sens_Perf 第 {row} 列；{note}"])
        else:
            name = rowmap.get(row)
            if name is None:
                errs.append(f"第 {row} 列在 perf_rowmap.csv 找不到名稱")
                continue
            if not same_as_perf:
                errs.append(f"第 {row} 列 C 欄公式與 Perf 同列不同：{base_f} vs {perf_c}")
            if row == 34:
                # 第 34 列：Astra KV 三個情境改讀 Arch 第 21–23 列（不乘 H_KV）；其餘欄與 Perf 相同
                want_alt = {c: "=" + KV_ALT_CELL[cols[c][0]] for c in cols if cols[c][0] in KV_ALT}
                if alt != want_alt or const:
                    errs.append(f"第 34 列的情境格與預期不符：{alt}")
                expr = perf_formulas[name]["expr"]
                for k in reversed(list(KV_ALT)):
                    expr = f'where(spscn == "{k}", {KV_ALT[k]}, {expr})'
                formulas.append([name, DIMS, expr, unit,
                                 f"{short}。{VER} Sens_Perf 第 {row} 列；Astra KV 情境 1–3 改讀 Arch!E21、E22、E23"
                                 f"（該 KV 方案的 bytes/token，不乘 H_KV），其餘情境同 perf.{name}（{perf_formulas[name]['expr']}）"])
            elif row in LINK:
                if alt:
                    errs.append(f"第 {row} 列有非常數的情境格：{alt}")
                if name in perf_formulas:
                    errs.append(f"第 {row} 列 {name} 在 perf 是算式，不該列為連結列")
                expr = LINK[row]
                # 情境常數：同一情境兩欄都改 → 一個帶 hgen 的輸入；只改一欄 → 純量輸入
                by_scn = {}
                for c, v in const.items():
                    by_scn.setdefault(cols[c][0], {})[cols[c][1]] = (c, v)
                for k in reversed([k for k in SCN_KEYS if k in by_scn]):
                    cells = by_scn[k]
                    iname = f"ov_{name}_{k}"
                    both = len(cells) == len(HGEN)
                    for g, (c, v) in cells.items():
                        if isinstance(v, bool) or not isinstance(v, (int, float)):
                            errs.append(f"{get_column_letter(c)}{row} 不是數值常數：{v!r}")
                        inputs.append([iname, g if both else "", repr(float(v)), unit, "", "", "",
                                       f"{VER} 活頁簿 {PAGE}!{get_column_letter(c)}{row}", "",
                                       f"情境「{scn_label[k]}」改動的輸入（黃底藍字常數；{short}"
                                       f"{'' if both else '，只改 ' + g + ' 欄'}）；其他情境此列讀 {LINK[row]}；"
                                       "Sens_Perf 沒有標記欄，tag 留空"])
                        cellmap.append([MOD, PAGE, f"{get_column_letter(c)}{row}", iname,
                                        f"hgen={g}" if both else "", "input", coords(c)])
                    cond = f'spscn == "{k}"' if both else f'and(spscn == "{k}", hgen == "{next(iter(cells))}")'
                    expr = f"where({cond}, {iname}, {expr})"
                note = f"{short}。{VER} Sens_Perf 第 {row} 列；連結上游（與 Perf 同列同一條公式）"
                if by_scn:
                    note += "；情境常數：" + "、".join(scn_label[k] for k in SCN_KEYS if k in by_scn)
                formulas.append([name, DIMS, expr, unit, note])
            else:
                if const or alt:
                    errs.append(f"第 {row} 列（沿用 perf）有常數或不同公式的格：{const} {alt}")
                if name not in perf_formulas:
                    errs.append(f"第 {row} 列 {name} 不是 perf 的算式")
                n_reuse += 1
                formulas.append([name, DIMS, f"@perf.{name}", unit,
                                 f"{short}。{VER} Sens_Perf 第 {row} 列；算式沿用 perf.{name}（32 欄公式與 Perf 同列逐字相同，僅欄名不同）"])
        for c in fcols:
            cellmap.append([MOD, PAGE, f"{get_column_letter(c)}{row}", name, coords(c), "ok", ""])

    # ---------------- 第 120、121 列（每個情境一格）
    for row, (name, expr, xl) in RATIO.items():
        label, unit = clean(ws.cell(row, 1).value), clean(ws.cell(row, 2).value)
        for i, key in enumerate(SCN_KEYS):
            left = FIRST_COL + 2 * i
            L, R = get_column_letter(left), get_column_letter(left + 1)
            if ws.cell(row, left).value != xl.format(c=L, r=R) or ws.cell(row, left + 1).value is not None:
                errs.append(f"{L}{row} 公式與預期樣式不符：{ws.cell(row, left).value}")
            cellmap.append([MOD, PAGE, f"{L}{row}", name, f"spscn={key}", "ok", ""])
        formulas.append([name, "spscn", expr, unit, f"{label}（同一情境的左欄 ÷ 右欄）。{VER} Sens_Perf 第 {row} 列"])

    # ---------------- 沒對到的數值或公式格
    mapped = {r[2] for r in cellmap}
    for rw in ws.iter_rows():
        for cell in rw:
            v = cell.value
            if ((isinstance(v, (int, float)) and not isinstance(v, bool)) or is_formula(v)) and cell.coordinate not in mapped:
                errs.append(f"{cell.coordinate} 有數值或公式但沒有對應：{v!r}")
    if errs:
        raise SystemExit("核對失敗，未寫檔：\n" + "\n".join(errs))

    new_dims = [["spscn", k, i, scn_label[k],
                 f"{VER} Sens_Perf 第 3 列 {get_column_letter(FIRST_COL + 2 * (i - 1))} 欄起兩欄（左 VR200、右 GB300）；"
                 f"層級索引 {TIERS.index(scn_tier[k]) + 1}（{scn_tier[k]}）", f"tier={scn_tier[k]}"]
                for i, k in enumerate(SCN_KEYS, 1)]
    return dict(inputs=inputs, formulas=formulas, cellmap=cellmap, dims=new_dims, n_reuse=n_reuse)


def main(argv):
    wb = argv[0] if argv else DEFAULT_WB
    out = build(wb)
    append_dims(os.path.join(REPO, "data", "dims.csv"), out["dims"])
    write_csv(os.path.join(REPO, "data", "inputs", f"{MOD}.csv"), INPUT_HDR, out["inputs"])
    write_csv(os.path.join(REPO, "data", "formulas", f"{MOD}.csv"), FORMULA_HDR, out["formulas"])
    write_csv(os.path.join(REPO, "data", "names", f"{MOD}.csv"), ["ext_name", "name", "select", "note_zh"], [])
    write_csv(os.path.join(REPO, "tests", "calc", "textdb_e_cellmap.csv"), CELLMAP_HDR, out["cellmap"])
    set_rows(os.path.join(REPO, "data", "modules.csv"), [(MOD, "", "", MOD_NOTE)], lambda r: r[0])
    set_rows(os.path.join(REPO, "data", "names", "_sheet_owner.csv"), [(PAGE, MOD, OWNER_NOTE)], lambda r: (r[0], r[1]))
    st = {}
    for r in out["cellmap"]:
        st[r[5]] = st.get(r[5], 0) + 1
    print(f"算式 {len(out['formulas'])} 條（沿用 perf {out['n_reuse']} 條）；情境常數 {len(out['inputs'])} 格；對照表 {st}")


if __name__ == "__main__":
    main(sys.argv[1:])
