"""搬家驗收：文字資料庫 Perf 模組 vs v22.6 活頁簿（LibreOffice 重算後存檔的值）。

段 1B-2 起 perf 改值（calib_eta_d、calib_layer_lat_us 改由實測擬合），現行輸入不再等於活頁簿。
本檔改為「以凍結的 v22.6 輸入（tests/calc/baseline_v22_6/）＋現行算式表重算，仍逐格等於活頁簿」：
任何人改動 perf 的算式，這裡都還有逐格保護。現行結果表是否最新，另以現行輸入檢查。

比對 Perf 第 10–120 列中所有資料列（對照表 tests/calc/perf_rowmap.csv），
四晶片 × 四層級 16 欄逐格比對；數值相對誤差 ≤ 1e-9，文字逐字相同。
"""
import ast
import csv
import glob
import os
import re

import openpyxl
import pytest

from calc import load
from calc.model import fmt_value

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WB = os.path.join(REPO, "model", "20261212_Tokenomics_v22.6.xlsx")
BASELINE = os.path.join(REPO, "tests", "calc", "baseline_v22_6")
RTOL = 1e-9
# 鍵 → v22.6 Perf 的世代索引（第 6 列）與層級索引（第 7 列）
GEN = {"H100": 1, "GB200": 2, "GB300": 3, "VR200": 4}
TIER = {"Luna": 1, "Sol": 2, "Astra": 3, "Terra": 4}


@pytest.fixture(scope="module")
def wb():
    if not os.path.exists(WB):
        pytest.skip("找不到 v22.6 活頁簿")
    return openpyxl.load_workbook(WB, data_only=True)


@pytest.fixture(scope="module")
def model():
    """凍結的 v22.6 輸入＋現行算式表。"""
    m = load("perf", REPO, inputs_dir=BASELINE)
    m.compute()
    return m


@pytest.fixture(scope="module")
def live():
    """現行輸入（data/inputs）＋現行算式表。"""
    m = load("perf", REPO)
    m.compute()
    return m


def rowmap():
    with open(os.path.join(REPO, "tests", "calc", "perf_rowmap.csv"), encoding="utf-8") as f:
        return [(int(r["perf_row"]), r["name"]) for r in csv.DictReader(f)]


def col_of(chip, tier):
    return 3 + 4 * (GEN[chip] - 1) + (TIER[tier] - 1)


def same(a, b):
    if isinstance(b, str) or isinstance(a, str):
        return a == b
    if b == 0:
        return abs(a) <= 1e-300
    return abs(a - b) / abs(b) <= RTOL


def value_at(m, name, chip, tier):
    dims = m.dims_of(name)
    c = {"chip": chip, "tier": tier}
    return m.values[name][tuple(c[d] for d in dims)]


def test_column_headers_match_dims(wb):
    ws = wb["Perf"]
    for chip in GEN:
        for tier in TIER:
            c = col_of(chip, tier)
            assert ws.cell(6, c).value == GEN[chip]
            assert ws.cell(7, c).value == TIER[tier]
            assert ws.cell(5, c).value.startswith(tier)


def test_rowmap_covers_every_data_row(wb):
    ws = wb["Perf"]
    mapped = {r for r, _ in rowmap()}
    for r in range(10, 121):
        has_value = any(ws.cell(r, c).value is not None for c in range(3, 19))
        assert (r in mapped) == has_value, f"Perf 第 {r} 列：對照表與活頁簿不一致"


def test_all_cells_match(wb, model):
    ws = wb["Perf"]
    bad, n = [], 0
    for r, name in rowmap():
        for chip in GEN:
            for tier in TIER:
                want = ws.cell(r, col_of(chip, tier)).value
                if isinstance(want, int) and not isinstance(want, bool):
                    want = float(want)
                got = value_at(model, name, chip, tier)
                n += 1
                if not same(got, want):
                    bad.append(f"Perf 第 {r} 列 {name}[{chip},{tier}]：新 {got!r} vs 活頁簿 {want!r}")
    assert n == 98 * 16
    assert not bad, "\n".join(bad[:20]) + f"\n共 {len(bad)} 格不一致"


@pytest.mark.parametrize("row,name", [
    (95, "rack_tps"), (75, "prefill_tps_gpu"), (88, "decode_tps_gpu"),
    (98, "tok_gw_year"), (87, "batch"), (84, "seq_bind"), (90, "binding")])
