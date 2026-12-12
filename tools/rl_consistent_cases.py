"""改值 2026-12-12（強化學習占用比一致做法）：採用值的推導核對與對照情境。

1. 推導核對：rollout 等待合計（rl_inputs.rl_wait_roll_total）的中心、low、high 由加併發上限後的公開驗證點重算
   （data/results/rl_page_v2_fix.csv 的 conc_low／conc_base／conc_high：Olmo 同時在飛 1／√2／2 步），與輸入表逐位比對；
2. 對照情境（全部用計算器覆寫 rl_compute 重算，不寫任何輸入檔）：
   master（採用後）、改值前（tools/rl_before.py）、改值前的其他取法（H100 引擎偏差示意、Olmo 3 的值、五列幾何平均、
   五列中位數、併發上限加等待未扣重複）、採用後不開併發上限、採用後步長用原值、等待合計取 low／high、
   併發上限取 low／high、Olmo 同時在飛步數與統計量（幾何平均／中位數）的變化。
所有數值都從輸入表、情境檔或結果檔讀；本檔不寫參數。
輸出：data/results/rl_consistent_cases.csv（scenario, gen, tier, name, value）
用法：python3 tools/rl_consistent_cases.py
"""
import csv
import math
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "tools"))
from calc import load  # noqa: E402
import rl_before  # noqa: E402

OUT = os.path.join(REPO, "data", "results")
METRICS = ["ratio_occ", "ratio_eff", "batch", "roll_occ_gpuh", "trainer_occ_gpuh", "rl_occ_gpuh"]
ASTRA = "Astra"   # 一級（併發上限唯一開啟的等級）
FIVE = ("olmo3_32b", "olmo31_32b", "intellect3", "llamarl405", "rollart8b")


def geomean(xs):
    return math.exp(sum(math.log(x) for x in xs) / len(xs))


def read_fix():
    with open(os.path.join(OUT, "rl_page_v2_fix.csv"), encoding="utf-8") as fh:
        return {(r["scenario"], r["gen"], r["tier"], r["name"]): float(r["value"]) for r in csv.DictReader(fh)}


def main():
    rc = load("rl_compute", REPO)
    base = rc.compute()
    ri = rc.ext["rl_inputs"].inputs
    fx = read_fix()
    rows = []

    def put(sc, name, val, gen="", tier=""):
        rows.append([sc, gen, tier, name, val if isinstance(val, str) else repr(float(val))])

    # ---- 1. 推導核對 ----
    capped = {e: [fx[(f"conc_{e}", "", "", f"r_roll_capped[{k}]")] for k in FIVE] for e in ("low", "base", "high")}
    center = 1 - geomean(capped["base"])
    allpts = [x for e in capped for x in capped[e]]
    lo, hi = 1 - max(allpts), 1 - min(allpts)
    row = ri["rl_wait_roll_total"]["cells"][()]
    for n, d, x in (("center", center, row["_value"]), ("low", lo, float(row["low"])), ("high", hi, float(row["high"]))):
        put("derive", f"wait_roll_total_{n}_derived", d)
        put("derive", f"wait_roll_total_{n}_input", x)
        put("derive", f"wait_roll_total_{n}_absdiff", abs(d - x))
    for e in capped:
        for k, x in zip(FIVE, capped[e]):
            put("derive", f"r_roll_capped_{e}[{k}]", x)
        put("derive", f"r_geomean_{e}", geomean(capped[e]))
    put("derive", "wait_roll_parts", base["roll_wait_parts"][()])
    put("derive", "wait_roll_gap", base["roll_wait_gap"][()])

    # ---- 2. 對照情境 ----
    before = rl_before.overrides(rc)
    keys = {n: list(base[n]) for n in base}

    def setv(n, x):
        return {n: {k: x for k in keys[n]}}

    with open(os.path.join(REPO, "data", "cases", "rl_3b_proposal.csv"), encoding="utf-8") as fh:
        prop = {r["scenario"]: r for r in csv.DictReader(fh)}
    p = prop["conc_8_r_mid"]
    up_wait = float(dict(zip(p["name"].split(";"), p["value"].split(";")))["roll_wait"])
    m = rl_before.merged
    sc = {
        "master": {},
        "before": before,
        "before_h100adj": m(before, setv("roll_wait", fx[("wait_olmo3_h100adj", "", "", "roll_wait")])),
        "before_wait_olmo3": m(before, setv("roll_wait", fx[("wait_olmo3", "", "", "roll_wait")])),
        "before_wait_geomean": m(before, setv("roll_wait", fx[("wait_geomean", "", "", "roll_wait")])),
        "before_wait_median": m(before, setv("roll_wait", fx[("wait_median", "", "", "roll_wait")])),
        "before_cap_wait_upper": m(before, setv("conc_cap_on", base["conc_cap_on"][(ASTRA,)]), setv("roll_wait", up_wait)),
        "nocap": setv("conc_cap_on", before["conc_cap_on"][(ASTRA,)]),
        "oldstep": {"step_s": dict(before["step_s"])},
        "wait_low": setv("wait_roll_total", float(row["low"])),
        "wait_high": setv("wait_roll_total", float(row["high"])),
        "cap_low": setv("conc_cap", float(ri["rl_conc_cap"]["cells"][(ASTRA,)]["low"])),
        "cap_high": setv("conc_cap", float(ri["rl_conc_cap"]["cells"][(ASTRA,)]["high"])),
        # chat 端 2026-12-12 裁定只有一級開上限；比照一級對四個等級都開（二到四級無對應證據）
        "cap_all_tiers": setv("conc_cap_on", base["conc_cap_on"][(ASTRA,)]),
        "step_low": setv("step_s", float(ri["rl_step_s"]["cells"][()]["low"])),
        "step_high": setv("step_s", float(ri["rl_step_s"]["cells"][()]["high"])),
    }
    for stat in ("geomean", "median"):
        for e in ("low", "base", "high"):
            sc[f"inflight_{stat}_{e}"] = setv("wait_roll_total", fx[(f"conc_wait_{stat}_{e}", "", "", "roll_wait")])
    for name, ov in sc.items():
        v = rc.compute(ov)
        put(name, "roll_wait", v["roll_wait"][()])
        for n in METRICS:
            dims = rc.dims_of(n)
            for c, x in v[n].items():
                d = dict(zip(dims, c))
                put(name, n, x, d.get("gen", ""), d.get("tier", ""))
    rc.compute()
    with open(os.path.join(OUT, "rl_consistent_cases.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["scenario", "gen", "tier", "name", "value"])
        w.writerows(rows)
    print(f"{len(rows)} 列；等待合計推導差 {abs(center - row['_value']):.2e}")


if __name__ == "__main__":
    main()
