#!/usr/bin/env python3
"""文字資料庫 治理欄名稱段：把 Interface 頁的四個治理標註欄（IFC_Conf、IFC_Use、IFC_Layer、IFC_Updated）
與它們讀到的 Gov_Map 欄，從 v22.6 活頁簿（LibreOffice 重算後的值）原樣抽成兩張對照表。

用法：python3 tools/textdb_extract_ifc_gov.py [--xlsx model/<活頁簿>.xlsx]

寫：
  data/names/_interface_gov.csv       Interface 第 6–461 列一列一筆（含空白列）：四欄的值逐字照抄；
                                      另記這一列的公式讀 Gov_Map 的哪些列（gm_rows）與「用途」欄公式尾端另接的文字（use_suffix）。
  data/names/_interface_gov_deps.csv  Gov_Map 一列一筆：四欄公式實際用到的欄（類別、敏感度分段、SRC_ID、缺區間旗標、
                                      C 級／B 級旗標、SRC 審查日），供程式檢查用。
本檔是一次性的抽取工具（搬家時用）。搬家後這兩張表本身就是要維護的資料，不再由活頁簿重產；
tests/calc/test_textdb_ifc.py 檢查它們逐字等於 v22.6，並檢查表內、以及與 data/src 的一致性。
本檔沒有任何數值參數；版面常數（治理欄的欄位、Gov_Map 的欄位）取自活頁簿的具名範圍與第 4 列表頭。
"""
import argparse
import csv
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools"))

from textdb_interface_map import Workbook, a1, rel, snapshot_cells  # noqa: E402

COLS = [("conf", "IFC_Conf"), ("use", "IFC_Use"), ("layer", "IFC_Layer"), ("updated", "IFC_Updated")]
GOV_HEADER = ["xlsx_row", "ext_name", "other_names", "label_zh", "conf", "use", "layer", "updated",
              "origin", "gm_rows", "use_suffix"]
# Gov_Map 欄：表頭原文開頭 → 英文欄名（以表頭找欄，不寫死欄字母）
DEP_FIELDS = [("GM_ID", "gm_id"), ("工作表", "sheet"), ("格", "cell"), ("類別", "category"), ("區間角色", "range_role"),
              ("SRC_ID", "src_id"), ("CC 敏感度分段", "segment"), ("SRC 等級", "src_grade"), ("E3 缺區間", "e3_no_range"),
              ("W2 3 級×高段", "w2_grade3_high"), ("IFC：C 級旗標", "c_flag"), ("IFC：B 級旗標", "b_flag"),
              ("IFC：SRC 審查日", "review_date"), ("IFC：審查日數值", "review_yyyymmdd")]
DEP_HEADER = ["gm_row"] + [f for _, f in DEP_FIELDS]
GM_REF = re.compile(r"Gov_Map!\$([A-Z]+)\$(\d+)(?::\$([A-Z]+)\$(\d+))?")
USE_BODY = re.compile(r'=IF\(R(\d+)="—","—",IF\(R\1="A","基準輸入",IF\(R\1="B","情境、相對比較、反轉門檻","探索"\)\)\)(?:&"([^"]*)")?')


def text(v):
    """活頁簿的值 → CSV 文字（空白格寫空字串；整數不帶小數點）。"""
    if v is None:
        return ""
    if isinstance(v, float) and v == int(v):
        return str(int(v))
    return str(v)


def gm_ranges(formula, col):
    """公式裡對 Gov_Map 某一欄的引用 → 「起:迄;…」（照公式出現的順序）。"""
    out = []
    for m in GM_REF.finditer(formula):
        if m.group(1) != col:
            continue
        out.append(m.group(2) if not m.group(4) else f"{m.group(2)}:{m.group(4)}")
    return ";".join(out)


