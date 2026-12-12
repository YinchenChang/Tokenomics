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


@pytest.mark.parametrize("mod", ["rl_inputs", "rl_compute", "rl_validate"])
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
    w_r = v["roll_wait"][()]
    assert close(w_r, v["wait_env"][()] + v["wait_sched"][()] + v["wait_sync"][()])
    for c, eff in v["roll_eff_s"].items():
        assert close(v["roll_occ_s"][c], eff / (1 - w_r)), c
        assert close(v["trainer_occ_s"][c], v["trainer_side_eff_s"][c] / (1 - v["wait_trainer"][()])), c
        assert close(v["ratio_occ_check"][c], v["ratio_occ"][c]), c
    zero = {n: {(): 0.0} for n in ("wait_env", "wait_sched", "wait_sync", "wait_trainer")}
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
    ov = {"isl": dict(pb["isl"]), "osl": dict(pb["osl"]), "turns": {(): 1.0}, "prefix_shared": {(): 0.0}}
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
        assert rc.formulas[n]["expr"] == pb.formulas[n]["expr"], n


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


# ---- 驗證點：輸入等於證據（P5-R 卡片與 (c) 驗證點表） ----
EVID = {
    "olmo3_32b": dict(rv_steps=750, rv_prompts=128, rv_group=8, rv_osl=14628, rv_gpus_rollout=160, rv_gpus_trainer=64,
                      rv_hours=5 * 24, rv_trainer_wait_rep=0.75, rv_ref_fwd=0, rv_grad_passes=1, rv_tp_fixed=8, rv_colocated=0),
    "olmo31_32b": dict(rv_steps=2300 - 750, rv_prompts=128, rv_group=8, rv_gpus_rollout=160, rv_gpus_trainer=64, rv_hours=21 * 24),
    "r1zero": dict(rv_steps=10400, rv_prompts=32, rv_group=16, rv_gpus_rollout=512, rv_gpus_trainer=512, rv_hours=198,
                   rv_ref_fwd=1, rv_grad_passes=16, rv_colocated=1),
}


def test_validation_inputs_equal_evidence(rv):
    v = rv.values
    for k, d in EVID.items():
        for n, want in d.items():
            assert v[n][(k,)] == want, (k, n)
    assert v["act_total_gpuh"][("olmo3_32b",)] == 26880
    assert v["act_roll_occ_gpuh"][("olmo3_32b",)] == 19200
    assert v["act_trainer_occ_gpuh"][("olmo3_32b",)] == 7680
    assert v["act_total_gpuh"][("olmo31_32b",)] == 112896
    assert v["act_total_gpuh"][("r1zero",)] == 101376
    assert v["samples"][("olmo3_32b",)] == 768000
    assert v["samples"][("r1zero",)] == 10400 * 512
    lo, hi = (float(rv.inputs["rv_osl"]["cells"][("r1zero",)][e]) for e in ("low", "high"))
    assert (lo, hi) == (6100, 7000)
    lo, hi = (float(rv.inputs["rv_osl"]["cells"][("olmo3_32b",)][e]) for e in ("low", "high"))
    assert (lo, hi) == (10000, 15000)


def test_r1_architecture_from_calib_bench(rv):
    v = rv.values
    for n in ("arch_active_params", "layers", "d_model", "routed_experts", "arch_kv_bpt", "attn_flops_per_tok"):
        assert v[n][("r1zero",)] == v[f"calib_bench.{n}"][("r1_fp8",)], n


def test_two_eta_sets(rv):
    v = rv.values
    pb = rv.ext["perf_batch"].values
    assert v["calib_eta_d"][("olmo3_32b", "v226")] == pb["calib_eta_d"][("H100",)]
    assert v["calib_eta_d"][("olmo3_32b", "pr220")] == pytest.approx(0.010058867951858667)
    assert v["calib_layer_lat_us"][("olmo3_32b", "pr220")] == pytest.approx(195.11135504720082)
    src = rv.inputs["rv_cal_eta_d_h100"]["cells"][()]["source"]
    assert "PR #220" in src and "尚未合併" in src


def test_validation_reuses_rl_compute(rv):
    rc = rv.ext["rl_compute"]
    reused = [n for n, f in rv.formulas.items() if f["reused_from"] and f["reused_from"].startswith("rl_compute.")]
    assert len(reused) >= 20
    for n in reused:
        assert rv.formulas[n]["expr"] == rc.formulas[n]["expr"], n


def test_cases_files_up_to_date(tmp_path, monkeypatch):
    import tools.rl_cases as t
    files = ["rl_compute_cases.csv", "rl_compute_sens.csv", "rl_validate_sens.csv"]
    monkeypatch.setattr(t, "OUT", str(tmp_path))
    t.main()
    for f in files:
        a = open(os.path.join(REPO, "data", "results", f), encoding="utf-8").read()
        b = open(os.path.join(tmp_path, f), encoding="utf-8").read()
        assert a == b, f


def test_cases_base_equals_results(rc):
    rows = list(csv.DictReader(open(os.path.join(REPO, "data", "results", "rl_compute_cases.csv"), encoding="utf-8")))
    got = {(r["gen"], r["tier"]): float(r["value"]) for r in rows
           if r["case"] == "base" and r["etaset"] == "master" and r["name"] == "ratio_occ"}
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
