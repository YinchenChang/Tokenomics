"""介面層段：把 Interface、L1 兩頁上「另有運算」且上游全部已搬的下游名稱，就地翻成算式（搬家用，不改任何數值）。

用法：python3 tools/textdb_extract_iface.py [活頁簿路徑] [--scan]

通例（已決定，工程類）：Interface／L1 不另成模組；算式跟著最下游的來源模組走——放在「它讀到的模組」當中
最下游的那一個（若讀到的幾個模組互不相讀，放在已經同時讀它們的最小模組，或加一條不成環的跨模組引用），
名稱用描述性名稱；data/names/<模組>.csv 建名稱對照；格對照表 tests/calc/textdb_iface_cellmap.csv 標 status=face，
tools/textdb_interface_map.py 據此判定名稱可由文字資料庫出值。

**重跑順序**：本檔排在所有產生該模組算式表的抽取工具之後（upstream → 2c → 2d2 → 2e → 2f → iface）。
前面的工具會重寫 dc_cost、alloc_in、fleet_1gw 的算式表／名稱對照／輸入表，本檔再把就地翻譯的列補回檔尾
（已存在則就地更新；本檔可重跑、結果不變）。跑完後依序：python -m calc build <模組>、tools/textdb_interface_map.py、
tools/textdb_snapshot.py --baseline --coverage data/results/_snapshot_coverage.csv。

做法（重用段 2C、2D-2、2E、2F 的抽取器與翻譯器；沒有改 calc/）：
1. IFACE_ROWS：Interface 上 15 欄（5 世代 × 3 成本情境）的列。每一格的公式逐格翻成算式，各格必須翻出同一條算式；
   值與成本情境無關（三個成本欄翻出同一條、不帶 cost 的算式）→ 名稱只帶 gen。
2. L1_ROWS：L1 上一列一個指標（D 基準、E 低、F 高；L 欄有外部對照時另有 M 外部低、N 外部高）。
   只翻「本格就是運算」的格；單純轉接的格（=頁!格、=INDEX(範圍, 常數)）不用翻，名稱對照工具會一路追到來源。
   同一列翻出同一條算式的格共用一個名稱。文字結果（="無區間"）照翻成文字算式，測試逐字比對。
3. 讀到的格：已搬模組 → 跨模組引用；本模組輸入表已有同一格（例：dc_cost 的 dcc_ctl_gw＝Inputs!E5）→ 用本模組的名稱；
   SRC_ 具名值 → 本模組的運算元輸入（同段 2A、2C 的做法，值、標記、來源由 SRC 頁機械帶入）。
   讀到未搬的頁、凍結格（橋接）、Interface／L1 上其他未翻的運算格 → 該名稱不翻（--scan 列出原因）。
4. 表頭（IF_HdrGen、IF_HdrCost、IF_HdrTask）是文字標籤：對照表以 status=label 記「格 → dims.csv 的標籤」。

本檔只含位址表與名稱；所有數值都在執行時從活頁簿讀出。
"""
import csv
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools"))
sys.path.insert(0, REPO)
import textdb_extract_2c as c2  # noqa: E402
import textdb_extract_2d2 as d2  # noqa: E402
import textdb_extract_2e as e2  # noqa: E402
import textdb_extract_2f as f2  # noqa: E402
from textdb_extract_perf import clean  # noqa: E402
from textdb_interface_map import downstream_names, read_csv, rel, resolve, snapshot_cells  # noqa: E402
from xl_translate import Untranslatable  # noqa: E402
from openpyxl.utils import column_index_from_string, get_column_letter  # noqa: E402

VER = c2.VER
SEG = "介面層段"
CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_iface_cellmap.csv")
CELLMAP_REL = os.path.relpath(CELLMAP, REPO)
PREFIX = {"dc_cost": "dcc", "alloc_in": "al", "fleet_1gw": "fl"}
DIM_ORDER = ["gen", "cost", "tier"]
COLS = d2.COLS

