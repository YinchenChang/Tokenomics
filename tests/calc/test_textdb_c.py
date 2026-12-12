"""搬家驗收（段 C）：Alloc 頁 G 節（敏感度表，第 78–111 列）vs v22.6 活頁簿（LibreOffice 重算後存檔的值）。

對照表 tests/calc/textdb_c_cellmap.csv（由 tools/textdb_extract_allocc.py 產生）：每一格 → name、維度鍵、狀態。
狀態：ok＝由 alloc_sens 的算式算出；input＝情境指定的世代占比常數（值在 data/inputs/alloc_sens.csv）；
     label＝情境名稱（dims.csv 的標籤）；face＝L1 頁上讀 G 節的格，公式已就地翻成本模組的算式。
本模組沒有凍結格（只讀 alloc 與 alloc_in）。
比對用 v22.6 基線：整棵上游以 tests/calc/baseline_v22_6 的基線輸入重算；基線模型整個檔只算一次（module fixture）。
"""
import csv
import os
import subprocess
import sys

import openpyxl
import pytest

from calc import load
from test_textdb_2e import REPO, SRC_ADDR, WB, _is_formula, _rows, _want, baseline_model, same, value_at

CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_c_cellmap.csv")
MOD, PAGE = "alloc_sens", "Alloc"
FIRST_ROW, LAST_ROW = 78, 111
REUSED = {"al_gen_share_ok", "al_d_total", "al_blend_cap_paid", "al_blend_cap_free", "al_rd_cost", "al_d_daily_ttok"}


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
    """G 節（第 78–111 列）每一個數值常數格與公式格都在對照表；637 個公式格全部由算式算出。"""
    rows = [r for r in cellmap() if r["sheet"] == PAGE]
    mapped = {r["cell"] for r in rows}
    assert len(mapped) == len(rows), "對照表同一格出現兩次"
    assert {r["module"] for r in cellmap()} == {MOD}
    cells = [c for row in wbf[PAGE].iter_rows(min_row=FIRST_ROW, max_row=LAST_ROW) for c in row]
    miss = [c.coordinate for c in cells
            if ((isinstance(c.value, (int, float)) and not isinstance(c.value, bool)) or _is_formula(c.value))
            and c.coordinate not in mapped]
    assert not miss, f"G 節有數值或公式、但對照表沒有的格：{miss}"
    assert sum(_is_formula(c.value) for c in cells) == 637, "v22.6 Alloc G 節的公式格數"
    st = {}
    for r in cellmap():
        st[(r["sheet"], r["status"])] = st.get((r["sheet"], r["status"]), 0) + 1
    assert st == {(PAGE, "ok"): 637, (PAGE, "input"): 8, (PAGE, "label"): 15, ("L1", "face"): 11}
    assert all(_is_formula(wbf[PAGE][r["cell"]].value) for r in rows if r["status"] == "ok")


def test_all_cells_match(wb, base):
    """每一個由算式算出的格（G 節 637 格＋L1 11 格）：數值相對誤差 ≤ 1e-9；文字逐字相同。"""
    bad, n = [], {}
    for r in cellmap():
        if r["status"] not in ("ok", "face"):
            continue
        want, got = _want(wb, r["sheet"], r["cell"]), value_at(base, r["name"], r["_coords"])
        n[r["sheet"]] = n.get(r["sheet"], 0) + 1
        if not same(got, want):
            bad.append(f"{r['sheet']}!{r['cell']} {r['name']}{r['_coords']}：新 {got!r} vs 活頁簿 {want!r}")
    assert n == {PAGE: 637, "L1": 11}
    assert not bad, "\n".join(bad[:30]) + f"\n共 {len(bad)} 格不一致"


