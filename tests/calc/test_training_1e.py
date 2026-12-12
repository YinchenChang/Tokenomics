"""段 1E：強化學習由下而上（題數 × 樣本數 × 長度 × 輪數）、trainer 閒置、環境成本對照列、區間結果。"""
import ast
import csv
import math
import os

import pytest

from calc import load
from calc.expr import refs

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RTOL = 1e-12


@pytest.fixture(scope="module")
def m():
    mm = load("training", REPO)
    mm.compute()
    return mm


def close(a, b, rtol=RTOL):
    return abs(a - b) <= rtol * max(abs(a), abs(b))


def test_rollout_tokens_is_product_of_four(m):
    v = m.values
    for (t,), got in v["rl_rollout_out_tokens"].items():
        want = v["rl_tasks"][(t,)] * v["grpo_group"][()] * v["rollout_ref_osl"][(t,)] * v["rl_epochs"][(t,)] / 1e12
        assert close(got, want), t
        want_in = v["rl_tasks"][(t,)] * v["grpo_group"][()] * v["rollout_ref_isl"][(t,)] * v["rl_epochs"][(t,)] / 1e12
        assert close(v["rl_rollout_in_tokens"][(t,)], want_in), t


def test_rollout_tokens_no_longer_an_input(m):
    assert "rl_rollout_out_tokens" not in m.inputs
    assert "rl_rollout_out_tokens" in m.formulas
    assert "v22.6 倒推值" in m.formulas["rl_rollout_out_tokens"]["note"]
    assert "2026-12-12 起停用" in m.formulas["rl_rollout_out_tokens"]["note"]


def test_trainer_idle_conversion(m):
    v = m.values
    idle = v["rl_trainer_idle_frac"][()]
    for c, eff in v["rl_trainer_gpuh_eff"].items():
        assert close(v["rl_trainer_gpuh"][c], eff / (1 - idle)), c
        assert close(v["rl_trainer_idle_gpuh"][c], v["rl_trainer_gpuh"][c] - eff), c
    # 閒置 0 時掛帳小時＝有效小時
    v0 = m.compute({"rl_trainer_idle_frac": {(): 0.0}})
    for c, eff in v0["rl_trainer_gpuh_eff"].items():
        assert close(v0["rl_trainer_gpuh"][c], eff)
    m.compute()


def test_base_rule_geometric_mean(m):
    """有區間而沒有理由偏向任一端：value＝sqrt(low × high)；閒置比例含 0，取算術中點。"""
    for n in ("rl_tasks", "rl_epochs", "grpo_group", "rollout_ref_osl", "rollout_ref_isl", "rl_env_cost_frac_of_gpu"):
        for c, row in m.inputs[n]["cells"].items():
            lo, hi = float(row["low"]), float(row["high"])
            assert close(row["_value"], math.sqrt(lo * hi), 1e-12), (n, c)
    row = m.inputs["rl_trainer_idle_frac"]["cells"][()]
    assert close(row["_value"], (float(row["low"]) + float(row["high"])) / 2)


def test_isl_is_half_of_osl(m):
    for c, row in m.inputs["rollout_ref_osl"]["cells"].items():
        r2 = m.inputs["rollout_ref_isl"]["cells"][c]
        for k in ("_value",):
            assert close(r2[k] * 2, row[k])
        assert close(float(r2["low"]) * 2, float(row["low"])) and close(float(r2["high"]) * 2, float(row["high"]))


def test_new_inputs_have_tag_range_source(m):
    for n in ("rl_tasks", "rl_epochs", "rl_trainer_idle_frac", "rl_env_cost_frac_of_gpu",
              "rl_env_sandbox_vcpu", "rl_env_sandbox_mem_gib", "grpo_group", "rollout_ref_osl", "rollout_ref_isl"):
        for c, row in m.inputs[n]["cells"].items():
            assert row["_tags"], (n, c)
            assert row["source"].strip(), (n, c)
            if row["low"].strip():
                assert float(row["low"]) <= row["_value"] <= float(row["high"]), (n, c)


