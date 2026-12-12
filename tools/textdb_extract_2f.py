"""從 v22.6 活頁簿抽出 Theory_Rev 頁，寫成文字資料庫模組 theory_rev；並把 Interface 上「另有運算」的下游名稱就地翻成算式（段 2F，搬家用）。

用法：python3 tools/textdb_extract_2f.py [活頁簿路徑]

本段的 A 項（橋接改成跨模組引用）不在本檔：做法是把 tools/textdb_extract_2d2.py、tools/textdb_extract_2e.py 的
「上游未搬」表清空後重跑那兩支工具。**重跑順序：2d2 → 2e → 2f**（2e 會重寫 amortize 的算式表與名稱對照，
本檔第 3 步再把 am_train_cost 與 IF_TrainCost_* 補回去；本檔可重跑、結果不變）。

重用段 2C、2D-2、2E 的抽取器（Ex、Ex2、Ex3 與翻譯器；本檔只以子類別擴充，沒有改 calc/）：
1. Theory_Rev：15 欄（5 世代 × 3 成本情境）→ gen、cost；Luna／Sol／Astra／Terra 四組寫法相同的列折成 tier。
   值與成本情境無關的列不帶 cost，多出來的欄是「重複格」（逐格翻譯並確認算式與主格相同）；
   五列寫法完全相同的「年持有成本」（第 14、32、50、113、72 列）是同一個名稱，後四列也是重複格。
   - Perf 第 98 列（每 GW 年產出；經 Interface 的 IF_TokGW_* 或直接讀）→ 本模組的彙整名稱 tr_tok_gw_year（gen, tier）：
     前四個世代讀 perf.tok_gw_year、Rubin Ultra 讀 perf.tok_gw_year_ru（同段 2D-2 的 fl_tok_gw_year）。
   - Interface 的 IF_HoldEcon（年持有成本）在 Interface 頁上另有運算（DC_Cost 第 55 列 ÷ CTL_GW）：比照段 2E，
     把 Interface 那一格的公式就地翻成算式放進 tr_hold_econ_year；測試另檢查算出的值等於 Interface 那 15 格。
   - 讀到尚未搬家的頁（Theory_Rev_Prod 等 _Prod 複本頁、Interface 上讀它們的 IFW_* 列）的格：機械凍結在
     data/inputs/theory_rev_bridge.csv（tag Derived；note 寫原算式與「待 X 搬家後改成算式」，X 由公式一路追到的未搬頁列出）。
2. Interface／L1 上「另有運算」的下游名稱（工作單 C 項；通例：Interface／L1 不另成模組，公式就地翻譯、放在最貼近的來源模組）：
   FACE_FORMULAS 列出本段處理的名稱。每一格的公式逐格翻成算式，各格必須翻出同一條算式；
   對照表以 status=face 記下「Interface 的格 → 模組、名稱、維度鍵」，tools/textdb_interface_map.py 據此判定名稱可由文字資料庫出值。
3. 放在既有模組（amortize）的就地翻譯算式：寫進該模組算式表與名稱對照的檔尾（已存在則就地更新）。

產出：data/inputs、formulas、names/theory_rev.csv、data/inputs/theory_rev_bridge.csv、tests/calc/textdb_2f_cellmap.csv；
data/formulas/amortize.csv、data/names/amortize.csv 各補一組列；data/modules.csv、data/names/_sheet_owner.csv 更新。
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
from textdb_extract_perf import clean  # noqa: E402
from textdb_extract_2a import write_formulas  # noqa: E402
from textdb_interface_map import read_csv, rel  # noqa: E402
from openpyxl.utils import column_index_from_string, get_column_letter  # noqa: E402

VER, TODAY = c2.VER, c2.TODAY
CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_2f_cellmap.csv")
MOD, PAGE = "theory_rev", "Theory_Rev"
ORDER = [MOD]
SHEET = {MOD: PAGE}
PREFIX = {MOD: "tr"}
MOD_NOTE = ("v22.6 Theory_Rev 頁搬家（段 2F）：每 GW 理論營收、全成本與理論毛利率（單一層級滿載與 1 GW 參考機隊）；讀 perf、serving、"
            "price_frontier、amortize、fleet_1gw、dc_cost；讀 _Prod 複本頁與 Interface 的 IFW_* 列（未搬）的格凍結在 theory_rev_bridge")
OWNER_NOTE = "段 2F（D、E 節與自我檢查列讀 _Prod 複本頁與 Interface 的 IFW_* 列，為凍結值，在 theory_rev_bridge）"
DIM_ORDER = ["gen", "cost", "tier", "task"]
TIERS = ["Luna", "Sol", "Astra", "Terra"]
COLS = d2.COLS

# 列 → (名稱, 維度, 折法)。維度："g" 世代、"gc" 世代×成本情境。
# 折法：tier＝四列依序為 Luna、Sol、Astra、Terra，折成 tier 維度；same＝各列寫法完全相同，是同一個名稱（後面的列是重複格）
ROWS = [
    ((10, 28, 46, 110), "tr_tok_gw_util", "g", "tier"),
    ((11, 29, 47, 111), "tr_rev_gw", "g", "tier"),
    ((12, 30, 48, 112), "tr_rev_gw_front", "g", "tier"),
    ((14, 32, 50, 113, 72), "tr_hold_econ_year", "gc", "same"),
    ((15, 33, 51, 114), "tr_rev_over_hold", "gc", "tier"),
    ((16, 34, 52, 115), "tr_rev_front_over_hold", "gc", "tier"),
    ((17, 35, 53, 116), "tr_serve_cost", "gc", "tier"),
    ((18, 36, 54, 117), "tr_full_cost_bu", "gc", "tier"),
    ((19, 37, 55, 118), "tr_full_cost_td", "gc", "tier"),
    ((20, 38, 56, 119), "tr_full_cost_default", "gc", "tier"),
    ((21, 39, 57, 120), "tr_gm_serve", "gc", "tier"),
    ((22, 40, 58, 121), "tr_gm_bu", "gc", "tier"),
    ((23, 41, 59, 122), "tr_gm_td", "gc", "tier"),
    ((24, 42, 60, 123), "tr_gm_default", "gc", "tier"),
    ((25, 43, 61, 124), "tr_gm_front_td", "gc", "tier"),
    ((64, 65, 66, 125), "tr_fleet_rev", "g", "tier"),
    ((67,), "tr_fleet_rev_total", "g", None),
    ((68, 69, 70, 126), "tr_fleet_rev_front", "g", "tier"),
    ((71,), "tr_fleet_rev_front_total", "g", None),
    ((73,), "tr_fleet_rev_over_hold", "gc", None),
    # D 節：營收實現（IFW_*_Life 的過渡別名）
    ((90,), "tr_rev_gw_life_luna", "gc", None), ((91,), "tr_rev_gw_life_sol", "gc", None),
    ((92,), "tr_rev_gw_life_astra", "gc", None), ((93,), "tr_fleet_rev_life", "gc", None),
    # 自我檢查：Interface 的 IF_*_Life 別名 vs IFW_*_Life
    ((96,), "tr_chk_life_alias_luna", "gc", None), ((97,), "tr_chk_life_alias_sol", "gc", None),
    ((98,), "tr_chk_life_alias_astra", "gc", None), ((99,), "tr_chk_life_alias_fleet", "gc", None),
    # E 節：_Prod 恆等式自我檢查
    ((102,), "tr_chk_prod_rev_luna", "gc", None), ((103,), "tr_chk_prod_rev_sol", "gc", None),
    ((104,), "tr_chk_prod_rev_astra", "gc", None), ((105,), "tr_chk_prod_front_luna", "gc", None),
    ((106,), "tr_chk_prod_front_sol", "gc", None), ((107,), "tr_chk_prod_front_astra", "gc", None),
]
TASK_LABEL_ROW = 77                     # C 節表頭（=Workload!C4…；v14.0 起本節的資料列已刪除，只剩表頭）
PERF_TOK_ROW = d2.PERF_TOK_ROW
TOK_HELPER = "tr_tok_gw_year"
# Interface 上另有運算、就地翻成本模組算式的名稱（本頁的公式讀到它）
THROUGH = {MOD: {"IF_HoldEcon": "tr_hold_econ_year"}}

# 工作單 C 項：Interface／L1 上另有運算的下游名稱 → 就地翻成算式。rows：(下游名稱, 固定座標)
FACE_FORMULAS = [
    dict(module=MOD, name="tr_fleet_rev_full_util", dims="g", rows=[("IFW_RevGWFleet_100", {})],
         what="機隊付費服務營收合計（OpenAI 有效單價）的 100% 利用率口徑＝tr_fleet_rev_total ÷ 基準利用率"),
    dict(module="amortize", name="am_train_cost", dims="gc",
         rows=[(f"IF_TrainCost_{t}", {"tier": t}) for t in TIERS],
         what="最終訓練成本（經濟口徑，依成本情境）＝最終訓練 GPU 小時 × 每 GPU 小時持有成本 ÷ 1000000；"
              "與 am_prog_cost（研發計畫成本，段 2E 就地翻譯）同一種寫法，所以放在 amortize"),
]

REF_RE = re.compile(r"(?:'([^']+)'|([A-Za-z_][A-Za-z0-9_]*))!\$?([A-Z]{1,3})\$?(\d+)(?::\$?([A-Z]{1,3})\$?(\d+))?"
                    r"|(?<![A-Za-z0-9_!.$])\$?([A-Z]{1,3})\$?(\d+)(?::\$?([A-Z]{1,3})\$?(\d+))?(?![A-Za-z0-9_(])"
                    r"|([A-Za-z_][A-Za-z0-9_.]*)")


def strip_outer(s):
    """整條算式被一對括號包住 → 去掉（就地翻譯的 Interface 公式放進外層算式時加的括號）。"""
    while s.startswith("(") and s.endswith(")"):
        depth, q = 0, False
        for i, ch in enumerate(s):
            if ch == '"':
                q = not q
            elif not q and ch == "(":
                depth += 1
            elif not q and ch == ")":
                depth -= 1
                if depth == 0 and i < len(s) - 1:
                    return s
        s = s[1:-1]
    return s


class Ex4(e2.Ex3):
    def __init__(self, wb_path):
        super().__init__(wb_path)
        self.through = {}        # 段 2E 的就地翻譯表（amortize）在本檔不用
        self.through2 = {}       # (頁, 格) → (模組, 名稱)
        for mod, names in THROUGH.items():
            for n, tname in names.items():
                sh, c1, r1, c2_, r2 = self.wb.names[n]
                for r in range(r1, r2 + 1):
                    for c in range(c1, c2_ + 1):
                        self.through2[(sh, f"{get_column_letter(c)}{r}")] = (mod, tname)
        self.thr2check = {}      # (頁, 格) → (模組, 名稱, 座標)
        self.fold2 = {}          # 名稱 → (列, 折法)
        self.owned = {r["sheet"] for r in read_csv(rel("data/names/_sheet_owner.csv"))} | {PAGE}
        self._unmig = {}

    # ------------------------------------------------------------ 版面
    def assign(self, mod):
        assert mod == MOD
        ws = self.wbf[PAGE]
        out, seen = [], {}
        sec = dict(tag=None, note=None, meta=[])
        for c in COLS:
            cc = self.col_coords(PAGE, c)
            for r, d in d2.LABEL_ROWS.items():
                out.append((f"{c}{r}", None, {d: cc[d]}, "label", sec))
            for r in d2.INDEX_ROWS:
                out.append((f"{c}{r}", None, dict(cc), "index", sec))
        for c, k in c2.TASKS:
            if ws[f"{c}{TASK_LABEL_ROW}"].value is not None:
                out.append((f"{c}{TASK_LABEL_ROW}", None, {"task": k}, "label", sec))
        for rows, name, dims, how in ROWS:
            self.fold2[name] = (rows, how)
            unit = clean(ws[f"B{rows[0]}"].value)
            for k, r in enumerate(rows):
                for c in COLS:
                    if ws[f"{c}{r}"].value is None:
                        continue
                    cc = self.col_coords(PAGE, c)
                    co = {"gen": cc["gen"]}
                    if "c" in dims:
                        co["cost"] = cc["cost"]
                    if how == "tier":
                        co["tier"] = TIERS[k]
                    key = (name, tuple(sorted(co.items())))
                    if key in seen:
                        self.dupmap[(PAGE, f"{c}{r}")] = seen[key]
                        continue
                    seen[key] = f"{c}{r}"
                    out.append((f"{c}{r}", name, co, unit, sec))
        return out

    # ------------------------------------------------------------ 參照解析
    def r_ref(self, sheet, col, row, ac, ar, ctx, _depth=0):
        cell = f"{col}{row}"
        mod = ctx["module"]
        if mod == MOD and sheet == "Perf" and row == PERF_TOK_ROW:
            return self.tok_helper(col, ctx)
        thr = self.through2.get((sheet, cell))
        if thr is not None and thr[0] == mod:
            got = self.tr.translate(self.wbf[sheet][cell].value, dict(ctx, sheet=sheet))
            self.thr2check[(sheet, cell)] = (mod, thr[1], dict(self.col_coords("Unit_Cost", col)))
            return f"({got})"
        return super().r_ref(sheet, col, row, ac, ar, ctx, _depth)

    def tok_helper(self, col, ctx):
        """Perf 第 98 列（每 GW 年產出）→ tr_tok_gw_year[gen, tier]；Rubin Ultra 欄讀 perf 的 _ru 名稱。"""
        g, t = self.wbv["Perf"][f"{col}6"].value, self.wbv["Perf"][f"{col}7"].value
        co = {"gen": self.di[("gen", g)], "tier": self.di[("tier", t)]}
        cell = f"{col}{PERF_TOK_ROW}"
        hit = self.ext.get(("Perf", cell))
        assert hit is not None and hit[0] == "perf" and hit[1] in ("tok_gw_year", d2.PERF_RU_NAME), (cell, hit)
        if hit[1] == d2.PERF_RU_NAME:
            self.ru_gen = co["gen"]
        rec = (MOD, "Perf", cell, TOK_HELPER, co)
        if rec not in self.upcheck:
            self.upcheck.append(rec)
        return self._name_text(dict(module=MOD, name=TOK_HELPER, coords=co), ctx)

    # ------------------------------------------------------------ 凍結格：一路追到的未搬頁
    def unmigrated(self, sheet, cell, stack=()):
        """公式引用（經 Interface／L1 與本頁）一路追下去碰到的、尚未搬家的計算頁。"""
        k = (sheet, cell)
        if k in self._unmig:
            return self._unmig[k]
        if sheet not in c2.FACE and sheet != PAGE:
            return set() if sheet in self.owned or sheet.startswith("SRC_") else {sheet}
        if k in stack:
            return set()
        f = self.wbf[sheet][cell].value
        out = set()
        if isinstance(f, str) and f.startswith("="):
            for m in REF_RE.finditer(re.sub(r'"[^"]*"', "", f)):
                if m.group(3):
                    s2, a, b = m.group(1) or m.group(2), (m.group(3), int(m.group(4))), (m.group(5), m.group(6))
                elif m.group(7):
                    s2, a, b = sheet, (m.group(7), int(m.group(8))), (m.group(9), m.group(10))
                else:
                    n = m.group(11)
                    if n not in self.wb.names:
                        continue
                    s2, c1, r1, c2_, r2 = self.wb.names[n]
                    a, b = (get_column_letter(c1), r1), (get_column_letter(c2_), r2)
                c1, r1 = column_index_from_string(a[0]), a[1]
                c2_ = column_index_from_string(b[0]) if b[0] else c1
                r2 = int(b[1]) if b[1] else r1
                if s2 not in c2.FACE and s2 != PAGE:
                    out |= self.unmigrated(s2, "A1")
                    continue
                for r in range(r1, r2 + 1):
                    for c in range(c1, c2_ + 1):
                        out |= self.unmigrated(s2, f"{get_column_letter(c)}{r}", stack + (k,))
        self._unmig[k] = out
        return out

    def bridge_row(self, sheet, cell, i, name, coords):
        row = super().bridge_row(sheet, cell, i, name, coords)
        f = self.wbf[sheet][cell].value
        wait = "、".join(sorted(self.unmigrated(sheet, cell))) or "Interface"
        row["note_zh"] = f"過渡期凍結（{i['why']}）；待 {wait} 搬家後改成算式；活頁簿算式 {f}"
        return row

    # ------------------------------------------------------------ 一頁
    def run(self, mod):
        formulas, bridges, bridge_rows, info, dups = super().run(mod)
        assert not bridge_rows, bridge_rows[:2]          # 本頁沒有「上游值橋接」；凍結的是本頁的格（bridges）
        for f in formulas:
            f["expr"] = strip_outer(f["expr"])
            rows, how = self.fold2.get(f["name"], ((), None))
            if how == "tier":
                f["note_zh"] = (f"{VER} {PAGE} 第 {'、'.join(str(r) for r in rows)} 列（依序為 Luna、Sol、Astra、Terra，"
                                f"折成 tier 維度）；" + f["note_zh"])
            elif how == "same":
                f["note_zh"] = (f"{VER} {PAGE} 第 {'、'.join(str(r) for r in rows)} 列（各列寫法相同，是同一個數字）；"
                                + f["note_zh"])
            if f["name"] in THROUGH[MOD].values():
                f["note_zh"] += "；讀 Interface 的格在 Interface 頁上另有運算，該公式已就地翻成本算式（段 2F）"
        unit = clean(self.wbf["Perf"][f"B{PERF_TOK_ROW}"].value)
        helper = dict(name=TOK_HELPER, dims="gen,tier",
                      expr=f'where(gen == "{self.ru_gen}", perf.{d2.PERF_RU_NAME}, perf.tok_gw_year)', unit=unit,
                      note_zh=f"{VER} Perf 第 {PERF_TOK_ROW} 列（每 GW 年產出；{PAGE} 經 Interface 的 IF_TokGW_* 與 Perf!C98:V98 讀取）："
                              f"前四個世代讀 perf.tok_gw_year（gen 以 dims.csv 的對應接到 chip），{self.ru_gen} 讀 perf.{d2.PERF_RU_NAME}")
        return [helper] + formulas, bridges, info, dups

    def cellmap(self, mod, info, dups):
        up, self.upcheck, self.thrcheck = self.upcheck, [], []
        out = super().cellmap(mod, info, dups)
        self.upcheck = up
        for m, sh, cell, name, co in up:
            out.append([mod, sh, cell, name, ";".join(f"{d}={v}" for d, v in co.items()), "upstream",
                        "上游格（不屬本頁）：本模組的彙整名稱須等於此格"])
        for (sh, cell), (m, name, co) in sorted(self.thr2check.items(), key=lambda kv: column_index_from_string(
                re.sub(r"\d", "", kv[0][1]))):
            out.append([mod, sh, cell, name, ";".join(f"{d}={v}" for d, v in co.items()), "upstream",
                        "上游格（Interface 上另有運算，公式已就地翻成本模組的算式）：本模組的名稱須等於此格"])
        return out

    # ------------------------------------------------------------ 工作單 C 項：Interface 的公式就地翻成算式
    def face(self, spec):
        """→ (算式列, 對照列, 名稱對照列)。每一格逐格翻譯；各格必須翻出同一條算式。"""
        mod, name, dims = spec["module"], spec["name"], spec["dims"]
        exprs, cm, names, units, first = {}, [], [], set(), None
        for ext_name, extra in spec["rows"]:
            sh, c1, r1, c2_, r2 = self.wb.names[ext_name]
            assert sh in c2.FACE and r1 == r2, (ext_name, sh)
            units.add(clean(self.wbf[sh][f"B{r1}"].value))
            for c in range(c1, c2_ + 1):
                col = get_column_letter(c)
                cc = self.col_coords("Unit_Cost", col)      # Interface C:Q 與 Unit_Cost C:Q 同一套 15 欄
                co = {"gen": cc["gen"]}
                if "c" in dims:
                    co["cost"] = cc["cost"]
                co.update(extra)
                f = self.wbf[sh][f"{col}{r1}"].value
                first = first or (ext_name, f"{sh}!{col}{r1}", f)
                got = strip_outer(self.tr.translate(f, dict(module=mod, sheet=sh, coords=co, orient={})))
                exprs.setdefault(got, []).append(f"{sh}!{col}{r1}")
                cm.append([mod, sh, f"{col}{r1}", name, ";".join(f"{d}={v}" for d, v in {**cc, **extra}.items()), "face",
                           f"Interface 上另有運算的格（{ext_name}）：公式已就地翻成 {mod}.{name}，算出的值須等於此格"])
            ref = f"{sh}!{get_column_letter(c1)}{r1}:{get_column_letter(c2_)}{r2}"
            names.append([ext_name, name, ",".join(f"{d}={v}" for d, v in sorted(extra.items())),
                          f"{ref}（{c2_ - c1 + 1} 格）在 {sh} 頁上另有運算，公式已就地翻成算式（段 2F）"])
        assert len(exprs) == 1, f"{name}：各格翻出不同的算式 {list(exprs.items())[:3]}"
        assert len(units) == 1, units
        alld = sorted({d for r in cm for d in (x.split("=")[0] for x in r[4].split(";"))} - ({"cost"} if "c" not in dims else set()),
                      key=DIM_ORDER.index)
        row = dict(name=name, dims=",".join(alld), expr=next(iter(exprs)), unit=units.pop(),
                   note_zh=f"{VER} Interface 的 {'、'.join(n for n, _ in spec['rows'])}（{first[1]} 起；在 Interface 頁上另有運算，"
                           f"公式就地翻成算式，段 2F）：{spec['what']}；原算式（首格）：{first[2]}")
        return row, cm, names


def upsert_csv(path, header, rows, sort=False):
    """把 rows（依第一欄為鍵）寫進 path：已存在的鍵就地更新、沒有的加在檔尾。"""
    with open(path, encoding="utf-8", newline="") as fh:
        rd = list(csv.reader(fh))
    assert rd[0] == header, (path, rd[0])
    new = {r[0]: [str(x) for x in r] for r in rows}
    out = [new.pop(r[0], r) for r in rd[1:]]
    out += list(new.values())
    if sort:
        out.sort()
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows(out)


def main(argv):
    # 段 F2：本頁凍結的 210 格已改成算式並搬到 theory_rev_prod（tools/textdb_extract_prodF2.py）。本工具不知道這件事，
    # 重跑會把那些格重新凍結回 theory_rev_bridge，所以對照表已有 moved 的格時直接停下。
    if os.path.exists(CELLMAP):
        with open(CELLMAP, encoding="utf-8") as fh:
            if any(r["status"] == "moved" for r in csv.DictReader(fh)):
                raise SystemExit("段 2F 的格已有一部分由段 F2 搬到 theory_rev_prod；本工具重跑會把它們重新凍結，已停止（未寫檔）。")
    wb = argv[0] if argv and argv[0].endswith(".xlsx") else c2.DEFAULT_WB
    # 借用前幾段抽取器的版面表（只在本行程內擴充，不改檔）
    for m in (c2, d2, e2):
        m.ORDER[:] = ORDER
        m.SHEET.update(SHEET)
    c2.PREFIX.update(PREFIX)
    c2.PAGES.update({MOD: dict(sheet=PAGE, sections=[])})
    c2.DIM_ORDER[:] = DIM_ORDER
    e2.DIM_ORDER[:] = DIM_ORDER
    d2.UPSTREAM.clear()
    ex = Ex4(wb)
    ex.orphan_text = {}
    ex.dim_keys = c2.load_dim_keys()
    formulas, frozen, info, dups = ex.run(MOD)
    cm = ex.cellmap(MOD, info, dups)
    face_names = {}
    for spec in FACE_FORMULAS:
        row, fcm, fnames = ex.face(spec)
        cm += fcm
        face_names.setdefault(spec["module"], []).extend(fnames)
        if spec["module"] == MOD:
            formulas.append(row)
        else:   # 既有模組：補在該模組算式表檔尾
            upsert_csv(os.path.join(REPO, "data", "formulas", f"{spec['module']}.csv"),
                       ["name", "dims", "expr", "unit", "note_zh"],
                       [[row[k] for k in ("name", "dims", "expr", "unit", "note_zh")]])
        print(f"就地翻譯 {spec['module']}.{row['name']}（{len(fcm)} 格；{len(fnames)} 個名稱）：{row['expr']}")
    c2.write_inputs(os.path.join(REPO, "data", "inputs", f"{MOD}.csv"), [])
    write_formulas(os.path.join(REPO, "data", "formulas", f"{MOD}.csv"), formulas)
    extra = d2.write_bridge(MOD, frozen)
    d2.set_rows(os.path.join(REPO, "data", "modules.csv"), [(MOD, "", extra, MOD_NOTE)], lambda r: r[0])
    d2.set_rows(os.path.join(REPO, "data", "names", "_sheet_owner.csv"), [(PAGE, MOD, OWNER_NOTE)], lambda r: (r[0], r[1]))
    st = {}
    for r in cm:
        st[r[5]] = st.get(r[5], 0) + 1
    print(f"{MOD}: 算式 {len(formulas)} 個；本頁凍結 {len(frozen)} 列；對照 {st}")
    why = {}
    for cell, i in info.items():
        if i["kind"] in ("frozen", "frozen_text"):
            why.setdefault((i["name"], "、".join(sorted(ex.unmigrated(PAGE, cell)))), []).append(cell)
    for (name, wait), cells in why.items():
        print(f"   凍結 {name}（{len(cells)} 格，{cells[0]} 起）：待 {wait}")
    # 名稱對照：Interface／L1 上逐格轉接到本頁同一個名稱的具名範圍（段 2D-2 的做法）＋就地翻譯的名稱
    nm = d2.names_rows(ex, cm)[MOD] + face_names.pop(MOD, [])
    with open(os.path.join(REPO, "data", "names", f"{MOD}.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["ext_name", "name", "select", "note_zh"])
        w.writerows(sorted(nm))
    print(f"{MOD}: 下游名稱對照 {len(nm)} 個")
    for mod, rows in face_names.items():
        upsert_csv(os.path.join(REPO, "data", "names", f"{mod}.csv"), ["ext_name", "name", "select", "note_zh"], rows, sort=True)
        print(f"{mod}: 下游名稱對照補 {len(rows)} 個")
    with open(CELLMAP, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["module", "sheet", "cell", "name", "coords", "status", "note_zh"])
        w.writerows(cm)


if __name__ == "__main__":
    main(sys.argv[1:])
