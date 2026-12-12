"""從 v22.6 活頁簿抽出 Perf 頁讀取的上游格，寫成文字資料庫輸入表（段 1A，搬家用）。

用法：python3 tools/textdb_extract_perf.py [活頁簿路徑]

產出：
  data/dims.csv                     晶片與層級的鍵：只追加缺少的列，既有列不動（段 1F 修正；原本整檔覆寫）
  data/inputs/perf.csv              常數格與直接引用 SRC_ 的格（帶標記、區間、來源）
  data/inputs/_bridge_<頁>.csv      上游頁面的算式格（過渡期橋接；tag 一律 Derived）

本檔只含「哪一格對應哪個名稱」的位址表，不含任何參數值；所有數值都從活頁簿讀出。
分類規則見規格 docs/plan/20261212_文字資料庫規格_v0.1.md 第 8 節。
"""
import csv
import os
import re
import sys

import openpyxl

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_WB = os.path.join(REPO, "model", "20261212_Tokenomics_v22.6.xlsx")
VER = "v22.6"

# 維度：鍵、活頁簿索引（Perf 第 6 列世代索引／第 7 列層級索引）、中文標籤
CHIPS = [("H100", 1, "Hopper H100"), ("GB200", 2, "GB200 NVL72"),
         ("GB300", 3, "GB300 NVL72"), ("VR200", 4, "VR200 NVL72")]
TIERS = [("Luna", 1, "Luna（低層）"), ("Sol", 2, "Sol（中層）"),
         ("Terra", 4, "Terra（中低層）"), ("Astra", 3, "Astra（頂層）")]

COLS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def col_c(idx):          # 索引 1 → C 欄（Spec_Rack、Arch、Serving、Calib 的 C:G／C:F）
    return COLS[2 + idx - 1]


def col_dc(idx):         # DC_Cost：INDEX(C:Q, 3*(世代-1)+2) → D、G、J、M
    return COLS[2 + 3 * (idx - 1) + 1]


# 各來源頁的「標記／來源」欄位置：(tag 欄, 說明欄, low 欄, high 欄)
# 逐格（晶片或層級）列：Spec_Rack H；Arch G／H；Serving 第 21–24 列 G。
FACING = {
    "Spec_Rack": ("H", "H", None, None),
    "Arch": ("G", "H", None, None),
    "Serving_tier": ("G", "H", None, None),
    "Serving_one": ("D", "F", None, None),
    "Energy": ("F", "F", None, None),
    "Inputs": ("G", "H", "D", "F"),
    "Cap_In": ("F", "G", "D", "E"),
}

