"""強化學習算力頁 v2 修正（獨立核對 M1、M3、M4、M7、S2）：補證建議的幾種取法，全部用計算器覆寫正式算出。

讀：rl_validate、rl_validate_step、rl_engine_check、rl_compute 的計算結果；data/cases/rl_3b_proposal.csv（併發上限）；
    data/cases/rl_page_v2_fix.csv（Olmo 3 同時在飛的步數、RollArt 環境初始化比例）。不寫任何輸入檔、不改既有結果檔。
做法：
  1. 驗證點的 rollout「預測÷實際」五列（Olmo 3、Olmo 3.1、INTELLECT-3、LlamaRL、RollArt；R1-Zero 只有合計，不列入）；
  2. 由五列取 Olmo 3 的值、幾何平均、中位數，各推一個 rollout 等待合計＝1 − 該值，覆寫 rl_compute.roll_wait；
  3. H100 引擎偏差示意（M7）：Olmo 3 的值 × H100 低互動度實測點的「實測時間 ÷ 模型時間」（rl_engine_check.roll_time_scale），再推等待；
  4. 一致做法（M4）：五列都先加併發上限（Olmo 3／3.1 用 olmo_inflight 的 low／base／high；新三列用 rl_validate_step.r_roll_capped），
     再由加上限後的五列推等待，與 rl_compute 的併發上限（批次 ≤ 每顆軌跡數）同時套用；
  5. RollArt 依記帳規則把環境初始化算進 rollout 占用後的比值（S2）。
改值 2026-12-12（強化學習占用比一致做法）後：rl_compute 一律先套 tools/rl_before.py 的改值前狀態，結果檔與改值前逐格相同
（這些取法是相對改值前的基準算的；採用後的值見 tools/rl_consistent_cases.py）。
輸出：data/results/rl_page_v2_fix.csv（scenario, gen, tier, name, value）
用法：python3 tools/rl_page_v2_fix.py
"""
import csv
import math
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
from calc import load  # noqa: E402
sys.path.insert(0, os.path.join(REPO, "tools"))
import rl_before  # noqa: E402

OUT = os.path.join(REPO, "data", "results")
H100_POINT_CHIP = "H100"
METRICS = ["ratio_occ", "ratio_eff"]


def cases():
    with open(os.path.join(REPO, "data", "cases", "rl_page_v2_fix.csv"), encoding="utf-8") as fh:
        a = {r["name"]: r for r in csv.DictReader(fh)}
    with open(os.path.join(REPO, "data", "cases", "rl_3b_proposal.csv"), encoding="utf-8") as fh:
        b = {r["scenario"]: r for r in csv.DictReader(fh)}
    return a, b


def median(xs):
    s = sorted(xs)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def geomean(xs):
    return math.exp(sum(math.log(x) for x in xs) / len(xs))


def main():
    cf, prop = cases()
    cap = float(prop["conc_8"]["value"])
    rv = load("rl_validate", REPO)
    w = rv.compute()
    rs = load("rl_validate_step", REPO)
    st = rs.compute()
    re_ = load("rl_engine_check", REPO)
    e = re_.compute()
    rc = load("rl_compute", REPO)
    before = rl_before.overrides(rc)
    base = rc.compute(before)
    rows = []

    def put(sc, name, val, gen="", tier=""):
        rows.append([sc, gen, tier, name, repr(float(val))])

    olmo = ("olmo3_32b", "olmo31_32b")
    step3 = ("intellect3", "llamarl405", "rollart8b")
    r5 = [w["r_roll"][(k,)] for k in olmo] + [st["r_roll_step"][(k,)] for k in step3]
    for k, x in zip(olmo + step3, r5):
        put("val", f"r_roll[{k}]", x)
    stats = {"olmo3": r5[0], "geomean": geomean(r5), "median": median(r5)}
    # M7：H100 低互動度實測點（同精度 FP8）的實測時間 ÷ 模型時間
    h100 = [x for (p,), x in e["roll_time_scale"].items() if re_.dim_map[("rxp", p)]["chip"] == H100_POINT_CHIP]
    assert len(h100) == 1
    put("val", "h100_time_scale", h100[0])
    stats["olmo3_h100adj"] = min(r5[0] * h100[0], 1)
    for sc, r in stats.items():
        put(f"wait_{sc}", "r_used", r)
        put(f"wait_{sc}", "roll_wait", 1 - r)

    def run_rc(sc, wait, with_cap):
        ov = {"roll_wait": {k: wait for k in base["roll_wait"]}}
        if with_cap:
            ov["batch"] = {k: min(v, cap) if isinstance(v, float) else v for k, v in base["batch"].items()}
        v = rc.compute(rl_before.merged(before, ov))
        for n in METRICS:
            for key, x in v[n].items():
                d = dict(zip(rc.dims_of(n), key))
                if isinstance(x, float):
                    put(sc, n, x, d.get("gen", ""), d.get("tier", ""))
    for sc, r in stats.items():
        run_rc(f"wait_{sc}", 1 - r, False)

    # M4：一致做法
    inf = cf["olmo_inflight"]
    for end, col in (("low", "low"), ("base", "value"), ("high", "high")):
        k_inf = float(inf[col])
        ov = {"batch": {}}
        for (k,), b in w["batch"].items():
            if k in olmo:
                conc = rv.inputs["rv_prompts"]["cells"][(k,)]["_value"] * rv.inputs["rv_group"]["cells"][(k,)]["_value"] * k_inf \
                    / rv.inputs["rv_gpus_rollout"]["cells"][(k,)]["_value"]
                ov["batch"][(k,)] = min(b, conc)
                put(f"conc_{end}", f"olmo_conc_per_gpu[{k}]", conc)
            else:
                ov["batch"][(k,)] = b
        wc = rv.compute(ov)
        rc5 = [wc["r_roll"][(k,)] for k in olmo] + [st["r_roll_capped"][(k,)] for k in step3]
        for k, x in zip(olmo + step3, rc5):
            put(f"conc_{end}", f"r_roll_capped[{k}]", x)
        for stat, fn in (("geomean", geomean), ("median", median)):
            r = fn(rc5)
            sc = f"conc_wait_{stat}_{end}"
            put(sc, "r_used", r)
            put(sc, "roll_wait", 1 - r)
            run_rc(sc, 1 - r, True)
    rv.compute()

    # S2：RollArt 環境初始化算進 rollout 占用
    k = "rollart8b"
    gen = rs.inputs["rs_gen_frac"]["cells"][(k,)]["_value"]
    env = float(cf["rollart_env_frac"]["value"])
    act = st["act_roll_gpus_s"][(k,)] * (gen + env) / gen
    s2 = rs.compute({"act_roll_gpus_s": {kk: (act if kk == (k,) else x) for kk, x in st["act_roll_gpus_s"].items()}})
    put("rollart_env", "act_roll_gpus_s", act)
    put("rollart_env", "r_roll_step", s2["r_roll_step"][(k,)])
    rs.compute()
    with open(os.path.join(OUT, "rl_page_v2_fix.csv"), "w", encoding="utf-8", newline="") as fh:
        wr = csv.writer(fh)
        wr.writerow(["scenario", "gen", "tier", "name", "value"])
        wr.writerows(rows)
    print(f"{len(rows)} 列")


if __name__ == "__main__":
    main()
