"""搬家驗收（段 A）：Cap_In 牌價回讀（cap_in_px）與 Alloc 計算核心（alloc）vs v22.6 活頁簿（LibreOffice 重算後存檔的值）。

對照表 tests/calc/textdb_alloca_cellmap.csv（由 tools/textdb_extract_alloca.py 產生）：活頁簿每一格 → 模組、name、維度鍵、狀態。
狀態：ok＝由新模組算出（輸入或算式）；face＝Interface／L1 上的格，公式已就地翻成本模組的算式（含同列重複格），逐格都比；
     label＝文字表頭（dims.csv 的標籤）；index＝版面索引（由維度或名稱字尾取代）；text＝表頭或說明文字。
覆蓋檢查獨立於抽取工具：Alloc 第 4–76、118–174、1381–1397 列「每一個數值常數格與每一個公式格」都必須在對照表；
Cap_In 的覆蓋仍由段 2C 的測試負責（搬走的格在段 2C 對照表標 moved，本檔檢查兩邊一致）。
比對用 v22.6 基線：上游 training、perf 在搬家後已改值，先以 tests/calc/baseline_v22_6 的基線輸入重算整棵上游。
"""
import csv
import os
import re
import sys

import openpyxl
import pytest

from calc import load

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WB = os.path.join(REPO, "model", "20261212_Tokenomics_v22.6.xlsx")
CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_alloca_cellmap.csv")
CELLMAP_2C = os.path.join(REPO, "tests", "calc", "textdb_2c_cellmap.csv")
RTOL = 1e-9
MODS = ["cap_in_px", "alloc"]
BASELINE = os.path.join(REPO, "tests", "calc", "baseline_v22_6")
SRC_ADDR = re.compile(r"v22\.6 活頁簿 ([A-Za-z_0-9]+)!([A-Z]+[0-9]+)")
ALLOC_ROWS = [(4, 76), (118, 174), (1381, 1397)]          # 本段負責的列區段（A–F、I–L、N、Q 節）
ALLOC_EXTRA = {"C192", "C194", "C201", "C203"}             # O 節的 4 個區間端點常數
ALLOC_NOT_MOVED = [(78, 116), (176, 1379)]                 # G、H、O、P 節：本段不搬
KEPT_IN_CAP_IN = {"D268", "E268", "F268"}                  # 段 A 時留在 cap_in_bridge；段 B 起整列（含 C 欄）移到 cap_in_b


def _to_baseline(m, training_cases, done):
    for name in list(m.ext):
        if name == "perf":
            if "perf" not in done:
                p = load("perf", REPO, inputs_dir=BASELINE)
                p.compute()
                done["perf"] = p
            m.ext[name] = done["perf"]
            continue
        child = m.ext[name]
        if id(child) in done:
            continue
        done[id(child)] = True
        _to_baseline(child, training_cases, done)
        if name == "training":
            child.compute(training_cases.baseline_overrides(child, BASELINE))
        else:
            child.compute(training_cases.baseline_overrides(child, BASELINE))  # 2026-12-15：共用輸入 rollout_ref_isl 回基線


def baseline_model(mod):
    sys.path.insert(0, os.path.join(REPO, "tools"))
    import training_cases
    bdir = os.path.join(REPO, "tests", "calc", "baseline_v22_6")
    # 2026-12-13：alloc 的區間端點輸入（al_rng_*）已重產；與活頁簿比對時讀 v22.6 凍結副本
    m = load(mod, REPO, inputs_dir=bdir) if os.path.exists(os.path.join(bdir, f"{mod}.csv")) else load(mod, REPO)
    _to_baseline(m, training_cases, {})
    m.compute()
    return m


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


