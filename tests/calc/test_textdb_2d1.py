"""搬家驗收（段 2D-1）：Unit_Cost 頁 → 模組 unit_cost，vs v22.6 活頁簿（LibreOffice 重算後存檔的值）；
另檢查 Cap_In 因 LN／EXP 凍結的格已解凍、Price_Frontier 的範圍彙總已改成 min_over。

對照表 tests/calc/textdb_2d1_cellmap.csv（由 tools/textdb_extract_2d1.py 產生）：Unit_Cost 每一格 → name、維度鍵、狀態
（ok＝由模組算出；label＝表頭：世代名稱、成本情境名稱、世代索引，對應 dims.csv）。本頁沒有凍結格。
unit_cost 讀 perf；perf 的輸入日後可能改值，所以比對時 perf 一律用凍結的 v22.6 基線輸入（tests/calc/baseline_v22_6/）。
覆蓋檢查獨立於抽取工具：每一個數值常數格與每一個公式格都必須在對照表。
"""
import csv
import os

import openpyxl
import pytest

from calc import load

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WB = os.path.join(REPO, "model", "20261212_Tokenomics_v22.6.xlsx")
BASELINE = os.path.join(REPO, "tests", "calc", "baseline_v22_6")
CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_2d1_cellmap.csv")
CELLMAP_2C = os.path.join(REPO, "tests", "calc", "textdb_2c_cellmap.csv")
RTOL = 1e-9
MOD, SHEET = "unit_cost", "Unit_Cost"


@pytest.fixture(scope="module")
def wb():
    if not os.path.exists(WB):
        pytest.skip("找不到 v22.6 活頁簿")
    return openpyxl.load_workbook(WB, data_only=True)


@pytest.fixture(scope="module")
def wbf():
    if not os.path.exists(WB):
        pytest.skip("找不到 v22.6 活頁簿")
    return openpyxl.load_workbook(WB)


@pytest.fixture(scope="module")
def live():
    m = load(MOD, REPO)
    m.compute()
    return m


@pytest.fixture(scope="module")
def model():
    """現行算式表；perf 換成凍結的 v22.6 基線輸入。"""
    m = load(MOD, REPO)
    assert "perf" in m.ext
    m.ext["perf"] = load("perf", REPO, inputs_dir=BASELINE)
    m.compute()
    return m


