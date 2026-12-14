"""搬家驗收：文字資料庫 training 模組 vs v22.6 活頁簿（LibreOffice 重算後存檔的值）。

Training 頁 C:V 共 20 欄（5 世代 × 4 層級），對照表 tests/calc/training_rowmap.csv 涵蓋每個有值的列：
  data＝資料列（逐格比對）；dim＝世代／層級表頭（與 data/dims.csv 比對）；heading＝標題、分節或說明列（不得有數值）。
數值相對誤差 ≤ 1e-9，文字逐字相同。另驗 Train_In 每個數值格都有對應輸入或算式。

段 1E 起 training 改值（強化學習改為由下而上），現行輸入不再等於活頁簿。本檔改為「凍結基線」：
以 tests/calc/baseline_v22_6/training.csv（改值前的輸入原樣）＋現行算式表重算，仍逐格等於活頁簿。
計算器不改（不另設輸入資料夾），改用 Model.compute(overrides)：基線輸入逐格覆寫；
已改由算式產生的 rl_rollout_out_tokens 以覆寫方式餵回同一個名稱；
現行新增而基線沒有的輸入，依 baseline_v22_6/training_neutral.csv 給「與 v22.6 機制相同」的值（例：trainer 閒置 0）。
現行結果表是否最新，另以現行輸入檢查（live）。
"""
import csv
import glob
import os
import re

import openpyxl
import pytest

from calc import load
from calc.model import Model

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASELINE = os.path.join(REPO, "tests", "calc", "baseline_v22_6")
WB = os.path.join(REPO, "model", "20261212_Tokenomics_v22.6.xlsx")
RTOL = 1e-9
FIRST_COL, LAST_COL, W_COL = 3, 22, 23   # C..V；W＝用途說明欄
SRC_PAT = re.compile(r"v22\.6 活頁簿 ([A-Za-z_0-9]+)!([A-Z]+[0-9]+)")


@pytest.fixture(scope="module")
def wbv():
    if not os.path.exists(WB):
        pytest.skip("找不到 v22.6 活頁簿")
    return openpyxl.load_workbook(WB, data_only=True)


@pytest.fixture(scope="module")
def wbf():
    if not os.path.exists(WB):
        pytest.skip("找不到 v22.6 活頁簿")
    return openpyxl.load_workbook(WB)


@pytest.fixture(scope="module")
def model():
    """凍結的 v22.6 輸入（以覆寫方式）＋現行算式表。"""
    from tools.training_cases import baseline_overrides, compute_with
    m = load("training", REPO)
    compute_with(m, baseline_overrides(m, BASELINE))  # 2026-12-15：共用輸入 rollout_ref_isl 也讓 perf_batch 回基線
    return m


@pytest.fixture(scope="module")
def live():
    """現行輸入＋現行算式表。"""
    m = load("training", REPO)
    m.compute()
    return m


def test_baseline_new_inputs_listed(live):
    """現行有、基線沒有的輸入，必須全部列在 training_neutral.csv（說明為何不影響活頁簿列或給中性值）；
    基線有、現行輸入表沒有的，只能是改由算式產生的 rl_rollout_out_tokens。"""
    with open(os.path.join(BASELINE, "training.csv"), encoding="utf-8") as f:
        base_names = {r["name"] for r in csv.DictReader(f)}
    with open(os.path.join(BASELINE, "training_neutral.csv"), encoding="utf-8") as f:
        neutral = {r["name"] for r in csv.DictReader(f)}
    cur = {n for n, e in live.inputs.items() if os.path.join("data", "inputs", "training.csv") in e["files"]
           or os.path.join("data", "inputs", "rollout_ref.csv") in e["files"]}  # 2026-12-15：rollout_ref_isl 搬到共用檔
    assert cur - base_names == neutral
    assert base_names - cur == {"rl_rollout_out_tokens"}
    assert "rl_rollout_out_tokens" in live.formulas


def rowmap():
    with open(os.path.join(REPO, "tests", "calc", "training_rowmap.csv"), encoding="utf-8") as f:
        return [(int(r["training_row"]), r["kind"], r["name"]) for r in csv.DictReader(f)]


