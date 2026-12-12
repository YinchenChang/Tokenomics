"""rl_compute、rl_validate、rl_engine_check 的區間結果與敏感度；非 NVIDIA 晶片的 rollout 工作量（段 3A，第二輪）。

用計算器的覆寫重算 Model.compute(overrides)（規格 v0.2 第 6 節），不寫任何輸入檔：
  1. 同向區間（工作單步驟 4）：形狀與等待輸入全部取 low／base／high；
  2. 兩層區間（第二輪補充第 6 點）：「只動效率」＝解碼效率（perf.csv 的 low／high，延遲成對）、trainer 利用率三項，
     每項各取使 rollout÷trainer（占用）最小／最大的一端；「效率加等待」＝再加等待（改值 2026-12-12 起：trainer 等資料、
     rollout 等待合計兩項）；「加步長」＝再加允許步長；「加併發上限」＝再加每顆同時軌跡上限；
  3. 情境：trainer 效率取 Olmo 3 隱含的 FP8 口徑值（另列保留世代倍數）；rollout 時間依同精度的低互動度實測點縮放
     （rl_engine_check；精度不同的點另列僅供參考）；VR200 不乘批次口徑倍數（及其再縮放）；
     rollout 相對 trainer 的每秒運算量比與 Olmo 3 在 H100 上一樣（只有一條類比路徑）；
  4. 一次一項敏感度；5. 驗證點敏感度（Verified 輸入不動）；6. 批次引擎檢驗點的效率區間；
  7. 非 NVIDIA 晶片（perf_nonnv 的互動服務引擎，改用強化學習長度與速度下限）。
所有數值都從輸入表讀；本檔不寫參數。
輸出：data/results/rl_compute_cases.csv、rl_compute_sens.csv、rl_validate_sens.csv、rl_validate_cases.csv、rl_engine_check_cases.csv、rl_nonnv.csv
用法：python3 tools/rl_cases.py
"""
import csv
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

from calc import load  # noqa: E402
from calc.model import parse_tag  # noqa: E402

OUT = os.path.join(REPO, "data", "results")

SHAPE = [("tasks", "training", "rl_tasks"), ("group", "training", "grpo_group"),
         ("isl", "training", "rollout_ref_isl"), ("osl", "training", "rollout_ref_osl"),
         ("epochs", "training", "rl_epochs"), ("turns", "rl_inputs", "rl_turns"),
         ("prefix_shared", "rl_inputs", "rl_prefix_shared"), ("step_s", "rl_inputs", "rl_step_s")]
# 改值 2026-12-12（強化學習占用比一致做法）：rollout 等待合計改由 rl_wait_roll_total 輸入（三個分項只供對照、不進占用），
# 所以等待只動 trainer 等資料與 rollout 等待合計兩項；併發上限（rl_conc_cap）另列一層
WAITS = [("wait_trainer", "rl_inputs", "rl_wait_trainer_data"), ("wait_roll_total", "rl_inputs", "rl_wait_roll_total")]
CAP = [("conc_cap", "rl_inputs", "rl_conc_cap")]
TRAINER_EFF = [("rl_trainer_mfu_coef", "training", "rl_trainer_mfu_coef"), ("goodput", "training", "goodput")]
SWITCHES = [("ref_fwd", "training", "ref_model_fwd"), ("value_fwd", "rl_inputs", "rl_value_fwd"),
            ("grad_passes", "rl_inputs", "rl_grad_passes")]
ETA = "eta_pair"      # 解碼效率與每層延遲成對（data/cases/perf.csv：悲觀取 low 欄、樂觀取 high 欄）
MFU = "mfu_pre"       # mfu_pre（gen）以 training.mfu_pre_base 的 low／base、high／base 比例縮放
METRICS = ["ratio_occ", "ratio_eff", "ratio_flops", "roll_eff_s", "roll_occ_s", "trainer_side_eff_s", "trainer_occ_s",
           "roll_eff_gpuh", "roll_occ_gpuh", "trainer_eff_gpuh", "trainer_occ_gpuh", "rl_occ_gpuh", "rl_eff_gpuh",
           "rl_occ_gw_yr", "roll_occ_gw_yr", "trainer_occ_gw_yr", "roll_util_occ", "roll_util_occ_fp8", "trainer_util_occ",
           "f_flops", "f_speed", "f_wait", "roll_in_fresh_t", "roll_in_cached_t", "roll_out_t", "samples_total",
           "roll_borrowable_gpuh", "batch", "user_tps", "slo_tps", "binding", "gpu_s_per_m_decode", "gpu_s_per_m_prefill", "eta_d"]