def build(xlsx):
    wb = Workbook(xlsx)
    cols = {}
    for fld, name in COLS:
        sh, c1, r1, c2, r2 = wb.names[name]
        assert sh == "Interface" and c1 == c2, name
        cols[fld] = (c1, r1, r2)
    r1, r2 = cols["conf"][1], cols["conf"][2]
    assert all(v[1:] == (r1, r2) for v in cols.values())
    # 快照用哪個名稱當這一列的鍵（與 import_tokenomics 相同的讀法）
    key = {r: role.split(":", 1)[1] for role, _, _, r in snapshot_cells(wb, "IFC_Conf")}
    others = {}
    for n, (sh, c1_, ra, c2_, rb) in wb.names.items():
        if sh == "Interface" and ra == rb and r1 <= ra <= r2 and not n.startswith("IFC_"):
            others.setdefault(ra, []).append(n)
    # Gov_Map 欄位
    gm_f, gm_v = wb.wf["Gov_Map"], wb.wv["Gov_Map"]
    head = {c: str(gm_f.cell(4, c).value or "") for c in range(1, gm_f.max_column + 1)}
    gcol = {}
    for prefix, fld in DEP_FIELDS:
        hit = [c for c, h in head.items() if h == prefix or h.startswith(prefix)]
        assert len(hit) == 1, (prefix, hit)
        gcol[fld] = hit[0]
    from openpyxl.utils import get_column_letter as L
    c_letter, b_letter, d_letter = L(gcol["c_flag"]), L(gcol["b_flag"]), L(gcol["review_yyyymmdd"])

    gov, used_rows = [], set()
    for r in range(r1, r2 + 1):
        row = {"xlsx_row": r, "ext_name": key.get(r, ""),
               "other_names": ";".join(n for n in sorted(others.get(r, [])) if n != key.get(r)),
               "label_zh": text(wb.value("Interface", 1, r))}
        kinds = []
        for fld, _ in COLS:
            c = cols[fld][0]
            raw = wb.formula("Interface", c, r)
            row[fld] = text(wb.value("Interface", c, r))
            assert not (wb.value("Interface", c, r) == "" ), (fld, r)   # 空字串與空白格要分得開
            kinds.append("空白" if raw is None else ("公式" if isinstance(raw, str) and raw.startswith("=") else "常數"))
        row["origin"] = "／".join(kinds)     # 四欄依序：信心／用途／層級／更新日
        fconf = wb.formula("Interface", cols["conf"][0], r)
        if isinstance(fconf, str) and fconf.startswith("="):
            rc, rb = gm_ranges(fconf, c_letter), gm_ranges(fconf, b_letter)
            # 更新日欄讀右邊一欄（暫存 yyyymmdd 的數值欄）；該欄讀 Gov_Map 審查日數值欄
            fnum = wb.formula("Interface", cols["updated"][0] + 1, r)
            rd = gm_ranges(fnum, d_letter)
            assert rc and rc == rb == rd, (r, rc, rb, rd)   # 三個公式讀同一組 Gov_Map 列
            row["gm_rows"] = rc
            fuse = wb.formula("Interface", cols["use"][0], r)
            m = USE_BODY.fullmatch(fuse)
            assert m and int(m.group(1)) == r, (r, fuse)
            row["use_suffix"] = m.group(2) or ""
            for part in rc.split(";"):
                a, _, b = part.partition(":")
                used_rows.update(range(int(a), int(b or a) + 1))
        gov.append(row)

    deps = []
    for g in range(5, gm_f.max_row + 1):
        if gm_v.cell(g, gcol["gm_id"]).value in (None, ""):
            assert g not in used_rows, g
            continue
        d = {"gm_row": g}
        for _, fld in DEP_FIELDS:
            d[fld] = text(gm_v.cell(g, gcol[fld]).value)
        deps.append(d)
    assert used_rows <= {d["gm_row"] for d in deps}
    return gov, deps


def write(path, rows, header):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=header, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in header})


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--xlsx", default=None)
    a = ap.parse_args(argv)
    xlsx = a.xlsx or rel("model/" + open(rel("model/CURRENT")).read().strip())
    gov, deps = build(xlsx)
    write(rel("data/names/_interface_gov.csv"), gov, GOV_HEADER)
    write(rel("data/names/_interface_gov_deps.csv"), deps, DEP_HEADER)
    print(f"_interface_gov.csv {len(gov)} 列（有名稱 {sum(bool(r['ext_name']) for r in gov)}）；_interface_gov_deps.csv {len(deps)} 列")
    return 0


if __name__ == "__main__":
    sys.exit(main())
