"""rl_compute 與 rl_validate 的區間結果與敏感度（段 3A）。

用計算器的覆寫重算 Model.compute(overrides)（規格 v0.2 第 6 節），不寫任何輸入檔：
  1. 同向區間（工作單 段3A 步驟 4）：形狀與等待輸入「全部取 low」「base」「全部取 high」；
  2. 比值的包絡：每項輸入各取「使 rollout÷trainer（占用）最小／最大」的一端（依一次一項的方向）；
  3. 敏感度：一次只把一項輸入改成 low 或 high；
  4. 解碼效率情境：master 現值與 PR #220（尚未合併）的校準值（data/inputs/rl_cases_settings.csv）。
  5. 驗證點（rl_validate）：每個 預測÷實際 的一次一項敏感度與包絡（Verified 輸入不動）。

所有數值（low／high、情境值）都從輸入表或設定檔讀，本檔不寫參數。
輸出：data/results/rl_compute_cases.csv、rl_compute_sens.csv、rl_validate_sens.csv
用法：python3 tools/rl_cases.py
"""
import csv
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

from calc import load  # noqa: E402
from calc.model import parse_tag  # noqa: E402

SETTINGS = os.path.join(REPO, "data", "inputs", "rl_cases_settings.csv")
OUT = os.path.join(REPO, "data", "results")

# rl_compute 的本模組別名 → (來源模組, 來源輸入名)。同向區間用這些（工作單：等待比例與形狀輸入同向取端點）。
CASE_ALIASES = [
    ("tasks", "training", "rl_tasks"), ("group", "training", "grpo_group"),
    ("isl", "training", "rollout_ref_isl"), ("osl", "training", "rollout_ref_osl"),
    ("epochs", "training", "rl_epochs"), ("turns", "rl_inputs", "rl_turns"),
    ("prefix_shared", "rl_inputs", "rl_prefix_shared"),
    ("wait_trainer", "rl_inputs", "rl_wait_trainer_data"), ("wait_env", "rl_inputs", "rl_wait_env"),
    ("wait_sched", "rl_inputs", "rl_wait_sched"), ("wait_sync", "rl_inputs", "rl_wait_sync"),
]
# 只做敏感度（開關或效率係數；不在工作單的同向區間內）
SENS_ALIASES = [
    ("ref_fwd", "training", "ref_model_fwd"), ("value_fwd", "rl_inputs", "rl_value_fwd"),
    ("rl_trainer_mfu_coef", "training", "rl_trainer_mfu_coef"), ("goodput", "training", "goodput"),
    ("grad_passes", "rl_inputs", "rl_grad_passes"),
]
# mfu_pre（gen）＝mfu_pre_base × 世代倍數 × H_MFU：以 mfu_pre_base 的 low／base、high／base 比例縮放
SCALE_ALIASES = [("mfu_pre", "training", "mfu_pre_base")]
METRICS = ["ratio_occ", "ratio_eff", "ratio_flops", "roll_eff_s", "roll_occ_s", "trainer_side_eff_s", "trainer_occ_s",
           "roll_eff_gpuh", "roll_occ_gpuh", "trainer_eff_gpuh", "trainer_occ_gpuh", "rl_occ_gpuh", "rl_eff_gpuh",
           "rl_occ_gw_yr", "roll_occ_gw_yr", "trainer_occ_gw_yr", "roll_util_occ", "roll_util_occ_fp8", "trainer_util_occ",
           "f_flops", "f_speed", "f_wait", "roll_in_fresh_t", "roll_in_cached_t", "roll_out_t", "samples_total",
           "roll_borrowable_gpuh", "batch", "user_tps", "binding", "gpu_s_per_m_decode", "gpu_s_per_m_prefill"]
SENS_METRICS = ["ratio_occ", "ratio_eff", "rl_occ_gpuh", "roll_occ_gpuh", "trainer_occ_gpuh"]
VAL_METRICS = ["r_total", "r_roll", "r_trainer", "pred_roll_eff_gpuh", "pred_trainer_eff_gpuh", "pred_ratio_eff"]


def src_input(m, mod, name):
    return m.ext[mod].inputs[name]


def end_value(row, end):
    t = (row[end] or "").strip()
    return float(t) if t else row["_value"]


def alias_overrides(m, specs, end):
    ov = {}
    for alias, mod, name in specs:
        ent = src_input(m, mod, name)
        ov[alias] = {c: end_value(row, end) for c, row in ent["cells"].items()}
    return ov