def test_key_outputs(wb, model, row, name):
    """工作單點名的關鍵輸出（每架、每顆、每 GW、批次、綁定項）另列一次，失敗時一眼可見。"""
    ws = wb["Perf"]
    for chip in GEN:
        for tier in TIER:
            want = ws.cell(row, col_of(chip, tier)).value
            assert same(value_at(model, name, chip, tier), want), (name, chip, tier)


def test_units_match_perf_column_b(wb, model):
    ws = wb["Perf"]
    for r, name in rowmap():
        want = ws.cell(r, 2).value or ""
        got = (model.inputs[name]["unit"] if name in model.inputs else model.formulas[name]["unit"]) or ""
        assert got == want, f"Perf 第 {r} 列 {name}：單位 {got!r} vs {want!r}"


def _input_files():
    return [os.path.join(BASELINE, "perf.csv")] + sorted(
        glob.glob(os.path.join(BASELINE, "_bridge_*.csv")))


def test_inputs_equal_their_source_cells(wb):
    """每個輸入列的值，等於 source 所寫活頁簿位址的值（防抄錯）。"""
    pat = re.compile(r"v22\.6 活頁簿 ([A-Za-z_0-9]+)!([A-Z]+[0-9]+)")
    n = 0
    for path in _input_files():
        with open(path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                m = pat.search(row["source"])
                assert m, f"{path}：{row['name']} source 沒有活頁簿位址"
                want = wb[m.group(1)][m.group(2)].value
                assert same(float(row["value"]), float(want)), (row["name"], m.groups())
                n += 1
    assert n > 0


def test_results_file_up_to_date(live):
    header, rows = live.result_rows()
    with open(live.results_path(), encoding="utf-8") as f:
        on_disk = list(csv.reader(f))
    assert on_disk[0] == header
    assert on_disk[1:] == [[str(x) for x in r] for r in rows], "data/results/perf.csv 未更新：請跑 python -m calc build perf"


def test_no_numeric_parameters_in_calc_code():
    """calc/ 內的數字常數只允許下列用途，參數一律在 CSV：
    0、1、2（索引、結束碼、走訪狀態）、3（where 參數數目；錯誤訊息最多列 3 格）、
    40（警告訊息截斷字數）、1e16（算式轉文字時整數顯示上限）。"""
    allowed = {0, 1, 2, 3, 40, 1e16}
    for path in glob.glob(os.path.join(REPO, "calc", "*.py")):
        tree = ast.parse(open(path, encoding="utf-8").read())
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) \
                    and not isinstance(node.value, bool):
                assert node.value in allowed, f"{os.path.basename(path)} 第 {node.lineno} 行有數字 {node.value}"


def test_fmt_roundtrip():
    assert float(fmt_value(0.1 + 0.2)) == 0.1 + 0.2


def test_baseline_differs_only_in_calibrated_inputs(model, live):
    """現行輸入與凍結基線的差別（值、low、high、tag），只能出現在段 1B-2 寫回的兩個名稱（其他輸入一格不差）。"""
    diff = set()
    for name, ent in model.inputs.items():
        assert name in live.inputs, name
        for c, row in ent["cells"].items():
            new = live.inputs[name]["cells"][c]
            if any(new.get(k) != row.get(k) for k in ("_value", "low", "high", "tag")):
                diff.add(name)
    # perf 登記讀全部橋接檔：其他模組新增的橋接檔（段 1C、1D）會讓現行多出名稱，但不得來自 perf.csv 或基線已有的檔
    base_files = {os.path.basename(f) for f in _input_files()}
    for name in set(live.inputs) - set(model.inputs):
        assert not {os.path.basename(f) for f in live.inputs[name]["files"]} & base_files, name
    assert diff == {"calib_eta_d", "calib_layer_lat_us"}


def test_names_map_resolves(model):
    """data/names/perf.csv 的每個下游名稱都指向存在的 name，選取的維度與鍵有效。"""
    with open(os.path.join(REPO, "data", "names", "perf.csv"), encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert rows
    for r in rows:
        assert r["name"] in model.formulas or r["name"] in model.inputs, r
        for part in filter(None, r["select"].split(",")):
            d, k = part.split("=")
            assert d in model.dims_of(r["name"]) and k in model.dim_keys[d], r
