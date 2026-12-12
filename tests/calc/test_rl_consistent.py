"""改值 2026-12-12：強化學習占用比採用一致做法（rl_inputs、rl_compute；tools/rl_consistent_cases.py、tools/rl_before.py）。"""
import ast
import csv
import os
import sys

import pytest

from calc import load

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "tools"))


def close(a, b, rtol=1e-9):
    return abs(a - b) <= rtol * max(abs(a), abs(b), 1e-300)


def read(fn):
    with open(os.path.join(REPO, "data", "results", fn), encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


@pytest.fixture(scope="module")
def rc():
    m = load("rl_compute", REPO)
    m.compute()
    return m


def test_tool_reproduces(tmp_path, monkeypatch):
    import rl_consistent_cases as t
    monkeypatch.setattr(t, "OUT", str(tmp_path))
    # 推導核對讀 rl_page_v2_fix.csv：從 repo 讀
    src = os.path.join(REPO, "data", "results", "rl_page_v2_fix.csv")
    open(os.path.join(tmp_path, "rl_page_v2_fix.csv"), "w", encoding="utf-8").write(open(src, encoding="utf-8").read())
    t.main()
    a = open(os.path.join(REPO, "data", "results", "rl_consistent_cases.csv"), encoding="utf-8").read()
    b = open(os.path.join(tmp_path, "rl_consistent_cases.csv"), encoding="utf-8").read()
    assert a == b


@pytest.mark.parametrize("tool", ["rl_consistent_cases.py", "rl_before.py"])
def test_tools_have_no_numbers(tool):
    tree = ast.parse(open(os.path.join(REPO, "tools", tool), encoding="utf-8").read())
    for node in ast.walk(tree):
        assert not (isinstance(node, ast.Constant) and isinstance(node.value, float)), (tool, node.lineno)


def test_wait_input_equals_derivation():
    d = {r["name"]: float(r["value"]) for r in read("rl_consistent_cases.csv") if r["scenario"] == "derive"}
    for e in ("center", "low", "high"):
        assert d[f"wait_roll_total_{e}_absdiff"] <= 1e-12, e
        for t in ("Sol", "Terra", "Luna"):   # r2：不開上限的等級用不加上限的五列推
            assert d[f"wait_roll_total_uncapped_{e}_absdiff[{t}]"] <= 1e-12, (e, t)


def test_inputs_ranges(rc):
    ri = rc.ext["rl_inputs"].inputs
    cap = ri["rl_conc_cap"]["cells"][("Astra",)]
    assert cap["_value"] == 8 and float(cap["low"]) <= 6.4 and float(cap["high"]) >= 12.8
    assert cap["tag"] == "Analogy"
    # chat 端 2026-12-12 裁定：只有一級開上限；二到四級不開、說明欄寫明待判斷與比照一級時的值
    on = ri["rl_conc_cap_on"]["cells"]
    assert on[("Astra",)]["_value"] == 1
    for t in ("Sol", "Terra", "Luna"):
        assert on[(t,)]["_value"] == 0, t
        assert "待判斷" in ri["rl_conc_cap"]["cells"][(t,)]["note_zh"], t
    st = ri["rl_step_s"]["cells"][()]
    assert (float(st["low"]), float(st["high"])) == (430, 12000)
    assert close(st["_value"], (430 * 12000) ** 0.5, 1e-12)
    for n, c in (("rl_step_s", ()), ("rl_wait_roll_total", ("Astra",)), ("rl_conc_cap", ("Astra",)), ("rl_conc_cap_on", ("Astra",))):
        assert "改值前" in ri[n]["cells"][c]["note_zh"], n
    assert "2095.7099035887577" in st["note_zh"] and "366.0" in st["note_zh"]


def test_cap_switch(rc):
    v = rc.values
    dims = rc.dims_of("batch")
    for c, b in v["batch"].items():
        t = dict(zip(dims, c))["tier"]
        want = min(v["batch_engine"][c], v["conc_cap"][(t,)]) if v["conc_cap_on"][(t,)] == 1 else v["batch_engine"][c]
        assert b == want, c
    v0 = rc.compute({"conc_cap_on": {k: 0.0 for k in v["conc_cap_on"]}})
    for c, b in v0["batch"].items():
        assert b == v0["batch_engine"][c], c
    rc.compute()


def test_before_equals_pre_change_master():
    """改值前的覆寫重現改值前的 master（rl_3b_proposal.csv 的 base 情境，檔案本身在改值前後逐格相同）。"""
    old = {(r["gen"], r["tier"]): r["value"] for r in read("rl_3b_proposal.csv")
           if r["scenario"] == "base" and r["name"] == "ratio_occ"}
    new = {(r["gen"], r["tier"]): r["value"] for r in read("rl_consistent_cases.csv")
           if r["scenario"] == "before" and r["name"] == "ratio_occ"}
    assert len(old) == len(new) == 20
    for k, x in old.items():
        assert new[k] == x, k


def test_center_matches_v2_consistent(rc):
    """一級 VR200 的新中心＝v2 頁一致做法（2.31）：步長改 2,272 秒不影響，因為併發上限 8 比批次引擎的批次小。"""
    fx = {(r["scenario"], r["gen"], r["tier"], r["name"]): float(r["value"]) for r in read("rl_page_v2_fix.csv")}
    x = rc.values["ratio_occ"][("Astra", "VR200")]
    assert close(x, fx[("conc_wait_geomean_base", "VR200", "Astra", "ratio_occ")])
    assert rc.values["cap_binds"][("Astra", "VR200")] == "是"


def test_layers_contain_center(rc):
    R = {(r["case"], r["gen"], r["tier"], r["name"]): r["value"] for r in read("rl_compute_cases.csv")}
    for g in ("VR200", "H100"):
        b = rc.values["ratio_occ"][("Astra", g)]
        for lay in ("eff", "effwait", "effwaitstep", "effwaitstepcap"):
            lo, hi = float(R[(f"{lay}_min", g, "Astra", "ratio_occ")]), float(R[(f"{lay}_max", g, "Astra", "ratio_occ")])
            assert lo <= b * (1 + 1e-12) and b <= hi * (1 + 1e-12), (g, lay)


def test_cap_all_tiers_scenario():
    """二到四級比照一級套 8 條的情境保留（chat 端裁定的說明欄引用的值）。"""
    R = {(r["scenario"], r["gen"], r["tier"], r["name"]): r["value"] for r in read("rl_consistent_cases.csv") if r["name"] == "ratio_occ"}
    R = {k: float(x) for k, x in R.items() if x[:1].isdigit()}
    for t in ("Sol", "Terra", "Luna"):
        assert R[("cap_all_tiers", "VR200", t, "ratio_occ")] > R[("master", "VR200", t, "ratio_occ")], t
    assert R[("cap_all_tiers", "VR200", "Astra", "ratio_occ")] == R[("master", "VR200", "Astra", "ratio_occ")]


def test_r2_lowtier_wait_and_scenarios():
    """r2：二到四級的等待合計＝不加上限推得（含併發不足），比 r1 做法高；r1 做法、比照套 8 條、上限 32.9 條留成情境。"""
    R = {(r["scenario"], r["gen"], r["tier"], r["name"]): r["value"] for r in read("rl_consistent_cases.csv")}
    for t in ("Sol", "Terra", "Luna"):
        m_ = float(R[("master", "VR200", t, "ratio_occ")])
        assert float(R[("r1_lowtier_capwait_nocap", "VR200", t, "ratio_occ")]) < m_ < float(R[("cap_all_tiers", "VR200", t, "ratio_occ")]), t
        assert ("cap_all_tiers_high", "VR200", t, "ratio_occ") in R
