"""從 v22.6 活頁簿抽出「Cap_In 牌價回讀」與「Alloc 計算核心」，寫成文字資料庫（段 A，搬家用）。

用法：python3 tools/textdb_extract_alloca.py [活頁簿路徑]

兩個新模組（依序；後面的讀前面的）：
1. cap_in_px：Cap_In 頁上「只等 Price_Frontier」的凍結格（段 2C 當時 Price_Frontier 排在 Cap_In 之後，所以凍結）。
   機械判定：段 2C 對照表裡 Cap_In 的每一個凍結格（含文字結果）都試翻一次；在「cap_in、price_frontier 等已搬模組可讀、
   Alloc 不可讀」的條件下翻得出來的就是本模組的格（遞移：讀到翻不出來的格也算翻不出來）。
   例外：第 268 列 D–F 欄在 cap_in 模組裡與 C 欄共用一條算式（ci_r268），移出會改到 cap_in 既有結果，留在 cap_in_bridge。
2. alloc：Alloc 頁第 4–76 列（A–F 節）、118–174 列（I–L、N 節）、1381–1397 列（Q 節），以及 O 節的 4 個區間端點常數格。
   G（78–111）、H（113–116）、O（176–448）、P（450–1379）不搬。
Interface／L1 上「另有運算」、且最下游的來源是這兩個模組的格（FACES），公式就地翻成算式，放在該模組裡。

沿用段 2C 的抽取器（tools/textdb_extract_2c.py 的 Ex、Translator2C；本檔只以子類別擴充，沒有改它，也沒有改 calc/）。另加：
- INDEX(範圍, 索引)：索引只用到版面索引常數（Alloc 第 16、17、45、137 列）時，以活頁簿的值直接算出指到哪一格；
  索引用到「訓練世代索引」（Alloc C42＝IF_TrainGenDefault，是輸入）時，依世代逐一列出 → where(al_train_gen == 1, …)。
- Interface／L1 上另有運算的格（例 IF_HoldEcon＝DC_Cost 第 55 列 ÷ CTL_GW）：公式就地翻進讀它的算式（加括號）。
- 同一列多欄算式相同、與成本情境無關（IF_TokGWPaidMix 15 欄）→ 一個名稱（gen 維度），其餘欄是「重複格」（逐格翻譯確認相同）。

同時更新段 2C 的三個檔（只動搬走的格）：data/inputs/cap_in_bridge.csv 移除搬走的凍結列；tests/calc/textdb_2c_cellmap.csv
把這些格標成 moved；data/names/cap_in.csv 中範圍跨兩個模組的名稱改記「未對應」。
產出：data/inputs、formulas、names/<模組>.csv、tests/calc/textdb_alloca_cellmap.csv；data/dims.csv、data/modules.csv、
data/names/_sheet_owner.csv 只在檔尾追加。本檔只含位址表與名稱；所有數值都在執行時從活頁簿讀出。
"""
import csv
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools"))
sys.path.insert(0, REPO)
import textdb_extract_2c as c2  # noqa: E402
from textdb_extract_perf import clean  # noqa: E402
from textdb_extract_2a import append_rows, write_formulas  # noqa: E402
from textdb_interface_map import resolve  # noqa: E402
from xl_translate import Untranslatable, split_ref, parse  # noqa: E402
from openpyxl.utils import column_index_from_string, get_column_letter  # noqa: E402

VER, TODAY = c2.VER, c2.TODAY
CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_alloca_cellmap.csv")
CELLMAP_2C = c2.CELLMAP
ORDER = ["cap_in_px", "alloc"]
SHEET = {"cap_in_px": "Cap_In", "alloc": "Alloc"}
PREFIX = {"cap_in_px": "px", "alloc": "al"}
MOD_NOTE = {
    "cap_in_px": "v22.6 Cap_In 頁「牌價回讀」的格（段 A）：只讀 cap_in 與 price_frontier 的公式格（段 2C 當時凍結）；"
                 "排在 price_frontier 之後、alloc 之前；沒有輸入與橋接",
    "alloc": "v22.6 Alloc 頁計算核心搬家（段 A）：需求 D、服務 GW、研發 GW 年、Q1／Q2、校準反推、支出路線、機隊口徑單價、"
             "研發世代組合、2025 單價與機隊損益兩平、token 路線對照、區間情境表、推論支出區間；讀 alloc_in、cap_in、cap_in_px、"
             "price_frontier、perf、dc_cost、training、serving、calib_v22、inputs_global；G、H、O、P 節未搬",
}
OWNER = [
    ("Cap_In", "cap_in_px", "段 A（牌價回讀：只等 Price_Frontier 的凍結格改成算式）"),
    ("Alloc", "alloc", "段 A（A–F、I–L、N、Q 節與 O 節 4 個區間端點常數；G、H、O、P 節未搬）"),
    ("L1", "cap_in_px", "段 A（L1_M_FY2026 的低／高欄：文字常值「無區間」）"),
    ("Interface", "alloc", "段 A（IF_AllocServeGW、IF_TokGWPaidMix：Interface 上另有運算、讀 Alloc 的格，就地翻成算式）"),
    ("L1", "alloc", "段 A（L1_ScaleServe 基準欄、L1_TokMW_Gen_ratio_GB200／GB300、L1_M_2026Q2 的低／高：L1 上另有運算、讀 Alloc 的格）"),
]
DIM_ORDER = ["chip", "gen", "rngcase"]
GEN4 = c2.GENS                      # [("C", "H100"), …]

