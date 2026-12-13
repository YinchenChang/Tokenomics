#!/usr/bin/env python3
"""文字資料庫 段 G3：治理類頁面搬家時一次性使用的抽取工具（讀 v22.6 活頁簿，寫 data/gov/ 與對照表）。

用法：python3 tools/textdb_extract_g3.py [--xlsx model/<活頁簿>.xlsx]

寫出：
  data/gov/v22_6/rng_meta.csv、rng_endpoints.csv、rng_fingerprint.csv   Alloc O、P 節（2026-12-13 起寫到 v22_6 凍結副本；data/gov/ 的現行檔由 tools/textdb_ranges.py 重產）
  data/gov/checks_rules.csv、checks_verify.csv                    Checks 頁
  data/gov/gov_map.csv                                            Gov_Map 判斷欄（原值逐字）
  data/names/_gov_input_map.csv                                   Gov_Map 登錄格 ↔ 文字資料庫輸入表的列
  data/names/_checks_map.csv                                      Checks 每條檢查 → 程式檢查的對照表
  tests/calc/textdb_g3_cellmap.csv                                逐格比對用（活頁簿格 → 規則）
搬家後這些表本身就是要維護的資料，不再由活頁簿重產。
公式翻譯：活頁簿公式的每個引用換成它在文字資料庫的位置（tools/textdb_interface_map.text_index）；
Interface／L1／Checks 上尚未就地翻譯的公式格就地展開；用到文字排版或計數函式（TEXT、COUNTIF、SUMPRODUCT…）的格不翻，
在對照表記成「未寫成算式」並說明由哪個程式檢查處理。本檔不含任何數值參數。
"""
import argparse
import csv
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "tools"))

from openpyxl.utils import column_index_from_string, get_column_letter  # noqa: E402

import textdb_interface_map as M  # noqa: E402
from xl_translate import Untranslatable, parse, split_ref  # noqa: E402

INLINE_SHEETS = ("Interface", "L1", "Checks", "Alloc_In")   # 這些頁上未搬的公式格可就地展開
MAX_DEPTH = 8


def rel(p):
    return os.path.join(REPO, p)


def fmt_num(v):
    """數值 → 文字（可逐位元還原）。"""
    if isinstance(v, bool):
        raise ValueError(v)
    if isinstance(v, int):
        return str(v)
    return repr(float(v))


def txt(v):
    """活頁簿的格 → 資料表文字（原值逐字；數字用可還原的寫法；空白＝空字串）。"""
    if v is None:
        return ""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return fmt_num(v)
    return str(v)


