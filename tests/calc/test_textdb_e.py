"""搬家驗收（段 E）：Sens_Perf 頁（效能敏感度）vs v22.6 活頁簿（LibreOffice 重算後存檔的值）。

對照表 tests/calc/textdb_e_cellmap.csv（由 tools/textdb_extract_sensperf.py 產生）：Sens_Perf 每一格 → name、維度鍵、狀態。
狀態：ok＝由 sens_perf 的算式算出；input＝情境改動的常數（值在 data/inputs/sens_perf.csv）；
     label＝文字表頭（dims.csv 的標籤）；index＝版面索引常數（世代索引、層級索引）。
本頁沒有凍結格（不讀任何尚未搬家的頁）。
比對用 v22.6 基線：整棵上游以 tests/calc/baseline_v22_6 的基線輸入重算（沿用段 2E 測試的做法）；
基線模型整個檔只算一次（module fixture）。
"""
import csv
import os
import re
import subprocess
import sys

import openpyxl
import pytest
from openpyxl.utils import column_index_from_string

from calc import load
from test_textdb_2e import BASELINE, REPO, SRC_ADDR, WB, _is_formula, _rows, _want, baseline_model, same, value_at  # noqa: F401

CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_e_cellmap.csv")
MOD, PAGE = "sens_perf", "Sens_Perf"
N_SCN, N_COL = 16, 32


def _norm(f, col):
    return re.sub(r"(?<![A-Za-z$!_])" + col + r"(?=\$?\d)", "{c}", f)


def _split(cell):
    m = re.fullmatch(r"([A-Z]+)(\d+)", cell)
    return m.group(1), int(m.group(2))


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
def base():
    """v22.6 基線（與活頁簿比對用）。"""
    return baseline_model(MOD)


@pytest.fixture(scope="module")
def live():
    m = load(MOD, REPO)
    m.compute()
    return m


@pytest.fixture(scope="module")
def dims():
    return {(r["dim"], r["key"]): r for r in _rows(os.path.join(REPO, "data", "dims.csv"))}


def cellmap():
    rows = _rows(CELLMAP)
    for r in rows:
        r["_coords"] = dict(p.split("=") for p in r["coords"].split(";")) if r["coords"] else {}
    return rows


def test_cellmap_covers_every_number_and_formula(wbf):
    rows = cellmap()
    mapped = {r["cell"] for r in rows}
    assert len(mapped) == len(rows), "對照表同一格出現兩次"
    assert {r["sheet"] for r in rows} == {PAGE} and {r["module"] for r in rows} == {MOD}
    miss = [c.coordinate for row in wbf[PAGE].iter_rows() for c in row
            if ((isinstance(c.value, (int, float)) and not isinstance(c.value, bool)) or _is_formula(c.value))
            and c.coordinate not in mapped]
    assert not miss, f"{PAGE} 有數值或公式、但對照表沒有的格：{miss}"
    assert not [a for a in mapped if wbf[PAGE][a].value is None]
    n_formula = sum(_is_formula(c.value) for row in wbf[PAGE].iter_rows() for c in row)
    assert n_formula == 3245, "v22.6 Sens_Perf 的公式格數"
    # 公式格＝ok 3,181 格＋世代、層級文字表頭 64 格；常數格＝情境常數 19＋索引 64（＋第 3 列的情境標籤文字 16）
    st = {}
    for r in rows:
        st[r["status"]] = st.get(r["status"], 0) + 1
    assert st == {"ok": 3181, "input": 19, "label": 80, "index": 64}


def test_all_cells_match(wb, base):
    """每一個由算式算出的格：數值相對誤差 ≤ 1e-9；文字（「是」「算力」「SLO（算力）」「HBM 容量」）逐字相同。"""
    bad, n, ntext = [], 0, 0
    for r in cellmap():
        if r["status"] != "ok":
            continue
        want, got = _want(wb, PAGE, r["cell"]), value_at(base, r["name"], r["_coords"])
        n += 1
        ntext += isinstance(want, str)
        if not same(got, want):
            bad.append(f"{PAGE}!{r['cell']} {r['name']}{r['_coords']}：新 {got!r} vs 活頁簿 {want!r}")
    assert n == 3181
    assert ntext == 96, "第 77、84、90 列各 32 格是文字"
    assert not bad, "\n".join(bad[:30]) + f"\n共 {len(bad)} 格不一致（比對 {n} 格）"