# ---------------------------------------------------------------- cap_in_px：列 → 名稱
PX_KEEP = {"D268": "ci_r268", "E268": "ci_r268", "F268": "ci_r268"}     # 留在 cap_in_bridge 的格 → cap_in 的算式名稱
PX_LH = {90: "px_eff_mix_2026", 106: "px_agent_sol_eff_price", 107: "px_agent_price_struct_mult",
         152: "px_agent_extreme_mix_factor", 228: "px_demote_value_ratio", 233: "px_l_total", 234: "px_l_demote",
         261: "px_sol_ref_price_undisc", 263: "px_price_time_rho", 314: "px_l_total_disc"}
PX_GEN = {309: "px_l_rel_lo_combo", 323: "px_l_rel_disc_lo_combo"}
PX_PER = {205: "px_eff_mix", 206: "px_m_api", 207: "px_m_sub", 208: "px_m_seat", 209: "px_m_overall"}
PER_SUF = [(c, "_" + k) for c, k in c2.PERS]

# ---------------------------------------------------------------- alloc：列 → 名稱
AL_C = {5: "al_d_api", 6: "al_d_chat", 7: "al_d_chat_free", 8: "al_d_chat_paid", 9: "al_d_paid", 10: "al_d_free",
        11: "al_d_total", 12: "al_d_daily_ttok", 31: "al_gen_share_ok", 32: "al_unserved_gen",
        33: "al_blend_cap_paid", 34: "al_blend_cap_free", 35: "al_serve_gw_paid", 36: "al_serve_gw_free",
        37: "al_serve_gw", 42: "al_train_gen", 43: "al_train_col", 50: "al_rd_gw", 51: "al_rd_gw_growth",
        52: "al_hold_train", 53: "al_rd_cost", 56: "al_q1", 57: "al_q1_r2", 58: "al_q2", 59: "al_q1_growth",
        60: "al_q2_growth", 64: "al_spend_ratio", 65: "al_implied_rd_gw", 66: "al_implied_nk", 67: "al_j8_gap",
        70: "al_serve_gw_spend", 71: "al_serve_gw_spend_msft", 72: "al_free_serve_share", 73: "al_free_spend_share",
        120: "al_price_fleet", 121: "al_price_full_mix_ref", 123: "al_unavail_txt", 134: "al_rd_share_ok",
        135: "al_rd_share_excl", 140: "al_hold_rd", 141: "al_fam_gwyr_single_gen", 142: "al_ref_gwyr_single_gen",
        143: "al_rd_gw_single_gen", 156: "al_fleet_rev25", 161: "al_q1_tok", 162: "al_q2_tok",
        192: "al_rng_q1_lo", 194: "al_rng_q1_hi", 201: "al_rng_rd_gw_lo", 203: "al_rng_rd_gw_hi",
        1382: "al_dem004_hold_denom", 1383: "al_dem004_serve_gw_at_lo", 1384: "al_dem004_serve_gw_at_hi",
        1385: "al_dem004_q1_at_lo", 1386: "al_dem004_q1_at_hi", 1387: "al_dem004_q2_at_lo", 1388: "al_dem004_q2_at_hi",
        1391: "al_dem004_rng_serve_gw_lo", 1392: "al_dem004_rng_serve_gw_hi", 1393: "al_dem004_rng_q1_lo",
        1394: "al_dem004_rng_q1_hi", 1395: "al_dem004_rng_q2_lo", 1396: "al_dem004_rng_q2_hi",
        1397: "al_dem004_out_count"}
