"""搬家驗收（段 1F）：Perf_Batch → perf_batch（C:V）＋ perf_batch_fp8（W、X）；Inputs → inputs_global。

對照表 tests/calc/textdb_1f_cellmap.csv（tools/textdb_extract_1f.py 產生）：活頁簿每一格 → 模組、name、維度鍵、種類
（data＝資料格；mirror＝Inputs 單值列 D、F 欄的 =E 鏡像；dim＝Perf_Batch 世代／層級表頭；heading＝標題列）。
本測試另行定義兩頁的資料區，獨立檢查對照表涵蓋資料區內每一個有值的格。
數值相對誤差 ≤ 1e-9，文字逐字相同。另驗：沿用 perf 的列在活頁簿上確實與 Perf 同列同公式；
輸入等於 source 位址的值；training、dc_cost 橋接表（及 dc_cost、perf 抄自 Inputs 的常數）中來自這兩頁的值等於新模組結果。
"""
import csv
import os
import re

import openpyxl
import pytest

from calc import load

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WB = os.path.join(REPO, "model", "20261212_Tokenomics_v22.6.xlsx")
CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_1f_cellmap.csv")
MODS = ["perf_batch", "perf_batch_fp8", "inputs_global"]
RTOL = 1e-9
SRC_ADDR = re.compile(r"v22\.6 活頁簿 ([A-Za-z_0-9]+)!([A-Z]+[0-9]+)")
PB_COLS = [chr(c) for c in range(ord("C"), ord("X") + 1)]      # C..X（W、X＝FP8 情境）
PB_ROWS = range(1, 122)
IN_COLS, IN_ROWS = ["D", "E", "F"], range(4, 39)
# Perf_Batch 與 Perf 公式不同的列（活頁簿逐列比較的結果；第 108 列公式相同但維度不同，見算式說明）
PB_OWN = {41, 43, 44, 53, 76, 93, 94, 108, 120, 121}
FP8_OWN = {14, 53}               # W、X 欄與 C:V 欄公式不同的列（第 19、20 列為常數輸入）
FP8_INPUT_ROWS = {19, 20}
XLINK = re.compile(r"^[a-z_]+\.[a-z0-9_]+(\[[^\]]*\])?$")   # 單純讀上游模組一個名稱