class RuleTr:
    """活頁簿公式 → 規則算式（計算器的算式語言；運算元＝文字資料庫的位置）。"""

    def __init__(self, wb, tix):
        self.wb, self.tix = wb, tix
        self.src_by_cell = {}
        self.consts = []     # 就地寫成常值的 Checks 常數格（供對照表註記）

    # ---- 一格 → 算式文字
    def target_text(self, t):
        mod, name, coords, _ = t
        if mod == "src":
            return f"src.{name.split('.', 1)[1]}[field={coords['field']}]"
        if mod == "dims":
            raise Untranslatable("表頭標籤")
        return f"{mod}.{name}" + ("[" + ", ".join(f"{k}={v}" for k, v in coords.items()) + "]" if coords else "")

    def cell(self, sh, c, r, depth=0):
        a = M.a1(c, r)
        if (sh, a) in self.tix:
            return self.target_text(self.tix[(sh, a)])
        if sh == "Gov_Map" and get_column_letter(c) in ("K", "L") and self.wb.value(sh, 1, r):
            # Gov_Map 登錄格的低、高（判斷欄）：讀 data/gov/gov_map.csv
            return f"gov.gm_{str(self.wb.value(sh, 1, r))[2:]}[field={'low' if get_column_letter(c) == 'K' else 'high'}]"
        raw = self.wb.formula(sh, c, r)
        is_f = isinstance(raw, str) and raw.startswith("=")
        if not is_f:
            if raw is None:
                raise Untranslatable(f"空白格 {sh}!{a}")
            if sh == "Checks":
                self.consts.append(f"Checks!{a}={raw!r}")
                if isinstance(raw, (int, float)) and not isinstance(raw, bool):
                    return fmt_num(raw) if raw >= 0 else f"(0 - {fmt_num(-raw)})"
                if '"' in str(raw):
                    raise Untranslatable(f"文字常數含引號 {sh}!{a}")
                return f'"{raw}"'
            raise Untranslatable(f"常數格 {sh}!{a} 不在文字資料庫的輸入表")
        if sh in M.FACE:
            res = M.resolve(self.wb, sh, c, r)
            fin = res["final"]
            if fin and (fin[0], M.a1(fin[1], fin[2])) in self.tix:
                return self.target_text(self.tix[(fin[0], M.a1(fin[1], fin[2]))])
            if fin and fin != (sh, c, r):
                return self.cell(fin[0], fin[1], fin[2], depth + 1)
        if sh not in INLINE_SHEETS:
            raise Untranslatable(f"公式格 {sh}!{a} 尚未搬進文字資料庫")
        if depth >= MAX_DEPTH:
            raise Untranslatable(f"展開過深 {sh}!{a}")
        return "(" + self.emit(parse(raw), sh, depth + 1) + ")"

    def formula(self, sh, text):
        return self.emit(parse(text), sh, 0)

    # ---- 範圍
    def area(self, n, sh):
        """節點（ref／name）→ (頁, c1, r1, c2, r2)。"""
        if n[0] == "ref":
            s, parts = split_ref(n[1])
            s = s or sh
            c1, r1 = column_index_from_string(parts[0][1]), parts[0][3]
            c2, r2 = (column_index_from_string(parts[-1][1]), parts[-1][3])
            return s, c1, r1, c2, r2
        if n[0] == "name" and n[1] in self.wb.names:
            return self.wb.names[n[1]]
        raise Untranslatable(f"不是範圍：{n}")

    def area_cells(self, n, sh, depth):
        s, c1, r1, c2, r2 = self.area(n, sh)
        out = []
        for r in range(r1, r2 + 1):
            for c in range(c1, c2 + 1):
                if self.wb.formula(s, c, r) is None:
                    continue
                v = self.wb.value(s, c, r)
                if not (isinstance(v, (int, float)) and not isinstance(v, bool)):
                    # 活頁簿的 SUM／MAX／MIN 會略過範圍內的文字；規則不能略過，交給程式檢查
                    raise Untranslatable(f"範圍內有文字格 {s}!{M.a1(c, r)}")
                out.append(self.cell(s, c, r, depth))
        if not out:
            raise Untranslatable("空範圍")
        return out

    def const_int(self, n, sh):
        """INDEX 的索引：數字、指向常數的引用，或兩者的加減乘除（以活頁簿現值代入，與名稱對照工具相同）。"""
        def ev(x):
            if x[0] == "num":
                return float(x[1])
            if x[0] == "paren":
                return ev(x[1])
            if x[0] == "neg":
                return -ev(x[1])
            if x[0] == "bin" and x[1] in "+-*/":
                a, b = ev(x[2]), ev(x[3])
                return {"+": a + b, "-": a - b, "*": a * b, "/": a / b if b else float("nan")}[x[1]]
            if x[0] in ("name", "ref"):
                s, c1, r1, c2, r2 = self.area(x, sh)
                v = self.wb.value(s, c1, r1)
                if (c1, r1) == (c2, r2) and isinstance(v, (int, float)) and not isinstance(v, bool):
                    return float(v)
            raise Untranslatable("INDEX 的索引不是常數")
        v = ev(n)
        if v != int(v):
            raise Untranslatable("INDEX 的索引不是整數")
        return int(v)

    # ---- AST → 文字
    def emit(self, n, sh, depth):
        t = n[0]
        if t == "num":
            return n[1]
        if t == "str":
            return n[1]
        if t == "paren":
            return "(" + self.emit(n[1], sh, depth) + ")"
        if t == "ref":
            s, parts = split_ref(n[1])
            if len(parts) != 1:
                raise Untranslatable(f"範圍 {n[1]} 出現在不支援的位置")
            return self.cell(s or sh, column_index_from_string(parts[0][1]), parts[0][3], depth)
        if t == "name":
            if n[1] not in self.wb.names:
                raise Untranslatable(f"未知名稱 {n[1]}")
            s, c1, r1, c2, r2 = self.wb.names[n[1]]
            if (c1, r1) != (c2, r2):
                raise Untranslatable(f"多格名稱 {n[1]} 出現在不支援的位置")
            return self.cell(s, c1, r1, depth)
        if t == "neg":
            return "(0 - " + self.emit(n[1], sh, depth) + ")"
        if t == "bin":
            op = n[1]
            if op == "&":
                raise Untranslatable("文字串接")
            a, b = self.emit(n[2], sh, depth), self.emit(n[3], sh, depth)
            return f"({a} {'==' if op == '=' else '!=' if op == '<>' else op} {b})"
        if t == "call":
            return self.call(n[1], n[2], sh, depth)
        raise Untranslatable(str(t))

    def args_expanded(self, args, sh, depth):
        out = []
        for a in args:
            is_range = (a[0] == "ref" and ":" in a[1]) or (
                a[0] == "name" and a[1] in self.wb.names and self.wb.names[a[1]][1:3] != self.wb.names[a[1]][3:5])
            out += self.area_cells(a, sh, depth) if is_range else [self.emit(a, sh, depth)]
        return out

    def call(self, f, args, sh, depth):
        e = lambda a: self.emit(a, sh, depth)  # noqa: E731
        if f == "IF" and len(args) == 3:
            return f"where({e(args[0])}, {e(args[1])}, {e(args[2])})"
        if f in ("AND", "OR"):
            return f"{f.lower()}({', '.join(e(a) for a in args)})"
        if f == "NOT":
            return f"not({e(args[0])})"
        if f == "ISNUMBER":
            return f"isnum({e(args[0])})"
        if f == "ABS":
            return f"abs({e(args[0])})"
        if f == "TRUE" and not args:
            return "(1 == 1)"
        if f in ("MAX", "MIN"):
            return f"{f.lower()}({', '.join(self.args_expanded(args, sh, depth))})"
        if f == "SUM":
            return "(" + " + ".join(self.args_expanded(args, sh, depth)) + ")"
        if f == "AVERAGE":
            xs = self.args_expanded(args, sh, depth)
            return "((" + " + ".join(xs) + f") / {len(xs)})"
        if f == "COUNT":
            # 計數「是數字的格」：逐格寫成 where(isnum(x), 1, 0) 相加（不略過文字格，所以不走 area_cells）
            xs = []
            for a in args:
                s_, c1, r1, c2, r2 = self.area(a, sh)
                xs += [self.cell(s_, c, r, depth) for r in range(r1, r2 + 1) for c in range(c1, c2 + 1)
                       if self.wb.formula(s_, c, r) is not None]
            return "(" + " + ".join(f"where(isnum({x}), 1, 0)" for x in xs) + ")"
        if f in ("COUNTIF", "COUNTIFS") and len(args) % 2 == 0:
            # 數「等於某段文字」的格：逐格寫成 where(x == "文字", 1, 0) 相加。
            # 第二組以後的條件若是對版面常數（表頭的層級索引，不在文字資料庫）的大小比較，抽取時就地判定（哪些欄算在內）。
            areas = [self.area(a, sh) for a in args[0::2]]
            crits = args[1::2]
            n = (areas[0][3] - areas[0][1] + 1) * (areas[0][4] - areas[0][2] + 1)
            terms = []
            for i in range(n):
                conds, keep = [], True
                for (s_, c1, r1, c2, r2), cr in zip(areas, crits):
                    w = c2 - c1 + 1
                    c, r = c1 + i % w, r1 + i // w
                    if cr[0] != "str":
                        raise Untranslatable(f"{f} 的條件不是文字")
                    t = cr[1].strip('"')
                    m = re.fullmatch(r"(<=|>=|<|>)(-?[0-9.]+)", t)
                    if m:
                        v = self.wb.value(s_, c, r)
                        raw = self.wb.formula(s_, c, r)
                        if (s_, M.a1(c, r)) in self.tix or (isinstance(raw, str) and raw.startswith("=")) or not isinstance(v, (int, float)):
                            raise Untranslatable(f"{f} 的大小條件不是對版面常數")
                        x = float(m.group(2))
                        keep = keep and {"<=": v <= x, ">=": v >= x, "<": v < x, ">": v > x}[m.group(1)]
                        self.consts.append(f"版面常數 {s_}!{M.a1(c, r)}={v!r} 就地判定「{t}」")
                    elif t.startswith(("<", ">", "=")) or "*" in t or "?" in t:
                        raise Untranslatable(f"{f} 的條件 {t}")
                    else:
                        conds.append(f'{self.cell(s_, c, r, depth)} == "{t}"')
                if keep:
                    terms.append(f"where(and({', '.join(conds)}), 1, 0)" if len(conds) > 1 else f"where({conds[0]}, 1, 0)")
            return "(" + " + ".join(terms) + ")" if terms else "0"
        if f == "IFERROR" and len(args) == 2:
            # 規則裡不設「出錯時的替代值」：算不出來就讓這條檢查報錯（比活頁簿嚴格）
            self.consts.append("IFERROR 的替代值不搬（算不出來＝檢查報錯）")
            return e(args[0])
        if f == "INDEX" and len(args) in (2, 3):
            s, c1, r1, c2, r2 = self.area(args[0], sh)
            idx = [self.const_int(a, sh) for a in args[1:]]
            if len(idx) == 1:
                c, r = (c1 + idx[0] - 1, r1) if r1 == r2 else (c1, r1 + idx[0] - 1)
            else:
                r, c = r1 + idx[0] - 1, c1 + idx[1] - 1
            if not (c1 <= c <= c2 and r1 <= r <= r2):
                raise Untranslatable("INDEX 超出範圍")
            return self.cell(s, c, r, depth)
        raise Untranslatable(f"函式 {f}()")


