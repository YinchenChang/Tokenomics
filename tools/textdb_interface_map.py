#!/usr/bin/env python3
"""文字資料庫 段 2B-B1：下游名稱對照表（快照改由文字資料庫產生的路線圖）。

用法：python3 tools/textdb_interface_map.py [--xlsx model/<活頁簿>.xlsx]

讀：
  data/names/_downstream_names.txt   下游實際讀取的名稱（P4-A 第 2 節大表，259 個）
  data/names/_sheet_owner.csv        已搬家的活頁簿頁 → 文字模組（只有這些頁的格才算「已在文字模組」）
  tests/calc/perf_rowmap.csv、training_rowmap.csv、*cellmap*.csv、data/inputs/<模組>.csv 的 source 欄
  data/src/*.csv（段 2B-A 的來源登錄）、data/names/*.csv（各模組的下游名稱對照，僅作對照）
  data/names/_interface_gov.csv      治理欄名稱段：Interface 每一列的四個治理標註欄（信心、用途、層級、更新日）存成資料欄
寫：
  data/names/_interface_map.csv        一個名稱一列（分類、轉接來源、是否已可由文字模組產生）
  data/names/_interface_map_cells.csv  一個儲存格一列（快照會讀的每一格的轉接鏈與文字模組位置）

分類（每一格）：
  empty     空白格
  constant  常數格（不是公式）
  forward   直接轉接：公式只是一個引用（=頁!格、=本頁格、=具名單格、=INDEX(範圍, 索引)），
            經 Interface／L1 的轉接一路追到第一個不在 Interface／L1 的格
  （介面層段）格對照表 status=label 且說明為 dims:<維度>:<鍵> 的文字表頭 → dims.csv 的標籤，記成 dims.<維度>[key=<鍵>]；
            Interface 上的文字表頭常數（IF_HdrCost）經段 A 的「常數格已在文字模組」規則出值。
  operation 在 Interface／L1 上另有運算（不是單純引用）；名稱本身在計算頁時（RNG_StaleFlag）亦記此類
            段 2F 起：這類格的公式若已就地翻成某個模組的算式（格對照表 status=face），視為已在文字模組
（段 G3）RNG_StaleFlag：值由程式檢查產生（tools/textdb_gov.py；資料在 data/gov/rng_*.csv），記成 rng.stale_flag；
            分類欄照舊記活頁簿的事實（另有運算）。
（治理欄名稱段）IFC_ 名稱的格：值取 data/names/_interface_gov.csv 同一列的欄位，記成 gov.<欄>[name=<介面名稱>]；
            分類欄照舊記活頁簿的事實（信心、用途、更新日在活頁簿是公式＝另有運算；層級是常數）。
INDEX 的索引以活頁簿快取值計算（例：Unit_Cost 第 6 列的世代索引，常數），索引用到的格記在 index_from。
本檔沒有任何數值參數；版面常數（第幾列是表頭、L1 的 D／E／F 欄）與 import_tokenomics.py 的讀法相同。
"""
import argparse
import ast
import csv
import glob
import operator
import os
import re
import sys

import openpyxl
from openpyxl.utils import column_index_from_string, get_column_letter

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FACE = ("Interface", "L1")
SRC_RECORD_COLS = {2: "指標", 4: "低", 5: "高", 6: "單位", 7: "口徑", 9: "日期", 10: "出處", 11: "來源等級", 15: "狀態"}
CLASS_ZH = {"constant": "常數", "forward": "轉接", "operation": "另有運算", "empty": "空白"}

REF_RE = re.compile(r"(?:'([^']+)'|([A-Za-z_][A-Za-z0-9_]*))!\$?([A-Z]{1,3})\$?(\d+)(?::\$?([A-Z]{1,3})\$?(\d+))?")
LOCAL_RE = re.compile(r"\$?([A-Z]{1,3})\$?(\d+)(?::\$?([A-Z]{1,3})\$?(\d+))?")
NAME_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_.]*")


def rel(p):
    return os.path.join(REPO, p)


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def parse_ref(text):
    m = re.fullmatch(r"'?([^'!]+)'?!\$?([A-Z]+)\$?(\d+)(?::\$?([A-Z]+)\$?(\d+))?", text)
    if not m:
        return None
    sh, c1, r1, c2, r2 = m.groups()
    c2, r2 = c2 or c1, r2 or r1
    return sh, column_index_from_string(c1), int(r1), column_index_from_string(c2), int(r2)


