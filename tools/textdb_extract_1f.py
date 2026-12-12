"""從 v22.6 活頁簿抽出 Perf_Batch 與 Inputs 兩頁，寫成文字資料庫輸入表（段 1F，搬家用）。

用法：python3 tools/textdb_extract_1f.py [活頁簿路徑]

產出：
  data/inputs/inputs_global.csv            Inputs 頁全部常數格與 =SRC_ 格（每列帶標記、低／高、來源）
  data/names/inputs_global.csv             具名範圍（CTL_GW、CTL_PowerCase）與 Interface 直接讀 Inputs 的 IF_ 名稱
  data/inputs/perf_batch.csv               Perf_Batch 讀 Train_In 的三列（rollout 速度下限、參考 ISL、參考 OSL）
  data/inputs/perf_batch_fp8.csv           Perf_Batch W、X 欄（FP8 rollout 情境）的常數格（第 19、20 列＝1）
  data/inputs/_bridge_Calib_perf_batch.csv Calib 第 70–72、156 列（η_d、每層延遲、η_p、批次 η_d 倍數；5 世代）
  data/names/perf_batch.csv、perf_batch_fp8.csv  下游名稱（沒有具名範圍指向 Perf_Batch；只有欄名列）
  data/dims.csv、data/modules.csv          只在檔尾追加缺少的列，既有列不動
  tests/calc/textdb_1f_cellmap.csv         兩頁每一格 → 模組、name、維度鍵、種類（驗收測試用）

算式表 data/formulas/{perf_batch,perf_batch_fp8,inputs_global}.csv 是對照活頁簿公式逐列手寫，不由本工具產生。
本檔只含位址表（列號、名稱、單位、欄位配置），不含任何參數值；所有數值都從活頁簿讀出。
標記、區間、SRC 對應規則沿用段 1A／1C／1D 的函式（textdb_extract_perf、textdb_extract_training、
textdb_extract_upstream），不另訂規則。
"""
import csv
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools"))
import textdb_extract_training as trn  # noqa: E402
import textdb_extract_upstream as up  # noqa: E402
from textdb_extract_perf import append_dims, clean  # noqa: E402

DEFAULT_WB = os.path.join(REPO, "model", "20261212_Tokenomics_v22.6.xlsx")
VER = "v22.6"
TODAY = "2026-12-12"
COLS = up.COLS

# ---------------------------------------------------------------- 維度
GENS = [k for k, _, _ in up.GENS]                        # H100 … RubinUltra（Perf_Batch 世代索引 1–5）
TIERS = ["Luna", "Sol", "Astra", "Terra"]                 # Perf_Batch 層級索引 1–4
# Perf_Batch W、X 欄：VR200 以 FP8 rollout 的兩個情境欄（只供 Sens_Train 敏感度）
PBX = [("VR200_Sol_fp8", "W", "Sol"), ("VR200_Astra_fp8", "X", "Astra")]
NEW_DIMS = [["pbx", k, i, f"VR200 NVL72 · {t}（FP8 rollout 情境）",
             f"v22.6 Perf_Batch {c} 欄（只供敏感度情境：Sens_Train W59:X62 讀取；不進任何 IF_／L1_ 輸出）",
             f"gen=VR200;tier={t}"] for i, (k, c, t) in enumerate(PBX, 1)]

NEW_MODULES = [
    ["perf_batch", "Calib_perf_batch", "",
     "v22.6 Perf_Batch 頁 C:V 欄搬家（段 1F）；與 Perf 相同的列以 @perf.名稱 沿用算式；上游以跨模組引用讀取 "
     "spec_rack、dc_cost、arch、serving、inputs_global、perf（Tech_Registry、Energy）；Calib 第 70–72、156 列讀 "
     "_bridge_Calib_perf_batch.csv；Train_In 三列抄在 perf_batch.csv"],
    ["perf_batch_fp8", "", "",
     "v22.6 Perf_Batch 頁 W、X 欄（VR200 FP8 rollout 敏感度情境，段 1F）；算式列以 @perf_batch.名稱 沿用、"
     "連結列讀 perf_batch.名稱，只有第 14、19、20、53 列不同；不讀橋接檔"],
    ["inputs_global", "", "",
     "v22.6 Inputs 頁（全域輸入）搬家（段 1F）；第 30 列 IT 維護等值費率為算式；不讀橋接檔"],
]

