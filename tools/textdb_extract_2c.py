"""從 v22.6 活頁簿抽出 NonNV、Workload、Alloc_In、Cap_In、Price_Frontier 五頁，寫成文字資料庫（段 2C，搬家用）。

用法：python3 tools/textdb_extract_2c.py [活頁簿路徑] [模組 …]
      模組：nonnv_v22 workload alloc_in cap_in price_frontier（預設全部，依此順序；後面的頁讀前面的頁）

做法沿用段 2A（tools/textdb_extract_2a.py、tools/xl_translate.py）：
- 每格公式由 xl_translate 逐格翻成名稱算式；同一名稱各格翻出不同算式或部分為常數 → where(維度 == 鍵, …)。
- 依數值查表（INDEX）→ 巢狀 where；SRC_ 運算元成為輸入列；Tech_Registry 等已搬頁以跨模組引用讀取。
- 段 2C 另加（本檔的 Translator2C）：SUM／MIN／MAX／SUMPRODUCT／COUNT／COUNTIF 對範圍展開成明列的項；
  EXP(a*LN(b)) 改寫成 b ^ a；
  段 2D-1（規格 v0.4）：LN → ln()、其餘 EXP → exp()；上述範圍函式的範圍若剛好是「同一個名稱沿一個維度的全部鍵、
  順序相同」，改寫成 sum_over／min_over／max_over 一行（否則照舊明列）；INDEX(範圍, MATCH(值, 範圍, 0)) 與 IFERROR 改寫成巢狀 where；
  空白格在算術中為 0、ISNUMBER(空白) 為假（同活頁簿）；引用本段頁上的文字常數格 → 文字常值。
- 凍結（機械判定）：一格公式只要 (a) 讀到尚未搬家的頁（Interface／L1 上單純轉接到已搬格者可穿過），
  (b) 讀到本段順序在後的模組，(c) 用到計算器沒有的函式（TEXT…；LN、EXP 自段 2D-1 起已支援），或 (d) 讀到已凍結的格（遞移），
  就凍結：值抄 v22.6、tag Derived，放 data/inputs/<模組>_bridge.csv（數值）；文字結果不能凍結為輸入 → 不搬（untranslated）。
  Cap_In 的 A／B 段：A＝未凍結的公式格；B＝凍結且依賴鏈碰到 Alloc 的格；其他凍結格另列原因。
- 名稱：一列一個名稱；列上有活頁簿具名範圍者用其小寫（例 B4_Disc → b4_disc；_Lo／_Hi 欄為 <名稱>_lo／_hi），
  否則以 <前綴>_r<列號> 命名（待 Project 判斷是否改為描述性名稱）。Workload、NonNV、表格欄另有手寫名稱。

產出：data/inputs、formulas、names/<模組>.csv、data/inputs/<模組>_bridge.csv、tests/calc/textdb_2c_cellmap.csv；
data/dims.csv、data/modules.csv 只在檔尾追加。本檔只含位址表與名稱；所有數值都在執行時從活頁簿讀出。
"""
import csv
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools"))
sys.path.insert(0, REPO)
from textdb_extract_perf import clean, num, range_from_text, src_tag, tag_from_text  # noqa: E402
from textdb_extract_2a import append_rows, write_formulas  # noqa: E402
from textdb_interface_map import Workbook, resolve, text_index  # noqa: E402
from xl_translate import Translator, Untranslatable, split_ref, parse  # noqa: E402
from openpyxl.utils import column_index_from_string, get_column_letter  # noqa: E402

DEFAULT_WB = os.path.join(REPO, "model", "20261212_Tokenomics_v22.6.xlsx")
VER = "v22.6"
TODAY = "2026-12-12"
CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_2c_cellmap.csv")
ORDER = ["nonnv_v22", "workload", "alloc_in", "cap_in", "price_frontier"]
SHEET = {"nonnv_v22": "NonNV", "workload": "Workload", "alloc_in": "Alloc_In", "cap_in": "Cap_In",
         "price_frontier": "Price_Frontier"}
PREFIX = {"nonnv_v22": "nv", "workload": "wl", "alloc_in": "ai", "cap_in": "ci", "price_frontier": "pf"}
MOD_NOTE = {
    "nonnv_v22": "v22.6 的非 NVIDIA 比例做法（NonNV 頁原樣搬家，段 2C），供基線與下游相容；新做法見 perf_nonnv；不讀橋接檔",
    "workload": "v22.6 Workload 頁搬家（段 2C）：任務制工作負載；Har_In 參數組以跨模組引用 har_in 讀取",
    "alloc_in": "v22.6 Alloc_In 頁搬家（段 2C）：Block 6 輸入；κ 推導表讀 Sens_Perf、Alloc、Cap_In 的格凍結在 alloc_in_bridge",
    "cap_in": "v22.6 Cap_In 頁搬家（段 2C）：全部常數格與 A 段公式；讀 Alloc（B 段）或其他未搬頁的公式格凍結在 cap_in_bridge，"
              "待 Alloc 等頁搬家後改成算式",
    "price_frontier": "v22.6 Price_Frontier 頁搬家（段 2C）：單價前緣；讀 cap_in、serving、tech_registry；"
                      "讀未搬頁或計算器表達不了的格凍結在 price_frontier_bridge",
}
FACE = ("Interface", "L1")

TIERS = [("C", "Luna"), ("D", "Sol"), ("E", "Astra"), ("F", "Terra")]
GENS = [("C", "H100"), ("D", "GB200"), ("E", "GB300"), ("F", "VR200")]
PERS = [("C", "y2025"), ("D", "q1_2026"), ("E", "q2_2026"), ("F", "fy2026")]
TASKS = [("C", "chat"), ("D", "rchat"), ("E", "agent1"), ("F", "multiagent"), ("G", "coding")]
LAYOUT = {
    "lh": [("C", "", {}), ("D", "_lo", {}), ("E", "_hi", {})],
    "c": [("C", "", {})],
    "tier": [(c, "", {"tier": k}) for c, k in TIERS],
    "gen": [(c, "", {"chip": k}) for c, k in GENS],
    "per": [(c, "", {"mper": k}) for c, k in PERS],
    "task": [(c, "", {"task": k}) for c, k in TASKS],
}

NNV_KEYS = [(5, "amd_mi455x"), (6, "tpu_v7"), (7, "trn3"), (8, "cerebras_wse3"), (9, "oai_broadcom"),
            (10, "ascend_910c"), (11, "maia_200")]
RQT_KEYS = [(37, "ref"), (38, "api"), (39, "chat_paid"), (40, "chat_free")]


def mkt_key(label):
    k = re.sub(r"[^a-z0-9]+", "_", str(label).lower()).strip("_")
    return k if re.match(r"^[a-z]", k) else "m_" + k


def rng(a, b):
    return range(a, b + 1)