AL_GEN = {18: "al_gen_share", 19: "al_reach_luna", 20: "al_reach_sol", 21: "al_reach_astra", 22: "al_paid_w_kept",
          23: "al_free_w_kept", 24: "al_unserved_paid", 25: "al_unserved_free", 26: "al_gen_ok",
          27: "al_paid_inv_cap", 28: "al_free_inv_cap", 29: "al_cap_paid", 30: "al_cap_free", 38: "al_serve_gw_gen",
          39: "al_hold_gen", 119: "al_price_gen", 126: "al_rd_gen_share", 127: "al_fam_gwyr_gen_luna",
          128: "al_fam_gwyr_gen_sol", 129: "al_fam_gwyr_gen_astra", 130: "al_ref_gwyr_gen_luna",
          131: "al_ref_gwyr_gen_sol", 132: "al_ref_gwyr_gen_astra", 133: "al_rd_gen_ok", 136: "al_rd_weight",
          148: "al_price_gen25", 149: "al_price_gen25_lo", 150: "al_price_gen25_hi", 153: "al_rev_gw25",
          154: "al_hold_gen_lo", 155: "al_hold_gen_hi"}
AL_T4 = {46: "al_fam_gwyr", 47: "al_post_gpu_hr", 48: "al_train_gpus_per_gw", 49: "al_ref_gwyr",
         138: "al_fam_gwyr_mix", 139: "al_ref_gwyr_mix"}
AL_LH = {151: "al_price_fleet25", 157: "al_fleet_hold", 158: "al_fleet_be25"}
AL_LIVE = {169: "al_rng_live"}
AL_CHK = {1392: "al_dem004_serve_gw", 1394: "al_dem004_q1", 1396: "al_dem004_q2"}
AL_LAYOUT = [
    (AL_C, [("C", "")]), (AL_GEN, "gen"),
    (AL_T4, [("C", "_luna"), ("D", "_sol"), ("E", "_astra"), ("F", "_total")]),
    (AL_LH, [("C", ""), ("D", "_lo"), ("E", "_hi")]),
    (AL_LIVE, [("C", "_eta_gb200"), ("D", "_eta_hopper"), ("E", "_c68"), ("F", "_rd_gw"), ("G", "_q1")]),
    (AL_CHK, [("D", "_base"), ("E", "_out")]),
]
RNG_ROWS = [(170, "hi"), (171, "lo"), (172, "gb200_lo_only"), (173, "hopper_lo_only"), (174, "c68_one")]
RNG_COLS = {"C": "al_rngcase_eta_gb200", "D": "al_rngcase_eta_hopper", "E": "al_rngcase_c68",
            "F": "al_rngcase_rd_gw", "G": "al_rngcase_q1"}
RNG_HDR_ROW = 168
AL_INDEX = {16: "世代索引（版面；由 chip 維度取代）", 17: "Interface 欄索引（版面；由 chip 維度取代）",
            45: "層級索引（版面；名稱字尾 _luna／_sol／_astra 取代）", 137: "層級索引（版面；名稱字尾取代）"}
AL_LABEL_ROW = 15                     # =INDEX(Spec_Rack!C4:G4, 世代索引) → dims.csv chip 的標籤
AL_TEXT = {44: "CDEF", 61: "C", 137: "F", 168: "CDEFG", 1390: "CDE", 1397: "D"}    # 文字常數格（表頭、說明；不是數值）
AL_ROWS = (range(4, 77), range(118, 175), range(1381, 1398))                       # 本段負責的列區段
AL_EXTRA_CELLS = ["C192", "C194", "C201", "C203"]
STATIC_ROWS = {("Alloc", 16), ("Alloc", 17), ("Alloc", 45), ("Alloc", 137), ("Unit_Cost", 6), ("Unit_Cost", 7)}
DYN_BASE = ("Alloc", "C42")           # 訓練世代索引（=IF_TrainGenDefault）
DYN_DERIVED = {("Alloc", "C43")}      # 由 C42 算出的欄索引

# ---------------------------------------------------------------- Interface／L1 上就地翻成算式的格
# (模組, 頁, 主格, 名稱, 重複格…)；IF_TokGWPaidMix 另由 face_cells() 依表頭展開
FACES = [
    ("cap_in_px", "L1", "E120", "l1_m_fy2026_lo", []),
    ("cap_in_px", "L1", "F120", "l1_m_fy2026_hi", []),
    # L1 的「外部低／外部高」欄為文字常數「—」（該列來源欄寫「無外部對照」）；快照會讀這兩欄 → 以文字常值表示
    ("cap_in_px", "L1", "M114", "l1_ext_none", ["N114", "M120", "N120", "M121", "N121"]),
    ("alloc", "Interface", "C198", "if_alloc_serve_gw", []),
    ("alloc", "L1", "D69", "l1_scale_serve", []),
    ("alloc", "L1", "D58", "l1_tok_gen_ratio_gb200", ["E58", "F58"]),
    ("alloc", "L1", "D59", "l1_tok_gen_ratio_gb300", ["E59", "F59"]),
    ("alloc", "L1", "M59", "l1_tok_gen_ratio_gb300_ext", ["N59"]),
    ("alloc", "L1", "E119", "l1_m_2026q2_lo", []),
    ("alloc", "L1", "F119", "l1_m_2026q2_hi", []),
]
FACE_GEN_ROW = ("alloc", "IF_TokGWPaidMix", "if_tok_gw_paid_mix")