# ---------------------------------------------------------------- Inputs 頁
L_COST, L_ONE = up.L_COST, up.L_ONE
INPUTS = dict(
    sheet="Inputs", layout=L_COST,
    rows=[
        (5, "ig_ctl_gw", "GW", "in", L_ONE("E")),
        (6, "ig_power_case", "選擇", "in", L_ONE("E")),
        (8, "ig_offrack_frac", "%", "in", L_ONE("E")),
        (9, "ig_pue", "x", "in", None),
        (10, "ig_avg_draw_frac", "%", "in", None),
        (11, "ig_elec_price", "$/kWh", "in", None),
        (13, "ig_net_frac", "%", "in", None),
        (14, "ig_storage_per_gpu", "$/GPU", "in", None),
        (16, "ig_land_per_mw", "$M/MW", "in", None),
        (17, "ig_building_per_mw", "$M/MW", "in", None),
        (18, "ig_power_fac_per_mw", "$M/MW", "in", None),
        (19, "ig_mech_per_mw", "$M/MW", "in", None),
        (20, "ig_fiber_per_mw", "$M/MW", "in", None),
        (21, "ig_soft_rate", "% 廠房", "in", None),
        (23, "ig_it_life_yr", "年", "in", None),
        (24, "ig_building_life_yr", "年", "in", L_ONE("E")),
        (25, "ig_power_fac_life_yr", "年", "in", L_ONE("E")),
        (26, "ig_mech_life_yr", "年", "in", L_ONE("E")),
        (27, "ig_fiber_life_yr", "年", "in", L_ONE("E")),
        (28, "ig_wacc", "%", "in", None),
        (30, "ig_it_maint_rate", "% IT 資本/年", "fx", None),
        (31, "ig_facility_maint_rate", "% 廠房資本/年", "in", None),
        (32, "ig_staff_per_gw", "$M/GW/年", "in", None),
        (33, "ig_software_per_gw", "$M/GW/年", "in", None),
        (34, "ig_water_per_mw", "$M/MW/年", "in", None),
        (35, "ig_tax_ins_rate", "% 總資本/年", "in", None),
        (36, "ig_warranty_yr", "年", "in", L_ONE("E")),
        (37, "ig_it_maint_warr", "% IT 資本/年", "in", None),
        (38, "ig_it_maint_post", "% IT 資本/年", "in", None),
    ],
    operands=[],
)
# 單值輸入列：D、F 欄是 =E<列> 的顯示鏡像（Inputs 第 2 列「單值輸入只填基準欄」），對到同一個純量名稱
MIRROR_ROWS = [r for r, _, _, k, extra in INPUTS["rows"] if k == "in" and extra is not None]
# Interface 直接讀 Inputs 的具名範圍（只有一個運算元、不經其他頁換算者）
IF_NAMES = [
    ("IF_WarrantyYrs", "ig_warranty_yr", "", "Interface!$C$315（1 格；=Inputs!E36）"),
    ("IF_ScaleOutShare", "ig_net_frac", "",
     "Interface!$C$365:$Q$365（15 欄＝5 世代 × 3 成本情境；每世代依序讀 Inputs D13、E13、F13，同成本情境各世代同值）"),
    ("IF_StoragePerGPU", "ig_storage_per_gpu", "",
     "Interface!$C$366:$Q$366（15 欄＝5 世代 × 3 成本情境；每世代依序讀 Inputs D14、E14、F14，同成本情境各世代同值）"),
]

