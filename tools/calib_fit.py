"""校準台擬合：在對數空間用最小平方法估每種晶片的 η_d 與每層延遲（工作單段 1B-1 B.5）。

用法：python3 tools/calib_fit.py        → 寫 data/results/calib_fit.csv

做法（所有數字都從 data/ 讀，本檔不寫死任何參數）：
- 模型＝calib_bench 模組（沿用 perf 的解碼／prefill 算式）；只替換 calib_eta_d、calib_layer_lat_us 兩列中
  該晶片的格（compute(overrides)），其餘輸入不動。
- 殘差＝log(模型÷實測)；SLO 不可達的點以 fit_floor_ratio 計（data/inputs/calib_fit_settings.csv）。
- 先在對數格點粗搜（範圍與格數見設定檔），再以 scipy least_squares 細修。
- 每晶片彙總：可達點的模型÷實測幾何平均、幾何離散度、是否隨互動度單調。
- 擬合組：B1（R1 FP8）主擬合 → 樣本外預測 B2（R1 FP4）、B3（Qwen3.5 FP8）；
  B2、B3 各自擬合（只作區間參考）；TPU v7：T-A、T-B 兩點恰好解（粗校準）、T-F 擬合（下緣）；
  MTP 敏感度：mtp_drafts 改為其區間上緣再做一次 B1 擬合。
"""
import csv
import math
import os
import sys

import numpy as np
from scipy.optimize import least_squares

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

from calc import load  # noqa: E402

PARAMS = ("calib_eta_d", "calib_layer_lat_us")


class Bench:
    def __init__(self):
        self.m = load("calib_bench")
        self.base = self.m.compute()
        s = self.m.inputs
        self.set = {k: s[k]["cells"][()]["_value"] for k in s if k.startswith("fit_")}
        self.pts = self.m.dim_keys["pt"]
        self.meta = {p: self.m.dim_map[("pt", p)] for p in self.pts}

    def points(self, bchip=None, bset=None, prefix=None):
        out = []
        for p in self.pts:
            mp = self.meta[p]
            if bchip and mp["bchip"] != bchip:
                continue
            if bset and mp["bset"] != bset:
                continue
            if prefix and not p.startswith(prefix):
                continue
            out.append(p)
        return out

    def current(self, bchip):
        p = self.points(bchip=bchip)[0]
        return tuple(self.base[n][(p,)] for n in PARAMS)

    def run(self, bchip, params, extra=None):
        ov = dict(extra or {})
        for n, v in zip(PARAMS, params):
            ov[n] = {(p,): float(v) for p in self.points(bchip=bchip)}
        return self.m.compute(overrides=ov)

    def resid(self, vals, pts):
        floor = self.set["fit_floor_ratio"]
        r = []
        for p in pts:
            pred, meas = vals["pred_tps"][(p,)], vals["meas_tps"][(p,)]
            r.append(math.log(max(pred / meas, floor)))
        return np.array(r)

    def fit(self, bchip, pts, extra=None):
        cur = self.current(bchip)
        n = int(self.set["fit_grid_n"])
        ge = np.geomspace(cur[0] * self.set["fit_grid_eta_lo"], cur[0] * self.set["fit_grid_eta_hi"], n)
        gl = np.geomspace(cur[1] * self.set["fit_grid_lat_lo"], cur[1] * self.set["fit_grid_lat_hi"], n)
        best = None
        for e in ge:
            for la in gl:
                s = float(np.sum(self.resid(self.run(bchip, (e, la), extra), pts) ** 2))
                if best is None or s < best[0]:
                    best = (s, e, la)
        x0 = np.log([best[1], best[2]])
        sol = least_squares(lambda x: self.resid(self.run(bchip, np.exp(x), extra), pts), x0)
        est = tuple(np.exp(sol.x))
        vals = self.run(bchip, est, extra)
        return est, vals, self.resid(vals, pts)


def spearman_sign(xs, ys):
    """回傳 +1（隨互動度單調上升）、-1（單調下降）、0（不單調）。"""
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    d = [ys[order[i + 1]] - ys[order[i]] for i in range(len(order) - 1)]
    if d and all(x > 0 for x in d):
        return 1
    if d and all(x < 0 for x in d):
        return -1
    return 0


def summarize(b, vals, pts):
    floor = b.set["fit_floor_ratio"]
    ok = [p for p in pts if vals["pred_tps"][(p,)] > 0]
    out = {"n_points": len(pts), "n_reachable": len(ok)}
    if ok:
        lr = [math.log(vals["ratio"][(p,)]) for p in ok]
        out["gmean_ratio"] = math.exp(sum(lr) / len(lr))
        mu = sum(lr) / len(lr)
        out["gsd_ratio"] = math.exp(math.sqrt(sum((x - mu) ** 2 for x in lr) / len(lr)))
        out["monotonic_vs_interactivity"] = spearman_sign(
            [vals["slo_tps"][(p,)] for p in ok], [vals["ratio"][(p,)] for p in ok])
    rr = [math.log(max(vals["pred_tps"][(p,)] / vals["meas_tps"][(p,)], floor)) for p in pts]
    out["rms_log_resid"] = math.sqrt(sum(x * x for x in rr) / len(rr))
    out["max_abs_log_resid"] = max(abs(x) for x in rr)
    return out


