"""從 v22.6 活頁簿抽出「生產折減複本組」下半，寫成文字資料庫模組（段 F2，搬家用；不改任何數值）。

用法：python3 tools/textdb_extract_prodF2.py [活頁簿路徑]
      跑完本工具後，再跑 python3 tools/textdb_extract_capb.py（Cap_In 上等 _Prod 的凍結格由它機械判定、搬進 cap_in_b）。

一、鏡像頁（做法同段 F1 的 tools/textdb_extract_prodF1.py；本檔沿用它的小工具）
  Fleet_1GW_Prod   → 模組 fleet_1gw_prod   （主頁 Fleet_1GW，主模組 fleet_1gw）
  Amortize_Prod    → 模組 amortize_prod    （主頁 Amortize，主模組 amortize）
  Theory_Rev_Prod  → 模組 theory_rev_prod  （主頁 Theory_Rev，主模組 theory_rev）
  Interface_Prod 第 60、69、78 列（研發計畫成本；段 F1 留下的 45 格）＝ amortize_prod.am_prog_cost，只記在對照表。

  寫檔前的核對（任何一項不成立就停，不寫檔）：
  1. 第 4–7 列與 A、B 欄的公式都是 =主頁!同一格。
  2. 左半每一個公式格：把 _Prod 頁公式裡的「本頁!」「主頁!」去掉、別的「X_Prod!」換成「X!」；把主頁公式裡指到 Interface
     鏡像列的具名範圍（例 IF_TokGW_Luna＝Interface!$C$21:$Q$21）換成範圍位址；兩邊逐字相同。
     （_Prod 頁讀 Interface_Prod 時寫的是範圍位址，主頁寫的是具名範圍，這是這三頁與段 F1 四頁唯一的寫法差別。）
  3. 引用的去向正確：讀「本頁!」的列在鏈上；讀「主頁!」的列不在鏈上；讀別的 _Prod 頁的列在那一頁的鏈上；
     讀到某個主頁（或指到 Interface 的具名範圍）、而它的 _Prod 頁在鏈上有同一列（漏改讀）→ 錯。
  4. 右半每一格：把 _Prod 頁引用的欄位往左移回左半之後，與左半同一格公式逐字相同。
  5. Theory_Rev_Prod 第 90–96 列（C:Q）是本頁的自我檢查列（右半副本 vs 主頁，容差 1e-12）：公式須是固定樣式；
     不搬成算式，對照表記 status=check，由測試以「折減關」重算後照同一條規則算出、與活頁簿的值比對。

  折法：主模組（fleet_1gw、amortize、theory_rev）的算式是用跨模組引用寫的（例 fleet_1gw.fl_paid_tok），所以鏈上的列分三種：
  - 沿用（@主模組.名稱）：算式裡的跨模組引用都不在任何 _Prod 模組的鏈上（讀的是不受折減影響的值）。
  - 改讀（retarget）：算式文字與主模組逐字相同，只把「在 _Prod 鏈上的跨模組引用」的模組名換成 _Prod 模組
    （例 fleet_1gw.fl_paid_tok → fleet_1gw_prod.fl_paid_tok）。由本工具機械替換，測試檢查替換後與主模組逐字相同。
  - 覆寫（OVERRIDE）：讀 _Prod 上游的連結名稱（主模組裡是「依世代挑 perf 的名稱」的連結算式）。
  鏈外、被鏈上算式以本模組名稱讀到的值 → 跨模組引用主模組的同名值。

二、其他讀 _Prod 的格（沿用段 A／段 B 的翻譯器 tools/textdb_extract_capb.py 的 ExB，沒有改它，也沒有改 calc/）
  - Alloc H 節（第 114–116 列，6 格）→ 新模組 alloc_prod（排在 alloc 與 _Prod 模組之後；alloc 不讀它）。
  - Theory_Rev 第 90–93、96–99、102–107 列（210 格，段 2F 凍結在 theory_rev_bridge）→ 整列搬到 theory_rev_prod
    （theory_rev_prod 以 @theory_rev.名稱 沿用算式，theory_rev 回頭讀它會成環）；名稱不變。
    第 90–93 列是 Interface 第 236、241、246、251 列（IFW_*_Life）的轉接；那四列在 Interface 上另有運算，公式就地翻成同名算式。
  - Interface／L1 上另有運算、且讀到 _Prod 的格（FACES）：公式就地翻成算式，放在最下游的來源模組。
  同時更新段 2F 的檔（只動搬走的格）：theory_rev_bridge.csv 移除搬走的列（全部 210 列 → 檔案刪除）、
  textdb_2f_cellmap.csv 標 moved、modules.csv 的 theory_rev 登記。

產出：data/inputs、formulas、names/<模組>.csv、tests/calc/textdb_prodf2_cellmap.csv；modules.csv、_sheet_owner.csv 追加或就地更新。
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
import textdb_extract_prodF1 as f1  # noqa: E402
from textdb_extract_perf import clean  # noqa: E402
from textdb_extract_2d2 import set_rows  # noqa: E402
from calc import load  # noqa: E402
from calc.expr import refs  # noqa: E402

DEFAULT_WB = f1.DEFAULT_WB
VER = "v22.6"
SEG = "段 F2"
CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_prodf2_cellmap.csv")
LEFT0, RIGHT0, SHIFT, HDR_ROWS = f1.LEFT0, f1.RIGHT0, f1.SHIFT, f1.HDR_ROWS
is_formula, read_rows, write_csv, sheet_refs, shift_left = f1.is_formula, f1.read_rows, f1.write_csv, f1.sheet_refs, f1.shift_left

PAGES = [
    dict(page="Fleet_1GW_Prod", main="Fleet_1GW", mod="fleet_1gw_prod", main_mod="fleet_1gw", ncol=15,
         cellmap="textdb_2d2_cellmap.csv", check_rows=()),
    dict(page="Amortize_Prod", main="Amortize", mod="amortize_prod", main_mod="amortize", ncol=15,
         cellmap="textdb_2e_cellmap.csv", check_rows=()),
    dict(page="Theory_Rev_Prod", main="Theory_Rev", mod="theory_rev_prod", main_mod="theory_rev", ncol=15,
         cellmap="textdb_2f_cellmap.csv", check_rows=tuple(range(90, 97))),
]
for _p in PAGES:                       # 讓段 F1 的 shift_left 也認得這三頁（只影響本行程）
    f1.GROUP[_p["page"]] = _p
GROUP = f1.GROUP
FACE_PROD, FACE_MAIN = "Interface_Prod", "Interface"
# 主模組 → _Prod 模組（段 F1 四個＋本段三個）
PROD_OF = {"perf": "perf_prod", "perf_batch": "perf_batch_prod", "training": "training_prod", "unit_cost": "unit_cost_prod",
           "fleet_1gw": "fleet_1gw_prod", "amortize": "amortize_prod", "theory_rev": "theory_rev_prod"}
TOK_NOTE = "連結名稱：本頁讀 Perf_Prod 第 98 列（經 Interface_Prod 第 21、31、41 列與 Perf_Prod!C98:V98），主頁讀 Perf 第 98 列"
OVERRIDE = {
    "fleet_1gw_prod": {"fl_tok_gw_year": ("perf_prod.tok_gw_year", TOK_NOTE)},
    "amortize_prod": {},
    "theory_rev_prod": {"tr_tok_gw_year": ("perf_prod.tok_gw_year", TOK_NOTE)},
}
MOD_NOTE = {
    "fleet_1gw_prod": "v22.6 Fleet_1GW_Prod 頁搬家（段 F2）：Fleet_1GW 改讀 perf_prod（生產折減後的每 GW 年產出）的鏡像；"
                      "鏈上的列以 @fleet_1gw.名稱 沿用算式，只覆寫每 GW 年產出的連結名稱；鏈外的值讀 fleet_1gw；沒有輸入與橋接",
    "amortize_prod": "v22.6 Amortize_Prod 頁搬家（段 F2）：Amortize 改讀 training_prod、unit_cost_prod、fleet_1gw_prod 的鏡像；"
                     "算式文字與 amortize 相同，只把在 _Prod 鏈上的跨模組引用換成 _Prod 模組；"
                     "Interface_Prod 第 60、69、78 列的研發計畫成本＝am_prog_cost；沒有輸入與橋接",
    "theory_rev_prod": "v22.6 Theory_Rev_Prod 頁搬家（段 F2）：Theory_Rev 改讀 perf_prod、amortize_prod、fleet_1gw_prod 的鏡像；"
                       "另含 Theory_Rev 第 90–107 列讀 _Prod 的列（IFW_*_Life 別名與自我檢查，段 2F 原凍結在 theory_rev_bridge，"
                       "theory_rev 回頭讀本模組會成環，所以整列搬來）與 Interface 的 IFW_*_Life 列；沒有輸入與橋接",
    "alloc_prod": "v22.6 Alloc 頁 H 節（生產折減下的付費產能比，第 114–116 列；段 F2）與 L1 上讀 _Prod 的名稱"
                  "（機隊營收重解比、VR200 每 GW 付費 token 實際產出與營收）；讀 alloc、fleet_1gw、fleet_1gw_prod、theory_rev、"
                  "theory_rev_prod、cap_in、cap_in_px、alloc_in；排在 alloc 與 _Prod 模組之後（alloc 不讀它）；沒有輸入與橋接",
}
INPUT_HDR, FORMULA_HDR, CELLMAP_HDR = f1.INPUT_HDR, f1.FORMULA_HDR, f1.CELLMAP_HDR
NAME_TOK = r"(?<![A-Za-z0-9_!$.]){n}(?![A-Za-z0-9_(!])"
CHECK_FMT = ("=IF(AND(ISNUMBER({x}),ISNUMBER({m})),IF(ABS({x}-{m})<=0.000000000001*MAX(1,ABS({m})),0,1),"
             "IF(AND(NOT(ISNUMBER({x})),NOT(ISNUMBER({m}))),0,1))")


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
    return f1.REF_RE.sub(rep, f)


def face_names(wb, chain_rows):
    """指到 Interface 鏡像列（Interface_Prod 鏈上的列）的具名範圍：名稱 → 範圍位址文字。"""
    out = {}
    for n, d in wb.defined_names.items():
        m = re.fullmatch(r"Interface!\$([A-Z]+)\$(\d+):\$([A-Z]+)\$(\d+)", d.attr_text or "")
        if m and m.group(2) == m.group(4) and int(m.group(2)) in chain_rows[FACE_PROD]:
            out[n] = d.attr_text
    return out


def expand_names(f, fnames):
    hit = False
    for n, addr in fnames.items():
        g = re.sub(NAME_TOK.format(n=re.escape(n)), lambda _m: addr, f)
        hit, f = hit or g != f, g
    return f, hit


def main_cell_index():
    """主頁每一格 → (主模組的名稱, 維度鍵)。來源：段 2D-2、2E、2F 的格對照表（status=ok）。"""
    out = {}
    for cfg in PAGES:
        for row in read_rows(os.path.join(REPO, "tests", "calc", cfg["cellmap"])):
            if row["sheet"] == cfg["main"] and row["status"] == "ok" and row["name"]:
                out[(cfg["main"], row["cell"])] = (row["name"], dict(x.split("=", 1) for x in row["coords"].split(";") if x))
    return out


def check_page(wb, cfg, chain_rows, fnames, errs):
    """核對一頁的公式文字（檔頭第 1–5 項）。回傳 [(列, 欄, 類別, 說明)]。"""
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
                cells.append((r, c, "hdr", ""))
                continue
            if r in cfg["check_rows"]:
                m = re.match(r"=IF\(AND\(ISNUMBER\(([A-Z]+)(\d+)\)", v)
                x = f"{get_column_letter(c + SHIFT)}{m.group(2)}" if m else ""
                tgt = f"{main}!{get_column_letter(c)}{m.group(2)}" if m else ""
                if not in_left or not m or v != CHECK_FMT.format(x=x, m=tgt) or int(m.group(2)) not in chain_rows[page]:
                    errs.append(f"{page}!{cell.coordinate} 自我檢查列公式不是預期樣式：{v}")
                cells.append((r, c, "check", tgt))
                continue
            if not (in_left or in_right):
                errs.append(f"{page}!{cell.coordinate} 在左右兩半之外有公式：{v}")
                continue
            mf = wm.cell(r, lc).value
            lf = ws.cell(r, lc).value
            if in_right:
                if shift_left(v) != lf:
                    errs.append(f"{page}!{cell.coordinate} 自我檢查副本與左半 {laddr} 公式不同：{v} vs {lf}")
                cells.append((r, c, "selfcheck", ""))
                continue
            mfx, used_face = expand_names(mf, fnames) if is_formula(mf) else (mf, False)
            if not is_formula(mf) or normalize(v, page, main) != normalize(mfx, page, main):
                errs.append(f"{page}!{cell.coordinate} 與主頁 {main}!{laddr} 公式不同：{v} vs {mf}")
                continue
            if expand_names(v, fnames)[1]:
                errs.append(f"{page}!{cell.coordinate} 讀 Interface 的具名範圍、但該列在 Interface_Prod 鏈上（漏改讀 _Prod）：{v}")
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
            cells.append((r, c, kind, ""))
    return cells


def prod_chain(mod, built):
    """_Prod 模組鏈上的名稱（沿用、改讀或覆寫的算式；不含「讀主模組同名值」的轉接）。"""
    if mod in built:
        return built[mod]
    m = load(mod, REPO)
    return {n for n, f in m.formulas.items() if f["reused_from"] or n in f1.OVERRIDE[mod]}


def build_module(wb, cfg, cells, mindex, built, errs):
    """一頁 → 算式列與格對照列。built：{本段已建的 _Prod 模組: 鏈上的名稱}。"""
    page, main, mod, main_mod, ncol = cfg["page"], cfg["main"], cfg["mod"], cfg["main_mod"], cfg["ncol"]
    ws = wb[page]
    mm = load(main_mod, REPO)
    ov = OVERRIDE[mod]
    left = range(LEFT0, LEFT0 + ncol)
    row_name, row_kind = {}, {}
    for r, c, kind, _ in cells:
        if kind in ("hdr", "selfcheck", "check"):
            continue
        key = (main, f"{get_column_letter(c)}{r}")
        if key not in mindex:
            errs.append(f"{page}!{key[1]}：主頁 {main}!{key[1]} 在對照表找不到名稱")
            continue
        name = mindex[key][0]
        if row_name.setdefault(r, name) != name:
            errs.append(f"{page} 第 {r} 列各欄對到不同名稱：{row_name[r]}、{name}")
        row_kind.setdefault(r, set()).add(kind)
    chain, rows_of = [], {}
    for r in sorted(row_name):
        n = row_name[r]
        if n not in chain:
            chain.append(n)
        rows_of.setdefault(n, []).append(r)
    order = {n: i for i, n in enumerate(mm.formulas)}
    chain.sort(key=lambda n: order.get(n, 10 ** 6))          # 依主模組算式表的順序排，方便對照

    formulas, need, stats = {}, [], dict(reuse=[], retarget=[], override=[])
    for n in chain:
        rtxt = "、".join(str(r) for r in rows_of[n])
        label = clean(ws.cell(rows_of[n][0], 1).value)
        short = re.split(r"[（(｜]", label)[0].strip() or label
        unit = clean(ws.cell(rows_of[n][0], 2).value)
        f = mm.formulas.get(n)
        if f is None:
            errs.append(f"{mod}：{n} 在主模組 {main_mod} 不是算式")
            continue
        d = ",".join(mm.dims_of(n))
        scan = f["ast"]
        if n in ov:
            expr, why = ov[n]
            note = f"{short}。{VER} {page} 第 {rtxt} 列的上游；覆寫（與主模組不同）：{why}"
            stats["override"].append(n)
            scan = None
        else:
            swap = []
            for _, rn, _sel in refs(f["ast"]):
                if "." not in rn:
                    continue
                m_, x = rn.split(".", 1)
                if m_ in PROD_OF and x in prod_chain(PROD_OF[m_], built) and (m_, x) not in swap:
                    swap.append((m_, x))
            if swap:
                expr = f["expr"]
                for m_, x in swap:
                    expr, k = re.subn(rf"(?<![a-z0-9_.]){m_}\.{x}(?![a-z0-9_])", f"{PROD_OF[m_]}.{x}", expr)
                    assert k, (mod, n, m_, x)
                moved = "、".join(f"{m_}.{x} → {PROD_OF[m_]}.{x}" for m_, x in swap)
                note = (f"{short}。{VER} {page} 第 {rtxt} 列；算式文字同 {main_mod}.{n}，只把在 _Prod 鏈上的跨模組引用換成 _Prod 模組"
                        f"（{moved}）；各欄公式與 {main} 同列逐字相同，只有引用的頁名不同")
                stats["retarget"].append(n)
            else:
                expr = f"@{main_mod}.{n}"
                note = (f"{short}。{VER} {page} 第 {rtxt} 列；算式沿用 {main_mod}.{n}"
                        f"（各欄公式與 {main} 同列逐字相同，只有引用的頁名換成本頁或 {main}）")
                stats["reuse"].append(n)
        formulas[n] = [n, d, expr, unit, note]
        for _, rn, _sel in refs(scan) if scan else ():
            if "." not in rn and rn not in chain and rn not in need and rn not in ov:
                need.append(rn)
    # 覆寫的連結名稱（鏈上算式以本模組名稱讀到、但不對應本頁任何一列）
    for n, (expr, why) in ov.items():
        if n in formulas:
            continue
        if n not in need and not any(n == rn for nn in chain if nn in mm.formulas
                                     for _, rn, _s in refs(mm.formulas[nn]["ast"])):
            errs.append(f"{mod}：覆寫表的 {n} 沒有被鏈上的算式讀到")
        unit = mm.formulas[n]["unit"] or ""
        formulas[n] = [n, ",".join(mm.dims_of(n)), expr, unit,
                       f"{VER} {page} 的上游連結；覆寫（與主模組不同）：{why}；主模組的寫法：{mm.formulas[n]['expr']}"]
        stats["override"].append(n)
    need = [n for n in need if n not in ov]
    links = []
    for n in need:
        if n not in mm.formulas and n not in mm.inputs:
            errs.append(f"{mod}：鏈上算式讀到的 {n} 不在主模組 {main_mod}")
            continue
        unit = (mm.formulas[n]["unit"] if n in mm.formulas else mm.inputs[n]["unit"]) or ""
        links.append([n, ",".join(mm.dims_of(n)), f"{main_mod}.{n}", unit,
                      f"主頁的值（不在折減鏈上，不受折減影響），供沿用的算式以同名讀取；{VER} {page} 的公式寫成「{main}!格」"])

    cmap = []
    for r, c, kind, extra in cells:
        L = f"{get_column_letter(c)}{r}"
        if kind == "hdr":
            lc = c - SHIFT if (c - SHIFT) in left else c
            cmap.append([mod, page, L, "", "", "hdr", f"{main}!{get_column_letter(lc)}{r}"])
            continue
        if kind == "check":
            tr_ = int(extra.split("!")[1].lstrip("ABCDEFGHIJKLMNOPQRSTUVWXYZ"))
            key = (main, f"{get_column_letter(c)}{tr_}")
            n, co = mindex[key]
            cmap.append([mod, page, L, n, ";".join(f"{x}={co[x]}" for x in mm.dims_of(n)), "check", extra])
            continue
        lc = c - SHIFT if kind == "selfcheck" else c
        key = (main, f"{get_column_letter(lc)}{r}")
        if key not in mindex or r not in row_name:
            continue
        n, co = mindex[key]
        coords = ";".join(f"{x}={co[x]}" for x in mm.dims_of(n))
        cmap.append([mod, page, L, n, coords, "selfcheck" if kind == "selfcheck" else "ok", "" if kind != "retarget" else kind])
    names = [n for n in chain if n in formulas]
    ovl = [formulas[n] for n in ov if n not in names]
    rows = links + ovl + [formulas[n] for n in names]
    stats.update(chain=len(names), links=len(links), rows=len(row_name),
                 n_formula=len(cells), **{"n_" + k: sum(x[2] == k for x in cells)
                                          for k in ("hdr", "selfcheck", "check", "chain", "retarget")})
    built[mod] = set(names) | set(ov)
    return rows, cmap, stats


def face_prod_rows(by_cell):
    """Interface_Prod 第 60、69、78 列（段 F1 對照表的 pass_calc 與其右半）→ amortize_prod.am_prog_cost。"""
    out = []
    for r in read_rows(f1.CELLMAP):
        if r["sheet"] != FACE_PROD or " × unit_cost." not in r["note_zh"]:
            continue
        m = re.fullmatch(r"Training_Prod!([A-Z]+\d+) × unit_cost\.([a-z0-9_]+)\[(.+)\] ÷ 1000000", r["note_zh"])
        co = dict(p.split("=") for p in m.group(3).split(";"))
        tier = dict(p.split("=") for p in r["coords"].split(";"))["tier"]
        out.append(["amortize_prod", FACE_PROD, r["cell"], "am_prog_cost", f"gen={co['gen']};cost={co['cost']};tier={tier}",
                    "selfcheck" if r["status"] == "selfcheck" else "pass",
                    "段 F1 留下的研發計畫成本列：值＝amortize_prod.am_prog_cost（" + r["note_zh"] + "）"])
    return out


def build_mirror(wb):
    errs = []
    chain_rows = {}
    for p, cfg in GROUP.items():
        skip = set(cfg.get("check_rows", ()))
        chain_rows[p] = {r for r in range(8, wb[p].max_row + 1) if is_formula(wb[p].cell(r, LEFT0).value) and r not in skip}
    fnames = face_names(wb, chain_rows)
    mindex = main_cell_index()
    out = {"formulas": {}, "cellmap": [], "stats": {}}
    built = {}
    for cfg in PAGES:
        cells = check_page(wb, cfg, chain_rows, fnames, errs)
        rows, cmap, stats = build_module(wb, cfg, cells, mindex, built, errs)
        out["formulas"][cfg["mod"]] = rows
        out["cellmap"] += cmap
        out["stats"][cfg["page"]] = stats
    fp = face_prod_rows(None)
    if len(fp) != 90:
        errs.append(f"Interface_Prod 研發計畫成本列應為 90 格（左 45＋右 45），實得 {len(fp)}")
    out["cellmap"] += fp
    if errs:
        raise SystemExit("核對失敗，未寫檔：\n" + "\n".join(errs))
    return out


def write_mirror(out):
    for cfg in PAGES:
        mod = cfg["mod"]
        write_csv(os.path.join(REPO, "data", "inputs", f"{mod}.csv"), INPUT_HDR, [])
        st = out["stats"][cfg["page"]]
        set_rows(os.path.join(REPO, "data", "names", "_sheet_owner.csv"),
                 [(cfg["page"], mod, f"{SEG}（{cfg['main']} 的生產折減鏡像；左半 {st['n_chain'] + st['n_retarget']} 格由算式算出，"
                                     f"右半自我檢查副本 {st['n_selfcheck']} 格以折減改回 Serving!C18 重算比對"
                                     + (f"；第 90–96 列自我檢查 {st['n_check']} 格由測試重算" if st["n_check"] else "")
                                     + "；沒有凍結格）")],
                 lambda r: (r[0], r[1]))


# ====================================================================== 二、其他讀 _Prod 的格
ORDER2 = ["theory_rev_prod", "alloc_prod"]            # 後面的可以讀前面的
PREFIX2 = {"theory_rev_prod": "trp", "alloc_prod": "alp"}
TR_PAGE, TR_MOD = "Theory_Rev", "theory_rev"
CELLMAP_2F = os.path.join(REPO, "tests", "calc", "textdb_2f_cellmap.csv")
# Theory_Rev 第 90–93 列（IFW_*_Life 的轉接）→ Interface 的列（在 Interface 上另有運算）
LIFE_ROWS = {90: ("IFW_RevGW_Luna_Life", "tr_rev_gw_life_luna"), 91: ("IFW_RevGW_Sol_Life", "tr_rev_gw_life_sol"),
             92: ("IFW_RevGW_Astra_Life", "tr_rev_gw_life_astra"), 93: ("IFW_RevGWFleet_Life", "tr_fleet_rev_life")}
# Theory_Rev 第 96–99、102–107 列（自我檢查）：名稱沿用段 2F 橋接檔的名稱
CHK_ROWS = {96: "tr_chk_life_alias_luna", 97: "tr_chk_life_alias_sol", 98: "tr_chk_life_alias_astra", 99: "tr_chk_life_alias_fleet",
            102: "tr_chk_prod_rev_luna", 103: "tr_chk_prod_rev_sol", 104: "tr_chk_prod_rev_astra",
            105: "tr_chk_prod_front_luna", 106: "tr_chk_prod_front_sol", 107: "tr_chk_prod_front_astra"}
ALLOC_H = [(114, "al_cap_paid_prod", "CDEF"), (115, "al_blend_cap_paid_prod", "C"), (116, "al_prod_ratio_paid", "C")]
# Interface／L1 上另有運算、讀到 _Prod 的格：(模組, 頁, 列, 名稱)；L1 的 D／E／F 欄＝基準／低／高（名稱加 _lo、_hi）
L1_FACES = [
    ("alloc_prod", 95, "l1_fleet_prod_ratio"),            # L1_FleetProdRatio（IF_FleetProdRatio_VR200 轉接到它）
    ("alloc_prod", 128, "l1_tok_gw_paid_pq_vr200"),
    ("alloc_prod", 129, "l1_rev_gw_pq_vr200"),
    ("alloc_prod", 130, "l1_rev_gw_pq_vr200_fy"),
    ("alloc_prod", 131, "l1_rev_gw_pq_vr200_life"),
]
L1_NONE = ("alloc_prod", "l1_ext_none", [f"{c}{r}" for r in (95, 128, 129, 130, 131) for c in "MN"])   # 文字常數「—」
OWNER2 = [
    ("Theory_Rev", "theory_rev_prod", f"{SEG}（第 90–93、96–99、102–107 列：讀 _Prod 的 IFW_*_Life 別名與自我檢查，由 theory_rev 的凍結值改成算式）"),
    ("Alloc", "alloc_prod", f"{SEG}（H 節第 114–116 列：生產折減下的付費產能比）"),
]


def build_translated(wb_path, mirror_cmap):
    """回傳（{模組: 算式列}, 格對照列, 統計）。須在鏡像頁的對照表與 _sheet_owner 寫檔之後呼叫（翻譯器從檔案讀已搬的格）。"""
    import textdb_extract_2c as c2
    import textdb_extract_alloca as ax
    import textdb_extract_capb as cb
    c2.ORDER[:] = ORDER2
    c2.PREFIX.update(PREFIX2)
    ex = cb.ExB(wb_path)
    ex.orphan_text = {}
    ex.dim_keys = c2.load_dim_keys()
    wbf = ex.wbf
    gs, _, gr, _, _ = ex.wb.names["IF_HdrGen"]
    cs, _, cr, _, _ = ex.wb.names["IF_HdrCost"]
    cols15 = [get_column_letter(c) for c in range(LEFT0, LEFT0 + 15)]
    gc = {c: {"gen": ex.label_key[("gen", ex.wbv[gs][f"{c}{gr}"].value)],
              "cost": ex.label_key[("cost", ex.wbv[cs][f"{c}{cr}"].value)]} for c in cols15}

    targets = []     # dict(module, sheet, cell, name, coords, status, note, alias_of)
    errs = []
    # theory_rev_prod：Interface 的 IFW_*_Life 列（主格）＋ Theory_Rev 第 90–93 列（轉接）
    frozen = {r["cell"]: r for r in read_rows(CELLMAP_2F) if r["sheet"] == TR_PAGE and r["status"] in ("bridge", "moved")}
    for r, (dn, name) in LIFE_ROWS.items():
        sh, c1, r1, c2_, r2 = ex.wb.names[dn]
        if (sh, c1, r1 == r2, c2_) != ("Interface", LEFT0, True, LEFT0 + 14):
            errs.append(f"{dn} 不是 Interface 的 15 欄單列範圍")
            continue
        for k, c in enumerate(cols15, 1):
            targets.append(dict(module="theory_rev_prod", sheet="Interface", cell=f"{c}{r1}", name=name, coords=gc[c], status="face",
                                note=f"Interface 頁上另有運算的格（{dn}）：公式已就地翻成 theory_rev_prod.{name}，算出的值須等於此格"))
            v = wbf[TR_PAGE][f"{c}{r}"].value
            fz = frozen.get(f"{c}{r}")
            if v != f"=INDEX({dn},1,{k})":
                errs.append(f"{TR_PAGE}!{c}{r} 不是 =INDEX({dn},1,{k})：{v}")
            targets.append(dict(module="theory_rev_prod", sheet=TR_PAGE, cell=f"{c}{r}", name=name, coords=gc[c], status="ok",
                                note=f"轉接：{v}＝Interface!{c}{r1}（同一個名稱）", alias_of=("Interface", f"{c}{r1}")))
            if fz is None:
                errs.append(f"{TR_PAGE}!{c}{r} 不在段 2F 對照表的凍結格")
    for cell, fz in frozen.items():
        r = int(re.sub(r"[A-Z]+", "", cell))
        if r in LIFE_ROWS:
            continue
        c = re.sub(r"\d+", "", cell)
        name = CHK_ROWS.get(r)
        if not name or fz["name"] not in ("", name):
            errs.append(f"{TR_PAGE}!{cell} 不在預期的自我檢查列，或名稱與段 2F 不同（{fz['name']}）")
            continue
        targets.append(dict(module="theory_rev_prod", sheet=TR_PAGE, cell=cell, name=name, coords=gc[c], status="ok", note=""))
    # alloc_prod：Alloc H 節
    for r, name, cols in ALLOC_H:
        for c, k in zip("CDEF", [k for _, k in ax.GEN4]):
            if c in cols:
                targets.append(dict(module="alloc_prod", sheet="Alloc", cell=f"{c}{r}", name=name,
                                    coords={"chip": k} if len(cols) > 1 else {}, status="ok", note=""))
    for mod, r, base in L1_FACES:
        for c, suf in (("D", ""), ("E", "_lo"), ("F", "_hi")):
            targets.append(dict(module=mod, sheet="L1", cell=f"{c}{r}", name=base + suf, coords={}, status="face",
                                note=f"L1 頁上另有運算的格：公式已就地翻成 {mod}.{base + suf}，算出的值須等於此格"))
    mod, nn, cells = L1_NONE
    for cell in cells:
        if wbf["L1"][cell].value != "—":
            errs.append(f"L1!{cell} 不是文字常數「—」")
        targets.append(dict(module=mod, sheet="L1", cell=cell, name=nn, coords={}, status="face", text="—",
                            note=f"L1 的外部低／外部高欄：文字常數「—」（該列沒有外部對照），對到 {mod}.{nn}"))
    if errs:
        raise SystemExit("核對失敗，未寫檔：\n" + "\n".join(errs))

    # 登記：本段模組的格（鏡像頁的格＋上列各格）
    for row in mirror_cmap:
        if row[0] in ORDER2 and row[5] == "ok":
            ex.asg[(row[1], row[2])] = dict(module=row[0], name=row[3], kind="fx", unit="", sec={},
                                            coords=dict(x.split("=", 1) for x in row[4].split(";") if x))
    for t in targets:
        ex.asg[(t["sheet"], t["cell"])] = dict(module=t["module"], name=t["name"], coords=dict(t["coords"]), kind="fx", unit="", sec={})

    by_name = {}
    for t in targets:
        if t.get("alias_of"):
            continue
        if "text" in t:
            x = '"' + t["text"] + '"'
        else:
            v = wbf[t["sheet"]][t["cell"]].value
            ctx = dict(module=t["module"], sheet=t["sheet"], coords=dict(t["coords"]), orient={})
            try:
                x = ex.tr.translate(v, ctx)
            except Exception as z:      # noqa: BLE001
                raise SystemExit(f"翻不出來：{t['sheet']}!{t['cell']}（{t['name']}）：{z}\n  公式：{v}")
        by_name.setdefault((t["module"], t["name"]), []).append((t, x))
    used = [k for k in ex.operands if k.startswith(tuple(p + "_src_" for p in PREFIX2.values()))]
    assert not used, f"本段不該用到 SRC 運算元：{used}"

    formulas = {m: [] for m in ORDER2}
    for (mod, name), items in by_name.items():
        t0 = items[0][0]
        raw = wbf[t0["sheet"]][t0["cell"]].value
        row = int(re.sub(r"[A-Z]+", "", t0["cell"]))
        if t0["sheet"] == "L1":
            lab, unit = clean(wbf["L1"][f"B{row}"].value), clean(wbf["L1"][f"G{row}"].value)
        else:
            lab, unit = clean(wbf[t0["sheet"]][f"A{row}"].value), clean(wbf[t0["sheet"]][f"B{row}"].value)
        dims = list(t0["coords"])
        exprs = {x for _, x in items}
        if len(exprs) == 1:
            expr = items[0][1]
        else:
            (dim,) = dims                                  # 各格算式不同 → 依該維度的鍵逐一列出
            expr = items[-1][1]
            for t, x in reversed(items[:-1]):
                expr = f'where({dim} == "{t["coords"][dim]}", {x}, {expr})'
        cells = "、".join(t["cell"] for t, _ in items[:3]) + ("…" if len(items) > 3 else "")
        if "text" in t0:
            note = (f"{VER} L1 {'、'.join(t['cell'] for t, _ in items)}：文字常數格「—」（外部低／外部高欄；該列沒有外部對照）；"
                    f"輸入表只收數值，所以用文字常值表示")
            unit = ""
        elif t0["sheet"] in ("Interface", "L1"):
            note = (f"{lab[:70]}。{VER} {t0['sheet']} {cells}；{t0['sheet']} 頁上另有運算的格，公式就地翻成本模組的算式（{SEG}）；"
                    f"原算式（首格）：{raw}")
            if name in {v[1] for v in LIFE_ROWS.values()}:
                r90 = next(r for r, v in LIFE_ROWS.items() if v[1] == name)
                note += f"；{TR_PAGE} 第 {r90} 列是它的轉接（段 2F 原凍結在 theory_rev_bridge）"
        elif t0["sheet"] == TR_PAGE:
            note = (f"{lab[:70]}。{VER} {TR_PAGE} 第 {row} 列（段 2F 原凍結在 theory_rev_bridge；{SEG} 改成算式並整列搬到本模組）；"
                    f"原算式（首格）：{raw}")
            unit = unit if not name.startswith("tr_chk_") else "旗標"
        else:
            note = f"{lab[:70]}。{VER} {t0['sheet']} {cells}（H 節；{SEG}）；原算式（首格）：{raw}"
        if '"' in raw and "text" not in t0 and name.startswith("l1_") is False and t0["sheet"] == "L1":
            unit = ""
        formulas[mod].append([name, ",".join(dims), expr, unit, note])
    cmap = []
    for t in targets:
        co = ";".join(f"{d}={k}" for d, k in t["coords"].items())
        cmap.append([t["module"], t["sheet"], t["cell"], t["name"], co, t["status"], t["note"]])
    stats = dict(theory_rev_cells=sum(t["sheet"] == TR_PAGE for t in targets),
                 alloc_cells=sum(t["sheet"] == "Alloc" for t in targets),
                 face_cells=sum(t["status"] == "face" for t in targets),
                 inlined=sorted(f"{s}!{c}" for s, c in ex.inlined))
    return formulas, cmap, stats, ex


def names_rows(ex, cm_all, mods):
    """具名範圍的每一格都對到同一個模組名稱（直接或經 Interface／L1 轉接）→ 下游名稱對照列。"""
    from textdb_interface_map import resolve
    bycell = {(r[1], r[2]): r for r in cm_all if r[5] in ("ok", "face")}
    out = {m: [] for m in mods}
    for dname, (sh, c1, r1, c2_, r2) in sorted(ex.wb.names.items()):
        hits, n, via = [], 0, False
        for r in range(r1, r2 + 1):
            for c in range(c1, c2_ + 1):
                n += 1
                h = bycell.get((sh, f"{get_column_letter(c)}{r}"))
                if h is None and sh in ("Interface", "L1"):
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


def patch_2f(moved):
    """moved：{Theory_Rev 的格: 名稱}。theory_rev_bridge 移除這些列；段 2F 對照表標 moved；模組登記更新。"""
    path = os.path.join(REPO, "data", "inputs", f"{TR_MOD}_bridge.csv")
    removed = 0
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            rd = csv.DictReader(fh)
            cols, rows = rd.fieldnames, list(rd)
        keep = [r for r in rows if re.search(rf"活頁簿 {TR_PAGE}!([A-Z]+\d+)", r["source"]).group(1) not in moved]
        removed = len(rows) - len(keep)
        if keep:
            with open(path, "w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
                w.writeheader()
                w.writerows(keep)
        else:
            os.remove(path)
    with open(CELLMAP_2F, encoding="utf-8") as fh:
        rd = csv.DictReader(fh)
        cols, rows = rd.fieldnames, list(rd)
    for r in rows:
        if r["sheet"] == TR_PAGE and r["cell"] in moved and r["status"] in ("bridge", "moved"):
            r.update(name="", coords="", status="moved",
                     note_zh=f"{SEG}：改由 theory_rev_prod.{moved[r['cell']]} 算出（見 textdb_prodf2_cellmap.csv）")
    with open(CELLMAP_2F, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    left = os.path.exists(path)
    set_rows(os.path.join(REPO, "data", "modules.csv"),
             [(TR_MOD, "", f"{TR_MOD}_bridge" if left else "",
               "v22.6 Theory_Rev 頁搬家（段 2F）：每 GW 理論營收、全成本與理論毛利率（單一層級滿載與 1 GW 參考機隊）；"
               "讀 perf、serving、price_frontier、amortize、fleet_1gw、dc_cost；第 90–107 列讀 _Prod 複本頁的列"
               "（段 2F 凍結）已在段 F2 整列搬到 theory_rev_prod，本模組沒有橋接")], lambda r: r[0])
    set_rows(os.path.join(REPO, "data", "names", "_sheet_owner.csv"),
             [(TR_PAGE, TR_MOD, "段 2F；段 F2：D、E 節與自我檢查列（第 90–107 列，讀 _Prod 複本頁）改成算式並搬到 theory_rev_prod，橋接檔移除")],
             lambda r: (r[0], r[1]))
    return removed


def main(argv):
    wb_path = argv[0] if argv else DEFAULT_WB
    out = build_mirror(openpyxl.load_workbook(wb_path))
    write_mirror(out)
    set_rows(os.path.join(REPO, "data", "names", "_sheet_owner.csv"), OWNER2, lambda r: (r[0], r[1]))
    write_csv(CELLMAP, CELLMAP_HDR, out["cellmap"])            # 先寫鏡像頁的對照表與算式表：翻譯器從檔案讀已搬的格
    for cfg in PAGES:
        write_csv(os.path.join(REPO, "data", "formulas", f"{cfg['mod']}.csv"), FORMULA_HDR, out["formulas"][cfg["mod"]])
        set_rows(os.path.join(REPO, "data", "modules.csv"), [(cfg["mod"], "", "", MOD_NOTE[cfg["mod"]])], lambda r: r[0])
    formulas, cmap2, st2, ex = build_translated(wb_path, out["cellmap"])
    allmap = out["cellmap"] + cmap2
    write_csv(CELLMAP, CELLMAP_HDR, allmap)
    mods = [c["mod"] for c in PAGES] + ["alloc_prod"]
    for mod in mods:
        rows = out["formulas"].get(mod, []) + formulas.get(mod, [])
        write_csv(os.path.join(REPO, "data", "inputs", f"{mod}.csv"), INPUT_HDR, [])
        write_csv(os.path.join(REPO, "data", "formulas", f"{mod}.csv"), FORMULA_HDR, rows)
        set_rows(os.path.join(REPO, "data", "modules.csv"), [(mod, "", "", MOD_NOTE[mod])], lambda r: r[0])
    for mod, rows in names_rows(ex, allmap, mods).items():
        write_csv(os.path.join(REPO, "data", "names", f"{mod}.csv"), ["ext_name", "name", "select", "note_zh"], rows)
        print(f"{mod}: 下游名稱對照 {len(rows)} 個")
    removed = patch_2f({r[2]: r[3] for r in cmap2 if r[1] == TR_PAGE})
    print(f"theory_rev_bridge 移除 {removed} 列")
    for page, st in out["stats"].items():
        print(page, st)
    print(st2)


if __name__ == "__main__":
    main(sys.argv[1:])