# ---------------------------------------------------------------- Perf_Batch 頁
# (列, name, 種類)：data＝資料列（C:V 屬 perf_batch，W:X 屬 perf_batch_fp8）；dim＝世代／層級表頭；heading＝標題列
PB_ROWS = [
    (1, None, "heading"), (2, None, "heading"), (3, None, "heading"),
    (4, "gen_label", "dim"), (5, "tier_label", "dim"), (6, "gen_index", "dim"), (7, "tier_index", "dim"),
    (9, None, "heading"),
    (10, "h_flop", "data"), (11, "h_kv", "data"), (12, "h_wb", "data"),
    (13, None, "heading"),
    (14, "peak_pf", "data"), (15, "hbm_gb", "data"), (16, "hbm_bw_tbs", "data"), (17, "ep_bw_tbs", "data"),
    (18, "ep_width_base", "data"), (19, "expert_bpp", "data"), (20, "nonexp_bpp", "data"),
    (21, "prefill_gpus", "data"), (22, "gpus_per_rack", "data"), (23, "gpu_power_w", "data"),
    (24, "hbm_pj_per_b", "data"), (25, "racks_per_gw", "data"), (26, "rack_design_kw", "data"),
    (27, None, "heading"),
    (28, "active_params", "data"), (29, "layers", "data"), (30, "d_model", "data"), (31, "routed_experts", "data"),
    (32, "nonexp_params", "data"), (33, "exp_params", "data"), (34, "kv_bpt", "data"),
    (35, "attn_flops_per_tok", "data"), (36, "full_attn_frac", "data"), (37, "full_attn_span", "data"),
    (38, "other_compress", "data"), (39, "other_window", "data"),
    (40, None, "heading"),
    (41, "slo_tps", "data"), (42, "ttft_max_s", "data"), (43, "isl", "data"), (44, "osl", "data"),
    (45, "ctx_decode", "data"), (46, "ctx_prefill", "data"), (47, "mtp_drafts", "data"), (48, "draft_accept", "data"),
    (49, "accepted_per_step", "data"), (50, "prod_derate", "data"), (51, "eta_p", "data"), (52, "h_etad", "data"),
    (53, "eta_d", "data"), (54, "h_tl", "data"), (55, "layer_lat_us", "data"), (56, "hbm_reserve", "data"),
    (57, "nonexp_hbm_cap", "data"), (58, "exp_hbm_cap", "data"), (59, "ep_bytes_per_elem", "data"),
    (60, "kv_read_eff", "data"), (61, "ep_link_eff", "data"), (62, "cache_load_tbs", "data"),
    (63, None, "heading"),
    (64, "attended_decode", "data"), (65, "flops_decode_g", "data"), (66, "attended_prefill", "data"),
    (67, "flops_prefill_g", "data"),
    (68, None, "heading"),
    (69, "hbm_avail_gb", "data"), (70, "attn_tp", "data"), (71, "ep_width", "data"), (72, "weight_gb", "data"),
    (73, "weight_frac", "data"),
    (74, None, "heading"),
    (75, "prefill_tps_gpu", "data"), (76, "ttft_s", "data"), (77, "ttft_ok", "data"),
    (78, None, "heading"),
    (79, "t_fixed_ms", "data"), (80, "t_seq_compute_ms", "data"), (81, "t_seq_kv_ms", "data"),
    (82, "t_seq_ep_ms", "data"), (83, "t_seq_ms", "data"), (84, "seq_bind", "data"), (85, "batch_slo", "data"),
    (86, "batch_hbm", "data"), (87, "batch", "data"), (88, "decode_tps_gpu", "data"), (89, "user_tps", "data"),
    (90, "binding", "data"), (91, "kv_frac_hbm", "data"),
    (92, None, "heading"),
    (93, "gpu_s_per_req", "data"), (94, "prefill_share", "data"), (95, "rack_tps", "data"),
    (96, "rack_decode_tps", "data"), (97, "rack_prefill_tps", "data"), (98, "tok_gw_year", "data"),
    (99, "tok_gw_year_decode", "data"),
    (100, None, "heading"),
    (101, "gpu_s_per_m_prefill", "data"), (102, "gpu_s_per_m_cached", "data"), (103, "gpu_s_per_m_decode", "data"),
    (104, None, "heading"),
    (106, None, "heading"),
    (107, "compute_pj_per_flop", "data"), (108, "ep_pj_per_b", "data"), (109, "decode_gflop_per_tok", "data"),
    (110, "decode_hbm_gb_per_tok", "data"), (111, "decode_ep_gb_per_tok", "data"),
    (112, "decode_j_per_tok_floor", "data"), (113, "prefill_j_per_tok_floor", "data"),
    (114, "rack_power_floor_kw", "data"), (115, "rack_avg_kw", "data"), (116, "energy_closure", "data"),
    (117, "tok_per_j", "data"), (118, "decode_j_per_tok_actual", "data"),
    (119, None, "heading"),
    (120, "mfu_decode", "data"), (121, "mfu_decode_fp8peak", "data"),
]
# Perf_Batch 讀 Train_In 的三列 → perf_batch.csv 的輸入（名稱加 ti_ 前綴；與 training 的同名輸入是同一格的不同抄本）
TRAIN_IN_COPY = {"batch_tps_floor": "ti_batch_tps_floor", "rollout_ref_isl": "ti_rollout_isl",
                 "rollout_ref_osl": "ti_rollout_osl"}
