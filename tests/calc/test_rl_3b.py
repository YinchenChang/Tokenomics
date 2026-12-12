"""段 3B：rl_validate_step（單步驗證）、tools/rl_step_cases.py、tools/rl_3b_proposal.py。"""
import csv
import os
import subprocess
import sys

import pytest

from calc import load

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def close(a, b, rtol=1e-12):
    return abs(a - b) <= rtol * max(abs(a), abs(b), 1e-300)


@pytest.fixture(scope="module")
def rs():
    m = load("rl_validate_step", REPO)
    m.compute()
    return m


def test_results_up_to_date_and_strict(rs):
    assert rs.warnings == []
    header, rows = rs.result_rows()
    with open(rs.results_path(), encoding="utf-8") as f:
        on_disk = list(csv.reader(f))
    assert on_disk[0] == header
    assert on_disk[1:] == [[str(x) for x in r] for r in rows], "請跑 python -m calc build rl_validate_step"


def test_inputs_tagged_with_ranges(rs):
    for n, ent in rs.inputs.items():
        for row in ent["cells"].values():
            assert row["tag"].strip() and row["source"].strip(), n
            if "Assumed" in row["_tags"] or "Analogy" in row["_tags"]:
                lo, hi = float(row["low"]), float(row["high"])
                assert lo <= row["_value"] <= hi, n


def test_arch_matches_published(rs):
    v = rs.values
    for k, x in v["chk_total_params"].items():
        assert 0.99 < x < 1.01, (k, x)


def test_engine_formulas_reused():
    with open(os.path.join(REPO, "data", "formulas", "rl_validate_step.csv"), encoding="utf-8") as fh:
        f = {r["name"]: r["expr"] for r in csv.DictReader(fh)}
    for n in ["decode_tps_gpu", "batch", "t_seq_ms", "gpu_s_per_m_decode", "roll_decode_s", "trainer_eff_s", "in_fresh"]:
        assert f[n].startswith("@"), n


def test_step_identities(rs):
    v = rs.values
    for k, r in v["r_roll_step"].items():
        assert close(r, v["pred_roll_gpus_s"][k] / v["act_roll_gpus_s"][k])
        assert close(v["pred_gen_s"][k] * v["rs_gpus_rollout"][k], v["pred_roll_gpus_s"][k])
        assert v["batch_capped"][k] <= v["batch"][k] + 1e-9
        assert v["roll_eff_capped_s"][k] >= v["roll_eff_s"][k] - 1e-9
    # 分離式：預測每步＝兩邊取大；共用：相加
    for k, c in v["rs_colocated"].items():
        g, t = v["pred_gen_s"][k], v["pred_train_s"][k]
        exp = g + t + v["rs_step_s"][k] * v["rs_other_frac"][k] if c == 1 else max(g, t)
        assert close(v["pred_step_s"][k], exp)


def test_tools_reproduce(tmp_path):
    files = ["rl_validate_step_sens.csv", "rl_validate_step_need.csv", "rl_3b_proposal.csv"]
    before = {fn: open(os.path.join(REPO, "data", "results", fn), encoding="utf-8").read() for fn in files}
    for t in ["tools/rl_step_cases.py", "tools/rl_3b_proposal.py"]:
        subprocess.run([sys.executable, os.path.join(REPO, t)], check=True, capture_output=True)
    for fn in files:
        assert open(os.path.join(REPO, "data", "results", fn), encoding="utf-8").read() == before[fn], fn


def test_proposal_base_equals_master():
    """改值 2026-12-12 起：base 情境＝改值前的 master（tools/rl_before.py 的覆寫）。"""
    sys.path.insert(0, os.path.join(REPO, "tools"))
    import rl_before
    rc = load("rl_compute", REPO)
    v = rc.compute(rl_before.overrides(rc))
    with open(os.path.join(REPO, "data", "results", "rl_3b_proposal.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["scenario"] == "base" and r["name"] == "ratio_occ":
                x = v["ratio_occ"][(r["tier"], r["gen"])]
                assert (repr(float(x)) if not isinstance(x, str) else x) == r["value"]