def write(path, rows, header):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=header, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in header})


# ---------------------------------------------------------------- Alloc O、P 節
def extract_rng(wb, tr, cellmap):
    ws = wb.wf["Alloc"]
    meta = [{"key": "rng_version", "value": ws["C177"].value,
             "note_zh": "區間端點產生時的活頁簿版本（v22.6 Alloc!C177，RNG_Version）；與 model/CURRENT 的檔名主幹不同＝區間過期"}]
    hdr = {c: ws.cell(182, c).value for c in range(3, 18)}
    ends = []
    for r in range(183, 444):
        if ws.cell(r, 2).value != "基準（即時）":
            continue
        name = ws.cell(r, 1).value
        assert ws.cell(r - 1, 1).value == name == ws.cell(r + 1, 1).value
        for c in range(3, 18):
            f = ws.cell(r, c).value
            lo, hi = ws.cell(r - 1, c).value, ws.cell(r + 1, c).value
            if f is None:
                assert lo is None and hi is None
                continue
            a = M.a1(c, r)
            if f in ("=CHK_VerifyFail", "=CHK_VerifyPass"):
                live = "chk.verify_fail" if "Fail" in f else "chk.verify_pass"
            else:
                try:
                    live = tr.formula("Alloc", f)
                except Untranslatable as e:
                    print(f"區間端點 {name} {a}：基準（即時）未能寫成規則：{e}")
                    live = ""
            ends.append({"name": name, "col": c - 2, "col_label_zh": hdr[c] if ws.cell(r, 4).value is not None else "",
                         "cell": f"Alloc!{a}", "lo": fmt_num(lo), "hi": fmt_num(hi), "live": live,
                         "note_zh": f"v22.6 Alloc 第 {r - 1}–{r + 1} 列；基準（即時）原公式 {f}"})
            cellmap.append({"sheet": "Alloc", "cell": a, "kind": "rng_live", "rule": f"rng_endpoints:{name}:{c - 2}"})
    fps, kinds = [], {}
    verify_rows = {}   # Checks 第幾列 → 驗證項目編號
    wc = wb.wf["Checks"]
    for r in range(149, 175):
        verify_rows[r] = wc.cell(r, 1).value
    for r in range(455, 1380):
        sh, ce, rec = ws.cell(r, 1).value, ws.cell(r, 2).value, ws.cell(r, 4).value
        assert ws.cell(r, 3).value == f"={sh}!{ce}", (r, ws.cell(r, 3).value)
        m = re.fullmatch(r"([A-Z]+)(\d+)", ce)
        col, row = m.group(1), int(m.group(2))
        target, kind, note = "", "", ""
        if (sh, ce) in tr.tix and tr.tix[(sh, ce)][0] == "dims":
            t = tr.tix[(sh, ce)]
            kind, note = "layout", f"版面常數（表頭索引）：已折成維度鍵 {t[1]}={t[2]['key']}，文字資料庫沒有可改的輸入"
        elif (sh, ce) in tr.tix:
            target, kind = tr.target_text(tr.tix[(sh, ce)]), "input"
        elif sh == "Checks" and row in verify_rows and col in ("H", "I"):
            # 驗證項目的通過帶：改存 data/gov/checks_verify.csv 的 lo／hi 欄，由測試直接比對該欄
            target, kind = "", "verify_band"
            note = f"驗證項目 {verify_rows[row]} 的通過帶{'下限' if col == 'H' else '上限'}：data/gov/checks_verify.csv"
        else:
            kind = "layout"
            lab = wb.wf[sh].cell(row, 1).value
            note = f"文字資料庫沒有對應的輸入列（該列標籤：{str(lab)[:40] if lab else '—'}）"
        fps.append({"sheet": sh, "cell": ce, "recorded": fmt_num(rec), "kind": kind, "textdb": target, "note_zh": note})
        kinds[kind] = kinds.get(kind, 0) + 1
    write(rel("data/gov/v22_6/rng_meta.csv"), meta, ["key", "value", "note_zh"])
    write(rel("data/gov/v22_6/rng_endpoints.csv"), ends, ["name", "col", "col_label_zh", "cell", "lo", "hi", "live", "note_zh"])
    write(rel("data/gov/v22_6/rng_fingerprint.csv"), fps, ["sheet", "cell", "recorded", "kind", "textdb", "note_zh"])
    print(f"區間端點 {len(ends)} 格（{len({e['name'] for e in ends})} 個名稱）；指紋 {len(fps)} 格 {kinds}")


