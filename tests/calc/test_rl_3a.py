"""段 3A：rl_inputs、rl_compute、rl_validate（強化學習 rollout 對 trainer）。"""
import ast
import csv
import os

import pytest

from calc import load

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RTOL = 1e-12
P5R = "/home/claude/p0/P5-R_RL算力證據.md"


def close(a, b, rtol=RTOL):
    return abs(a - b) <= rtol * max(abs(a), abs(b), 1e-300)


@pytest.fixture(scope="module")
def rc():
    m = load("rl_compute", REPO)
    m.compute()
    return m


@pytest.fixture(scope="module")
def rv():
    m = load("rl_validate", REPO)
    m.compute()
    return m


@pytest.mark.parametrize("mod", ["rl_inputs", "rl_compute", "rl_validate", "rl_engine_check"])
def test_results_up_to_date_and_strict(mod):
    m = load(mod, REPO)
    m.compute()
    assert m.warnings == []
    header, rows = m.result_rows()
    with open(m.results_path(), encoding="utf-8") as f:
        on_disk = list(csv.reader(f))
    assert on_disk[0] == header
    assert on_disk[1:] == [[str(x) for x in r] for r in rows], f"請跑 python -m calc build {mod}"


def test_rl_inputs_reads_training_not_a_copy():
    m = load("rl_inputs", REPO)
    v = m.compute()
    for alias, src in [("rl_tasks", "rl_tasks"), ("rl_group", "grpo_group"), ("rl_isl", "rollout_ref_isl"),
                       ("rl_osl", "rollout_ref_osl"), ("rl_epochs", "rl_epochs"), ("rl_ref_fwd", "ref_model_fwd")]:
        assert alias not in m.inputs, f"{alias} 不得另存一份"
        assert m.formulas[alias]["expr"] == f"training.{src}"
        assert v[alias] == v[f"training.{src}"]


def test_rl_inputs_tags_ranges_sources():
    m = load("rl_inputs", REPO)
    for n, ent in m.inputs.items():
        for row in ent["cells"].values():
            assert row["tag"].strip() and row["source"].strip() and row["note_zh"].strip(), n
            lo, hi = float(row["low"]), float(row["high"])
            assert lo <= row["_value"] <= hi, n


def test_occupancy_conversion(rc):
    v = rc.values
    # 改值 2026-12-12（一致做法）：合計改由輸入 rl_wait_roll_total（r2 起帶等級）；三個分項只供對照（roll_wait_parts），差額另列
    assert close(v["roll_wait_parts"][()], v["wait_env"][()] + v["wait_sched"][()] + v["wait_sync"][()])
    for (t,), w_r in v["roll_wait"].items():
        assert close(w_r, v["wait_roll_total"][(t,)])
        assert close(v["roll_wait_gap"][(t,)], w_r - v["roll_wait_parts"][()])
    dims = rc.dims_of("roll_eff_s")
    for c, eff in v["roll_eff_s"].items():
        t = dict(zip(dims, c))["tier"]
        assert close(v["roll_occ_s"][c], eff / (1 - v["roll_wait"][(t,)])), c
        assert close(v["trainer_occ_s"][c], v["trainer_side_eff_s"][c] / (1 - v["wait_trainer"][()])), c
        assert close(v["ratio_occ_check"][c], v["ratio_occ"][c]), c
    zero = {"wait_roll_total": {k: 0.0 for k in v["wait_roll_total"]}, "wait_trainer": {(): 0.0}}
    v0 = rc.compute(zero)
    for c, eff in v0["roll_eff_s"].items():
        assert close(v0["roll_occ_s"][c], eff) and close(v0["trainer_occ_s"][c], v0["trainer_side_eff_s"][c])
    rc.compute()


def test_token_conservation(rc):
    v = rc.values
    T, G = v["turns"][()], v["group"][()]
    for (t,), isl in v["isl"].items():
        osl = v["osl"][(t,)]
        # 共用開頭：每個樣本 新輸入＋共用快取＝整條軌跡的新輸入
        assert close(v["in_fresh"][(t,)] + v["in_cached_shared"][(t,)], isl)
        # 一題 G 個樣本合計：真正 prefill 的第一回合輸入＝共用部分一次＋不共用部分 G 次
        I1, s = isl / T, v["prefix_shared"][()]
        assert close(G * (v["in_fresh"][(t,)] - (isl - I1)), s * I1 + G * (1 - s) * I1)
        # 多回合重讀＝前 k−1 回合（輸入＋輸出）對 k＝2..T 的合計
        assert close(v["in_cached_reread"][(t,)], (isl + osl) * (T - 1) / 2)
    # 單回合、不共用：新輸入＝isl、快取＝0
    v1 = rc.compute({"turns": {(): 1.0}, "prefix_shared": {(): 0.0}})
    for (t,), isl in v1["isl"].items():
        assert close(v1["in_fresh"][(t,)], isl) and v1["in_cached"][(t,)] == 0
        assert close(v1["ctx_decode"][(t,)], isl + v1["osl"][(t,)] / 2)
        assert close(v1["ctx_prefill"][(t,)], isl / 2)
    rc.compute()


