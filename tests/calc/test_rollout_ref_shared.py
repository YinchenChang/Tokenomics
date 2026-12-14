"""rollout 參考輸入合一（2026-12-15，改值 PR claude/rollout-isl-unify）：training 與 perf_batch 讀同一份 rollout_ref_isl。"""
import csv
import json
import os
import sys

from calc import load

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "tools"))
BASE = os.path.join(REPO, "tests", "calc", "baseline_v22_6")


def _rows(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_single_source_file():
    """輸入列只在 rollout_ref.csv 一處；training.csv、perf_batch.csv 不再有抄本。"""
    for fn in ("training.csv", "perf_batch.csv"):
        names = {r["name"] for r in _rows(os.path.join(REPO, "data", "inputs", fn))}
        assert "rollout_ref_isl" not in names and "ti_rollout_isl" not in names, fn
    rows = _rows(os.path.join(REPO, "data", "inputs", "rollout_ref.csv"))
    assert [r["name"] for r in rows] == ["rollout_ref_isl"] * 4
    assert {float(r["value"]) for r in rows} == {15811.388300841896}  # 段 1E（12-12）已採用的值，不改


def test_perf_batch_reads_the_same_input():
    pb, tr = load("perf_batch", REPO), load("training", REPO)
    pb.compute()
    tr.compute()
    for t in ("Luna", "Sol", "Terra", "Astra"):
        assert pb.inputs["rollout_ref_isl"]["cells"][(t,)] == tr.inputs["rollout_ref_isl"]["cells"][(t,)]
        assert pb.values["isl"][(t,)] == tr.values["rl_sample_isl"][(t,)] == float(pb.inputs["rollout_ref_isl"]["cells"][(t,)]["value"])
    assert "ti_rollout_isl" not in pb.inputs
    assert "ti_rollout_osl" in pb.inputs and "ti_batch_tps_floor" in pb.inputs  # 本次不動這兩個抄本（待判斷）


def test_old_rows_kept_verbatim_in_governance_record():
    rec = [r for r in _rows(os.path.join(REPO, "data", "gov", "textdb_decisions.csv")) if r["decision_id"] == "TD-20261215-01"][0]
    old = json.loads(rec["verbatim_old_rows"])
    assert [r[0] for r in old] == ["ti_rollout_isl"] * 4
    assert sorted(float(r[3]) for r in old) == [4096.0, 8192.0, 8192.0, 16384.0]  # v22.6 值


def test_baseline_overrides_restore_v22_6_for_perf_batch():
    """基線（凍結 v22.6）：perf_batch 的 isl 回到 4096／8192／8192／16384，與活頁簿 Perf_Batch 第 43 列一致。"""
    from training_cases import baseline_overrides
    pb = load("perf_batch", REPO)
    pb.compute(baseline_overrides(pb, BASE))
    want = {"Luna": 4096.0, "Sol": 8192.0, "Terra": 8192.0, "Astra": 16384.0}
    for (t,), v in pb.values["isl"].items():
        assert v == want[t], t
    pb.compute()
    assert all(v == 15811.388300841896 for v in pb.values["isl"].values())
