"""搬家驗收（段 F1）：生產折減複本組上半五頁 vs v22.6 活頁簿（LibreOffice 重算後存檔的值）。

五頁：Perf_Prod、Perf_Batch_Prod、Training_Prod、Unit_Cost_Prod（各一個模組）、Interface_Prod（不另成模組，只做對應）。
對照表 tests/calc/textdb_prodf1_cellmap.csv（由 tools/textdb_extract_prodF1.py 產生）：五頁每一個公式格 → 模組、name、維度鍵、狀態。
狀態：ok＝左半（套上生產折減）由模組的算式算出；
     selfcheck＝右半自我檢查副本（折減改回 Serving!C18）：把模組的折減開關換回 serving.sv_prod_derate 重算後比對；
     pass＝Interface_Prod 上單純轉接的格（值＝對到的模組名稱）；
     pass_calc＝Interface_Prod 第 60、69、78 列（研發計畫成本＝training_prod 的研發計畫 GPU 小時 × unit_cost 的每 GPU 小時持有成本 ÷ 1e6；
               算式留給段 F2 的 amortize_prod，這裡只用兩個模組的值相乘核對）；
     hdr＝表頭與索引的轉接（=主頁!同一格），值等於主頁該格。
比對用 v22.6 基線：整棵上游以 tests/calc/baseline_v22_6 的基線輸入重算；兩棵樹（折減開、折減關）整個檔各只算一次。
"""
import csv
import os
import re
import subprocess
import sys

import openpyxl
import pytest

from calc import load
from test_textdb_2e import BASELINE, REPO, WB, _is_formula, _rows, _want, same, value_at

CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_prodf1_cellmap.csv")
PAGE = {"perf_prod": "Perf_Prod", "perf_batch_prod": "Perf_Batch_Prod", "training_prod": "Training_Prod",
        "unit_cost_prod": "Unit_Cost_Prod"}
MAIN = {"perf_prod": "perf", "perf_batch_prod": "perf_batch", "training_prod": "training",
        "unit_cost_prod": "unit_cost"}
FACE = "Interface_Prod"
MODS = list(PAGE)
SWITCH_MODS = ("perf_prod", "perf_batch_prod")
# 活頁簿的公式格數（規劃書第 6 節）與各狀態的格數
N_FORMULA = {"Perf_Prod": 884, "Perf_Batch_Prod": 764, "Training_Prod": 764, "Unit_Cost_Prod": 574, FACE: 487}
N_STATUS = {
    "Perf_Prod": {"ok": 360, "selfcheck": 360, "hdr": 164},
    "Perf_Batch_Prod": {"ok": 300, "selfcheck": 300, "hdr": 164},
    "Training_Prod": {"ok": 300, "selfcheck": 300, "hdr": 164},
    "Unit_Cost_Prod": {"ok": 240, "selfcheck": 240, "hdr": 94},
    FACE: {"pass": 135, "pass_calc": 45, "selfcheck": 180, "hdr": 127},
}
# 覆寫的名稱（與主模組不同的列）：折減開關、讀 _Prod 上游的連結名稱
OVERRIDE = {
    "perf_prod": {"prod_derate": "serving.sv_prod_derate_x1"},
    "perf_batch_prod": {"prod_derate": "serving.sv_prod_derate_x1"},
    "training_prod": {"pb_gpu_s_per_m_decode": "perf_batch_prod.gpu_s_per_m_decode",
                      "pb_gpu_s_per_m_prefill": "perf_batch_prod.gpu_s_per_m_prefill"},
    "unit_cost_prod": {"uc_gpu_s_fresh": "perf_prod.gpu_s_per_m_prefill",
                       "uc_gpu_s_decode": "perf_prod.gpu_s_per_m_decode"},
}
N_REUSE = {"perf_prod": 17, "perf_batch_prod": 14, "training_prod": 13, "unit_cost_prod": 2}


def _compute_tree(m, training_cases, derate_off):
    """把 m 的整棵上游換成 v22.6 基線並算出 m（做法同段 2E 的 _to_baseline，另加「折減關」）。
    derate_off：perf_prod、perf_batch_prod 的折減開關換回 serving.sv_prod_derate（Serving!C18）。"""
    for name in list(m.ext):
        if name == "perf":
            p = load("perf", REPO, inputs_dir=BASELINE)
            p.compute()
            m.ext[name] = p
        else:
            _compute_tree(m.ext[name], training_cases, derate_off)
    if m.module == "training":
        m.compute(training_cases.baseline_overrides(m, BASELINE))
    elif derate_off and m.module in SWITCH_MODS:
        sv = m.ext["serving"]
        ov = training_cases.baseline_overrides(m, BASELINE)  # 2026-12-15：共用輸入 rollout_ref_isl 回基線
        ov["prod_derate"] = {(): sv.values["sv_prod_derate"][()]}
        m.compute(ov)
    else:
        m.compute(training_cases.baseline_overrides(m, BASELINE))