def a1(c, r):
    return f"{get_column_letter(c)}{r}"


class Workbook:
    def __init__(self, path):
        self.path = path
        self.wf = openpyxl.load_workbook(path)
        self.wv = openpyxl.load_workbook(path, data_only=True)
        self.names = {}
        for n, d in self.wf.defined_names.items():
            p = parse_ref(d.attr_text)
            if p:
                self.names[n] = p

    def formula(self, sh, c, r):
        return self.wf[sh].cell(r, c).value

    def value(self, sh, c, r):
        return self.wv[sh].cell(r, c).value


# ---------------------------------------------------------------- 公式解析（只辨認「單純引用」）
def split_args(s):
    out, depth, cur, q = [], 0, "", False
    for ch in s:
        if ch == '"':
            q = not q
        if not q and ch == "(":
            depth += 1
        elif not q and ch == ")":
            depth -= 1
        if not q and depth == 0 and ch == ",":
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    out.append(cur.strip())
    return out


def strip_parens(s):
    s = s.strip()
    while s.startswith("(") and s.endswith(")"):
        depth = 0
        for i, ch in enumerate(s):
            depth += ch == "("
            depth -= ch == ")"
            if depth == 0 and i < len(s) - 1:
                return s
        s = s[1:-1].strip()
    return s


def as_area(wb, here, text):
    """單一引用 → (頁, c1, r1, c2, r2)；不是單一引用回傳 None。"""
    text = text.strip()
    m = REF_RE.fullmatch(text)
    if m:
        sh = m.group(1) or m.group(2)
        c1, r1 = column_index_from_string(m.group(3)), int(m.group(4))
        c2 = column_index_from_string(m.group(5)) if m.group(5) else c1
        r2 = int(m.group(6)) if m.group(6) else r1
        return sh, c1, r1, c2, r2
    m = LOCAL_RE.fullmatch(text)
    if m:
        c1, r1 = column_index_from_string(m.group(1)), int(m.group(2))
        c2 = column_index_from_string(m.group(3)) if m.group(3) else c1
        r2 = int(m.group(4)) if m.group(4) else r1
        return here, c1, r1, c2, r2
    if NAME_RE.fullmatch(text) and text in wb.names:
        return wb.names[text]
    return None


_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def eval_index_arg(wb, here, text, used):
    """INDEX 的索引：引用以活頁簿快取值代入，只允許 + - * / 與括號。"""
    def sub(m):
        area = as_area(wb, here, m.group(0))
        if not area or area[1:3] != area[3:5]:
            raise ValueError(m.group(0))
        sh, c, r = area[0], area[1], area[2]
        used.append(f"{sh}!{a1(c, r)}")
        return repr(wb.value(sh, c, r))
    expr = re.sub(r"(?:'[^']+'|[A-Za-z_][A-Za-z0-9_]*)!\$?[A-Z]{1,3}\$?\d+|\$?[A-Z]{1,3}\$?\d+(?![A-Za-z0-9_(])", sub, text)

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -ev(n.operand)
        raise ValueError(text)
    v = ev(ast.parse(expr, mode="eval"))
    if float(v) != int(v):
        raise ValueError(text)
    return int(v)


def single_target(wb, here, formula):
    """公式是單純引用時回傳 (目標頁, 欄, 列, 方式, 索引用到的格)；否則 None。"""
    body = strip_parens(formula[1:])
    area = as_area(wb, here, body)
    if area:
        sh, c1, r1, c2, r2 = area
        if (c1, r1) == (c2, r2):
            return sh, c1, r1, "direct", []
        return None
    m = re.fullmatch(r"INDEX\((.*)\)", body, re.S)
    if not m:
        return None
    args = split_args(m.group(1))
    if len(args) not in (2, 3):
        return None
    area = as_area(wb, here, args[0])
    if not area:
        return None
    sh, c1, r1, c2, r2 = area
    used = []
    try:
        idx = [eval_index_arg(wb, here, x, used) for x in args[1:]]
    except (ValueError, SyntaxError, TypeError, ZeroDivisionError):
        return None
    if len(idx) == 1:
        if r1 == r2:
            c, r = c1 + idx[0] - 1, r1
        elif c1 == c2:
            c, r = c1, r1 + idx[0] - 1
        else:
            return None
    else:
        r, c = r1 + idx[0] - 1, c1 + idx[1] - 1
    if not (c1 <= c <= c2 and r1 <= r <= r2):
        return None
    return sh, c, r, "index", used


