"""段 1B-2（第三輪）：perf 寫回值與擬合／樣本外驗證結果一致、計算器指定輸入資料夾。"""
import csv
import os
import shutil

from calc import load

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.path.join(REPO, "tests", "calc", "baseline_v22_6")


def _fit(section):
    with open(os.path.join(REPO, "data", "results", "calib_fit.csv"), encoding="utf-8") as f:
        return {(r["bchip"], r["metric"]): float(r["value"]) for r in csv.DictReader(f) if r["section"] == section and r["pt"] == ""}


def _eval():
    with open(os.path.join(REPO, "data", "results", "calib_vp_eval.csv"), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _cells(name):
    return load("perf", REPO).inputs[name]["cells"]


def _base(name, chip):
    return load("perf", REPO, inputs_dir=BASE).inputs[name]["cells"][(chip,)]["_value"]


def test_stop_rule_decides_gb300_gb200():
    """停損判定寫在 calib_vp_eval.csv；判定不寫回的晶片，中心值＝v22.6，low＝中心值那一組，high＝4 位元擬合 high 那一組。"""
    E = _eval()
    R4 = _fit("recommend")
    for bc in ("GB300", "GB200"):
        wb = [float(r["value"]) for r in E if r["section"] == "stop_rule" and r["chip"] == bc and r["metric"] == "write_back"][0]
        e, la = _cells("calib_eta_d")[(bc,)], _cells("calib_layer_lat_us")[(bc,)]
        assert m_files_ok()
        if wb == 0:
            assert e["_value"] == _base("calib_eta_d", bc) and la["_value"] == _base("calib_layer_lat_us", bc)
            assert float(e["low"]) == e["_value"] and float(la["low"]) == la["_value"]
            assert float(e["high"]) == R4[(bc, "eta_d_high")] and float(la["high"]) == R4[(bc, "layer_lat_us_highpair")]
        else:
            assert e["_value"] == R4[(bc, "eta_d_base")]


def m_files_ok():
    return load("perf", REPO).inputs["calib_eta_d"]["files"] == {"data/inputs/perf.csv"}


def test_h100_center_unchanged_and_range():
    E = _eval()
    R8 = _fit("recommend8")
    e, la = _cells("calib_eta_d")[("H100",)], _cells("calib_layer_lat_us")[("H100",)]
    assert e["tag"] == "Derived／Assumed"
    assert e["_value"] == _base("calib_eta_d", "H100") and la["_value"] == _base("calib_layer_lat_us", "H100")
    assert float(e["low"]) == R8[("H100", "eta_d_low")] and float(la["low"]) == R8[("H100", "layer_lat_us_lowpair")]
    need = [float(r["value"]) for r in E if r["section"] == "h100_high" and r["value"] != "無解"]
    assert need and float(e["high"]) == min(need) and float(la["high"]) == la["_value"]


def test_vr200_follows_gb300():
    R4 = _fit("recommend")
    for name, key in (("calib_eta_d", "eta_d_base"), ("calib_layer_lat_us", "layer_lat_us_base")):
        c = _cells(name)
        vr, g3 = c[("VR200",)], c[("GB300",)]
        gap = abs(R4[("GB300", key)] - R4[("GB200", key)])
        assert vr["tag"] == "Analogy（沿用 GB300）" and vr["_value"] == g3["_value"]
        assert abs(float(vr["low"]) - (float(g3["low"]) - gap)) <= 1e-9 * abs(gap)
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
