"""規格 v0.3 第 6.1 節：情境重算。"""
import csv
import os

import pytest

from calc import load
from calc.expr import CalcError

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _read(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.reader(f))


@pytest.mark.parametrize("module", ["perf", "perf_nonnv"])
def test_cases_file_up_to_date_and_base_equals_results(module):
    m = load(module, REPO)
    m.compute()
    header, rows, _ = m.case_rows()
    on_disk = _read(os.path.join(REPO, "data", "results", f"{module}_cases.csv"))
    assert on_disk[0] == header
    assert on_disk[1:] == [[str(x) for x in r] for r in rows], f"請跑 python -m calc cases {module}"
    res = _read(m.results_path())
    base = [r[1:] for r in on_disk[1:] if r[0] == "base"]
    assert base == res[1:]


def test_perf_case_direction():
    """效率與延遲成對：悲觀（low）兩者都取 low 欄、樂觀（high）都取 high 欄；每 GW 產出 low ≤ base ≤ high。"""
    m = load("perf", REPO)
    assert dict(m.case_table()) == {"calib_eta_d": "low", "calib_layer_lat_us": "low"}
    lo, _ = m.case_overrides("low")
    hi, _ = m.case_overrides("high")
    for c, row in m.inputs["calib_eta_d"]["cells"].items():
        assert lo["calib_eta_d"][c] == float(row["low"]) and hi["calib_eta_d"][c] == float(row["high"])
    for c, row in m.inputs["calib_layer_lat_us"]["cells"].items():
        assert lo["calib_layer_lat_us"][c] == float(row["low"]) and hi["calib_layer_lat_us"][c] == float(row["high"])
    v = {k: m.compute(overrides=m.case_overrides(k)[0])["tok_gw_year"] for k in ("low", "base", "high")}
    for c in v["base"]:
        assert v["low"][c] <= v["base"][c] <= v["high"][c], c


def test_case_errors(tmp_path):
    m = load("perf", REPO)
    with pytest.raises(CalcError):
        m.case_overrides("mid")
    bad = tmp_path / "bad.csv"
    bad.write_text("name,low_case,note_zh\ntok_gw_year,low,算式不行\ncalib_eta_d,mid,方向錯\n", encoding="utf-8")
    m.cases_path = lambda: str(bad)
    with pytest.raises(CalcError) as e:
        m.case_table()
    assert "不是本模組的輸入" in str(e.value) and "low_case 必須是" in str(e.value)