class Dyn(Exception):
    def __init__(self, cell):
        super().__init__(str(cell))
        self.cell = cell


def a1split(cell):
    m = re.match(r"([A-Z]+)(\d+)$", cell)
    return m.group(1), int(m.group(2))


class ExA(c2.Ex):
    def __init__(self, wb_path):
        super().__init__(wb_path)
        self.inlined = set()
        self.label_key = {}
        with open(os.path.join(REPO, "data", "dims.csv"), encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                self.label_key[(r["dim"], r["label_zh"])] = r["key"]
        with open(CELLMAP_2C, encoding="utf-8") as fh:
            self.cm2c = list(csv.DictReader(fh))
        self.px_cand = {r["cell"] for r in self.cm2c if r["module"] == "cap_in" and
                        (r["status"] in ("bridge", "moved") or
                         (r["status"] == "untranslated" and r["note_zh"].split("｜")[0] in ("B", "frozen")))} - set(PX_KEEP)
        self.faces = self.face_cells()

    # ------------------------------------------------------------ Interface／L1 的格
    def face_cells(self):
        out = [dict(module=m, sheet=sh, cell=c, name=n, coords={}, dups=list(d)) for m, sh, c, n, d in FACES]
        mod, dname, name = FACE_GEN_ROW
        sh, c1, r1, c2_, _ = self.wb.names[dname]
        gs, _, gr, _, _ = self.wb.names["IF_HdrGen"]
        cs, _, cr, _, _ = self.wb.names["IF_HdrCost"]
        prim = {}
        for c in range(c1, c2_ + 1):
            col = get_column_letter(c)
            g = self.label_key[("gen", self.wbv[gs][f"{col}{gr}"].value)]
            k = self.label_key[("cost", self.wbv[cs][f"{col}{cr}"].value)]
            if g not in prim:
                prim[g] = dict(module=mod, sheet=sh, cell=None, name=name, coords={"gen": g}, dups=[])
            if k == "Base":
                prim[g]["cell"] = f"{col}{r1}"
            else:
                prim[g]["dups"].append(f"{col}{r1}")
        return out + list(prim.values())

    def face_unit(self, sheet, cell):
        _, r = a1split(cell)
        return clean(self.wbf[sheet][f"{'G' if sheet == 'L1' else 'B'}{r}"].value)

    def register_faces(self):
        for f in self.faces:
            self.asg[(f["sheet"], f["cell"])] = dict(module=f["module"], name=f["name"], coords=dict(f["coords"]),
                                                     unit=self.face_unit(f["sheet"], f["cell"]), kind="fx", sec={})
            for d in f["dups"]:
                self.asg[(f["sheet"], d)] = self.asg[(f["sheet"], f["cell"])]

    def face_ctx(self, f):
        co = dict(f["coords"])
        if co.get("gen") in self.dim_keys["chip"]:      # gen 以 dims.csv 的對應接到 chip（同鍵）
            co["chip"] = co["gen"]
        return dict(module=f["module"], sheet=f["sheet"], coords=co, orient={})

    def face_formulas(self, mod):
        groups = {}
        for f in self.faces:
            if f["module"] != mod:
                continue
            ctx = self.face_ctx(f)

            def tr(cell):
                v = self.wbf[f["sheet"]][cell].value
                if isinstance(v, str) and not v.startswith("="):     # 文字常數格（輸入表只收數值）→ 文字常值
                    assert '"' not in v
                    return '"' + v + '"'
                return self.tr.translate(v, ctx)
            expr = tr(f["cell"])
            for d in f["dups"]:
                assert tr(d) == expr, f"{f['sheet']}!{d} 與主格 {f['cell']} 的算式不同"
            groups.setdefault(f["name"], []).append((f, expr))
        out = []
        for name, items in groups.items():
            f0 = items[0][0]
            raw = self.wbf[f0["sheet"]][f0["cell"]].value
            lab = clean(self.wbf[f0["sheet"]][f"{'A' if f0['sheet'] == 'Interface' else 'B'}{a1split(f0['cell'])[1]}"].value)
            note = (f"{VER} {f0['sheet']} {f0['cell']}（{lab[:60]}）；{f0['sheet']} 頁上另有運算的格，公式就地翻成本模組的算式；"
                    f"原算式：{raw}")
            if not str(raw).startswith("="):
                cells = "、".join([f["cell"] for f, _ in items] + [d for f, _ in items for d in f["dups"]])
                note = (f"{VER} {f0['sheet']} {cells}：文字常數格「{raw}」（L1 的外部低／外部高欄；該列沒有外部對照）；"
                        f"輸入表只收數值，所以用文字常值表示")
            if len(items) == 1 and not f0["coords"]:
                unit = self.face_unit(f0["sheet"], f0["cell"]) if str(raw).startswith("=") and not raw.startswith('="') else ""
                out.append(dict(name=name, dims="", expr=items[0][1], unit=unit, note_zh=note))
                continue
            (dim,) = {d for f, _ in items for d in f["coords"]}
            uniq = []
            for f, x in items:
                for u in uniq:
                    if u[1] == x:
                        u[0].append(f["coords"][dim])
                        break
                else:
                    uniq.append(([f["coords"][dim]], x))
            uniq.sort(key=lambda u: len(u[0]))           # 最多格共用的算式放最後當預設
            s = uniq[-1][1]
            for keys, x in reversed(uniq[:-1]):
                cond = " , ".join(f'{dim} == "{k}"' for k in keys)
                cond = cond if len(keys) == 1 else "or(" + ", ".join(f'{dim} == "{k}"' for k in keys) + ")"
                s = f"where({cond}, {x}, {s})"
            out.append(dict(name=name, dims=dim, expr=s, unit=self.face_unit(f0["sheet"], f0["cell"]),
                            note_zh=note + "；同列其他成本情境欄算式相同（重複格）"))
        return out

    # ------------------------------------------------------------ 版面
    def assign(self, mod):
        ws = self.wbf[SHEET[mod]]
        out = []
        if mod == "cap_in_px":
            sec = dict(tag=None, note=None, meta=[])

            def add(cell, name, co, r):
                if cell in self.px_cand and ws[cell].value is not None:
                    out.append((cell, name, co, clean(ws[f"B{r}"].value), sec))
            for s in c2.CAP_IN["sections"]:
                if "table" in s:
                    continue
                kind = s["layout"]
                for r in s["rows"]:
                    if kind == "lh":
                        base = PX_LH.get(r, f"px_r{r}")
                        for c, suf in (("C", ""), ("D", "_lo"), ("E", "_hi")):
                            add(f"{c}{r}", base + suf, {}, r)
                    elif kind == "gen" and r in PX_GEN:
                        for c, k in GEN4:
                            add(f"{c}{r}", PX_GEN[r], {"chip": k}, r)
                    elif kind == "per":
                        base = PX_PER.get(r, f"px_r{r}")
                        for c, suf in PER_SUF:
                            add(f"{c}{r}", base + suf, {}, r)
                    else:
                        for c in "CDEF":
                            add(f"{c}{r}", f"px_r{r}_{c.lower()}", {}, r)
            return out
        sec = dict(tag=None, note=None, meta=["A", "B"])
        for names, lay in AL_LAYOUT:
            for r, base in names.items():
                unit = clean(ws[f"B{r}"].value) if r not in (192, 194, 201, 203) else ""
                if lay == "gen":
                    cells = [(c, base, {"chip": k}) for c, k in GEN4]
                else:
                    cells = [(c, base + suf, {}) for c, suf in lay]
                for c, name, co in cells:
                    if ws[f"{c}{r}"].value is not None:
                        out.append((f"{c}{r}", name, co, unit, sec))
        tsec = dict(tag=None, note=None, meta=["A"])
        for r, k in RNG_ROWS:
            for c, name in RNG_COLS.items():
                out.append((f"{c}{r}", name, {"rngcase": k}, "", tsec))
        return out

    # ------------------------------------------------------------ 參照解析
    def r_ref(self, sheet, col, row, ac, ar, ctx, _depth=0):
        cell = f"{col}{row}"
        hit = self.asg.get((sheet, cell))
        if hit is not None and hit["module"] != ctx["module"] and hit["kind"] in ("frozen", "frozen_text"):
            raise c2.Freeze(f"讀到 {sheet}!{cell}：仍是凍結格（未搬）", [sheet])
        if hit is None and sheet in c2.FACE and (sheet, cell) not in self.ext and self.wbf[sheet][cell].value is not None:
            res = resolve(self.wb, sheet, column_index_from_string(col), row)
            if res["cls"] == "operation":
                ts, tc, tr = res["final"] or (sheet, column_index_from_string(col), row)
                tcell = f"{get_column_letter(tc)}{tr}"
                if (ts, tcell) in self.asg:
                    return self.r_ref(ts, get_column_letter(tc), tr, True, True, ctx)
                depth = ctx.get("_inl", 0)
                if depth >= 3:
                    raise c2.Freeze(f"{ts}!{tcell} 的轉接層數過多", [ts])
                try:
                    got = self.tr.translate(self.wbf[ts][tcell].value, dict(ctx, sheet=ts, _inl=depth + 1))
                except Untranslatable as z:
                    raise c2.Freeze(f"{ts}!{tcell} 在 {ts} 頁上另有運算，且計算器表達不了：{z}", [ts])
                self.inlined.add((ts, tcell))
                return "(" + got + ")"
        return super().r_ref(sheet, col, row, ac, ar, ctx, _depth)

    # ------------------------------------------------------------ INDEX：索引以版面常數算出；訓練世代索引逐一列出
    def _cell_of(self, node, ctx):
        if node[0] == "name":
            sheet, parts = self.defined(node[1])
        else:
            sheet, parts = split_ref(node[1])
            sheet = sheet or ctx["sheet"]
        if len(parts) != 1:
            raise Untranslatable("INDEX 的索引用到範圍")
        return sheet, f"{parts[0][1]}{parts[0][3]}"

    def _static(self, node, ctx, env):
        t = node[0]
        if t == "num":
            return float(node[1])
        if t == "paren":
            return self._static(node[1], ctx, env)
        if t == "neg":
            return -self._static(node[1], ctx, env)
        if t in ("ref", "name"):
            sheet, cell = self._cell_of(node, ctx)
            if (sheet, cell) in env:
                return float(env[(sheet, cell)])
            if (sheet, cell) == DYN_BASE or (sheet, cell) in DYN_DERIVED:
                raise Dyn((sheet, cell))
            if (sheet, a1split(cell)[1]) not in STATIC_ROWS:
                raise Untranslatable(f"INDEX 的索引用到 {sheet}!{cell}：不是版面索引常數")
            v = self.wbv[sheet][cell].value
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                raise Untranslatable("版面索引格不是數值")
            return float(v)
        if t == "bin" and node[1] in "+-*/":
            a, b = self._static(node[2], ctx, env), self._static(node[3], ctx, env)
            return a + b if node[1] == "+" else a - b if node[1] == "-" else a * b if node[1] == "*" else a / b
        raise Untranslatable("INDEX 的索引不是版面常數")

    def _domain(self, dcell):
        gens = range(1, len(self.dim_keys["gen"]) + 1)
        if dcell == DYN_BASE:
            return list(gens)
        f = self.wbf[dcell[0]][dcell[1]].value
        return [self._static(parse(f), dict(sheet=dcell[0]), {DYN_BASE: g}) for g in gens]

    def r_index(self, rngn, ixnode, emit, ctx):
        cells = self.tr._cells(rngn, ctx)
        if cells is None:
            raise Untranslatable("INDEX 第一個參數須為範圍")

        def pick(env):
            ix = self._static(ixnode, ctx, env)
            if ix != int(ix) or not 1 <= int(ix) <= len(cells):
                return None
            sh, c, r = cells[int(ix) - 1]
            return self.r_ref(sh, c, r, True, True, ctx)
        try:
            got = pick({})
            if got is None:
                raise Untranslatable("INDEX 索引超出範圍")
            return got
        except Dyn as z:
            col, row = a1split(z.cell[1])
            var = self.r_ref(z.cell[0], col, row, True, True, ctx)
            br = [(v, pick({z.cell: v})) for v in self._domain(z.cell)]
            br = [(v, x) for v, x in br if x is not None]
            s = br[-1][1]
            for v, x in reversed(br[:-1]):
                s = f"where({var} == {int(v)}, {x}, {s})"
            return s

    # ------------------------------------------------------------ 一個模組
    def run(self, mod):
        sheet = SHEET[mod]
        inputs, formulas, bridges, info = self.module(mod)
        if mod == "cap_in_px":
            fx = {c for c, i in info.items() if i["kind"] == "fx"}
            keep = {i["name"] for c, i in info.items() if c in fx}
            bad = {i["name"] for c, i in info.items() if c not in fx} & keep
            assert not bad, f"cap_in_px：同一名稱部分格翻不出來 {bad}"
            unnamed = sorted(n for n in keep if re.match(r"px_r\d", n))
            assert not unnamed, f"cap_in_px：翻得出來但還沒取名的格 {unnamed}"
            formulas = [f for f in formulas if f["name"] in keep]
            inputs = []
            bridges = []
            info = {c: i for c, i in info.items() if c in fx}
        else:
            assert not bridges, [b["name"] for b in bridges]
            assert all(i["kind"] in ("fx", "in") for i in info.values()), \
                [(c, i["kind"], i.get("why")) for c, i in info.items() if i["kind"] not in ("fx", "in")]
        for f in formulas:
            f["dims"] = ",".join(d for d in DIM_ORDER if d in f["dims"].split(","))
        formulas += self.face_formulas(mod)
        # SRC 運算元：只留算式實際用到的（試翻失敗的格也會登記運算元）；Interface／L1 的格用到的也要列入
        pre = PREFIX[mod] + "_src_"
        inputs = [r for r in inputs if not r["name"].startswith(pre)]
        text = " ".join(f["expr"] for f in formulas)
        inputs += [v for k, v in self.operands.items() if k.startswith(pre) and re.search(rf"(?<![a-z0-9_.]){k}(?![a-z0-9_])", text)]
        return inputs, formulas, bridges, info

    def cellmap(self, mod, info):
        sheet = SHEET[mod]
        out = []
        for cell, i in info.items():
            co = ";".join(f"{d}={v}" for d, v in i["coords"].items())
            out.append([mod, sheet, cell, i["name"], co, "ok", ""])
        if mod == "alloc":
            ws = self.wbf[sheet]
            for r, why in AL_INDEX.items():
                for c in "CDEF":
                    v = ws[f"{c}{r}"].value
                    if v is not None and not (isinstance(v, str) and not v.startswith("=")):
                        out.append([mod, sheet, f"{c}{r}", "", "", "index", why])
            for c, k in GEN4:
                out.append([mod, sheet, f"{c}{AL_LABEL_ROW}", "", "", "label", f"dims:chip:{k}"])
            for r, k in RNG_ROWS:
                out.append([mod, sheet, f"A{r}", "", "", "label", f"dims:rngcase:{k}"])
            for r, cols in AL_TEXT.items():
                for c in cols:
                    if ws[f"{c}{r}"].value is not None:
                        out.append([mod, sheet, f"{c}{r}", "", "", "text", "header"])
        for f in self.faces:
            if f["module"] != mod:
                continue
            co = ";".join(f"{d}={v}" for d, v in f["coords"].items())
            out.append([mod, f["sheet"], f["cell"], f["name"], co, "ok", f"{f['sheet']} 頁上另有運算的格，公式就地翻成本模組的算式"])
            for d in f["dups"]:
                out.append([mod, f["sheet"], d, f["name"], co, "ok", f"重複格：算式同 {f['cell']}"])
        out.sort(key=lambda r: (r[1] != sheet, r[1], a1split(r[2])[1], column_index_from_string(a1split(r[2])[0])))
        return out


def names_rows(ex, cm_all):
    """具名範圍的每一格都對到本段同一個模組的同一個名稱（直接在本段的格，或經 Interface／L1 單純轉接到本段的格）→ 名稱對照列。"""
    bycell = {(r[1], r[2]): r for r in cm_all if r[5] == "ok"}
    out = {m: [] for m in ORDER}
    for dname, (sh, c1, r1, c2_, r2) in sorted(ex.wb.names.items()):
        hits, n, via = [], 0, False
        for r in range(r1, r2 + 1):
            for c in range(c1, c2_ + 1):
                n += 1
                h = bycell.get((sh, f"{get_column_letter(c)}{r}"))
                if h is None and sh in c2.FACE:
                    res = resolve(ex.wb, sh, c, r)
                    if res["final"]:
                        fs, fc, fr = res["final"]
                        h = bycell.get((fs, f"{get_column_letter(fc)}{fr}"))
                        via = via or h is not None
                if h:
                    hits.append(h)
        if not hits or len(hits) != n or len({(h[0], h[3]) for h in hits}) != 1:
            continue
        common = None
        for h in hits:
            items = set(x for x in h[4].split(";") if x)
            common = items if common is None else common & items
        ref = f"{sh}!{get_column_letter(c1)}{r1}" + (f":{get_column_letter(c2_)}{r2}" if (c1, r1) != (c2_, r2) else "")
        how = f"經轉接到 {hits[0][1]}!{hits[0][2]}" if via else "就在本模組的格"
        out[hits[0][0]].append([dname, hits[0][3], ",".join(sorted(common)), f"{ref}（{n} 格；{how}）"])
    return out


def dims_rows(ex):
    ws = ex.wbv["Alloc"]
    return [("rngcase", k, n, clean(ws[f"A{r}"].value),
             f"v22.6 Alloc N 節第 {r} 列（區間情境表：批次口徑 η_d 倍數與 C68 的情境；值為 tools/gen_ranges.py 當時重算的常數）", "")
            for n, (r, k) in enumerate(RNG_ROWS, 1)]


def patch_2c(ex, moved):
    """moved：{Cap_In 格: cap_in_px 名稱}。只動這些格在段 2C 三個檔裡的列。"""
    # 1. cap_in_bridge.csv：移除搬走的列；同一名稱只剩部分格（維度不再填滿）→ 改成每格一個純量名稱
    path = os.path.join(REPO, "data", "inputs", "cap_in_bridge.csv")
    with open(path, encoding="utf-8") as fh:
        rd = csv.DictReader(fh)
        cols, rows = rd.fieldnames, list(rd)
    addr = lambda r: re.search(r"活頁簿 Cap_In!([A-Z]+\d+)", r["source"]).group(1)  # noqa: E731
    gone = {r["name"] for r in rows if addr(r) in moved}
    keep, renamed = [], {}
    dimcols = [c for c in cols if c in ("chip", "mper")]
    for r in rows:
        if addr(r) in moved:
            continue
        if r["name"] in gone and any(r[d] for d in dimcols):
            new = r["name"] + "_" + "_".join(r[d].lower() for d in dimcols if r[d])
            renamed[addr(r)] = (r["name"], new)
            r = dict(r, name=new, **{d: "" for d in dimcols})
            r["note_zh"] += f"；段 A：同列其他欄已搬到 cap_in_px，本格改為純量名稱 {new}"
        keep.append(r)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(keep)
    # 2. 段 2C 對照表
    for r in ex.cm2c:
        if r["module"] != "cap_in":
            continue
        if r["cell"] in moved:
            r.update(name="", coords="", status="moved", note_zh=f"段 A：改由 cap_in_px.{moved[r['cell']]} 算出（見 textdb_alloca_cellmap.csv）")
        elif r["cell"] in renamed:
            r.update(name=renamed[r["cell"]][1], coords="")
    with open(CELLMAP_2C, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["module", "sheet", "cell", "name", "coords", "status", "note_zh"], lineterminator="\n")
        w.writeheader()
        w.writerows(ex.cm2c)
    # 3. data/names/cap_in.csv：指到已移走名稱的列 → 未對應
    path = os.path.join(REPO, "data", "names", "cap_in.csv")
    with open(path, encoding="utf-8") as fh:
        rd = csv.DictReader(fh)
        ncols, nrows = rd.fieldnames, list(rd)
    for r in nrows:
        if r["name"] in gone:
            r.update(name="", select="", note_zh=r["note_zh"].split("；")[0] + "；未對應（段 A 起範圍跨 cap_in 與 cap_in_px 兩個模組）")
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=ncols, lineterminator="\n")
        w.writeheader()
        w.writerows(nrows)
    return len(rows) - len(keep), renamed