# Interface 的 15 欄列：(下游名稱, 模組, 名稱, 說明)
IFACE_ROWS = [
    ("IF_RacksPerGW", "dc_cost", "dcc_racks_per_gw", "每 GW 機架數＝設施機架數 ÷ IT 電力規模"),
    ("IF_GPUsPerGW", "dc_cost", "dcc_gpus_per_gw", "每 GW GPU 數＝設施 GPU 數 ÷ IT 電力規模"),
    ("IF_FacilityGW", "dc_cost", "dcc_facility_gw_per_gw", "每 GW（IT）對應的設施電力 GW＝設施電力 MW ÷ 1000 ÷ IT 電力規模"),
    ("IF_CapexIT", "dc_cost", "dcc_capex_it_per_gw", "每 GW IT 資本支出"),
    ("IF_CapexFacility", "dc_cost", "dcc_capex_facility_per_gw", "每 GW 廠房資本支出"),
    ("IF_CapexTotal", "dc_cost", "dcc_capex_total_per_gw", "每 GW 總資本支出"),
    ("IF_HoldAcct", "dc_cost", "dcc_hold_acct_per_gw", "每 GW 年持有成本 — 會計口徑"),
    ("IF_HoldEcon", "dc_cost", "dcc_hold_econ_per_gw", "每 GW 年持有成本 — 經濟口徑"),
    ("IF_PowerCost", "dc_cost", "dcc_power_cost_per_gw", "每 GW 年電費"),
    ("IF_DeprIT", "dc_cost", "dcc_depr_it_per_gw", "每 GW 年 IT 折舊"),
    ("IF_DeprFac", "dc_cost", "dcc_depr_fac_per_gw", "每 GW 年廠房折舊"),
    ("IF_MaintIT", "dc_cost", "dcc_maint_it_per_gw", "每 GW 年 IT 維護"),
    ("IF_MaintFac", "dc_cost", "dcc_maint_fac_per_gw", "每 GW 年廠房維護"),
    ("IF_StaffSW", "dc_cost", "dcc_staff_sw_per_gw", "每 GW 年人力與軟體"),
    ("IF_TaxIns", "dc_cost", "dcc_tax_ins_per_gw", "每 GW 年稅與保險"),
    ("IF_OpexGW", "dc_cost", "dcc_opex_per_gw", "每 GW 年營運費用合計"),
    ("IF_MaintITWarr", "dc_cost", "dcc_maint_it_warr_per_gw", "每 GW 年 IT 維護 — 保固期內費率＝IT 資本支出 × 保固期內費率 ÷ IT 電力規模"),
    ("IF_MaintITPost", "dc_cost", "dcc_maint_it_post_per_gw", "每 GW 年 IT 維護 — 保固期後費率＝IT 資本支出 × 保固期後費率 ÷ IT 電力規模"),
]
# 沒列入的 IF_TokGWPaidMix：公式的「不可達」分支讀 AL_UnavailTxt（Alloc!C123，未搬），留給搬 Alloc 的那一段。
# L1 的列：(該列的下游名稱, 模組, 名稱主幹, 說明)
L1_ROWS = [
    ("L1_NvContentGW_VR200", "dc_cost", "dcc_nv_content_per_gw_vr200", "每 GW NVIDIA 內容（機架，VR200）＝機架資本支出 ÷ IT 電力規模"),
    ("L1_FacCapexMW", "dc_cost", "dcc_fac_capex_mw", "每 MW IT 廠房資本支出的外部對照（SRC_DC_003 加上 SRC_DC_004 的加成區間）"),
    ("L1_GPUhr_GB200_vsCW", "dc_cost", "dcc_gpu_hr_gb200_vs_cw", "每 GPU 小時持有成本（GB200）的外部對照：CoreWeave 隨需牌價換算成每 GPU"),
    ("L1_GPUhr_GB300_vsBE", "dc_cost", "dcc_gpu_hr_gb300_vs_be", "每 GPU 小時持有成本（GB300）的外部對照：新雲損益兩平租金"),
    ("L1_GapISL", "alloc_in", "al_gap_isl", "落差分解 3：請求形狀＝1 ÷ κ"),
    ("L1_GapUtil", "alloc_in", "al_gap_util", "落差分解 4：利用率＝基準利用率 ÷（實際利用率 × 生產折減）"),
    ("L1_TokGW_PaidCap_VR200", "fleet_1gw", "fl_tok_gw_paid_cap_vr200",
     "VR200 每 GW 付費產能（100% 利用率、全部作付費服務；層級組合調和平均）"),
]
ROLE = {4: "value", 5: "lo", 6: "hi", 13: "ext_lo", 14: "ext_hi"}
SUFFIX = {("value",): "", ("lo",): "_lo", ("hi",): "_hi", ("lo", "hi"): "_range", ("ext_lo",): "_ext_lo",
          ("ext_hi",): "_ext_hi", ("ext_lo", "ext_hi"): "_ext", ("value", "lo", "hi"): ""}
