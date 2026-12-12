"""校準台（calib_bench）的檢查：結果表最新、沿用的算式與 perf 同文、規格嚴格檢查、新工具沒有寫死參數。"""
import ast
import csv
import os

import pytest

from calc import load
from calc.model import fmt_value

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture(scope="module")
def cb():
    m = load("calib_bench", REPO)
    m.compute()
    return m


def test_results_file_up_to_date(cb):
    header, rows = cb.result_rows()
    with open(cb.results_path(), encoding="utf-8") as f:
        on_disk = list(csv.reader(f))
    assert on_disk[0] == header
    assert on_disk[1:] == [[str(x) for x in r] for r in rows], "請跑 python -m calc build calib_bench"


def test_strict_no_warnings(cb):
    assert cb.warnings == []


def test_reused_formulas_identical_to_perf(cb):
    perf = cb.ext["perf"]
    reused = [n for n, f in cb.formulas.items() if f["reused_from"]]
    assert len(reused) >= 30
    for n in reused:
        mod, _, src = cb.formulas[n]["reused_from"].partition(".")
        assert mod == "perf" and src == n
        assert cb.formulas[n]["expr"] == perf.formulas[src]["expr"]


def test_every_model_point_has_evidence(cb):
    for p in cb.dim_keys["pt"]:
        mp = cb.dim_map[("pt", p)]
        assert mp["ixpt"] == p and mp["bchip"] in cb.dim_keys["bchip"] and mp["bset"] in cb.dim_keys["bset"]
        assert cb.values["meas_tps"][(p,)] > 0 and cb.values["slo_tps"][(p,)] > 0


def test_evidence_tags_and_sources():
    with open(os.path.join(REPO, "data", "inputs", "evidence_inferencex.csv"), encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) > 100
    for r in rows:
        assert "SemiAnalysis" in r["tag"] and r["source"]
        if r["ixpt"].startswith("q35fix"):
            assert "測試夾具，非發布值" in r["note_zh"]
        if r["ixpt"].startswith("agx"):
            assert "含快取命中" in r["note_zh"] and "不校準 8K/1K" in r["note_zh"]


def test_perf_results_unchanged_by_this_module():
    """perf 的結果表必須仍等於 perf 自己重算的結果（本段不得改 perf 任何數值）。"""
    m = load("perf", REPO)
    m.compute()
    header, rows = m.result_rows()
    with open(m.results_path(), encoding="utf-8") as f:
        assert list(csv.reader(f))[1:] == [[str(x) for x in r] for r in rows]


@pytest.mark.parametrize("fname,allowed", [
    # 0、1、2：索引與迴圈；100：百分比顯示
    ("tools/calib_fit.py", {0, 1, 2}),
    ("tools/calib_html.py", {0, 1, 2, 100}),
])
def test_no_numeric_parameters_in_new_tools(fname, allowed):
    tree = ast.parse(open(os.path.join(REPO, fname), encoding="utf-8").read())
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            assert node.value in allowed, f"{fname} 第 {node.lineno} 行有數字 {node.value}"


def test_fit_file_exists_and_tpu_exact_solve():
    with open(os.path.join(REPO, "data", "results", "calib_fit.csv"), encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    r = [x for x in rows if x["section"] == "fit_tpu" and x["group"] == "T-A＋T-B（擬合內）" and x["metric"] == "max_abs_log_resid"]
    assert r and float(r[0]["value"]) < float(fmt_value(1e-6))
