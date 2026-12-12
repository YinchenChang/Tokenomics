"""段 1B-2：perf_nonnv 模組、單位換算顯示列、沿用值與 perf 一致。"""
import ast
import csv
import os

import pytest

from calc import load

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
YEAR_S = 8760 * 3600


@pytest.fixture(scope="module")
def nx():
    m = load("perf_nonnv", REPO)
    m.compute()
    return m


def _close(a, b):
    return abs(a - b) <= 1e-12 * max(abs(a), abs(b))


@pytest.mark.parametrize("module,chipdim", [("perf", "chip"), ("perf_nonnv", "chip_x")])
def test_mw_and_kwh_consistent_with_tok_gw_year(module, chipdim):
    """每 MW 每秒 token × 1000 × 一年秒數 ÷ 1e6 ＝ 每 GW 每年 M token；每度電 token ＝ 每 MW 每秒 × 3600 ÷ 1000。三個情境都檢查。"""
    m = load(module, REPO)
    n = 0
    for case in m.CASES:
        v = m.compute(overrides=m.case_overrides(case)[0])
        for c, g in v["tok_gw_year"].items():
            mw, kwh = v["tok_per_mw_s"][c], v["tok_per_kwh"][c]
            if isinstance(g, str):
                assert mw == g and kwh == g
                continue
            assert _close(mw * 1000 * YEAR_S / 1e6, g), (module, case, c)
            assert _close(kwh, mw * 3600 / 1000), (module, case, c)
            n += 1
    assert n > 0


def test_trn3_method_b_units(nx):
    v = nx.values
    for t in nx.dim_keys["tier"]:
        for lh in ("lo", "hi"):
            g = v[f"trn3_b_tok_gw_year_{lh}"][(t,)]
            assert _close(v[f"trn3_b_tok_per_mw_s_{lh}"][(t,)] * 1000 * YEAR_S / 1e6, g)
            assert _close(v[f"trn3_b_tok_per_kwh_{lh}"][(t,)], v[f"trn3_b_tok_per_mw_s_{lh}"][(t,)] * 3600 / 1000)


def test_borrowed_values_equal_perf(nx):
    """借用的校準值（含區間）與 perf 逐字相同；GB300 參考列重算結果與 perf 的 GB300 相同。"""
    perf = nx.ext["perf"]
    src = {"Trn3": "GB300", "Trn2g": "GB300", "Trn2h": "H100", "GB300ref": "GB300"}
    for name in ("calib_eta_d", "calib_layer_lat_us"):
        for k, c in src.items():
            a, b = nx.inputs[name]["cells"][(k,)], perf.inputs[name]["cells"][(c,)]
            assert (a["_value"], float(a["low"]), float(a["high"])) == (b["_value"], float(b["low"]), float(b["high"])), (name, k)
    for n in ("tok_per_chip_s", "tok_gw_year", "batch", "binding"):
        for t in nx.dim_keys["tier"]:
            assert nx.values[n][(t, "GB300ref")] == perf.values[n][("GB300", t)], (n, t)


def test_trn2_uses_fp8(nx):
    v = nx.values
    for k in ("Trn2g", "Trn2h"):
        assert v["spec_expert_bpp"][(k,)] == nx.ext["perf"].values["spec_expert_bpp"][("H100",)]
        assert v["peak_pf"][(k,)] == nx.inputs["trn2_peak_fp8_pf"]["cells"][()]["_value"]
        rk = nx.inputs["trn2_rack_kw"]["cells"][()]["_value"]
        cr = nx.inputs["trn2_chips_per_rack"]["cells"][()]["_value"]
        assert _close(v["power_kw_per_chip"][(k,)], rk / cr)
    assert _close(v["chips_per_gw"][("Trn2g",)] * v["power_kw_per_chip"][("Trn2g",)], v["ctl_gw"][()] * 1e6)


def test_reused_formulas_identical_and_strict(nx):
    perf = nx.ext["perf"]
    reused = [n for n, f in nx.formulas.items() if f["reused_from"]]
    assert len(reused) >= 45
    for n in reused:
        assert nx.formulas[n]["expr"] == perf.formulas[n]["expr"]
    assert nx.warnings == []


def test_results_up_to_date(nx):
    header, rows = nx.result_rows()
    with open(nx.results_path(), encoding="utf-8") as f:
        assert list(csv.reader(f)) == [header] + [[str(x) for x in r] for r in rows], "請跑 python -m calc build perf_nonnv"


@pytest.mark.parametrize("fname,allowed", [
    ("tools/stage1_html.py", {0, 1, 2, 10, 100}),  # 10：10^10（百萬 token → 萬兆 token）；100：百分比與顯示位數
])
def test_no_numeric_parameters_in_new_tools(fname, allowed):
    tree = ast.parse(open(os.path.join(REPO, fname), encoding="utf-8").read())
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            assert node.value in allowed, f"{fname} 第 {node.lineno} 行有數字 {node.value}"