def scale_overrides(m, end, base_vals):
    ov = {}
    for alias, mod, name in SCALE_ALIASES:
        row = src_input(m, mod, name)["cells"][()]
        k = end_value(row, end) / row["_value"]
        ov[alias] = {c: v * k for c, v in base_vals[alias].items()}
    return ov


def pr220_overrides(m):
    pb = m.ext["perf_batch"].values
    one = {}
    with open(SETTINGS, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            one.setdefault(r["name"], {})[r["gen"]] = float(r["value"])
    eta, lat = {}, {}
    for (g,), v in pb["eta_d"].items():
        if g in one["pr220_calib_eta_d"]:
            eta[(g,)] = (one["pr220_calib_eta_d"][g] * pb["h_etad"][()] * pb["prod_derate"][()]
                         * pb["pbc_cal_batch_eta_d"][(g,)])
            lat[(g,)] = one["pr220_calib_layer_lat_us"][g] * pb["h_tl"][()] / pb["prod_derate"][()]
    return {"eta_d": eta, "layer_lat_us": lat}


def merged(*ovs):
    out = {}
    for ov in ovs:
        for n, cells in ov.items():
            out.setdefault(n, {}).update(cells)
    return out


def run(m, ov):
    return m.compute(ov)


def rows_for(m, vals, case, etaset, metrics):
    out = []
    for n in metrics:
        dims = m.dims_of(n)
        for c, v in vals[n].items():
            d = dict(zip(dims, c))
            out.append({"case": case, "etaset": etaset, "gen": d.get("gen", ""), "tier": d.get("tier", ""),
                        "name": n, "value": v if isinstance(v, str) else repr(float(v))})
    return out


def is_num(v):
    return isinstance(v, float) or isinstance(v, int)


def main():
    m = load("rl_compute", REPO)
    base = m.compute()
    base_vals = {a: dict(base[a]) for a, _, _ in SCALE_ALIASES}
    eta_sets = {"master": {}, "pr220": pr220_overrides(m)}
    all_specs = CASE_ALIASES + SENS_ALIASES
    case_rows, sens_rows = [], []
    for es, eov in eta_sets.items():
        b = run(m, eov)
        case_rows += rows_for(m, b, "base", es, METRICS)
        for end in ("low", "high"):
            v = run(m, merged(eov, alias_overrides(m, CASE_ALIASES, end)))
            case_rows += rows_for(m, v, end, es, METRICS)
        # 一次一項敏感度（含只做敏感度的項目與 mfu_pre 縮放）
        dirs = {}
        for spec in all_specs + [(a, mo, n) for a, mo, n in SCALE_ALIASES]:
            alias = spec[0]
            for end in ("low", "high"):
                ov = scale_overrides(m, end, base_vals) if spec in SCALE_ALIASES else alias_overrides(m, [spec], end)
                ov = {alias: ov[alias]}
                v = run(m, merged(eov, ov))
                for n in SENS_METRICS:
                    dims = m.dims_of(n)
                    for c, x in v[n].items():
                        d = dict(zip(dims, c))
                        sens_rows.append({"etaset": es, "input": alias, "source": f"{spec[1]}.{spec[2]}", "end": end,
                                          "gen": d.get("gen", ""), "tier": d.get("tier", ""), "name": n,
                                          "value": x if isinstance(x, str) else repr(float(x)),
                                          "base": b[n][c] if isinstance(b[n][c], str) else repr(float(b[n][c]))})
                dirs[(alias, end)] = v["ratio_occ"]
        # 比值包絡：同向區間內的輸入（CASE_ALIASES）＋效率係數，逐格各取使 ratio_occ 最小／最大的一端
        env_specs = CASE_ALIASES + [s for s in SENS_ALIASES if s[0] in ("rl_trainer_mfu_coef", "goodput")]
        for which in ("ratio_min", "ratio_max"):
            ov = dict(eov)
            per_cell = {}
            for c, bx in b["ratio_occ"].items():
                if not is_num(bx):
                    continue
                pick = {}
                for spec in env_specs + list(SCALE_ALIASES):
                    lo, hi = dirs[(spec[0], "low")][c], dirs[(spec[0], "high")][c]
                    if not (is_num(lo) and is_num(hi)):
                        continue
                    pick[spec] = ("low" if lo < hi else "high") if which == "ratio_min" else ("high" if lo < hi else "low")
                per_cell[c] = pick
            # 包絡逐格計算（每格的端點組合不同）
            env_vals = {n: {} for n in METRICS}
            for c, pick in per_cell.items():
                ovc = dict(ov)
                for spec, end in pick.items():
                    if spec in SCALE_ALIASES:
                        o = scale_overrides(m, end, base_vals)
                    else:
                        o = alias_overrides(m, [spec], end)
                    ovc = merged(ovc, o)
                v = run(m, ovc)
                for n in METRICS:
                    dims = m.dims_of(n)
                    key = tuple(dict(zip(m.dims_of("ratio_occ"), c))[d] for d in dims)
                    env_vals[n][key] = v[n][key]
            for n in METRICS:
                dims = m.dims_of(n)
                for key, x in env_vals[n].items():
                    d = dict(zip(dims, key))
                    case_rows.append({"case": which, "etaset": es, "gen": d.get("gen", ""), "tier": d.get("tier", ""),
                                      "name": n, "value": x if isinstance(x, str) else repr(float(x))})
        # 「必須成立」對照：trainer 的（訓練利用率 × 有效時間比例）取 V1 Olmo 3 隱含值（rl_validate.need_trainer_util）
        need = load("rl_validate", REPO).compute()["need_trainer_util"][("olmo3_32b",)]
        gp = b["goodput"][()]
        v = run(m, merged(eov, {"trainer_util": {c: need / gp for c in b["trainer_util"]}}))
        case_rows += rows_for(m, v, "olmo3_trainer_eff", es, METRICS)
    m.compute()
    write(os.path.join(OUT, "rl_compute_cases.csv"), case_rows, ["case", "etaset", "gen", "tier", "name", "value"])
    write(os.path.join(OUT, "rl_compute_sens.csv"), sens_rows,
          ["etaset", "input", "source", "end", "gen", "tier", "name", "value", "base"])

    # ---- 驗證點 ----
    mv = load("rl_validate", REPO)
    vb = mv.compute()
    vrows = []
    for n, ent in mv.inputs.items():
        tags = parse_tag(next(iter(ent["cells"].values()))["tag"])[0] if ent["cells"] else []
        for c, row in ent["cells"].items():
            tags = parse_tag(row["tag"])[0]
            if "Verified" in tags or not (row["low"] or "").strip():
                continue
            for end in ("low", "high"):
                v = mv.compute({n: {c: float(row[end])}})
                for mn in VAL_METRICS:
                    dims = mv.dims_of(mn)
                    for k, x in v[mn].items():
                        d = dict(zip(dims, k))
                        if "rlv" in d and c and d["rlv"] != c[0]:
                            continue
                        vrows.append({"input": n, "cell": ";".join(c), "end": end, "rlv": d.get("rlv", ""),
                                      "etaset": d.get("etaset", ""), "name": mn,
                                      "value": x if isinstance(x, str) else repr(float(x)),
                                      "base": vb[mn][k] if isinstance(vb[mn][k], str) else repr(float(vb[mn][k]))})
    # 每用戶速度下限（rl_validate 讀 perf_batch.slo_tps；區間取 training 的 batch_tps_floor[Terra]，Train_In 唯一有區間的格）
    srow = mv.ext["training"].inputs["batch_tps_floor"]["cells"][("Terra",)]
    for end in ("low", "high"):
        v = mv.compute({"slo_tps": {(): float(srow[end])}})
        for mn in VAL_METRICS:
            dims = mv.dims_of(mn)
            for k, x in v[mn].items():
                d = dict(zip(dims, k))
                vrows.append({"input": "slo_tps", "cell": "", "end": end, "rlv": d.get("rlv", ""), "etaset": d.get("etaset", ""),
                              "name": mn, "value": x if isinstance(x, str) else repr(float(x)),
                              "base": vb[mn][k] if isinstance(vb[mn][k], str) else repr(float(vb[mn][k]))})
    mv.compute()
    write(os.path.join(OUT, "rl_validate_sens.csv"), vrows, ["input", "cell", "end", "rlv", "etaset", "name", "value", "base"])


def write(path, rows, cols):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    print(f"已寫入 {os.path.relpath(path, REPO)}：{len(rows)} 列")


if __name__ == "__main__":
    main()