ROLE_ZH = {"value": "基準", "lo": "低", "hi": "高", "ext_lo": "外部低", "ext_hi": "外部高"}
PLACEHOLDER = "—"          # L1 外部對照欄的文字常數「—」（沒有外部對照）
EXT_NONE = ("cap_in_px", "l1_ext_none")   # 段 A 已把「—」寫成文字常值；本段的「—」格對到同一個名稱
# 表頭：下游名稱 → 維度（每一格的文字須等於 dims.csv 該鍵的標籤）
LABELS = {"IF_HdrGen": "gen", "IF_HdrCost": "cost", "IF_HdrTask": "task"}


class Ex5(f2.Ex4):
    def __init__(self, wb_path):
        super().__init__(wb_path)
        self.through2 = {}
        # 本檔自己上一次產生的對照（重跑時）不當成「已搬」，結果才不隨是否重跑而變
        self.ext = {k: v for k, v in self.ext.items() if CELLMAP_REL not in v[3]}
        self._own = {}
        self.fdeps = set()

    def own_inputs(self, mod):
        """本模組輸入表 source 欄寫的活頁簿位址 → (名稱, 座標)。"""
        if mod not in self._own:
            out = {}
            dimnames = {r["dim"] for r in read_csv(rel("data/dims.csv"))}
            for row in read_csv(rel(f"data/inputs/{mod}.csv")):
                m = re.search(r"v22\.6 活頁簿 ([A-Za-z_0-9]+)!([A-Z]+[0-9]+)", row.get("source", ""))
                if m:
                    out.setdefault((m.group(1), m.group(2)), (row["name"], {d: row[d] for d in row if d in dimnames and row[d]}))
            self._own[mod] = out
        return self._own[mod]

    def r_ref(self, sheet, col, row, ac, ar, ctx, _depth=0):
        mod = ctx["module"]
        own = self.own_inputs(mod).get((sheet, f"{col}{row}"))
        if own is not None:
            return self._name_text(dict(module=mod, name=own[0], coords=own[1]), ctx)
        if sheet not in c2.FACE:
            self.fdeps.add(sheet)
        return super().r_ref(sheet, col, row, ac, ar, ctx, _depth)

    def tr_cell(self, mod, sh, cell, coords):
        f = self.wbf[sh][cell].value
        return f2.strip_outer(self.tr.translate(f, dict(module=mod, sheet=sh, coords=coords, orient={})))

    # ------------------------------------------------------------ Interface 的 15 欄列
    def iface_row(self, ext_name, mod, name, what):
        sh, c1, r1, c2_, r2 = self.wb.names[ext_name]
        assert sh == "Interface" and r1 == r2 and (get_column_letter(c1), get_column_letter(c2_)) == (COLS[0], COLS[-1]), ext_name
        unit = clean(self.wbf[sh][f"B{r1}"].value)
        for dims in ("g", "gc"):
            exprs = {}
            for col in COLS:
                cc = self.col_coords("Unit_Cost", col)      # Interface C:Q 與 Unit_Cost C:Q 同一套 15 欄
                co = dict(cc) if dims == "gc" else {"gen": cc["gen"]}
                exprs.setdefault(self.tr_cell(mod, sh, f"{col}{r1}", co), []).append(col)
            if len(exprs) == 1:
                break
        assert len(exprs) == 1, f"{ext_name}：各格翻出不同的算式 {list(exprs.items())[:3]}"
        first = self.wbf[sh][f"{COLS[0]}{r1}"].value
        cm = []
        for col in COLS:
            cc = self.col_coords("Unit_Cost", col)
            cm.append([mod, sh, f"{col}{r1}", name, ";".join(f"{d}={v}" for d, v in cc.items()), "face",
                       f"Interface 上另有運算的格（{ext_name}）：公式已就地翻成 {mod}.{name}，算出的值須等於此格"])
        row = dict(name=name, dims="gen,cost" if dims == "gc" else "gen", expr=next(iter(exprs)), unit=unit,
                   note_zh=f"{VER} Interface 的 {ext_name}（{sh}!{COLS[0]}{r1}:{COLS[-1]}{r1}；在 Interface 頁上另有運算，"
                           f"公式就地翻成算式，{SEG}）：{what}；原算式（首格）：{first}")
        return row, cm

    # ------------------------------------------------------------ L1 的列
    def l1_row(self, ext_name, mod, base, what):
        sh, c1, r, _, _ = self.wb.names[ext_name]
        assert sh == "L1" and c1 == 4, ext_name
        ws = self.wbf[sh]
        unit = clean(ws[f"G{r}"].value)
        cols = [4, 5, 6]
        src = self.wbv[sh].cell(r, 12).value
        if src and src != "—":
            cols += [13, 14]
        groups, forms, none = {}, {}, []
        for c in cols:
            cell = f"{get_column_letter(c)}{r}"
            raw = ws[cell].value
            res = resolve(self.wb, sh, c, r)
            if res["cls"] == "forward" or (res["cls"] == "operation" and res["final"]):
                continue                                   # 單純轉接：名稱對照工具一路追到來源（或追到已就地翻譯的 Interface 格）
            if res["cls"] == "constant":
                assert raw == PLACEHOLDER, f"{sh}!{cell} 是常數 {raw!r}：不是「—」，需要另列輸入"
                none.append(cell)
                continue
            assert res["cls"] == "operation", (cell, res["cls"])
            expr = self.tr_cell(mod, sh, cell, {})
            groups.setdefault(expr, []).append(ROLE[c])
            forms[expr] = raw
        rows, cm = [], []
        for expr, roles in groups.items():
            name = base + SUFFIX[tuple(roles)]
            cells = [f"{get_column_letter(c)}{r}" for c in cols if ROLE[c] in roles]
            rows.append(dict(name=name, dims="", expr=expr, unit="" if expr.startswith('"') else unit,
                             note_zh=f"{VER} L1 第 {r} 列（{ext_name}）的{'、'.join(ROLE_ZH[x] for x in roles)}欄（{sh}!{'、'.join(cells)}；"
                                     f"在 L1 頁上另有運算，公式就地翻成算式，{SEG}）：{what}；原算式：{forms[expr]}"))
            for cell in cells:
                cm.append([mod, sh, cell, name, "", "face",
                           f"L1 上另有運算的格（{ext_name} 所在列）：公式已就地翻成 {mod}.{name}，算出的值須等於此格"])
        for cell in none:      # 沒有外部對照的「—」：沿用段 A 的文字常值 cap_in_px.l1_ext_none（全 repo 共用一個，不另立名稱）
            cm.append([EXT_NONE[0], sh, cell, EXT_NONE[1], "", "face",
                       f"L1 的文字常數格「—」（{ext_name} 所在列沒有外部對照）：對到 {EXT_NONE[0]}.{EXT_NONE[1]}（段 A 的文字常值），須逐字相同"])
        return rows, cm

    # ------------------------------------------------------------ 表頭
    def labels(self):
        """表頭格（或它轉接到的來源頁表頭格）→ dims.csv 的標籤。"""
        cm, seen = [], set()
        owner = {r["sheet"]: r["module"] for r in read_csv(rel("data/names/_sheet_owner.csv"))}
        for ext_name, dim in LABELS.items():
            sh, c1, r1, c2_, r2 = self.wb.names[ext_name]
            for c in range(c1, c2_ + 1):
                res = resolve(self.wb, sh, c, r1)
                fs, fc, fr = res["final"] or (sh, c, r1)
                cell = f"{get_column_letter(fc)}{fr}"
                if (fs, cell) in seen:
                    continue
                seen.add((fs, cell))
                v = self.wbv[fs][cell].value
                assert v == self.wbv[sh].cell(r1, c).value
                key = self.label_key[(dim, v)]            # 文字不等於任何標籤 → KeyError（表示 dims.csv 與活頁簿不一致）
                cm.append([owner.get(fs, ""), fs, cell, "", f"{dim}={key}", "label", f"dims:{dim}:{key}"])
        return cm

    # ------------------------------------------------------------ 名稱對照：下游名稱 → 本段的名稱
    def names_rows(self, cm):
        face = {(r[1], r[2]): r for r in cm if r[5] == "face"}
        out = {}
        for n in downstream_names():
            if n not in self.wb.names or n.startswith(("IFC_", "SRC_", "RNG_")):
                continue
            sh, c1, r1, c2_, r2 = self.wb.names[n]
            if sh not in c2.FACE:
                continue
            hits = []
            for r in range(r1, r2 + 1):
                for c in range(c1, c2_ + 1):
                    res = resolve(self.wb, sh, c, r)
                    fin = res["final"] or (sh, c, r)
                    hits.append(face.get((fin[0], f"{get_column_letter(fin[1])}{fin[2]}")))
            if not hits or any(h is None for h in hits) or len({(h[0], h[3]) for h in hits}) != 1:
                continue
            mod, name = hits[0][0], hits[0][3]
            ref = f"{sh}!{get_column_letter(c1)}{r1}" + ("" if (c1, r1) == (c2_, r2) else f":{get_column_letter(c2_)}{r2}")
            if len(hits) == 1:
                via = hits[0][1] + "!" + hits[0][2]
                sel = hits[0][4].replace(";", ",") if (sh, f"{get_column_letter(c1)}{r1}") not in face else ""
                if sel:                                      # 轉接到 Interface 的某一格：只留該名稱實際帶的維度
                    nd = self.form_dims[(mod, name)]
                    sel = ",".join(p for p in sel.split(",") if p.split("=")[0] in nd)
                note = (f"{ref} 在 {sh} 頁上另有運算，公式已就地翻成算式（{SEG}）" if not sel and via == ref
                        else f"{ref} 轉接到 {via}（該格在 Interface 頁上另有運算，公式已就地翻成算式，{SEG}）")
            else:
                sel, note = "", f"{ref}（{len(hits)} 格）在 {sh} 頁上另有運算，公式已就地翻成算式（{SEG}）"
            out.setdefault(mod, []).append([n, name, sel, note])
        return out


