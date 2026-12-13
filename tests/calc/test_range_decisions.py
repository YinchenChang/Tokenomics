"""Andy 2026-12-13 07:46 四項區間決定（tools/range_decisions.py、data/gov/range_rules.csv）。

檢查：結果檔可重產；中心值與既有結果檔逐位相同（只動區間端點）；關掉規則＝改前（回復方案）；
Andy 原話裡的數字（四捨五入後）與工具結果相符；Rubin Ultra 的效率倍數讀自輸入表。
"""
import copy
import csv
import os
import sys

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "tools"))

import range_decisions as RD  # noqa: E402

J = 1e10  # M tok → 萬兆 token（10 的 16 次方 token）


def read(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


@pytest.fixture(scope="module")
def regen(tmp_path_factory):
    p = tmp_path_factory.mktemp("rd") / "range_decisions.csv"
    RD.build(out_path=str(p))
    return read(str(p))


@pytest.fixture(scope="module")
def off(tmp_path_factory):
    rules = copy.deepcopy(RD.read_rules())
    for r in rules.values():
        r["on"] = "0"
    p = tmp_path_factory.mktemp("rd_off") / "range_decisions.csv"
    RD.build(rules=rules, out_path=str(p))
    return read(str(p))


def pick(rows, subject, tier, metric):
    return next(r for r in rows if (r["subject"], r["tier"], r["metric"]) == (subject, tier, metric))


def test_regenerates_bit_identical(regen):
    assert regen == read(RD.OUT)


def test_centers_unchanged(regen):
    rl = {(r["gen"], r["tier"], r["name"]): r["value"] for r in read(os.path.join(REPO, "data", "results", "rl_compute_cases.csv"))
          if r["case"] == "base"}
    pc = {(r["name"], r["chip"], r["tier"]): r["value"] for r in read(os.path.join(REPO, "data", "results", "perf_cases.csv"))
          if r["case"] == "base"}
    xc = {(r["name"], r["nx_chip"], r["tier"]): r["value"] for r in read(os.path.join(REPO, "data", "results", "perf_nonnv_cases.csv"))
          if r["case"] == "base"}
    n = 0
    for r in regen:
        if r["item"] == "1":
            assert r["center"] == rl[(r["subject"], r["tier"], r["metric"])]
        elif r["subject"] == "RU":
            assert float(r["center"]) == float(pc[(r["metric"] + "_ru", "", r["tier"])])
        else:
            want = xc[(f"nx_{r['metric']}_mid", r["subject"], r["tier"])]
            assert r["center"] == want or float(r["center"]) == float(want)
        n += 1
    assert n == 60


def test_rollback_equals_before(regen, off):
    """全部關掉＝改前：晶片直接與既有結果檔 perf_nonnv_cases.csv 比（不用工具自己的 low_before）。"""
    xc = {(r["case"], r["name"], r["nx_chip"], r["tier"]): r["value"]
          for r in read(os.path.join(REPO, "data", "results", "perf_nonnv_cases.csv"))}
    assert len(off) == len(regen)
    for a, b in zip(off, regen):
        assert a["center"] == b["center"]
        if a["item"] in ("1", "4"):
            assert a["low"] == a["high"] == ""           # 改前沒有這一帶／沒有區間
        else:
            lo = xc[("low", f"nx_{a['metric']}_lo", a["subject"], a["tier"])]
            hi = xc[("high", f"nx_{a['metric']}_hi", a["subject"], a["tier"])]
            assert a["low"] == lo or float(a["low"]) == float(lo)
            assert a["high"] == hi or float(a["high"]) == float(hi)


def test_andy_numbers(regen):
    r = lambda s, t, m="ratio_occ": pick(regen, s, t, m)
    for t, (c, lo, hi) in {"Sol": (1.55, 1.55, 3.64), "Terra": (1.54, 1.54, 4.71), "Luna": (1.52, 1.52, 7.74)}.items():
        x = r("VR200", t)
        assert round(float(x["center"]), 2) == c and round(float(x["low"]), 2) == lo and round(float(x["high"]), 2) == hi
    x = r("Trn3", "Sol", "tok_gw_year")
    assert (round(float(x["low"]) / J, 2), round(float(x["high"]) / J, 2)) == (3.86, 17.01)
    assert (round(float(x["low_before"]) / J, 2)) == 4.43
    x = r("RU", "Sol", "tok_gw_year")
    assert round(float(x["center"]) / J, 2) == 43.44
    assert (round(float(x["low"]) / J, 1), round(float(x["high"]) / J, 1)) == (25.7, 72.8)


def test_ru_ends_are_wider_of_two(regen):
    """數值檢查：低＝兩法較小、高＝兩法較大（兩法各自只開一條規則算出）。"""
    rows = {}
    for rid in ("R4_ru_eff", "R4_ru_vr200rel"):
        rules = copy.deepcopy(RD.read_rules())
        for k in ("R4_ru_eff", "R4_ru_vr200rel"):
            rules[k]["on"] = "1" if k == rid else "0"
        rows[rid] = {(r[2], r[3], r[4]): r for r in RD.chip_rows(rules) if r[2] == "RU"}
    for t in RD.TIERS:
        for mt in RD.CHIP_METRICS:
            x = pick(regen, "RU", t, mt)
            a, b = rows["R4_ru_eff"][("RU", t, mt)], rows["R4_ru_vr200rel"][("RU", t, mt)]
            assert float(x["low"]) == min(a[6], b[6]) and float(x["high"]) == max(a[7], b[7])
            assert float(x["low"]) <= float(x["center"]) <= float(x["high"])


def test_ru_mult_from_inputs():
    from calc import load
    cal = load("calib_v22", REPO).inputs["ce_eta_d_mult"]["cells"][("RubinUltra",)]
    assert (cal["_value"], float(cal["low"]), float(cal["high"])) == (1.0, 0.8, 1.6)


def test_unreachable_kept_pessimistic():
    assert RD.lo_of([("TTFT 不可達", "a"), (1.0, "b")])[0] == "TTFT 不可達"
    assert RD.lo_of([(2.0, "a"), ("TTFT 不可達", "b")])[0] == "TTFT 不可達"
    assert RD.hi_of([("TTFT 不可達", "a"), (1.0, "b")])[0] == 1.0
