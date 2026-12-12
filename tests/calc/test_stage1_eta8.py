"""借用效率基準的反向對照（2026-12-12 改值後：「若仍按 4 位元峰值比例借用」）：結果檔是最新的；「現行」欄與 perf_nonnv 情境結果逐格相同；倍數由算式表的成分算出。"""
import csv
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO)

from tools import stage1_eta8  # noqa: E402


def _rows(p):
    with open(p, encoding="utf-8") as f:
        return list(csv.reader(f))


def test_eta8_results_up_to_date(tmp_path):
    out = stage1_eta8.build(str(tmp_path / "eta8.csv"))
    assert _rows(out) == _rows(stage1_eta8.OUT), "請跑 python3 tools/stage1_eta8.py"


def test_eta8_current_equals_cases():
    cases = {}
    with open(os.path.join(REPO, "data", "results", "perf_nonnv_cases.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            cases[(r["case"], r["name"], r["chip_x"] or r["nx_chip"], r["tier"])] = r["value"]
    n = 0
    with open(stage1_eta8.OUT, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if not r["case"]:
                continue
            n += 1
            v = cases[(r["case"], r["name"], r["key"], r["tier"])]
            if v[0].isdigit():
                assert abs(float(v) / float(r["value_current"]) - 1) < 1e-12
            else:
                assert v == r["value_current"]
    assert n > 0


def test_eta8_factor_from_components_and_applied():
    """倍數＝峰值比 ÷ 吞吐比；只有 eta8_apply＝1 的列乘倍數；eta_d＝calib_eta_d × 基準換算 × perf 的同一組倍數。"""
    from calc import load
    nx = load("perf_nonnv", REPO)
    v = nx.compute()
    perf, cb = nx.ext["perf"].values, nx.ext["calib_bench"].values
    assert v["eta8_peak_ratio"][()] == perf["peak_pf"][("GB300",)] / cb["b_peak_fp8_pf"][("GB300",)]
    assert v["eta8_factor"][()] == v["eta8_peak_ratio"][()] / (v["eta8_tps_fp4"][()] / v["eta8_tps_fp8"][()])
    lo, hi = sorted((cb["meas_tps"][("r1fp8_GB300_071",)], cb["meas_tps"][("r1fp8_GB300_094",)]))
    assert lo < v["eta8_tps_fp8"][()] < hi
    for (k,), row in nx.inputs["eta8_apply"]["cells"].items():
        x = v["eta_basis_x"][(k,)]
        assert x == (v["eta8_factor"][()] if row["_value"] == 1 else 1), k
        assert v["eta_d"][(k,)] == nx.inputs["calib_eta_d"]["cells"][(k,)]["_value"] * x * v["h_etad"][()] * v["prod_derate"][()]
    on = {k for (k,), row in nx.inputs["eta8_apply"]["cells"].items() if row["_value"] == 1}
    assert on == {"Trn3", "Trn2g"}