def _rows(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def cellmap():
    rows = _rows(CELLMAP)
    for r in rows:
        r["_coords"] = dict(p.split("=") for p in r["coords"].split(";")) if r["coords"] else {}
    return rows


def same(a, b):
    if isinstance(b, str) or isinstance(a, str):
        return a == b
    if b == 0:
        return abs(a) <= 1e-300
    return abs(a - b) / abs(b) <= RTOL


def value_at(m, name, coords):
    return m.values[name][tuple(coords[d] for d in m.dims_of(name))]


def _want(wb, cell):
    v = wb[SHEET][cell].value
    return float(v) if isinstance(v, int) and not isinstance(v, bool) else v


def test_cellmap_covers_every_number_and_formula(wbf):
    rows = cellmap()
    mapped = {r["cell"] for r in rows}
    assert len(mapped) == len(rows), "對照表同一格出現兩次"
    miss = [c.coordinate for row in wbf[SHEET].iter_rows() for c in row
            if ((isinstance(c.value, (int, float)) and not isinstance(c.value, bool))
                or (isinstance(c.value, str) and c.value.startswith("="))) and c.coordinate not in mapped]
    assert not miss, f"{SHEET} 有數值或公式、但對照表沒有的格：{miss}"
    assert not [a for a in mapped if wbf[SHEET][a].value is None]


def test_all_cells_match(wb, model):
    bad, n = [], 0
    for r in cellmap():
        if r["status"] != "ok":
            continue
        want, got = _want(wb, r["cell"]), value_at(model, r["name"], r["_coords"])
        n += 1
        if not same(got, want):
            bad.append(f"{SHEET}!{r['cell']} {r['name']}{r['_coords']}：新 {got!r} vs 活頁簿 {want!r}")
    assert n == 43 * 15          # 3 列共用＋4 層級 × 10 列，各 15 欄
    assert not bad, "\n".join(bad[:30]) + f"\n共 {len(bad)} 格不一致（比對 {n} 格）"


def test_live_inputs_also_match_today(wb, live):
    """現行 perf 輸入的中心值目前仍等於 v22.6，所以現行結果表也逐格相同；日後 perf 改值時，這一項要改成只比基線。"""
    bad = [r["cell"] for r in cellmap() if r["status"] == "ok"
           and not same(value_at(live, r["name"], r["_coords"]), _want(wb, r["cell"]))]
    assert not bad, f"現行輸入的結果與 v22.6 不同（perf 若已改值屬預期，請改本測試）：{bad[:20]}"


def test_header_cells_match_dims(wb):
    with open(os.path.join(REPO, "data", "dims.csv"), encoding="utf-8") as f:
        dims = {(r["dim"], r["key"]): r for r in csv.DictReader(f)}
    n = 0
    for r in cellmap():
        if r["status"] != "label":
            continue
        _, d, k = r["note_zh"].split(":")
        v = wb[SHEET][r["cell"]].value
        if isinstance(v, str):
            assert v == dims[(d, k)]["label_zh"], r["cell"]
        else:
            assert v == int(dims[(d, k)]["order"]), r["cell"]      # 第 6 列世代索引＝維度次序
        n += 1
    assert n == 45


def test_no_inputs_no_bridge(live):
    assert not live.inputs, "unit_cost 不應有輸入（整頁都是公式）"
    assert not os.path.exists(os.path.join(REPO, "data", "inputs", f"{MOD}_bridge.csv"))
    reg = [r for r in _rows(os.path.join(REPO, "data", "modules.csv")) if r["module"] == MOD]
    assert len(reg) == 1 and reg[0]["bridges"] == "" and reg[0]["inputs"] == ""


def test_results_file_up_to_date(live):
    header, rows = live.result_rows()
    with open(live.results_path(), encoding="utf-8") as f:
        on_disk = list(csv.reader(f))
    assert on_disk[0] == header and on_disk[1:] == [[str(x) for x in r] for r in rows]


def test_names_map_resolves(live):
    rows = _rows(os.path.join(REPO, "data", "names", f"{MOD}.csv"))
    assert rows
    for r in rows:
        assert r["name"] in live.formulas, r
        for part in filter(None, r["select"].split(",")):
            d, k = part.split("=")
            assert d in live.dims_of(r["name"]) and k in live.dim_keys[d], r


def test_names_are_descriptive(live):
    import re
    assert not [n for n in live.formulas if re.search(r"_r\d+", n)], "名稱不得以列號命名（規格 7.3）"


# ---------------------------------------------------------------- Cap_In 解凍、範圍彙總
def test_cap_in_no_cell_frozen_only_for_ln_exp(wbf):
    """Cap_In 公式含 LN／EXP 的格：要嘛已是算式（ok），要嘛另有凍結原因（讀 Alloc 或讀其他凍結格）。"""
    rows = [r for r in _rows(CELLMAP_2C) if r["module"] == "cap_in"]
    ws = wbf["Cap_In"]
    has = [r for r in rows if isinstance(ws[r["cell"]].value, str) and ("LN(" in ws[r["cell"]].value or "EXP(" in ws[r["cell"]].value)]
    assert len(has) == 34
    ok = [r for r in has if r["status"] == "ok"]
    rest = [r for r in has if r["status"] != "ok"]
    assert len(ok) == 23 and len(rest) == 11
    for r in rest:
        if r["status"] == "moved":      # 段 A：只等 Price_Frontier 的格已改由 cap_in_px 算出
            assert "cap_in_px." in r["note_zh"] or "cap_in_b." in r["note_zh"], r      # 段 B：讀 Alloc 的格改由 cap_in_b 算出
            continue
        assert r["status"] == "bridge" and "計算器" not in r["note_zh"], r
        assert "Alloc" in r["note_zh"] or "讀到凍結格" in r["note_zh"], r
    assert not [r for r in rows if "計算器沒有對應的函式 LN" in r["note_zh"] or "函式 EXP" in r["note_zh"]]


def test_cap_in_bridge_has_no_unfrozen_rows():
    frozen = {r["cell"] for r in _rows(CELLMAP_2C) if r["module"] == "cap_in" and r["status"] == "bridge"}
    import re
    cells = {re.search(r"Cap_In!([A-Z]+\d+)", r["source"]).group(1)
             for r in _rows(os.path.join(REPO, "data", "inputs", "cap_in_bridge.csv"))}
    assert cells == frozen and len(frozen) == 0        # 段 2D-1 時 254；段 A 把 43 格搬到 cap_in_px；段 B 把 183 格搬到 cap_in_b；段 F2 把最後 28 格搬到 cap_in_b


def test_range_functions_use_over():
    pf = {r["name"]: r["expr"] for r in _rows(os.path.join(REPO, "data", "formulas", "price_frontier.csv"))}
    assert pf["pf_front_mix"] == "where(min_over(pf_ok, mkt) >= 1000000000, pf_oai_mix, min_over(pf_ok, mkt))"
    assert "min_over(pf_cn_ok, mkt)" in pf["pf_cn_min_mix"]
    assert "sum_over(" in pf["pf_cn_count"]
    ci = " ".join(r["expr"] for r in _rows(os.path.join(REPO, "data", "formulas", "cap_in.csv")))
    assert "ln(" in ci and "exp(" in ci