def test_engine_reuse_reproduces_perf_batch(rc):
    """把長度換回 perf_batch 的值（單回合）時，批次引擎的每 M token GPU 秒與 perf_batch 逐格相同。"""
    pb = rc.ext["perf_batch"].values
    ov = {"isl": dict(pb["isl"]), "osl": dict(pb["osl"]), "turns": {(): 1.0}, "prefix_shared": {(): 0.0},
          "slo_tps": dict(pb["slo_tps"]), "conc_cap_on": {k: 0.0 for k in rc.values["conc_cap_on"]}}   # 不加併發上限時才與 perf_batch 相同
    v = rc.compute(ov)
    for n in ("gpu_s_per_m_prefill", "gpu_s_per_m_decode", "gpu_s_per_m_cached", "flops_decode_g", "flops_prefill_g", "batch"):
        for c, x in pb[n].items():
            y = v[n][c]
            assert (x == y) if isinstance(x, str) else close(x, y, 1e-12), (n, c)
    rc.compute()


def test_engine_rows_are_reused_from_perf_batch(rc):
    pb = rc.ext["perf_batch"]
    reused = [n for n, f in rc.formulas.items() if f["reused_from"] and f["reused_from"].startswith("perf_batch.")]
    assert len(reused) >= 20
    for n in reused:
        src = rc.formulas[n]["reused_from"].split(".", 1)[1]   # batch_engine 沿用 perf_batch.batch（改值 2026-12-12）
        assert rc.formulas[n]["expr"] == pb.formulas[src]["expr"], n


def test_trainer_flops_matches_training_at_same_lengths(rc):
    tr = rc.ext["training"].values
    for c, x in tr["rl_trainer_flops_per_tok_g"].items():
        # training 的維度順序 (tier, gen)；本模組 (gen, tier) 依 dims.csv 順序
        d = dict(zip(rc.ext["training"].dims_of("rl_trainer_flops_per_tok_g"), c))
        key = tuple(d[k] for k in rc.dims_of("rl_trainer_flops_per_tok_g"))
        assert close(rc.values["rl_trainer_flops_per_tok_g"][key], x), c


def test_literal_reading_is_reference_only(rc):
    for n, f in rc.formulas.items():
        if n != "trainer_eff_s_literal":
            assert "trainer_eff_s_literal" not in f["expr"], n


# ---- 驗證點：輸入等於證據（P5-R 卡片、P5-S 補讀） ----
EVID = {
    "olmo3_32b": dict(rv_steps=750, rv_prompts=128, rv_group=8, rv_osl=14628, rv_gpus_rollout=160, rv_gpus_trainer=64,
                      rv_ref_fwd=0, rv_grad_passes=1, rv_tp_fixed=8, rv_colocated=0, rv_infer_bpp=2, rv_kv_bytes_elem=2),
    "olmo31_32b": dict(rv_steps=2300 - 750, rv_prompts=128, rv_group=8, rv_gpus_rollout=160, rv_gpus_trainer=64),
    "r1zero": dict(rv_steps=10400, rv_prompts=32, rv_group=16, rv_gpus_rollout=512, rv_gpus_trainer=512,
                   rv_ref_fwd=1, rv_grad_passes=16, rv_colocated=1, rv_sample_passes=1),
}
OLMO_CFG = dict(ol_layers=64, ol_d_model=5120, ol_heads=40, ol_kv_heads=8, ol_head_dim=128, ol_ffn=27648,
                ol_vocab=100278, ol_full_attn_frac=0.25, ol_other_window=4096)


