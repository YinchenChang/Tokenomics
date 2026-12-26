"""training 模組的區間結果與敏感度（段 1E）。

用計算器的覆寫重算 Model.compute(overrides)（規格 v0.2 第 6 節），不寫任何輸入檔：
  1. 區間：強化學習由下而上的輸入「全部同取 low」「全部取 value（base）」「全部同取 high」各算一次；
  2. 敏感度：一次只把一項輸入改成 low 或 high，其他維持 base；
  3. 原值：以凍結的 v22.6 輸入（tests/calc/baseline_v22_6/training.csv）覆寫重算，
     被移除的倒推輸入 rl_rollout_out_tokens 以覆寫方式餵回同一個名稱（baseline_overrides）。
  4. 「必須成立什麼」：要讓新算法等於 v22.6 倒推值，在給定的題數、樣本數、長度下需要幾輪，等。

所有數值（low／high、例子用的題數等）都從輸入表讀，本檔不寫參數。
輸出：data/results/training_cases.csv、data/results/training_cases_sens.csv、data/results/training_cases_need.csv

用法：python3 tools/training_cases.py
"""
import csv
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

from calc import load  # noqa: E402

BASELINE_DIR = os.path.join(REPO, "tests", "calc", "baseline_v22_6")
SETTINGS = os.path.join(REPO, "data", "inputs", "training_cases_settings.csv")

# 一起同取 low／high 的輸入（工作單段 1E 步驟 1、2 的由下而上輸入）。方向：low＝用量小。
CASE_INPUTS = ["rl_tasks", "grpo_group", "rollout_ref_osl", "rollout_ref_isl", "rl_epochs", "rl_trainer_idle_frac"]
# 只做敏感度、不放進同向區間的輸入（low 端反而使 GPU 小時變大，見報告「待 Project 判斷」）
SENS_ONLY = ["rollout_eff_base", "rl_trainer_mfu_coef"]
METRICS = ["rl_rollout_out_tokens", "rl_rollout_in_tokens", "rl_rollout_gpuh", "rl_trainer_gpuh", "rl_gpuh",
           "rl_over_pre_gpuh", "rl_over_pre_flops", "final_flops", "rl_rollout_over_trainer_gpuh",
           "rl_env_cost_usd"]
SENS_METRICS = ["rl_rollout_out_tokens", "rl_gpuh", "rl_over_pre_gpuh", "rl_over_pre_flops", "final_flops"]


def read_settings():
    with open(SETTINGS, encoding="utf-8") as f:
        return {r["name"]: r["value"] for r in csv.DictReader(f)}


def _coords(m, name, row):
    return tuple(row[d].strip() for d in m.dims_of(name))