SENS_METRICS = ["ratio_occ", "ratio_eff", "rl_occ_gpuh", "roll_occ_gpuh", "trainer_occ_gpuh"]
VAL_METRICS = ["r_total", "r_roll", "r_trainer", "pred_roll_eff_gpuh", "pred_trainer_eff_gpuh", "pred_ratio_eff",
               "implied_roll_wait", "need_trainer_util", "f_speed_act_min", "f_speed_act_max", "act_ratio_eff_min", "act_ratio_eff_max"]
VAL_CASE_METRICS = ["peak_pf", "train_peak_pf", "r_roll", "r_trainer", "r_total", "pred_roll_eff_gpuh", "pred_total_eff_gpuh",
                    "pred_ratio_eff", "f_speed_model", "f_speed_act_min", "f_speed_act_max", "act_ratio_eff_min", "act_ratio_eff_max"]


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def fmt(x):
    return x if isinstance(x, str) else repr(float(x))


def end_value(row, end):
    t = (row[end] or "").strip()
    return float(t) if t else row["_value"]


def merged(*ovs):
    out = {}
    for ov in ovs:
        for n, cells in ov.items():
            out.setdefault(n, {}).update(cells)
    return out


def perf_inputs(m):
    """找到 perf 模組（data/inputs/perf.csv：calib_eta_d、calib_layer_lat_us 的中心與區間）。"""
    stack = [m]
    while stack:
        x = stack.pop()
        if x.module == "perf":
            return x.inputs
        stack += list(x.ext.values())
    raise KeyError("perf")


class RC:
    """rl_compute 的覆寫工具。"""

    def __init__(self):
        self.m = load("rl_compute", REPO)
        self.base = self.m.compute()
        self.pb = self.m.ext["perf_batch"].values
        self.pi = perf_inputs(self.m)
        self.mfu_base = dict(self.base["mfu_pre"])
        self._tfix = {}

    def alias(self, specs, end):
        ov = {}
        for alias, mod, name in specs:
            ent = self.m.ext[mod].inputs[name]
            ov[alias] = {c: end_value(row, end) for c, row in ent["cells"].items()}
        return ov

    def eta(self, end):
        eta, lat = {}, {}
        for (g,), _ in self.pb["eta_d"].items():
            chip = self.m.dim_map.get(("gen", g), {}).get("chip")
            if not chip or (chip,) not in self.pi["calib_eta_d"]["cells"]:
                continue
            e = end_value(self.pi["calib_eta_d"]["cells"][(chip,)], end)
            la = end_value(self.pi["calib_layer_lat_us"]["cells"][(chip,)], end)
            eta[(g,)] = e * self.pb["h_etad"][()] * self.pb["prod_derate"][()] * self.pb["pbc_cal_batch_eta_d"][(g,)]
            lat[(g,)] = la * self.pb["h_tl"][()] / self.pb["prod_derate"][()]
        # 每層延遲成對（核對 P13-V N2 修正）：rl_compute 沒有 layer_lat_us 這個名稱（它讀 perf_batch.t_fixed_ms），
        # 舊寫法回傳 {"layer_lat_us": …} 會被計算器靜靜略過。改為：以延遲端點重算 perf_batch，取它的 t_fixed_ms
        # （權重讀取＋逐層延遲，與長度無關）覆寫 rl_compute 的 t_fixed_ms；算完把 perf_batch 還原成中心。
        if end not in self._tfix:
            pbm = self.m.ext["perf_batch"]
            pv = pbm.compute({"layer_lat_us": lat})
            pdims = pbm.dims_of("t_fixed_ms")
            rdims = self.m.dims_of("t_fixed_ms")
            tf = {}
            for c, x in pv["t_fixed_ms"].items():
                d = dict(zip(pdims, c))
                tf[tuple(d[k] for k in rdims)] = x
            pbm.compute()
            self.pb = pbm.values
            self._tfix[end] = tf
        return {"eta_d": eta, "t_fixed_ms": dict(self._tfix[end])}

    def mfu(self, end):
        row = self.m.ext["training"].inputs["mfu_pre_base"]["cells"][()]
        k = end_value(row, end) / row["_value"]
        return {"mfu_pre": {c: v * k for c, v in self.mfu_base.items()}}

    def one(self, key, end):
        if key == ETA:
            return self.eta(end)
        if key == MFU:
            return self.mfu(end)
        spec = [s for s in SHAPE + WAITS + CAP + TRAINER_EFF + SWITCHES if s[0] == key][0]
        return self.alias([spec], end)

    def run(self, ov):
        check_names(self.m, ov)
        return self.m.compute(ov)