def columns(wbv, model):
    """由活頁簿第 6、7 列（世代／層級索引）與 dims.csv 的順序建立 欄 → (gen, tier)。"""
    ws = wbv["Training"]
    gens = model.dim_keys["gen"]
    tier_by_idx = {1: "Luna", 2: "Sol", 3: "Astra", 4: "Terra"}  # 活頁簿層級索引慣例（Train_In C15、C36 說明）
    out = {}
    for c in range(FIRST_COL, LAST_COL + 1):
        out[c] = (gens[ws.cell(6, c).value - 1], tier_by_idx[ws.cell(7, c).value])
    return out


def same(a, b):
    if isinstance(b, str) or isinstance(a, str):
        return a == b
    if b == 0:
        return abs(a) <= 1e-300
    return abs(a - b) / abs(b) <= RTOL


def value_at(m, name, gen, tier):
    c = {"gen": gen, "tier": tier}
    return m.values[name][tuple(c[d] for d in m.dims_of(name))]


def test_columns_cover_all_gen_tier(wbv, model):
    cols = columns(wbv, model)
    assert len(set(cols.values())) == 20
    assert set(cols.values()) == {(g, t) for g in model.dim_keys["gen"] for t in model.dim_keys["tier"]}


def test_rowmap_covers_every_row_with_value(wbv):
    ws = wbv["Training"]
    mapped = {r: k for r, k, _ in rowmap()}
    for r in range(1, ws.max_row + 1):
        has = any(ws.cell(r, c).value is not None for c in range(1, W_COL + 1))
        assert (r in mapped) == has, f"Training 第 {r} 列：對照表與活頁簿不一致"
        if mapped.get(r) == "heading":
            assert all(ws.cell(r, c).value is None for c in range(FIRST_COL, LAST_COL + 1)), r
        if mapped.get(r) == "data":
            assert all(ws.cell(r, c).value is not None for c in range(FIRST_COL, LAST_COL + 1)), r


def test_dim_rows_match_dims(wbv, model):
    ws = wbv["Training"]
    cols = columns(wbv, model)
    for c, (g, t) in cols.items():
        assert ws.cell(4, c).value == model.dim_labels[("gen", g)]
        assert ws.cell(5, c).value == model.dim_labels[("tier", t)]


def test_all_cells_match(wbv, model):
    ws = wbv["Training"]
    cols = columns(wbv, model)
    bad, n, rows = [], 0, 0
    for r, kind, name in rowmap():
        if kind != "data":
            continue
        rows += 1
        for c, (g, t) in cols.items():
            want = ws.cell(r, c).value
            if isinstance(want, int) and not isinstance(want, bool):
                want = float(want)
            got = value_at(model, name, g, t)
            n += 1
            if not same(got, want):
                bad.append(f"Training 第 {r} 列 {name}[{g},{t}]：新 {got!r} vs 活頁簿 {want!r}")
    assert n == rows * 20 and rows == 110
    assert not bad, "\n".join(bad[:20]) + f"\n共 {len(bad)} 格不一致"


@pytest.mark.parametrize("row,name", [
    (53, "rl_rollout_out_tokens"), (57, "grpo_group"), (55, "rl_sample_osl"), (64, "rollout_eff"),
    (65, "rl_rollout_gpuh"), (72, "rl_trainer_gpuh"), (75, "rl_gpuh"), (78, "rl_over_pre_gpuh"),
    (79, "rl_over_pre_flops"), (106, "final_gpuh"), (120, "prog_gpuh")])
def test_key_outputs(wbv, model, row, name):
    """強化學習與最終輸出另列一次，失敗時一眼可見。"""
    ws = wbv["Training"]
    for c, (g, t) in columns(wbv, model).items():
        assert same(value_at(model, name, g, t), ws.cell(row, c).value), (name, g, t)


def test_units_match_column_b(wbv, model):
    ws = wbv["Training"]
    for r, kind, name in rowmap():
        if kind != "data":
            continue
        want = ws.cell(r, 2).value or ""
        got = (model.inputs[name]["unit"] if name in model.inputs else model.formulas[name]["unit"]) or ""
        assert got == want, f"Training 第 {r} 列 {name}：單位 {got!r} vs {want!r}"


def test_w_column_notes_kept(wbf, model):
    """W 欄（用途說明）在對應算式的 note_zh 裡逐字保留；對應到輸入的列另列於報告。"""
    ws = wbf["Training"]
    for r, kind, name in rowmap():
        w = ws.cell(r, W_COL).value
        if kind == "data" and w and name in model.formulas:
            assert w.replace("\n", " ") in model.formulas[name]["note"], (r, name)