# ================================================================ 位址表
# 區段：dict(rows, layout | table, tag 欄, note 欄, meta 欄)；table：每列一個鍵、每欄一個名稱
NONNV = dict(
    sheet="NonNV", sections=[dict(
        table=dict(dim="nnv", keys=NNV_KEYS, unit="x",
                   cols={"B": "nv_out_lo", "C": "nv_out", "D": "nv_out_hi", "E": "nv_hold_lo", "F": "nv_hold",
                         "G": "nv_hold_hi", "H": "nv_cost_ratio", "I": "nv_best", "J": "nv_worst"},
                   lohi={"C": ("B", "D"), "F": ("E", "G")}),
        tag="K", note="L", meta=["M"])],
    headers=[], region_cols={rng(5, 11): "BCDEFGHIJ"})

WL_NAMES = {5: "wl_turns", 6: "wl_ctx0_tok", 7: "wl_new_in_tok", 8: "wl_think_tok", 9: "wl_out_tok", 10: "wl_rho",
            11: "wl_chi", 12: "wl_subagents", 13: "wl_har_mult", 14: "wl_hist_keep", 18: "wl_eff_turns",
            19: "wl_eff_think_tok", 20: "wl_eff_rho", 21: "wl_eff_chi", 22: "wl_eff_subagents",
            23: "wl_eff_hist_keep", 26: "wl_ctx_inc_tok", 27: "wl_in_tok_1agent", 28: "wl_cached_tok_1agent",
            29: "wl_fresh_tok_1agent", 30: "wl_dec_tok_1agent", 31: "wl_sys_mult", 32: "wl_task_fresh_tok",
            33: "wl_task_cached_tok", 34: "wl_task_dec_tok", 35: "wl_task_tok", 38: "wl_tok_vs_chat",
            40: "wl_anth_ref_mult"}
WORKLOAD = dict(
    sheet="Workload", names=WL_NAMES,
    sections=[dict(rows=[r for r in WL_NAMES], layout="task", tag="H", note="H", meta=["I"])],
    labels={f"{c}4": ("task", k) for c, k in TASKS},
    region_cols={rng(4, 48): "CDEFG"})

ALLOC_IN = dict(
    sheet="Alloc_In",
    sections=[dict(rows=list(rng(5, 16)) + list(rng(23, 26)) + list(rng(29, 32)), layout="lh", tag="F", note="G",
                   meta=["H"]),
              dict(rows=[18, 33], layout="c", tag=None, note=None, meta=[]),
              dict(table=dict(dim="rqt", keys=RQT_KEYS, unit="",
                              cols={"B": ("ai_rq_in_tok", "tok"), "C": ("ai_rq_out_tok", "tok"),
                                    "D": ("ai_rq_chi", "%"), "E": ("ai_rq_demand_mtok", "M tok/年"),
                                    "F": ("ai_rq_gpu_s", "GPU 秒"), "G": ("ai_rq_cap_tok_per_gpu_s", "tok/GPU 秒"),
                                    "H": ("ai_rq_kappa", "x"), "I": ("ai_rq_w_over_kappa", "M tok/年")}),
                   tag=None, note=None, meta=[]),
              dict(rows=[41, 42], layout=[("H", "", {})], tag=None, note=None, meta=["I"])],
    headers=["C4", "D4", "E4"] + [f"{c}36" for c in "BCDEFGHI"],
    region_cols={rng(4, 33): "CDE", rng(36, 42): "BCDEFGHI"})

_CI_LH = list(rng(12, 18)) + [28, 29] + list(rng(36, 42)) + [63, 64] + list(rng(69, 181)) + list(rng(226, 263)) + \
    list(rng(272, 274)) + list(rng(278, 296)) + [303, 304, 312, 314, 315, 316, 317, 318, 325, 326] + \
    list(rng(329, 343)) + list(rng(345, 348)) + [354]
_CI_TIER = [6, 7, 8, 22, 23, 24, 31, 32, 352, 353]
_CI_GEN = list(rng(300, 302)) + list(rng(305, 311)) + [313] + list(rng(322, 324)) + [356]
_CI_PER = list(rng(185, 224)) + list(rng(267, 269))
_CI_MKT_COLS = {"E": ("ci_mkt_price_in", "$/M"), "F": ("ci_mkt_price_cache", "$/M"), "G": ("ci_mkt_price_out", "$/M"),
                "H": ("ci_mkt_peak", "1＝有"), "I": ("ci_mkt_index", ""), "N": ("ci_mkt_china", "1＝是")}
CAP_IN = dict(
    sheet="Cap_In",
    sections=[dict(rows=_CI_LH, layout="lh", tag="F", note="G", meta=["O"], tag_alt={r: ("G", "H") for r in
                                                                                  list(rng(303, 304)) + [312, 314, 315, 316, 317, 318, 325, 326]
                                                                                  + list(rng(329, 343))}),
              dict(rows=_CI_TIER, layout="tier", tag="G", note="H", meta=["O"]),
              dict(rows=_CI_GEN, layout="gen", tag="G", note="H", meta=["O"]),
              dict(rows=_CI_PER, layout="per", tag="G", note="H", meta=["O"]),
              dict(table=dict(dim="mkt", rows=list(rng(46, 59)) + list(rng(360, 363)), cols=_CI_MKT_COLS,
                              text_cols="BCDJKLM"), tag="L", note="M", meta=[])],
    headers=[f"{c}{r}" for r in (5, 21, 30, 351) for c in "CDEF"] + [f"{c}{r}" for r in (11, 27, 35, 67) for c in "CDE"] +
            [f"C{62}"] + [f"{c}{r}" for r in (183, 299, 321, 355) for c in "CDEF"] +
            [f"{c}{r}" for r in (45, 359) for c in "CDEFGHIJKLMN"],
    region_cols={rng(5, 59): "CDEFGHIJKLMN", rng(62, 64): "C", rng(67, 181): "CDE", rng(183, 224): "CDEF",
                 rng(226, 263): "CDE", rng(267, 269): "CDEF", rng(272, 296): "CDE", rng(299, 326): "CDEF",
                 rng(329, 348): "CDE", rng(351, 356): "CDEF", rng(359, 363): "BCDEFGHIJKLMN"},
    region_skip_cols={rng(5, 8): "GH", rng(11, 18): "FG", rng(21, 24): "GH", rng(27, 29): "FG", rng(30, 32): "GH",
                      rng(35, 42): "FG"})

_PF_COLS = {"C": ("pf_index", "", {}), "D": ("pf_time_mult", "x", {}), "E": ("pf_price_in", "$/M", {}),
            "F": ("pf_price_cache", "$/M", {}), "G": ("pf_price_out", "$/M", {}),
            **{c: ("pf_mix", "$/M", {"tier": t}) for c, t in zip("HIJK", ["Luna", "Sol", "Astra", "Terra"])},
            **{c: ("pf_ok", "$/M", {"tier": t}) for c, t in zip("LMNO", ["Luna", "Sol", "Astra", "Terra"])},
            **{c: ("pf_cn_ok", "$/M", {"tier": t}) for c, t in zip("PQRS", ["Luna", "Sol", "Astra", "Terra"])}}
