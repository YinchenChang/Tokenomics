"""搬家驗收（段 2D-1）：perf 模組的 Rubin Ultra 欄 vs v22.6 活頁簿 Perf!S:V（LibreOffice 重算後存檔的值）。

perf 的世代維度 chip 只有 4 鍵；Rubin Ultra 以「同名加 _ru」的名稱表示（少一個 chip 維度），
由 tools/textdb_extract_perf_ru.py 從既有算式機械改寫而來。這裡檢查：
1. Perf 第 10–120 列每個資料列 × S:V 四欄逐格相同（數值相對誤差 ≤ 1e-9、文字逐字相同），用凍結的 v22.6 基線輸入；
2. 每一條 _ru 算式等於「既有算式的機械改寫」（之後有人改 perf 的算式而沒重跑工具，這裡會失敗）；
3. 每個帶 chip 維度的名稱都有 _ru 對應，沒有多的。
既有 4 個世代不受影響由 test_perf_migration.py（1,568 格）照舊保護。
"""
import csv
import os
import sys

import openpyxl
import pytest

from calc import load

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "tools"))
from textdb_extract_perf_ru import MARK, GEN_INDEX, rewrite, ru_name  # noqa: E402

WB = os.path.join(REPO, "model", "20261212_Tokenomics_v22.6.xlsx")
BASELINE = os.path.join(REPO, "tests", "calc", "baseline_v22_6")
RTOL = 1e-9
TIER = {"Luna": 1, "Sol": 2, "Astra": 3, "Terra": 4}
FIRST_COL = 3 + 4 * (GEN_INDEX - 1)   # S


@pytest.fixture(scope="module")
def wb():
    if not os.path.exists(WB):
        pytest.skip("找不到 v22.6 活頁簿")
    return openpyxl.load_workbook(WB, data_only=True)


@pytest.fixture(scope="module")
def model():
    m = load("perf", REPO, inputs_dir=BASELINE)
    m.compute()
    return m


def rowmap():
    with open(os.path.join(REPO, "tests", "calc", "perf_rowmap.csv"), encoding="utf-8") as f:
        return [(int(r["perf_row"]), r["name"]) for r in csv.DictReader(f)]


def formula_rows():
    with open(os.path.join(REPO, "data", "formulas", "perf.csv"), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def chip_names(m):
    return {n for n in list(m.inputs) + list(m.formulas) if "chip" in m.dims_of(n)}


def same(a, b):
    if isinstance(b, str) or isinstance(a, str):
        return a == b
    if b == 0:
        return abs(a) <= 1e-300
    return abs(a - b) / abs(b) <= RTOL


def test_columns_are_rubin_ultra(wb):
    ws = wb["Perf"]
    for tier, ti in TIER.items():
        c = FIRST_COL + ti - 1
        assert ws.cell(6, c).value == GEN_INDEX and ws.cell(7, c).value == ti
        assert str(ws.cell(4, c).value).startswith("Rubin Ultra") and ws.cell(5, c).value.startswith(tier)


def test_all_rubin_ultra_cells_match(wb, model):
    ws = wb["Perf"]
    chips = chip_names(model)
    bad, n = [], 0
    for r, name in rowmap():
        nm = ru_name(name) if name in chips else name
        for tier, ti in TIER.items():
            want = ws.cell(r, FIRST_COL + ti - 1).value
            if isinstance(want, int) and not isinstance(want, bool):
                want = float(want)
            dims = model.dims_of(nm)
            assert set(dims) <= {"tier"}, (nm, dims)
            got = model.values[nm][tuple(tier for _ in dims)]
            n += 1
            if not same(got, want):
                bad.append(f"Perf 第 {r} 列 {nm}[{tier}]：新 {got!r} vs 活頁簿 {want!r}")
    assert n == 98 * 4
    assert not bad, "\n".join(bad[:20]) + f"\n共 {len(bad)} 格不一致"


def test_ru_formulas_are_mechanical_rewrites(model):
    rows = formula_rows()
    base = {r["name"]: r for r in rows if MARK not in r["note_zh"]}
    ru = {r["name"]: r for r in rows if MARK in r["note_zh"]}
    chips = {n for n in chip_names(model) if not n.endswith("_ru") or n in base}
    assert not any("chip" in model.dims_of(n) for n in ru), "_ru 名稱不應帶 chip 維度"
    want = {ru_name(n) for n in chips}
    assert set(ru) == want, f"缺 {sorted(want - set(ru))}；多 {sorted(set(ru) - want)}"
    for n in chips:
        if n in base:   # 算式：機械改寫；輸入：跨模組引用到 Rubin Ultra 那一欄
            assert ru[ru_name(n)]["expr"] == rewrite(base[n]["expr"], chips), n
            assert ru[ru_name(n)]["unit"] == base[n]["unit"], n
        else:
            assert "gen=RubinUltra" in ru[ru_name(n)]["expr"] and "." in ru[ru_name(n)]["expr"], n
        assert ru[ru_name(n)]["dims"] == ",".join(d for d in model.dims_of(n) if d != "chip"), n


def test_rewrite_rules():
    chips = {"a", "b"}
    assert rewrite('where(chip == "H100", a, x) + b[tier=Luna] / b[chip=VR200] + min(a, c)', chips) == \
        'where("RubinUltra" == "H100", a_ru, x) + b_ru[tier=Luna] / b[chip=VR200] + min(a_ru, c)'
    assert rewrite('concat("a", a)', chips) == 'concat("a", a_ru)'