# ---------------------------------------------------------------- Checks 頁
VERIFY_MODES = [
    ("softcap", "CHK_SoftCapFail"),
    ("calib_related", "校準相關（非獨立）："),
    ("identity_zero", "恆等式不成立（K 被改寫）"),
    ("identity", "恆等式不成立"),
]


def manual_verify(wb, tr, vid):
    """V18、V19、V23：活頁簿用 SUMPRODUCT 對整欄做布林運算；這裡逐列（欄）寫成等價的規則算式。回傳 (算式, 說明)。"""
    cell = lambda sh, a: tr.cell(sh, column_index_from_string(re.match(r"[A-Z]+", a).group()), int(re.search(r"\d+", a).group()))  # noqa: E731
    if vid in ("V18", "V19"):
        mn = cell("Tech_Registry", "J17")
        terms = []
        for r in range(5, 17):
            if vid == "V18":
                k, j = cell("Tech_Registry", f"K{r}"), cell("Tech_Registry", f"J{r}")
                terms.append(f'where({k} == "主流", where({j} >= {mn}, 0, 1), where({j} >= {mn}, 1, 0))')
            else:
                terms.append(f'where({cell("Tech_Registry", f"T{r}")} == "一致", 0, 1)')
        note = ("逐列比較「K 欄＝主流」與「J 欄 ≥ 主流門檻」是否一致，不一致的列數" if vid == "V18" else
                "T 欄（一致性檢查）不是『一致』的列數。活頁簿另外由公式重算每列應有的結果、與 T 欄比對（防 T 欄被手動改寫）；"
                "文字資料庫的 T 欄本身就是算式（tech_registry.tr_check），不可能被改寫，所以只算不一致列數——只能做到結論相同")
        return "(" + " + ".join(terms) + ")", note
    if vid == "V23":
        cnt, low = [], []
        for sh, last in (("Perf", "V"), ("Perf_Batch", "X")):
            for c in range(3, column_index_from_string(last) + 1):
                L = get_column_letter(c)
                tier = wb.value(sh, c, 7)
                if not (isinstance(tier, (int, float)) and tier <= 4):
                    continue
                b, u, sl = cell(sh, f"{L}87"), cell(sh, f"{L}89"), cell(sh, f"{L}41")
                pos = f"or(not(isnum({b})), {b} > 0)"
                cnt.append(f"where({pos}, 1, 0)")
                low.append(f"where(and(isnum({u}), isnum({sl})), where(and({pos}, {u} < {sl} * (1 - 0.000000001)), 1, 0), 0)")
        c_expr, d_expr = "(" + " + ".join(low) + ")", "(" + " + ".join(cnt) + ")"
        return f"where({d_expr} > 0, {c_expr}, 1)", "逐欄檢查 Perf（20 欄）與 Perf_Batch（22 欄）：批次 > 0 且每用戶速度低於 SLO 的欄數"
    return None, None