def _input_files():
    """基線的 training.csv（段 1E 起現行檔已改值）＋全部橋接檔（未改）。"""
    return [os.path.join(BASELINE, "training.csv")] + sorted(
        glob.glob(os.path.join(REPO, "data", "inputs", "_bridge_*.csv")))


def test_inputs_equal_their_source_cells(wbv):
    """每個輸入列（含橋接）的值，等於 source 所寫活頁簿位址的值。"""
    n = 0
    for path in _input_files():
        with open(path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                m = SRC_PAT.search(row["source"])
                assert m, f"{path}：{row['name']} source 沒有活頁簿位址"
                want = wbv[m.group(1)][m.group(2)].value
                assert same(float(row["value"]), float(want)), (row["name"], m.groups())
                n += 1
    assert n > 0


def test_train_in_every_numeric_cell_migrated(wbv, wbf, model):
    """Train_In C:G 每個數值格，都有一個輸入列的 source 指向它，或是 Train_In!C44 這類算式（比對值）。"""
    cited = set()
    with open(os.path.join(BASELINE, "training.csv"), encoding="utf-8") as f:
        for row in csv.DictReader(f):
            for sh, a in SRC_PAT.findall(row["source"]):
                if sh == "Train_In":
                    cited.add(a)
    formula_cells = {"C44": "anchor_r1_rl_over_v3_pre"}
    ws = wbv["Train_In"]
    for r in range(1, ws.max_row + 1):
        for c in "CDEFG":
            v = ws[f"{c}{r}"].value
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                a = f"{c}{r}"
                if a in formula_cells:
                    assert same(model.values[formula_cells[a]][()], v)
                else:
                    assert a in cited, f"Train_In!{a}={v} 沒有對應輸入"


def test_results_file_up_to_date(live):
    header, rows = live.result_rows()
    with open(live.results_path(), encoding="utf-8") as f:
        on_disk = list(csv.reader(f))
    assert on_disk[0] == header
    assert on_disk[1:] == [[str(x) for x in r] for r in rows], \
        "data/results/training.csv 未更新：請跑 python -m calc build training"


def _names():
    with open(os.path.join(REPO, "data", "names", "training.csv"), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_names_map_resolves(model):
    rows = _names()
    assert rows
    for r in rows:
        n = r["name"]
        assert n in model.formulas or n in model.inputs or n in model.dim_keys, r
        for part in filter(None, r["select"].split(",")):
            d, k = part.split("=")
            assert d in model.dims_of(n) and k in model.dim_keys[d], r


def test_names_cover_workbook(wbf):
    """活頁簿中指向 Training／Train_In 的具名範圍，以及讀 Training／Train_In 的 Interface 列上的具名範圍，全部在對照表。"""
    have = {r["ext_name"] for r in _names()}
    dn = wbf.defined_names
    rows = set()
    ws = wbf["Interface"]
    for row in ws.iter_rows():
        for c in row:
            if isinstance(c.value, str) and ("Training!" in c.value or "Train_In!" in c.value):
                rows.add(c.row)
    rows |= {r + 0 for r in rows}
    want = set()
    for n in dn:
        t = dn[n].attr_text
        if t.startswith("Training!") or t.startswith("Train_In!"):
            want.add(n)
        m = re.match(r"'?Interface'?!\$?[A-Z]+\$?(\d+)", t)
        if m and int(m.group(1)) in rows:
            want.add(n)
    # D81／D82（世代名稱）讀的是 C81／C82
    want |= {n for n in dn if dn[n].attr_text in ("Interface!$D$81", "Interface!$D$82")}
    missing = want - have
    assert not missing, sorted(missing)


def test_perf_module_still_builds():
    """新增的橋接表會被每個模組讀入：perf 模組必須照常通過檢查且結果不變。"""
    m = load("perf", REPO)
    m.compute()
    header, rows = m.result_rows()
    with open(m.results_path(), encoding="utf-8") as f:
        assert list(csv.reader(f))[1:] == [[str(x) for x in r] for r in rows]


def test_no_numbers_in_extract_tool():
    """抽取工具只含位址表：出現的整數只能是列號、欄位換算與世代／層級索引，沒有小數參數。"""
    import ast
    tree = ast.parse(open(os.path.join(REPO, "tools", "textdb_extract_training.py"), encoding="utf-8").read())
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, float):
            raise AssertionError(f"第 {node.lineno} 行有小數 {node.value}")
    assert isinstance(Model, type)
