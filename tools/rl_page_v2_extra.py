"""強化學習算力頁 v2 需要、但既有結果檔沒有的一個組合：效率端點＋步長＋輸入長度（「舉例，不是外框」的另一個端點）。

沿用 tools/rl_cases.py 的覆寫工具與「逐格各取使占用比最小／最大的一端」做法，不寫任何輸入檔、不改既有結果檔。
輸出：data/results/rl_page_v2_extra.csv（case＝effstep_isl_min／effstep_isl_max）
用法：python3 tools/rl_page_v2_extra.py
"""
import csv
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools"))
sys.path.insert(0, REPO)
import rl_cases as t  # noqa: E402

OUT = os.path.join(REPO, "data", "results")


def main():
    rc = t.RC()
    keys = [t.ETA, t.MFU] + [s[0] for s in t.TRAINER_EFF] + ["step_s", "isl"]
    dirs = {}
    for k in keys:
        for end in ("low", "high"):
            dirs[(k, end)] = dict(rc.run(rc.one(k, end))["ratio_occ"])
    rows = [r for r in t.envelope(rc, keys, "effstep_isl", dirs) if r["name"] in ("ratio_occ", "ratio_eff", "binding", "batch")]
    with open(os.path.join(OUT, "rl_page_v2_extra.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["case", "gen", "tier", "name", "value"])
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} 列")


if __name__ == "__main__":
    main()
