"""從 v22.6 活頁簿抽出「Cap_In B 段」與「Alloc_In κ 推導表中讀 Alloc、Sens_Perf 的格」，寫成文字資料庫（段 B，搬家用）。

用法：python3 tools/textdb_extract_capb.py [活頁簿路徑] [--probe]
      --probe：只列出 Interface／L1 上「另有運算、且讀到本段模組」的格（用來維護下方 FACES 表），不寫檔。

兩個新模組（依序；都排在 alloc 之後）：
1. cap_in_b：Cap_In 頁上原本凍結在 cap_in_bridge.csv 的格（含文字結果格），現在 alloc、cap_in_px、theory_rev 已在文字資料庫，
   機械判定：每一個凍結格都試翻一次，翻得出來的就搬（遞移：讀到翻不出來的格也算翻不出來）。翻不出來的留在 cap_in_bridge.csv。
   另把第 268 列整列（C 欄原在 cap_in 是算式、D–F 欄凍結，四欄共用名稱 ci_r268）移到本模組；cap_in 不再有 ci_r268。
2. alloc_in_b：Alloc_In 頁 κ 推導表中凍結的格，同樣機械判定。Alloc_In 排在 alloc 之前，讀 Alloc 的格不能留在 alloc_in（會循環），
   所以另成一個排在 alloc 之後的小模組。併入段 E（sens_perf）之後，只讀 Sens_Perf 的格也翻得出來，一併搬入；
   讀 D37（留在 alloc_in_bridge，見 KEEP）的格仍凍結。
名稱：沿用段 2C 的名稱（ci_r<列號>、具名範圍小寫、ai_rq_*），只是換了模組。
Interface／L1 上另有運算、且讀到本段模組的格（FACES）：公式就地翻成算式放在本段模組（對照表 status=face）。

沿用段 A 的抽取器（tools/textdb_extract_alloca.py 的 ExA），沒有改它，也沒有改 calc/。
同時更新段 2C 的檔（只動搬走的格）：cap_in_bridge.csv、alloc_in_bridge.csv 移除搬走的列；textdb_2c_cellmap.csv 標 moved；
data/names/cap_in.csv、alloc_in.csv 指到已搬名稱的列改記「未對應」；data/formulas/cap_in.csv 移除 ci_r268。
產出：data/formulas、inputs、names/<模組>.csv、tests/calc/textdb_capb_cellmap.csv；modules.csv、_sheet_owner.csv 只在檔尾追加。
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
import textdb_extract_alloca as ax  # noqa: E402
from textdb_extract_perf import clean  # noqa: E402
from textdb_extract_2a import append_rows, write_formulas  # noqa: E402
from textdb_interface_map import resolve, read_csv, rel  # noqa: E402
from xl_translate import Untranslatable  # noqa: E402
from openpyxl.utils import column_index_from_string, get_column_letter  # noqa: E402

VER = c2.VER
CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_capb_cellmap.csv")
ORDER = ["cap_in_b", "alloc_in_b"]
SHEET = {"cap_in_b": "Cap_In", "alloc_in_b": "Alloc_In"}
SRC_MOD = {"cap_in_b": "cap_in", "alloc_in_b": "alloc_in"}
PREFIX = {"cap_in_b": "cb", "alloc_in_b": "aib"}
MOD_NOTE = {
    "cap_in_b": "v22.6 Cap_In 頁 B 段（段 B）：讀 Alloc 核心的公式格（段 2C 當時凍結），加上第 268 列整列；"
                "讀 alloc、cap_in、cap_in_px、price_frontier 等；排在 alloc 之後；沒有輸入與橋接"
                "（仍等 _Prod 複本頁的格留在 cap_in_bridge）",
    "alloc_in_b": "v22.6 Alloc_In 頁 κ 推導表中讀 Alloc、Sens_Perf 的格（段 B）：Alloc_In 排在 alloc 之前，這幾格讀 Alloc 的需求 token"
                  "或 sens_perf 的每 token GPU 秒，所以另成排在後面的小模組；沒有輸入與橋接（讀 D37 的格仍在 alloc_in_bridge）",
}
OWNER = [
    ("Cap_In", "cap_in_b", "段 B（B 段：讀 Alloc 核心的凍結格改成算式；第 268 列整列由 cap_in 移來）"),
    ("Alloc_In", "alloc_in_b", "段 B（κ 推導表中讀 Alloc、Sens_Perf 的格改成算式）"),
]
DIM_ORDER = ["chip", "tier", "gen", "rqt", "mper"]
# 留在原橋接檔的格：Alloc_In D37（=B4_CacheHit，讀 Cap_In）在 alloc_in 裡與 D38:D40 三個輸入共用名稱 ai_rq_chi，
# 搬走要改 alloc_in 的算式與結果（待 Project 判斷）；F37 讀它，所以 F37 與其下游（G37、H38:I40、H41、H42）仍凍結。
KEEP = {"alloc_in_b": {"D37"}}
ROW_MOVE = {"cap_in_b": {"C268": "ci_r268"}}       # 原在 cap_in 是算式的格，整列移到本段模組：格 → cap_in 的算式名稱

# Interface／L1 上就地翻成算式的格：(模組, 頁, 主格, 名稱, 重複格)。由 --probe 列出後手寫名稱。
FACES = [
    ("cap_in_b", "L1", "E80", "l1_mapi_lo", []),              # L1_MAPI 的低／高：MIN／MAX(Cap_In 第 144 列 D、E 欄)；Cap_In B 段回讀
    ("cap_in_b", "L1", "F80", "l1_mapi_hi", []),
    ("cap_in_b", "L1", "D74", "l1_gap_product", []),
    ("cap_in_b", "L1", "E74", "l1_gap_product_lo", []),
    ("cap_in_b", "L1", "F74", "l1_gap_product_hi", []),
    ("cap_in_b", "L1", "D111", "l1_gap_unexplained", []),
    ("cap_in_b", "L1", "E111", "l1_gap_unexplained_lo", []),
    ("cap_in_b", "L1", "F111", "l1_gap_unexplained_hi", []),
    ("cap_in_b", "L1", "D93", "l1_price_req_be", []),
    ("cap_in_b", "L1", "E93", "l1_price_req_be_lo", []),
    ("cap_in_b", "L1", "F93", "l1_price_req_be_hi", []),
    ("cap_in_b", "L1", "D133", "l1_tok_ledger_2026q2", []),
    ("cap_in_b", "L1", "E133", "l1_tok_ledger_2026q2_lo", []),   # 文字「無區間（…）」
    ("cap_in_b", "L1", "F133", "l1_tok_ledger_2026q2_hi", []),
    # 主值在 cap_in_b 的 L1 列，其「外部低／外部高」欄（快照會讀）：算式格與文字常數「—」
    # 段 F2：Cap_In 第 119 列（L1_MFleet）解凍後，L1_PriceRealFleet（L1_PriceReqBE 的外部低／高欄 M93、N93 轉接到它）
    ("cap_in_b", "L1", "D91", "l1_price_real_fleet", []),
    ("cap_in_b", "L1", "M70", "l1_gap_prompt_ext", ["N70"]),
    ("cap_in_b", "L1", "M90", "l1_ext_none", ["N90", "M111", "N111", "M116", "N116", "M133", "N133", "M138", "N138",
                                              "M139", "N139", "M140", "N140"]),
]


class TranslatorB(c2.Translator2C):
    """段 2C 的翻譯器另加三種寫法（都只是把 Excel 的範圍函式展開成明列的項；沒有改 calc/）：
    1. INDEX(範圍, 列, 欄) 兩個索引都是數字 → 直接指到那一格（原本只支援單列範圍）。
    2. SUMPRODUCT(布林式 * 布林式)（例 ISTEXT(甲範圍) * (乙範圍 > 0)）→ 逐項 where(and(…, …), 1, 0) 相加。
    3. SUMPRODUCT(甲範圍, 乙範圍) 的格可能是文字時（該格公式會回傳文字）→ 逐項 where(and(isnum(甲), isnum(乙)), 甲 * 乙, 0)，
       同 Excel「非數值當 0」的規則。"""

    def emit(self, n, ctx):
        if n[0] == "cell":
            return self.ex.r_ref(n[1], n[2], n[3], True, True, ctx), 9
        return super().emit(n, ctx)

    def _ranges(self, n, ctx, out):
        if n[0] == "ref":
            cells = self._cells(n, ctx)
            if cells is not None and len(cells) > 1:
                out.append(cells)
        for x in n[1:]:
            if isinstance(x, tuple):
                self._ranges(x, ctx, out)
            elif isinstance(x, list):
                for y in x:
                    self._ranges(y, ctx, out)

    def _at(self, n, ctx, i):
        if n[0] == "ref":
            cells = self._cells(n, ctx)
            if cells is not None and len(cells) > 1:
                return ("cell",) + tuple(cells[i])
            return n
        return tuple(self._at(x, ctx, i) if isinstance(x, tuple) else
                     [self._at(y, ctx, i) for y in x] if isinstance(x, list) else x for x in n)

    @staticmethod
    def _factors(n):
        if n[0] == "paren":
            return TranslatorB._factors(n[1])
        if n[0] == "bin" and n[1] == "*":
            return TranslatorB._factors(n[2]) + TranslatorB._factors(n[3])
        return [n]

    def _maybe_text(self, sh, c, r):
        f = self.ex.wbf[sh][f"{c}{r}"].value
        return isinstance(f, str) and (not f.startswith("=") or '"' in f or "AL_UnavailTxt" in f)

    def call(self, f, args, ctx):
        if f == "INDEX" and len(args) == 3 and args[1][0] == "num" and args[2][0] == "num" and args[0][0] in ("ref", "name"):
            cells = self._cells(args[0], ctx)
            if cells is None:
                raise Untranslatable("INDEX 第一個參數須為範圍")
            ncol = len({c for _, c, _ in cells})
            i = (int(float(args[1][1])) - 1) * ncol + int(float(args[2][1])) - 1
            if not 0 <= i < len(cells):
                raise Untranslatable("INDEX 索引超出範圍")
            return self.ex.r_ref(*cells[i], True, True, ctx)
        if f == "SUMPRODUCT" and len(args) == 1 and args[0][0] not in ("ref", "name"):
            rs = []
            self._ranges(args[0], ctx, rs)
            if not rs or len({len(x) for x in rs}) != 1:
                raise Untranslatable("SUMPRODUCT(運算式) 的各範圍須等長")
            fac = self._factors(args[0])
            if not all(x[0] == "call" and x[1] in ("ISTEXT", "ISNUMBER", "NOT") or
                       (x[0] == "paren" and x[1][0] == "bin" and x[1][1] in ("<", ">", "<=", ">=", "=", "<>")) or
                       (x[0] == "bin" and x[1] in ("<", ">", "<=", ">=", "=", "<>")) for x in fac):
                raise Untranslatable("SUMPRODUCT(運算式) 只支援布林式相乘")
            terms = []
            for i in range(len(rs[0])):
                conds = [self.emit(self._at(x, ctx, i), ctx)[0] for x in fac]
                terms.append(f"where({'and(' + ', '.join(conds) + ')' if len(conds) > 1 else conds[0]}, 1, 0)")
            return "(" + " + ".join(terms) + ")"
        if f == "SUMPRODUCT" and len(args) == 2 and all(a[0] in ("ref", "name") for a in args):
            ca, cb = self._cells(args[0], ctx), self._cells(args[1], ctx)
            if ca and cb and len(ca) == len(cb) and any(self._maybe_text(*x) for x in ca + cb):
                terms = []
                for a, b in zip(ca, cb):
                    xa, xb = self.ex.r_ref(*a, True, True, ctx), self.ex.r_ref(*b, True, True, ctx)
                    guard = [f"isnum({x})" for x, cell in ((xa, a), (xb, b)) if self._maybe_text(*cell)]
                    g = guard[0] if len(guard) == 1 else "and(" + ", ".join(guard) + ")"
                    terms.append(f"where({g}, {xa} * {xb}, 0)" if guard else f"{xa} * {xb}")
                return "(" + " + ".join(terms) + ")"
        return super().call(f, args, ctx)


class ExB(ax.ExA):
    def __init__(self, wb_path):
        super().__init__(wb_path)
        self.tr = TranslatorB(self)
        self.cand, self.force = {}, set()
        for mod in ORDER:
            src = SRC_MOD[mod]
            self.cand[mod] = {r["cell"] for r in self.cm2c if r["module"] == src and
                              (r["status"] == "bridge" or
                               (r["status"] == "untranslated" and r["note_zh"].split("｜")[0] in ("B", "frozen")) or
                               (r["status"] == "moved" and f"{mod}." in r["note_zh"]))} | set(ROW_MOVE.get(mod, {}))
            self.cand[mod] -= KEEP.get(mod, set())

    def face_cells(self):
        return [dict(module=m, sheet=sh, cell=c, name=n, coords={}, dups=list(d)) for m, sh, c, n, d in FACES]

    def assign(self, mod):
        ws = self.wbf[SHEET[mod]]
        out = []
        for cell, name, co, unit, sec in c2.Ex.assign(self, SRC_MOD[mod]):
            v = ws[cell].value
            if cell in self.cand[mod] and name and isinstance(v, str) and v.startswith("="):
                if name in self.force:      # 同列只有部分欄翻得出來 → 每格一個純量名稱（同段 2C 的分拆寫法）
                    name, co = f"{name}_{'_'.join(k.lower() for k in co.values())}", {}
                out.append((cell, name, co, unit, sec))
        return out

    def run(self, mod):
        for _ in range(3):
            inputs, formulas, bridges, info = c2.Ex.module(self, mod)
            fx = {c for c, i in info.items() if i["kind"] == "fx"}
            keep = {info[c]["name"] for c in fx}
            bad = {i["name"] for c, i in info.items() if c not in fx} & keep
            if not bad:
                break
            self.force |= bad
            for c in info:
                del self.asg[(SHEET[mod], c)]
        assert not bad, f"{mod}：同一名稱部分格翻不出來 {bad}"
        formulas = [f for f in formulas if f["name"] in keep]
        left = {c: i for c, i in info.items() if c not in fx}
        info = {c: i for c, i in info.items() if c in fx}
        for f in formulas:
            f["dims"] = ",".join(d for d in DIM_ORDER if d in f["dims"].split(","))
        formulas += self.face_formulas(mod)
        pre = PREFIX[mod] + "_src_"
        text = " ".join(f["expr"] for f in formulas)
        inputs = [v for k, v in self.operands.items() if k.startswith(pre) and re.search(rf"(?<![a-z0-9_.]){k}(?![a-z0-9_])", text)]
        return inputs, formulas, left, info

    def cellmap(self, mod, info):
        sheet = SHEET[mod]
        out = []
        for cell, i in info.items():
            co = ";".join(f"{d}={v}" for d, v in i["coords"].items())
            out.append([mod, sheet, cell, i["name"], co, "ok", ""])
        for f in self.faces:
            if f["module"] != mod:
                continue
            out.append([mod, f["sheet"], f["cell"], f["name"], "", "face",
                        f"{f['sheet']} 頁上的格：公式已就地翻成 {mod}.{f['name']}，算出的值須等於此格"])
            for d in f["dups"]:
                out.append([mod, f["sheet"], d, f["name"], "", "face", f"重複格：內容同 {f['cell']}，同樣對到 {mod}.{f['name']}"])
        out.sort(key=lambda r: (r[1] != sheet, r[1], ax.a1split(r[2])[1], column_index_from_string(ax.a1split(r[2])[0])))
        return out

    # ------------------------------------------------------------ 找出該放在本段的 Interface／L1 格
    def probe(self):
        """快照會讀、目前還不能出值的 Interface／L1「另有運算」格：試翻；翻得出來且讀到本段模組的格才屬本段。"""
        seen, out = set(), []
        for r in read_csv(rel("data/names/_interface_map_cells.csv")):
            sh, cell = r["cell"].split("!")
            if r["textdb"] or sh not in c2.FACE or (sh, cell) in seen or not r["formula"]:
                continue
            seen.add((sh, cell))
            res = resolve(self.wb, sh, column_index_from_string(ax.a1split(cell)[0]), ax.a1split(cell)[1])
            if res["cls"] != "operation":
                continue
            ts, tc, trow = res["final"] or (sh, column_index_from_string(ax.a1split(cell)[0]), ax.a1split(cell)[1])
            tcell = f"{get_column_letter(tc)}{trow}"
            for mod in ORDER:
                self.deps = set()
                try:
                    x = self.tr.translate(self.wbf[ts][tcell].value, dict(module=mod, sheet=ts, coords={}, orient={}))
                except (c2.Freeze, Untranslatable) as z:
                    x, why = None, str(z)
                deps, self.deps = self.deps, None
                if x is not None and any(self.asg[d]["kind"] != "fx" for d in deps):
                    x, why = None, "讀到仍凍結的格"
                if x is not None:
                    mods = sorted({self.asg[d]["module"] for d in deps})
                    out.append((r["ext_name"], r["role"], f"{sh}!{cell}", f"{ts}!{tcell}", mods, x))
                    break
            else:
                out.append((r["ext_name"], r["role"], f"{sh}!{cell}", f"{ts}!{tcell}", None, why))
        return out


def names_rows(ex, cm_all):
    bycell = {(r[1], r[2]): r for r in cm_all if r[5] in ("ok", "face")}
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


def _rw(path, fn):
    with open(path, encoding="utf-8") as fh:
        rd = csv.DictReader(fh)
        cols, rows = rd.fieldnames, list(rd)
    rows = fn(cols, rows)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def patch_src(ex, mod, moved):
    """moved：{格: 本段名稱}。只動這些格在段 2C 各檔裡的列。回傳（橋接移除列數, 改名）。"""
    src, sheet = SRC_MOD[mod], SHEET[mod]
    stat = dict(removed=0, renamed={})
    gone = set(ROW_MOVE.get(mod, {}).values())

    def bridge(cols, rows):
        addr = lambda r: re.search(rf"活頁簿 {sheet}!([A-Z]+\d+)", r["source"]).group(1)  # noqa: E731
        gone.update(r["name"] for r in rows if addr(r) in moved)
        dimcols = [c for c in cols if c in ("chip", "mper", "rqt")]
        keep = []
        for r in rows:
            if addr(r) in moved:
                stat["removed"] += 1
                continue
            if r["name"] in gone and any(r[d] for d in dimcols):
                new = r["name"] + "_" + "_".join(r[d].lower() for d in dimcols if r[d])
                stat["renamed"][addr(r)] = (r["name"], new)
                r = dict(r, name=new, **{d: "" for d in dimcols})
                r["note_zh"] += f"；段 B：同列其他欄已搬到 {mod}，本格改為純量名稱 {new}"
            keep.append(r)
        return keep
    _rw(os.path.join(REPO, "data", "inputs", f"{src}_bridge.csv"), bridge)
    for r in ex.cm2c:
        if r["module"] != src:
            continue
        if r["cell"] in moved:
            r.update(name="", coords="", status="moved",
                     note_zh=f"段 B：改由 {mod}.{moved[r['cell']]} 算出（見 textdb_capb_cellmap.csv）")
        elif r["cell"] in stat["renamed"]:
            r.update(name=stat["renamed"][r["cell"]][1], coords="")

    def names(cols, rows):
        for r in rows:
            if r["name"] in gone:
                r.update(name="", select="", note_zh=r["note_zh"].split("；")[0] + f"；未對應（段 B 起全部或部分格改由 {mod} 算出）")
        return rows
    _rw(os.path.join(REPO, "data", "names", f"{src}.csv"), names)
    drop = set(ROW_MOVE.get(mod, {}).values())
    if drop:
        _rw(os.path.join(REPO, "data", "formulas", f"{src}.csv"), lambda cols, rows: [r for r in rows if r["name"] not in drop])
    return stat


def main(argv):
    wb = argv[0] if argv and argv[0].endswith(".xlsx") else c2.DEFAULT_WB
    c2.ORDER[:] = ORDER
    c2.SHEET.clear()
    c2.SHEET.update(SHEET)
    c2.PREFIX.update(PREFIX)
    c2.PAGES.update({m: dict(sheet=SHEET[m], sections=[]) for m in ORDER})
    c2.DIM_ORDER[:] = DIM_ORDER
    ex = ExB(wb)
    ex.orphan_text = {}
    ex.dim_keys = c2.load_dim_keys()
    ex.register_faces()
    probe = "--probe" in argv
    allmap, res = [], {}
    for mod in ORDER:
        inputs, formulas, left, info = ex.run(mod)
        res[mod] = (inputs, formulas, left, info)
        nface = sum(1 + len(f["dups"]) for f in ex.faces if f["module"] == mod)
        print(f"{mod}: 輸入 {len(inputs)} 列；算式 {len(formulas)} 個；解凍 {len(info)} 格；仍凍結或未搬 {len(left)} 格；Interface／L1 {nface} 格")
        for c, i in sorted(left.items(), key=lambda t: (ax.a1split(t[0])[1], t[0])):
            print(f"   留 {c} {i['kind']} {sorted(i.get('sheets', ()))} {i.get('why', '')[:110]}")
    print("就地翻進算式（沒有另取名稱）的 Interface／L1 格：", sorted(f"{s}!{c}" for s, c in ex.inlined))
    if probe:
        for p in ex.probe():
            if p[4]:
                print("PROBE", p[0], p[1], p[2], "→", p[3], p[4], p[5][:160])
        return
    for mod in ORDER:
        inputs, formulas, left, info = res[mod]
        cm = ex.cellmap(mod, info)
        allmap += cm
        c2.write_inputs(os.path.join(REPO, "data", "inputs", f"{mod}.csv"), inputs)
        write_formulas(os.path.join(REPO, "data", "formulas", f"{mod}.csv"), formulas)
        append_rows(os.path.join(REPO, "data", "modules.csv"), [(mod, "", "", MOD_NOTE[mod])], lambda r: r[0])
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
    for mod in ORDER:
        st = patch_src(ex, mod, {c: i["name"] for c, i in res[mod][3].items()})
        print(f"{SRC_MOD[mod]}_bridge 移除 {st['removed']} 列；改名 {sorted(v[1] for v in st['renamed'].values())}")
    with open(ax.CELLMAP_2C, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["module", "sheet", "cell", "name", "coords", "status", "note_zh"], lineterminator="\n")
        w.writeheader()
        w.writerows(ex.cm2c)


if __name__ == "__main__":
    main(sys.argv[1:])
