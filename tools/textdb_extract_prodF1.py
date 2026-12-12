"""從 v22.6 活頁簿抽出「生產折減複本組」上半五頁，寫成文字資料庫模組（段 F1，搬家用；不改任何數值）。

用法：python3 tools/textdb_extract_prodF1.py [活頁簿路徑]

五頁（拆段規劃書 docs/plan/20261212_Alloc拆段規劃.md 第 3.2、6 節的 F1）：
  Perf_Prod        → 模組 perf_prod        （主頁 Perf，主模組 perf）
  Perf_Batch_Prod  → 模組 perf_batch_prod  （主頁 Perf_Batch，主模組 perf_batch）
  Training_Prod    → 模組 training_prod    （主頁 Training，主模組 training）
  Unit_Cost_Prod   → 模組 unit_cost_prod   （主頁 Unit_Cost，主模組 unit_cost）
  Interface_Prod   → 不另成模組（規劃書：當名稱對應）；每一格記在對照表，指到上列模組的名稱

_Prod 頁的版面（各頁 A2 的說明）：與主頁同位置的鏡像，只含「從折減開關算到 _Prod 輸出」那條鏈上的列。
  左半（C 欄起）＝套上生產折減開關 CTL_ProdDerate（Serving!C28）的結果；
  右半（X 欄起）＝自我檢查副本，折減改回 Serving!C18，應等於主頁（活頁簿 Checks X1）。

寫檔前的核對（任何一項不成立就停，不寫檔）：
  1. 第 4–7 列與 A、B 欄的公式都是 =主頁!同一格（表頭與索引的轉接）。
  2. 其餘每一個公式格：把公式裡的「本頁!」「主頁!」去掉、把別的「X_Prod!」換成「X!」之後，與主頁同一格的公式逐字相同；
     唯一例外是折減開關列（Perf_Prod、Perf_Batch_Prod 第 50 列）：左半 =CTL_ProdDerate、主頁 =Serving!$C$18。
  3. 引用的去向正確：讀「本頁!」的列一定在鏈上；讀「主頁!」的列一定不在鏈上；讀別的 _Prod 頁的列一定在那一頁的鏈上；
     讀到某個主頁、而它的 _Prod 頁在鏈上有同一列（漏改讀）→ 錯。
  4. 右半每一格：把 _Prod 頁引用的欄位往左移回左半之後，與左半同一格公式逐字相同；折減開關列 =Serving!$C$18。
  5. 沿用的算式（@主模組.名稱）不含跨模組引用（否則沿用過來仍會讀到未折減的上游）；
     perf 的 Rubin Ultra 版算式（名稱加 _ru）去掉 _ru 後與前四個世代的算式逐字相同。

折法：每個模組只有鏈上的名稱與它們讀到的名稱。
  - 鏈上的計算列 → `@主模組.名稱`（沿用主模組的算式文字，名稱在本模組解析）；
  - 折減開關列、讀 _Prod 上游的連結列 → 覆寫（OVERRIDE）；
  - 鏈外、被鏈上算式讀到的名稱 → 跨模組引用主模組的同名值（主頁的值，不受折減影響）。
  perf 的世代是 chip（四鍵）另加 _ru 名稱；perf_prod 改用 gen（五鍵）一個名稱到底，與 perf_batch、training、unit_cost 一致。

產出：
  data/inputs/<模組>.csv（只有表頭：沒有輸入）、data/formulas/<模組>.csv、data/names/<模組>.csv（只有表頭；名稱對照留給段 F2）
  data/modules.csv、data/names/_sheet_owner.csv   只在檔尾追加缺少的列（已存在就地更新）
  tests/calc/textdb_prodf1_cellmap.csv            五頁每一格 → 模組、name、維度鍵、狀態（驗收測試用）
本檔只含位址表（頁名、列號、名稱）與上游名稱，不含任何參數值。
"""
import csv
import os
import re
import sys