def main(argv):
    wb = argv[0] if argv and argv[0].endswith(".xlsx") else c2.DEFAULT_WB
    c2.ORDER[:] = ORDER
    c2.SHEET.clear()
    c2.SHEET.update(SHEET)
    c2.PREFIX.update(PREFIX)
    c2.PAGES.update({m: dict(sheet=SHEET[m], sections=[]) for m in ORDER})
    c2.DIM_ORDER[:] = DIM_ORDER
    ex = ExA(wb)
    ex.orphan_text = {}
    n = append_rows(os.path.join(REPO, "data", "dims.csv"), dims_rows(ex), lambda r: (r[0], r[1]))
    print(f"dims 追加 {n} 列")
    ex.dim_keys = c2.load_dim_keys()
    ex.register_faces()
    allmap, moved = [], {}
    for mod in ORDER:
        inputs, formulas, bridges, info = ex.run(mod)
        cm = ex.cellmap(mod, info)
        allmap += cm
        if mod == "cap_in_px":
            moved = {c: i["name"] for c, i in info.items()}
        c2.write_inputs(os.path.join(REPO, "data", "inputs", f"{mod}.csv"), inputs)
        write_formulas(os.path.join(REPO, "data", "formulas", f"{mod}.csv"), formulas)
        append_rows(os.path.join(REPO, "data", "modules.csv"), [(mod, "", "", MOD_NOTE[mod])], lambda r: r[0])
        st = {}
        for r in cm:
            st[(r[1], r[5])] = st.get((r[1], r[5]), 0) + 1
        nfx = sum(1 for c, i in info.items() if i["kind"] == "fx")
        print(f"{mod}: 輸入 {len(inputs)} 列；算式 {len(formulas)} 個；本頁公式格 {nfx}；對照 {st}")
    append_rows(os.path.join(REPO, "data", "names", "_sheet_owner.csv"), OWNER, lambda r: (r[0], r[1]))
    for mod, rows in names_rows(ex, allmap).items():
        with open(os.path.join(REPO, "data", "names", f"{mod}.csv"), "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(["ext_name", "name", "select", "note_zh"])
            w.writerows(rows)
        print(f"{mod}: 下游名稱對照 {len(rows)} 個")
    with open(CELLMAP, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["module", "sheet", "cell", "name", "coords", "status", "note_zh"])
        w.writerows(allmap)
    removed, renamed = patch_2c(ex, moved)
    print(f"cap_in_bridge 移除 {removed} 列；改名 {sorted(v[1] for v in renamed.values())}")
    print("就地翻進算式的 Interface／L1 格：", sorted(f"{s}!{c}" for s, c in ex.inlined))
    left = sorted(ex.px_cand - set(moved), key=lambda c: (a1split(c)[1], c))
    print(f"Cap_In 仍凍結或未搬 {len(left) + len(PX_KEEP)} 格（含保留的 {sorted(PX_KEEP)}）")


if __name__ == "__main__":
    main(sys.argv[1:])
