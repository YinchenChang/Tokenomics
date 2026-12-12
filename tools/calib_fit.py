"""校準台擬合：在對數空間用最小平方法估每種晶片的 η_d 與每層延遲。

用法：python3 tools/calib_fit.py        → 寫 data/results/calib_fit.csv

段 1B-2 版（取代段 1B-1 的段落；1B-1 的結果頁 docs/reports/20261212_校準台_結果.html 是當時的快照）：
- 擬合點＝B1z：InferenceX DeepSeek-R1 8K/1K FP8 的原始跑測點（P1-Z；全是 MTP 配置）。用哪些點由
  data/dims.csv 的 pt 鍵說明欄決定（以「擬合（B1z）」開頭者；H100 28.8 tok/s/user 那點標「排除於擬合」）。
  擬合只用「模型實際運作的互動度範圍」內的點：每用戶 tok/s ≤ fit_max_user_tps（calib_fit_settings.csv）；
  8 位元全部點的擬合並列在 fit_b1z_all、recommend8_all 作對照。
- 改前（section current）用凍結基線 tests/calc/baseline_v22_6/ 的 v22.6 校準值重算，與之後的寫回無關。
- MTP 草稿數：base＝perf.mtp_drafts 的值，另以 perf.mtp_drafts 的 low、high 各跑一次（只換 NVIDIA 點）。
- 建議值＝base 假設的擬合值；區間＝一致的參數對（見 fit_set 的說明），再以三次擬合中最大的對數均方根殘差 r 放寬。
- 段 1B-2 第三輪：GB300、GB200 直接在 4 位元（B1z4，R1 FP4 原始點；perf 實際用的精度與峰值）上擬合，
  寫回用 section recommend；8 位元的擬合（recommend8、recommend8_all）只作對照（H100 只有 8 位元）。
- 粗搜格點以 v22.6 基線值為中心，結果不依賴上一輪寫回。
- 樣本外驗證改在 calib_vp 模組（v22.6 Checks V 節的服務口徑驗證點），由 tools/calib_vp_eval.py 計算。
- TPU v7：T-A、T-B 兩點恰好解（粗校準）、T-F 擬合（下緣）；草稿數讀 tpu_mtp_drafts。
- 方法設定（格點範圍、SLO 不可達點的殘差）讀 data/inputs/calib_fit_settings.csv；本檔不寫死任何參數。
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

    def fit(self, bchip, pts, extra=None, center=None):
        cur = center or self.current(bchip)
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
        est = tuple(float(x) for x in np.exp(sol.x))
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


def fit_points(b, tag="擬合（B1z）"):
    """擬合點：dims.csv 的 pt 鍵說明欄以 tag 開頭者（B1z＝8 位元、B1z4＝4 位元）。"""
    with open(os.path.join(REPO, "data", "dims.csv"), encoding="utf-8") as f:
        notes = {r["key"]: r["note_zh"] for r in csv.DictReader(f) if r["dim"] == "pt"}
    return {p for p in b.pts if notes.get(p, "").startswith(tag)}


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

    fitset = fit_points(b)
    perf_in = b.m.ext["perf"].inputs
    perf_v = b.m.ext["perf"].values
    mtp = perf_in["mtp_drafts"]["cells"][()]
    mtp_cases = (("base", float(mtp["_value"])), ("low", float(mtp["low"])), ("high", float(mtp["high"])))

    # 1. 改前（v22.6 的 η_d、每層延遲：讀凍結基線 tests/calc/baseline_v22_6/；草稿數＝perf 現值）
    bl = load("perf", inputs_dir=os.path.join(REPO, "tests", "calc", "baseline_v22_6")).inputs
    ov0 = {n: {} for n in PARAMS}
    for p in b.pts:
        chip = b.meta[p].get("chip", "GB300")  # TPU 借 GB300（與校準台算式相同）
        for n in PARAMS:
            ov0[n][(p,)] = bl[n]["cells"][(chip,)]["_value"]
    v0 = b.m.compute(overrides=ov0)
    for bc in ("GB300", "GB200", "H100"):
        for pre in ("r1z", "r1fp4", "r1z4"):
            pts = b.points(bchip=bc, prefix=pre + "_")
            if pts:
                block("current", pre, bc, b.meta[pts[0]]["bset"], v0, pts, "改前（v22.6 的 η_d、每層延遲；草稿數＝perf 現值）")
    tp = b.points(bchip="TPUv7", prefix="q35fp8_")
    block("current", "q35fp8", "TPUv7", "q35_fp8", v0, tp, "改前（TPU 借 v22.6 的 GB300 值；無 MTP）")

    # 2. 擬合：三種草稿數假設。粗搜格點以 v22.6 基線值為中心（不依賴任何一輪寫回）。
    #    區間＝一致的參數對：low＝效率最低那個草稿數假設的（η ÷ e^r，延遲 × e^r）；
    #    high＝效率最高那個假設的（η × e^r，延遲 ÷ e^r）；r＝三次擬合中最大的對數均方根殘差。
    def center(bc):
        chip = b.meta[b.points(bchip=bc)[0]]["chip"]
        return tuple(bl[n]["cells"][(chip,)]["_value"] for n in PARAMS)

    def fit_set(SEC, REC, fitset, setnote, prefix, bset, chips):
        for bc in chips:
            all_pts = b.points(bchip=bc, prefix=prefix + "_")
            fpts = [p for p in all_pts if p in fitset]
            excl = [p for p in all_pts if p not in fitset]
            res = {}
            for case, d in mtp_cases:
                extra = {"mtp_drafts": {(p,): d for p in b.points(bchip=bc)}}
                est, vals, _ = b.fit(bc, fpts, extra, center=center(bc))
                grp = f"mtp={d:g}"
                note = f"{prefix} 原始點擬合（{setnote}）；草稿數 {d:g}（{case}）"
                emit(SEC, grp, bc, bset, "mtp_drafts", d, "tok", case)
                emit(SEC, grp, bc, bset, "eta_d_fit", est[0], "%", note)
                emit(SEC, grp, bc, bset, "layer_lat_us_fit", est[1], "µs", note)
                emit(SEC, grp, bc, bset, "eff_pf_fit", est[0] * vals["peak_pf"][(fpts[0],)], "PF/顆",
                     "有效算力＝η_d × 該資料集的計算峰值")
                block(SEC, grp + "（擬合內）", bc, bset, vals, fpts, note)
                if excl:
                    block(SEC, grp + "（排除點）", bc, bset, vals, excl, "未用於擬合的點（排除或超出運作範圍）：只看模型值")
                res[case] = (est, summarize(b, vals, fpts)["rms_log_resid"])
            w = math.exp(max(x[1] for x in res.values()))
            lo = min(res.values(), key=lambda x: x[0][0])[0]
            hi = max(res.values(), key=lambda x: x[0][0])[0]
            note = ("base＝草稿數 base 的擬合值；low＝效率最低的草稿數假設那一組（η ÷ e^r、延遲 × e^r）；"
                    "high＝效率最高那一組（η × e^r、延遲 ÷ e^r）；同一組假設的參數對，不混搭")
            emit(REC, prefix, bc, bset, "n_fit_points", len(fpts), "點")
            emit(REC, prefix, bc, bset, "resid_widen", w, "x", "e^(三次擬合中最大的對數均方根殘差)")
            for k, i, unit in (("eta_d", 0, "%"), ("layer_lat_us", 1, "µs")):
                emit(REC, prefix, bc, bset, f"{k}_base", res["base"][0][i], unit, note)
            emit(REC, prefix, bc, bset, "eta_d_low", lo[0] / w, "%", note)
            emit(REC, prefix, bc, bset, "layer_lat_us_lowpair", lo[1] * w, "µs", "與 eta_d_low 同一組的延遲")
            emit(REC, prefix, bc, bset, "eta_d_high", hi[0] * w, "%", note)
            emit(REC, prefix, bc, bset, "layer_lat_us_highpair", hi[1] / w, "µs", "與 eta_d_high 同一組的延遲")

    umax = b.set["fit_max_user_tps"]
    op = {p for p in fitset if b.base["slo_tps"][(p,)] <= umax}
    fit4 = fit_points(b, "擬合（B1z4）")
    op4 = {p for p in fit4 if b.base["slo_tps"][(p,)] <= umax}
    # 4 位元（perf 實際用的精度；寫回用）
    fit_set("fit_b1z4", "recommend", op4, f"4 位元、運作範圍內：每用戶 ≤ {umax:g} tok/s", "r1z4", "r1_fp4", ("GB300", "GB200"))
    # 8 位元（對照；H100 只有 8 位元）
    fit_set("fit_b1z", "recommend8", op, f"8 位元、運作範圍內：每用戶 ≤ {umax:g} tok/s", "r1z", "r1_fp8", ("GB300", "GB200", "H100"))
    fit_set("fit_b1z_all", "recommend8_all", fitset, "8 位元、全部點（對照）", "r1z", "r1_fp8", ("GB300", "GB200", "H100"))

    # 3. TPU（無 MTP；與段 1B-1 同法）
    def fit_tpu(group, pre, oos, note):
        pts = b.points(bchip="TPUv7", prefix=pre + "_")
        est, vals, _ = b.fit("TPUv7", pts, center=tuple(bl[n]["cells"][("GB300",)]["_value"] for n in PARAMS))
        emit("fit_tpu", group, "TPUv7", "q35_fp8", "eta_d_fit", est[0], "%", note)
        emit("fit_tpu", group, "TPUv7", "q35_fp8", "layer_lat_us_fit", est[1], "µs", note)
        emit("fit_tpu", group, "TPUv7", "q35_fp8", "eff_pf_fit", est[0] * vals["peak_pf"][(pts[0],)], "PF/顆", "有效算力＝η_d × FP8 峰值")
        block("fit_tpu", group + "（擬合內）", "TPUv7", "q35_fp8", vals, pts, note)
        op = b.points(bchip="TPUv7", prefix=oos + "_")
        block("fit_tpu", group + "→樣本外 " + oos, "TPUv7", "q35_fp8", vals, op, "用擬合參數預測、未參與擬合")

    fit_tpu("T-A＋T-B", "q35fp8", "q35fix", "兩點兩參數恰好解：粗校準，不是擬合")
    fit_tpu("T-F", "q35fix", "q35fp8", "測試夾具（非發布值）擬合：只當下緣")

    path = os.path.join(REPO, "data", "results", "calib_fit.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(H)
        w.writerows(rows)
    print(f"已寫入 {path}：{len(rows)} 列")


if __name__ == "__main__":
    main()