# Calib 列 → 橋接名稱（5 世代 C:G）
CALIB_ROWS = [(70, "pbc_calib_eta_d", "%"), (71, "pbc_calib_layer_lat_us", "µs"), (72, "pbc_calib_eta_p", "%"),
              (156, "pbc_cal_batch_eta_d", "x")]
# W、X 欄的常數格（Perf_Batch 第 19、20 列：FP8 rollout 情境的權重 bytes/param 固定 1）
FP8_CONST_ROWS = [(19, "expert_bpp", "B"), (20, "nonexp_bpp", "B")]


def pb_col(gi, ti):
    """Perf_Batch：世代索引 gi（1–5）、層級索引 ti（1–4）→ C:V 欄。"""
    return COLS[2 + 4 * (gi - 1) + (ti - 1)]


def write_rows(path, hdr, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(hdr)
        w.writerows(rows)


def append_modules(path, rows):
    with open(path, encoding="utf-8", newline="") as fh:
        text = fh.read()
    have = {r[0] for r in csv.reader(text.splitlines()[1:]) if r}
    add = [r for r in rows if r[0] not in have]
    if add:
        with open(path, "a", newline="", encoding="utf-8") as fh:
            if text and not text.endswith("\n"):
                fh.write("\n")
            csv.writer(fh, lineterminator="\n").writerows(add)
    return len(add)


def extract_inputs(ex):
    """Inputs 頁：沿用段 1D 的 Extractor（標記、區間、SRC 規則相同）。"""
    up.MODULES["inputs_global"] = INPUTS
    inputs, bridges, cellmap = ex.module("inputs_global")
    assert not bridges, bridges
    for row in MIRROR_ROWS:
        name = next(n for r, n, _, _, _ in INPUTS["rows"] if r == row)
        for col in "DF":
            f = ex.wbf["Inputs"][f"{col}{row}"].value
            assert f == f"=E{row}", (row, col, f)
            cellmap.append(("inputs_global", "Inputs", f"{col}{row}", name, {}, "mirror",
                            f"活頁簿 {col}{row} 為 =E{row}（單值輸入的顯示鏡像）"))
    names = [r for r in ex.names("inputs_global", cellmap)]
    names += [list(x) for x in IF_NAMES]
    return inputs, cellmap, names


def extract_perf_batch(ex):
    wbf, wbv = ex.wbf, ex.wbv
    ws = wbf["Perf_Batch"]
    # Train_In 三列：沿用段 1C 的 Train_In 抽取函式，只取三個名稱並改名
    t = trn.Extractor.__new__(trn.Extractor)
    t.wbf, t.wbv, t.dn, t.main, t.bridge = wbf, wbv, wbf.defined_names, [], {}
    t.train_in()
    pb_inputs = []
    for r in t.main:
        if r[0] in TRAIN_IN_COPY:
            old = r[0]
            r = list(r)
            r[0] = TRAIN_IN_COPY[old]
            r[10] = (f"Perf_Batch 第 {43 if old == 'rollout_ref_isl' else 44 if old == 'rollout_ref_osl' else 41} 列"
                     f"讀此格；與 training 模組輸入 {old} 是同一個活頁簿格的抄本（v22.6 值；training 段 1E 已改值，"
                     f"本模組保留 v22.6 值，下一段改為兩邊讀同一個輸入）；" + r[10])
            pb_inputs.append(r)
    assert len(pb_inputs) == 12, len(pb_inputs)
    # Calib 橋接（5 世代）：每列至少一格是算式 → 整名進橋接（段 1D 規則）
    bridge = []
    for row, name, unit in CALIB_ROWS:
        assert clean(wbf["Calib"][f"B{row}"].value) == unit, (row, wbf["Calib"][f"B{row}"].value)
        for gi, g in enumerate(GENS, 1):
            addr = f"{COLS[1 + gi]}{row}"
            f = wbf["Calib"][addr].value
            v = float(wbv["Calib"][addr].value)
            kind = f"為算式 {f}" if isinstance(f, str) and f.startswith("=") else "為常數（同列有算式格，整名放橋接）"
            bridge.append([name, g, repr(v), unit, "Derived", "", "", f"{VER} 活頁簿 Calib!{addr}", TODAY,
                           f"過渡期橋接：Calib 頁尚未搬家，Perf_Batch 第 "
                           f"{ {70: 53, 71: 55, 72: 51, 156: 53}[row] } 列讀此格；活頁簿格 Calib!{addr} {kind}"])
    # W、X 欄常數
    fp8_inputs = []
    for row, name, unit in FP8_CONST_ROWS:
        assert clean(ws[f"B{row}"].value) == unit
        for key, col, _ in PBX:
            f, v = ws[f"{col}{row}"].value, wbv["Perf_Batch"][f"{col}{row}"].value
            assert not (isinstance(f, str) and f.startswith("=")), (row, col, f)
            fp8_inputs.append([name, key, repr(float(v)), unit, "", "", "",
                               f"{VER} 活頁簿 Perf_Batch!{col}{row}", "",
                               "FP8 rollout 情境欄的常數（C:V 欄同列為 Spec_Rack 值 × H_WB）；Perf_Batch 沒有標記欄，"
                               "tag 留空；活頁簿 Y 欄：" + clean(ws[f"Y{row}"].value or "（空白）")])
    # 對照表
    cellmap = []
    for row, name, kind in PB_ROWS:
        for gi, g in enumerate(GENS, 1):
            for ti, tr in enumerate(TIERS, 1):
                col = pb_col(gi, ti)
                cellmap.append(("perf_batch", "Perf_Batch", f"{col}{row}", name or "", {"gen": g, "tier": tr},
                                kind, ""))
        for key, col, _ in PBX:
            cellmap.append(("perf_batch_fp8", "Perf_Batch", f"{col}{row}", name or "", {"pbx": key}, kind, ""))
    return pb_inputs, bridge, fp8_inputs, cellmap


def main(argv):
    wb = argv[0] if argv else DEFAULT_WB
    ex = up.Extractor(wb)
    n_dims = append_dims(os.path.join(REPO, "data", "dims.csv"), NEW_DIMS)
    n_mods = append_modules(os.path.join(REPO, "data", "modules.csv"), NEW_MODULES)
    inp = os.path.join(REPO, "data", "inputs")
    names_dir = os.path.join(REPO, "data", "names")

    ig_inputs, ig_map, ig_names = extract_inputs(ex)
    up.write_inputs(os.path.join(inp, "inputs_global.csv"), ig_inputs)
    write_rows(os.path.join(names_dir, "inputs_global.csv"), ["ext_name", "name", "select", "note_zh"], ig_names)

    pb_inputs, bridge, fp8_inputs, pb_map = extract_perf_batch(ex)
    in_hdr = ["name", "tier", "gen", "value", "unit", "tag", "low", "high", "source", "date", "note_zh"]
    write_rows(os.path.join(inp, "perf_batch.csv"), in_hdr, pb_inputs)
    write_rows(os.path.join(inp, "_bridge_Calib_perf_batch.csv"),
               ["name", "gen", "value", "unit", "tag", "low", "high", "source", "date", "note_zh"], bridge)
    write_rows(os.path.join(inp, "perf_batch_fp8.csv"),
               ["name", "pbx", "value", "unit", "tag", "low", "high", "source", "date", "note_zh"], fp8_inputs)
    for mod in ("perf_batch", "perf_batch_fp8"):
        write_rows(os.path.join(names_dir, f"{mod}.csv"), ["ext_name", "name", "select", "note_zh"], [])

    with open(os.path.join(REPO, "tests", "calc", "textdb_1f_cellmap.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["module", "sheet", "cell", "name", "coords", "kind", "note_zh"])
        for mod, sheet, cell, name, coords, kind, note in ig_map + pb_map:
            kind = {"ok": "data"}.get(kind, kind)
            w.writerow([mod, sheet, cell, name, ";".join(f"{k}={v}" for k, v in coords.items()), kind, note or ""])
    print(f"inputs_global：輸入 {len(ig_inputs)} 列、名稱 {len(ig_names)}；perf_batch：輸入 {len(pb_inputs)} 列、"
          f"Calib 橋接 {len(bridge)} 列；perf_batch_fp8：輸入 {len(fp8_inputs)} 列；"
          f"dims.csv 追加 {n_dims} 列、modules.csv 追加 {n_mods} 列")


if __name__ == "__main__":
    main(sys.argv[1:])
