"""N8 敏感度：借自 GB300 的解碼效率改按 8 位元等價基準（data/cases/perf_nonnv_eta8.csv）。
python3 tools/stage1_eta8.py → data/results/perf_nonnv_eta8.csv

只讀 data/ 的輸入與 calc 的結果，不寫死參數：倍數的每個成分（哪兩個峰值、哪幾個實測點）都寫在情境檔。
這是單一假設下的敏感度，不是建議值；不改 perf_nonnv 的任何輸入或結果。
"""
import csv
import math
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

from calc import load  # noqa: E402

CASE = os.path.join(REPO, "data", "cases", "perf_nonnv_eta8.csv")
OUT = os.path.join(REPO, "data", "results", "perf_nonnv_eta8.csv")
OUT_NAMES = ["tok_gw_year", "tok_per_chip_s"]
NX_NAMES = ["nx_tok_gw_year_mid", "nx_tok_gw_year_lo", "nx_tok_gw_year_hi"]


def _ref(models, text):
    """「模組.名稱[鍵]」→ 輸入或結果值。"""
    mod, rest = text.split(".", 1)
    name, key = rest.rstrip("]").split("[")
    m = models[mod]
    if name in m.inputs:
        return m.inputs[name]["cells"][(key,)]["_value"]
    return m.values[name][(key,)]


def factor(row, models):
    cv = models["calib_bench"].values
    p4 = row["fp4_pt"]
    x, y4 = cv["slo_tps"][(p4,)], cv["meas_tps"][(p4,)]
    a, b = row["fp8_pts"].split(";")
    xa, ya, xb, yb = cv["slo_tps"][(a,)], cv["meas_tps"][(a,)], cv["slo_tps"][(b,)], cv["meas_tps"][(b,)]
    y8 = math.exp(math.log(ya) + (x - xa) / (xb - xa) * (math.log(yb) - math.log(ya)))
    peak_ratio = _ref(models, row["peak_fp4"]) / _ref(models, row["peak_fp8"])
    return peak_ratio / (y4 / y8), peak_ratio, y4 / y8, y8


def build(out_path=OUT):
    nx = load("perf_nonnv", REPO)
    models = {"perf": load("perf", REPO), "calib_bench": load("calib_bench", REPO)}
    for m in models.values():
        m.compute()
    with open(CASE, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    out = [["scenario", "case", "name", "key", "tier", "value", "value_before"]]
    meta = []
    for scen in sorted({r["scenario"] for r in rows}):
        rs = [r for r in rows if r["scenario"] == scen]
        facs = {}
        for r in rs:
            assert r["mode"] == "scale_fp8_equiv", r["mode"]
            facs[(r["name"], r["key"])] = factor(r, models)
        for (n, k), (fv, pr, tr, y8) in facs.items():
            meta += [[scen, "", "factor", k, "", fv, ""], [scen, "", "peak_ratio", k, "", pr, ""],
                     [scen, "", "meas_ratio", k, "", tr, ""], [scen, "", "fp8_meas_interp", k, "", y8, ""]]
        for case in nx.CASES:
            ov = nx.case_overrides(case)[0]
            before = nx.compute(overrides=ov)
            before = {n: dict(before[n]) for n in OUT_NAMES + NX_NAMES}
            ov2 = {n: dict(c) for n, c in ov.items()}
            for (n, k), (fv, *_ ) in facs.items():
                cells = ov2.get(n) or {c: row["_value"] for c, row in nx.inputs[n]["cells"].items()}
                cells = dict(cells)
                cells[(k,)] = cells[(k,)] * fv
                ov2[n] = cells
            after = nx.compute(overrides=ov2)
            for n in OUT_NAMES + NX_NAMES:
                dims = nx.dims_of(n)
                ci, ti = dims.index("chip_x" if "chip_x" in dims else "nx_chip"), dims.index("tier")
                keep = {k for _, k in facs} if n in OUT_NAMES else {"Trn3", "Trn2"}
                for c, v in sorted(after[n].items()):
                    if c[ci] in keep:
                        out.append([scen, case, n, c[ci], c[ti], v, before[n][c]])
    nx.compute()
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(out[0])
        w.writerows(meta + out[1:])
    return out_path


if __name__ == "__main__":
    print(build())
