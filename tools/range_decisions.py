"""Andy 2026-12-13 07:46 四項區間決定（data/gov/range_rules.csv）→ data/results/range_decisions.csv

每一列：項目、規則、晶片或世代、等級、指標；center（中心值，不動）、low／high（套用規則後）、
low_before／high_before（改前的區間；沒有區間＝空白）、low_from／high_from（哪個情境決定該端）。
中心值與改前區間都從現行計算器與既有結果檔讀；本檔不寫任何參數（倍數、上限都讀輸入表或結果檔）。

回復：range_rules.csv 把某條規則的 on 改成 0，重跑本工具，該項的 low／high 就等於改前（測試逐位檢查）。
用法：python3 tools/range_decisions.py
"""
import csv
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

from calc import load  # noqa: E402

RULES = os.path.join(REPO, "data", "gov", "range_rules.csv")
OUT = os.path.join(REPO, "data", "results", "range_decisions.csv")
CHIP_METRICS = ["tok_gw_year", "tok_per_chip_s", "tok_per_mw_s", "tok_per_kwh"]
RL_METRICS = ["ratio_occ", "rl_occ_gpuh", "roll_occ_gpuh", "trainer_occ_gpuh"]
TIERS = ["Astra", "Sol", "Terra", "Luna"]
HEADER = ["item", "rule", "subject", "tier", "metric", "center", "low", "high",
          "low_before", "high_before", "low_from", "high_from"]


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def read_rules(path=RULES):
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return {r["rule"]: r for r in rows}


def on(rules, rid):
    return rules[rid]["on"].strip() == "1"


def split(s):
    return [x for x in (s or "").split("|") if x]


def lo_of(vals):
    """取悲觀端：任一端是「不可達」等字串時保留該字串（最悲觀），不讓數字蓋掉它。"""
    for p in vals:
        if not num(p[0]):
            return p
    xs = [v for v, _ in vals]
    m = min(xs)
    return next(p for p in vals if p[0] == m)


def hi_of(vals):
    """取樂觀端：數字之中取最大；全部是字串時回傳第一個。"""
    xs = [v for v, _ in vals if num(v)]
    if not xs:
        return vals[0]
    m = max(xs)
    return next(p for p in vals if p[0] == m)


def case_vals(m, extra=None):
    out = {}
    for c in m.CASES:
        ov = dict(m.case_overrides(c)[0])
        for k, v in (extra or {}).items():
            ov[k] = v
        out[c] = m.compute(overrides=ov)
    m.compute()
    return out