def manual_l1(wb, tr, cid):
    """H3、I3：活頁簿對 L1 第 5–200 列整欄做計數；這裡逐列寫成規則算式。回傳 (算式, 翻不了的列)。"""
    ws = wb.wf["L1"]
    terms, fails = [], []
    tol = tr.formula("L1", "=L1_JudgeTol") if cid == "I3" else None
    for r in range(5, 201):
        if ws.cell(r, 4).value is None:
            continue
        try:
            d = tr.cell("L1", 4, r)
            if cid == "H3":
                lo, hi = tr.cell("L1", 5, r), tr.cell("L1", 6, r)
                terms.append(f"where(and(isnum({d}), isnum({lo}), isnum({hi})), where(or({lo} > {d}, {d} > {hi}), 1, 0), 0)")
            else:
                pf = ws.cell(r, 16).value
                if not (isinstance(pf, str) and re.match(r"=IF\(ISNUMBER\(D\d+\),IF\(AND\(ISNUMBER\(M\d+\),ISNUMBER\(N\d+\)\),IF\(M\d+=N\d+,", pf)):
                    continue    # 判讀欄不是「與外部區間比較」的標準寫法（另 11 列用別的判讀文字，不會產生被計數的三種結果）
                mv, nv = ws.cell(r, 13).value, ws.cell(r, 14).value
                if mv is None or nv is None or any(isinstance(x, str) and not x.startswith("=") for x in (mv, nv)):
                    continue    # 沒有外部對照（空白或文字常數「—」）：判讀必為「無外部對照」，不計
                m, n = tr.cell("L1", 13, r), tr.cell("L1", 14, r)
                terms.append(f"where(and(isnum({d}), isnum({m}), isnum({n})), where({m} == {n}, "
                             f"where(abs({d} / {m} - 1) <= {tol}, 0, 1), where(or({d} < {m}, {d} > {n}), 1, 0)), 0)")
        except Untranslatable as e:
            fails.append(f"L1 第 {r} 列：{e}")
    return "(" + " + ".join(terms) + ")", fails