import openpyxl
from openpyxl.utils import column_index_from_string, get_column_letter

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools"))
sys.path.insert(0, REPO)
from textdb_extract_perf import clean  # noqa: E402
from textdb_extract_2d2 import set_rows  # noqa: E402
from calc import load  # noqa: E402
from calc.expr import parse, refs  # noqa: E402

DEFAULT_WB = os.path.join(REPO, "model", "20261212_Tokenomics_v22.6.xlsx")
VER = "v22.6"
SEG = "段 F1"
CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_prodf1_cellmap.csv")
LEFT0, RIGHT0 = 3, 24                 # C 欄、X 欄
SHIFT = RIGHT0 - LEFT0
HDR_ROWS = (4, 5, 6, 7)
SWITCH_NAME, SWITCH_MAIN = "CTL_ProdDerate", "=Serving!$C$18"
SWITCH_CELL = "Serving!$C$28"
SWITCH_EXPR = "serving.sv_prod_derate_x1"

PAGES = [
    dict(page="Perf_Prod", main="Perf", mod="perf_prod", main_mod="perf", ncol=20),
    dict(page="Perf_Batch_Prod", main="Perf_Batch", mod="perf_batch_prod", main_mod="perf_batch", ncol=20),
    dict(page="Training_Prod", main="Training", mod="training_prod", main_mod="training", ncol=20),
    dict(page="Unit_Cost_Prod", main="Unit_Cost", mod="unit_cost_prod", main_mod="unit_cost", ncol=15),
]
FACE = dict(page="Interface_Prod", main="Interface", ncol=15)
GROUP = {p["page"]: p for p in PAGES}
GROUP[FACE["page"]] = FACE

# 覆寫的列：模組 → {名稱: (算式, 原因)}
OVERRIDE = {
    "perf_prod": {
        "prod_derate": (SWITCH_EXPR, "折減開關：本頁讀 CTL_ProdDerate（Serving!C28），主頁讀 Serving!C18"),
    },
    "perf_batch_prod": {
        "prod_derate": (SWITCH_EXPR, "折減開關：本頁讀 CTL_ProdDerate（Serving!C28），主頁讀 Serving!C18"),
    },
    "training_prod": {
        "pb_gpu_s_per_m_decode": ("perf_batch_prod.gpu_s_per_m_decode",
                                  "連結列：本頁讀 Perf_Batch_Prod 第 103 列，主頁讀 Perf_Batch 第 103 列（training 模組目前讀橋接檔的凍結值）"),
        "pb_gpu_s_per_m_prefill": ("perf_batch_prod.gpu_s_per_m_prefill",
                                   "連結列：本頁讀 Perf_Batch_Prod 第 101 列，主頁讀 Perf_Batch 第 101 列（training 模組目前讀橋接檔的凍結值）"),
    },
    "unit_cost_prod": {
        "uc_gpu_s_fresh": ("perf_prod.gpu_s_per_m_prefill",
                           "連結列：本頁讀 Perf_Prod 第 101 列，主頁讀 Perf 第 101 列"),
        "uc_gpu_s_decode": ("perf_prod.gpu_s_per_m_decode",
                            "連結列：本頁讀 Perf_Prod 第 103 列，主頁讀 Perf 第 103 列"),
    },
}
MOD_NOTE = {
    "perf_prod": "v22.6 Perf_Prod 頁搬家（段 F1）：Perf 套上生產折減開關（CTL_ProdDerate＝serving.sv_prod_derate_x1）後的鏡像；"
                 "鏈上的列以 @perf.名稱 沿用算式，只覆寫折減開關一列；鏈外的值讀 perf（Rubin Ultra 讀 _ru 名稱）；世代用 gen 五鍵；沒有輸入與橋接",
    "perf_batch_prod": "v22.6 Perf_Batch_Prod 頁搬家（段 F1）：Perf_Batch 套上生產折減開關後的鏡像；"
                       "鏈上的列以 @perf_batch.名稱 沿用算式，只覆寫折減開關一列；鏈外的值讀 perf_batch；沒有輸入與橋接",
    "training_prod": "v22.6 Training_Prod 頁搬家（段 F1）：Training 改讀 perf_batch_prod（生產折減後的 rollout GPU 秒）的鏡像；"
                     "鏈上的列以 @training.名稱 沿用算式，只覆寫讀 Perf_Batch_Prod 的兩個連結名稱；鏈外的值讀 training；沒有輸入與橋接",
    "unit_cost_prod": "v22.6 Unit_Cost_Prod 頁搬家（段 F1）：Unit_Cost 改讀 perf_prod（生產折減後的每 M token GPU 秒）的鏡像；"
                      "鏈上的列以 @unit_cost.名稱 沿用算式，只覆寫讀 Perf_Prod 的兩個連結名稱；每 GPU 小時持有成本讀 unit_cost；沒有輸入與橋接",
}
INPUT_HDR = ["name", "value", "unit", "tag", "low", "high", "source", "date", "note_zh"]
FORMULA_HDR = ["name", "dims", "expr", "unit", "note_zh"]
CELLMAP_HDR = ["module", "sheet", "cell", "name", "coords", "status", "note_zh"]
REF_RE = re.compile(r"(?<![A-Za-z0-9_])([A-Za-z_][A-Za-z0-9_]*)!(\$?)([A-Z]{1,3})(\$?)(\d+)(?::(\$?)([A-Z]{1,3})(\$?)(\d+))?")