def test_scenario_constants(wb, wbf, base):
    """「全 GB200」「全 VR200」的世代占比 8 個常數：輸入表的值＝活頁簿該格；算式在該格取到的就是這個常數。"""
    rows = _rows(os.path.join(REPO, "data", "inputs", f"{MOD}.csv"))
    cm = {r["cell"]: r for r in cellmap() if r["status"] == "input"}
    assert len(rows) == len(cm) == 8
    for b in rows:
        sh, cell = SRC_ADDR.search(b["source"]).groups()
        assert sh == PAGE and cm[cell]["name"] == b["name"] and cm[cell]["_coords"] == {"chip": b["chip"]}
        v = wbf[PAGE][cell].value
        assert isinstance(v, (int, float)) and not _is_formula(v) and float(b["value"]) == float(v)
        assert b["tag"] == "" and "tag 留空" in b["note_zh"]
        co = dict(p.split("=") for p in cm[cell]["note_zh"].split(";"))
        assert value_at(base, "al_gen_share", co) == float(v)


def test_dims_and_labels(wb, dims):
    """本段新增兩個維度：alscn（15 個情境，標籤＝活頁簿 A 欄）、alrow（情境列、檢查列）。"""
    keys = [k for d, k in dims if d == "alscn"]
    assert len(keys) == 15 and keys[0] == "base"
    assert [k for d, k in dims if d == "alrow"] == ["scn", "chk"]
    n = 0
    for r in cellmap():
        if r["status"] == "label":
            _, d, k = r["note_zh"].split(":", 2)
            assert str(wb[PAGE][r["cell"]].value).strip() == dims[(d, k)]["label_zh"] and r["_coords"] == {d: k}
            n += 1
    assert n == 15


def test_reused_formulas_are_alloc_formulas(base):
    """沿用的 6 條算式文字與 alloc 相同（抽取工具另核對過：活頁簿這幾欄的公式換回核心的格之後與核心逐字相同）。"""
    up = load("alloc", REPO)
    reused = {n: f for n, f in base.formulas.items() if f["reused_from"]}
    assert set(reused) == REUSED
    for n, f in reused.items():
        assert f["reused_from"] == f"alloc.{n}" and f["expr"] == up.formulas[n]["expr"]


def test_check_rows_equal_alloc_core(base):
    """檢查列（輸入全為基準）與基準情境列的每個量＝ Alloc 核心的同名量；自我檢查 15 格全為 0。"""
    up = base.ext["alloc"]
    n = 0
    for name, f in base.formulas.items():
        if tuple(f["dims"]) != ("alscn", "alrow") or name not in up.values or up.dims_of(name):
            continue
        want = up.values[name][()]
        cells = [((k, "chk")) for k in base.dim_keys["alscn"]] + [("base", "scn")]
        for co in cells:
            got = base.values[name][co]
            assert same(got, want) or (not isinstance(want, str) and abs(got - want) <= 1e-12 * abs(want)), (name, co, got, want)
            n += 1
    assert n == 16 * 13, n  # 13 個與 Alloc 核心同名的量 ×（15 個檢查列＋基準情境列）
    assert set(base.values["sens_self_check"].values()) == {0}


def test_min_max_ignore_text_cells(base):
    """L1 的低／高端：Excel 的 MIN／MAX 略過文字格。把某個情境的 Q1 換成「整代不可達」，最小、最大須等於其餘 14 個情境的最小、最大。"""
    scn = [(k, "scn") for k in base.dim_keys["alscn"]]
    q1 = base.values["al_q1"]
    for drop in ("mix_all_gb200", "k_hi"):
        m = load(MOD, REPO)
        m.compute({"al_q1": {(drop, "scn"): "整代不可達"}})
        live_q1 = m.values["al_q1"]
        rest = [live_q1[c] for c in scn if c[0] != drop]
        assert m.values["l1_q1_sens_min"][()] == min(rest) and m.values["l1_q1_sens_max"][()] == max(rest)
    assert base.values["l1_q1_sens_min"][()] == min(q1[c] for c in scn)
    assert base.values["l1_q1_sens_max"][()] == max(q1[c] for c in scn)


