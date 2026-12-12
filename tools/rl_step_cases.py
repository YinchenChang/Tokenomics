"""段 3B：rl_validate_step 的一次一項敏感度與「必須成立」的回應長度（不寫任何輸入檔）。

用計算器的覆寫重算 Model.compute(overrides)（規格 v0.2 第 6 節）：
  1. 一次一項：每個帶 low／high 的輸入（Assumed、Analogy）各取 low、high，其他維持 base；
  2. 必須成立：以二分法找出「每條軌跡平均輸出 token（rs_osl）」要多長，rollout 預測 GPU 秒才等於實際占用（r_roll_step＝1，
     或加併發上限的 r_roll_capped＝1）、trainer 預測 GPU 秒才等於 trainer 時段（r_tr_step＝1）。批次引擎對長度是非線性的
     （上下文變長、KV 變多），所以用引擎本身求解，不用線性外推。長度上限取該驗證點的上下文上限（輸入表 rs_ctx_max）。
所有數值從輸入表讀；本檔不寫參數。
輸出：data/results/rl_validate_step_sens.csv、data/results/rl_validate_step_need.csv
用法：python3 tools/rl_step_cases.py
"""
import csv
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
from calc import load  # noqa: E402

OUT = os.path.join(REPO, "data", "results")
METRICS = ["r_roll_step", "r_tr_step", "r_step", "r_roll_capped", "r_step_capped", "pred_ratio_eff", "f_speed_model"]


def fmt(x):
    return x if isinstance(x, str) else repr(float(x))


def main():
    m = load("rl_validate_step", REPO)
    base = m.compute()
    keys = sorted({c for n in METRICS for c in base[n]})
    sens = []
    for n, ent in sorted(m.inputs.items()):
        for cell, row in ent["cells"].items():
            if not (row["low"] or "").strip():
                continue
            for end in ("low", "high"):
                v = m.compute({n: {cell: float(row[end])}})
                for k in METRICS:
                    sens.append([n, cell[0] if cell else "", end, fmt(float(row[end])), k,
                                 fmt(v[k][cell if cell else keys[0]] if cell else v[k][keys[0]]), fmt(base[k][cell if cell else keys[0]])])
    with open(os.path.join(OUT, "rl_validate_step_sens.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["input", "rls", "end", "input_value", "metric", "value", "base"])
        w.writerows(sens)
    need = []
    for (key,) in keys:
        cap = base["rs_ctx_max"][(key,)] - base["isl"][(key,)]
        for target in ("r_roll_step", "r_roll_capped", "r_tr_step"):
            def f(osl):
                v = m.compute({"rs_osl": {(key,): osl}})[target][(key,)]
                return v if not isinstance(v, str) else float("inf")
            lo, hi = 1.0, cap
            if f(hi) < 1:
                need.append([key, target, "超過上下文上限", fmt(cap), fmt(f(hi))])
                continue
            for _ in range(60):
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if f(mid) < 1 else (lo, mid)
            need.append([key, target, "求得", fmt(hi), fmt(f(hi))])
    with open(os.path.join(OUT, "rl_validate_step_need.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["rls", "target", "status", "osl_needed_or_cap", "ratio_at_that_osl"])
        w.writerows(need)
    m.compute()
    print(f"敏感度 {len(sens)} 列；必須成立 {len(need)} 列")


if __name__ == "__main__":
    main()
