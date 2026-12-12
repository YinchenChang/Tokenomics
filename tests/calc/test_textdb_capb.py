"""搬家驗收（段 B）：Cap_In B 段（cap_in_b）與 Alloc_In κ 推導表中讀 Alloc、Sens_Perf 的格（alloc_in_b）vs v22.6 活頁簿（LibreOffice 重算後存檔的值）。

對照表 tests/calc/textdb_capb_cellmap.csv（由 tools/textdb_extract_capb.py 產生）：活頁簿每一格 → 模組、name、維度鍵、狀態。
狀態：ok＝由新模組的算式算出；face＝L1 上的格，公式已就地翻成本模組的算式，逐格都比。
覆蓋仍由段 2C 的測試負責（搬走的格在段 2C 對照表標 moved；本檔檢查兩邊一致、搬走的格不再出現在橋接檔）。
比對用 v22.6 基線：整棵上游以 tests/calc/baseline_v22_6 的基線輸入重算（沿用段 A 測試的做法）。
"""
import csv
import os
import re

import openpyxl
import pytest

from calc import load
from test_textdb_alloca import baseline_model, same, value_at, _want, _rows

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WB = os.path.join(REPO, "model", "20261212_Tokenomics_v22.6.xlsx")
CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_capb_cellmap.csv")
CELLMAP_2C = os.path.join(REPO, "tests", "calc", "textdb_2c_cellmap.csv")
MODS = ["cap_in_b", "alloc_in_b"]
SRC = {"cap_in_b": ("cap_in", "Cap_In"), "alloc_in_b": ("alloc_in", "Alloc_In")}
SRC_ADDR = re.compile(r"v22\.6 活頁簿 ([A-Za-z_0-9]+)!([A-Z]+[0-9]+)")
ROW_268 = {"C268", "D268", "E268", "F268"}                 # 整列由 cap_in 移到 cap_in_b
# 自我檢查的殘差格（活頁簿為 0；新程式因浮點運算順序算出 1e-16 量級）：只這兩個名稱改用絕對誤差 ≤ 1e-12
# （兩格在活頁簿的說明都寫「應為 0；容差 1e-9」）。其他格照 1e-9 相對誤差、活頁簿為 0 時須為 0。段 2D-2 有同型前例。
RESIDUAL_ABS = {"ci_r252": 1e-12, "ci_r256": 1e-12}        # Cap_In C252（GW(τ) 對 AL_ServeGW 的相對差）、C256（恆等式驗算差）
EARLIER = ["cap_in", "price_frontier", "cap_in_px", "alloc", "alloc_in", "theory_rev", "sens_perf"]   # 排在本段模組之前的模組


@pytest.fixture(scope="module")
def wb():
    if not os.path.exists(WB):
        pytest.skip("找不到 v22.6 活頁簿")
    return openpyxl.load_workbook(WB, data_only=True)


@pytest.fixture(scope="module")
def models():
    return {m: baseline_model(m) for m in MODS}


@pytest.fixture(scope="module")
def live():
    out = {}
    for m in MODS:
        mod = load(m, REPO)
        mod.compute()
        out[m] = mod
    return out


def cellmap():
    rows = _rows(CELLMAP)
    for r in rows:
        r["_coords"] = dict(p.split("=") for p in r["coords"].split(";")) if r["coords"] else {}
    return rows


@pytest.mark.parametrize("mod", MODS)
def test_all_cells_match(wb, models, mod):
    """數值相對誤差 ≤ 1e-9、文字（例「SLO 不可達」）逐字相同；含 L1 上就地翻成算式的格。"""
    m = models[mod]
    bad, n = [], 0
    for r in cellmap():
        if r["module"] != mod:
            continue
        assert r["status"] in ("ok", "face") and (r["status"] == "face") == (r["sheet"] in ("Interface", "L1")), r
        want = _want(wb, r["sheet"], r["cell"])
        got = value_at(m, r["name"], r["_coords"])
        n += 1
        if r["name"] in RESIDUAL_ABS and want == 0:
            assert isinstance(got, float) and abs(got) <= RESIDUAL_ABS[r["name"]], (r["name"], got)
            continue
        if not same(got, want):
            bad.append(f"{r['sheet']}!{r['cell']} {r['name']}{r['_coords']}：新 {got!r} vs 活頁簿 {want!r}")
    assert n > 0
    assert not bad, "\n".join(bad[:30]) + f"\n共 {len(bad)} 格不一致（比對 {n} 格）"


def test_cell_counts():
    """段 B 的格數：cap_in_b 187 格（Cap_In）＋30 格（L1）；alloc_in_b 9 格。數字變了表示搬的範圍變了，要一併更新報告。
    段 F2：_Prod 複本頁與 Alloc H 節搬完後，等它們的 32 格（28 個數值＋4 個文字）由同一個工具機械解凍 → Cap_In 219 格；
    另加 L1 D91（L1_PriceRealFleet）→ L1 31 格。"""
    cm = cellmap()
    n = lambda mod, st: sum(1 for r in cm if r["module"] == mod and r["status"] == st)  # noqa: E731
    assert (n("cap_in_b", "ok"), n("cap_in_b", "face"), n("alloc_in_b", "ok"), n("alloc_in_b", "face")) == (219, 31, 9, 0)