def _tree(derate_off):
    sys.path.insert(0, os.path.join(REPO, "tools"))
    import training_cases
    out = {}
    for mod in MODS:
        m = load(mod, REPO)
        _compute_tree(m, training_cases, derate_off)
        out[mod] = m
    return out


@pytest.fixture(scope="module")
def wb():
    if not os.path.exists(WB):
        pytest.skip("找不到 v22.6 活頁簿")
    return openpyxl.load_workbook(WB, data_only=True)


@pytest.fixture(scope="module")
def wbf():
    if not os.path.exists(WB):
        pytest.skip("找不到 v22.6 活頁簿")
    return openpyxl.load_workbook(WB)


@pytest.fixture(scope="module")
def on():
    """v22.6 基線、折減開（左半）。"""
    return _tree(False)


@pytest.fixture(scope="module")
def off():
    """v22.6 基線、折減關（右半自我檢查副本）。"""
    return _tree(True)


@pytest.fixture(scope="module")
def live():
    out = {}
    for mod in MODS:
        m = load(mod, REPO)
        m.compute()
        out[mod] = m
    return out


@pytest.fixture(scope="module")
def cm():
    rows = _rows(CELLMAP)
    for r in rows:
        r["_coords"] = dict(p.split("=") for p in r["coords"].split(";")) if r["coords"] else {}
    return rows


@pytest.mark.parametrize("sheet", list(N_FORMULA))
def test_cellmap_covers_every_formula(wbf, cm, sheet):
    """每頁每一個公式格都在對照表；頁上沒有數值常數格；各狀態的格數。"""
    rows = [r for r in cm if r["sheet"] == sheet]
    mapped = {r["cell"] for r in rows}
    assert len(mapped) == len(rows), "對照表同一格出現兩次"
    ws = wbf[sheet]
    formulas = {c.coordinate for row in ws.iter_rows() for c in row if _is_formula(c.value)}
    consts = [c.coordinate for row in ws.iter_rows() for c in row
              if isinstance(c.value, (int, float)) and not isinstance(c.value, bool)]
    assert not consts, f"{sheet} 有數值常數格：{consts}"
    assert mapped == formulas
    assert len(formulas) == N_FORMULA[sheet]
    st = {}
    for r in rows:
        st[r["status"]] = st.get(r["status"], 0) + 1
    assert st == N_STATUS[sheet]


def _compare(wb, rows, models):
    bad, n, ntext = [], 0, 0
    for r in rows:
        want, got = _want(wb, r["sheet"], r["cell"]), value_at(models[r["module"]], r["name"], r["_coords"])
        n += 1
        ntext += isinstance(want, str)
        if not same(got, want):
            bad.append(f"{r['sheet']}!{r['cell']} {r['module']}.{r['name']}{r['_coords']}：新 {got!r} vs 活頁簿 {want!r}")
    return bad, n, ntext


@pytest.mark.parametrize("mod", MODS)
def test_left_half_matches(wb, cm, on, mod):
    """左半（套上生產折減）：每一格數值相對誤差 ≤ 1e-9、文字逐字相同。"""
    rows = [r for r in cm if r["sheet"] == PAGE[mod] and r["status"] == "ok"]
    assert {r["module"] for r in rows} == {mod}
    bad, n, _ = _compare(wb, rows, on)
    assert n == N_STATUS[PAGE[mod]]["ok"]
    assert not bad, "\n".join(bad[:30]) + f"\n共 {len(bad)} 格不一致（比對 {n} 格）"


@pytest.mark.parametrize("mod", MODS)
def test_selfcheck_half_matches(wb, cm, off, mod):
    """右半（自我檢查副本，折減改回 Serving!C18）：把折減開關換回去重算，每一格等於活頁簿。"""
    rows = [r for r in cm if r["sheet"] == PAGE[mod] and r["status"] == "selfcheck"]
    bad, n, _ = _compare(wb, rows, off)
    assert n == N_STATUS[PAGE[mod]]["selfcheck"]
    assert not bad, "\n".join(bad[:30]) + f"\n共 {len(bad)} 格不一致（比對 {n} 格）"