def checked(m, ov):
    check_names(m, ov)
    return m.compute(ov)


def check_names(m, ov):
    """覆寫的名稱必須是模組裡有的名稱（核對 P13-V N2：計算器對不存在的名稱會靜靜略過；只在工具層檢查，不改 calc/）。"""
    bad = [n for n in ov if n not in m.formulas and n not in m.inputs]
    if bad:
        raise KeyError(f"{m.module} 沒有這些名稱，覆寫不會生效：{bad}")


def rows_for(m, vals, case, metrics):
    out = []
    for n in metrics:
        dims = m.dims_of(n)
        for c, v in vals[n].items():
            d = dict(zip(dims, c))
            out.append({"case": case, "gen": d.get("gen", ""), "tier": d.get("tier", ""), "name": n, "value": fmt(v)})
    return out


def envelope(rc, keys, case_prefix, dirs, extra=None):
    """逐格（gen × tier）各取使 ratio_occ 最小／最大的一端。"""
    rows = []
    rdims = rc.m.dims_of("ratio_occ")
    for which in ("min", "max"):
        vals = {n: {} for n in METRICS}
        for c, bx in rc.base["ratio_occ"].items():
            if not num(bx):
                continue
            ov = dict(extra or {})
            for k in keys:
                lo, hi = dirs[(k, "low")][c], dirs[(k, "high")][c]
                if not (num(lo) and num(hi)):
                    continue
                end = ("low" if lo < hi else "high") if which == "min" else ("high" if lo < hi else "low")
                ov = merged(ov, rc.one(k, end))
            v = rc.run(ov)
            cd = dict(zip(rdims, c))
            for n in METRICS:
                key = tuple(cd[d] for d in rc.m.dims_of(n))
                vals[n][key] = v[n][key]
        for n in METRICS:
            dims = rc.m.dims_of(n)
            for key, x in vals[n].items():
                d = dict(zip(dims, key))
                rows.append({"case": f"{case_prefix}_{which}", "gen": d.get("gen", ""), "tier": d.get("tier", ""), "name": n, "value": fmt(x)})
    return rows