# (名稱, 維度, 來源頁, 列, 欄函式或固定欄, FACING 鍵, 單位, 對應 Perf 列或 None)
# 單位取自 Perf 第 B 欄（有對應列者）或來源頁 B 欄的單位文字。
MAP = [
    ("h_flop", "", "Tech_Registry", 22, "E", None, "x", 10),
    ("h_kv", "", "Tech_Registry", 23, "E", None, "x", 11),
    ("h_wb", "", "Tech_Registry", 24, "E", None, "x", 12),
    ("h_etad", "", "Tech_Registry", 20, "E", None, "x", 52),
    ("h_tl", "", "Tech_Registry", 21, "E", None, "x", 54),
    ("peak_pf", "chip", "Spec_Rack", 35, col_c, "Spec_Rack", "PF/GPU", 14),
    ("hbm_gb", "chip", "Spec_Rack", 25, col_c, "Spec_Rack", "GB/GPU", 15),
    ("hbm_bw_tbs", "chip", "Spec_Rack", 26, col_c, "Spec_Rack", "TB/s/GPU", 16),
    ("ep_bw_tbs", "chip", "Spec_Rack", 27, col_c, "Spec_Rack", "TB/s/GPU", 17),
    ("ep_width_base", "chip", "Spec_Rack", 29, col_c, "Spec_Rack", "GPU", 18),
    ("spec_expert_bpp", "chip", "Spec_Rack", 30, col_c, "Spec_Rack", "B", None),
    ("spec_nonexp_bpp", "chip", "Spec_Rack", 31, col_c, "Spec_Rack", "B", None),
    ("prefill_gpus", "chip", "Spec_Rack", 32, col_c, "Spec_Rack", "GPU", 21),
    ("gpus_per_rack", "chip", "Spec_Rack", 6, col_c, "Spec_Rack", "顆", 22),
    ("gpu_power_w", "chip", "Spec_Rack", 33, col_c, "Spec_Rack", "W", 23),
    ("hbm_pj_per_b", "chip", "Spec_Rack", 34, col_c, "Spec_Rack", "pJ/B", 24),
    ("arch_scale_gen", "chip", "Spec_Rack", 44, col_c, "Spec_Rack", "x", None),
    ("dc_racks", "chip", "DC_Cost", 12, col_dc, None, "架", None),
    ("rack_design_kw", "chip", "DC_Cost", 11, col_dc, None, "kW", 26),
    ("ctl_gw", "", "Inputs", 5, "E", "Inputs", "GW", None),
    ("arch_active_params", "tier", "Arch", 7, col_c, "Arch", "B", None),
    ("layers", "tier", "Arch", 8, col_c, "Arch", "層", 29),
    ("d_model", "tier", "Arch", 9, col_c, "Arch", "", 30),
    ("routed_experts", "tier", "Arch", 13, col_c, "Arch", "", 31),
    ("arch_nonexp_params", "tier", "Arch", 28, col_c, "Arch", "B", None),
    ("arch_exp_params", "tier", "Arch", 29, col_c, "Arch", "B", None),
    ("arch_kv_bpt", "tier", "Arch", 25, col_c, "Arch", "B", None),
    ("attn_flops_per_tok", "tier", "Arch", 30, col_c, "Arch", "FLOP", 35),
    ("full_attn_frac", "tier", "Arch", 16, col_c, "Arch", "%", 36),
    ("full_attn_span", "tier", "Arch", 17, col_c, "Arch", "tok", 37),
    ("other_compress", "tier", "Arch", 18, col_c, "Arch", "x", 38),
    ("other_window", "tier", "Arch", 19, col_c, "Arch", "tok", 39),
    ("slo_tps", "tier", "Serving", 21, col_c, "Serving_tier", "tok/s", 41),
    ("ttft_max_s", "tier", "Serving", 22, col_c, "Serving_tier", "s", 42),
    ("isl", "tier", "Serving", 23, col_c, "Serving_tier", "tok", 43),
    ("osl", "tier", "Serving", 24, col_c, "Serving_tier", "tok", 44),
    ("mtp_drafts", "", "Serving", 6, "C", "Serving_one", "tok", 47),
    ("draft_accept", "", "Serving", 7, "C", "Serving_one", "%", 48),
    ("prod_derate", "", "Serving", 18, "C", "Serving_one", "x", 50),
    ("hbm_reserve", "", "Serving", 9, "C", "Serving_one", "%", 56),
    ("nonexp_hbm_cap", "", "Serving", 10, "C", "Serving_one", "%", 57),
    ("exp_hbm_cap", "", "Serving", 11, "C", "Serving_one", "%", 58),
    ("ep_bytes_per_elem", "", "Serving", 12, "C", "Serving_one", "B", 59),
    ("kv_read_eff", "", "Serving", 13, "C", "Serving_one", "%", 60),
    ("ep_link_eff", "", "Serving", 14, "C", "Serving_one", "%", 61),
    ("cache_load_tbs", "", "Serving", 15, "C", "Serving_one", "TB/s", 62),
    ("calib_eta_p", "chip", "Calib", 72, col_c, None, "%", None),
    ("calib_eta_d", "chip", "Calib", 70, col_c, None, "%", None),
    ("calib_layer_lat_us", "chip", "Calib", 71, col_c, None, "µs", None),
    ("cache_hit", "", "Cap_In", 13, "C", "Cap_In", "%", None),
    ("energy_compute_frac", "", "Energy", 5, "C", "Energy", "%", None),
    ("ep_pj_nvlink", "", "Energy", 6, "C", "Energy", "pJ/B", None),
    ("ep_pj_ib", "", "Energy", 7, "C", "Energy", "pJ/B", None),
    ("power_util", "", "Inputs", 10, "E", "Inputs", "%", None),
]

