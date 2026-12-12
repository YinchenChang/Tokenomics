"""既有驗證點檢驗：三組校準參數在 v22.6 Checks V 節驗證點上的 模型÷實測，與寫回停損判定（段 1B-2 第三輪）。

用法：python3 tools/calib_vp_eval.py        → 寫 data/results/calib_vp_eval.csv

三組參數（calib_eta_d、calib_layer_lat_us；其他輸入一律用現行 perf）：
- old：v22.6 校準值（凍結基線 tests/calc/baseline_v22_6/）。
- fit8：8 位元、運作範圍內擬合（calib_fit.csv section recommend8）的 base；VR200 沿用 GB300。
- fit4：GB300、GB200 用 4 位元擬合（section recommend）的 base；VR200 沿用 GB300；H100 維持 v22.6（不改中心值）。
停損判定（chat 端寫定，規則與結果同一次提交；每顆晶片分開）：只把該晶片（GB300 連同沿用它的 VR200）換成 fit4，其餘維持 old，
(a) 4 位元範圍內殘差 ≤ 8 位元範圍內殘差的兩倍（倍數讀 calib_fit_settings.csv 的 stop_resid_ratio_max）；
(b) 該晶片計入的驗證點通過項數不少於 old，且（GB300）V4-Pro 兩錨點的 模型÷實測 落在其通過帶內。
H100 的 high：解「讓活頁簿的獨立 Hopper 點（V7、V15、V22）模型÷實測＝1 所需的 η_d」（每層延遲維持 v22.6），
以對數二分法在 [fit_grid_eta_lo, fit_grid_eta_hi] × v22.6 值內找；上限仍達不到者記「無解」。
本檔不寫死任何參數：設定讀 data/inputs/calib_fit_settings.csv。
"""
import csv
import math
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

from calc import load  # noqa: E402

PARAMS = ("calib_eta_d", "calib_layer_lat_us")
NV = ("H100", "GB200", "GB300", "VR200")
HOPPER_PTS = ("v7", "v15", "v22")


