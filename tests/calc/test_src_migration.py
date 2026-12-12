"""段 2B-A：來源登錄頁（SRC_*，SRC_Index 除外）搬成 data/src/*.csv 的驗收。

- 每頁每格與 v22.6 活頁簿逐格相同（文字逐字相同；數字相等；公式格＝LibreOffice 快取值，原公式在 formula_note）
- 列數相同（第 5 列起每一個有值的列都搬）；代號（src_id）不重複（頁內與跨頁）
- 第 1–3 列說明、第 4 列表頭完整保存在 _sheet_notes.csv、_columns.csv
"""
import csv
import os

import openpyxl
import pytest
from openpyxl.utils import column_index_from_string

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WB = os.path.join(REPO, "model", "20261212_Tokenomics_v22.6.xlsx")
SRC_DIR = os.path.join(REPO, "data", "src")
SHEETS = ["SRC_HW", "SRC_DC", "SRC_Model", "SRC_Perf", "SRC_Price", "SRC_Cap", "SRC_Harness", "SRC_Demand"]


@pytest.fixture(scope="module")
def wbs():
    if not os.path.exists(WB):
        pytest.skip("找不到 v22.6 活頁簿")
    return openpyxl.load_workbook(WB), openpyxl.load_workbook(WB, data_only=True)


def read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def columns():
    out = {}
    for r in read(os.path.join(SRC_DIR, "_columns.csv")):
        out.setdefault(r["sheet"], []).append((r["xlsx_col"], r["field"], r["header_zh"]))
    return out


def test_sheet_list_complete(wbs):
    wf, _ = wbs
    want = [ws.title for ws in wf.worksheets if ws.title.startswith("SRC_") and ws.title != "SRC_Index"]
    assert want == SHEETS
    assert sorted(columns()) == sorted(SHEETS)
    for s in SHEETS:
        assert os.path.exists(os.path.join(SRC_DIR, f"{s}.csv"))


def same_cell(text, v):
    if v is None:
        return text == ""
    if isinstance(v, bool):
        return text == ("TRUE" if v else "FALSE")
    if isinstance(v, (int, float)):
        try:
            return float(text) == float(v)
        except ValueError:
            return False
    return text == v


@pytest.mark.parametrize("sheet", SHEETS)
def test_cell_by_cell(wbs, sheet):
    wf, wv = wbs
    ws, vs = wf[sheet], wv[sheet]
    cols = columns()[sheet]
    # 表頭原文
    for letter, field, zh in cols:
        assert ws[f"{letter}4"].value == zh
    used = {column_index_from_string(l) for l, _, _ in cols}
    assert {c for c in range(1, ws.max_column + 1) if ws.cell(4, c).value is not None} == used
    rows = read(os.path.join(SRC_DIR, f"{sheet}.csv"))
    wb_rows = [r for r in range(5, ws.max_row + 1)
               if any(ws.cell(r, c).value is not None for c in range(1, ws.max_column + 1))]
    assert [int(r["xlsx_row"]) for r in rows] == wb_rows, "列數或列序不同"
    bad, n_cells, n_formula = [], 0, 0
    for rec in rows:
        r = int(rec["xlsx_row"])
        notes = {}
        if rec["formula_note"]:
            for part in rec["formula_note"].split(" ｜ "):
                k, f = part.split("=", 1)
                notes[k] = f
        for letter, field, _ in cols:
            raw = ws[f"{letter}{r}"].value
            n_cells += 1
            if isinstance(raw, str) and raw.startswith("="):
                n_formula += 1
                if notes.pop(field, None) != raw:
                    bad.append(f"{letter}{r} 公式不符")
                v = vs[f"{letter}{r}"].value
            else:
                v = raw
            if not same_cell(rec[field], v):
                bad.append(f"{letter}{r}：CSV {rec[field]!r} vs 活頁簿 {v!r}")
        assert not notes, f"第 {r} 列 formula_note 多出 {notes}"
        # 表頭外的欄必須是空的
        for c in range(1, ws.max_column + 1):
            if c not in used:
                assert ws.cell(r, c).value is None
    assert not bad, bad[:20]
    assert n_cells > 0


def test_src_id_unique():
    seen = {}
    for s in SHEETS:
        for rec in read(os.path.join(SRC_DIR, f"{s}.csv")):
            i = rec["src_id"]
            assert i, f"{s} 第 {rec['xlsx_row']} 列沒有代號"
            assert i not in seen, f"代號 {i} 重複：{seen[i]} 與 {s}"
            seen[i] = s


def test_sheet_notes(wbs):
    wf, _ = wbs
    notes = {(r["sheet"], int(r["xlsx_row"])): r["text"] for r in read(os.path.join(SRC_DIR, "_sheet_notes.csv"))}
    for s in SHEETS:
        for r in (1, 2, 3):
            assert notes.get((s, r)) == wf[s].cell(r, 1).value
            for c in range(2, wf[s].max_column + 1):
                assert wf[s].cell(r, c).value is None