PF_NAMES = {24: "pf_oai_mix", 25: "pf_front_mix", 26: "pf_front_model", 27: "pf_front_in", 28: "pf_front_cache",
            29: "pf_front_out", 31: "pf_cn_min_mix", 32: "pf_cn_min_model", 33: "pf_cn_vs_oai", 34: "pf_cn_count",
            35: "pf_thr_row", 37: "pf_h_cap", 38: "pf_cap_mult", 41: "b4_effin", 42: "b4_effcache",
            43: "pf_eff_think", 44: "b4_effout", 45: "b4_effref", 46: "b4_frontref"}
PRICE_FRONTIER = dict(
    sheet="Price_Frontier", names=PF_NAMES,
    sections=[dict(table=dict(dim="mkt", rows=list(rng(6, 19)) + list(rng(50, 53)), cols=_PF_COLS, label_cols="AB",
                              key_from=("Cap_In", "A")), tag=None, note=None, meta=["T"]),
              dict(rows=[r for r in PF_NAMES], layout="tier", tag=None, note=None, meta=["T"])],
    headers=[f"{c}{r}" for r in (5, 49) for c in "CDEFGHIJKLMNOPQRS"] + [f"{c}22" for c in "CDEF"],
    region_cols={rng(5, 19): "ABCDEFGHIJKLMNOPQRS", rng(22, 46): "CDEF", rng(49, 53): "ABCDEFGHIJKLMNOPQRS"})

PAGES = {"nonnv_v22": NONNV, "workload": WORKLOAD, "alloc_in": ALLOC_IN, "cap_in": CAP_IN,
         "price_frontier": PRICE_FRONTIER}


class Freeze(Exception):
    def __init__(self, why, sheets=()):
        super().__init__(why)
        self.why, self.sheets = why, set(sheets)


# ================================================================ 翻譯器（段 2A 的 Translator 加上範圍函式）
class Translator2C(Translator):
    def __init__(self, ex):
        super().__init__(ex.r_ref, ex.r_name, ex.r_index)
        self.ex = ex

    def _cells(self, node, ctx):
        """範圍或具名範圍 → [(頁, 欄, 列)]（依列、欄順序）；單格也可。"""
        if node[0] == "name":
            if node[1].startswith("SRC_"):
                return None
            sheet, parts = self.ex.defined(node[1])
        elif node[0] == "ref":
            sheet, parts = split_ref(node[1])
            sheet = sheet or ctx["sheet"]
        else:
            return None
        (_, c1, _, r1) = parts[0]
        (_, c2, _, r2) = parts[-1]
        i1, i2 = column_index_from_string(c1), column_index_from_string(c2)
        return [(sheet, get_column_letter(i), r) for r in range(r1, r2 + 1) for i in range(i1, i2 + 1)]

    def _terms(self, args, ctx, skip_blank=True, used=None):
        """明列每一項。used（選用）：收集用到的格 [(頁, 欄, 列)]；有任何一個參數不是範圍時放入 None。"""
        out = []
        for a in args:
            cells = self._cells(a, ctx)
            if cells is None or len(cells) == 1 and a[0] != "ref" and a[0] != "name":
                out.append(self.emit(a, ctx)[0])
                if used is not None:
                    used.append(None)
                continue
            for sh, c, r in cells:
                if skip_blank and self.ex.blank(sh, c, r):
                    continue
                out.append(self.ex.r_ref(sh, c, r, True, True, ctx))
                if used is not None:
                    used.append((sh, c, r))
        return out

    # ---- 段 2D-1（規格 v0.4）：整段範圍剛好是「同一個名稱沿一個維度的全部鍵」→ 改寫成沿維度彙總的一行
    def _hit(self, sh, c, r):
        h = self.ex.asg.get((sh, f"{c}{r}"))
        if h is not None:
            if h["kind"] not in ("in", "fx", "frozen") or not h["name"]:
                return None
            return h["module"], h["name"], dict(h["coords"])
        e = self.ex.ext.get((sh, f"{c}{r}"))
        if e is None:
            return None
        mod, name, coords, _ = e
        nd = self.ex.ext_dims(mod, name)
        return mod, name, {d: k for d, k in coords.items() if d in nd}

    def _over(self, cells, ctx):
        """cells 依序剛好是同一名稱沿某一維度的全部鍵（其餘維度相同）→ (x 的文字, 維度)；否則 None（照舊明列）。
        順序須與維度鍵的次序相同，這樣 sum_over 的相加順序與明列相同，結果逐位元不變。"""
        if not cells or any(x is None for x in cells):
            return None
        hits = [self._hit(*x) for x in cells]
        if len(hits) < 2 or any(h is None for h in hits) or len({(h[0], h[1]) for h in hits}) != 1:
            return None
        dims = set(hits[0][2])
        if any(set(h[2]) != dims for h in hits):
            return None
        vary = [d for d in sorted(dims) if len({h[2][d] for h in hits}) > 1]
        if len(vary) != 1 or [h[2][vary[0]] for h in hits] != list(self.ex.dim_keys.get(vary[0], [])):
            return None
        fixed = {k: v for k, v in hits[0][2].items() if k != vary[0]}
        return self.ex._name_text(dict(module=hits[0][0], name=hits[0][1], coords=fixed), ctx), vary[0]

    def emit(self, n, ctx):
        if n[0] == "ref":
            sheet, parts = split_ref(n[1])
            if len(parts) == 1:
                _, c, _, r = parts[0]
                if self.ex.blank(sheet or ctx["sheet"], c, r):
                    return "0", 9
        # 段 2D-1：COUNTIF(範圍甲, 條件) + COUNTIF(範圍乙, 同一條件)，兩段合起來剛好是一個維度的全部鍵 → 一行 sum_over
        if n[0] == "bin" and n[1] == "+" and all(x[0] == "call" and x[1] == "COUNTIF" and len(x[2]) == 2
                                                 for x in (n[2], n[3])) and n[2][2][1] == n[3][2][1]:
            merged = self._countif([n[2][2][0], n[3][2][0]], n[2][2][1], ctx, over_only=True)
            if merged:
                return merged, 9
        return super().emit(n, ctx)

    def _countif(self, ranges, crit, ctx, over_only=False):
        m = re.fullmatch(r'"(<=|>=|<>|<|>|=)?([-+0-9.Ee]+)"', crit[1]) if crit[0] == "str" else None
        if not m:
            raise Untranslatable("COUNTIF 只支援「比較 數值」的條件")
        op = {"=": "==", "<>": "!=", None: "=="}.get(m.group(1), m.group(1))
        used = []
        t = self._terms(ranges, ctx, used=used)
        ov = self._over(used, ctx)
        if ov:
            return f"sum_over(where(isnum({ov[0]}), where({ov[0]} {op} {m.group(2)}, 1, 0), 0), {ov[1]})"
        if over_only:
            return None
        return "(" + " + ".join(f"where(isnum({x}), where({x} {op} {m.group(2)}, 1, 0), 0)" for x in t) + ")"

    def call(self, f, args, ctx):
        e = lambda a: self.emit(a, ctx)[0]  # noqa: E731
        if f in ("ISNUMBER", "ISTEXT") and args[0][0] == "ref":
            sheet, parts = split_ref(args[0][1])
            if len(parts) == 1 and self.ex.blank(sheet or ctx["sheet"], parts[0][1], parts[0][3]):
                return 'isnum("")'
        if f == "ISTEXT":
            return f"not(isnum({e(args[0])}))"
        if f in ("ABS", "NOT"):
            return f"{f.lower()}({e(args[0])})"
        if f == "LN":
            return f"ln({e(args[0])})"
        if f == "SUM":
            used = []
            t = self._terms(args, ctx, used=used)
            ov = self._over(used, ctx)
            if ov:
                return f"sum_over({ov[0]}, {ov[1]})"
            return "(" + " + ".join(t) + ")" if t else "0"
        if f in ("MIN", "MAX"):
            used = []
            t = self._terms(args, ctx, used=used)
            ov = self._over(used, ctx)
            if ov:
                return f"{f.lower()}_over({ov[0]}, {ov[1]})"
            return f"{f.lower()}({', '.join(t)})"
        if f == "COUNT":
            used = []
            t = self._terms(args, ctx, used=used)
            ov = self._over(used, ctx)
            if ov:
                return f"sum_over(where(isnum({ov[0]}), 1, 0), {ov[1]})"
            return "(" + " + ".join(f"where(isnum({x}), 1, 0)" for x in t) + ")" if t else "0"
        if f == "COUNTIF":
            return self._countif([args[0]], args[1], ctx)
        if f == "SUMPRODUCT":
            useds = [[] for _ in args]
            lists = [self._terms([a], ctx, skip_blank=False, used=u) for a, u in zip(args, useds)]
            if len({len(x) for x in lists}) != 1 or any(a[0] not in ("ref", "name") for a in args):
                raise Untranslatable("SUMPRODUCT 只支援等長的範圍")
            ovs = [self._over(u, ctx) for u in useds]
            if all(ovs) and len({o[1] for o in ovs}) == 1:
                return f"sum_over({' * '.join(o[0] for o in ovs)}, {ovs[0][1]})"
            return "(" + " + ".join(" * ".join(f"{x}" for x in grp) for grp in zip(*lists)) + ")"
        if f == "EXP":
            a = args[0]
            if a[0] == "call" and a[1] == "LN":
                return e(a[2][0])
            if a[0] == "bin" and a[1] == "*":
                for x, y in ((a[2], a[3]), (a[3], a[2])):
                    if x[0] == "call" and x[1] == "LN":
                        return f"({e(x[2][0])}) ^ ({e(y)})"
            return f"exp({e(a)})"   # 段 2D-1（規格 v0.4）：其餘寫法直接用 exp()
        if f == "IFERROR":
            a = args[0]
            if a[0] == "call" and a[1] == "INDEX" and len(a[2]) == 2 and a[2][1][0] == "call" and a[2][1][1] == "MATCH":
                return self.index_match(a[2][0], a[2][1][2], ctx, fallback=e(args[1]))
            raise Untranslatable("IFERROR 只支援 IFERROR(INDEX(…, MATCH(…)), 替代)")
        if f == "INDEX" and len(args) == 2 and args[1][0] == "call" and args[1][1] == "MATCH":
            return self.index_match(args[0], args[1][2], ctx, fallback='"#N/A"')
        return super().call(f, args, ctx)

    def index_match(self, rng_node, margs, ctx, fallback):
        if len(margs) != 3 or margs[2] != ("num", "0"):
            raise Untranslatable("MATCH 只支援完全相符（第 3 參數 0）")
        out = self._cells(rng_node, ctx)
        key = self._cells(margs[1], ctx)
        if out is None or key is None or len(out) != len(key):
            raise Untranslatable("INDEX／MATCH 的兩個範圍須等長")
        v = self.emit(margs[0], ctx)[0]
        s = fallback
        for (osh, oc, orow), (ksh, kc, kr) in reversed(list(zip(out, key))):
            kx = self.ex.r_ref(ksh, kc, kr, True, True, ctx)
            ox = self.ex.r_ref(osh, oc, orow, True, True, ctx)
            s = f"where({kx} == {v}, {ox}, {s})"
        return s