def main():
    b = Bench()
    rows = []
    H = ["section", "group", "bchip", "bset", "pt", "metric", "value", "unit", "note_zh"]

    def emit(section, group, bchip, bset, metric, value, unit="", note="", pt=""):
        rows.append([section, group, bchip, bset, pt, metric, repr(float(value)) if not isinstance(value, str) else value, unit, note])

    def block(section, group, bchip, bset, vals, pts, note):
        for k, v in summarize(b, vals, pts).items():
            unit = {"gmean_ratio": "x", "gsd_ratio": "x", "rms_log_resid": "ln", "max_abs_log_resid": "ln"}.get(k, "")
            emit(section, group, bchip, bset, k, v, unit, note)
        for p in pts:
            emit(section, group, bchip, bset, "pred_tps", vals["pred_tps"][(p,)], "tok/s/顆", note, p)
            emit(section, group, bchip, bset, "ratio", vals["ratio"][(p,)], "x", vals["bench_binding"][(p,)], p)

    # 1. 現值彙總
    for bc in ("GB300", "GB200", "H100", "TPUv7"):
        for bs, pre in (("r1_fp8", "r1fp8"), ("r1_fp4", "r1fp4"), ("q35_fp8", "q35fp8"), ("q35_fp8", "q35fix")):
            pts = b.points(bchip=bc, prefix=pre + "_")
            if pts:
                block("current", pre, bc, bs, b.base, pts, "現值（perf 的 η_d、每層延遲；TPU 借 GB300）")

    def fit_block(section, group, bc, fit_pts, oos, extra=None, note=""):
        est, vals, res = b.fit(bc, fit_pts, extra)
        cur = b.current(bc)
        emit(section, group, bc, "", "eta_d_fit", est[0], "%", note)
        emit(section, group, bc, "", "layer_lat_us_fit", est[1], "µs", note)
        emit(section, group, bc, "", "eta_d_current", cur[0], "%", "")
        emit(section, group, bc, "", "layer_lat_us_current", cur[1], "µs", "")
        block(section, group + "（擬合內）", bc, b.meta[fit_pts[0]]["bset"], vals, fit_pts, note)
        for pre in oos:
            pts = b.points(bchip=bc, prefix=pre + "_")
            if pts:
                block(section, group + "→樣本外 " + pre, bc, b.meta[pts[0]]["bset"], vals, pts, "用擬合參數預測、未參與擬合")
        return est

    # 2. B1 主擬合與樣本外
    for bc in ("GB300", "GB200", "H100"):
        fit_block("fit_b1", "r1fp8", bc, b.points(bchip=bc, prefix="r1fp8_"), ("r1fp4", "q35fp8"),
                  note="B1（R1 FP8）擬合；MTP＝0")
    # 3. 各資料集自身擬合（區間參考）
    for bc, pre in (("GB300", "r1fp4"), ("GB200", "r1fp4"), ("GB300", "q35fp8"), ("H100", "q35fp8")):
        fit_block("fit_own", pre, bc, b.points(bchip=bc, prefix=pre + "_"), (), note=f"{pre} 自身擬合（只作區間參考）")
    # 4. TPU
    fit_block("fit_tpu", "T-A＋T-B", "TPUv7", b.points(bchip="TPUv7", prefix="q35fp8_"), ("q35fix",),
              note="兩點兩參數恰好解：粗校準，不是擬合")
    fit_block("fit_tpu", "T-F", "TPUv7", b.points(bchip="TPUv7", prefix="q35fix_"), ("q35fp8",),
              note="測試夾具（非發布值）擬合：只當下緣")
    # 5. MTP 敏感度
    mtp_hi = float(b.m.inputs["mtp_drafts"]["cells"][()]["high"])
    for bc in ("GB300", "GB200", "H100"):
        fit_block("fit_b1_mtp", "r1fp8", bc, b.points(bchip=bc, prefix="r1fp8_"), ("r1fp4", "q35fp8"),
                  extra={"mtp_drafts": {(): mtp_hi}}, note=f"MTP 敏感度：mtp_drafts＝{mtp_hi:g}（區間上緣）")

    path = os.path.join(REPO, "data", "results", "calib_fit.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(H)
        w.writerows(rows)
    print(f"已寫入 {path}：{len(rows)} 列")


if __name__ == "__main__":
    main()
