"""從 v22.6 活頁簿抽出 Unit_Cost 頁，寫成文字資料庫模組 unit_cost（段 2D-1，搬家用；不改任何數值）。

用法：python3 tools/textdb_extract_2d1.py [活頁簿路徑]            抽取（可重跑）
      python3 tools/textdb_extract_2d1.py names [活頁簿路徑]      由下游名稱清單產生 data/names/unit_cost.csv

做法沿用段 2A／2C：每格公式由 tools/xl_translate.py 逐格翻成名稱算式；INDEX 的索引（第 6 列世代索引，常數）
以活頁簿值算出所指的格；上游頁（DC_Cost、Serving、Perf）都已搬家，以跨模組引用讀取；
同一名稱各格翻出不同算式時以 where(維度 == "鍵", …) 選擇（本頁只有一種：Rubin Ultra 欄讀 perf 的 _ru 名稱）。
本頁沒有讀任何未搬的頁，所以沒有凍結格、沒有 unit_cost_bridge.csv；本頁沒有常數輸入（第 6 列世代索引是維度的次序）。

版面：C:Q 15 欄＝5 世代（gen）× 3 成本情境（cost）；第 8–10 列共用；四個層級區塊（tier）各 10 列。
產出：data/inputs/unit_cost.csv（只有表頭）、data/formulas/unit_cost.csv、tests/calc/textdb_2d1_cellmap.csv；
data/modules.csv、data/names/_sheet_owner.csv 只在檔尾追加。本檔只含位址表與名稱，不含任何參數值。
"""
import csv
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools"))
sys.path.insert(0, REPO)
from calc import load  # noqa: E402
from textdb_extract_perf import clean  # noqa: E402
from textdb_extract_2a import append_rows, write_formulas  # noqa: E402
from textdb_interface_map import Workbook, text_index, downstream_names, snapshot_cells, resolve, a1  # noqa: E402
from xl_translate import Translator, Untranslatable, split_ref  # noqa: E402
from openpyxl.utils import column_index_from_string, get_column_letter  # noqa: E402

DEFAULT_WB = os.path.join(REPO, "model", "20261212_Tokenomics_v22.6.xlsx")
VER = "v22.6"
MOD, SHEET = "unit_cost", "Unit_Cost"
CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_2d1_cellmap.csv")
MOD_NOTE = ("v22.6 Unit_Cost 頁搬家（段 2D-1）：每 M token 成本（世代 × 成本情境 × 層級；新鮮 prefill／快取 prefill／decode）；"
            "每 GPU 小時持有成本讀 dc_cost、基準利用率讀 serving、每 M token GPU 秒讀 perf（Rubin Ultra 讀 _ru 名稱）；沒有輸入與橋接")
COLS = [get_column_letter(i) for i in range(3, 18)]          # C:Q
HDR_ROWS = {4: "gen", 5: "cost", 6: "gen"}                    # 世代名稱、成本情境名稱、世代索引
# 共用列：列 → (名稱, 維度)
SHARED = {8: ("uc_gpu_hr_econ", ("gen", "cost")), 9: ("uc_gpu_hr_acct", ("gen", "cost")), 10: ("uc_base_util", ())}
# 層級區塊：起始列；區塊內第幾列 → (名稱, 維度)
TIER_START = {"Luna": 13, "Sol": 26, "Astra": 39, "Terra": 52}
BLOCK = [("uc_gpu_s_fresh", ("gen", "tier")), ("uc_gpu_s_cached", ("tier",)), ("uc_gpu_s_decode", ("gen", "tier")),
         ("uc_cost_fresh_econ_full", ("gen", "cost", "tier")), ("uc_cost_cached_econ_full", ("gen", "cost", "tier")),
         ("uc_cost_decode_econ_full", ("gen", "cost", "tier")), ("uc_cost_fresh_econ_util", ("gen", "cost", "tier")),
         ("uc_cost_cached_econ_util", ("gen", "cost", "tier")), ("uc_cost_decode_econ_util", ("gen", "cost", "tier")),
         ("uc_cost_decode_acct_full", ("gen", "cost", "tier"))]
DIM_SEQ = ("gen", "cost", "tier")