# ================================================================ 抽取
class Ex:
    def __init__(self, wb_path):
        self.wb = Workbook(wb_path)
        self.wbf, self.wbv = self.wb.wf, self.wb.wv
        self.dn = self.wbf.defined_names
        self.ext = {k: v for k, v in text_index(self.wb).items() if v[0] != "src" and v[0] not in ORDER}   # 已搬家的頁（本段五頁除外：由本檔決定）
        self.asg = {}        # (sheet, cell) -> dict(module, name, coords, kind)
        self.mods = []       # 已處理（含本輪）的模組，依順序
        self.cur = None
        self.deps = None     # 記錄本段頁上的依賴
        self.tr = Translator2C(self)
        self.operands = {}

    # ------------------------------------------------------------ 基本
    def ext_dims(self, mod, name):
        """已搬模組名稱的維度（對照表的格可能帶有名稱本身沒有的維度，例如純量在每一欄重複）。"""
        if not hasattr(self, "_extm"):
            self._extm = {}
        if mod not in self._extm:
            from calc import load
            self._extm[mod] = load(mod, REPO)
        return set(self._extm[mod].dims_of(name))

    def blank(self, sheet, c, r):
        return self.wbf[sheet][f"{c}{r}"].value is None

    def defined(self, n):
        d = self.dn.get(n)
        if d is None:
            raise Untranslatable(f"找不到具名範圍 {n}")
        return split_ref(d.attr_text)

    def fv(self, sheet, cell):
        return self.wbf[sheet][cell].value, self.wbv[sheet][cell].value

    # ------------------------------------------------------------ 參照解析
    def r_ref(self, sheet, col, row, ac, ar, ctx, _depth=0):
        cell = f"{col}{row}"
        hit = self.asg.get((sheet, cell))
        if hit is not None:
            if ORDER.index(hit["module"]) > ORDER.index(ctx["module"]):
                raise Freeze(f"讀本段順序在後的模組 {hit['module']}（{sheet}!{cell}）", [sheet])
            if self.deps is not None:
                self.deps.add((sheet, cell))
            if hit["kind"] in ("text", "label"):
                return '"' + str(self.wbv[sheet][cell].value).replace('"', "'") + '"'
            if hit["kind"] in ("frozen_text", "skip"):
                raise Freeze(f"讀到不能凍結為數值的格 {sheet}!{cell}", [sheet])
            return self._name_text(hit, ctx)
        e = self.ext.get((sheet, cell))
        if e is not None:
            mod, name, coords, _ = e
            nd = self.ext_dims(mod, name)
            coords = {d: k for d, k in coords.items() if d in nd}
            return self._name_text(dict(module=mod, name=name, coords=coords), ctx)
        if self.wbf[sheet][cell].value is None:
            return "0"
        if sheet in FACE and _depth == 0:
            res = resolve(self.wb, sheet, column_index_from_string(col), row)
            if res["cls"] == "forward" and res["final"]:
                fs, fc, fr = res["final"]
                try:
                    return self.r_ref(fs, get_column_letter(fc), fr, True, True, ctx, _depth=1)
                except Freeze as z:
                    raise Freeze(f"{sheet}!{cell} 轉接到 {fs}!{get_column_letter(fc)}{fr}：{z.why}", z.sheets | {sheet})
            raise Freeze(f"{sheet}!{cell} 在 {sheet} 頁上另有運算（未搬）", [sheet])
        raise Freeze(f"讀尚未搬家的頁 {sheet}（{cell}）", [sheet])

    def _name_text(self, hit, ctx):
        same = hit["module"] == ctx["module"]
        pre = "" if same else hit["module"] + "."
        sel = [f"{d}={k}" for d, k in hit["coords"].items() if ctx["coords"].get(d) != k]
        return pre + hit["name"] + (f"[{', '.join(sel)}]" if sel else "")

    def r_name(self, n, ctx):
        if n.startswith("SRC_"):
            return self.src_operand(n, ctx)
        sheet, parts = self.defined(n)
        if len(parts) != 1:
            raise Untranslatable(f"具名範圍 {n} 是範圍")
        _, c, _, r = parts[0]
        return self.r_ref(sheet, c, r, True, True, ctx)

    def r_index(self, rngn, ixnode, emit, ctx):
        cells = self.tr._cells(rngn, ctx)
        if cells is None:
            raise Untranslatable("INDEX 第一個參數須為範圍")
        if ixnode[0] == "num":
            sh, c, r = cells[int(float(ixnode[1])) - 1]
            return self.r_ref(sh, c, r, True, True, ctx)
        ix = emit(ixnode)
        s = self.r_ref(*cells[-1], True, True, ctx)
        for i in range(len(cells) - 1, 0, -1):
            s = f"where({ix} == {i}, {self.r_ref(*cells[i - 1], True, True, ctx)}, {s})"
        return s

    # ------------------------------------------------------------ SRC（同段 2A）
    def src_info(self, sid):
        sheet, parts = self.defined(sid)
        _, c, _, r = parts[0]
        ws = self.wbf[sheet]
        g = lambda col: ws[f"{col}{r}"].value  # noqa: E731
        v = num(self.wbv[sheet][f"{c}{r}"].value)
        lo = hi = ""
        if c == "C":
            lo = "" if g("D") in (None, "", "—") else repr(num(g("D")))
            hi = "" if g("E") in (None, "", "—") else repr(num(g("E")))
        return sheet, f"{c}{r}", v, g, lo, hi

    def src_operand(self, sid, ctx):
        name = f"{PREFIX[ctx['module']]}_{sid.lower()}"
        if name not in self.operands:
            sheet, addr, v, g, lo, hi = self.src_info(sid)
            tag = src_tag(g("L"), g("K"))
            note = (f"{sid}（{clean(g('B'))}）為 {ctx['sheet']} 頁算式的運算元；SRC 來源等級 {g('K')}、立場 {g('L')}、"
                    f"狀態 {g('O')}；tag 由 SRC 立場／等級機械對應（規格 8.3，待 Project 確認）")
            if not tag:
                note += "；此等級無對應，tag 留空"
            self.operands[name] = dict(name=name, coords={}, value=repr(v), unit=clean(g("F")), tag=tag,
                                       low=lo, high=hi,
                                       source=f"{sid}（SRC 表 {VER} 活頁簿 {sheet}!{addr}）：{clean(g('J'))}",
                                       date=clean(g("I")), note_zh=note)
        return name

    # ------------------------------------------------------------ 位址表 → 每格
    def dn_by_cell(self, sheet):
        out = {}
        for n, d in self.dn.items():
            t = d.attr_text or ""
            m = re.match(rf"^'?{sheet}'?!\$?([A-Z]+)\$?(\d+)(?::\$?([A-Z]+)\$?(\d+))?$", t)
            if not m:
                continue
            c1, r1 = m.group(1), int(m.group(2))
            c2, r2 = m.group(3) or c1, int(m.group(4) or r1)
            if r1 != r2:
                continue
            for i in range(column_index_from_string(c1), column_index_from_string(c2) + 1):
                out.setdefault(f"{get_column_letter(i)}{r1}", []).append(n)
        return out

    def row_name(self, mod, spec, r, layout, dnc, used):
        if r in spec.get("names", {}):
            return spec["names"][r]
        for c, suf, _ in layout:
            for n in sorted(dnc.get(f"{c}{r}", []), key=len):
                base = re.sub(r"_(Lo|Hi|lo|hi)$", "", n).lower()
                if re.match(r"^[a-z][a-z0-9_]*$", base) and base not in used:
                    return base
        return f"{PREFIX[mod]}_r{r}"

    def assign(self, mod):
        spec = PAGES[mod]
        sheet = spec["sheet"]
        ws = self.wbf[sheet]
        dnc = self.dn_by_cell(sheet)
        out, used, dims_add = [], set(), []
        for sec in spec["sections"]:
            if "table" in sec:
                t = sec["table"]
                if "keys" in t:
                    keys = t["keys"]
                else:
                    src_sheet, src_col = t.get("key_from", (sheet, "A"))
                    keys = []
                    for r in t["rows"]:
                        lab = self.wbv[sheet][f"A{r}"].value
                        keys.append((r, mkt_key(lab)))
                for r, k in keys:
                    for c, spec_c in t["cols"].items():
                        if isinstance(spec_c, str):
                            name, unit, co = spec_c, t.get("unit", ""), {}
                        elif len(spec_c) == 2:
                            (name, unit), co = spec_c, {}
                        else:
                            name, unit, co = spec_c
                        if ws[f"{c}{r}"].value is not None:
                            out.append((f"{c}{r}", name, {t["dim"]: k, **co}, unit, sec))
                    for c in t.get("text_cols", ""):
                        if ws[f"{c}{r}"].value is not None:
                            out.append((f"{c}{r}", None, {t["dim"]: k}, "text", sec))
                    for c in t.get("label_cols", ""):
                        if ws[f"{c}{r}"].value is not None:
                            out.append((f"{c}{r}", None, {t["dim"]: k}, "label", sec))
                continue
            lay = LAYOUT[sec["layout"]] if isinstance(sec["layout"], str) else sec["layout"]
            for r in sec["rows"]:
                cells = [(c, suf, co) for c, suf, co in lay if ws[f"{c}{r}"].value is not None]
                if not cells:
                    continue
                base = self.row_name(mod, spec, r, lay, dnc, used)
                used.add(base)
                unit = clean(ws[f"B{r}"].value)
                for c, suf, co in cells:
                    out.append((f"{c}{r}", base + suf, dict(co), unit, sec))
        return out

    # ------------------------------------------------------------ 一頁
    def module(self, mod):
        spec = PAGES[mod]
        sheet = spec["sheet"]
        wsf = self.wbf[sheet]
        self.cur = mod
        cells = self.assign(mod)
        info = {}
        for cell, name, co, unit, sec in cells:
            f = wsf[cell].value
            if name is None:
                kind = unit   # text／label
            elif isinstance(f, str) and f.startswith("="):
                kind = "fx"
            elif isinstance(f, str):
                kind = "text"
            else:
                kind = "in"
            info[cell] = dict(module=mod, name=name, coords=co, unit=unit if name else "", kind=kind, sec=sec)
            self.asg[(sheet, cell)] = info[cell]
        # 第 1 輪：每格公式試翻，記錄本段頁上的依賴與直接凍結原因
        direct, deps = {}, {}
        for cell, i in info.items():
            if i["kind"] != "fx":
                continue
            if re.match(r"^=SRC_[A-Z]+_\d+(?:_[A-Za-z]+)?$", wsf[cell].value):
                i["kind"] = "in"
                continue
            self.deps = set()
            try:
                self.tr.translate(wsf[cell].value, self._ctx(mod, sheet, i))
            except Freeze as z:
                direct[cell] = (z.why, z.sheets)
            except Untranslatable as z:
                direct[cell] = (f"計算器表達不了：{z}", set())
            deps[cell] = self.deps
            self.deps = None
        # 遞移：讀到已凍結的格 → 凍結；原因（碰到的頁）一併傳遞
        frozen = dict(direct)
        changed = True
        while changed:
            changed = False
            for cell, ds in deps.items():
                for (sh, c) in sorted(ds):
                    if sh != sheet or c not in frozen or cell in frozen:
                        continue
                    frozen[cell] = (f"讀到凍結格 {c}（{frozen[c][0][:60]}）", set(frozen[c][1]))
                    changed = True
            for cell in list(frozen):
                for (sh, c) in sorted(deps.get(cell, ())):
                    if sh == sheet and c in frozen and not frozen[c][1] <= frozen[cell][1]:
                        frozen[cell] = (frozen[cell][0], frozen[cell][1] | frozen[c][1])
                        changed = True
        for cell, (why, sheets) in frozen.items():
            v = self.wbv[sheet][cell].value
            info[cell]["kind"] = "frozen" if isinstance(v, (int, float)) and not isinstance(v, bool) else "frozen_text"
            info[cell]["why"], info[cell]["sheets"] = why, sheets
        # 分拆：名稱的格沒有涵蓋維度全部鍵、含文字或不能凍結的格、或格之間互相引用 → 每格一個純量名稱
        groups = {}
        for cell, i in info.items():
            if i["name"]:
                groups.setdefault(i["name"], []).append(cell)
        self.split = set()
        for name, cs in groups.items():
            dims = sorted({d for c in cs for d in info[c]["coords"]})
            need = 1
            for d in dims:
                need *= len({info[c]["coords"][d] for c in cs})
            kinds = {info[c]["kind"] for c in cs}
            selfref = any((sheet, c2) in deps.get(c, ()) and info[c2]["name"] == name for c in cs for c2 in cs)
            if dims and (len(cs) != need or kinds & {"text", "frozen_text"} or selfref or
                         self._full_keys(dims, cs, info) is False):
                self.split.add(name)
                for c in cs:
                    i = info[c]
                    i["name"] = f"{name}_{'_'.join(i['coords'][d].lower() for d in dims)}"
                    i["coords"] = {}
        # 第 2 輪：正式翻譯
        for cell, i in info.items():
            if i["kind"] == "fx":
                i["expr"] = self.tr.translate(wsf[cell].value, self._ctx(mod, sheet, i))
        return self.build(mod, info)

    def _full_keys(self, dims, cs, info):
        allk = self.dim_keys
        for d in dims:
            ks = {info[c]["coords"][d] for c in cs}
            if d in allk and set(allk[d]) != ks:
                return False
        return True

    @staticmethod
    def _ctx(mod, sheet, i):
        return dict(module=mod, sheet=sheet, coords=i["coords"], orient={})

    # ------------------------------------------------------------ 輸入、橋接、算式
    def meta(self, sheet, cell, i, value):
        sec = i["sec"]
        row = int(re.sub(r"[A-Z]", "", cell))
        col = re.sub(r"\d", "", cell)
        tcol, ncol = sec.get("tag"), sec.get("note")
        if row in sec.get("tag_alt", {}):
            tcol, ncol = sec["tag_alt"][row]
        ws, vs = self.wbf[sheet], self.wbv[sheet]
        ttext = ws[f"{tcol}{row}"].value if tcol else None
        ntext = ws[f"{ncol}{row}"].value if ncol and ncol != tcol else None
        tag = tag_from_text(ttext) if ttext else ""
        texts = [clean(x) for x in (ttext, ntext) if x]
        for mc in sec.get("meta", []):
            if ws[f"{mc}{row}"].value is not None and not str(ws[f"{mc}{row}"].value).startswith("="):
                texts.append(f"{mc} 欄：{clean(ws[f'{mc}{row}'].value)}")
        notes, lo, hi = [], "", ""
        lohi = None
        if "table" in sec and "lohi" in sec["table"] and col in sec["table"]["lohi"]:
            lohi = sec["table"]["lohi"][col]
        elif sec.get("layout") == "lh" and col == "C":
            lohi = ("D", "E")
        if lohi:
            a, b = vs[f"{lohi[0]}{row}"].value, vs[f"{lohi[1]}{row}"].value
            if all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (a, b)):
                lo, hi = repr(float(a)), repr(float(b))
                notes.append(f"low／high 取自同列 {lohi[0]}、{lohi[1]} 欄")
        if not lo:
            rg = range_from_text(ntext or ttext, value) if (ntext or ttext) else None
            if rg:
                lo, hi = repr(rg[0]), repr(rg[1])
                notes.append("low／high 取自活頁簿說明欄文字「區間…」")
        if not tag:
            notes.insert(0, f"活頁簿標記欄為「{clean(ttext)[:40]}」，無法對應到單一標記，tag 留空" if ttext
                         else "活頁簿此列沒有標記欄，tag 留空")
        if tag in ("Analogy", "Assumed") and not (lo and hi):
            notes.append("區間待補")
        return tag, "｜".join(texts), lo, hi, notes

    def input_row(self, sheet, cell, i, name, coords, via=""):
        f, v = self.fv(sheet, cell)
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
            if via:
                note += "；" + via
            return dict(name=name, coords=coords, value=repr(num(v)), unit=i["unit"], tag=tag, low=lo, high=hi,
                        source=f"{sid}（{ref}；SRC 表 {ss}!{sa}）：{clean(g('J'))}", date=clean(g("I")), note_zh=note)
        tag, text, lo, hi, notes = self.meta(sheet, cell, i, num(v))
        if via:
            notes.append(via)
        return dict(name=name, coords=coords, value=repr(num(v)), unit=i["unit"], tag=tag, low=lo, high=hi,
                    source=ref + (f"；來源欄：{text}" if text else ""), date="", note_zh="；".join(notes))

    def bridge_row(self, sheet, cell, i, name, coords):
        f, v = self.fv(sheet, cell)
        wait = "、".join(sorted(s for s in i["sheets"] if s not in SHEET.values())) or "計算器支援"
        return dict(name=name, coords=coords, value=repr(num(v)), unit=i["unit"], tag="Derived", low="", high="",
                    source=f"{VER} 活頁簿 {sheet}!{cell}", date=TODAY,
                    note_zh=f"過渡期凍結（{i['why']}）；待 {wait} 搬家後改成算式；活頁簿算式 {f}")

    def build(self, mod, info):
        sheet = SHEET[mod]
        wsf = self.wbf[sheet]
        groups = {}
        for cell, i in info.items():
            if i["name"]:
                groups.setdefault(i["name"], []).append(cell)
        inputs, formulas, bridges = [], [], []
        for name, cs in groups.items():
            i0 = info[cs[0]]
            dims = sorted({d for c in cs for d in info[c]["coords"]})
            kinds = {info[c]["kind"] for c in cs}
            label = clean(wsf[f"A{re.sub('[A-Z]', '', cs[0])}"].value)
            base_note = f"{VER} {sheet} {cs[0]}" + (f"（{label[:60]}）" if label and not label.startswith("=") else "")
            if kinds <= {"text", "frozen_text"}:
                continue
            if kinds == {"in"}:
                for c in cs:
                    inputs.append(self.input_row(sheet, c, info[c], name, info[c]["coords"]))
                continue
            if kinds == {"frozen"}:
                for c in cs:
                    bridges.append(self.bridge_row(sheet, c, info[c], name, info[c]["coords"]))
                continue
            exprs = {info[c]["expr"] for c in cs if info[c]["kind"] == "fx"}
            f0 = next(wsf[c].value for c in cs if info[c]["kind"] in ("fx", "frozen"))
            if kinds == {"fx"} and len(exprs) == 1:
                formulas.append(dict(name=name, dims=",".join(dims), expr=exprs.pop(), unit=i0["unit"],
                                     note_zh=f"{base_note}；原算式：{f0}"))
                continue
            assert len(dims) >= 1, (name, cs, kinds)
            parts = []
            for c in cs:
                i = info[c]
                key = tuple(i["coords"][d] for d in dims)
                sname = f"{name}_{'_'.join(k.lower() for k in key)}"
                if i["kind"] == "fx":
                    parts.append((key, i["expr"]))
                elif i["kind"] == "in":
                    inputs.append(self.input_row(sheet, c, i, sname, {},
                                                 via=f"混合列：{name} 為算式，本格在活頁簿為常數，以純量輸入 {sname} 表示"))
                    parts.append((key, sname))
                else:
                    bridges.append(self.bridge_row(sheet, c, i, sname, {}))
                    parts.append((key, sname))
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
                conds = []
                for key in keys:
                    cc = [f'{d} == "{k}"' for d, k in zip(dims, key)]
                    conds.append(cc[0] if len(cc) == 1 else "and(" + ", ".join(cc) + ")")
                cond = conds[0] if len(conds) == 1 else "or(" + ", ".join(conds) + ")"
                s = f"where({cond}, {x}, {s})"
            formulas.append(dict(name=name, dims=",".join(dims), expr=s, unit=i0["unit"],
                                 note_zh=f"{base_note}；各格算式不同、部分為常數或凍結，依 {'、'.join(dims)} 選擇；"
                                         f"原算式（首格）：{f0}"))
        # 文字常數格寫進同列名稱的說明（供逐字比對）
        textnote = {}
        for cell, i in info.items():
            if i["kind"] == "text" and i["name"]:
                row = re.sub("[A-Z]", "", cell)
                textnote.setdefault(row, []).append(f"{cell} 為文字「{clean(wsf[cell].value)}」")
        for coll in (inputs, formulas, bridges):
            for r in coll:
                src_cells = [c for c, i in info.items() if i["name"] == r["name"] or
                             (i["name"] and r["name"].startswith(i["name"] + "_") and not i["coords"])]
                rows = {re.sub("[A-Z]", "", c) for c in src_cells}
                extra = [t for row in sorted(rows) for t in textnote.pop(row, [])]
                if extra:
                    r["note_zh"] = (r["note_zh"] + "；" if r["note_zh"] else "") + "同列" + "；".join(extra)
        for row, ts in textnote.items():   # 該列沒有任何數值名稱 → 放進第一個輸入的說明之外的檔尾說明列
            self.orphan_text.setdefault(mod, []).extend(ts)
        inputs += [v for k, v in self.operands.items() if k.startswith(PREFIX[mod] + "_src_")]
        return inputs, formulas, bridges, info

    # ------------------------------------------------------------ 對照
    def cellmap_rows(self, mod, info):
        spec = PAGES[mod]
        sheet = spec["sheet"]
        out = []
        for cell, i in info.items():
            k = i["kind"]
            co = ";".join(f"{d}={v}" for d, v in i["coords"].items())
            if k in ("in", "fx"):
                out.append((mod, sheet, cell, i["name"], co, "ok", ""))
            elif k == "frozen":
                tagb = "B" if "Alloc" in i["sheets"] else "frozen"
                out.append((mod, sheet, cell, i["name"], co, "bridge", f"{tagb}｜{i['why']}"))
            elif k == "frozen_text":
                out.append((mod, sheet, cell, "", co, "untranslated",
                            f"{'B' if 'Alloc' in i['sheets'] else 'frozen'}｜文字結果不能凍結為數值輸入｜{i['why']}"))
            elif k == "text" and i["name"]:
                out.append((mod, sheet, cell, "", "", "text", "meta"))
            elif k in ("text", "label"):
                d, key = next(iter(i["coords"].items()))
                out.append((mod, sheet, cell, "", "", k, f"dims:{d}:{key}"))
        for cell, (d, k) in spec.get("labels", {}).items():
            out.append((mod, sheet, cell, "", "", "label", f"dims:{d}:{k}"))
        for cell in spec.get("headers", []):
            if self.wbf[sheet][cell].value is not None:
                out.append((mod, sheet, cell, "", "", "text", "header"))
        mapped = {r[2] for r in out}
        for row in self.wbf[sheet].iter_rows():   # 其餘公式格（說明欄的顯示文字等）
            for c in row:
                if isinstance(c.value, str) and c.value.startswith("=") and c.coordinate not in mapped:
                    out.append((mod, sheet, c.coordinate, "", "", "untranslated",
                                "說明欄或標籤欄的顯示用文字公式（只供人讀；多用 TEXT() 格式化數字）"))
        return out

    def names(self, mod, info):
        sheet = SHEET[mod]
        bycell = {c: i for c, i in info.items() if i["kind"] in ("in", "fx", "frozen")}
        out = []
        for dname, d in sorted(self.dn.items()):
            t = d.attr_text or ""
            m = re.match(rf"^'?{sheet}'?!\$?([A-Z]+)\$?(\d+)(?::\$?([A-Z]+)\$?(\d+))?$", t)
            if not m:
                continue
            c1, r1 = m.group(1), int(m.group(2))
            c2, r2 = m.group(3) or c1, int(m.group(4) or r1)
            addrs = [f"{get_column_letter(i)}{r}" for r in range(r1, r2 + 1)
                     for i in range(column_index_from_string(c1), column_index_from_string(c2) + 1)]
            hits = [bycell[a] for a in addrs if a in bycell]
            nm = sorted({h["name"] for h in hits})
            if len(nm) != 1:
                out.append([dname, "", "", f"{t}；未對應（範圍內對應到的名稱：{'、'.join(nm) or '無'}）"])
                continue
            common = None
            for h in hits:
                items = set(h["coords"].items())
                common = items if common is None else common & items
            note = f"{t}（{len(addrs)} 格；對應到 {len(hits)} 格）"
            if any(h["kind"] == "frozen" for h in hits):
                note += "；含凍結格（橋接）"
            out.append([dname, nm[0], ",".join(f"{k}={v}" for k, v in sorted(common or set())), note])
        return out