def test_validation_inputs_equal_evidence(rv):
    v = rv.values
    for k, d in EVID.items():
        for n, want in d.items():
            assert v[n][(k,)] == want, (k, n)
    for n, want in OLMO_CFG.items():
        assert v[n][()] == want, n
        assert rv.inputs[n]["cells"][()]["tag"] in ("Verified", "Derived"), n
    # 步長：V1 576–1,000 秒；V2、V3 由公布的牆鐘推得，牆鐘等於公布值
    row = rv.inputs["rv_step_s"]["cells"][("olmo3_32b",)]
    assert (float(row["low"]), float(row["high"])) == (576, 1000)
    assert close(v["hours"][("olmo31_32b",)], 21 * 24)
    assert close(v["hours"][("r1zero",)], 198)
    assert close(v["act_total_gpuh"][("r1zero",)], 512 * 198)
    assert close(v["act_total_gpuh"][("olmo31_32b",)], 224 * 21 * 24)
    busy = rv.inputs["rv_trainer_busy"]["cells"][("olmo3_32b",)]
    assert (float(busy["low"]), float(busy["high"])) == (0.125, 0.25)
    assert v["samples"][("olmo3_32b",)] == 768000
    assert v["samples"][("r1zero",)] == 10400 * 512
    lo, hi = (float(rv.inputs["rv_osl"]["cells"][("r1zero",)][e]) for e in ("low", "high"))
    assert (lo, hi) == (6100, 7000)
    assert 31 < v["ol_params_from_config"][()] < 33


def test_r1_architecture_from_calib_bench(rv):
    v = rv.values
    for n in ("arch_active_params", "layers", "d_model", "routed_experts", "arch_kv_bpt", "attn_flops_per_tok"):
        assert v[n][("r1zero",)] == v[f"calib_bench.{n}"][("r1_fp8",)], n


def test_eta_is_master_center(rv):
    """解碼效率中心＝master（v22.6），不再有 PR #220 舊分支值。"""
    v = rv.values
    pb = rv.ext["perf_batch"].values
    for k in EVID:
        assert v["calib_eta_d"][(k,)] == pb["calib_eta_d"][("H100",)]
        assert v["calib_layer_lat_us"][(k,)] == pb["calib_layer_lat_us"][("H100",)]
    for n in rv.inputs:
        assert not n.startswith("rv_cal_"), n


def test_trainer_denominator_is_fp8(rv):
    """trainer 利用率是 FP8 口徑：分母一律 FP8 峰值；同一實體算力用兩種峰值表示時換算回來相等。"""
    v = rv.values
    tr = rv.ext["training"].values
    for k in EVID:
        assert v["train_peak_pf"][(k,)] == tr["train_peak_pf"][("H100",)]
        pf = v["trainer_pf_model"][(k,)]
        assert close(pf, v["train_peak_pf"][(k,)] * v["trainer_util"][(k,)] * v["goodput"][()])
        assert close(v["trainer_util_model_bf16"][(k,)] * v["rv_h100_bf16_pf"][()], pf)
    for k in ("olmo3_32b", "olmo31_32b"):
        a, b = v["need_trainer_util"][(k,)], v["need_trainer_util_bf16"][(k,)]
        assert close(a * v["train_peak_pf"][(k,)], b * v["rv_h100_bf16_pf"][()])
        assert close(a, v["trainer_util"][(k,)] * v["goodput"][()] * v["r_trainer"][(k,)])


def test_speed_floor_from_step_time(rc, rv):
    for (t,), x in rc.values["slo_tps"].items():
        assert close(x, rc.values["osl"][(t,)] / rc.values["step_s"][()])
    for (k,), x in rv.values["slo_tps"].items():
        assert close(x, rv.values["osl"][(k,)] / rv.values["rv_step_s"][(k,)])


def test_sliding_window_attended_not_above_full(rv):
    """滑窗層平均看到的 token 不超過窗口，也不超過全注意力的上下文。"""
    v = rv.values
    k = ("olmo3_32b",)
    assert v["swa_dec_avg"][k] <= v["ol_other_window"][()]
    assert v["attended_decode"][k] <= v["ctx_decode"][k]
    assert v["rl_trainer_attended"][k] <= (v["isl"][k] + v["osl"][k]) / 2
    assert v["kv_bpt"][k] <= v["kv_bpt_full"][k]
    # R1 全注意力：等於 perf 寫法
    r = ("r1zero",)
    assert close(v["attended_decode"][r], v["ctx_decode"][r])


def test_engine_check_points(rv):
    m = load("rl_engine_check", REPO)
    v = m.compute()
    want = {"r1z4_GB300_029p8": (29.8, 18131.6), "r1z4_GB200_027p1": (27.1, 14952.0),
            "r1z_GB300_036p6": (36.6, 8811.7), "r1z_H100_039p9": (39.9, 850.1)}
    for p, (u, tps) in want.items():
        assert close(v["slo_tps"][(p,)], u) and v["meas_tps"][(p,)] == tps, p
        assert close(v["user_tps"][(p,)], u, 1e-9), p
        assert close(v["ratio"][(p,)], v["pred_tps"][(p,)] / tps)