def resolve(wb, sh, c, r):
    """一格的轉接鏈 → dict(cls, hops, final, index_from, formula)。"""
    hops, index_from = [], []
    start = (sh, c, r)
    seen = set()
    while True:
        if (sh, c, r) in seen:
            return dict(cls="operation", hops=hops, final=None, index_from=index_from, note="轉接循環")
        seen.add((sh, c, r))
        raw = wb.formula(sh, c, r)
        is_f = isinstance(raw, str) and raw.startswith("=")
        if (sh, c, r) != start and sh not in FACE:
            return dict(cls="forward", hops=hops, final=(sh, c, r), index_from=index_from, note="")
        if not is_f:
            cls = "empty" if raw is None else "constant"
            if (sh, c, r) != start:  # 轉接到 Interface／L1 上的常數
                return dict(cls="constant", hops=hops, final=(sh, c, r), index_from=index_from, note="經轉接到 Interface／L1 的常數格")
            return dict(cls=cls, hops=hops, final=None, index_from=index_from, note="")
        t = single_target(wb, sh, raw)
        if t is None or sh not in FACE:
            note = "" if sh in FACE else f"名稱所在頁 {sh} 是計算頁，本格就是公式格"
            if (sh, c, r) != start:
                note = "經轉接到 Interface／L1 上另有運算的格"
            return dict(cls="operation", hops=hops, final=(sh, c, r) if (sh, c, r) != start else None,
                        index_from=index_from, note=note)
        tsh, tc, tr, how, used = t
        hops.append(f"{sh}!{a1(c, r)}→{tsh}!{a1(tc, tr)}" + ("（INDEX）" if how == "index" else ""))
        index_from += used
        sh, c, r = tsh, tc, tr


# ---------------------------------------------------------------- 已搬家的格 → 文字模組
def dims_table():
    keys, idx = {}, {}
    for r in read_csv(rel("data/dims.csv")):
        keys.setdefault(r["dim"], []).append((int(r["order"]), r["key"]))
        m = re.search(r"層級索引 (\d+)", r["note_zh"])
        if r["dim"] == "tier" and m:
            idx[("tier", int(m.group(1)))] = r["key"]
    for d, ks in keys.items():
        for o, k in ks:
            idx.setdefault((d, o), k)
    return idx