# ================================================================ 維度
def dims_rows(ex, mod):
    wv = ex.wbv
    out = []
    if mod == "nonnv_v22":
        ws = wv["NonNV"]
        for i, (r, k) in enumerate(NNV_KEYS, 1):
            out.append(("nnv", k, i, clean(ws[f"A{r}"].value),
                        f"v22.6 NonNV 第 {r} 列（非 NVIDIA 候選）｜標記：{clean(ws[f'K{r}'].value)}｜{clean(ws[f'L{r}'].value)}"
                        f"｜{clean(ws[f'M{r}'].value)}"))
    elif mod == "alloc_in":
        ws = wv["Alloc_In"]
        for i, (r, k) in enumerate(RQT_KEYS, 1):
            out.append(("rqt", k, i, clean(ws[f"A{r}"].value), f"v22.6 Alloc_In 第 {r} 列（κ 推導表的請求類型）"))
    elif mod == "cap_in":
        ws = wv["Cap_In"]
        hdr = {c: clean(ws[f"{c}45"].value) for c in "BCDJKLM"}
        i = 0
        for r in list(rng(46, 59)) + list(rng(360, 363)):
            i += 1
            note = "｜".join(f"{hdr[c]}：{clean(ws[f'{c}{r}'].value)}" for c in "BCDJKLM" if ws[f"{c}{r}"].value is not None)
            out.append(("mkt", mkt_key(ws[f"A{r}"].value), i, clean(ws[f"A{r}"].value),
                        f"v22.6 Cap_In 第 {r} 列（市場價格與能力候選表）｜{note}"))
        for i, (c, k) in enumerate(PERS, 1):
            out.append(("mper", k, i, clean(ws[f"{c}183"].value), f"v22.6 Cap_In H10／K 節的期間欄（{c} 欄）"))
    return out