def extract_checks(wb, tr, cellmap):
    ws, wv = wb.wf["Checks"], wb.wv["Checks"]
    rules, cmap, verify = [], [], []
    section = ""

    def isf(v):
        return isinstance(v, str) and v.startswith("=")

    def try_rule(r, col, role, cid):
        """一格 → 規則；翻不了回傳原因。"""
        raw = ws.cell(r, col).value
        a = M.a1(col, r)
        if not isf(raw):
            return None, "常數"
        tr.consts = []
        try:
            ex = tr.formula("Checks", raw)
        except Untranslatable as e:
            return None, str(e)
        if len(ex) > 2000000:
            return None, "展開後過長（引用鏈經過多層尚未就地翻譯的介面格）"
        rules.append({"check_id": cid, "cell": f"Checks!{a}", "role": role, "expr": ex,
                      "consts": "；".join(dict.fromkeys(tr.consts)),
                      "note_zh": f"v22.6 原公式 {raw}"})
        cellmap.append({"sheet": "Checks", "cell": a, "kind": "check_rule", "rule": f"checks_rules:Checks!{a}"})
        return ex, None

    for r in range(3, ws.max_row + 1):
        a_, b_ = ws.cell(r, 1).value, ws.cell(r, 2).value
        if a_ is None and b_ is None:
            continue
        cells = {get_column_letter(c): ws.cell(r, c).value for c in range(1, 12) if ws.cell(r, c).value is not None}
        formulas = {k: v for k, v in cells.items() if isf(v)}
        if a_ is not None and b_ is None and not formulas:
            section = str(a_)[:60]
            continue
        if b_ in ("本模型（基準）", "本模型", "檢查", "驗證項目") or (a_ in ("編號", "項目")):
            continue
        base = {"xlsx_row": r, "section": section.split("（")[0].split("：")[0][:30]}
        if 149 <= r <= 174:      # V 節
            vid = str(a_)
            fF = ws.cell(r, 6).value
            mode = next((m for m, key in VERIFY_MODES if key in fF), "band")
            man_expr, man_note = manual_verify(wb, tr, vid)
            if man_expr is not None:
                e_expr, why = man_expr, None
                cellmap.append({"sheet": "Checks", "cell": f"E{r}", "kind": "check_rule", "rule": f"checks_verify:{vid}:e"})
            else:
                e_expr, why = try_rule(r, 5, "e", vid)
                if e_expr is not None:
                    rules.pop()   # E 的算式放在 checks_verify.csv，不重複放 checks_rules.csv
                    cellmap[-1]["rule"] = f"checks_verify:{vid}:e"
            for col, role in ((3, "model"), (4, "ref")):
                if isf(ws.cell(r, col).value):
                    try_rule(r, col, role, vid)
            cap = tr.formula("Checks", "=CHK_SoftCapFail") if mode == "softcap" else ""
            verify.append({"id": vid, "xlsx_row": r, "title_zh": ws.cell(r, 2).value, "kind_zh": ws.cell(r, 7).value,
                           "mode": mode, "e_expr": e_expr or "", "lo": txt(ws.cell(r, 8).value),
                           "hi": txt(ws.cell(r, 9).value), "softcap_expr": cap,
                           "source_zh": txt(ws.cell(r, 10).value),
                           "note_zh": (f"v22.6 Checks 第 {r} 列；E 欄原公式 {ws.cell(r, 5).value}"
                                       + (f"；E 欄未寫成算式（{why}）" if e_expr is None else "")
                                       + (f"；改寫：{man_note}" if man_expr is not None else ""))})
            cellmap.append({"sheet": "Checks", "cell": f"F{r}", "kind": "verify_result", "rule": f"checks_verify:{vid}:result"})
            cmap.append(dict(base, check_id=vid, title_zh=str(ws.cell(r, 2).value)[:80], level="驗證（V 節）",
                             kind_zh=ws.cell(r, 7).value, wb_cell=f"Checks!F{r}", wb_result_v22_6=txt(wv.cell(r, 6).value),
                             program="tools/textdb_gov.py verify_items()：" + (
                                 "E 以規則算式重算、F 以通過帶判定" if e_expr is not None else "E 未寫成算式"),
                             status="rule" if e_expr is not None else "pending", why=why or ""))
            continue
        if 144 <= r <= 147:
            key = {144: "verify_total", 145: "verify_pass", 146: "verify_fail", 147: "verify_warn"}[r]
            cellmap.append({"sheet": "Checks", "cell": f"F{r}", "kind": "verify_count", "rule": f"chk.{key}"})
            cmap.append(dict(base, check_id=str(a_), title_zh=str(b_)[:80], level="計數", kind_zh="",
                             wb_cell=f"Checks!F{r}", wb_result_v22_6=txt(wv.cell(r, 6).value),
                             program=f"tools/textdb_gov.py verify_counts()['{key}']", status="rule", why=""))
            continue
        # 其餘列：G、H、X、Y、K、M、Z…節是「編號／檢查／等級／筆數（D 欄）」；Block 1–5 是「項目／本模型（B 欄）／外部參照（C 欄）」
        coded = isinstance(ws.cell(r, 3).value, str) and ws.cell(r, 3).value in ("ERROR", "WARN", "INFO", "—") and r >= 73
        if r in (97, 98, 99):
            cmap.append(dict(base, check_id={97: "GOV_Errors", 98: "GOV_Warnings", 99: "GOV_Info"}[r], title_zh=str(b_)[:80],
                             level="合計", kind_zh="", wb_cell=f"Checks!D{r}", wb_result_v22_6=txt(wv.cell(r, 4).value),
                             program="tools/textdb_govmap.py gov_totals()：把各條程式檢查的筆數照活頁簿的加總清單相加",
                             status="program", why="合計列"))
            cellmap.append({"sheet": "Checks", "cell": f"D{r}", "kind": "gov_total", "rule": f"gov_totals:{r}"})
            continue
        if r == 100 or not (formulas or coded):
            continue
        if coded:
            cid, col, level = str(a_), 4, ws.cell(r, 3).value
            raw = ws.cell(r, 4).value
            if cid in ("H3", "I3"):
                ex, fails = manual_l1(wb, tr, cid)
                why = ("未涵蓋：" + "；".join(fails)) if fails else None
                if len(fails) <= 2:
                    rules.append({"check_id": cid, "cell": f"Checks!D{r}", "role": "count", "expr": ex, "consts": "",
                                  "note_zh": f"v22.6 原公式 {raw}；改寫：逐列（L1 第 5–200 列）寫成規則"})
                    cellmap.append({"sheet": "Checks", "cell": f"D{r}", "kind": "check_rule", "rule": f"checks_rules:Checks!D{r}"})
                else:
                    ex = None
                if ex is not None and why:
                    rules[-1]["note_zh"] += f"；{why}"
            elif isf(raw):
                ex, why = try_rule(r, 4, "count", cid)
            else:
                ex, why = None, "常數（建置時靜態檢查，活頁簿裡是寫死的數字）"
            cmap.append(dict(base, check_id=cid, title_zh=str(b_)[:80], level=level, kind_zh=txt(ws.cell(r, 7).value),
                             wb_cell=f"Checks!D{r}", wb_result_v22_6=txt(wv.cell(r, 4).value),
                             program="tools/textdb_gov.py checks()：規則算式" if ex else "",
                             status=("rule" if not why else "partial") if ex else "pending",
                             why=why or ""))
        else:
            cid = f"B{r}"
            done, whys = [], []
            for col, role in ((2, "model"), (3, "ref")):
                if isf(ws.cell(r, col).value):
                    ex, why = try_rule(r, col, role, cid)
                    (done if ex else whys).append(f"{get_column_letter(col)} 欄" + ("" if ex else f"：{why}"))
            for col in (5, 9):
                if isf(ws.cell(r, col).value):
                    ex, why = try_rule(r, col, "judge" if col == 5 else "const", cid)
                    (done if ex else whys).append(f"{get_column_letter(col)} 欄" + ("" if ex else f"：{why}"))
            cmap.append(dict(base, check_id=cid, title_zh=str(a_)[:80], level="對照／恆等式", kind_zh=txt(ws.cell(r, 7).value),
                             wb_cell=f"Checks!B{r}", wb_result_v22_6=txt(wv.cell(r, 2).value),
                             program=("tools/textdb_gov.py checks()：" + "、".join(done) + " 以規則算式重算") if done else "",
                             status="rule" if done and not whys else ("partial" if done else "pending"),
                             why="；".join(whys)))
    write(rel("data/gov/checks_rules.csv"), rules, ["check_id", "cell", "role", "expr", "consts", "note_zh"])
    write(rel("data/gov/checks_verify.csv"), verify, ["id", "xlsx_row", "title_zh", "kind_zh", "mode", "e_expr", "lo", "hi",
                                                      "softcap_expr", "source_zh", "note_zh"])
    print(f"Checks：規則 {len(rules)} 條；驗證項目 {len(verify)}（E 未寫成算式 {sum(1 for v in verify if not v['e_expr'])}）；"
          f"對照表 {len(cmap)} 列")
    return cmap


# ---------------------------------------------------------------- Gov_Map
GM_COLS = [("A", "gm_id"), ("B", "scope"), ("C", "sheet"), ("D", "cell"), ("E", "label_zh"), ("F", "category"),
           ("G", "range_role"), ("H", "src_id"), ("I", "relation"), ("J", "decision_id"), ("K", "low"), ("L", "high"),
           ("M", "range_text"), ("N", "reason"), ("O", "tag_change"), ("P", "sens_band"), ("U", "build_state"),
           ("AK", "reversal_threshold"), ("AL", "legacy_v13")]


