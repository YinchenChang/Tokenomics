"""借用效率基準的對照情境（data/cases/perf_nonnv_eta8.csv）。
python3 tools/stage1_eta8.py → data/results/perf_nonnv_eta8.csv

2026-12-12 改值（Andy 決定）起，perf_nonnv 的現行值已是「8 位元等價基準」（借自 GB300 的解碼效率乘 eta8_factor）。
本工具改成反向對照：把情境檔列出的開關（eta8_apply）設成情境檔寫的值，重算 low／base／high，
得到「若仍按 4 位元峰值比例借用」（＝改值前）的數字；value＝對照情境的值，value_current＝現行值。
倍數與它的成分不在本工具計算：直接讀 perf_nonnv 的算式結果（eta8_*），本工具不寫死任何參數。
"""
import csv
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

from calc import load  # noqa: E402

CASE = os.path.join(REPO, "data", "cases", "perf_nonnv_eta8.csv")
OUT = os.path.join(REPO, "data", "results", "perf_nonnv_eta8.csv")
OUT_NAMES = ["tok_gw_year", "tok_per_chip_s"]
NX_NAMES = ["nx_tok_gw_year_mid", "nx_tok_gw_year_lo", "nx_tok_gw_year_hi"]
META = ["eta8_factor", "eta8_peak_ratio", "eta8_meas_ratio", "eta8_tps_fp4", "eta8_tps_fp8"]


def build(out_path=OUT):
    nx = load("perf_nonnv", REPO)
    base = nx.compute()
    with open(CASE, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    out = [["scenario", "case", "name", "key", "tier", "value", "value_current"]]
    meta = [["", "", n, "", "", base[n][()], ""] for n in META]
    for scen in sorted({r["scenario"] for r in rows}):
        rs = [r for r in rows if r["scenario"] == scen]
        keys = set()
        for r in rs:
            assert r["mode"] == "set", r["mode"]
            keys.add(r["key"])
        for case in nx.CASES:
            ov = nx.case_overrides(case)[0]
            cur = nx.compute(overrides=ov)
            cur = {n: dict(cur[n]) for n in OUT_NAMES + NX_NAMES}
            ov2 = {n: dict(c) for n, c in ov.items()}
            for r in rs:
                cells = ov2.get(r["name"]) or {c: row["_value"] for c, row in nx.inputs[r["name"]]["cells"].items()}
                cells = dict(cells)
                cells[(r["key"],)] = float(r["value"])
                ov2[r["name"]] = cells
            alt = nx.compute(overrides=ov2)
            for n in OUT_NAMES + NX_NAMES:
                dims = nx.dims_of(n)
                ci, ti = dims.index("chip_x" if "chip_x" in dims else "nx_chip"), dims.index("tier")
                keep = keys if n in OUT_NAMES else {"Trn3", "Trn2"}
                for c, v in sorted(alt[n].items()):
                    if c[ci] in keep:
                        out.append([scen, case, n, c[ci], c[ti], v, cur[n][c]])
    nx.compute()
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(out[0])
        w.writerows(meta + out[1:])
    return out_path


if __name__ == "__main__":
    print(build())