def upsert_inputs(path, rows):
    """運算元輸入（SRC_ 具名值）寫進輸入表：已存在的名稱就地更新、沒有的加在檔尾。"""
    with open(path, encoding="utf-8", newline="") as fh:
        rd = list(csv.reader(fh))
    header = rd[0]
    new = {r["name"]: [r.get(h, "") for h in header] for r in rows}
    out = [new.pop(r[0], r) for r in rd[1:]]
    out += list(new.values())
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows(out)


def scan(ex, done):
    """259 個下游名稱裡，還在 Interface／L1 上「另有運算」而本段沒翻的格：試翻一次，列出卡在哪裡。"""
    out = {}
    for n in downstream_names():
        if n not in ex.wb.names or n.startswith(("IFC_", "SRC_", "RNG_")):
            continue
        for role, sh, c, r in snapshot_cells(ex.wb, n):
            cell = f"{get_column_letter(c)}{r}"
            if (sh, cell) in done or sh not in c2.FACE:
                continue
            res = resolve(ex.wb, sh, c, r)
            if res["cls"] != "operation":
                continue
            if res["final"]:
                sh, c, r = res["final"]
                cell = f"{get_column_letter(c)}{r}"
                if (sh, cell) in done:
                    continue
            f = ex.wbf[sh][cell].value
            if re.search(r"\b(LEFT|MID|FIND|TEXT|RIGHT)\(", f):
                why = "文字函式（LEFT／MID／FIND／TEXT）"
            else:
                try:
                    ex.tr_cell("dc_cost", sh, cell, {})
                    why = "可翻（上游已搬）"
                except c2.Freeze as z:
                    why = "讀未搬或凍結的格：" + "、".join(sorted(z.sheets - set(c2.FACE))) if z.sheets - set(c2.FACE) else "讀 Interface／L1 上其他未翻的運算格"
                except (Untranslatable, AssertionError, KeyError) as z:
                    why = f"翻譯器不支援：{z}"
            out.setdefault(why, {}).setdefault(n, set()).add(f"{sh}!{cell}")
    return out