def text_index(wb):
    """(頁, 格) → (模組, 名稱, {維度: 鍵}, 依據)。只收 _sheet_owner.csv 列的頁。"""
    owner = {}
    for r in read_csv(rel("data/names/_sheet_owner.csv")):
        owner.setdefault(r["sheet"], set()).add(r["module"])
    di = dims_table()
    out = {}

    def put(sh, cell, mod, name, coords, why):
        if mod not in owner.get(sh, ()):
            return
        out.setdefault((sh, cell), (mod, name, coords, why))

    # Perf：列對照 × 欄（第 6 列世代索引→chip、第 7 列層級索引→tier）
    # 段 2D-1：世代索引不在 chip 維度、但在 gen 維度的欄（Rubin Ultra，S:V）→ 名稱加 _ru（少一個 chip 維度）；
    #          不隨世代變的名稱（沒有 _ru 版）沿用原名。
    perf_names = {r["name"] for r in read_csv(rel("data/formulas/perf.csv"))}
    for row in read_csv(rel("tests/calc/perf_rowmap.csv")):
        r = int(row["perf_row"])
        for c in range(3, wb.wf["Perf"].max_column + 1):
            g, t = wb.value("Perf", c, 6), wb.value("Perf", c, 7)
            if not isinstance(g, int) or not isinstance(t, int):
                continue
            if ("chip", g) in di:
                put("Perf", a1(c, r), "perf", row["name"], {"chip": di[("chip", g)], "tier": di[("tier", t)]},
                    "tests/calc/perf_rowmap.csv")
            elif ("gen", g) in di:
                ru = row["name"] + "_ru"
                put("Perf", a1(c, r), "perf", ru if ru in perf_names else row["name"], {"tier": di[("tier", t)]},
                    "tests/calc/perf_rowmap.csv（Rubin Ultra 欄）")
    for row in read_csv(rel("tests/calc/training_rowmap.csv")):
        if row["kind"] != "data":
            continue
        r = int(row["training_row"])
        for c in range(3, 23):
            g, t = wb.value("Training", c, 6), wb.value("Training", c, 7)
            if ("gen", g) in di and ("tier", t) in di:
                put("Training", a1(c, r), "training", row["name"], {"gen": di[("gen", g)], "tier": di[("tier", t)]},
                    "tests/calc/training_rowmap.csv")
    # 格對照表：upstream_cellmap（status=ok）、textdb_1f_cellmap 等（kind=data／mirror）
    for path in sorted(glob.glob(rel("tests/calc/*cellmap*.csv"))):
        for row in read_csv(path):
            ok = row.get("status") == "ok" or row.get("kind") in ("data", "mirror")
            face = row.get("status") == "face"
            m = re.fullmatch(r"dims:([a-z0-9_]+):(.+)", row.get("note_zh", "")) if row.get("status") == "label" else None
            if m and (row["sheet"] in FACE or row["sheet"] in owner):
                # 介面層段：文字表頭 → dims.csv 該鍵的標籤（label_zh）；記成 dims.<維度>[key=<鍵>]
                out.setdefault((row["sheet"], row["cell"]), ("dims", m.group(1), {"key": m.group(2)},
                                                             os.path.relpath(path, REPO) + "（表頭標籤）"))
                continue
            if not (ok or face) or not row["name"]:
                continue
            coords = dict(x.split("=", 1) for x in row["coords"].split(";") if x)
            if face:
                # 段 2F：Interface／L1 上另有運算的格，公式已就地翻成某個模組的算式（這些頁不另成模組，所以不查 _sheet_owner）
                if row["sheet"] in FACE:
                    out.setdefault((row["sheet"], row["cell"]), (row["module"], row["name"], coords,
                                                                 os.path.relpath(path, REPO) + "（就地翻譯）"))
                continue
            put(row["sheet"], row["cell"], row["module"], row["name"], coords, os.path.relpath(path, REPO))
    # 輸入表 source 欄寫的活頁簿位址（例 Train_In!C13）；橋接檔不算
    dimnames = {r["dim"] for r in read_csv(rel("data/dims.csv"))}
    # 共用輸入檔（2026-12-15：rollout_ref.csv 由 training 與 perf_batch 同讀）：不是模組；歸給 data/modules.csv 中
    # 最先登記它的模組（training），名稱仍寫成 training.<名稱>，與搬出前相同
    shared_owner, shared_cnt = {}, {}
    for r in read_csv(rel("data/modules.csv")):
        for x in (r.get("inputs") or "").split(";"):
            if x.strip():
                shared_owner.setdefault(x.strip(), r["module"])
                shared_cnt[x.strip()] = shared_cnt.get(x.strip(), 0) + 1
    shared_owner = {k: v for k, v in shared_owner.items() if shared_cnt[k] >= 2}  # 只有兩個以上模組同讀的檔才算共用
    for path in sorted(glob.glob(rel("data/inputs/*.csv"))):
        mod = os.path.splitext(os.path.basename(path))[0]
        if mod.startswith("_"):
            continue
        mod = shared_owner.get(mod, mod)
        for row in read_csv(path):
            m = re.search(r"v22\.6 活頁簿 ([A-Za-z_0-9]+)!([A-Z]+[0-9]+)", row.get("source", ""))
            if not m:
                continue
            coords = {d: row[d] for d in row if d in dimnames and row[d]}
            put(m.group(1), m.group(2), mod, row["name"], coords, f"data/inputs/{os.path.basename(path)}")
    # 來源登錄（段 2B-A，data/src）：數值、低、高三欄
    cols = {}
    for r in read_csv(rel("data/src/_columns.csv")):
        if r["field"] in ("value", "low", "high"):
            cols[(r["sheet"], r["field"])] = r["xlsx_col"]
    for (sh, row), rec in src_records().items():
        for fld in ("value", "low", "high"):
            if (sh, fld) in cols:
                out.setdefault((sh, f"{cols[(sh, fld)]}{row}"), ("src", f"{sh}.{rec['src_id']}", {"field": fld}, "data/src"))
    return out


def names_csv_entries():
    out = {}
    for path in sorted(glob.glob(rel("data/names/*.csv"))):
        base = os.path.basename(path)
        if base.startswith("_"):
            continue
        mod = base[:-4]
        for r in read_csv(path):
            out.setdefault(r["ext_name"], []).append(f"{mod}.{r['name']}" + (f"[{r['select']}]" if r["select"] else ""))
    return out