def test_validation_reuses_rl_compute(rv):
    rc = rv.ext["rl_compute"]
    reused = [n for n, f in rv.formulas.items() if f["reused_from"] and f["reused_from"].startswith("rl_compute.")]
    assert len(reused) >= 20
    for n in reused:
        assert rv.formulas[n]["expr"] == rc.formulas[n]["expr"], n


def test_cases_files_up_to_date(tmp_path, monkeypatch):
    import tools.rl_cases as t
    files = ["rl_compute_cases.csv", "rl_compute_sens.csv", "rl_validate_sens.csv", "rl_validate_cases.csv", "rl_engine_check_cases.csv", "rl_nonnv.csv"]
    monkeypatch.setattr(t, "OUT", str(tmp_path))
    t.main()
    for f in files:
        a = open(os.path.join(REPO, "data", "results", f), encoding="utf-8").read()
        b = open(os.path.join(tmp_path, f), encoding="utf-8").read()
        assert a == b, f


def test_cases_base_equals_results(rc):
    rows = list(csv.DictReader(open(os.path.join(REPO, "data", "results", "rl_compute_cases.csv"), encoding="utf-8")))
    got = {(r["gen"], r["tier"]): float(r["value"]) for r in rows
           if r["case"] == "base" and r["name"] == "ratio_occ"}
    dims = rc.dims_of("ratio_occ")
    for (g, t), x in got.items():
        key = tuple({"gen": g, "tier": t}[d] for d in dims)
        assert close(x, rc.values["ratio_occ"][key]), (g, t)


@pytest.mark.parametrize("tool", ["rl_cases.py", "rl_report_html.py"])
def test_no_numbers_in_tools(tool):
    path = os.path.join(REPO, "tools", tool)
    if not os.path.exists(path):
        pytest.skip("尚未建立")
    tree = ast.parse(open(path, encoding="utf-8").read())
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, float):
            raise AssertionError(f"{tool} 第 {node.lineno} 行有小數 {node.value}")


def test_ixcal_uses_same_precision_only(rc):
    """段 3A 修正 A1：依實測點縮放只用與 rollout 同精度的點（實測點峰值＝rollout 峰值）。"""
    rows = list(csv.DictReader(open(os.path.join(REPO, "data", "results", "rl_compute_cases.csv"), encoding="utf-8")))
    got = {(r["case"], r["gen"]): r["value"] for r in rows if r["tier"] == "Astra" and r["name"] == "roll_eff_s"}
    me = load("rl_engine_check", REPO)
    ve = me.compute()
    same = [s for (p,), s in ve["roll_time_scale"].items()
            if me.dim_map[("rxp", p)]["chip"] == "GB300" and ve["peak_pf"][(p,)] == rc.values["peak_pf"][("GB300",)]]
    assert len(same) == 1
    for g in ("GB300", "VR200"):
        assert close(float(got[("ixcal_sameprec", g)]), float(got[("base", g)]) * same[0]), g
    # 不乘批次口徑倍數：VR200 rollout 時間×倍數（批次比例另隨效率變，只檢方向與量級）
    assert float(got[("vr200_nomult", "VR200")]) < float(got[("base", "VR200")])
    assert float(got[("vr200_nomult", "GB300")]) == float(got[("base", "GB300")])


def test_eta_pair_moves_latency():
    """核對 P13-V N2：解碼效率與每層延遲成對——延遲端點要真的改到 rl_compute 的 t_fixed_ms（舊寫法被靜靜略過）。"""
    import tools.rl_cases as t
    rc_ = t.RC()
    base = rc_.base["t_fixed_ms"]
    lo, hi = rc_.eta("low")["t_fixed_ms"], rc_.eta("high")["t_fixed_ms"]
    assert set(lo) == set(base)
    assert any(abs(lo[c] - base[c]) > 1e-9 * base[c] for c in base)
    assert any(abs(hi[c] - base[c]) > 1e-9 * base[c] for c in base)
    # 算完要把 perf_batch 還原：再算一次 base 不變
    again = rc_.m.compute()
    for c, x in rc_.base["ratio_occ"].items():
        assert again["ratio_occ"][c] == x, c


def test_override_unknown_name_raises():
    """覆寫不存在的名稱要報錯，不能靜靜略過（只在工具層檢查，不改 calc/）。"""
    import tools.rl_cases as t
    rc_ = t.RC()
    with pytest.raises(KeyError):
        rc_.run({"layer_lat_us": {("VR200",): 1.0}})