def main(argv):
    wb = next((a for a in argv if a.endswith(".xlsx")), c2.DEFAULT_WB)
    for m in (c2, d2, e2):
        m.ORDER[:] = []
    c2.PREFIX.update(PREFIX)
    c2.DIM_ORDER[:] = DIM_ORDER
    e2.DIM_ORDER[:] = DIM_ORDER
    d2.UPSTREAM.clear()
    ex = Ex5(wb)
    ex.orphan_text = {}
    ex.dim_keys = c2.load_dim_keys()
    formulas, cm, deps = {}, [], {}
    for ext_name, mod, name, what in IFACE_ROWS:
        ex.fdeps = set()
        row, rcm = ex.iface_row(ext_name, mod, name, what)
        formulas.setdefault(mod, []).append(row)
        cm += rcm
        deps[name] = sorted(ex.fdeps)
    for ext_name, mod, base, what in L1_ROWS:
        ex.fdeps = set()
        rows, rcm = ex.l1_row(ext_name, mod, base, what)
        assert rows, f"{ext_name}：這一列沒有需要翻的格"
        formulas.setdefault(mod, []).extend(rows)
        cm += rcm
        deps[base] = sorted(ex.fdeps)
    ex.form_dims = {(mod, r["name"]): set(filter(None, r["dims"].split(","))) for mod, rows in formulas.items() for r in rows}
    names = ex.names_rows(cm)
    cm += ex.labels()
    # 運算元輸入（SRC_ 具名值）
    ops = {}
    for name, o in ex.operands.items():
        mod = next(m for m, p in PREFIX.items() if name.startswith(p + "_"))
        ops.setdefault(mod, []).append({**o, **o["coords"]})
    for mod, rows in ops.items():
        upsert_inputs(os.path.join(REPO, "data", "inputs", f"{mod}.csv"), rows)
        print(f"{mod}: 運算元輸入 {len(rows)} 個（{'、'.join(r['name'] for r in rows)}）")
    for mod, rows in formulas.items():
        f2.upsert_csv(os.path.join(REPO, "data", "formulas", f"{mod}.csv"), ["name", "dims", "expr", "unit", "note_zh"],
                      [[r[k] for k in ("name", "dims", "expr", "unit", "note_zh")] for r in rows])
        nm = names.get(mod, [])
        f2.upsert_csv(os.path.join(REPO, "data", "names", f"{mod}.csv"), ["ext_name", "name", "select", "note_zh"], nm, sort=True)
        ncell = sum(1 for r in cm if r[0] == mod and r[5] == "face")
        print(f"{mod}: 就地翻譯算式 {len(rows)} 個、{ncell} 格；下游名稱對照 {len(nm)} 個")
        for r in rows:
            print(f"   {r['name']}[{r['dims']}] = {r['expr']}")
    with open(CELLMAP, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["module", "sheet", "cell", "name", "coords", "status", "note_zh"])
        w.writerows(cm)
    st = {}
    for r in cm:
        st[r[5]] = st.get(r[5], 0) + 1
    print(f"對照 {st}；下游名稱對照合計 {sum(len(v) for v in names.values())} 個")
    if "--scan" in argv:
        from textdb_interface_map import text_index
        done = {(r[1], r[2]) for r in cm} | {k for k in text_index(ex.wb) if k[0] in c2.FACE}
        for why, d in sorted(scan(ex, done).items()):
            print(f"[未翻] {why}：{len(d)} 個名稱、{len(set().union(*d.values()))} 格")
            for n in sorted(d):
                print(f"   {n}: {', '.join(sorted(d[n]))}")


if __name__ == "__main__":
    main(sys.argv[1:])