# ================================================================ 寫檔
DIM_ORDER = ["chip", "tier", "task", "nnv", "rqt", "mkt", "mper"]
FIX = ["value", "unit", "tag", "low", "high", "source", "date", "note_zh"]


def write_inputs(path, rows):
    used = set()
    for r in rows:
        used |= set(r["coords"])
    dims = [d for d in DIM_ORDER if d in used]
    assert used <= set(dims), used
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["name"] + dims + FIX)
        for r in rows:
            w.writerow([r["name"]] + [r["coords"].get(d, "") for d in dims] + [r[k] for k in FIX])


def load_dim_keys():
    out = {}
    with open(os.path.join(REPO, "data", "dims.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            out.setdefault(r["dim"], []).append(r["key"])
    return out


def main(argv):
    wb = argv[0] if argv and argv[0].endswith(".xlsx") else DEFAULT_WB
    want = [a for a in argv if not a.endswith(".xlsx")] or ORDER
    ex = Ex(wb)
    ex.orphan_text = {}
    allmap = []
    for mod in ORDER:
        n = append_rows(os.path.join(REPO, "data", "dims.csv"), dims_rows(ex, mod), lambda r: (r[0], r[1]))
        ex.dim_keys = load_dim_keys()
        inputs, formulas, bridges, info = ex.module(mod)   # 所有模組都要處理（後面的頁讀前面的頁）
        cm = ex.cellmap_rows(mod, info)
        allmap += cm
        if mod not in want:
            continue
        write_inputs(os.path.join(REPO, "data", "inputs", f"{mod}.csv"), inputs)
        write_formulas(os.path.join(REPO, "data", "formulas", f"{mod}.csv"), formulas)
        extra = ""
        bpath = os.path.join(REPO, "data", "inputs", f"{mod}_bridge.csv")
        if bridges:
            write_inputs(bpath, bridges)
            extra = f"{mod}_bridge"
        with open(os.path.join(REPO, "data", "names", f"{mod}.csv"), "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(["ext_name", "name", "select", "note_zh"])
            w.writerows(ex.names(mod, info))
            for t in ex.orphan_text.get(mod, []):   # 該列沒有數值名稱的文字常數格
                cell = t.split(" ", 1)[0]
                w.writerow([f"{SHEET[mod]}!{cell}", "", "", f"文字常數（同列沒有數值名稱，原文存於此）：{t}"])
        append_rows(os.path.join(REPO, "data", "modules.csv"), [(mod, "", extra, MOD_NOTE[mod])], lambda r: r[0])
        st = {}
        for r in cm:
            st[r[5]] = st.get(r[5], 0) + 1
        print(f"{mod}: 輸入 {len(inputs)} 列；算式 {len(formulas)} 個；凍結 {len(bridges)} 列；對照 {st}；dims 追加 {n} 列"
              + (f"；文字常數存於 names 檔 {len(ex.orphan_text.get(mod))} 格" if ex.orphan_text.get(mod) else ""))
    with open(CELLMAP, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["module", "sheet", "cell", "name", "coords", "status", "note_zh"])
        w.writerows(allmap)


if __name__ == "__main__":
    main(sys.argv[1:])
