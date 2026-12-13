"""區間端點重產工具（tools/textdb_ranges.py）。

預設只檢查情境表能解析、情境值讀自 Gov_Map 且與 v22.6 gen_ranges 相同；
設 TEXTDB_RANGES_FULL=1 時另跑方法驗證（約 3 分鐘）：以 v22.6 基線輸入重算，871 格端點與 v22.6 逐格相同（1e-9）。
"""
import json
import os
import subprocess
import sys

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "tools"))

import textdb_ranges as TR  # noqa: E402


def test_scenarios_match_v22_6():
    sc = TR.scenarios()
    old = json.load(open(os.path.join(REPO, "builder", "v1300_ranges.json"), encoding="utf-8"))
    ref = dict(old["scenarios"], **old["corner_checks"])
    key = {"ci_batch_eta_mult_h100": "CAL_BatchEtaD[1]", "ci_batch_eta_mult_gb200": "CAL_BatchEtaD[2]",
           "ci_batch_eta_mult_vr200": "CAL_BatchEtaD[4]"}
    gen = {"gen=H100": "CAL_BatchEtaD[1]", "gen=GB200": "CAL_BatchEtaD[2]", "gen=VR200": "CAL_BatchEtaD[4]"}
    assert set(sc) == set(ref)
    for s, spec in sc.items():
        got = {}
        for fname, name, k, v in spec["set"]:
            got.setdefault(key.get(name) or gen[k], set()).add(v)
        assert {k: v.pop() for k, v in got.items() if len(v) == 1} == ref[s]
        assert all(len(v) == 0 for v in got.values())


def test_names_cover_endpoints():
    _, ends = TR.read_csv(os.path.join(TR.GOV, "rng_endpoints.csv"))
    _, names = TR.read_csv(os.path.join(TR.GOV, "rng_names.csv"))
    assert {r["name"] for r in ends} == {r["name"] for r in names}


@pytest.mark.skipif(os.environ.get("TEXTDB_RANGES_FULL") != "1", reason="約 3 分鐘；設 TEXTDB_RANGES_FULL=1 才跑")
def test_baseline_reproduces_v22_6():
    r = subprocess.run([sys.executable, os.path.join(REPO, "tools", "textdb_ranges.py"), "--check", "--baseline"],
                       cwd=REPO, capture_output=True, text=True)
    assert "端點與現有檔不同 0 格" in r.stdout, r.stdout + r.stderr


def test_current_endpoints_consistent():
    """現行輸入下：區間時效＝一致（基準在區間內、指紋相符）；下游讀的四個 RNG_ 輸入（alloc.csv）＝重產端點。"""
    sys.path.insert(0, os.path.join(REPO, "tools"))
    from textdb_gov import Gov
    rs = Gov(baseline=False).rng_status()
    assert rs["stale_flag"] == "一致" and rs["out_count"] == 0 and rs["fp_mismatch"] == 0
    _, ends = TR.read_csv(os.path.join(TR.GOV, "rng_endpoints.csv"))
    ups = TR.alloc_updates(ends)
    _, arows = TR.read_csv(os.path.join(REPO, "data", "inputs", "alloc.csv"))
    have = {r["name"]: r["value"] for r in arows}
    assert len(ups) == 4 and all(float(have[k]) == float(v) for k, v in ups.items())


def test_regen_detail_file():
    """rng_regen.csv：871 格；基準與三個交叉角落全部落在新端點內。"""
    _, rows = TR.read_csv(os.path.join(REPO, "data", "results", "rng_regen.csv"))
    assert len(rows) == 871
    assert all(r["base_inside"] == "True" for r in rows)
    assert all("False" not in r["corners_inside"] for r in rows)