def main():
    rc = RC()
    m = rc.m
    b = rc.base
    case_rows = rows_for(m, b, "base", METRICS)
    for end in ("low", "high"):
        case_rows += rows_for(m, rc.run(rc.alias(SHAPE + WAITS, end)), end, METRICS)
        case_rows += rows_for(m, rc.run(rc.eta(end)), f"eta_{end}", METRICS)
    keys_eff = [ETA, MFU] + [s[0] for s in TRAINER_EFF]
    keys_wait = [s[0] for s in WAITS]
    keys_cap = [s[0] for s in CAP]
    all_keys = keys_eff + keys_wait + [s[0] for s in SHAPE] + [s[0] for s in SWITCHES] + keys_cap
    dirs, sens_rows = {}, []
    for k in all_keys:
        for end in ("low", "high"):
            v = rc.run(rc.one(k, end))
            dirs[(k, end)] = dict(v["ratio_occ"])
            for n in SENS_METRICS:
                dims = m.dims_of(n)
                for c, x in v[n].items():
                    d = dict(zip(dims, c))
                    sens_rows.append({"input": k, "end": end, "gen": d.get("gen", ""), "tier": d.get("tier", ""), "name": n,
                                      "value": fmt(x), "base": fmt(b[n][c])})
    case_rows += envelope(rc, keys_eff, "eff", dirs)
    case_rows += envelope(rc, keys_eff + keys_wait, "effwait", dirs)
    # 改值 2026-12-12：效率加等待再加步長、再加併發上限（各層區間）
    case_rows += envelope(rc, keys_eff + keys_wait + ["step_s"], "effwaitstep", dirs)
    case_rows += envelope(rc, keys_eff + keys_wait + ["step_s"] + keys_cap, "effwaitstepcap", dirs)

    # 效率端點再加形狀端點（段 3A 修正 A3）：步長、輸出長度、輸入長度只作用在 rollout，單獨動時變化大
    for tag, extra in (("effstep", ["step_s"]), ("effosl_isl", ["osl", "isl"]), ("effstep_osl_isl", ["step_s", "osl", "isl"])):
        case_rows += envelope(rc, keys_eff + extra, tag, dirs)

    # 情境：trainer 的「訓練利用率 × 有效時間」取 Olmo 3（H100）隱含的 FP8 口徑值（rl_validate.need_trainer_util，V1）
    mv = load("rl_validate", REPO)
    vb = mv.compute()
    need = vb["need_trainer_util"][("olmo3_32b",)]
    gp = b["goodput"][()]
    case_rows += rows_for(m, rc.run({"trainer_util": {c: need / gp for c in b["trainer_util"]}}), "olmo3_trainer_eff", METRICS)
    # 同上，但保留世代倍數（mfu_pre 各世代 ÷ Olmo 所在世代；VR200 為 0.9）
    og = mv.dim_map[("rlv", "olmo3_32b")]["gen"]
    gmult = {c: rc.mfu_base[c] / rc.mfu_base[(og,)] for c in b["trainer_util"]}
    case_rows += rows_for(m, rc.run({"trainer_util": {c: need / gp * gmult[c] for c in b["trainer_util"]}}),
                          "olmo3_trainer_eff_genmult", METRICS)

    # 情境：rollout 時間依低互動度實測點縮放（rl_engine_check.roll_time_scale；段 3A 修正 A1）
    #   只用與 rollout 同精度的點（實測點峰值＝rl_compute 該晶片的 rollout 峰值）；VR200 以 GB300 類比；Rubin Ultra 不縮放。
    #   精度不同的點（GB300 FP8：4 位元口徑效率 × 8 位元峰值）另成「僅供參考」情境。
    me = load("rl_engine_check", REPO)
    ve = me.compute()
    same, other = {}, {}
    for (p,), s in ve["roll_time_scale"].items():
        chip = me.dim_map[("rxp", p)]["chip"]
        (same if ve["peak_pf"][(p,)] == b["peak_pf"][(chip,)] else other).setdefault(chip, []).append(s)
    for chip, ss in same.items():
        if len(ss) != 1:
            raise ValueError(f"{chip} 同精度實測點不只一個：{ss}")
    gmap = {"H100": "H100", "GB200": "GB200", "GB300": "GB300", "VR200": "GB300"}
    rdims = m.dims_of("roll_eff_s")

    def scaled(src, table):
        ov = {}
        for c, x in src.items():
            g = dict(zip(rdims, c))["gen"]
            if g in gmap and gmap[g] in table and num(x):
                ov[c] = x * table[gmap[g]][0]
        return ov
    case_rows += rows_for(m, rc.run({"roll_eff_s": scaled(b["roll_eff_s"], same)}), "ixcal_sameprec", METRICS)
    case_rows += rows_for(m, rc.run({"roll_eff_s": scaled(b["roll_eff_s"], other)}), "ixcal_otherprec_ref", METRICS)
    # 情境：VR200 照 GB300 不乘批次口徑倍數（perf_batch.pbc_cal_batch_eta_d，v22.6 為 0.75；GB300 檢驗點為 1）
    gens = rc.m.dims_of("eta_d")
    nomult = {"eta_d": {c: x / rc.pb["pbc_cal_batch_eta_d"][c] for c, x in b["eta_d"].items()
                        if dict(zip(gens, c))["gen"] == "VR200"}}
    vn = rc.run(nomult)
    case_rows += rows_for(m, vn, "vr200_nomult", METRICS)
    vr_only = {c: x for c, x in vn["roll_eff_s"].items() if dict(zip(rdims, c))["gen"] == "VR200"}
    case_rows += rows_for(m, rc.run(merged(nomult, {"roll_eff_s": scaled(vr_only, same)})), "vr200_nomult_ixcal", METRICS)

    # 必須成立什麼：占用比要到 Olmo 3 32B 的顆數比（actor ÷ learner）時，rollout 時間要乘幾倍、步長要短到幾秒
    target = vb["rv_gpus_rollout"][("olmo3_32b",)] / vb["rv_gpus_trainer"][("olmo3_32b",)]
    srow = rc.m.ext["rl_inputs"].inputs["rl_step_s"]["cells"][()]
    s_lo, s_hi = float(srow["low"]), float(srow["high"])
    rq = rc.m.dims_of("ratio_occ")
    for c, x in b["ratio_occ"].items():
        if not num(x):
            continue
        d = dict(zip(rq, c))
        need_step = "區間內達不到"
        f_lo = rc.run({"step_s": {(): s_lo}})["ratio_occ"][c]
        f_hi = rc.run({"step_s": {(): s_hi}})["ratio_occ"][c]
        if num(f_lo) and num(f_hi) and min(f_lo, f_hi) <= target <= max(f_lo, f_hi):
            a, z = s_lo, s_hi
            for _ in range(60):
                mid = (a * z) ** (1 / 2)
                y = rc.run({"step_s": {(): mid}})["ratio_occ"][c]
                if num(y) and y > target:
                    a = mid
                else:
                    z = mid
            need_step = (a * z) ** (1 / 2)
        for n, val in (("target_ratio_occ", target), ("need_roll_time_mult", target / x), ("need_step_s", need_step)):
            case_rows.append({"case": "must_target", "gen": d.get("gen", ""), "tier": d.get("tier", ""), "name": n, "value": fmt(val)})

    # 情境：rollout 相對效率與 Olmo 3 在 H100 上一樣（f_speed 取 Olmo 實況的區間；單一類比路径）
    for which, nm in (("min", "f_speed_act_min"), ("max", "f_speed_act_max")):
        fs = vb[nm][("olmo3_32b",)]
        ov = {c: b["trainer_side_eff_s"][c] * b["ratio_flops"][c] * fs for c, x in b["roll_eff_s"].items() if num(x)}
        case_rows += rows_for(m, rc.run({"roll_eff_s": ov}), f"olmo3_rel_eff_{which}", METRICS)
    rc.run({})
    write("rl_compute_cases.csv", case_rows, ["case", "gen", "tier", "name", "value"])
    write("rl_compute_sens.csv", sens_rows, ["input", "end", "gen", "tier", "name", "value", "base"])

    # ---- 驗證點 ----
    vrows = []

    def vrecord(inp, cell, end, v):
        for mn in VAL_METRICS:
            dims = mv.dims_of(mn)
            for k, x in v[mn].items():
                d = dict(zip(dims, k))
                if cell and d.get("rlv") and d["rlv"] != cell:
                    continue
                vrows.append({"input": inp, "cell": cell, "end": end, "rlv": d.get("rlv", ""), "name": mn,
                              "value": fmt(x), "base": fmt(vb[mn][k])})
    for n, ent in mv.inputs.items():
        for c, row in ent["cells"].items():
            if "Verified" in parse_tag(row["tag"])[0] and n not in ("rv_infer_bpp", "rv_kv_bytes_elem"):
                continue
            if not ((row["low"] or "").strip() and (row["high"] or "").strip()):
                continue
            if float(row["low"]) == float(row["high"]) == row["_value"]:
                continue
            for end in ("low", "high"):
                vrecord(n, ";".join(c), end, checked(mv, {n: {c: float(row[end])}}))
    pi = perf_inputs(mv)
    for end in ("low", "high"):
        e = end_value(pi["calib_eta_d"]["cells"][("H100",)], end)
        la = end_value(pi["calib_layer_lat_us"]["cells"][("H100",)], end)
        vrecord(ETA, "", end, checked(mv, {"calib_eta_d": {c: e for c in vb["calib_eta_d"]},
                                          "calib_layer_lat_us": {c: la for c in vb["calib_layer_lat_us"]}}))
    mv.compute()
    write("rl_validate_sens.csv", vrows, ["input", "cell", "end", "rlv", "name", "value", "base"])

    # ---- 驗證點的另一種讀法（段 3A 修正 建議改 1）：把 H100 解碼效率當絕對算力（η × FP8 峰值），BF16 rollout 照樣保有 FP8 口徑的算力 ----
    vcrows = []
    alt = {"peak_pf": {c: vb["train_peak_pf"][c] for c in vb["peak_pf"]}}
    for case, v in (("base", vb), ("eta_abs_fp8", checked(mv, alt))):
        for n in VAL_CASE_METRICS:
            for (k,), x in v[n].items():
                vcrows.append({"case": case, "rlv": k, "name": n, "value": fmt(x)})
    mv.compute()
    write("rl_validate_cases.csv", vcrows, ["case", "rlv", "name", "value"])

    # ---- 批次引擎檢驗點：解碼效率 low／high ----
    erows = []
    pie = perf_inputs(me)
    for case in ("base", "low", "high"):
        ov = {}
        if case != "base":
            ov = {"calib_eta_d": {}, "calib_layer_lat_us": {}}
            for (p,) in ve["calib_eta_d"]:
                chip = me.dim_map[("rxp", p)]["chip"]
                ov["calib_eta_d"][(p,)] = end_value(pie["calib_eta_d"]["cells"][(chip,)], case)
                ov["calib_layer_lat_us"][(p,)] = end_value(pie["calib_layer_lat_us"]["cells"][(chip,)], case)
        v = checked(me, ov)
        for n in ("ratio", "pred_tps", "meas_tps", "batch", "user_tps", "seq_bind", "eta_d", "layer_lat_us"):
            for (p,), x in v[n].items():
                erows.append({"case": case, "rxp": p, "name": n, "value": fmt(x)})
    me.compute()
    write("rl_engine_check_cases.csv", erows, ["case", "rxp", "name", "value"])

    # ---- 非 NVIDIA 晶片（perf_nonnv 的互動服務引擎，換成強化學習長度、速度下限、無服務快取） ----
    mn = load("perf_nonnv", REPO)
    nrows = []
    for case in ("base", "low", "high"):
        ov = {"isl": dict(b["isl"]), "osl": dict(b["osl"]), "ctx_decode": dict(b["ctx_decode"]),
              "ctx_prefill": dict(b["ctx_prefill"]), "slo_tps": dict(b["slo_tps"]), "cache_hit": {(): float()}}  # 0：rollout 沒有服務快取（共用開頭與重讀另以 in_cached 計）
        if case != "base":
            for nm in ("calib_eta_d", "calib_layer_lat_us"):
                ov[nm] = {c: end_value(row, case) for c, row in mn.inputs[nm]["cells"].items()}
        v0 = checked(mn, ov)
        ov["ttft_ok"] = {c: "是" for c in v0["ttft_ok"]}   # 強化學習 rollout 沒有首 token 時間上限
        # 改值 2026-12-12：與 rl_compute 相同，開關開的等級（只有一級）批次加每顆同時軌跡上限
        bd = mn.dims_of("batch")
        ov["batch"] = {}
        for c_, x_ in v0["batch"].items():
            t_ = dict(zip(bd, c_))["tier"]
            ov["batch"][c_] = min(x_, b["conc_cap"][(t_,)]) if b["conc_cap_on"][(t_,)] == 1 else x_
        v = checked(mn, ov)
        ndims = mn.dims_of("gpu_s_per_m_decode")
        for c, dec in v["gpu_s_per_m_decode"].items():
            d = dict(zip(ndims, c))
            t, x = d["tier"], d["chip_x"]
            if not num(dec):
                eff = dec
            else:
                eff = (b["in_fresh"][(t,)] * v["gpu_s_per_m_prefill"][c] + b["in_cached"][(t,)] * v["gpu_s_per_m_cached"][(t,)]
                       + b["osl"][(t,)] * dec) / 10 ** 6
            occ = eff / (1 - b["roll_wait"][(t,)]) if num(eff) else eff
            gpuh = occ * b["samples_total"][(t,)] / 3600 if num(occ) else occ
            gw = gpuh / (v["chips_per_gw"][(x,)] * 8760) if num(gpuh) else gpuh
            for n, val in (("roll_eff_s", eff), ("roll_occ_s", occ), ("roll_occ_gpuh", gpuh), ("roll_occ_gw_yr", gw),
                           ("batch", v["batch"][c]), ("binding", v["binding"][c]), ("eta_d", v["eta_d"][(x,)])):
                nrows.append({"case": case, "chip_x": x, "tier": t, "name": n, "value": fmt(val)})
    write("rl_nonnv.csv", nrows, ["case", "chip_x", "tier", "name", "value"])


def write(fname, rows, cols):
    path = os.path.join(OUT, fname)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    print(f"已寫入 {os.path.relpath(path, REPO)}：{len(rows)} 列")


if __name__ == "__main__":
    main()