def test_env_cost_is_reference_only(m):
    """rl_env_cost_usd 只是對照列：沒有任何算式引用它。"""
    for n, f in m.formulas.items():
        assert "rl_env_cost_usd" not in {r[1] for r in refs(f["ast"])}, n


def _cases():
    with open(os.path.join(REPO, "data", "results", "training_cases.csv"), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_cases_direction(m):
    """全部同取 low ≤ base ≤ 全部同取 high（用量類）；rollout ÷ trainer 不檢查（閒置放大 trainer，方向相反屬正常）。"""
    rows = _cases()
    assert rows
    inc = {"rl_rollout_out_tokens", "rl_rollout_in_tokens", "rl_rollout_gpuh", "rl_trainer_gpuh", "rl_gpuh",
           "rl_over_pre_gpuh", "rl_over_pre_flops", "final_flops", "rl_env_cost_usd"}
    for r in rows:
        if r["name"] in inc:
            lo, b, hi = float(r["low"]), float(r["base"]), float(r["high"])
            assert lo < b < hi, r


def test_cases_base_equals_results(m):
    for r in _cases():
        c = {"tier": r["tier"], "gen": r["gen"]}
        got = m.values[r["name"]][tuple(c[d] for d in m.dims_of(r["name"]))]
        assert close(float(r["base"]), got), r


def test_cases_v22_6_column_matches_workbook_values():
    """v22.6 欄＝凍結基線重算；Astra VR200 的 RL ÷ 預訓練 GPU 小時（段 1C 報告 1.127）。"""
    r = [x for x in _cases() if x["name"] == "rl_over_pre_gpuh" and x["tier"] == "Astra" and x["gen"] == "VR200"][0]
    assert abs(float(r["v22_6"]) - 1.127) < 0.001


def test_cases_files_up_to_date(tmp_path, monkeypatch):
    """重跑 tools/training_cases.py 結果與檔案相同。"""
    import tools.training_cases as tc
    files = ["training_cases.csv", "training_cases_sens.csv", "training_cases_need.csv"]
    before = {f: open(os.path.join(REPO, "data", "results", f), encoding="utf-8").read() for f in files}
    written = {}
    monkeypatch.setattr(tc, "_write", lambda fname, header, rows: written.__setitem__(
        fname, "\n".join(",".join(repr(x) if isinstance(x, float) else str(x) for x in [*r]) for r in [header] + rows)))
    tc.run()
    for f in files:
        on_disk = [",".join(r) for r in csv.reader(before[f].splitlines())]
        assert on_disk == written[f].split("\n"), f


def test_no_numbers_in_cases_tool():
    tree = ast.parse(open(os.path.join(REPO, "tools", "training_cases.py"), encoding="utf-8").read())
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, float):
            raise AssertionError(f"第 {node.lineno} 行有小數 {node.value}")


def test_training_cards():
    """預訓練規格卡：兩家各一列、不選邊；Anthropic 是上限（low 空、high＝value）；跨模組引用等於 training 現值。"""
    c = load("training_cards", REPO)
    c.compute()
    assert not c.warnings
    cells = c.inputs["ext_train_flop"]["cells"]
    assert set(cells) == {("OpenAI",), ("Anthropic",)}
    a = cells[("Anthropic",)]
    assert not a["low"].strip() and float(a["high"]) == a["_value"] and "上限" in a["note_zh"]
    o = cells[("OpenAI",)]
    assert float(o["low"]) < o["_value"] < float(o["high"])
    t = load("training", REPO)
    t.compute()
    assert c.values["tc_pre_flops_t1"][()] == t.values["pre_flops"][("Astra", "VR200")]
    assert c.values["tc_final_flops_t1"][()] == t.values["final_flops"][("Astra", "VR200")]
    header, rows = c.result_rows()
    with open(c.results_path(), encoding="utf-8") as f:
        assert list(csv.reader(f)) == [header] + [[str(x) for x in r] for r in rows]
