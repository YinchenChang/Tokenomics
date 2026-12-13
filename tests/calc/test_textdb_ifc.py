"""治理欄名稱段：IFC_Conf、IFC_Use、IFC_Layer、IFC_Updated 改由治理標註表（data/names/_interface_gov.csv）出值。

A. 搬家驗收（逐字等於 v22.6）
   1. 治理標註表每一列、每一欄逐字等於 v22.6 活頁簿 Interface 頁該格的值（456 列 × 4 欄，含空白列與文字常數）。
   2. 兩張表可由抽取工具從 v22.6 重產（一個字不差）。
   3. 四個名稱在名稱對照表標為可出值；259 個名稱裡只剩 RNG_StaleFlag 不可出值（258 個可出值）。
   4. --baseline 快照中四個名稱的值等於活頁簿，取值來源是文字資料庫。
B. 補回的程式檢查（活頁簿原本用公式保證、改成資料欄後要靠測試保證的規則）
   5. 信心欄＝由 Gov_Map 依賴列的 C 級／B 級旗標推得（有 C → C；否則有 B → B；否則 A）。
   6. 用途欄＝信心欄的固定對應文字（A 基準輸入／B 情境…／C 探索），加該列的固定尾註。
   7. 更新日欄＝依賴列中 SRC 審查日的最大值（沒有有效日期 → 「—」）。
   8. Gov_Map 依賴表的 SRC 等級、審查日與 data/src 的紀錄一致；C 級／B 級旗標可由 data/src 的等級重算。
      （data/src 改了等級或審查日而治理標註表沒跟著改 → 第 8 項或第 5、7 項會失敗。）
"""
import csv
import os
import re
import sys

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "tools"))
WB = os.path.join(REPO, "model", "20261212_Tokenomics_v22.6.xlsx")
GOV = os.path.join(REPO, "data", "names", "_interface_gov.csv")
DEPS = os.path.join(REPO, "data", "names", "_interface_gov_deps.csv")
FIELDS = {"IFC_Conf": "conf", "IFC_Use": "use", "IFC_Layer": "layer", "IFC_Updated": "updated"}
USE_OF = {"A": "基準輸入", "B": "情境、相對比較、反轉門檻", "C": "探索"}   # Interface S 欄公式的三個文字常數（標籤，不是參數）

needs_wb = pytest.mark.skipif(not os.path.exists(WB), reason="找不到 v22.6 活頁簿")


def read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@pytest.fixture(scope="module")
def gov():
    return read(GOV)


@pytest.fixture(scope="module")
def deps():
    return {int(r["gm_row"]): r for r in read(DEPS)}


@pytest.fixture(scope="module")
def wv():
    import openpyxl
    return openpyxl.load_workbook(WB, data_only=True)


def dep_rows(row, deps):
    out = []
    for part in row["gm_rows"].split(";"):
        a, _, b = part.partition(":")
        out += [deps[g] for g in range(int(a), int(b or a) + 1)]
    return out


# ------------------------------------------------------------------ A. 搬家驗收
@needs_wb
def test_every_cell_equals_workbook(gov, wv):
    """四欄 × 456 列逐字等於 v22.6（不經抽取工具，直接讀活頁簿的具名範圍）。"""
    import openpyxl
    wf = openpyxl.load_workbook(WB)
    ws = wv["Interface"]
    by_row = {int(r["xlsx_row"]): r for r in gov}
    counts, bad = {}, []
    for name, fld in FIELDS.items():
        m = re.fullmatch(r"Interface!\$([A-Z]+)\$(\d+):\$([A-Z]+)\$(\d+)", wf.defined_names[name].attr_text)
        assert m and m.group(1) == m.group(3), name
        r1, r2 = int(m.group(2)), int(m.group(4))
        assert sorted(by_row) == list(range(r1, r2 + 1)), name      # 一列不多、一列不少
        n = 0
        for r in range(r1, r2 + 1):
            v = ws[f"{m.group(1)}{r}"].value
            assert v is None or (isinstance(v, str) and v != ""), (name, r, v)   # 只有文字與空白兩種
            n += 1
            if (v or "") != by_row[r][fld]:
                bad.append((name, r, v, by_row[r][fld]))
        counts[name] = n
    assert counts == {n: 456 for n in FIELDS}
    assert not bad, bad[:20]


@needs_wb
def test_tables_regenerate_from_workbook(gov):
    import textdb_extract_ifc_gov as ex
    g, d = ex.build(WB)
    assert [{k: str(r.get(k, "")) for k in ex.GOV_HEADER} for r in g] == gov
    assert [{k: str(r.get(k, "")) for k in ex.DEP_HEADER} for r in d] == read(DEPS)


def test_table_shape(gov):
    assert len(gov) == 456
    named = [r["ext_name"] for r in gov if r["ext_name"]]
    assert len(named) == len(set(named)) == 356
    assert all(r["ext_name"].startswith(("IF_", "IFW_")) and not r["ext_name"].startswith("IF_Hdr") for r in gov if r["ext_name"])
    # 有名稱的列四欄都有值（快照不會輸出空值）
    assert [r["xlsx_row"] for r in gov if r["ext_name"] and not all(r[f] for f in FIELDS.values())] == []
    # 空白列四欄全空；非空白列四欄全有值
    for r in gov:
        vals = [bool(r[f]) for f in FIELDS.values()]
        assert all(vals) or not any(vals), r["xlsx_row"]
    assert sum(1 for r in gov if not r["conf"]) == 98