def test_scenario_constants(wb, wbf, base):
    """情境改動的 19 個常數：輸入表的值＝活頁簿該格；該格在活頁簿是常數；算式在該格取到的就是這個常數。"""
    rows = _rows(os.path.join(REPO, "data", "inputs", f"{MOD}.csv"))
    cm = {r["cell"]: r for r in cellmap() if r["status"] == "input"}
    assert len(rows) == len(cm) == 19
    rowmap = {int(r["perf_row"]): r["name"] for r in _rows(os.path.join(REPO, "tests", "calc", "perf_rowmap.csv"))}
    for b in rows:
        sh, cell = SRC_ADDR.search(b["source"]).groups()
        assert sh == PAGE and cm[cell]["name"] == b["name"]
        v = wbf[PAGE][cell].value
        assert isinstance(v, (int, float)) and not _is_formula(v)
        assert float(b["value"]) == float(v)
        assert b["tag"] == "" and "tag 留空" in b["note_zh"]
        # 該格的座標寫在對照表 note 欄；該列的名稱＝perf 同列的名稱
        co = dict(p.split("=") for p in cm[cell]["note_zh"].split(";"))
        assert value_at(base, rowmap[_split(cell)[1]], co) == float(v)
        assert b["hgen"] in ("", co["hgen"])


def test_labels_and_index(wb, dims):
    """文字表頭＝dims.csv 的標籤；世代索引＝gen 的順序；層級索引＝dims.csv tier 說明欄記的 v22.6 層級索引。"""
    n = {"label": 0, "index": 0}
    for r in cellmap():
        if r["status"] == "label":
            _, d, k = r["note_zh"].split(":", 2)
            assert str(wb[PAGE][r["cell"]].value).strip() == dims[(d, k)]["label_zh"], r
            co = r["_coords"]
            if d == "gen":
                assert f"gen={k}" in dims[("hgen", co["hgen"])]["map"].split(";")
            elif d == "tier":
                assert dims[("spscn", co["spscn"])]["map"] == f"tier={k}"
            n["label"] += 1
        elif r["status"] == "index":
            co = r["_coords"]
            if r["note_zh"] == "gen_order":
                want = int(dims[("gen", co["hgen"])]["order"])
            else:
                tier = dims[("spscn", co["spscn"])]["map"].split("=")[1]
                want = int(re.search(r"層級索引 (\d+)", dims[("tier", tier)]["note_zh"]).group(1))
            assert wb[PAGE][r["cell"]].value == want, r
            n["index"] += 1
    assert n == {"label": 80, "index": 64}


def test_new_dim(dims):
    """本段新增的維度 spscn：16 個情境，各對應一個層級（前 13 個 Sol、Astra KV 三個情境 Astra）；兩欄用既有的 hgen。"""
    keys = [k for d, k in dims if d == "spscn"]
    assert len(keys) == N_SCN and keys[0] == "base"
    assert [dims[("spscn", k)]["map"] for k in keys] == ["tier=Sol"] * 13 + ["tier=Astra"] * 3
    assert [k for d, k in dims if d == "hgen"] == ["VR200", "GB300"]


def test_reused_formulas_are_perf_formulas(base, wbf):
    """沿用的 59 條算式文字與 perf 相同；而且那些列在活頁簿的 32 欄公式與 Perf 同列 C 欄逐字相同（僅欄名不同）。"""
    perf = load("perf", REPO)
    rowmap = {r["name"]: int(r["perf_row"]) for r in _rows(os.path.join(REPO, "tests", "calc", "perf_rowmap.csv"))}
    reused = {n: f for n, f in base.formulas.items() if f["reused_from"]}
    assert len(reused) == 59
    ws, pf = wbf[PAGE], wbf["Perf"]
    for n, f in reused.items():
        assert f["reused_from"] == f"perf.{n}" and f["expr"] == perf.formulas[n]["expr"]
        row = rowmap[n]
        want = _norm(pf.cell(row, 3).value, "C")
        for c in range(3, 3 + N_COL):
            cell = ws.cell(row, c)
            assert _norm(cell.value, cell.column_letter) == want, cell.coordinate


def test_link_rows_same_formula_as_perf(wbf):
    """其餘各列（連結上游的列）：不是情境常數的格，公式與 Perf 同列 C 欄逐字相同；例外只有第 34 列的 6 格與第 104、105 列。"""
    ws, pf = wbf[PAGE], wbf["Perf"]
    diff = set()
    for r in cellmap():
        if r["status"] != "ok":
            continue
        col, row = _split(r["cell"])
        if row >= 120:
            continue
        p = pf.cell(row, 3).value
        if not (_is_formula(p) and _norm(ws[r["cell"]].value, col) == _norm(p, "C")):
            diff.add((row, col))
    assert {row for row, _ in diff} == {34, 104, 105}
    assert sorted(c for row, c in diff if row == 34) == ["AC", "AD", "AE", "AF", "AG", "AH"]
    assert column_index_from_string("AH") == 2 + N_COL