def _rows(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def cellmap():
    rows = _rows(CELLMAP)
    for r in rows:
        r["_coords"] = dict(p.split("=") for p in r["coords"].split(";")) if r["coords"] else {}
    return rows


def same(a, b):
    if isinstance(b, str) or isinstance(a, str):
        return a == b
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    if b == 0:
        return abs(a) <= 1e-300
    return abs(a - b) / abs(b) <= RTOL


def value_at(m, name, coords):
    return m.values[name][tuple(coords[d] for d in m.dims_of(name))]


def _want(wb, sheet, cell):
    v = wb[sheet][cell].value
    if isinstance(v, int) and not isinstance(v, bool):
        v = float(v)
    return v


def _is_formula(v):
    return isinstance(v, str) and v.startswith("=")


def _row(cell):
    return int(re.sub("[A-Z]", "", cell))


def test_alloc_core_rows_fully_covered(wbf):
    rows = [r for r in cellmap() if r["sheet"] == "Alloc"]
    mapped = {r["cell"] for r in rows}
    assert len(mapped) == len(rows), "對照表同一格出現兩次"
    miss = []
    for row in wbf["Alloc"].iter_rows():
        for c in row:
            v = c.value
            inside = any(a <= c.row <= b for a, b in ALLOC_ROWS) or c.coordinate in ALLOC_EXTRA
            if inside and ((isinstance(v, (int, float)) and not isinstance(v, bool)) or _is_formula(v)):
                if c.coordinate not in mapped:
                    miss.append(c.coordinate)
    assert not miss, f"Alloc 核心有數值或公式、但對照表沒有的格：{miss}"
    assert not [a for a in mapped if wbf["Alloc"][a].value is None]
    stray = [a for a in mapped if any(lo <= _row(a) <= hi for lo, hi in ALLOC_NOT_MOVED) and a not in ALLOC_EXTRA]
    assert not stray, f"G、H、O、P 節本段不搬，卻出現在對照表：{stray}"


@pytest.mark.parametrize("mod", MODS)
def test_all_cells_match(wb, models, mod):
    """數值相對誤差 ≤ 1e-9、文字（例「SLO 不可達」「無區間」）逐字相同；含 Interface／L1 上就地翻成算式的格。"""
    m = models[mod]
    bad, n, nf = [], 0, 0
    for r in cellmap():
        if r["module"] != mod or r["status"] not in ("ok", "face"):
            continue
        assert (r["status"] == "face") == (r["sheet"] in ("Interface", "L1")), r
        want = _want(wb, r["sheet"], r["cell"])
        got = value_at(m, r["name"], r["_coords"])
        n += 1
        if not same(got, want):
            bad.append(f"{r['sheet']}!{r['cell']} {r['name']}{r['_coords']}：新 {got!r} vs 活頁簿 {want!r}")
    assert n > 0
    assert not bad, "\n".join(bad[:30]) + f"\n共 {len(bad)} 格不一致（比對 {n} 格）"


def test_text_results_present(wb, models):
    """文字結果確實以算式產生、逐字相同（不是凍結）：Alloc C123、L1 E120／F120。"""
    assert models["alloc"].values["al_unavail_txt"][()] == wb["Alloc"]["C123"].value == "SLO 不可達"
    assert models["cap_in_px"].values["l1_m_fy2026_lo"][()] == wb["L1"]["E120"].value == "無區間"
    assert "al_unavail_txt" in models["alloc"].formulas


def test_moved_cap_in_cells_consistent():
    """cap_in_px 的 Cap_In 格＝段 2C 對照表標 moved 的格；它們不再出現在 cap_in_bridge；保留的三格仍在。"""
    mine = {r["cell"] for r in cellmap() if r["module"] == "cap_in_px" and r["sheet"] == "Cap_In"}
    moved = {r["cell"] for r in _rows(CELLMAP_2C) if r["module"] == "cap_in" and r["status"] == "moved"}
    moved = {r["cell"] for r in _rows(CELLMAP_2C) if r["module"] == "cap_in" and r["status"] == "moved"
             and "cap_in_px." in r["note_zh"]}
    assert mine == moved and len(mine) > 0
    bridge = {SRC_ADDR.search(r["source"]).group(2) for r in _rows(os.path.join(REPO, "data", "inputs", "cap_in_bridge.csv"))}
    assert not (mine & bridge)
    assert not (KEPT_IN_CAP_IN & bridge)                   # 段 B：第 268 列已不在橋接檔
    capb = {r["cell"] for r in _rows(os.path.join(REPO, "tests", "calc", "textdb_capb_cellmap.csv")) if r["module"] == "cap_in_b"}
    assert KEPT_IN_CAP_IN <= capb


def test_no_bridge_and_no_module_cycle():
    """兩個模組都沒有橋接檔；cap_in_px 不讀 alloc（排在 alloc 之前），兩者都不讀尚未存在的模組。"""
    for mod in MODS:
        assert not os.path.exists(os.path.join(REPO, "data", "inputs", f"{mod}_bridge.csv"))
    px = " ".join(r["expr"] for r in _rows(os.path.join(REPO, "data", "formulas", "cap_in_px.csv")))
    assert "alloc." not in px
    al = " ".join(r["expr"] for r in _rows(os.path.join(REPO, "data", "formulas", "alloc.csv")))
    for later in ("theory_rev.", "cap_in_b.", "alloc_sens."):
        assert later not in al and later not in px


@pytest.mark.parametrize("mod", MODS)
def test_inputs_equal_their_source_cells(wb, mod):
    bpath = os.path.join(REPO, "tests", "calc", "baseline_v22_6", f"{mod}.csv")
    path = bpath if os.path.exists(bpath) else os.path.join(REPO, "data", "inputs", f"{mod}.csv")
    for row in _rows(path):
        m = SRC_ADDR.search(row["source"])
        assert m, f"{row['name']} source 沒有活頁簿位址"
        assert same(float(row["value"]), float(wb[m.group(1)][m.group(2)].value)), (row["name"], m.groups())


def test_labels_verbatim(wb):
    with open(os.path.join(REPO, "data", "dims.csv"), encoding="utf-8") as f:
        dims = {(r["dim"], r["key"]): r for r in csv.DictReader(f)}
    n = 0
    for r in cellmap():
        if r["status"] != "label":
            continue
        _, d, k = r["note_zh"].split(":", 2)
        assert str(wb[r["sheet"]][r["cell"]].value) == dims[(d, k)]["label_zh"], r["cell"]
        n += 1
    assert n == 9


@pytest.mark.parametrize("mod", MODS)
def test_results_file_up_to_date(live, mod):
    m = live[mod]
    header, rows = m.result_rows()
    with open(m.results_path(), encoding="utf-8") as f:
        on_disk = list(csv.reader(f))
    assert on_disk[0] == header
    assert on_disk[1:] == [[str(x) for x in r] for r in rows], f"data/results/{mod}.csv 未更新"


@pytest.mark.parametrize("mod", MODS)
def test_names_map_resolves(live, mod):
    m = live[mod]
    rows = _rows(os.path.join(REPO, "data", "names", f"{mod}.csv"))
    assert rows
    for r in rows:
        assert r["name"] in m.formulas or r["name"] in m.inputs, r
        for part in filter(None, r["select"].split(",")):
            d, k = part.split("=")
            assert d in m.dims_of(r["name"]) and k in m.dim_keys[d], r


def test_no_row_number_names():
    for mod in MODS:
        for kind in ("inputs", "formulas"):
            for r in _rows(os.path.join(REPO, "data", kind, f"{mod}.csv")):
                assert not re.match(r"(px|al)_r\d", r["name"]), r["name"]
