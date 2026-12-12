"""校準台擬合：在對數空間用最小平方法估每種晶片的 η_d 與每層延遲。

用法：python3 tools/calib_fit.py        → 寫 data/results/calib_fit.csv

段 1B-2 版（取代段 1B-1 的段落；1B-1 的結果頁 docs/reports/20261212_校準台_結果.html 是當時的快照）：
- 擬合點＝B1z：InferenceX DeepSeek-R1 8K/1K FP8 的原始跑測點（P1-Z；全是 MTP 配置）。用哪些點由
  data/dims.csv 的 pt 鍵說明欄決定（以「擬合（B1z）」開頭者；H100 28.8 tok/s/user 那點標「排除於擬合」）。
  寫回用的擬合（section fit_b1z、recommend）只用「模型實際運作的互動度範圍」內的點：每用戶 tok/s ≤
  fit_max_user_tps（calib_fit_settings.csv）；全部點的擬合並列在 fit_b1z_all、recommend_all 作對照。
- 改前（section current）用凍結基線 tests/calc/baseline_v22_6/ 的 v22.6 校準值重算，與之後的寫回無關。
- MTP 草稿數：base＝perf.mtp_drafts 的值，另以 perf.mtp_drafts 的 low、high 各跑一次（只換 NVIDIA 點）。
- 建議值＝base 假設的擬合值；區間＝三種假設擬合值的包絡，再以三次擬合中最大的對數均方根殘差 r
  向外放寬：low＝包絡下緣 ÷ e^r，high＝包絡上緣 × e^r。
- 樣本外：B2（R1 FP4，不參與擬合）。η_d 跨精度有兩種讀法，兩種都報：
  「同比例」（FP4 用同一個 η_d 乘 NVFP4 峰值；校準台預設）與「同有效算力」（η_d × FP8 峰值 ÷ NVFP4 峰值）。
- perf 口徑：perf 的峰值是 NVFP4（GB200、GB300）與 FP8（H100），寫回值依「同有效算力」與「同比例」各列一欄，
  由寫回步驟依工作單選用。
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


def fit_points(b):
    """B1z 擬合點：dims.csv 的 pt 鍵說明欄以「擬合（B1z）」開頭者。"""
    with open(os.path.join(REPO, "data", "dims.csv"), encoding="utf-8") as f:
        notes = {r["key"]: r["note_zh"] for r in csv.DictReader(f) if r["dim"] == "pt"}
    return {p for p in b.pts if notes.get(p, "").startswith("擬合（B1z）")}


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
        for pre in ("r1z", "r1fp4"):
            pts = b.points(bchip=bc, prefix=pre + "_")
            if pts:
                block("current", pre, bc, b.meta[pts[0]]["bset"], v0, pts, "改前（v22.6 的 η_d、每層延遲；草稿數＝perf 現值）")
    tp = b.points(bchip="TPUv7", prefix="q35fp8_")
    block("current", "q35fp8", "TPUv7", "q35_fp8", v0, tp, "改前（TPU 借 v22.6 的 GB300 值；無 MTP）")

    # 2. B1z 擬合：三種草稿數假設；兩組點：運作範圍內（寫回用）與全部點（對照）
    def fit_set(SEC, REC, fitset, setnote):
      for bc in ("GB300", "GB200", "H100"):
          all_pts = b.points(bchip=bc, prefix="r1z_")
          fpts = [p for p in all_pts if p in fitset]
          excl = [p for p in all_pts if p not in fitset]
          fp4 = b.points(bchip=bc, prefix="r1fp4_")
          cur = b.current(bc)
          emit(SEC, "現值", bc, "r1_fp8", "eta_d_current", cur[0], "%")
          emit(SEC, "現值", bc, "r1_fp8", "layer_lat_us_current", cur[1], "µs")
          res = {}
          for case, d in mtp_cases:
              extra = {"mtp_drafts": {(p,): d for p in b.points(bchip=bc)}}
              est, vals, r = b.fit(bc, fpts, extra)
              grp = f"mtp={d:g}"
              note = f"B1z 原始點擬合（{setnote}）；草稿數 {d:g}（{case}）"
              emit(SEC, grp, bc, "r1_fp8", "mtp_drafts", d, "tok", case)
              emit(SEC, grp, bc, "r1_fp8", "eta_d_fit", est[0], "%", note)
              emit(SEC, grp, bc, "r1_fp8", "layer_lat_us_fit", est[1], "µs", note)
              emit(SEC, grp, bc, "r1_fp8", "eff_pf_fit", est[0] * vals["peak_pf"][(fpts[0],)], "PF/顆",
                   "有效算力＝η_d × FP8 峰值")
              block(SEC, grp + "（擬合內）", bc, "r1_fp8", vals, fpts, note)
              if excl:
                  block(SEC, grp + "（排除點）", bc, "r1_fp8", vals, excl, "未用於擬合的點（排除或超出運作範圍）：只看模型值")
              if fp4:
                  block(SEC, grp + "→樣本外 r1fp4 同比例", bc, "r1_fp4", vals, fp4,
                        "用擬合 η_d（同一比例）× NVFP4 峰值預測 B2；未參與擬合")
                  ov = dict(extra)
                  ov["calib_eta_d"] = {(p,): est[0] for p in b.points(bchip=bc)}
                  ov["calib_layer_lat_us"] = {(p,): est[1] for p in b.points(bchip=bc)}
                  for p in fp4:
                      ov["calib_eta_d"][(p,)] = est[0] * vals["peak_pf"][(fpts[0],)] / vals["peak_pf"][(p,)]
                  v2 = b.m.compute(overrides=ov)
                  block(SEC, grp + "→樣本外 r1fp4 同有效算力", bc, "r1_fp4", v2, fp4,
                        "用擬合有效算力（η_d × FP8 峰值）÷ NVFP4 峰值預測 B2；未參與擬合")
              res[case] = (est, summarize(b, vals, fpts)["rms_log_resid"], vals["peak_pf"][(fpts[0],)])
          # 建議值與區間
          r = max(x[1] for x in res.values())
          w = math.exp(r)
          pk_fp8 = res["base"][2]
          pk_perf = perf_v["peak_pf"][(bc,)]
          etas = [x[0][0] for x in res.values()]
          lats = [x[0][1] for x in res.values()]
          rec = {"eta_d": (res["base"][0][0], min(etas) / w, max(etas) * w),
                 "layer_lat_us": (res["base"][0][1], min(lats) / w, max(lats) * w)}
          note = "base＝草稿數 base 的擬合值；low／high＝三種草稿數假設的包絡 ÷／× e^(最大對數均方根殘差)"
          emit(REC, "B1z", bc, "r1_fp8", "n_fit_points", len(fpts), "點")
          emit(REC, "B1z", bc, "r1_fp8", "resid_widen", w, "x", "e^(三次擬合中最大的對數均方根殘差)")
          for k, (bv, lo, hi) in rec.items():
              unit = "%" if k == "eta_d" else "µs"
              for lab, x in (("base", bv), ("low", lo), ("high", hi)):
                  emit(REC, "B1z", bc, "r1_fp8", f"{k}_fp8_{lab}", x, unit, note)
          for lab, x in (("base", rec["eta_d"][0]), ("low", rec["eta_d"][1]), ("high", rec["eta_d"][2])):
              emit(REC, "B1z", bc, "r1_fp8", f"perf_eta_d_same_eff_{lab}", x * pk_fp8 / pk_perf, "%",
                   f"perf 口徑（同有效算力）：η_d × FP8 峰值 {pk_fp8:g} ÷ perf 峰值 {pk_perf:g}")
              emit(REC, "B1z", bc, "r1_fp8", f"perf_eta_d_same_frac_{lab}", x, "%",
                   "perf 口徑（同比例）：η_d 直接沿用")

    umax = b.set["fit_max_user_tps"]
    op = {p for p in fitset if b.base["slo_tps"][(p,)] <= umax}
    fit_set("fit_b1z", "recommend", op, f"運作範圍內：每用戶 ≤ {umax:g} tok/s")
    fit_set("fit_b1z_all", "recommend_all", fitset, "全部點（對照）")

    # 3. TPU（無 MTP；與段 1B-1 同法）
    def fit_tpu(group, pre, oos, note):
        pts = b.points(bchip="TPUv7", prefix=pre + "_")
        est, vals, _ = b.fit("TPUv7", pts)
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
