"""從 v22.6 活頁簿抽出 Fleet_1GW、Cache_Store 兩頁，寫成文字資料庫（段 2D-2，搬家用）。

用法：python3 tools/textdb_extract_2d2.py [活頁簿路徑]

重用段 2C 的抽取器（tools/textdb_extract_2c.py 的 Ex、Translator2C；本檔只以子類別擴充，沒有改它）：
- 每格公式逐格翻成名稱算式；跨頁引用解析到已搬模組（cap_in、training、serving、arch、spec_rack；
  Interface 上單純轉接的格直接接到來源名稱）。
- 本段另加的機械改寫：
  1. 版面：兩頁都是 15 欄（5 世代 × 3 成本情境）→ 維度 gen、cost；Luna／Sol／Astra／Terra 四組相同的列折成 tier。
     一列的值與成本情境（或世代）無關時，名稱不帶該維度，多出來的欄是「重複格」：工具逐格翻譯並確認算式與主格相同，
     對照表把每一格都指到同一個名稱，測試逐格比對。
  2. INDEX(範圍, 索引)：索引只用到本頁第 6、7 列的世代索引／欄索引常數，以活頁簿的值直接算出指到哪一格
     （第 6、7 列是版面用的索引，文字資料庫以維度取代）。
  3. 上游值橋接（工作單 C 項）：【段 2F 起本項已不適用於這兩頁：Unit_Cost 與 Perf 的 Rubin Ultra 欄都已搬家，
     UPSTREAM 清空，改成跨模組引用，兩個橋接檔移除；機制保留給其他段落沿用】
     讀到尚未搬家的上游格（Unit_Cost 第 8 列；Perf 第 98 列的 Rubin Ultra 欄）時，
     把「上游那一格的值」凍結在 data/inputs/<模組>_bridge.csv（tag Derived；note 寫上游格的原算式與
     「待 X 搬家後改成算式」），本頁自己的公式照常翻成算式。上游搬家後把橋接名稱改成跨模組引用即可。
  4. Perf 第 98 列（每 GW 年產出）：前四個世代讀 perf.tok_gw_year（gen 以 dims.csv 的對應接到 chip），
     Rubin Ultra 讀 perf.tok_gw_year_ru（段 2F 起；原為橋接值），合成本模組的 fl_tok_gw_year（gen, tier）。
- 文字結果的公式（Fleet_1GW 第 43 列，用到 TRIM）不能凍結成數值輸入 → 不搬（untranslated）。

產出：data/inputs、formulas、names/<模組>.csv、data/inputs/<模組>_bridge.csv、tests/calc/textdb_2d2_cellmap.csv；
data/modules.csv、data/names/_sheet_owner.csv 只在檔尾追加。本檔只含位址表與名稱；所有數值都在執行時從活頁簿讀出。
"""
import csv
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools"))
sys.path.insert(0, REPO)
import textdb_extract_2c as c2  # noqa: E402
from textdb_extract_perf import clean, num  # noqa: E402
from textdb_extract_2a import append_rows, write_formulas  # noqa: E402
from textdb_interface_map import dims_table, resolve  # noqa: E402
from xl_translate import Untranslatable, split_ref  # noqa: E402
from openpyxl.utils import column_index_from_string, get_column_letter  # noqa: E402

