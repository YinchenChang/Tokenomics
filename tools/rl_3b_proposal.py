"""段 3B 第 D 項：若採用建議值，rl_compute 的占用比（rollout ÷ trainer）變成多少。

讀 data/cases/rl_3b_proposal.csv（情境、要覆寫的 rl_compute 名稱、方式 set＝改成該值／cap＝取 min(原值, 該值)、值），
以計算器的覆寫重算 Model.compute(overrides)（規格 v0.2 第 6 節），不寫任何輸入檔；覆寫的是 rl_compute 的名稱，下游算式照常重算。
改值 2026-12-12（強化學習占用比一致做法）後：這些情境是相對「改值前」的基準提出的，所以每個情境都先套上
tools/rl_before.py 的改值前狀態（data/cases/rl_before_consistent.csv：步長原值、不設併發上限、等待合計＝三個分項），
base 情境＝改值前的 master，結果檔與改值前逐格相同。
輸出：data/results/rl_3b_proposal.csv（各世代、各層級的 ratio_occ、ratio_eff、roll_occ_gpuh、trainer_occ_gpuh、batch、user_tps）
用法：python3 tools/rl_3b_proposal.py
"""
import csv
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
from calc import load  # noqa: E402
sys.path.insert(0, os.path.join(REPO, "tools"))
import rl_before  # noqa: E402

METRICS = ["ratio_occ", "ratio_eff", "roll_occ_gpuh", "trainer_occ_gpuh", "rl_occ_gpuh", "batch", "user_tps", "slo_tps"]


def fmt(x):
    return x if isinstance(x, str) else repr(float(x))


def main():
    m = load("rl_compute", REPO)
    before = rl_before.overrides(m)
    base = m.compute(before)
    out = []
    with open(os.path.join(REPO, "data", "cases", "rl_3b_proposal.csv"), encoding="utf-8") as f:
        cases = list(csv.DictReader(f))
    for c in cases:
        ov = {}
        if c["name"]:
            for n, mode, val in zip(c["name"].split(";"), c["mode"].split(";"), c["value"].split(";")):
                x = float(val)
                if mode == "set":
                    ov[n] = {k: x for k in base[n]}
                elif mode == "cap":
                    ov[n] = {k: min(v, x) if isinstance(v, float) else v for k, v in base[n].items()}
                else:
                    raise ValueError(mode)
        v = m.compute(rl_before.merged(before, ov))
        for name in METRICS:
            for k, val in sorted(v[name].items()):
                out.append([c["scenario"], k[0] if len(k) > 1 else "", k[-1] if k else "", name, fmt(val)])
    m.compute()
    with open(os.path.join(REPO, "data", "results", "rl_3b_proposal.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["scenario", "tier", "gen", "name", "value"])
        w.writerows(out)
    print(f"{len(cases)} 個情境、{len(out)} 列")


if __name__ == "__main__":
    main()