def read_dims():
    keys, labels, dmap = {}, {}, {}
    with open(os.path.join(REPO, "data", "dims.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            keys.setdefault(r["dim"], []).append((int(r["order"]), r["key"]))
            labels[(r["dim"], r["key"])] = r["label_zh"]
            dmap[(r["dim"], r["key"])] = dict(x.split("=", 1) for x in (r.get("map") or "").split(";") if x)
    return {d: [k for _, k in sorted(v)] for d, v in keys.items()}, labels, dmap


class Ex:
    def __init__(self, wb_path):
        self.wb = Workbook(wb_path)
        self.wf, self.wv = self.wb.wf[SHEET], self.wb.wv[SHEET]
        self.keys, self.labels, self.dmap = read_dims()
        self.tix = {k: v for k, v in text_index(self.wb).items() if v[0] not in ("src", MOD)}
        self.models = {}
        self.col = {}                       # 欄 → {gen, cost}（由第 4、5 列的名稱與 dims.csv 的標籤對出）
        for c in COLS:
            g = [k for k in self.keys["gen"] if self.labels[("gen", k)] == self.wv[f"{c}4"].value]
            k = [k for k in self.keys["cost"] if self.labels[("cost", k)] == self.wv[f"{c}5"].value]
            if len(g) != 1 or len(k) != 1:
                raise SystemExit(f"{SHEET}!{c}4／{c}5 對不到 dims.csv 的世代或成本情境標籤")
            if self.keys["gen"].index(g[0]) + 1 != self.wv[f"{c}6"].value:
                raise SystemExit(f"{SHEET}!{c}6 世代索引與 dims.csv 的次序不符")
            self.col[c] = {"gen": g[0], "cost": k[0]}
        self.cell = {}                      # 格 → (名稱, 完整座標)
        for r, (name, _) in SHARED.items():
            for c in COLS:
                self.cell[f"{c}{r}"] = (name, dict(self.col[c]))
        for tier, r0 in TIER_START.items():
            for i, (name, _) in enumerate(BLOCK):
                for c in COLS:
                    self.cell[f"{c}{r0 + i}"] = (name, dict(self.col[c], tier=tier))
        self.dims = {n: d for n, d in list(SHARED.values()) + BLOCK}
        self.tr = Translator(self.r_ref, self.r_name, self.r_index)

    def ext_dims(self, mod, name):
        if mod not in self.models:
            self.models[mod] = load(mod, REPO)
        return self.models[mod].dims_of(name)

    def implied(self, ctx, d, k):
        """本格座標是否已決定了維度 d 的鍵 k（同一維度，或由 dims.csv 的 map 對應過去）。"""
        if ctx.get(d) == k:
            return True
        return any(self.dmap.get((cd, ck), {}).get(d) == k for cd, ck in ctx.items())

    def text(self, mod, name, coords, dims, ctx):
        sel = [f"{d}={coords[d]}" for d in dims if d in coords and not self.implied(ctx["coords"], d, coords[d])]
        missing = [d for d in dims if d not in coords and d not in ctx["coords"]]
        if missing:
            raise Untranslatable(f"{mod}.{name} 的維度 {missing} 無從決定")
        return ("" if mod == MOD else mod + ".") + name + (f"[{', '.join(sel)}]" if sel else "")

    def r_ref(self, sheet, col, row, ac, ar, ctx):
        cell = f"{col}{row}"
        if sheet == SHEET:
            if cell not in self.cell:
                raise Untranslatable(f"引用了沒有名稱的格 {SHEET}!{cell}")
            name, coords = self.cell[cell]
            return self.text(MOD, name, coords, self.dims[name], ctx)
        hit = self.tix.get((sheet, cell))
        if hit is None:
            raise Untranslatable(f"讀尚未搬家的頁 {sheet}（{cell}）")
        mod, name, coords, _ = hit
        return self.text(mod, name, coords, self.ext_dims(mod, name), ctx)

    def r_name(self, n, ctx):
        raise Untranslatable(f"本頁不應出現具名範圍 {n}")

    def num(self, node, here):
        """INDEX 的索引：引用以活頁簿值代入（第 6 列世代索引是常數），只允許四則與括號。"""
        t = node[0]
        if t == "num":
            return float(node[1])
        if t == "paren":
            return self.num(node[1], here)
        if t == "neg":
            return -self.num(node[1], here)
        if t == "ref":
            sheet, parts = split_ref(node[1])
            _, c, _, r = parts[0]
            if len(parts) != 1 or (sheet or here) != SHEET or r not in HDR_ROWS:
                raise Untranslatable(f"INDEX 的索引只能引用表頭列：{node[1]}")
            return float(self.wv[f"{c}{r}"].value)
        if t == "bin" and node[1] in "+-*/":
            a, b = self.num(node[2], here), self.num(node[3], here)
            if node[1] == "/":
                return a / b
            return {"+": a + b, "-": a - b, "*": a * b}[node[1]]
        raise Untranslatable("INDEX 的索引含不支援的寫法")

    def r_index(self, rng, ixnode, emit, ctx):
        if rng[0] != "ref":
            raise Untranslatable("INDEX 第一個參數須為範圍")
        sheet, parts = split_ref(rng[1])
        (_, c1, _, r1), (_, c2, _, r2) = parts[0], parts[-1]
        if r1 != r2:
            raise Untranslatable("INDEX 只支援單列範圍")
        ix = self.num(ixnode, ctx["sheet"])
        if ix != int(ix) or not 1 <= ix <= column_index_from_string(c2) - column_index_from_string(c1) + 1:
            raise Untranslatable(f"INDEX 的索引 {ix} 超出範圍")
        col = get_column_letter(column_index_from_string(c1) + int(ix) - 1)
        return self.r_ref(sheet or ctx["sheet"], col, r1, True, True, ctx)

    # ------------------------------------------------------------ 算式
    def formulas(self):
        per = {}                                         # 名稱 → {宣告維度的座標: 算式}
        for cell, (name, coords) in self.cell.items():
            f = self.wf[cell].value
            if not (isinstance(f, str) and f.startswith("=")):
                raise SystemExit(f"{SHEET}!{cell} 不是公式格（本頁預期每個資料格都是公式）")
            dims = self.dims[name]
            expr = self.tr.translate(f, dict(module=MOD, sheet=SHEET, coords={d: coords[d] for d in dims}))
            key = tuple(coords[d] for d in dims)
            if per.setdefault(name, {}).setdefault(key, (expr, cell, f))[0] != expr:
                raise SystemExit(f"{name}{key}：{cell} 翻出的算式與同座標的 {per[name][key][1]} 不同（宣告的維度太少）")
        rows = []
        for name, dims in list(SHARED.values()) + BLOCK:
            cells = per[name]
            first_cell, first_f = next(iter(cells.values()))[1:]
            r = int("".join(ch for ch in first_cell if ch.isdigit()))
            label, unit = clean(self.wf[f"A{r}"].value), clean(self.wf[f"B{r}"].value)
            use = clean(self.wf[f"R{r}"].value)
            groups = {}
            for key, (expr, _, _) in cells.items():
                groups.setdefault(expr, []).append(key)
            where_rows = "、".join(str(TIER_START[t] + [b[0] for b in BLOCK].index(name)) for t in TIER_START) \
                if "tier" in dims else str(r)
            note = f"{label}。{VER} {SHEET} 第 {where_rows} 列（C:Q）；原算式（首格 {first_cell}）：{first_f}"
            if use:
                note += f"；R 欄用途：{use}"
            if len(groups) == 1:
                expr = next(iter(groups))
            else:
                expr = self.choose(name, dims, groups)
                note += "；各世代讀 perf 的名稱不同（Rubin Ultra 為 _ru 名稱），依 gen 選擇"
            rows.append(dict(name=name, dims=",".join(dims), expr=expr, unit=unit, note_zh=note))
        return rows

    def choose(self, name, dims, groups):
        """各格算式不同：必須只隨一個維度變，寫成 where(維度 == "鍵", …)，格數最多的一組當預設。"""
        for i, d in enumerate(dims):
            by_key = {}
            for expr, keys in groups.items():
                for k in keys:
                    by_key.setdefault(k[i], set()).add(expr)
            if all(len(v) == 1 for v in by_key.values()):
                order = sorted(groups, key=lambda e: -len(groups[e]))
                s = order[0]
                for e in reversed(order[1:]):
                    ks = sorted({k[i] for k in groups[e]}, key=self.keys[d].index)
                    cond = [f'{d} == "{k}"' for k in ks]
                    s = f"where({cond[0] if len(cond) == 1 else 'or(' + ', '.join(cond) + ')'}, {e}, {s})"
                return s
        raise SystemExit(f"{name}：各格算式的差異不是只隨一個維度")

    # ------------------------------------------------------------ 對照
    def cellmap(self):
        out = []
        for c in COLS:
            for r, d in HDR_ROWS.items():
                out.append((MOD, SHEET, f"{c}{r}", "", "", "label", f"dims:{d}:{self.col[c][d]}"))
        for cell, (name, coords) in self.cell.items():
            out.append((MOD, SHEET, cell, name, ";".join(f"{d}={coords[d]}" for d in DIM_SEQ if d in coords), "ok", ""))
        mapped = {x[2] for x in out}
        for row in self.wf.iter_rows():
            for c in row:
                v = c.value
                if c.coordinate not in mapped and ((isinstance(v, (int, float)) and not isinstance(v, bool))
                                                   or (isinstance(v, str) and v.startswith("="))):
                    raise SystemExit(f"{SHEET}!{c.coordinate} 有數值或公式，但位址表沒有涵蓋")
        return out


def extract(wb_path):
    ex = Ex(wb_path)
    rows = ex.formulas()
    with open(os.path.join(REPO, "data", "inputs", f"{MOD}.csv"), "w", newline="", encoding="utf-8") as f:
        csv.writer(f, lineterminator="\n").writerow(["name", "value", "unit", "tag", "low", "high", "source", "date",
                                                     "note_zh"])
    write_formulas(os.path.join(REPO, "data", "formulas", f"{MOD}.csv"), rows)
    cm = ex.cellmap()
    with open(CELLMAP, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["module", "sheet", "cell", "name", "coords", "status", "note_zh"])
        w.writerows(cm)
    append_rows(os.path.join(REPO, "data", "modules.csv"), [(MOD, "", "", MOD_NOTE)], lambda r: r[0])
    append_rows(os.path.join(REPO, "data", "names", "_sheet_owner.csv"),
                [(SHEET, MOD, "段 2D-1（整頁；沒有凍結格）")], lambda r: (r[0], r[1]))
    st = {}
    for x in cm:
        st[x[5]] = st.get(x[5], 0) + 1
    print(f"{MOD}: 輸入 0 列；算式 {len(rows)} 個；凍結 0 列；對照 {st}")


def names(wb_path):
    """下游名稱（data/names/_downstream_names.txt）中，值全部轉接到 Unit_Cost 同一個名稱的 → data/names/unit_cost.csv。"""
    ex = Ex(wb_path)
    out = []
    for n in downstream_names():
        if n not in ex.wb.names or n.startswith("IFC_"):
            continue
        hits = []
        for role, sh, c, r in snapshot_cells(ex.wb, n):
            if role != "value":
                continue
            fin = resolve(ex.wb, sh, c, r)
            hits.append(ex.cell.get(a1(fin["final"][1], fin["final"][2]))
                        if fin["cls"] == "forward" and fin["final"] and fin["final"][0] == SHEET else None)
        if not hits or any(h is None for h in hits) or len({h[0] for h in hits}) != 1:
            continue
        name = hits[0][0]
        common = set(hits[0][1].items())
        for h in hits[1:]:
            common &= set(h[1].items())
        sel = ",".join(f"{d}={k}" for d, k in sorted(common, key=lambda x: DIM_SEQ.index(x[0])) if d in ex.dims[name])
        sh, c1, r1, c2, r2 = ex.wb.names[n]
        out.append([n, name, sel, f"{VER} {sh}!{a1(c1, r1)}:{a1(c2, r2)}（{len(hits)} 格）轉接到 {SHEET} 的 {name}；"
                                  f"{len(hits)} 欄＝世代 × 成本情境"])
    with open(os.path.join(REPO, "data", "names", f"{MOD}.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["ext_name", "name", "select", "note_zh"])
        w.writerows(out)
    print(f"data/names/{MOD}.csv：{len(out)} 個下游名稱")


if __name__ == "__main__":
    args = sys.argv[1:]
    cmd = "extract"
    if args and args[0] == "names":
        cmd, args = "names", args[1:]
    path = args[0] if args else DEFAULT_WB
    (names if cmd == "names" else extract)(path)