def fit_rows():
    with open(os.path.join(REPO, "data", "results", "calib_fit.csv"), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def rec(R, section, bchip, metric):
    for r in R:
        if r["section"] == section and r["bchip"] == bchip and r["metric"] == metric and r["pt"] == "":
            return float(r["value"])
    raise KeyError((section, bchip, metric))


def fitres(R, section, group, bchip, metric):
    for r in R:
        if (r["section"], r["group"], r["bchip"], r["metric"], r["pt"]) == (section, group, bchip, metric, ""):
            return float(r["value"])
    raise KeyError((section, group, bchip, metric))


class VP:
    def __init__(self):
        self.m = load("calib_vp")
        self.keys = self.m.dim_keys["vp"]
        self.chip = {k: self.m.dim_map[("vp", k)]["chip"] for k in self.keys}
        bl = load("perf", inputs_dir=os.path.join(REPO, "tests", "calc", "baseline_v22_6")).inputs
        self.old = {c: tuple(bl[n]["cells"][(c,)]["_value"] for n in PARAMS) for c in NV}
        s = load("calib_bench").inputs
        self.set = {k: s[k]["cells"][()]["_value"] for k in s if k.startswith(("fit_", "stop_"))}

    def run(self, params):
        """params＝{chip: (η_d, 每層延遲)} → calib_vp 的計算結果。"""
        ov = {n: {(k,): params[self.chip[k]][i] for k in self.keys} for i, n in enumerate(PARAMS)}
        return self.m.compute(overrides=ov)

    def inp(self, name, k):
        return self.m.inputs[name]["cells"][(k,)]["_value"]


def solve_eta(vp, key, lat):
    """二分法：η_d 使 key 點的 模型÷實測＝1（延遲固定）。回傳 η 或 None（上限仍達不到）。"""
    c = vp.chip[key]
    base = vp.old[c][0]
    lo, hi = base * vp.set["fit_grid_eta_lo"], base * vp.set["fit_grid_eta_hi"]

    def ratio(e):
        p = dict(vp.old)
        p[c] = (e, lat)
        return vp.run(p)["ratio"][(key,)]
    if ratio(hi) < 1 or ratio(lo) > 1:
        return None
    for _ in range(int(vp.set["fit_grid_n"]) * 2):
        mid = math.sqrt(lo * hi)
        if ratio(mid) < 1:
            lo = mid
        else:
            hi = mid
    return math.sqrt(lo * hi)


def main():
    R = fit_rows()
    vp = VP()
    fit8 = {c: (rec(R, "recommend8", c, "eta_d_base"), rec(R, "recommend8", c, "layer_lat_us_base")) for c in ("H100", "GB200", "GB300")}
    fit8["VR200"] = fit8["GB300"]
    fit4 = dict(vp.old)
    for c in ("GB200", "GB300"):
        fit4[c] = (rec(R, "recommend", c, "eta_d_base"), rec(R, "recommend", c, "layer_lat_us_base"))
    fit4["VR200"] = fit4["GB300"]
    sets = {"old": vp.old, "fit8": fit8, "fit4": fit4}
    rows = [["section", "set", "vp", "chip", "metric", "value", "note_zh"]]
    vals = {}
    for sname, params in sets.items():
        v = vp.run(params)
        vals[sname] = v
        for k in vp.keys:
            for metric in ("pred_tps", "ratio", "status"):
                x = v[metric][(k,)]
                rows.append(["point", sname, k, vp.chip[k], metric, x if isinstance(x, str) else repr(float(x)), ""])
        rows.append(["summary", sname, "", "", "n_pass", repr(float(v["n_pass"][()])), "計入的驗證點中通過的項數"])
        rows.append(["summary", sname, "", "", "n_count", repr(float(v["n_count"][()])), "計入的驗證點數"])
    # 停損判定（每顆晶片）
    for c, group in (("GB300", ("GB300", "VR200")), ("GB200", ("GB200",))):
        p = dict(vp.old)
        for g in group:
            p[g] = fit4[c]
        v = vp.run(p)
        pts = [k for k in vp.keys if vp.chip[k] in group and vp.inp("vp_count", k) > 0]
        n_new = sum(1 for k in pts if v["status"][(k,)] == "通過")
        n_old = sum(1 for k in pts if vals["old"]["status"][(k,)] == "通過")
        r4 = fitres(R, "fit_b1z4", "mtp=3（擬合內）", c, "rms_log_resid")
        r8 = fitres(R, "fit_b1z", "mtp=3（擬合內）", c, "rms_log_resid")
        ok_a = r4 <= vp.set["stop_resid_ratio_max"] * r8
        anchors = [k for k in pts if k.startswith("v4p_")]
        ok_anchor = all(vp.inp("vp_pass_lo", k) <= v["ratio"][(k,)] <= vp.inp("vp_pass_hi", k) for k in anchors)
        ok_b = n_new >= n_old and ok_anchor
        for metric, x, note in (
                ("resid4", r4, "4 位元範圍內擬合殘差（草稿 3）"), ("resid8", r8, "8 位元範圍內擬合殘差（草稿 3）"),
                ("rule_a", float(ok_a), "(a) 4 位元殘差 ≤ 倍數 × 8 位元殘差"),
                ("n_pass_old", float(n_old), "該晶片計入點：舊參數通過項數"), ("n_pass_fit4", float(n_new), "該晶片計入點：只換該晶片為 4 位元擬合後的通過項數"),
                ("n_points", float(len(pts)), "該晶片計入點數（GB300 含沿用它的 VR200 點）"),
                ("anchors_ok", float(ok_anchor), "V4-Pro 兩錨點在通過帶內（GB200 無錨點，記 1）"),
                ("rule_b", float(ok_b), "(b) 通過項數不少於舊參數且錨點在帶內"),
                ("write_back", float(ok_a and ok_b), "1＝寫回 4 位元擬合；0＝維持 v22.6 中心值")):
            rows.append(["stop_rule", "fit4", "", c, metric, repr(float(x)), note])
        for k in anchors:
            rows.append(["stop_rule", "fit4", k, c, "anchor_ratio", repr(float(v["ratio"][(k,)])), "錨點 模型÷實測（只換該晶片）"])
    # H100 的 high：獨立 Hopper 點所需 η_d
    lat = vp.old["H100"][1]
    for k in HOPPER_PTS:
        e = solve_eta(vp, k, lat)
        rows.append(["h100_high", "old", k, "H100", "eta_needed", "無解" if e is None else repr(float(e)),
                     "讓該點模型÷實測＝1 所需的 η_d（每層延遲維持 v22.6）；無解＝η_d 到粗搜上限仍達不到（非算力項下限）"])
    path = os.path.join(REPO, "data", "results", "calib_vp_eval.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        csv.writer(f, lineterminator="\n").writerows(rows)
    print(f"已寫入 {path}：{len(rows) - 1} 列")


if __name__ == "__main__":
    main()
