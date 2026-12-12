"""N8 敏感度（借用效率改按 8 位元等價基準）：結果檔是最新的，且「改前」欄與 perf_nonnv 情境結果逐格相同。"""
import csv
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO)

from tools import stage1_eta8  # noqa: E402


def _rows(p):
    with open(p, encoding="utf-8") as f:
        return list(csv.reader(f))


def test_eta8_results_up_to_date(tmp_path):
    out = stage1_eta8.build(str(tmp_path / "eta8.csv"))
    assert _rows(out) == _rows(stage1_eta8.OUT), "請跑 python3 tools/stage1_eta8.py"


def test_eta8_before_equals_cases():
    cases = {}
    with open(os.path.join(REPO, "data", "results", "perf_nonnv_cases.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            cases[(r["case"], r["name"], r["chip_x"] or r["nx_chip"], r["tier"])] = r["value"]
    n = 0
    with open(stage1_eta8.OUT, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if not r["case"]:
                continue
            n += 1
            v = cases[(r["case"], r["name"], r["key"], r["tier"])]
            if v[0].isdigit():
                assert abs(float(v) / float(r["value_before"]) - 1) < 1e-12
            else:
                assert v == r["value_before"]
    assert n > 0