VER, TODAY = c2.VER, c2.TODAY
CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_2d2_cellmap.csv")
ORDER = ["fleet_1gw", "cache_store"]
SHEET = {"fleet_1gw": "Fleet_1GW", "cache_store": "Cache_Store"}
PREFIX = {"fleet_1gw": "fl", "cache_store": "cs"}
MOD_NOTE = {
    "fleet_1gw": "v22.6 Fleet_1GW 頁搬家（段 2D-2）：1 GW 參考機隊的用途配置與服務 token；讀 cap_in、serving、training、perf；"
                 "Rubin Ultra 讀 perf 的 _ru 名稱（段 2F 起；不讀橋接檔）",
    "cache_store": "v22.6 Cache_Store 頁搬家（段 2D-2）：快取儲存成本；讀 cap_in、arch、spec_rack；"
                   "每 GPU 小時持有成本讀 unit_cost（段 2F 起；不讀橋接檔）",
}
OWNER_NOTE = {
    "fleet_1gw": "段 2D-2（第 43 列排除層級文字未搬）；段 2F：Perf 的 Rubin Ultra 產出改讀 perf 的 _ru 名稱，橋接檔移除",
    "cache_store": "段 2D-2；段 2F：Unit_Cost 第 8 列改讀 unit_cost，橋接檔移除",
}
COLS = "CDEFGHIJKLMNOPQ"            # 15 欄；世代、成本情境由第 6、5 列讀出（不寫死）
TIER_OF_ROWSET = ["Luna", "Sol", "Astra", "Terra"]

# 列 → (名稱, 維度)；維度："" 純量、"g" 世代、"gc" 世代×成本情境。tuple 列＝Luna、Sol、Astra、Terra 四列折成 tier
ROWS = {
    "fleet_1gw": [
        (10, "fl_serve_gw", ""), (11, "fl_paid_gw", ""), (12, "fl_free_gw", ""), (13, "fl_train_rd_gw", ""),
        (14, "fl_final_train_gw", ""), (15, "fl_rd_exp_gw", ""),
        (18, "fl_servable", "g"), (19, "fl_paid_tok_total", "g"), (20, "fl_free_tok_total", "g"),
        ((21, 24, 27, 55), "fl_paid_tok", "g"), ((22, 25, 28, 56), "fl_free_tok", "g"),
        ((23, 26, 29, 57), "fl_tier_serve_gw", "g"), (30, "fl_serve_gw_check", "g"),
        (33, "fl_family_rd_share", "g"), (34, "fl_family_programs_per_gw", "g"),
        ((38, 39, 40, 52), "fl_reach", "g"), (41, "fl_paid_w_kept", "g"), (42, "fl_free_w_kept", "g"),
        (43, "fl_excluded_tiers", "g"),
        ((44, 45, 46, 53), "fl_paid_w", "g"), ((47, 48, 49, 54), "fl_free_w", "g"),
    ],
    "cache_store": [
        (10, "cs_ssd_gb_hr", ""), (11, "cs_dram_gb_hr", ""), (12, "cs_hbm_gb_hr", "gc"), (13, "cs_store_gb_hr", "gc"),
        ((16, 22, 28, 34), "cs_kv_bpt", ""), ((17, 23, 29, 35), "cs_store_cost_per_m", "gc"),
    ],
}
LABEL_ROWS = {4: "gen", 5: "cost"}      # 文字表頭（=Unit_Cost!C4 等）→ dims.csv 的標籤
INDEX_ROWS = {6: "gen_order", 7: "col_order"}   # 版面索引常數
# 上游未搬的格 → 橋接名稱（值在執行時讀活頁簿）。
# 段 2F：Unit_Cost 已搬成 unit_cost 模組、Perf 的 Rubin Ultra 欄已搬成 perf 的 _ru 名稱，本表清空：
# 原本凍結在 <模組>_bridge.csv 的上游值改成跨模組引用（由一般的參照解析接到已搬模組），橋接檔移除。
UPSTREAM = {}
PERF_TOK_ROW = 98
PERF_HELPER = "fl_tok_gw_year"
PERF_RU_NAME = "tok_gw_year_ru"       # 段 2F：perf 模組的 Rubin Ultra 名稱（段 2D-1 搬入），取代原本的橋接值