def test_nothing_frozen_and_order(base):
    """沒有凍結格、沒有橋接檔；只讀 alloc 與 alloc_in；alloc（與它的整棵上游）不讀 alloc_sens。"""
    assert {r["status"] for r in cellmap()} == {"ok", "input", "label", "face"}
    assert not os.path.exists(os.path.join(REPO, "data", "inputs", f"{MOD}_bridge.csv"))
    reg = {r["module"]: r for r in _rows(os.path.join(REPO, "data", "modules.csv"))}[MOD]
    assert reg["bridges"] == "" and reg["inputs"] == ""
    owner = [r["module"] for r in _rows(os.path.join(REPO, "data", "names", "_sheet_owner.csv")) if r["sheet"] == PAGE]
    assert owner[:2] == ["alloc", MOD] and set(owner) <= {"alloc", MOD, "alloc_prod", "gov"}      # 段 F2：H 節另成 alloc_prod；段 G3：O、P 節歸治理檢查（gov）
    assert set(base.ext) == {"alloc", "alloc_in"}
    seen = set()

    def walk(m):
        for n, c in m.ext.items():
            if n not in seen:
                seen.add(n)
                walk(c)
    walk(base.ext["alloc"])
    assert MOD not in seen
    for mod in sorted(seen | {"alloc"}):
        with open(os.path.join(REPO, "data", "formulas", f"{mod}.csv"), encoding="utf-8") as f:
            assert f"{MOD}." not in f.read(), mod


def test_downstream_names():
    """名稱對照：G 節的 5 個具名範圍與 L1 的低／高端；L1_Ans3 低／高、L1_ScaleServe 低／高都在本模組。"""
    rows = {r["ext_name"]: r for r in _rows(os.path.join(REPO, "data", "names", f"{MOD}.csv"))}
    assert {"AL_SensCheck", "AL_SensCost", "AL_SensDaily", "AL_SensQ1", "AL_SensQ2", "L1_Ans3_Lo", "L1_Ans3_Hi",
            "L1_ScaleServe_Lo", "L1_ScaleServe_Hi"} <= set(rows)
    assert rows["AL_SensCost"]["name"] == "al_rd_cost" and rows["AL_SensCost"]["select"] == "alrow=scn"
    imap = {r["ext_name"]: r for r in _rows(os.path.join(REPO, "data", "names", "_interface_map.csv"))}
    for n in ("L1_Ans3", "L1_Ans3_Lo", "L1_Ans3_Hi"):
        assert imap[n]["producible"] == "yes", n


def test_results_file_up_to_date(live):
    header, rows = live.result_rows()
    with open(live.results_path(), encoding="utf-8", newline="") as f:
        got = list(csv.reader(f))
    assert got[0] == header and got[1:] == rows, "data/results/alloc_sens.csv 與現況不一致，請重跑 python -m calc build alloc_sens"


def test_warnings_are_only_blank_tags(live):
    """警告只有 8 個情境常數的 tag 空白（G 節沒有標記欄；待 Project 判斷）。"""
    assert len(live.warnings) == 8 and all("tag 空白" in w for w in live.warnings)


def test_extract_tool_is_rerunnable():
    """重跑抽取工具：資料檔逐字不變（dims、modules、_sheet_owner 只追加，不動既有列）。"""
    files = ["data/dims.csv", "data/modules.csv", "data/names/_sheet_owner.csv", f"data/inputs/{MOD}.csv",
             f"data/formulas/{MOD}.csv", f"data/names/{MOD}.csv", "tests/calc/textdb_c_cellmap.csv"]
    before = {p: open(os.path.join(REPO, p), encoding="utf-8").read() for p in files}
    try:
        subprocess.run([sys.executable, os.path.join(REPO, "tools", "textdb_extract_allocc.py")], check=True,
                       capture_output=True)
        after = {p: open(os.path.join(REPO, p), encoding="utf-8").read() for p in files}
    finally:
        for p, t in before.items():
            with open(os.path.join(REPO, p), "w", encoding="utf-8") as f:
                f.write(t)
    assert after == before
