"""從 v22.6 活頁簿抽出 Amortize、Harness 兩頁，寫成文字資料庫（段 2E，搬家用）。

用法：python3 tools/textdb_extract_2e.py [活頁簿路徑]

重用段 2C、段 2D-2 的抽取器（tools/textdb_extract_2c.py 的 Ex、Translator2C；tools/textdb_extract_2d2.py 的 Ex2；
本檔只以子類別擴充，沒有改它們，也沒有改 calc/）：
- 每格公式逐格翻成名稱算式；跨頁引用解析到已搬模組（cap_in、serving、training、fleet_1gw、cache_store、
  price_frontier、har_in、workload；Interface 上單純轉接的格直接接到來源名稱）。
- 版面 → 維度：
  1. Amortize：15 欄（5 世代 × 3 成本情境）→ gen、cost；Luna／Sol／Astra／Terra 四組相同的列折成 tier。
     值與成本情境無關的列（只讀 Fleet_1GW）不帶 cost，多出來的欄是「重複格」（逐格翻譯並確認算式與主格相同）。
  2. Harness：5 欄（任務）→ task；標準／現行／選定檔案三組相同的列折成 hprof；Luna／Sol／Astra／Terra 折成 tier；
     VR200／GB300 兩組折成 hgen（本段新增的兩個維度 hprof、hgen；hgen 以 dims.csv 的對應接到 gen、chip）。
     只有其中幾組才有的列（例：A 節的輪數只有標準與選定檔案）不折，名稱帶 _std／_sel 等字尾。
- 上游值橋接（工作單 C 項）：讀到 Unit_Cost（尚未搬家；由段 2D-1 搬成 unit_cost）的格時，把「上游那一格的值」
  凍結在 data/inputs/<模組>_bridge.csv（tag Derived；note 寫上游格的原算式與「待 X 搬家後改成算式」），
  本頁自己的公式照常翻成算式。上游搬家後把橋接名稱改成跨模組引用即可。
- Interface 上的 IF_ProgCost_Luna／Sol／Astra（研發計畫成本）在 Interface 頁上另有運算（Training 第 120 列 ×
  Unit_Cost 第 8 列 ÷ 1000000），與 Amortize 第 53 列（Terra）自己寫的公式相同。本檔把 Interface 那一格的公式
  就地翻成算式（讀 training 與橋接的 Unit_Cost 第 8 列），四個層級因此是同一條算式；測試另檢查算出的值等於 Interface 該格。
- INDEX(範圍, 索引)：索引只用到版面索引常數（本頁或 Unit_Cost 第 6、7 列），以活頁簿的值直接算出指到哪一格。
- ISNUMBER(INDEX(範圍, 常數)) 指到空白格（Har_In 的成功率覆寫欄，v22.6 全部空白）→ isnum("")（恆為假；同段 2C 對空白格的處理）。

產出：data/inputs、formulas、names/<模組>.csv、data/inputs/<模組>_bridge.csv、tests/calc/textdb_2e_cellmap.csv；
data/dims.csv、data/modules.csv、data/names/_sheet_owner.csv 只在檔尾追加。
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
from textdb_extract_perf import clean  # noqa: E402
from textdb_extract_2a import append_rows, write_formulas  # noqa: E402
from textdb_interface_map import resolve  # noqa: E402
from xl_translate import Untranslatable, split_ref  # noqa: E402
from openpyxl.utils import column_index_from_string, get_column_letter  # noqa: E402

VER, TODAY = c2.VER, c2.TODAY
CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_2e_cellmap.csv")
ORDER = ["amortize", "harness"]
SHEET = {"amortize": "Amortize", "harness": "Harness"}
PREFIX = {"amortize": "am", "harness": "ha"}
MOD_NOTE = {
    "amortize": "v22.6 Amortize 頁搬家（段 2E）：訓練攤提（自下而上、由上而下、下游預設 (c)、(d)）；讀 training、fleet_1gw、"
                "cache_store、cap_in、serving、price_frontier；Unit_Cost 的格（待 unit_cost 模組）凍結在 amortize_bridge",
    "harness": "v22.6 Harness 頁搬家（段 2E）：每成功任務的 token、成本與營收；讀 workload、har_in、cap_in、cache_store、"
               "price_frontier；Unit_Cost 的格（待 unit_cost 模組）凍結在 harness_bridge",
}
OWNER_NOTE = {
    "amortize": "段 2E（Unit_Cost 第 8 列與各層級「經濟、100%」成本列為凍結值，在 amortize_bridge）",
    "harness": "段 2E（Unit_Cost 各層級「經濟、基準利用率」成本列的 VR200、GB300 基準欄為凍結值，在 harness_bridge）",
}
DIM_ORDER = ["gen", "hgen", "cost", "tier", "hprof", "task"]
TIERS = ["Luna", "Sol", "Astra", "Terra"]
PROFS = ["std", "cur", "sel"]
HGENS = ["VR200", "GB300"]            # Harness 頁列出的順序
TASK_COLS = c2.TASKS                  # [("C", "chat"), …]

# 本段新增的維度（鍵、順序、標籤來源格、說明、對應）；標籤在執行時從活頁簿讀出
NEW_DIMS = [
    ("hprof", "std", 1, ("Harness", "A6"), "v22.6 Harness 的 harness 檔案：標準（不採用選定檔案）", ""),
    ("hprof", "cur", 2, ("Harness", "A40"), "v22.6 Harness 的 harness 檔案：現行（依 T12 採用比例 w 在標準與選定檔案之間混合）", ""),
    ("hprof", "sel", 3, ("Harness", "A23"), "v22.6 Harness 的 harness 檔案：選定檔案全採用", ""),
    ("hgen", "VR200", 1, ("Unit_Cost", "M4"), "v22.6 Harness D、E、G、H 節列出的世代（只有 VR200 與 GB300；基準成本情境）", "gen=VR200;chip=VR200"),
    ("hgen", "GB300", 2, ("Unit_Cost", "J4"), "v22.6 Harness D、E、G、H 節列出的世代（只有 VR200 與 GB300；基準成本情境）", "gen=GB300;chip=GB300"),
]

# ---------------------------------------------------------------- Amortize：列 → (名稱, 維度)；寫法同段 2D-2
AM_ROWS = [
    ((10, 19, 29, 53), "am_prog_cost", "gc"), ((11, 20, 30, 54), "am_serve_tok_year", "g"),
    ((12, 21, 31, 55), "am_life_paid_tok", "g"), ((13, 22, 32, 56), "am_amort_bu", "gc"),
    ((14, 23, 33, 57), "am_serve_cost", "gc"), ((15, 24, 34, 58), "am_amort_td", "gc"),
    ((16, 25, 35, 59), "am_td_over_bu", "gc"),
    (26, "am_premium_vs_spread_sol", "gc"), (36, "am_premium_vs_spread_astra", "gc"),
    (60, "am_premium_vs_spread_terra", "gc"),
    (39, "am_td_total_year", "gc"), (40, "am_bu_total_year", "gc"), (41, "am_scale_mult", "gc"),
    (42, "am_paid_rev_year", "gc"),
    ((43, 45, 47, 61), "am_amort_default", "gc"), ((44, 46, 48, 62), "am_amort_rev", "gc"),
    (49, "am_amort_rev_share", "gc"),
]
# Interface 上另有運算、就地翻成算式的名稱（與 Amortize 第 53 列同一條公式）
THROUGH = {"amortize": ["IF_ProgCost_Luna", "IF_ProgCost_Sol", "IF_ProgCost_Astra"]}

# ---------------------------------------------------------------- Harness：列 → (名稱, 固定座標)
_A_NAMES = ["turns", "think_tok", "rho", "chi", "subagents", "hist_keep", "ctx_inc_tok", "in_tok_1agent",
            "cached_tok_1agent", "dec_tok_1agent", "sys_mult"]


def _harness_rows():
    out = []
    for k, n in enumerate(_A_NAMES):                       # A 節：標準 7–17、選定 24–34（現行沒有這些列）
        out.append((7 + k, f"ha_{n}_std", {}))
        out.append((24 + k, f"ha_{n}_sel", {}))
    for k, n in enumerate(["ha_task_fresh_tok", "ha_task_cached_tok", "ha_task_dec_tok"]):
        for base, p in ((18, "std"), (41, "cur"), (35, "sel")):
            out.append((base + k, n, {"hprof": p}))
    out += [(21, "ha_task_tok_std", {}), (38, "ha_task_tok_sel", {}), (45, "ha_task_tok_sel_over_std", {})]
    for k, p in enumerate(PROFS):                          # B 節
        out.append((48 + k, "ha_retain_hr", {"hprof": p}))
        out.append((51 + k, "ha_horizon_mult", {"hprof": p}))
    for ti, t in enumerate(TIERS):                         # C、D、E、F、G、I 節與 J 節（Terra）
        for pi, p in enumerate(PROFS):
            out.append(((165 if t == "Terra" else 56 + 3 * ti) + pi, "ha_succ_p", {"tier": t, "hprof": p}))
            for gi, g in enumerate(HGENS):
                att = (168 + 3 * gi if t == "Terra" else 67 + 9 * gi + 3 * ti) + pi
                suc = (174 + 3 * gi if t == "Terra" else 87 + 9 * gi + 3 * ti) + pi
                out.append((att, "ha_attempt_cost", {"hgen": g, "tier": t, "hprof": p}))
                out.append((suc, "ha_succ_cost", {"hgen": g, "tier": t, "hprof": p}))
        out.append((180 if t == "Terra" else 117 + 3 * ti, "ha_attempt_rev_cur", {"tier": t}))
        out.append((181 if t == "Terra" else 126 + 3 * ti, "ha_succ_rev_cur", {"tier": t}))
        for gi, g in enumerate(HGENS):
            out.append((182 + gi if t == "Terra" else 136 + 3 * gi + ti, "ha_r_sel_over_std", {"hgen": g, "tier": t}))
        out.append((184 if t == "Terra" else 160 + ti, "ha_eff_h50_hr_cur", {"tier": t}))
    for gi, g in enumerate(HGENS):                         # H 節
        out.append((147 + 2 * gi, "ha_front_cost_nofloor", {"hgen": g}))
        out.append((148 + 2 * gi, "ha_front_combo_nofloor", {"hgen": g}))
        out.append((151 + 3 * gi, "ha_front_cost", {"hgen": g}))
        out.append((152 + 3 * gi, "ha_front_combo", {"hgen": g}))
        out.append((153 + 3 * gi, "ha_front_p", {"hgen": g}))
    return sorted(out, key=lambda x: x[0])


HA_ROWS = _harness_rows()
HA_LABEL_ROW = 4

# ---------------------------------------------------------------- 上游未搬的格（Unit_Cost）→ 橋接名稱
UC_BASE = {"Luna": 16, "Sol": 29, "Astra": 42, "Terra": 55}     # 各層級「新鮮 prefill $/M — 經濟、100%」的列
UC_KIND = ["pre", "cache", "dec"]


def _upstream_table():
    up = {("amortize", "Unit_Cost", 8): dict(name="am_uc_gpu_hold_cost_hr")}
    for t, base in UC_BASE.items():
        for k, kind in enumerate(UC_KIND):
            up[("amortize", "Unit_Cost", base + k)] = dict(name=f"am_uc_cost_{kind}_full_util", tier=t)
            up[("harness", "Unit_Cost", base + 3 + k)] = dict(name=f"ha_uc_cost_{kind}_base_util", tier=t)
    for v in up.values():
        v.update(wait="Unit_Cost", how="跨模組引用 unit_cost 的對應名稱")
    return up


UPSTREAM = _upstream_table()


class Translator2E(c2.Translator2C):
    def call(self, f, args, ctx):
        if f == "ISNUMBER" and args[0][0] == "call" and args[0][1] == "INDEX":
            a = args[0][2]
            ixn = a[1] if len(a) == 2 else a[2] if len(a) == 3 and a[1] == ("num", "1") else None
            cells = self._cells(a[0], ctx) if ixn is not None else None
            if cells is not None:
                try:
                    ix = self.ex._static(ixn, ctx)
                except Untranslatable:
                    ix = None
                if ix is not None and ix == int(ix) and 1 <= int(ix) <= len(cells) and self.ex.blank(*cells[int(ix) - 1]):
                    return 'isnum("")'
        return super().call(f, args, ctx)


class Ex3(d2.Ex2):
    def __init__(self, wb_path):
        super().__init__(wb_path)
        self.tr = Translator2E(self)
        self.through = {}      # (頁, 格) → 模組：Interface 上就地翻成算式的格
        for mod, names in THROUGH.items():
            for n in names:
                sh, c1, r1, c2_, r2 = self.wb.names[n]
                for r in range(r1, r2 + 1):
                    for c in range(c1, c2_ + 1):
                        self.through[(sh, f"{get_column_letter(c)}{r}")] = mod
        self.thrcheck = []
        self.rows_of = {}      # 名稱 → 折在一起的列

    # ------------------------------------------------------------ 版面
    def assign(self, mod):
        if mod == "amortize":
            return super().assign(mod)          # 段 2D-2 的 15 欄版面（d2.ROWS／d2.SHEET 已在 main 擴充）
        sheet = SHEET[mod]
        ws = self.wbf[sheet]
        sec = dict(tag=None, note=None, meta=[])
        out = []
        for c, k in TASK_COLS:
            out.append((f"{c}{HA_LABEL_ROW}", None, {"task": k}, "label", sec))
        for r, name, co in HA_ROWS:
            unit = clean(ws[f"B{r}"].value)
            self.rows_of.setdefault(name, []).append(r)
            for c, k in TASK_COLS:
                if ws[f"{c}{r}"].value is not None:
                    out.append((f"{c}{r}", name, {**co, "task": k}, unit, sec))
        return out

    # ------------------------------------------------------------ 參照解析
    def r_ref(self, sheet, col, row, ac, ar, ctx, _depth=0):
        cell = f"{col}{row}"
        if self.through.get((sheet, cell)) == ctx["module"]:
            res = resolve(self.wb, sheet, column_index_from_string(col), row)
            assert res["cls"] == "operation", (sheet, cell, res["cls"])
            got = self.tr.translate(self.wbf[sheet][cell].value, dict(ctx, sheet=sheet))
            assert got.startswith("where(") and got.endswith(")"), got   # 單一函式呼叫，可直接放進外層算式
            self.thrcheck.append((ctx["module"], sheet, cell, dict(ctx["coords"])))
            return got
        return super().r_ref(sheet, col, row, ac, ar, ctx, _depth)

    def _name_text(self, hit, ctx):
        co = ctx["coords"]
        if "hgen" in co and "gen" not in co:     # hgen 以 dims.csv 的對應接到 gen（同鍵）
            ctx = dict(ctx, coords={**co, "gen": co["hgen"]})
        return super()._name_text(hit, ctx)

    def upstream(self, mod, sheet, col, row, up, ctx):
        cc = self.col_coords(sheet, col)
        cell = f"{col}{row}"
        if mod == "harness":
            if cc["cost"] != "Base" or cc["gen"] not in HGENS:
                raise c2.Freeze(f"Harness 讀到 {sheet}!{cell}：不是 VR200／GB300 的基準成本欄", [sheet])
            co = {"hgen": cc["gen"]}
        else:
            co = dict(cc)
        if "tier" in up:
            co["tier"] = up["tier"]
        self._bridge(mod, up["name"], co, sheet, cell, clean(self.wbf[sheet][f"B{row}"].value),
                     f"讀尚未搬家的頁 {sheet}（第 {row} 列：{clean(self.wbf[sheet][f'A{row}'].value)}"
                     + (f"；{up['tier']}" if "tier" in up else "") + "）", up["wait"], up["how"])
        rec = (mod, sheet, cell, up["name"], co)
        if rec not in self.upcheck:
            self.upcheck.append(rec)
        return self._name_text(dict(module=mod, name=up["name"], coords=co), ctx)

    # ------------------------------------------------------------ INDEX 的索引：版面常數（本頁或 Unit_Cost 第 6、7 列）
    def _static(self, node, ctx):
        if node[0] == "ref":
            sheet, parts = split_ref(node[1])
            sheet = sheet or ctx["sheet"]
            if len(parts) != 1 or parts[0][3] not in d2.INDEX_ROWS or sheet not in (ctx["sheet"], "Unit_Cost", "Amortize"):
                raise Untranslatable("INDEX 的索引只支援本頁或 Unit_Cost 第 6、7 列的版面索引常數")
            a = f"{parts[0][1]}{parts[0][3]}"
            v = self.wbv[sheet][a].value
            if self.wbf[sheet][a].value != v or isinstance(v, bool) or not isinstance(v, (int, float)):
                raise Untranslatable("版面索引格不是常數")
            return float(v)
        return super()._static(node, ctx)

    # ------------------------------------------------------------ 一頁
    def run(self, mod):
        sheet = SHEET[mod]
        self.ru_gen = None
        inputs, formulas, bridges, info = self.module(mod)
        assert not inputs, inputs[:2]                      # 兩頁沒有常數輸入
        for f in formulas:
            rows = self.fold.get(f["name"]) if mod == "amortize" else None
            if rows:
                f["note_zh"] = (f"{VER} {sheet} 第 {'、'.join(str(r) for r in rows)} 列（依序為 Luna、Sol、Astra、Terra，"
                                f"折成 tier 維度）；" + f["note_zh"])
            elif mod == "harness" and len(self.rows_of.get(f["name"], [])) > 1:
                rs = self.rows_of[f["name"]]
                f["note_zh"] = f"{VER} {sheet} 第 {'、'.join(str(r) for r in rs)} 列（共 {len(rs)} 列，折成維度）；" + f["note_zh"]
        dups = []
        for (sh, cell), prim in sorted(self.dupmap.items()):
            if sh != sheet:
                continue
            i = info[prim]
            assert i["kind"] == "fx", (cell, i["kind"])
            got = self.tr.translate(self.wbf[sheet][cell].value, self._ctx(mod, sheet, i))
            assert got == i["expr"], f"{sheet}!{cell} 與主格 {prim} 的算式不同：{got} vs {i['expr']}"
            dups.append((cell, prim))
        tasks = [k for _, k in TASK_COLS]
        for f in formulas:
            f["dims"] = ",".join(d for d in DIM_ORDER if d in f["dims"].split(","))
            for p in PROFS:      # 條件把五個任務逐一列出、其實只依 hprof 選擇 → 化簡成一個比較（值不變；測試逐格比對）
                longc = "or(" + ", ".join(f'and(hprof == "{p}", task == "{t}")' for t in tasks) + ")"
                f["expr"] = f["expr"].replace(longc, f'hprof == "{p}"')
            f["note_zh"] = f["note_zh"].replace("依 hprof、task 選擇", "依 hprof 選擇")
        bridge_rows = [v for _, v in sorted(self.up_bridge.get(mod, {}).items(),
                                            key=lambda kv: (kv[1]["name"],
                                                            [DIM_ORDER.index(d) for d in kv[1]["coords"]],
                                                            kv[1]["source"]))]
        return formulas, bridges, bridge_rows, info, dups

    def cellmap(self, mod, info, dups):
        sheet = SHEET[mod]
        out = []
        for cell, i in info.items():
            k = i["kind"]
            co = ";".join(f"{d}={v}" for d, v in i["coords"].items())
            if k == "fx":
                out.append([mod, sheet, cell, i["name"], co, "ok", ""])
            elif k == "frozen":
                out.append([mod, sheet, cell, i["name"], co, "bridge", i["why"]])
            elif k == "frozen_text":
                out.append([mod, sheet, cell, "", co, "untranslated", f"文字結果的公式；{i['why']}"])
            elif k == "label":
                d, key = next(iter(i["coords"].items()))
                out.append([mod, sheet, cell, "", "", "label", f"dims:{d}:{key}"])
            elif k == "index":
                row = int(re.sub("[A-Z]", "", cell))
                out.append([mod, sheet, cell, "", co, "index", d2.INDEX_ROWS[row]])
            else:
                raise AssertionError((cell, k))
        byc = {r[2]: r for r in out}
        for cell, prim in dups:
            p = byc[prim]
            out.append([mod, sheet, cell, p[3], p[4], p[5], (p[6] + "｜" if p[6] else "") + f"重複格：算式同 {prim}"])
        for m, sh, cell, name, co in self.upcheck:
            if m == mod:
                out.append([mod, sh, cell, name, ";".join(f"{d}={v}" for d, v in co.items()), "upstream",
                            "上游格（不屬本頁）：本模組的橋接名稱須等於此格"])
        seen = set()
        for m, sh, cell, co in self.thrcheck:
            if m == mod and (sh, cell) not in seen:
                seen.add((sh, cell))
                tier = next(t for t in TIERS if f"IF_ProgCost_{t}" in self.wb.names and
                            self.wb.names[f"IF_ProgCost_{t}"][2] == int(re.sub("[A-Z]", "", cell)))
                c3 = {"gen": co["gen"], "cost": co["cost"], "tier": tier}
                out.append([mod, sh, cell, "am_prog_cost", ";".join(f"{d}={v}" for d, v in c3.items()), "upstream",
                            "上游格（Interface 上另有運算，公式已就地翻成本模組的算式）：本模組的名稱須等於此格"])
        colidx = lambda a: column_index_from_string(re.sub(r"\d", "", a))  # noqa: E731
        out.sort(key=lambda r: (r[1] != sheet, r[1], int(re.sub("[A-Z]", "", r[2])), colidx(r[2])))
        return out


def names_rows(ex, cm_all):
    """下游名稱對照：(1) Interface／L1 上每一格都單純轉接到本段兩頁同一個名稱的具名範圍（沿用段 2D-2 的做法）；
    (2) 直接定義在本段兩頁上的具名範圍。"""
    out = d2.names_rows(ex, cm_all)
    bycell = {(r[1], r[2]): r for r in cm_all if r[5] == "ok"}
    mod_of = {v: k for k, v in SHEET.items()}
    for dname, (sh, c1, r1, c2_, r2) in sorted(ex.wb.names.items()):
        if sh not in mod_of:
            continue
        hits = [bycell.get((sh, f"{get_column_letter(c)}{r}")) for r in range(r1, r2 + 1) for c in range(c1, c2_ + 1)]
        if not all(hits) or len({h[3] for h in hits}) != 1:
            continue
        common = None
        for h in hits:
            items = set(x for x in h[4].split(";") if x)
            common = items if common is None else common & items
        ref = f"{sh}!{get_column_letter(c1)}{r1}" + (f":{get_column_letter(c2_)}{r2}" if (c1, r1) != (c2_, r2) else "")
        out[mod_of[sh]].append([dname, hits[0][3], ",".join(sorted(common)), f"{ref}（{len(hits)} 格；具名範圍直接定義在本頁）"])
    for m in out:
        out[m].sort()
    return out


def dims_rows(ex):
    return [(d, k, o, clean(ex.wbv[sh][a].value), note, mp) for d, k, o, (sh, a), note, mp in NEW_DIMS]


def main(argv):
    wb = argv[0] if argv and argv[0].endswith(".xlsx") else c2.DEFAULT_WB
    # 借用段 2C、段 2D-2 抽取器的版面表（只在本行程內擴充，不改檔）
    c2.ORDER[:] = ORDER
    c2.SHEET.update(SHEET)
    c2.PREFIX.update(PREFIX)
    c2.PAGES.update({m: dict(sheet=SHEET[m], sections=[]) for m in ORDER})
    c2.DIM_ORDER[:] = DIM_ORDER
    d2.ORDER[:] = ORDER
    d2.SHEET.update(SHEET)
    d2.ROWS["amortize"] = AM_ROWS
    d2.UPSTREAM.clear()
    d2.UPSTREAM.update(UPSTREAM)
    ex = Ex3(wb)
    ex.orphan_text = {}
    n = append_rows(os.path.join(REPO, "data", "dims.csv"), dims_rows(ex), lambda r: (r[0], r[1]))
    print(f"dims 追加 {n} 列")
    ex.dim_keys = c2.load_dim_keys()
    allmap = []
    for mod in ORDER:
        formulas, frozen, bridges, info, dups = ex.run(mod)
        cm = ex.cellmap(mod, info, dups)
        allmap += cm
        c2.write_inputs(os.path.join(REPO, "data", "inputs", f"{mod}.csv"), [])
        write_formulas(os.path.join(REPO, "data", "formulas", f"{mod}.csv"), formulas)
        c2.write_inputs(os.path.join(REPO, "data", "inputs", f"{mod}_bridge.csv"), bridges + frozen)
        append_rows(os.path.join(REPO, "data", "modules.csv"), [(mod, "", f"{mod}_bridge", MOD_NOTE[mod])], lambda r: r[0])
        append_rows(os.path.join(REPO, "data", "names", "_sheet_owner.csv"), [(SHEET[mod], mod, OWNER_NOTE[mod])],
                    lambda r: (r[0], r[1]))
        st = {}
        for r in cm:
            st[r[5]] = st.get(r[5], 0) + 1
        print(f"{mod}: 算式 {len(formulas)} 個；上游橋接 {len(bridges)} 列；本頁凍結 {len(frozen)} 列；對照 {st}")
        for cell, i in info.items():
            if i["kind"] in ("frozen", "frozen_text"):
                print(f"   凍結 {SHEET[mod]}!{cell}：{i['why']}")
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


if __name__ == "__main__":
    main(sys.argv[1:])