TAG_WORDS = ["Interested-party", "Verified", "Analogy", "Assumed", "Derived", "Decision"]
SRC_REF = re.compile(r"^=(SRC_[A-Z]+_\d+)$")
RANGE_RE = re.compile(r"區間\s*([0-9.]+)\s*[–\-~]\s*([0-9.]+)\s*(%?)")
HDR = ["name", "chip", "tier", "value", "unit", "tag", "low", "high", "source", "date", "note_zh"]


def clean(text):
    return re.sub(r"\s+", " ", str(text)).strip() if text is not None else ""


def tag_from_text(text):
    """說明欄只含一種標記、且以該標記開頭時，取該標記；否則回傳空字串。"""
    t = clean(text)
    found = {w for w in TAG_WORDS if w in t}
    if len(found) == 1:
        w = found.pop()
        if t.startswith(w):
            return w
    return ""


def range_from_text(text, value):
    m = RANGE_RE.search(clean(text))
    if not m:
        return None
    lo, hi, pct = float(m.group(1)), float(m.group(2)), m.group(3)
    if lo <= value <= hi:
        return lo, hi
    if pct and lo / 100 <= value <= hi / 100:
        return lo / 100, hi / 100
    return None


def src_tag(stance, grade):
    """SRC 立場／等級的機械對應（規格 8.3；待 Project 確認）。"""
    if stance == "利害關係方":
        return "Interested-party"
    if stance == "中立" and str(grade) in ("1", "2"):
        return "Verified"
    return ""


def num(v):
    if isinstance(v, bool) or v is None:
        raise ValueError(v)
    return float(v)


DIMS_HDR = ["dim", "key", "order", "label_zh", "note_zh"]


def append_dims(path, rows):
    """dims.csv 只追加缺少的 (dim, key) 列，既有列逐字不動（含後來追加的維度與 map 欄）。
    檔案不存在時才以 DIMS_HDR 新建。回傳追加列數。"""
    if not os.path.exists(path):
        with open(path, "w", newline="", encoding="utf-8") as fh:
            csv.writer(fh, lineterminator="\n").writerow(DIMS_HDR)
    with open(path, encoding="utf-8", newline="") as fh:
        text = fh.read()
    rd = list(csv.reader(text.splitlines()))
    ncol = len(rd[0])
    have = {(r[0], r[1]) for r in rd[1:] if r}
    add = [list(map(str, r)) + [""] * (ncol - len(r)) for r in rows if (r[0], r[1]) not in have]
    if add:
        with open(path, "a", newline="", encoding="utf-8") as fh:
            if text and not text.endswith("\n"):
                fh.write("\n")
            csv.writer(fh, lineterminator="\n").writerows(add)
    return len(add)