def test_text_results_computed(wb, models):
    """文字結果由算式產生、逐字相同（不是凍結）。"""
    n = 0
    for r in cellmap():
        want = wb[r["sheet"]][r["cell"]].value
        if isinstance(want, str):
            assert value_at(models[r["module"]], r["name"], r["_coords"]) == want
            assert r["name"] in models[r["module"]].formulas
            n += 1
    assert n > 0


@pytest.mark.parametrize("mod", MODS)
def test_moved_cells_consistent(mod):
    """本段的格＝段 2C 對照表標「moved 到本模組」的格；它們不再出現在原模組的橋接檔；仍凍結的格都還在橋接檔。"""
    src, sheet = SRC[mod]
    mine = {r["cell"] for r in cellmap() if r["module"] == mod and r["sheet"] == sheet}
    cm2c = [r for r in _rows(CELLMAP_2C) if r["module"] == src]
    moved = {r["cell"] for r in cm2c if r["status"] == "moved" and f"{mod}." in r["note_zh"]}
    assert mine == moved and mine
    bridge = {SRC_ADDR.search(r["source"]).group(2) for r in _rows(os.path.join(REPO, "data", "inputs", f"{src}_bridge.csv"))}
    assert not (mine & bridge)
    assert bridge == {r["cell"] for r in cm2c if r["status"] == "bridge"}


def test_row_268_moved_out_of_cap_in():
    """Cap_In 第 268 列整列在 cap_in_b（名稱 ci_r268，mper 四個鍵）；cap_in 不再有這個名稱。"""
    mine = {r["cell"]: r for r in cellmap() if r["module"] == "cap_in_b"}
    assert ROW_268 <= set(mine) and {mine[c]["name"] for c in ROW_268} == {"ci_r268"}
    for kind in ("formulas", "inputs"):
        assert not [r for r in _rows(os.path.join(REPO, "data", kind, "cap_in.csv")) if r["name"].startswith("ci_r268")]
    assert not [r for r in _rows(os.path.join(REPO, "data", "inputs", "cap_in_bridge.csv")) if r["name"].startswith("ci_r268")]
    assert not [r for r in _rows(os.path.join(REPO, "data", "results", "cap_in.csv")) if r["name"] == "ci_r268"]


def test_no_bridge_and_no_module_cycle():
    """兩個模組都沒有橋接檔與輸入以外的凍結值；排在前面的模組（含 alloc、cap_in_px）都不讀本段的模組。"""
    for mod in MODS:
        assert not os.path.exists(os.path.join(REPO, "data", "inputs", f"{mod}_bridge.csv"))
    for early in EARLIER:
        text = " ".join(r["expr"] for r in _rows(os.path.join(REPO, "data", "formulas", f"{early}.csv")))
        for mod in MODS:
            assert f"{mod}." not in text, f"{early} 讀了 {mod}（模組循環）"
    cb = " ".join(r["expr"] for r in _rows(os.path.join(REPO, "data", "formulas", "cap_in_b.csv")))
    assert "alloc_in_b." not in cb
    assert "alloc." in cb                                    # 確實讀 alloc（B 段的定義）


@pytest.mark.parametrize("mod", MODS)
def test_inputs_are_src_operands_only(mod):
    """本段模組沒有從活頁簿抄來的常數；輸入只有 SRC 運算元（值等於 SRC 表）。"""
    for row in _rows(os.path.join(REPO, "data", "inputs", f"{mod}.csv")):
        assert "_src_" in row["name"] and row["source"].startswith("SRC_"), row["name"]


@pytest.mark.parametrize("mod", MODS)
def test_results_file_up_to_date(live, mod):
    m = live[mod]
    header, rows = m.result_rows()
    with open(m.results_path(), encoding="utf-8") as f:
        on_disk = list(csv.reader(f))
    assert on_disk[0] == header
    assert on_disk[1:] == [[str(x) for x in r] for r in rows], f"data/results/{mod}.csv 未更新"


def test_names_map_resolves(live):
    m = live["cap_in_b"]
    rows = _rows(os.path.join(REPO, "data", "names", "cap_in_b.csv"))
    assert rows
    for r in rows:
        assert r["name"] in m.formulas, r
        for part in filter(None, r["select"].split(",")):
            d, k = part.split("=")
            assert d in m.dims_of(r["name"]) and k in m.dim_keys[d], r


def test_l1_mapi_lo_defined_in_cap_in_b():
    """段 A 報告指出的 L1_MAPI 低／高（L1 E80、F80；讀 Cap_In 第 144 列、又被 Cap_In B 段回讀）定義在 cap_in_b 之內。"""
    fx = {r["name"]: r["expr"] for r in _rows(os.path.join(REPO, "data", "formulas", "cap_in_b.csv"))}
    assert "l1_mapi_lo" in fx and "l1_mapi_hi" in fx
    assert any(re.search(r"(?<![a-z0-9_.])l1_mapi_lo(?![a-z0-9_])", x) for n, x in fx.items() if n != "l1_mapi_lo")
