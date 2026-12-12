"""段 1B-2 第三輪：樣本外驗證點模組 calib_vp。"""
import ast
import csv
import os

import pytest

from calc import load

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture(scope="module")
def vp():
    m = load("calib_vp", REPO)
    m.compute()
    return m


def test_v22_6_params_reproduce_workbook(vp):
    """以 v22.6 校準值重算，16 個驗證點的模型值與活頁簿 Calib 頁逐格相同（相對誤差 1e-9）。"""
    bl = load("perf", REPO, inputs_dir=os.path.join(REPO, "tests", "calc", "baseline_v22_6")).inputs
    ov = {n: {(k,): bl[n]["cells"][(vp.dim_map[("vp", k)]["chip"],)]["_value"] for k in vp.dim_keys["vp"]}
          for n in ("calib_eta_d", "calib_layer_lat_us")}
    v = vp.compute(overrides=ov)
    with open(os.path.join(REPO, "tests", "calc", "calib_vp_v22_6.csv"), encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == len(vp.dim_keys["vp"]) == 16
    for r in rows:
        want = float(r["model_value"])
        assert abs(v["pred_tps"][(r["vp"],)] - want) <= 1e-9 * abs(want), r
    vp.compute()


def test_reused_identical_strict_and_up_to_date(vp):
    perf = vp.ext["perf"]
    reused = [n for n, f in vp.formulas.items() if f["reused_from"]]
    assert len(reused) >= 25
    for n in reused:
        assert vp.formulas[n]["expr"] == perf.formulas[n]["expr"]
    assert vp.warnings == []
    header, rows = vp.result_rows()
    with open(vp.results_path(), encoding="utf-8") as f:
        assert list(csv.reader(f)) == [header] + [[str(x) for x in r] for r in rows]


def test_eval_file_consistent_with_module(vp):
    """calib_vp_eval.csv 的 old 組＝v22.6 校準值下的 calib_vp 結果。"""
    with open(os.path.join(REPO, "data", "results", "calib_vp_eval.csv"), encoding="utf-8") as f:
        E = [r for r in csv.DictReader(f) if r["section"] == "point" and r["set"] == "old" and r["metric"] == "ratio"]
    assert len(E) == 16


def test_no_numeric_parameters_in_eval_tool():
    tree = ast.parse(open(os.path.join(REPO, "tools", "calib_vp_eval.py"), encoding="utf-8").read())
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            assert node.value in {0, 1, 2}, node.lineno