def extract_govmap(wb, tr):
    ws, wv = wb.wf["Gov_Map"], wb.wv["Gov_Map"]
    rows, imap = [], []
    for r in range(5, ws.max_row + 1):
        if ws.cell(r, 1).value is None:
            continue
        row = {"xlsx_row": r}
        fnotes = []
        for col, fld in GM_COLS:
            c = column_index_from_string(col)
            raw = ws.cell(r, c).value
            row[fld] = txt(wv.cell(r, c).value)
            if isinstance(raw, str) and raw.startswith("="):
                fnotes.append(f"{fld}＝{raw}")
        q, rr = ws.cell(r, 17).value, ws.cell(r, 18).value
        row["model_link"] = q[1:] if isinstance(q, str) and q.startswith("=") else txt(q)
        row["src_link"] = rr[1:] if isinstance(rr, str) and rr.startswith("=") else txt(rr)
        row["formula_note"] = " ｜ ".join(fnotes)
        for col, fld in ((11, "low_rule"), (12, "high_rule")):
            raw = ws.cell(r, col).value
            row[fld] = ""
            if isinstance(raw, str) and raw.startswith("="):
                try:
                    row[fld] = tr.formula("Gov_Map", raw)
                except Untranslatable:
                    pass
        rows.append(row)
        # 登錄格 ↔ 輸入表的列
        sh, ce = row["sheet"], row["cell"]
        targets, missing = [], []
        m = re.fullmatch(r"([A-Z]+)(\d+)(?::([A-Z]+)(\d+))?", ce or "")
        if m and sh in wb.wf.sheetnames:
            c1, r1 = column_index_from_string(m.group(1)), int(m.group(2))
            c2 = column_index_from_string(m.group(3)) if m.group(3) else c1
            r2 = int(m.group(4)) if m.group(4) else r1
            for rr_ in range(r1, r2 + 1):
                for cc in range(c1, c2 + 1):
                    a = M.a1(cc, rr_)
                    if (sh, a) in tr.tix and tr.tix[(sh, a)][0] != "dims":
                        targets.append(tr.target_text(tr.tix[(sh, a)]))
                    elif wb.wf[sh].cell(rr_, cc).value is not None:
                        missing.append(a)
            status = "matched" if targets and not missing else ("partial" if targets else "unmatched")
        else:
            status = "unparsed"
        imap.append({"gm_id": row["gm_id"], "xlsx_row": r, "sheet": sh, "cell": ce, "status": status,
                     "textdb": ";".join(targets), "missing_cells": ";".join(missing)})
    write(rel("data/gov/gov_map.csv"), rows, ["xlsx_row"] + [f for _, f in GM_COLS] + ["model_link", "src_link", "low_rule", "high_rule", "formula_note"])
    nf = sum(1 for x in rows if "low＝" in x["formula_note"]) + sum(1 for x in rows if "high＝" in x["formula_note"])
    print(f"Gov_Map 低、高是公式的格 {nf}，其中寫成規則 {sum(1 for x in rows for k in ('low_rule', 'high_rule') if x[k])}")
    write(rel("data/names/_gov_input_map.csv"), imap, ["gm_id", "xlsx_row", "sheet", "cell", "status", "textdb", "missing_cells"])
    from collections import Counter
    print(f"Gov_Map：{len(rows)} 個登錄格；與輸入表對照 {dict(Counter(i['status'] for i in imap))}")


DEC_COLS = ["decision_id", "category", "item", "decision", "date", "basis", "status", "scope", "origin", "quote_pending"]


def extract_decisions(wb):
    """Decisions 頁（決策登錄；全部是常數）原值逐字存成資料表；Gov_Map 的「決策 ID 是否存在」檢查要查它。"""
    ws = wb.wf["Decisions"]
    rows = []
    for r in range(5, ws.max_row + 1):
        if all(ws.cell(r, c).value is None for c in range(1, 11)):
            continue
        row = {"xlsx_row": r}
        for i, fld in enumerate(DEC_COLS):
            row[fld] = txt(ws.cell(r, i + 1).value)
        rows.append(row)
    extra = [c for c in range(11, ws.max_column + 1) if any(ws.cell(r, c).value is not None for r in range(4, ws.max_row + 1))]
    assert not extra, f"Decisions 頁有未搬的欄：{extra}"
    write(rel("data/gov/decisions.csv"), rows, ["xlsx_row"] + DEC_COLS)
    print(f"Decisions：{len(rows)} 筆")


def extract_iface_targets(wb, tr):
    """Interface 每個有治理標註的列：它的值在文字資料庫由哪些名稱出值（供依賴清單重產）。"""
    from calc import expr as E
    rows = []
    for g in M.read_csv(rel("data/names/_interface_gov.csv")):
        if not g["gm_rows"]:
            continue
        r = int(g["xlsx_row"])
        names, fails = [], []
        for c in range(3, 18):
            raw = wb.formula("Interface", c, r)
            if raw is None:
                continue
            try:
                ex = tr.cell("Interface", c, r)
            except Untranslatable as e:
                fails.append(f"{M.a1(c, r)}：{e}")
                continue
            for ref in E.refs(E.parse(ex)):
                names.append(ref[1])
        rows.append({"xlsx_row": r, "ext_name": g["ext_name"], "textdb_names": ";".join(sorted(set(names))),
                     "untranslated": "；".join(fails)})
    write(rel("data/names/_interface_gov_targets.csv"), rows, ["xlsx_row", "ext_name", "textdb_names", "untranslated"])
    print(f"Interface 治理列 {len(rows)}；有任何一格未能對到文字資料庫 {sum(1 for r in rows if r['untranslated'])}；"
          f"完全對不到 {sum(1 for r in rows if not r['textdb_names'])}")