def test_base_scenario_equals_perf(base):
    """基準情境（C、D 欄）＝ Perf 頁 VR200、GB300 的 Sol 欄：同名的每一個值相同（v22.6 基線）。"""
    perf = base.ext["perf"]
    n = 0
    for name, f in base.formulas.items():
        if set(f["dims"]) != {"spscn", "hgen"} or name not in perf.values:
            continue
        pd = perf.dims_of(name)
        for g in ("VR200", "GB300"):
            got = value_at(base, name, {"spscn": "base", "hgen": g})
            want = perf.values[name][tuple({"chip": g, "tier": "Sol"}[d] for d in pd)]
            assert same(got, want), (name, g, got, want)
            n += 1
    assert n == 2 * 97, n  # 第 10–118 列共 99 個名稱，扣掉 Perf 頁沒有的第 104、105 列


def test_nothing_frozen(base):
    """本頁沒有凍結格、沒有橋接檔；模組登記不讀橋接。"""
    assert {r["status"] for r in cellmap()} == {"ok", "input", "label", "index"}
    assert not os.path.exists(os.path.join(REPO, "data", "inputs", f"{MOD}_bridge.csv"))
    reg = {r["module"]: r for r in _rows(os.path.join(REPO, "data", "modules.csv"))}[MOD]
    assert reg["bridges"] == "" and reg["inputs"] == ""
    owner = [r for r in _rows(os.path.join(REPO, "data", "names", "_sheet_owner.csv")) if r["sheet"] == PAGE]
    assert [r["module"] for r in owner] == [MOD]
    assert set(base.ext) == {"perf", "spec_rack", "dc_cost", "arch", "serving", "calib_v22", "tech_registry",
                             "inputs_global"}


def test_no_path_back_to_cap_in_or_alloc_in(base):
    """sens_perf 的整棵上游不含 cap_in、alloc_in：這兩個模組凍結的「讀 Sens_Perf」的格之後才能改成讀 sens_perf 而不循環。
    快取命中率因此讀 perf 的那一份（來源同為 Cap_In!C13）；兩份的現值必須相同。"""
    seen = set()

    def walk(m):
        for n, c in m.ext.items():
            if n not in seen:
                seen.add(n)
                walk(c)
    walk(base)
    assert not seen & {"cap_in", "alloc_in", "alloc", "price_frontier", "theory_rev"}, seen
    cap, perf = load("cap_in", REPO), load("perf", REPO)
    assert perf.inputs["cache_hit"]["cells"][()]["_value"] == cap.inputs["b4_cachehit"]["cells"][()]["_value"]
    assert "Cap_In!C13" in perf.inputs["cache_hit"]["cells"][()]["source"]


def test_results_file_up_to_date(live):
    header, rows = live.result_rows()
    with open(live.results_path(), encoding="utf-8", newline="") as f:
        got = list(csv.reader(f))
    assert got[0] == header and got[1:] == rows, "data/results/sens_perf.csv 與現況不一致，請重跑 python -m calc build sens_perf"


def test_warnings_are_only_blank_tags(live):
    """警告只有 19 個情境常數的 tag 空白（Sens_Perf 沒有標記欄；待 Project 判斷）。"""
    assert len(live.warnings) == 19 and all("tag 空白" in w for w in live.warnings)


def test_extract_tool_is_rerunnable(tmp_path):
    """重跑抽取工具：資料檔逐字不變（dims、modules、_sheet_owner 只追加，不動既有列）。"""
    files = ["data/dims.csv", "data/modules.csv", "data/names/_sheet_owner.csv", f"data/inputs/{MOD}.csv",
             f"data/formulas/{MOD}.csv", f"data/names/{MOD}.csv", "tests/calc/textdb_e_cellmap.csv"]
    before = {p: open(os.path.join(REPO, p), encoding="utf-8").read() for p in files}
    try:
        subprocess.run([sys.executable, os.path.join(REPO, "tools", "textdb_extract_sensperf.py")], check=True,
                       capture_output=True)
        after = {p: open(os.path.join(REPO, p), encoding="utf-8").read() for p in files}
    finally:
        for p, t in before.items():
            with open(os.path.join(REPO, p), "w", encoding="utf-8") as f:
                f.write(t)
    assert after == before