class Ex2(c2.Ex):
    def __init__(self, wb_path):
        super().__init__(wb_path)
        self.di = dims_table()
        self.label_key = {}
        with open(os.path.join(REPO, "data", "dims.csv"), encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                self.label_key[(r["dim"], r["label_zh"])] = r["key"]
        self.dupmap = {}       # (頁, 重複格) → 主格
        self.up_bridge = {}    # 模組 → {(名稱, 座標 tuple): 橋接列}
        self.helpers = {}      # 模組 → [算式列]
        self.upcheck = []      # 上游格與本模組名稱的對照（測試用）
        self.fold = {}         # 名稱 → 折成 tier 的列

    # ------------------------------------------------------------ 版面
    def col_coords(self, sheet, col):
        g = self.wbv[sheet][f"{col}6"].value
        cost = self.label_key[("cost", self.wbv[sheet][f"{col}5"].value)]
        return {"gen": self.di[("gen", g)], "cost": cost}

    def assign(self, mod):
        sheet = SHEET[mod]
        ws = self.wbf[sheet]
        out, seen = [], {}
        sec = dict(tag=None, note=None, meta=[])
        for c in COLS:
            cc = self.col_coords(sheet, c)
            for r, d in LABEL_ROWS.items():
                out.append((f"{c}{r}", None, {d: cc[d]}, "label", sec))
            for r in INDEX_ROWS:
                out.append((f"{c}{r}", None, dict(cc), "index", sec))
        for rows, name, dims in ROWS[mod]:
            rowset = rows if isinstance(rows, tuple) else (rows,)
            if isinstance(rows, tuple):
                self.fold[name] = rows
            for k, r in enumerate(rowset):
                unit = clean(ws[f"B{r}"].value)
                for c in COLS:
                    if ws[f"{c}{r}"].value is None:
                        continue
                    cc = self.col_coords(sheet, c)
                    co = {}
                    if "g" in dims:
                        co["gen"] = cc["gen"]
                    if "c" in dims:
                        co["cost"] = cc["cost"]
                    if isinstance(rows, tuple):
                        co["tier"] = TIER_OF_ROWSET[k]
                    key = (name, tuple(sorted(co.items())))
                    if key in seen:
                        self.dupmap[(sheet, f"{c}{r}")] = seen[key]
                        continue
                    seen[key] = f"{c}{r}"
                    out.append((f"{c}{r}", name, co, unit, sec))
        return out

    # ------------------------------------------------------------ 參照解析
    def r_ref(self, sheet, col, row, ac, ar, ctx, _depth=0):
        cell = f"{col}{row}"
        prim = self.dupmap.get((sheet, cell))
        if prim is not None:
            m = re.match(r"([A-Z]+)(\d+)", prim)
            col, row, cell = m.group(1), int(m.group(2)), prim
        mod = ctx["module"]
        if sheet == "Perf" and row == PERF_TOK_ROW and mod == "fleet_1gw":
            return self.perf_tok(col, ctx)
        up = UPSTREAM.get((mod, sheet, row))
        if up is not None:
            return self.upstream(mod, sheet, col, row, up, ctx)
        return super().r_ref(sheet, col, row, ac, ar, ctx, _depth)

    def _bridge(self, mod, name, coords, sheet, cell, unit, why, wait, how):
        f, v = self.fv(sheet, cell)
        if not isinstance(v, (int, float)) or isinstance(v, bool):
            raise c2.Freeze(f"上游格 {sheet}!{cell} 不是數值，不能凍結", [sheet])
        key = (name, tuple(sorted(coords.items())))
        self.up_bridge.setdefault(mod, {})[key] = dict(
            name=name, coords=dict(coords), value=repr(num(v)), unit=unit, tag="Derived", low="", high="",
            source=f"{VER} 活頁簿 {sheet}!{cell}", date=TODAY,
            note_zh=f"過渡期凍結（{why}）；待 {wait} 搬家後改成算式（{how}）；活頁簿算式 {f if isinstance(f, str) else '=' + repr(f)}")

    def upstream(self, mod, sheet, col, row, up, ctx):
        co = self.col_coords(sheet, col)
        cell = f"{col}{row}"
        self._bridge(mod, up["name"], co, sheet, cell, clean(self.wbf[sheet][f"B{row}"].value),
                     f"讀尚未搬家的頁 {sheet}（{clean(self.wbf[sheet][f'A{row}'].value)}）", up["wait"], up["how"])
        self.upcheck.append((mod, sheet, cell, up["name"], co))
        return self._name_text(dict(module=mod, name=up["name"], coords=co), ctx)

    def perf_tok(self, col, ctx):
        """Perf 第 98 列（每 GW 年產出）→ fl_tok_gw_year[gen, tier]；Rubin Ultra 欄未搬 → 橋接。"""
        mod, sheet = ctx["module"], "Perf"
        g, t = self.wbv[sheet][f"{col}6"].value, self.wbv[sheet][f"{col}7"].value
        co = {"gen": self.di[("gen", g)], "tier": self.di[("tier", t)]}
        cell = f"{col}{PERF_TOK_ROW}"
        hit = self.ext.get((sheet, cell))
        assert hit is not None and hit[0] == "perf" and hit[1] in ("tok_gw_year", PERF_RU_NAME), (cell, hit)
        if hit[1] == PERF_RU_NAME:      # Rubin Ultra 欄：perf 的 _ru 名稱（只帶 tier）
            self.ru_gen = co["gen"]
        self.upcheck.append((mod, sheet, cell, PERF_HELPER, co))
        return self._name_text(dict(module=mod, name=PERF_HELPER, coords=co), ctx)

    def helper_rows(self, mod):
        if mod != "fleet_1gw":
            return []
        unit = clean(self.wbf["Perf"][f"B{PERF_TOK_ROW}"].value)
        return [dict(name=PERF_HELPER, dims="gen,tier",
                     expr=f'where(gen == "{self.ru_gen}", perf.{PERF_RU_NAME}, perf.tok_gw_year)', unit=unit,
                     note_zh=f"{VER} Perf 第 {PERF_TOK_ROW} 列（每 GW 年產出；Fleet_1GW 經 Interface 的 IF_TokGW_* 與 Perf!C98:V98 讀取）："
                             f"前四個世代讀 perf.tok_gw_year（gen 以 dims.csv 的對應接到 chip），{self.ru_gen} 讀 perf.{PERF_RU_NAME}"
                             f"（perf 模組的 Rubin Ultra 名稱；段 2F 起由橋接值改成跨模組引用）")]

    # ------------------------------------------------------------ INDEX：索引以版面常數直接算出
    def _static(self, node, ctx):
        t = node[0]
        if t == "num":
            return float(node[1])
        if t == "paren":
            return self._static(node[1], ctx)
        if t == "neg":
            return -self._static(node[1], ctx)
        if t == "ref":
            sheet, parts = split_ref(node[1])
            sheet = sheet or ctx["sheet"]
            if len(parts) != 1 or parts[0][3] not in INDEX_ROWS or sheet != ctx["sheet"]:
                raise Untranslatable("INDEX 的索引只支援本頁第 6、7 列的版面索引常數")
            v = self.wbv[sheet][f"{parts[0][1]}{parts[0][3]}"].value
            if self.wbf[sheet][f"{parts[0][1]}{parts[0][3]}"].value != v:
                raise Untranslatable("版面索引格不是常數")
            return float(v)
        if t == "bin" and node[1] in "+-*/":
            a, b = self._static(node[2], ctx), self._static(node[3], ctx)
            if node[1] == "+":
                return a + b
            if node[1] == "-":
                return a - b
            if node[1] == "*":
                return a * b
            return a / b
        raise Untranslatable("INDEX 的索引不是版面常數")

    def r_index(self, rngn, ixnode, emit, ctx):
        cells = self.tr._cells(rngn, ctx)
        if cells is None:
            raise Untranslatable("INDEX 第一個參數須為範圍")
        ix = self._static(ixnode, ctx)
        if ix != int(ix) or not 1 <= int(ix) <= len(cells):
            raise Untranslatable(f"INDEX 索引 {ix} 超出範圍")
        sh, c, r = cells[int(ix) - 1]
        return self.r_ref(sh, c, r, True, True, ctx)

    # ------------------------------------------------------------ 一頁
    def run(self, mod):
        sheet = SHEET[mod]
        self.ru_gen = None
        inputs, formulas, bridges, info = self.module(mod)
        assert not inputs and not bridges, (inputs[:2], bridges[:2])   # 兩頁沒有常數輸入；本頁的格沒有凍結
        # 折成 tier 的名稱：說明列出四列
        for f in formulas:
            if f["name"] in self.fold:
                rows = "、".join(str(r) for r in self.fold[f["name"]])
                f["note_zh"] = f"{VER} {sheet} 第 {rows} 列（依序為 Luna、Sol、Astra、Terra，折成 tier 維度）；" + f["note_zh"]
        # 重複格：逐格翻譯，算式須與主格相同
        dups = []
        for (sh, cell), prim in sorted(self.dupmap.items()):
            if sh != sheet:
                continue
            i = info[prim]
            if i["kind"] == "fx":
                got = self.tr.translate(self.wbf[sheet][cell].value, self._ctx(mod, sheet, i))
                assert got == i["expr"], f"{sheet}!{cell} 與主格 {prim} 的算式不同：{got} vs {i['expr']}"
            else:
                assert i["kind"] == "frozen_text", (cell, i["kind"])
            dups.append((cell, prim))
        for f in formulas:
            f["dims"] = ",".join(d for d in c2.DIM_ORDER if d in f["dims"].split(","))
        formulas = self.helper_rows(mod) + formulas
        bridge_rows = [v for _, v in sorted(self.up_bridge.get(mod, {}).items(),
                                            key=lambda kv: (kv[1]["name"], kv[1]["source"]))]
        return formulas, bridge_rows, info, dups

    def cellmap(self, mod, info, dups):
        sheet = SHEET[mod]
        out = []
        for cell, i in info.items():
            k = i["kind"]
            co = ";".join(f"{d}={v}" for d, v in i["coords"].items())
            if k == "fx":
                out.append([mod, sheet, cell, i["name"], co, "ok", ""])
            elif k == "frozen_text":
                out.append([mod, sheet, cell, "", co, "untranslated", f"文字結果的公式；{i['why']}"])
            elif k == "label":
                d, key = next(iter(i["coords"].items()))
                out.append([mod, sheet, cell, "", "", "label", f"dims:{d}:{key}"])
            elif k == "index":
                row = int(re.sub("[A-Z]", "", cell))
                out.append([mod, sheet, cell, "", co, "index", INDEX_ROWS[row]])
            else:
                raise AssertionError((cell, k))
        byc = {r[2]: r for r in out}
        for cell, prim in dups:
            p = byc[prim]
            out.append([mod, sheet, cell, p[3], p[4], p[5], (p[6] + "｜" if p[6] else "") + f"重複格：算式同 {prim}"])
        for m, sh, cell, name, co in self.upcheck:
            if m == mod:
                row = [mod, sh, cell, name, ";".join(f"{d}={v}" for d, v in co.items()), "upstream",
                       "上游格（不屬本頁）：本模組的橋接或彙整名稱須等於此格"]
                if row not in out:
                    out.append(row)
        order = {c: n for n, c in enumerate(COLS)}
        out.sort(key=lambda r: (r[1] != sheet, r[1], int(re.sub("[A-Z]", "", r[2])), order.get(re.sub(r"\d", "", r[2]), 99),
                                r[2]))
        return out


def names_rows(ex, cm_all):
    """下游名稱（Interface／L1 上的具名範圍）中，每一格都單純轉接到本段兩頁的格、且對到同一個名稱者 → 名稱對照列。"""
    bycell = {(r[1], r[2]): r for r in cm_all if r[5] == "ok"}
    out = {m: [] for m in ORDER}
    for dname, (sh, c1, r1, c2_, r2) in sorted(ex.wb.names.items()):
        if sh not in c2.FACE:
            continue
        hits, n = [], 0
        for r in range(r1, r2 + 1):
            for c in range(c1, c2_ + 1):
                n += 1
                res = resolve(ex.wb, sh, c, r)
                if res["cls"] == "forward" and res["final"]:
                    fs, fc, fr = res["final"]
                    h = bycell.get((fs, f"{get_column_letter(fc)}{fr}"))
                    if h:
                        hits.append(h)
        if not hits or len(hits) != n or len({(h[0], h[3]) for h in hits}) != 1:
            continue
        common = None
        for h in hits:
            items = set(x for x in h[4].split(";") if x)
            common = items if common is None else common & items
        ref = f"{sh}!{get_column_letter(c1)}{r1}" + (f":{get_column_letter(c2_)}{r2}" if (c1, r1) != (c2_, r2) else "")
        out[hits[0][0]].append([dname, hits[0][3], ",".join(sorted(common)),
                                f"{ref}（{n} 格）逐格轉接到 {hits[0][1]}!{hits[0][2]} 起的同列各欄"])
    return out


def set_rows(path, rows, keyf):
    """同 append_rows，但鍵已存在而內容不同的列就地改寫（段 2F：橋接移除後更新模組登記與頁說明）。"""
    with open(path, encoding="utf-8") as fh:
        rd = list(csv.reader(fh))
    ncol = len(rd[0])
    new = {keyf(list(x)): list(x) + [""] * (ncol - len(x)) for x in rows}
    out = [new.pop(keyf(r), r) if r else r for r in rd[1:]]
    out += list(new.values())
    if out != rd[1:]:
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(rd[0])
            w.writerows(out)


def write_bridge(mod, rows):
    """橋接檔：有列才寫；沒有列就移除檔案。回傳模組登記表 inputs 欄要填的字。"""
    path = os.path.join(REPO, "data", "inputs", f"{mod}_bridge.csv")
    if rows:
        c2.write_inputs(path, rows)
        return f"{mod}_bridge"
    if os.path.exists(path):
        os.remove(path)
    return ""


def main(argv):
    wb = argv[0] if argv and argv[0].endswith(".xlsx") else c2.DEFAULT_WB
    # 借用段 2C 抽取器的版面表（只在本行程內擴充，不改檔）
    c2.ORDER[:] = ORDER
    c2.SHEET.update(SHEET)
    c2.PREFIX.update(PREFIX)
    c2.PAGES.update({m: dict(sheet=SHEET[m], sections=[]) for m in ORDER})
    c2.DIM_ORDER[:] = ["gen", "cost", "tier"]
    ex = Ex2(wb)
    ex.orphan_text = {}
    ex.dim_keys = c2.load_dim_keys()
    allmap = []
    for mod in ORDER:
        formulas, bridges, info, dups = ex.run(mod)
        cm = ex.cellmap(mod, info, dups)
        allmap += cm
        c2.write_inputs(os.path.join(REPO, "data", "inputs", f"{mod}.csv"), [])
        write_formulas(os.path.join(REPO, "data", "formulas", f"{mod}.csv"), formulas)
        extra = write_bridge(mod, bridges)
        set_rows(os.path.join(REPO, "data", "modules.csv"), [(mod, "", extra, MOD_NOTE[mod])], lambda r: r[0])
        set_rows(os.path.join(REPO, "data", "names", "_sheet_owner.csv"), [(SHEET[mod], mod, OWNER_NOTE[mod])],
                 lambda r: (r[0], r[1]))
        st = {}
        for r in cm:
            st[r[5]] = st.get(r[5], 0) + 1
        print(f"{mod}: 算式 {len(formulas)} 個；上游橋接 {len(bridges)} 列；對照 {st}")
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