def extract_bridge_targets(wb, tr):
    """橋接表（data/inputs/_bridge_*.csv、<模組>_bridge.csv）的每一列是「另一頁某一格的凍結值」。
    那一格若已由別的模組算出，記下它的文字資料庫位置，依賴清單才能穿過橋接表繼續往上游追。"""
    import glob
    rows, seen = [], set()
    for path in sorted(glob.glob(rel("data/inputs/*.csv")) + glob.glob(rel("tests/calc/baseline_v22_6/*.csv"))):
        base = os.path.basename(path)
        if not (base.startswith("_bridge_") or "bridge" in base):
            continue
        for row in M.read_csv(path):
            m = re.search(r"v22\.6 活頁簿 ([A-Za-z_0-9]+)!([A-Z]+[0-9]+)", row.get("source", ""))
            if not m or (m.group(1), m.group(2)) in seen:
                continue
            seen.add((m.group(1), m.group(2)))
            t = tr.tix.get((m.group(1), m.group(2)))
            if t and t[0] not in ("src", "dims"):
                rows.append({"sheet": m.group(1), "cell": m.group(2), "textdb": tr.target_text(t)})
    write(rel("data/names/_bridge_targets.csv"), rows, ["sheet", "cell", "textdb"])
    print(f"橋接格 {len(seen)}，其中已由別的模組出值 {len(rows)}")


GOVMAP_COUNTS = ("E1", "E2", "E3", "E4", "E5", "E6", "E8", "E9", "E10", "E12", "W1", "W2", "I4", "I5", "I6", "I7", "I8",
                 "K1", "K2", "K5")
OVERRIDE = {
    "E7": ("program", "tools/textdb_govmap.py src_same_key_count()：由 data/src 重算同指標、同口徑、同對象的 Active 筆數", ""),
    "E11": ("not_applicable", "", "活頁簿裡是 builder 建置時寫死的 0（檢查 L1 數值欄有沒有被貼值）。文字資料庫的 L1 數值一律由算式表出值，沒有貼值這回事"),
    "E13": ("not_applicable", "", "檢查 SRC 紀錄有沒有超出 SRC_Index 頁預留的列數。索引改由程式從 data/src 產生，沒有預留列數的問題"),
    "X1": ("covered", "tests/calc/test_textdb_prodf2.py：Theory_Rev_Prod 第 90–96 列自我檢查 105 格由測試以折減改回基準重算", ""),
    "RG1": ("program", "tools/textdb_gov.py rng_status()：rng_version 對 rng_current", ""),
    "RG2": ("program", "tools/textdb_gov.py rng_status()['out_count']：871 格基準逐格對下限、上限", ""),
    "RG3": ("program", "tools/textdb_gov.py rng_status()['fp_mismatch']：輸入指紋", ""),
    "K6": ("pending", "", "Load_Bearing 頁未搬：要用「建置日」減審查日；建置日是 builder 建檔當天，文字資料庫沒有對應的日期，需 Project 決定用什麼日期"),
    "I1": ("pending", "", "DB_Evidence 頁（證據資料庫，全部是常數）未搬進文字資料庫"),
    "I2": ("pending", "", "DB_Evidence 頁未搬"),
    "B65": ("partial", None, "B 欄讀的 Har_In 第 77–80 列（METR 隱含 β，顯示用公式）未搬"),
    "B68": ("pending", "", "Sens_Har 頁未搬"),
}


def finish_checks_map(cmap):
    for r in cmap:
        cid = r["check_id"]
        if cid in GOVMAP_COUNTS:
            r["status"], r["why"] = "program", ""
            r["program"] = f"tools/textdb_govmap.py counts()['{cid}']：由 data/gov/gov_map.csv、data/src、_interface_gov.csv 的登錄資料重算"
        elif cid in OVERRIDE:
            st, prog, why = OVERRIDE[cid]
            r["status"] = st
            if prog is not None:
                r["program"] = prog
            r["why"] = why or r["why"]
        elif r["status"] == "partial" and "文字串接" in r["why"] and "未搬" not in r["why"]:
            r["status"] = "rule"
            r["why"] = "數值欄已寫成規則；" + r["why"] + "＝把數字排進說明文字，屬呈現層（不搬）"
    left = [r["check_id"] for r in cmap if r["status"] not in ("rule", "program", "covered", "not_applicable", "partial", "pending")]
    assert not left, left


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--xlsx", default=None)
    a = ap.parse_args(argv)
    xlsx = a.xlsx or rel("model/" + open(rel("model/CURRENT")).read().strip())
    wb = M.Workbook(xlsx)
    tr = RuleTr(wb, M.text_index(wb))
    cellmap = []
    extract_rng(wb, tr, cellmap)
    cmap = extract_checks(wb, tr, cellmap)
    finish_checks_map(cmap)
    extract_govmap(wb, tr)
    extract_decisions(wb)
    extract_iface_targets(wb, tr)
    extract_bridge_targets(wb, tr)
    write(rel("data/names/_checks_map.csv"), cmap, ["check_id", "xlsx_row", "section", "title_zh", "level", "kind_zh", "wb_cell",
                                                    "wb_result_v22_6", "status", "program", "why"])
    write(rel("tests/calc/textdb_g3_cellmap.csv"), cellmap, ["sheet", "cell", "kind", "rule"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