def test_names_producible():
    rows = {r["ext_name"]: r for r in read(os.path.join(REPO, "data", "names", "_interface_map.csv"))}
    for n, fld in FIELDS.items():
        assert rows[n]["producible"] == "yes" and rows[n]["textdb_cells"] == "356/356", n
        assert rows[n]["textdb_names"] == f"gov.{fld}", n
    assert len(rows) == 260   # 2026-12-14 加 IF_TokGW_Terra
    # 段 G3 起 RNG_StaleFlag 也由文字資料庫（程式檢查）出值：不可出值的名稱 0 個
    assert sorted(n for n, r in rows.items() if r["producible"] != "yes") == []
    cells = [r for r in read(os.path.join(REPO, "data", "names", "_interface_map_cells.csv")) if r["ext_name"] in FIELDS]
    assert len(cells) == 4 * 356
    assert all(r["textdb"] == f"gov.{FIELDS[r['ext_name']]}[name={r['role'].split(':', 1)[1]}]" for r in cells)
    cov = {r["ext_name"]: r["value_source"] for r in read(os.path.join(REPO, "data", "results", "_snapshot_coverage.csv"))}
    assert sum(v.startswith("textdb:") for v in cov.values()) == 260     # 段 G3 起含 RNG_StaleFlag；2026-12-14 加 IF_TokGW_Terra


@needs_wb
def test_baseline_snapshot_ifc_equals_workbook(gov, wv):
    import textdb_snapshot as ts
    snap = ts.build_snapshot(names=list(FIELDS), baseline=True)
    ws = wv["Interface"]
    by_name = {r["ext_name"]: r for r in gov if r["ext_name"]}
    for name, fld in FIELDS.items():
        it = snap["items"][name]
        assert it["valueSource"] == f"textdb:gov.{fld}"
        assert it["kind"] == "by_name" and len(it["values"]) == 356 and set(it["values"]) == set(by_name)
        for k, v in it["values"].items():
            assert isinstance(v, str) and v == ws[it["cells"][k].split("!")[1]].value, (name, k)


# ------------------------------------------------------------------ B. 補回的程式檢查
def formula_rows(gov):
    return [r for r in gov if r["gm_rows"]]


def test_origin_and_deps_present(gov, deps):
    assert len(formula_rows(gov)) == 357
    for r in gov:
        if r["gm_rows"]:
            assert r["origin"] == "公式／公式／常數／公式"
            assert dep_rows(r, deps)
        else:
            assert r["origin"] in ("空白／空白／空白／空白", "常數／常數／常數／常數") and not r["use_suffix"]


def test_conf_follows_gov_flags(gov, deps):
    bad = []
    for r in formula_rows(gov):
        d = dep_rows(r, deps)
        want = "C" if any(x["c_flag"] == "1" for x in d) else ("B" if any(x["b_flag"] == "1" for x in d) else "A")
        if r["conf"] != want:
            bad.append((r["xlsx_row"], r["conf"], want))
    assert not bad, bad[:20]


def test_use_follows_conf(gov):
    bad = [(r["xlsx_row"], r["use"]) for r in formula_rows(gov) if r["use"] != USE_OF[r["conf"]] + r["use_suffix"]]
    assert not bad, bad[:20]


def test_updated_is_latest_review_date(gov, deps):
    bad = []
    for r in formula_rows(gov):
        dates = [int(x["review_yyyymmdd"]) for x in dep_rows(r, deps)]
        m = max(dates)
        want = "—" if m == 0 else f"{str(m)[:4]}-{str(m)[4:6]}-{str(m)[6:]}"
        if r["updated"] != want:
            bad.append((r["xlsx_row"], r["updated"], want))
    assert not bad, bad[:20]


def test_deps_consistent_with_src(deps):
    """Gov_Map 依賴表的 SRC 等級、審查日＝data/src 同一筆紀錄；旗標可由等級重算（Gov_Map AD、AG、AH、AI、AJ 欄的規則）。"""
    import glob
    src = {}
    for path in sorted(glob.glob(os.path.join(REPO, "data", "src", "SRC_*.csv"))):
        for r in read(path):
            src.setdefault(r["src_id"], r)     # 活頁簿用 MATCH：重複時取第一筆
    bad, n_src, n_high = [], 0, 0
    for g, d in deps.items():
        rec = src.get(d["src_id"]) if d["src_id"] not in ("", "—") else None
        high = d["segment"] == "高"
        grade = rec["grade"] if rec else "—"
        if rec:
            n_src += 1
        if d["src_grade"] != grade:
            bad.append((g, "src_grade", d["src_grade"], grade))
        w2 = "1" if (high and grade == "3") else "0"
        c = "1" if (high and (w2 == "1" or d["e3_no_range"] == "1")) else "0"
        b = "1" if (high and c == "0" and (d["category"] != "原始數據" or grade != "1")) else "0"
        date = (rec["review_date"] if (high and rec) else "—")
        ymd = date.replace("-", "") if (len(date) == 10 and date.replace("-", "").isdigit()) else "0"
        n_high += high
        for fld, want in (("w2_grade3_high", w2), ("c_flag", c), ("b_flag", b), ("review_date", date), ("review_yyyymmdd", ymd)):
            if d[fld] != want:
                bad.append((g, fld, d[fld], want))
    assert n_src > 0 and n_high > 0
    assert not bad, bad[:20]