# -------------------------------------------------------------------- 晶片（項目 2、3、4）
def chip_rows(rules):
    rows = []
    perf = load("perf", REPO)
    pc = case_vals(perf)

    # 項目 4：Rubin Ultra
    cal = load("calib_v22", REPO).inputs["ce_eta_d_mult"]["cells"][("RubinUltra",)]
    eta0 = perf.compute()["calib_eta_d_ru"][()]
    ru_eff = {}
    for side in ("low", "high"):
        mult = float(cal[side]) / cal["_value"]
        ru_eff[side] = perf.compute(overrides={"calib_eta_d_ru": {(): eta0 * mult}})
    perf.compute()
    for t in TIERS:
        for mt in CHIP_METRICS:
            c = pc["base"][mt + "_ru"][(t,)]
            lows, highs = [(c, "center")], [(c, "center")]
            if on(rules, "R4_ru_eff"):
                lows.append((ru_eff["low"][mt + "_ru"][(t,)], "ru_eff_mult_low"))
                highs.append((ru_eff["high"][mt + "_ru"][(t,)], "ru_eff_mult_high"))
            if on(rules, "R4_ru_vr200rel"):
                vc, vl, vh = (pc[k][mt][("VR200", t)] for k in ("base", "low", "high"))
                if all(num(x) for x in (c, vc, vl, vh)):
                    lows.append((c * vl / vc, "vr200_relative_low"))
                    highs.append((c * vh / vc, "vr200_relative_high"))
            lo, hi = lo_of(lows), hi_of(highs)
            ruled = on(rules, "R4_ru_eff") or on(rules, "R4_ru_vr200rel")
            rows.append([4, "R4_ru_eff+R4_ru_vr200rel", "RU", t, mt, c,
                         lo[0] if ruled else "", hi[0] if ruled else "", "", "",
                         lo[1] if ruled else "", hi[1] if ruled else ""])

    # 項目 2、3：Trainium3、Trainium2（perf_nonnv 合併列）
    nx = load("perf_nonnv", REPO)
    xc = case_vals(nx)
    sw = {k: v["_value"] for k, v in nx.inputs["eta8_apply"]["cells"].items()}
    with open(os.path.join(REPO, "data", "cases", "perf_nonnv_eta8.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["scenario"] == rules["R3_fp4_pessimistic"]["components"] and r["name"] == "eta8_apply":
                sw[(r["key"],)] = float(r["value"])
    xf = case_vals(nx, {"eta8_apply": sw})

    def X(vals, name, **c):
        return vals[name][tuple(c[d] for d in nx.dims_of(name))]

    r3_scope = split(rules["R3_fp4_pessimistic"]["scope_gen_or_chip"])
    for key in ("Trn3", "Trn2"):
        for t in TIERS:
            for mt in CHIP_METRICS:
                c = X(xc["base"], f"nx_{mt}_mid", nx_chip=key, tier=t)
                l0 = X(xc["low"], f"nx_{mt}_lo", nx_chip=key, tier=t)
                h0 = X(xc["high"], f"nx_{mt}_hi", nx_chip=key, tier=t)
                lows = [(l0, "ab_envelope_low" if key == "Trn3" else "nx_envelope_low")]
                if on(rules, "R3_fp4_pessimistic") and key in r3_scope:
                    lows.append((X(xf["low"], f"nx_{mt}_lo", nx_chip=key, tier=t), "fp4basis_low"))
                lo = lo_of(lows)
                rows.append([3, "R2_trn3_ab+R3_fp4_pessimistic", key, t, mt, c, lo[0], h0, l0, h0, lo[1],
                             "ab_envelope_high" if key == "Trn3" else "nx_envelope_high"])
    return rows


# -------------------------------------------------------------------- 強化學習（項目 1）
def rl_rows(rules):
    r = rules["R1_rl_capband"]
    gens, tiers, comps = split(r["scope_gen_or_chip"]), split(r["scope_tier"]), split(r["components"])
    vals = {}
    with open(os.path.join(REPO, "data", "results", "rl_compute_cases.csv"), encoding="utf-8") as f:
        for x in csv.DictReader(f):
            if x["case"] == "base":
                vals[("base", x["gen"], x["tier"], x["name"])] = x["value"]
    with open(os.path.join(REPO, "data", "results", "rl_consistent_cases.csv"), encoding="utf-8") as f:
        for x in csv.DictReader(f):
            vals[(x["scenario"], x["gen"], x["tier"], x["name"])] = x["value"]

    def g(k):
        v = vals[k]
        try:
            return float(v)
        except ValueError:
            return v

    rows = []
    for gen in gens:
        for t in tiers:
            for mt in RL_METRICS:
                c = g(("base", gen, t, mt))
                if on(rules, "R1_rl_capband"):
                    pts = [(g((s, gen, t, mt)), s) for s in comps]
                    lo, hi = lo_of(pts), hi_of(pts)
                    rows.append([1, "R1_rl_capband", gen, t, mt, c, lo[0], hi[0], "", "", lo[1], hi[1]])
                else:
                    rows.append([1, "R1_rl_capband", gen, t, mt, c, "", "", "", "", "", ""])
    return rows


def build(rules=None, out_path=OUT):
    rules = rules or read_rules()
    rows = rl_rows(rules) + chip_rows(rules)
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        for r in rows:
            w.writerow([r[0]] + [x if isinstance(x, str) else (repr(float(x)) if num(x) else x) for x in r[1:]])
    return rows


if __name__ == "__main__":
    rs = build()
    print(f"已寫入 {os.path.relpath(OUT, REPO)}：{len(rs)} 列")
