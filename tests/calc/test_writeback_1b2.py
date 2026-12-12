"""段 1B-2：perf 寫回值與擬合結果一致、計算器指定輸入資料夾。"""
import csv
import os
import shutil

from calc import load

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _fit():
    with open(os.path.join(REPO, "data", "results", "calib_fit.csv"), encoding="utf-8") as f:
        return {(r["bchip"], r["metric"]): float(r["value"]) for r in csv.DictReader(f) if r["section"] == "recommend"}


def test_perf_calibrated_inputs_equal_fit_results():
    """GB300、GB200、H100 的 base／low／high＝calib_fit.csv 的 recommend；VR200＝GB300 值、區間依 note 的算法放寬。"""
    R = _fit()
    m = load("perf", REPO)
    for name, key in (("calib_eta_d", "eta_d_fp8"), ("calib_layer_lat_us", "layer_lat_us_fp8")):
        cells = m.inputs[name]["cells"]
        assert m.inputs[name]["files"] == {"data/inputs/perf.csv"}
        for bc in ("H100", "GB200", "GB300"):
            row = cells[(bc,)]
            assert row["tag"] == "Derived（由 Interested-party 實測擬合）"
            for col, lab in (("_value", "base"), ("low", "low"), ("high", "high")):
                assert float(row[col]) == R[(bc, f"{key}_{lab}")], (name, bc, lab)
        vr, g3, g2 = cells[("VR200",)], cells[("GB300",)], cells[("GB200",)]
        gap = abs(g3["_value"] - g2["_value"])
        assert vr["tag"] == "Analogy（沿用 GB300）" and vr["_value"] == g3["_value"]
        assert abs(float(vr["low"]) - (float(g3["low"]) - gap)) <= 1e-12 * abs(gap)
        assert abs(float(vr["high"]) - (float(g3["high"]) + gap)) <= 1e-12 * abs(float(g3["high"]))


def test_bridge_calib_keeps_only_eta_p():
    with open(os.path.join(REPO, "data", "inputs", "_bridge_Calib.csv"), encoding="utf-8") as f:
        assert {r["name"] for r in csv.DictReader(f)} == {"calib_eta_p"}


def test_inputs_dir_option(tmp_path):
    """指定輸入資料夾：同一份輸入複製到別處，結果逐格相同；改一格只影響該資料夾的模型。"""
    d = tmp_path / "inp"
    shutil.copytree(os.path.join(REPO, "data", "inputs"), d)
    a = load("perf", REPO).compute()
    b = load("perf", REPO, inputs_dir=str(d)).compute()
    assert a == b
    p = d / "perf.csv"
    txt = p.read_text(encoding="utf-8").replace("draft_accept,,,0.7,", "draft_accept,,,0.6,")
    p.write_text(txt, encoding="utf-8")
    c = load("perf", REPO, inputs_dir=str(d)).compute()
    assert c["draft_accept"][()] == 0.6 and a["draft_accept"][()] == 0.7