def src_records():
    out = {}
    for path in sorted(glob.glob(rel("data/src/SRC_*.csv"))):
        sh = os.path.basename(path)[:-4]
        for r in read_csv(path):
            out[(sh, int(r["xlsx_row"]))] = r
    return out


GOV_FIELDS = {"IFC_Conf": "conf", "IFC_Use": "use", "IFC_Layer": "layer", "IFC_Updated": "updated"}


def gov_table():
    """治理標註表：{Interface 列號: 該列}。檔案不存在時回傳空表（IFC_ 名稱即不可出值）。"""
    path = rel("data/names/_interface_gov.csv")
    if not os.path.exists(path):
        return {}
    return {int(r["xlsx_row"]): r for r in read_csv(path)}


def downstream_names():
    out = []
    for ln in open(rel("data/names/_downstream_names.txt"), encoding="utf-8"):
        ln = ln.split("#", 1)[0].strip()
        if ln:
            out.append(ln)
    return out


# ---------------------------------------------------------------- 快照會讀哪些格
def snapshot_cells(wb, n):
    """[(角色, 頁, 欄, 列)]：與 import_tokenomics.py 的讀法相同（值相關的格）。"""
    sh, c1, r1, c2, r2 = wb.names[n]
    if n.startswith("IFC_"):
        rows = {}
        for m, (msh, _, mr1, _, mr2) in wb.names.items():
            if m.startswith(("IF_", "IFW_")) and not m.startswith("IF_Hdr") and msh == sh and mr1 == mr2 and r1 <= mr1 <= r2:
                rows.setdefault(mr1, m)
        return [(f"by_name:{rows[r]}", sh, c1, r) for r in sorted(rows)]
    if sh.startswith("SRC_"):
        return [("value", sh, c1, r1)] + [(f"record:{k}", sh, c, r1) for c, k in SRC_RECORD_COLS.items() if c not in (2, 6)]
    if sh == "L1":
        out = [("value", sh, c1, r1), ("range_lo", sh, 5, r1), ("range_hi", sh, 6, r1)]
        src = wb.value(sh, 12, r1)
        if src and src != "—":
            out += [("ext_lo", sh, 13, r1), ("ext_hi", sh, 14, r1)]
        return out
    return [("value", sh, c, r) for r in range(r1, r2 + 1) for c in range(c1, c2 + 1)]