def test_text_cells_present(wb, cm, on):
    """文字結果（「是」「否」「SLO 不可達」「TTFT 不可達」）有被比到：左半四頁合計的文字格數。"""
    rows = [r for r in cm if r["status"] == "ok"]
    _, n, ntext = _compare(wb, rows, on)
    assert n == 1200
    want = sum(isinstance(wb[r["sheet"]][r["cell"]].value, str) for r in rows)
    assert ntext == want and ntext >= 40, ntext


def test_interface_prod_passthrough(wb, cm, on, off):
    """Interface_Prod：轉接格＝對到的模組名稱；第 60、69、78 列＝研發計畫 GPU 小時 × 每 GPU 小時持有成本 ÷ 1e6（文字照傳）。"""
    n = {"pass": 0, "pass_calc": 0, "selfcheck": 0}
    bad = []
    for r in cm:
        if r["sheet"] != FACE or r["status"] == "hdr":
            continue
        models = off if r["status"] == "selfcheck" else on
        got = value_at(models[r["module"]], r["name"], r["_coords"])
        m = re.fullmatch(r"Training_Prod!([A-Z]+\d+) × unit_cost\.([a-z0-9_]+)\[(.+)\] ÷ 1000000", r["note_zh"])
        if m:
            uc = models["unit_cost_prod"].ext["unit_cost"]
            co = dict(p.split("=") for p in m.group(3).split(";"))
            assert co["gen"] == r["_coords"]["gen"]
            if not isinstance(got, str):
                got = got * value_at(uc, m.group(2), co) / 1000000
        else:
            assert r["status"] != "pass_calc"
        n["pass_calc" if (m and r["status"] != "selfcheck") else r["status"]] += 1
        want = _want(wb, FACE, r["cell"])
        if not same(got, want):
            bad.append(f"{FACE}!{r['cell']}：新 {got!r} vs 活頁簿 {want!r}")
    assert n == {"pass": 135, "pass_calc": 45, "selfcheck": 180}
    assert not bad, "\n".join(bad[:30]) + f"\n共 {len(bad)} 格不一致"


def test_header_cells_forward_main_page(wb, wbf, cm):
    """表頭與索引（第 4–7 列與 A、B 欄）：公式是 =主頁!同一格，值等於主頁該格。"""
    n = 0
    for r in cm:
        if r["status"] != "hdr":
            continue
        assert wbf[r["sheet"]][r["cell"]].value == "=" + r["note_zh"], r
        sh, cell = r["note_zh"].split("!")
        assert wb[r["sheet"]][r["cell"]].value == wb[sh][cell].value, r
        n += 1
    assert n == 164 * 3 + 94 + 127


@pytest.mark.parametrize("mod", MODS)
def test_derate_off_equals_main_module(off, mod):
    """折減關：每個模組鏈上的名稱都等於主模組的同名值（活頁簿 Checks X1 的文字資料庫版）。"""
    m = off[mod]
    main = m.ext[MAIN[mod]]
    n = 0
    for name, f in m.formulas.items():
        if not (f["reused_from"] or name in OVERRIDE[mod]):
            continue
        for co, got in m.values[name].items():
            coords = dict(zip(f["dims"], co))
            if mod == "perf_prod":
                ru = coords.get("gen") == "RubinUltra"
                mn = name + "_ru" if ru and name + "_ru" in main.values else name
                key = tuple(coords["tier"] if d == "tier" else coords["gen"] for d in main.dims_of(mn))
                want = main.values[mn][key]
            else:
                want = main.values[name][tuple(coords[d] for d in main.dims_of(name))]
            assert same(got, want), (mod, name, coords, got, want)
            n += 1
    assert n > 0


@pytest.mark.parametrize("mod", MODS)
def test_formula_table_shape(on, mod):
    """算式表只有三種列：沿用主模組（@）、覆寫（明列的幾個）、讀主模組同名值的轉接；沒有輸入、沒有橋接。"""
    m = on[mod]
    main = load(MAIN[mod], REPO)
    assert not m.inputs
    reused = {n: f for n, f in m.formulas.items() if f["reused_from"]}
    assert len(reused) == N_REUSE[mod]
    for n, f in reused.items():
        assert f["reused_from"] == f"{MAIN[mod]}.{n}" and f["expr"] == main.formulas[n]["expr"]
    for n, expr in OVERRIDE[mod].items():
        assert m.formulas[n]["expr"] == expr and not m.formulas[n]["reused_from"]
    rest = set(m.formulas) - set(reused) - set(OVERRIDE[mod])
    for n in rest:
        e = m.formulas[n]["expr"]
        if mod == "perf_prod" and "chip" in main.dims_of(n):
            assert e == f'where(gen == "RubinUltra", perf.{n}_ru, perf.{n})'
        else:
            assert e == f"{MAIN[mod]}.{n}"
    assert not os.path.exists(os.path.join(REPO, "data", "inputs", f"{mod}_bridge.csv"))
    reg = {r["module"]: r for r in _rows(os.path.join(REPO, "data", "modules.csv"))}[mod]
    assert reg["bridges"] == "" and reg["inputs"] == ""
    owner = [r for r in _rows(os.path.join(REPO, "data", "names", "_sheet_owner.csv")) if r["sheet"] == PAGE[mod]]
    assert [r["module"] for r in owner] == [mod]