def same(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if b == 0:
            return a == 0
        return abs(a - b) <= RTOL * max(abs(a), abs(b))
    return a == b


@pytest.fixture(scope="module")
def wbv():
    if not os.path.exists(WB):
        pytest.skip("找不到 v22.6 活頁簿")
    return openpyxl.load_workbook(WB, data_only=True)


@pytest.fixture(scope="module")
def wbf():
    if not os.path.exists(WB):
        pytest.skip("找不到 v22.6 活頁簿")
    return openpyxl.load_workbook(WB)


@pytest.fixture(scope="module")
def models():
    out = {}
    for m in MODS:
        mod = load(m, REPO)
        mod.compute()
        out[m] = mod
    return out


@pytest.fixture(scope="module")
def bmodels():
    """與 v22.6 活頁簿比對用：共用輸入 rollout_ref_isl（2026-12-15 起 training 與 perf_batch 同讀，現行值 15811）回 v22.6 基線值。"""
    import sys
    sys.path.insert(0, os.path.join(REPO, "tools"))
    from training_cases import baseline_overrides
    base = os.path.join(REPO, "tests", "calc", "baseline_v22_6")
    out = {}

    def tree(m):
        for c in m.ext.values():
            if not c.values:
                tree(c)
        m.compute(baseline_overrides(m, base))
    for m in MODS:
        mod = load(m, REPO)
        tree(mod)
        out[m] = mod
    return out


def cellmap():
    with open(CELLMAP, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["_coords"] = dict(x.split("=") for x in r["coords"].split(";")) if r["coords"] else {}
    return rows


def full_coords(model, coords):
    """本格座標加上 dims.csv map 欄對應過去的維度（pbx → gen、tier）。"""
    out = dict(coords)
    for d, k in coords.items():
        out.update(model.dim_map.get((d, k), {}))
    return out


def value_at(model, name, coords):
    c = full_coords(model, coords)
    return model.values[name][tuple(c[d] for d in model.dims_of(name))]


def row_of(cell):
    return int(re.sub(r"[A-Z]", "", cell))


# ---------------------------------------------------------------- 逐格比對
@pytest.mark.parametrize("sheet", ["Perf_Batch", "Inputs"])
def test_every_data_cell_matches_workbook(bmodels, wbv, sheet):
    bad, n_num, n_txt = [], 0, 0
    for r in cellmap():
        if r["sheet"] != sheet or r["kind"] not in ("data", "mirror"):
            continue
        want = wbv[sheet][r["cell"]].value
        got = value_at(bmodels[r["module"]], r["name"], r["_coords"])
        if isinstance(want, str):
            n_txt += 1
        else:
            n_num += 1
        if not same(got, want):
            bad.append(f"{sheet}!{r['cell']} {r['module']}.{r['name']}{r['_coords']}：{got!r} vs {want!r}")
    assert not bad, "\n".join(bad[:30])
    assert n_num > 0
    print(f"{sheet}：數值 {n_num} 格、文字 {n_txt} 格，不一致 0")


def test_cell_counts():
    """固定格數，防對照表悄悄縮水：Perf_Batch 99 個資料列 × 22 欄；Inputs 28 個數值列。"""
    cm = cellmap()
    pb = [r for r in cm if r["sheet"] == "Perf_Batch" and r["kind"] == "data"]
    assert len(pb) == 99 * 22
    ig = [r for r in cm if r["sheet"] == "Inputs" and r["kind"] in ("data", "mirror")]
    assert len(ig) == 29 * 3


# ---------------------------------------------------------------- 對照表涵蓋
def test_cellmap_covers_perf_batch(wbf):
    ws = wbf["Perf_Batch"]
    cm = {(r["cell"]): r for r in cellmap() if r["sheet"] == "Perf_Batch"}
    for row in PB_ROWS:
        filled = [c for c in PB_COLS if ws[f"{c}{row}"].value is not None]
        label = ws[f"A{row}"].value
        if not filled and label is None:
            assert all(f"{c}{row}" not in cm for c in PB_COLS), row
            continue
        kinds = {cm[f"{c}{row}"]["kind"] for c in PB_COLS if f"{c}{row}" in cm}
        assert len(kinds) == 1, (row, kinds)
        kind = kinds.pop()
        if kind == "heading":
            # 標題列 C:V 沒有數值（第 3 列只有 W、X 欄的情境說明文字）
            assert all(not isinstance(ws[f"{c}{row}"].value, (int, float)) for c in PB_COLS), row
        else:
            assert filled == PB_COLS, (row, filled)
            assert all(f"{c}{row}" in cm for c in PB_COLS), row
    assert all(PB_ROWS.start <= row_of(c) < PB_ROWS.stop for c in cm)


def test_cellmap_covers_inputs(wbf):
    ws = wbf["Inputs"]
    cm = {r["cell"]: r for r in cellmap() if r["sheet"] == "Inputs"}
    want = {f"{c}{row}" for row in IN_ROWS for c in IN_COLS if ws[f"{c}{row}"].value is not None}
    assert want == set(cm), (sorted(want - set(cm)), sorted(set(cm) - want))
    for cell, r in cm.items():
        if r["kind"] == "mirror":
            assert ws[cell].value == f"=E{row_of(cell)}", cell


def test_perf_batch_header_rows(models, wbv):
    """第 4、5 列（世代、層級名稱）等於 dims.csv 標籤；第 6、7 列索引決定欄 → 座標。"""
    ws = wbv["Perf_Batch"]
    gens = models["perf_batch"].dim_keys["gen"]
    tiers_by_index = ["Luna", "Sol", "Astra", "Terra"]
    seen = set()
    for r in cellmap():
        if r["sheet"] != "Perf_Batch" or r["kind"] != "dim":
            continue
        m = models[r["module"]]
        c = full_coords(m, r["_coords"])
        row, v = row_of(r["cell"]), ws[r["cell"]].value
        if row == 4:
            assert v == m.dim_labels[("gen", c["gen"])], r["cell"]
        elif row == 5:
            assert v == m.dim_labels[("tier", c["tier"])], r["cell"]
        elif row == 6:
            assert gens[int(v) - 1] == c["gen"], r["cell"]
        elif row == 7:
            assert tiers_by_index[int(v) - 1] == c["tier"], r["cell"]
            seen.add((r["module"], tuple(sorted(r["_coords"].items()))))
    assert len(seen) == 22


def test_units_match_column_b(models, wbf):
    for sheet in ("Perf_Batch", "Inputs"):
        ws = wbf[sheet]
        for r in cellmap():
            if r["sheet"] != sheet or r["kind"] not in ("data", "mirror"):
                continue
            m = models[r["module"]]
            n = r["name"]
            got = (m.inputs[n]["unit"] if n in m.inputs else m.formulas[n]["unit"]) or ""
            want = ws[f"B{row_of(r['cell'])}"].value or ""
            assert got == want, (sheet, r["cell"], n, got, want)


# ---------------------------------------------------------------- 沿用算式
def test_reused_perf_rows_are_same_formula_in_workbook(models, wbf):
    """perf_batch 以 @perf.名稱 沿用的列：活頁簿 Perf 與 Perf_Batch 同列 C 欄的公式文字完全相同，
    且 perf 的算式說明寫的就是 Perf 同一列（逐格數值相同另由逐格比對證明）。
    另寫的列，必須正好是兩頁公式不同（或維度不同）的列。"""
    P, B = wbf["Perf"], wbf["Perf_Batch"]
    m = models["perf_batch"]
    by_row = {}
    for r in cellmap():
        if r["module"] == "perf_batch" and r["kind"] == "data":
            by_row.setdefault(row_of(r["cell"]), r["name"])
    perf = load("perf", REPO)
    reused, own = set(), set()
    for row, name in by_row.items():
        f = m.formulas.get(name)
        if f is None:
            continue
        if f["reused_from"]:
            assert f["reused_from"] == f"perf.{name}"
            assert f["expr"] == perf.formulas[name]["expr"]
            assert f"第 {row} 列" in perf.formulas[name]["note"], (row, name)
            assert P[f"C{row}"].value == B[f"C{row}"].value, (row, name)
            reused.add(row)
        elif not XLINK.match(f["expr"]):
            own.add(row)      # 不是單純連結上游模組的列（含讀 Train_In 抄本的第 41、43、44 列）
    assert own == PB_OWN, sorted(own ^ PB_OWN)
    for row in PB_OWN - {108}:
        assert P[f"C{row}"].value != B[f"C{row}"].value, row
    assert len(reused) >= 50


def test_fp8_module_structure(models):
    """perf_batch_fp8：只有第 14、53 列另寫、第 19、20 列為常數輸入；其餘列沿用 perf_batch 或讀其值。"""
    fp8, pb = models["perf_batch_fp8"], models["perf_batch"]
    by_row = {}
    for r in cellmap():
        if r["module"] == "perf_batch_fp8" and r["kind"] == "data":
            by_row.setdefault(row_of(r["cell"]), r["name"])
    for row, name in by_row.items():
        if row in FP8_INPUT_ROWS:
            assert name in fp8.inputs, row
            continue
        f = fp8.formulas[name]
        if row in FP8_OWN:
            assert not f["reused_from"] and not f["expr"].startswith("perf_batch."), row
        elif f["reused_from"]:
            assert f["reused_from"] == f"perf_batch.{name}" and f["expr"] == pb.formulas[name]["expr"], row
        else:
            assert f["expr"] == f"perf_batch.{name}", (row, f["expr"])
    for name, f in fp8.formulas.items():
        assert f["dims"] == ("pbx",), name


# ---------------------------------------------------------------- 輸入抄寫
INPUT_FILES = ["perf_batch.csv", "perf_batch_fp8.csv", "inputs_global.csv", "_bridge_Calib_perf_batch.csv"]


def test_inputs_equal_their_source_cells(wbv):
    n = 0
    for fn in INPUT_FILES:
        with open(os.path.join(REPO, "data", "inputs", fn), encoding="utf-8") as f:
            for row in csv.DictReader(f):
                m = SRC_ADDR.search(row["source"])
                assert m, f"{fn}：{row['name']} source 沒有活頁簿位址"
                assert same(float(row["value"]), float(wbv[m.group(1)][m.group(2)].value)), (fn, row["name"])
                n += 1
    assert n == 0 + 4 + 68 + 20  # 2026-12-15：perf_batch.csv 的三組 Train_In 抄本（12 列）全部刪除，改讀 rollout_ref.csv


def test_results_up_to_date(models):
    for m in MODS:
        header, rows = models[m].result_rows()
        with open(models[m].results_path(), encoding="utf-8") as f:
            cur = list(csv.reader(f))
        assert cur == [header] + [[str(x) for x in r] for r in rows], m


def test_names_resolve(models, wbf):
    """names 檔每列都接到存在的名稱與維度；活頁簿指向 Inputs 的具名範圍全部在對照表。"""
    for m in MODS:
        with open(os.path.join(REPO, "data", "names", f"{m}.csv"), encoding="utf-8") as f:
            for r in csv.DictReader(f):
                assert r["name"] in models[m].inputs or r["name"] in models[m].formulas, r
                for part in filter(None, r["select"].split(",")):
                    d, k = part.split("=")
                    assert d in models[m].dims_of(r["name"]), r
    with open(os.path.join(REPO, "data", "names", "inputs_global.csv"), encoding="utf-8") as f:
        have = {r["ext_name"] for r in csv.DictReader(f)}
    for n, d in wbf.defined_names.items():
        t = d.attr_text or ""
        if t.startswith("Inputs!") or t.startswith("Perf_Batch!"):
            assert n in have, n


# ---------------------------------------------------------------- 橋接一致性
def _consistency(models, files, sheet):
    cm = {r["cell"]: r for r in cellmap() if r["sheet"] == sheet and r["kind"] in ("data", "mirror")}
    bad, n = [], 0
    for path in files:
        with open(path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                m = SRC_ADDR.search(row["source"])
                if not m or m.group(1) != sheet:
                    continue
                hit = cm.get(m.group(2))
                assert hit, f"{os.path.basename(path)} {row['name']} 的來源 {sheet}!{m.group(2)} 不在對照表"
                got = value_at(models[hit["module"]], hit["name"], hit["_coords"])
                n += 1
                if not same(got, float(row["value"])):
                    bad.append(f"{os.path.basename(path)} {row['name']} = {row['value']}；"
                               f"{hit['module']}.{hit['name']}{hit['_coords']} = {got!r}")
    assert not bad, "\n".join(bad)
    return n


def test_training_bridge_consistency(bmodels):
    """training 的 _bridge_Perf_Batch.csv（80 格）每一格等於 perf_batch 的對應結果。"""
    n = _consistency(bmodels, [os.path.join(REPO, "data", "inputs", "_bridge_Perf_Batch.csv")], "Perf_Batch")
    assert n == 80


def test_dc_cost_bridge_consistency(models):
    """dc_cost 的 _bridge_Inputs.csv（15 格）每一格等於 inputs_global 的對應結果。"""
    n = _consistency(models, [os.path.join(REPO, "data", "inputs", "_bridge_Inputs.csv")], "Inputs")
    assert n == 15


def test_copied_inputs_consistency(models):
    """dc_cost.csv、perf.csv 中直接抄自 Inputs 的常數，也等於 inputs_global 的值（下一段可改成跨模組引用）。"""
    files = [os.path.join(REPO, "data", "inputs", f) for f in ("dc_cost.csv", "perf.csv")]
    n = _consistency(models, files, "Inputs")
    assert n == 57 + 2