def build(xlsx):
    wb = Workbook(xlsx)
    tix = text_index(wb)
    ncsv = names_csv_entries()
    srcs = src_records()
    gov = gov_table()
    gov_ready = all(os.path.exists(rel(f"data/gov/{f}")) for f in ("rng_meta.csv", "rng_endpoints.csv", "rng_fingerprint.csv",
                                                                   "checks_verify.csv"))
    name_rows, cell_rows = [], []
    for n in downstream_names():
        if n not in wb.names:
            name_rows.append({"ext_name": n, "class": "缺名", "producible": "no", "note_zh": "v22.6 沒有此具名範圍"})
            continue
        sh, c1, r1, c2, r2 = wb.names[n]
        ref = f"{sh}!{a1(c1, r1)}" + ("" if (c1, r1) == (c2, r2) else f":{a1(c2, r2)}")
        cells = snapshot_cells(wb, n)
        counts, srcsheets, targets, blocking = {}, [], [], []
        n_val, n_cov = 0, 0
        is_src = sh.startswith("SRC_")
        for role, csh, c, r in cells:
            res = resolve(wb, csh, c, r)
            cls = res["cls"]
            fin = res["final"]
            tgt = ""
            if is_src:
                rec = srcs.get((csh, r))
                if rec is not None:
                    tgt = f"src.{csh}.{rec['src_id']}[col={get_column_letter(c)}]"
            elif n in GOV_FIELDS:
                # 治理欄名稱段：這一格的值是治理標註表同一列的欄位（鍵＝快照用的介面名稱）
                grow = gov.get(r)
                if grow is not None and role == f"by_name:{grow['ext_name']}":
                    tgt = f"gov.{GOV_FIELDS[n]}[name={grow['ext_name']}]"
            elif n == "RNG_StaleFlag" and gov_ready:
                # 段 G3：區間時效旗標由程式檢查出值（tools/textdb_gov.py rng_status()：端點版本、基準是否在區間內、輸入指紋）
                tgt = "rng.stale_flag"
            elif cls == "forward" and fin and (fin[0], a1(fin[1], fin[2])) in tix:
                mod, nm, co, why = tix[(fin[0], a1(fin[1], fin[2]))]
                tgt = f"{mod}.{nm}" + ("[" + ",".join(f"{k}={v}" for k, v in co.items()) + "]" if co else "")
            elif cls == "operation":
                # 段 2F：另有運算的格（本格，或經轉接到的 Interface／L1 格）若已就地翻成算式（對照表 status=face）→ 可出值
                op = fin if fin else (csh, c, r)
                if op[0] in FACE and (op[0], a1(op[1], op[2])) in tix:
                    mod, nm, co, why = tix[(op[0], a1(op[1], op[2]))]
                    tgt = f"{mod}.{nm}" + ("[" + ",".join(f"{k}={v}" for k, v in co.items()) + "]" if co else "")
            elif cls == "constant" and not fin and (csh, a1(c, r)) in tix:
                # 段 A：常數格本身已在文字模組：(1) 名稱直接定義在計算頁的常數格、該格已是某模組的輸入（RNG_ 區間端點）；
                # (2) L1 的文字常數格（外部低／高欄的「—」）已就地寫成文字常值（對照表 status=face）
                mod, nm, co, why = tix[(csh, a1(c, r))]
                tgt = f"{mod}.{nm}" + ("[" + ",".join(f"{k}={v}" for k, v in co.items()) + "]" if co else "")
            if role == "value" or role.startswith(("by_name", "record:")) or role in ("range_lo", "range_hi", "ext_lo", "ext_hi"):
                if cls != "empty":  # 空白格照抄空白，不擋
                    n_val += 1
                    if tgt:
                        n_cov += 1
                    else:
                        blocking.append(fin[0] if fin else csh)
            if role == "value" or role.startswith("by_name"):
                counts[cls] = counts.get(cls, 0) + 1
            if fin:
                srcsheets.append(fin[0])
            if tgt:
                targets.append(tgt.split("[")[0])
            cell_rows.append({
                "ext_name": n, "role": role, "cell": f"{csh}!{a1(c, r)}", "class": cls,
                "formula": wb.formula(csh, c, r) if isinstance(wb.formula(csh, c, r), str) and str(wb.formula(csh, c, r)).startswith("=") else "",
                "hops": " ; ".join(res["hops"]), "final_cell": f"{fin[0]}!{a1(fin[1], fin[2])}" if fin else "",
                "index_from": ";".join(dict.fromkeys(res["index_from"])), "textdb": tgt, "note_zh": res["note"],
            })
        if is_src:
            klass = "來源紀錄"
        else:
            main = [k for k in counts if k != "empty"] or ["empty"]
            klass = CLASS_ZH[main[0]] if len(main) == 1 else "混合"
        producible = n_val > 0 and n_cov == n_val
        name_rows.append({
            "ext_name": n, "prefix": n.split("_")[0], "sheet": sh, "ref": ref, "n_cells": len(cells),
            "class": klass, "class_counts": ";".join(f"{CLASS_ZH[k]}={v}" for k, v in sorted(counts.items())),
            "source_sheets": ";".join(dict.fromkeys(srcsheets)),
            "textdb_cells": f"{n_cov}/{n_val}", "producible": "yes" if producible else "no",
            "textdb_names": ";".join(dict.fromkeys(targets)),
            "names_csv": ";".join(ncsv.get(n, [])),
            "blocking_sheets": ";".join(sorted(set(blocking))) if not producible else "",
            "note_zh": "",
        })
    return name_rows, cell_rows


def write(path, rows, header):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=header, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in header})


NAME_HEADER = ["ext_name", "prefix", "sheet", "ref", "n_cells", "class", "class_counts", "source_sheets",
               "textdb_cells", "producible", "textdb_names", "names_csv", "blocking_sheets", "note_zh"]
CELL_HEADER = ["ext_name", "role", "cell", "class", "formula", "hops", "final_cell", "index_from", "textdb", "note_zh"]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--xlsx", default=None)
    a = ap.parse_args(argv)
    xlsx = a.xlsx or rel("model/" + open(rel("model/CURRENT")).read().strip())
    names, cells = build(xlsx)
    write(rel("data/names/_interface_map.csv"), names, NAME_HEADER)
    write(rel("data/names/_interface_map_cells.csv"), cells, CELL_HEADER)
    from collections import Counter
    print(f"{len(names)} 個名稱、{len(cells)} 格；分類 {dict(Counter(r['class'] for r in names))}；"
          f"可由文字資料庫產生 {sum(r['producible'] == 'yes' for r in names)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