def main(wb_path, root=None):
    """root：輸出的 repo 根目錄（預設本 repo；測試用暫存目錄）。"""
    root = root or REPO
    wbf = openpyxl.load_workbook(wb_path)
    wbv = openpyxl.load_workbook(wb_path, data_only=True)
    dn = wbf.defined_names

    def src_cell(name):
        sheet, addr = dn[name].attr_text.split("!")
        return sheet, addr.replace("$", "")

    main_rows, bridge = [], {}
    for name, dims, sheet, row, colspec, facing, unit, _prow in MAP:
        if dims == "chip":
            coords = [(k, "", idx) for k, idx, _ in CHIPS]
        elif dims == "tier":
            coords = [("", k, idx) for k, idx, _ in TIERS]
        else:
            coords = [("", "", None)]
        fx = FACING.get(facing)
        for chip, tier, idx in coords:
            col = colspec(idx) if callable(colspec) else colspec
            addr = f"{col}{row}"
            f = wbf[sheet][addr].value
            v = num(wbv[sheet][addr].value)
            ref = f"{VER} 活頁簿 {sheet}!{addr}"
            m = SRC_REF.match(f) if isinstance(f, str) else None
            if isinstance(f, str) and f.startswith("=") and not m:
                bridge.setdefault(sheet, []).append(
                    [name, chip, tier, repr(v), unit, "Derived", "", "", ref, "2026-12-12",
                     f"過渡期橋接：上游頁尚未搬家；活頁簿算式 {f}"])
                continue
            if m:
                sid = m.group(1)
                ss, sa = src_cell(sid)
                ws = wbf[ss]
                r = int(re.sub(r"[A-Z]", "", sa))
                g = lambda c: ws[f"{c}{r}"].value
                sv = num(wbv[ss][sa].value)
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
                main_rows.append([name, chip, tier, repr(v), unit, tag, lo, hi,
                                  f"{sid}（{ref}；SRC 表 {ss}!{sa}）：{clean(g('J'))}",
                                  clean(g("I")), note])
                continue
            # 常數格
            tag, lo, hi, notes = "", "", "", []
            src_text = ""
            if fx:
                tcol, ncol, lcol, hcol = fx
                ttext = wbf[sheet][f"{tcol}{row}"].value
                ntext = wbf[sheet][f"{ncol}{row}"].value
                tag = tag_from_text(ttext)
                src_text = clean(ttext) if tcol == ncol else clean(f"{clean(ttext)}｜{clean(ntext)}")
                if not tag:
                    notes.append(f"活頁簿標記欄為「{clean(ttext)[:50]}」，無法對應到單一標記，tag 留空")
                if lcol:
                    lv, hv = wbv[sheet][f"{lcol}{row}"].value, wbv[sheet][f"{hcol}{row}"].value
                    if isinstance(lv, (int, float)) and isinstance(hv, (int, float)) and lv != hv:
                        lo, hi = repr(float(lv)), repr(float(hv))
                        notes.append(f"low／high 取自 {sheet}!{lcol}{row}、{hcol}{row}")
                elif facing in ("Serving_one", "Energy"):
                    rg = range_from_text(f"{clean(ttext)} {clean(ntext)}", v)
                    if rg:
                        lo, hi = repr(rg[0]), repr(rg[1])
                        notes.append("low／high 取自活頁簿說明欄文字「區間…」")
                elif "區間" in src_text:
                    notes.append("說明欄含區間文字，但無法確定對應哪一格，未帶入 low／high")
            else:
                notes.append("來源頁沒有標記欄，tag 留空")
            if tag in ("Analogy", "Assumed") and not (lo and hi):
                notes.append("區間待補")
            main_rows.append([name, chip, tier, repr(v), unit, tag, lo, hi,
                              f"{ref}" + (f"；來源欄：{src_text}" if src_text else ""), "",
                              "；".join(notes)])

    def write(path, rows):
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(HDR)
            w.writerows(rows)

    os.makedirs(os.path.join(root, "data", "inputs"), exist_ok=True)
    dim_rows = ([["chip", k, i, lab, f"v22.6 Perf 世代索引 {idx}"] for i, (k, idx, lab) in enumerate(CHIPS, 1)] +
                [["tier", k, i, lab, f"v22.6 Perf 層級索引 {idx}"] for i, (k, idx, lab) in enumerate(TIERS, 1)])
    n_dims = append_dims(os.path.join(root, "data", "dims.csv"), dim_rows)
    write(os.path.join(root, "data", "inputs", "perf.csv"), main_rows)
    for sheet, rows in bridge.items():
        write(os.path.join(root, "data", "inputs", f"_bridge_{sheet}.csv"), rows)
    print(f"perf.csv {len(main_rows)} 列；橋接 " +
          "、".join(f"{s} {len(r)} 列" for s, r in bridge.items()) + f"；dims.csv 追加 {n_dims} 列")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_WB)