def is_formula(v):
    return isinstance(v, str) and v.startswith("=")


def read_rows(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path, header, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def sheet_refs(f):
    """公式裡的跨頁引用：[(頁, 起列, 迄列)]。"""
    out = []
    for m in REF_RE.finditer(f):
        r1 = int(m.group(5))
        out.append((m.group(1), r1, int(m.group(9)) if m.group(9) else r1))
    return out


def normalize(f, page, main):
    """去掉「本頁!」「主頁!」，別的「X_Prod!」換成「X!」。"""
    def rep(m):
        sh = m.group(1)
        rest = m.group(0)[len(sh) + 1:]
        if sh in (page, main):
            return rest
        if sh.endswith("_Prod") and sh in GROUP:
            return sh[:-5] + "!" + rest
        return m.group(0)
    return REF_RE.sub(rep, f)


def shift_left(f):
    """把 _Prod 頁引用的欄位往左移 SHIFT 欄（右半自我檢查副本 → 左半）。"""
    def col(c):
        return get_column_letter(column_index_from_string(c) - SHIFT)

    def rep(m):
        sh = m.group(1)
        if sh not in GROUP:
            return m.group(0)
        s = f"{sh}!{m.group(2)}{col(m.group(3))}{m.group(4)}{m.group(5)}"
        if m.group(7):
            s += f":{m.group(6)}{col(m.group(7))}{m.group(8)}{m.group(9)}"
        return s
    return REF_RE.sub(rep, f)


def main_cell_index(wb):
    """主頁每一格 → (主模組的名稱, 該欄的維度鍵)。來源：perf_rowmap、training_rowmap、段 1F 與段 2D-1 的格對照表。"""
    dims = read_rows(os.path.join(REPO, "data", "dims.csv"))
    gen_by_order = {int(float(r["order"])): r["key"] for r in dims if r["dim"] == "gen"}
    tier_by_index = {}
    for r in dims:
        if r["dim"] == "tier":
            tier_by_index[int(re.search(r"層級索引 (\d+)", r["note_zh"]).group(1))] = r["key"]
    out = {}
    for sheet, path, rowcol, kindcol in (("Perf", "perf_rowmap.csv", "perf_row", None),
                                         ("Training", "training_rowmap.csv", "training_row", "kind")):
        ws = wb[sheet]
        for row in read_rows(os.path.join(REPO, "tests", "calc", path)):
            if kindcol and row[kindcol] != "data":
                continue
            r = int(row[rowcol])
            for c in range(LEFT0, LEFT0 + 20):
                g, t = ws.cell(6, c).value, ws.cell(7, c).value
                out[(sheet, f"{get_column_letter(c)}{r}")] = (row["name"], {"gen": gen_by_order[g], "tier": tier_by_index[t]})
    for sheet, path, col, okv in (("Perf_Batch", "textdb_1f_cellmap.csv", "kind", "data"),
                                  ("Unit_Cost", "textdb_2d1_cellmap.csv", "status", "ok")):
        for row in read_rows(os.path.join(REPO, "tests", "calc", path)):
            if row["sheet"] == sheet and row[col] == okv and row["name"]:
                out[(sheet, row["cell"])] = (row["name"], dict(x.split("=", 1) for x in row["coords"].split(";") if x))
    return out


def check_page(wb, cfg, chain_rows, errs):
    """核對一頁的公式文字（檔頭第 1–4 項）。回傳 [(列, 欄, 類別)]，類別＝hdr／switch／chain／retarget。"""
    page, main, ncol = cfg["page"], cfg["main"], cfg["ncol"]
    ws, wm = wb[page], wb[main]
    cells = []
    left = range(LEFT0, LEFT0 + ncol)
    for rw in ws.iter_rows():
        for cell in rw:
            v, r, c = cell.value, cell.row, cell.column
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                errs.append(f"{page}!{cell.coordinate} 是數值常數（鏡像頁不該有）：{v!r}")
                continue
            if not is_formula(v):
                continue
            in_left, in_right = c in left, (c - SHIFT) in left
            lc = c - SHIFT if in_right else c
            laddr = f"{get_column_letter(lc)}{r}"
            if r in HDR_ROWS or c < LEFT0:
                if v != f"={main}!{laddr}":
                    errs.append(f"{page}!{cell.coordinate} 表頭列公式不是 ={main}!{laddr}：{v}")
                cells.append((r, c, "hdr"))
                continue
            if not (in_left or in_right):
                errs.append(f"{page}!{cell.coordinate} 在左右兩半之外有公式：{v}")
                continue
            mf = wm.cell(r, lc).value
            lf = ws.cell(r, lc).value
            if in_right:
                # 右半：折減開關列讀回 Serving!C18；其餘把欄位移回左半後與左半逐字相同
                if lf == f"={SWITCH_NAME}":
                    if v != SWITCH_MAIN:
                        errs.append(f"{page}!{cell.coordinate} 自我檢查副本的折減開關列不是 {SWITCH_MAIN}：{v}")
                elif shift_left(v) != lf:
                    errs.append(f"{page}!{cell.coordinate} 自我檢查副本與左半 {laddr} 公式不同：{v} vs {lf}")
                cells.append((r, c, "selfcheck"))
                continue
            if v == f"={SWITCH_NAME}":
                if mf != SWITCH_MAIN:
                    errs.append(f"{page}!{cell.coordinate} 是折減開關，但主頁同格不是 {SWITCH_MAIN}：{mf}")
                cells.append((r, c, "switch"))
                continue
            if not is_formula(mf) or normalize(v, page, main) != mf:
                errs.append(f"{page}!{cell.coordinate} 與主頁 {main}!{laddr} 公式不同：{v} vs {mf}")
                continue
            kind = "chain"
            for sh, r1, r2 in sheet_refs(v):
                rows = set(range(r1, r2 + 1))
                if sh == page:
                    if not rows <= chain_rows[page]:
                        errs.append(f"{page}!{cell.coordinate} 讀本頁不在鏈上的列：{v}")
                elif sh == main:
                    if rows & chain_rows[page]:
                        errs.append(f"{page}!{cell.coordinate} 讀主頁、但該列在鏈上（漏改讀 _Prod）：{v}")
                elif sh in GROUP:
                    kind = "retarget"
                    if not rows <= chain_rows[sh]:
                        errs.append(f"{page}!{cell.coordinate} 讀 {sh} 不在鏈上的列：{v}")
                elif sh + "_Prod" in GROUP and rows & chain_rows[sh + "_Prod"]:
                    errs.append(f"{page}!{cell.coordinate} 讀 {sh}、但 {sh}_Prod 鏈上有同一列（漏改讀 _Prod）：{v}")
            cells.append((r, c, kind))
    return cells


def new_dims(d):
    return tuple("gen" if x == "chip" else x for x in d)


def build_module(wb, cfg, cells, mindex, errs):
    """一頁 → 算式列與格對照列。"""
    page, main, mod, main_mod, ncol = cfg["page"], cfg["main"], cfg["mod"], cfg["main_mod"], cfg["ncol"]
    ws = wb[page]
    mm = load(main_mod, REPO)
    is_perf = main_mod == "perf"
    ov = OVERRIDE[mod]
    left = range(LEFT0, LEFT0 + ncol)

    # 鏈上的列 → 名稱（同一列各欄必須同名）
    row_name, row_kind = {}, {}
    for r, c, kind in cells:
        if kind in ("hdr", "selfcheck"):
            continue
        key = (main, f"{get_column_letter(c)}{r}")
        if key not in mindex:
            errs.append(f"{page}!{key[1]}：主頁 {main}!{key[1]} 在對照表找不到名稱")
            continue
        name = mindex[key][0]
        if row_name.setdefault(r, name) != name:
            errs.append(f"{page} 第 {r} 列各欄對到不同名稱：{row_name[r]}、{name}")
        if row_kind.setdefault(r, kind) != kind:
            errs.append(f"{page} 第 {r} 列各欄類別不同：{row_kind[r]}、{kind}")
    chain, rows_of = [], {}
    for r in sorted(row_name):
        n = row_name[r]
        if n not in chain:
            chain.append(n)
        rows_of.setdefault(n, []).append(r)

    def main_dims(n):
        if n not in mm.formulas and n not in mm.inputs:
            errs.append(f"{mod}：{n} 不在主模組 {main_mod}")
            return ()
        return new_dims(mm.dims_of(n))

    formulas, need, n_reuse = {}, [], 0
    for n in chain:
        kinds = {row_kind[r] for r in rows_of[n]}
        rtxt = "、".join(str(r) for r in rows_of[n])
        label = clean(ws.cell(rows_of[n][0], 1).value)
        short = re.split(r"[（(]", label)[0].strip() or label
        unit = clean(ws.cell(rows_of[n][0], 2).value)
        d = main_dims(n)
        if n in ov:
            expr, why = ov[n]
            note = f"{short}。{VER} {page} 第 {rtxt} 列；覆寫（與主頁不同）：{why}"
            ast = parse(expr, mm.dim_keys.keys())
        else:
            if "switch" in kinds:
                errs.append(f"{mod}：折減開關列 {n} 沒有列在覆寫表")
            f = mm.formulas.get(n)
            if f is None:
                errs.append(f"{mod}：{n} 在主模組不是算式（是輸入），須列在覆寫表")
                continue
            dotted = sorted({rn for _, rn, _ in refs(f["ast"]) if "." in rn})
            if dotted:
                errs.append(f"{mod}：沿用的 {main_mod}.{n} 含跨模組引用 {dotted}，須列在覆寫表")
            if is_perf and d != tuple(mm.dims_of(n)):
                ru = mm.formulas.get(n + "_ru")
                if ru is None or re.sub(r"([a-z0-9_]+?)_ru\b", r"\1", ru["expr"]) != f["expr"]:
                    errs.append(f"{mod}：perf.{n}_ru 的算式去掉 _ru 後與 perf.{n} 不同")
            expr, ast = f"@{main_mod}.{n}", f["ast"]
            n_reuse += 1
            note = (f"{short}。{VER} {page} 第 {rtxt} 列；算式沿用 {main_mod}.{n}"
                    f"（各欄公式與 {main} 同列逐字相同，只有引用的頁名換成本頁或 {main}）")
            if "retarget" in kinds:
                note += "；活頁簿此列直接讀 _Prod 上游頁，在這裡是經由被覆寫的連結名稱讀到"
        formulas[n] = [n, ",".join(d), expr, unit, note]
        for _, rn, sel in refs(ast):
            if "." in rn:
                continue
            if sel and is_perf:
                errs.append(f"{mod}：沿用的 perf.{n} 用了 [維度=鍵] 選取 {rn}{sel}，perf_prod 的維度不同，需另寫")
            if rn not in chain and rn not in need:
                need.append(rn)
    extra_ov = set(ov) - set(chain)
    if extra_ov:
        errs.append(f"{mod}：覆寫表多列了不在鏈上的名稱 {sorted(extra_ov)}")

    # 鏈外、被鏈上算式讀到的名稱 → 讀主模組的同名值
    links = []
    for n in need:
        if n not in mm.formulas and n not in mm.inputs:
            errs.append(f"{mod}：鏈上算式讀到的 {n} 不在主模組 {main_mod}")
            continue
        md = tuple(mm.dims_of(n))
        d = new_dims(md)
        unit = (mm.formulas[n]["unit"] if n in mm.formulas else mm.inputs[n]["unit"]) or ""
        if is_perf and "chip" in md:
            if not (n + "_ru" in mm.formulas or n + "_ru" in mm.inputs):
                errs.append(f"{mod}：perf.{n} 隨世代變，但沒有 Rubin Ultra 版（{n}_ru）")
            expr = f'where(gen == "RubinUltra", {main_mod}.{n}_ru, {main_mod}.{n})'
            extra = "（Rubin Ultra 讀 _ru 名稱）"
        else:
            expr, extra = f"{main_mod}.{n}", ""
        links.append([n, ",".join(d), expr, unit,
                      f"主頁的值（不在折減鏈上，不受折減影響）{extra}，供沿用的算式以同名讀取；{VER} {page} 的公式寫成「{main}!格」"])

    # 格對照
    cmap = []
    for r, c, kind in cells:
        L = f"{get_column_letter(c)}{r}"
        if kind == "hdr":
            lc = c - SHIFT if (c - SHIFT) in left else c
            cmap.append([mod, page, L, "", "", "hdr", f"{main}!{get_column_letter(lc)}{r}"])
            continue
        lc = c - SHIFT if kind == "selfcheck" else c
        key = (main, f"{get_column_letter(lc)}{r}")
        if key not in mindex or r not in row_name:
            continue
        n, co = mindex[key]
        d = new_dims(mm.dims_of(n)) if (n in mm.formulas or n in mm.inputs) else ()
        coords = ";".join(f"{x}={co[x]}" for x in d)
        cmap.append([mod, page, L, n, coords, "selfcheck" if kind == "selfcheck" else "ok",
                     "" if kind in ("chain", "selfcheck") else kind])
    rows = links + [formulas[n] for n in chain if n in formulas]
    stats = dict(chain=len(chain), reuse=n_reuse, override=sorted(set(ov) & set(chain)), links=len(links),
                 rows=len(row_name),
                 retarget_rows=sorted(r for r, k in row_kind.items() if k == "retarget"),
                 switch_rows=sorted(r for r, k in row_kind.items() if k == "switch"))
    return rows, cmap, stats


FACE_PASS = re.compile(r"=Unit_Cost_Prod!([A-Z]+)(\d+)")
FACE_INDEX = re.compile(r"=INDEX\(Perf_Prod!\$C\$(\d+):\$V\$\d+,4\*\(Unit_Cost!([A-Z]+)\$6-1\)\+(\d)\)")
FACE_CALC = ("=IF(ISNUMBER(INDEX(Training_Prod!$C$120:$V$120,4*(Unit_Cost!{c}$6-1)+{k})),"
             "INDEX(Training_Prod!$C$120:$V$120,4*(Unit_Cost!{c}$6-1)+{k})*Unit_Cost!{c}$8/1000000,"
             "INDEX(Training_Prod!$C$120:$V$120,4*(Unit_Cost!{c}$6-1)+{k}))")


def build_face(wb, cells, by_cell, mindex, errs):
    """Interface_Prod：每一格 → 它轉接到的模組名稱（不另成模組）。by_cell＝{(頁, 格): 對照列}。"""
    page = FACE["page"]
    ws, uc = wb[page], wb["Unit_Cost"]
    left = range(LEFT0, LEFT0 + FACE["ncol"])
    cmap, n = [], {"pass": 0, "pass_calc": 0}
    for r, c, kind in cells:
        L = f"{get_column_letter(c)}{r}"
        if kind == "hdr":
            lc = c - SHIFT if (c - SHIFT) in left else c
            cmap.append(["", page, L, "", "", "hdr", f"{FACE['main']}!{get_column_letter(lc)}{r}"])
            continue
        lc = c - SHIFT if kind == "selfcheck" else c
        lcol = get_column_letter(lc)
        f = ws.cell(r, lc).value
        st = "selfcheck" if kind == "selfcheck" else None
        m1, m2 = FACE_PASS.fullmatch(f), FACE_INDEX.fullmatch(f)
        if m1:
            if m1.group(1) != lcol:
                errs.append(f"{page}!{lcol}{r} 轉接到不同欄：{f}")
            src = by_cell.get(("Unit_Cost_Prod", f"{m1.group(1)}{m1.group(2)}"))
            if src is None:
                errs.append(f"{page}!{lcol}{r} 轉接的格不在對照表：{f}")
                continue
            cmap.append([src[0], page, L, src[3], src[4], st or "pass", f"Unit_Cost_Prod!{m1.group(1)}{m1.group(2)}"])
            n["pass"] += kind != "selfcheck"
        elif m2:
            if m2.group(2) != lcol:
                errs.append(f"{page}!{lcol}{r} 的世代索引讀到不同欄：{f}")
            g = uc.cell(6, lc).value
            tgt = f"{get_column_letter(LEFT0 + 4 * (g - 1) + int(m2.group(3)) - 1)}{m2.group(1)}"
            src = by_cell.get(("Perf_Prod", tgt))
            if src is None:
                errs.append(f"{page}!{lcol}{r} 轉接的格不在對照表：{f}")
                continue
            cmap.append([src[0], page, L, src[3], src[4], st or "pass", f"Perf_Prod!{tgt}"])
            n["pass"] += kind != "selfcheck"
        else:
            k = next((k for k in "1234" if f == FACE_CALC.format(c=lcol, k=k)), None)
            if k is None:
                errs.append(f"{page}!{lcol}{r} 公式不是預期的三種樣式：{f}")
                continue
            g = uc.cell(6, lc).value
            tgt = f"{get_column_letter(LEFT0 + 4 * (g - 1) + int(k) - 1)}120"
            src = by_cell.get(("Training_Prod", tgt))
            ucn = mindex.get(("Unit_Cost", f"{lcol}8"))
            if src is None or ucn is None:
                errs.append(f"{page}!{lcol}{r} 讀到的格不在對照表：{f}")
                continue
            cost = ";".join(f"{d}={ucn[1][d]}" for d in ("gen", "cost"))
            cmap.append([src[0], page, L, src[3], src[4], st or "pass_calc",
                         f"Training_Prod!{tgt} × unit_cost.{ucn[0]}[{cost}] ÷ 1000000"])
            n["pass_calc"] += kind != "selfcheck"
    return cmap, n


def build(wb_path):
    wb = openpyxl.load_workbook(wb_path)
    errs = []
    if wb.defined_names[SWITCH_NAME].attr_text != SWITCH_CELL:
        errs.append(f"{SWITCH_NAME} 不是 {SWITCH_CELL}")
    sv = [r for r in read_rows(os.path.join(REPO, "data", "inputs", "serving.csv")) if r["name"] == "sv_prod_derate_x1"]
    if len(sv) != 1 or f"{VER} 活頁簿 Serving!C28" not in sv[0]["source"]:
        errs.append("serving.sv_prod_derate_x1 的來源不是 Serving!C28")
    # 各頁鏈上的列＝第 8 列以下、C 欄有公式的列
    chain_rows = {p: {r for r in range(8, wb[p].max_row + 1) if is_formula(wb[p].cell(r, LEFT0).value)} for p in GROUP}
    mindex = main_cell_index(wb)
    out = {"formulas": {}, "cellmap": [], "stats": {}}
    by_cell = {}
    for cfg in PAGES:
        cells = check_page(wb, cfg, chain_rows, errs)
        rows, cmap, stats = build_module(wb, cfg, cells, mindex, errs)
        stats["n_formula"] = len(cells)
        stats["same_rows"] = stats["rows"] - len(stats["switch_rows"])
        for kind in ("hdr", "selfcheck", "switch", "chain", "retarget"):
            stats["n_" + kind] = sum(k == kind for _, _, k in cells)
        out["formulas"][cfg["mod"]] = rows
        out["cellmap"] += cmap
        out["stats"][cfg["page"]] = stats
        by_cell.update({(r[1], r[2]): r for r in cmap})
    cells = check_page(wb, FACE, chain_rows, errs)
    cmap, n = build_face(wb, cells, by_cell, mindex, errs)
    out["cellmap"] += cmap
    st = dict(n_formula=len(cells), rows=len(chain_rows[FACE["page"]]), same_rows=len(chain_rows[FACE["page"]]), **n)
    for kind in ("hdr", "selfcheck", "switch", "chain", "retarget"):
        st["n_" + kind] = sum(k == kind for _, _, k in cells)
    out["stats"][FACE["page"]] = st
    if errs:
        raise SystemExit("核對失敗，未寫檔：\n" + "\n".join(errs))
    return out


def main(argv):
    out = build(argv[0] if argv else DEFAULT_WB)
    for cfg in PAGES:
        mod = cfg["mod"]
        write_csv(os.path.join(REPO, "data", "inputs", f"{mod}.csv"), INPUT_HDR, [])
        write_csv(os.path.join(REPO, "data", "formulas", f"{mod}.csv"), FORMULA_HDR, out["formulas"][mod])
        write_csv(os.path.join(REPO, "data", "names", f"{mod}.csv"), ["ext_name", "name", "select", "note_zh"], [])
        set_rows(os.path.join(REPO, "data", "modules.csv"), [(mod, "", "", MOD_NOTE[mod])], lambda r: r[0])
        st = out["stats"][cfg["page"]]
        set_rows(os.path.join(REPO, "data", "names", "_sheet_owner.csv"),
                 [(cfg["page"], mod, f"{SEG}（{cfg['main']} 的生產折減鏡像；左半 {st['n_switch'] + st['n_chain'] + st['n_retarget']} 格由算式算出，"
                                     f"右半自我檢查副本 {st['n_selfcheck'] - 4 * cfg['ncol']} 格以折減改回 Serving!C18 重算比對；沒有凍結格）")],
                 lambda r: (r[0], r[1]))
    write_csv(CELLMAP, CELLMAP_HDR, out["cellmap"])
    for page, st in out["stats"].items():
        print(page, st)


if __name__ == "__main__":
    main(sys.argv[1:])