def test_reused_formulas_have_no_cross_module_refs(on):
    """沿用的算式不含跨模組引用（否則沿用過來仍會讀到未折減的上游）。"""
    from calc.expr import refs
    for mod in MODS:
        for n, f in on[mod].formulas.items():
            if f["reused_from"]:
                assert not [rn for _, rn, _ in refs(f["ast"]) if "." in rn], (mod, n)


def test_switch_is_ctl_prod_derate(wbf, on):
    """折減開關＝CTL_ProdDerate＝Serving!C28＝serving.sv_prod_derate_x1；主頁讀的是 Serving!C18＝serving.sv_prod_derate。"""
    assert wbf.defined_names["CTL_ProdDerate"].attr_text == "Serving!$C$28"
    sv = {r["name"]: r for r in _rows(os.path.join(REPO, "data", "inputs", "serving.csv"))}
    assert "v22.6 活頁簿 Serving!C28" in sv["sv_prod_derate_x1"]["source"]
    assert "v22.6 活頁簿 Serving!C18" in sv["sv_prod_derate"]["source"]
    for mod in SWITCH_MODS:
        m = on[mod]
        assert m.values["prod_derate"][()] == m.ext["serving"].values["sv_prod_derate_x1"][()]
        assert wbf[PAGE[mod]]["C50"].value == "=CTL_ProdDerate" and wbf[PAGE[mod]]["X50"].value == "=Serving!$C$18"


def test_module_graph(on):
    """模組之間的讀取方向：training_prod → perf_batch_prod；unit_cost_prod → perf_prod；都不讀 cap_in、alloc 等下游模組。"""
    assert set(on["perf_prod"].ext) == {"perf", "serving"}
    assert set(on["perf_batch_prod"].ext) == {"perf_batch", "serving"}
    assert set(on["training_prod"].ext) == {"training", "perf_batch_prod"}
    assert set(on["unit_cost_prod"].ext) == {"unit_cost", "perf_prod"}
    seen = set()

    def walk(m):
        for n, c in m.ext.items():
            if n not in seen:
                seen.add(n)
                walk(c)
    for mod in MODS:
        walk(on[mod])
    assert not seen & {"cap_in", "cap_in_px", "alloc", "alloc_in", "fleet_1gw", "amortize", "theory_rev",
                       "price_frontier"}, seen


@pytest.mark.parametrize("mod", MODS)
def test_results_file_up_to_date(live, mod):
    m = live[mod]
    header, rows = m.result_rows()
    with open(m.results_path(), encoding="utf-8", newline="") as f:
        got = list(csv.reader(f))
    assert got[0] == header and got[1:] == rows, f"data/results/{mod}.csv 與現況不一致，請重跑 python -m calc build {mod}"
    assert not m.warnings


def test_extract_tool_is_rerunnable():
    """重跑抽取工具：資料檔逐字不變（modules、_sheet_owner 只追加或就地更新自己的列）。"""
    files = ["data/dims.csv", "data/modules.csv", "data/names/_sheet_owner.csv", "tests/calc/textdb_prodf1_cellmap.csv"]
    for mod in MODS:
        files += [f"data/inputs/{mod}.csv", f"data/formulas/{mod}.csv", f"data/names/{mod}.csv"]
    before = {p: open(os.path.join(REPO, p), encoding="utf-8").read() for p in files}
    try:
        subprocess.run([sys.executable, os.path.join(REPO, "tools", "textdb_extract_prodF1.py")], check=True,
                       capture_output=True)
        after = {p: open(os.path.join(REPO, p), encoding="utf-8").read() for p in files}
    finally:
        for p, t in before.items():
            with open(os.path.join(REPO, p), "w", encoding="utf-8") as f:
                f.write(t)
    assert after == before