def baseline_overrides(m, baseline_dir=BASELINE_DIR):
    """凍結的 v22.6 輸入 → overrides。
    - 基線檔中仍是輸入的名稱：以基線值覆寫；
    - 基線檔中是輸入、現在改由算式產生的名稱（rl_rollout_out_tokens）：以覆寫方式餵回同一個名稱（算完後取代）；
    - 現行新增、基線沒有的輸入：依 training_neutral.csv 給「與 v22.6 機制相同」的值（空白＝不影響活頁簿列，不覆寫）。"""
    ov = {}
    if m.module != "training":
        # 2026-12-26：搬家後改過值的單格（OpenAI 2026 全年營收、token 帳算式開關、TPU v7 產出比下緣），基線取 v22.6 的值。
        with open(os.path.join(baseline_dir, "value_overrides.csv"), encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["module"] == m.module:
                    key = tuple(x for x in r["coords"].split(";") if x)
                    ov.setdefault(r["name"], {})[key] = float(r["value"])
        # 2026-12-15：共用輸入檔（rollout_ref.csv：training 與 perf_batch 同讀 rollout_ref_isl）。training 以外的模組，
        # 凡輸入來自共用檔（來源檔不是 <本模組>.csv）且名稱在基線 training.csv 出現者，以基線值覆寫；其餘不動。
        with open(os.path.join(baseline_dir, "training.csv"), encoding="utf-8") as f:
            for r in csv.DictReader(f):
                n = r["name"]
                if n in m.inputs and all(os.path.basename(x) != f"{m.module}.csv" for x in m.inputs[n]["files"]):
                    ov.setdefault(n, {})[_coords(m, n, r)] = float(r["value"])
        return ov
    with open(os.path.join(baseline_dir, "training.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            n = r["name"]
            if not (n in m.inputs or n in m.formulas):
                raise KeyError(f"基線輸入 {n} 在現行模組不存在")
            ov.setdefault(n, {})[_coords(m, n, r)] = float(r["value"])
    with open(os.path.join(baseline_dir, "training_neutral.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["value"].strip():
                n = r["name"]
                ov[n] = {c: float(r["value"]) for c in m.inputs[n]["cells"]}
    return ov


def compute_with(m, ov=None, flow=True):
    """m.compute(ov)，並讓共用輸入檔的值一併流到子模組（2026-12-15：rollout_ref_isl 由 training 與 perf_batch 同讀）。
    子模組若有來源不是自己的輸入檔的輸入（共用輸入），先以 ov 中同名的覆寫重算，再算 m；沒有覆寫就回到現行值。
    flow=False：子模組一律回到現行值，不讓 ov 流過去（訓練的低／高情境與敏感度用這個，維持「只動 training 自己的輸入」；
    若讓區間端點流進批次引擎，VR 以前世代的 Astra 在輸入長度上端會「SLO 不可達」——見 2026-12-15 報告待判斷）。"""
    ov = ov or {}
    for c in m.ext.values():
        shared = [n for n, e in c.inputs.items() if all(os.path.basename(x) != f"{c.module}.csv" for x in e["files"])]
        if shared:
            c.compute({n: ov[n] for n in shared if n in ov} if flow else None)
    return m.compute(ov)


def end_overrides(m, names, end):
    """把 names 每一格換成該格的 low 或 high（end＝'low'／'high'）。"""
    ov = {}
    for n in names:
        ent = m.inputs[n]
        cells = {}
        for c, row in ent["cells"].items():
            t = (row[end] or "").strip()
            if not t:
                raise ValueError(f"{n}{list(c)} 沒有 {end}")
            cells[c] = float(t)
        ov[n] = cells
    return ov


def val(vals, m, name, tier, gen):
    c = {"tier": tier, "gen": gen}
    return vals[name][tuple(c[d] for d in m.dims_of(name))]


def run():
    m = load("training", REPO)
    base = compute_with(m)
    base = {k: dict(v) for k, v in base.items()}
    orig = compute_with(m, baseline_overrides(m))
    orig = {k: dict(v) for k, v in orig.items()}
    low = {k: dict(v) for k, v in compute_with(m, end_overrides(m, CASE_INPUTS, "low"), flow=False).items()}
    high = {k: dict(v) for k, v in compute_with(m, end_overrides(m, CASE_INPUTS, "high"), flow=False).items()}
    tiers, gens = m.dim_keys["tier"], m.dim_keys["gen"]
    units = {n: m.formulas[n]["unit"] for n in METRICS}

    rows = []
    for n in METRICS:
        for g in gens:
            for t in tiers:
                o = val(orig, m, n, t, g) if n in orig else ""
                rows.append([n, t, g, o, val(low, m, n, t, g), val(base, m, n, t, g), val(high, m, n, t, g), units[n]])
    _write("training_cases.csv", ["name", "tier", "gen", "v22_6", "low", "base", "high", "unit"], rows)

    srows = []
    for inp in CASE_INPUTS + SENS_ONLY:
        lo = {k: dict(v) for k, v in compute_with(m, end_overrides(m, [inp], "low"), flow=False).items()}
        hi = {k: dict(v) for k, v in compute_with(m, end_overrides(m, [inp], "high"), flow=False).items()}
        for n in SENS_METRICS:
            for g in gens:
                for t in tiers:
                    srows.append([inp, n, t, g, val(lo, m, n, t, g), val(base, m, n, t, g), val(hi, m, n, t, g),
                                  m.formulas[n]["unit"]])
    _write("training_cases_sens.csv", ["input", "name", "tier", "gen", "at_low", "base", "at_high", "unit"], srows)

    # 必須成立什麼：v22.6 倒推值 ＝ 題數 × 樣本數 × 長度 × 輪數。
    # 用模組自己的算式算「1 輪（或 1 題）時的 rollout token」，再以 v22.6 倒推值相除，不在本檔另寫算式。
    s = read_settings()
    nt, ns, nl = float(s["need_tasks"]), float(s["need_samples"]), float(s["need_osl"])
    one = float(1)  # 1 輪／1 題（計數，不是參數；計算器只收 float）

    def tok(t, tasks, samples, osl, epochs):
        ov = {"rl_tasks": {(t,): tasks}, "grpo_group": {(): samples},
              "rollout_ref_osl": {(t,): osl}, "rl_epochs": {(t,): epochs}}
        return compute_with(m, ov, flow=False)["rl_rollout_out_tokens"][(t,)]

    nrows = []
    for t in tiers:
        old_tok = orig["rl_rollout_out_tokens"][(t,)]
        old_osl = orig["rl_sample_osl"][(t,)]
        b_tasks, b_samp = base["rl_tasks"][(t,)], base["grpo_group"][()]
        b_osl, b_ep = base["rl_sample_osl"][(t,)], base["rl_epochs"][(t,)]
        nrows += [
            [t, "epochs_at_example", old_tok / tok(t, nt, ns, nl, one), "輪",
             f"題數 {nt:.0f}、樣本 {ns:.0f}、長度 {nl:.0f} 時需要的輪數"],
            [t, "epochs_at_v22_6_osl", old_tok / tok(t, nt, ns, old_osl, one), "輪",
             f"題數 {nt:.0f}、樣本 {ns:.0f}、長度用 v22.6 該層級 {old_osl:.0f} 時需要的輪數"],
            [t, "epochs_at_base", old_tok / tok(t, b_tasks, b_samp, b_osl, one), "輪", "其他三項取 base 時需要的輪數"],
            [t, "tasks_at_base_1epoch", old_tok / tok(t, one, b_samp, b_osl, one), "題", "樣本、長度取 base、只跑 1 輪時需要的題數"],
            [t, "tasks_at_example_1epoch", old_tok / tok(t, one, ns, nl, one), "題",
             f"樣本 {ns:.0f}、長度 {nl:.0f}、只跑 1 輪時需要的題數"],
            [t, "ratio_old_over_base", old_tok / base["rl_rollout_out_tokens"][(t,)], "x", "v22.6 倒推值 ÷ 新 base"],
        ]
    m.compute()
    _write("training_cases_need.csv", ["tier", "item", "value", "unit", "note_zh"], nrows)
    return m, orig, low, base, high


def _write(fname, header, rows):
    path = os.path.join(REPO, "data", "results", fname)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        for r in rows:
            w.writerow([repr(x) if isinstance(x, float) else x for x in r])
    print("已寫入", os.path.relpath(path, REPO), len(rows), "列")


if __name__ == "__main__":
    run()
