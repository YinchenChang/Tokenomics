"""搬家驗收（段 E3）：Sens_Rev 頁（營收敏感度）與 L1 上讀 Sens_Rev 的格 vs v22.6 活頁簿（LibreOffice 重算後存檔的值）。

對照表 tests/calc/textdb_e3_cellmap.csv（由 tools/textdb_extract_e3.py 產生）：每一格 → 模組、name、維度鍵、狀態。
狀態：ok＝由 sens_rev 的算式算出（活頁簿是公式格）；input＝情境常數（值在 data/inputs/sens_rev.csv）；
     input_echo＝同一個常數格，算式 scn_value 在該情境取到的值；const_text＝文字常數「—」，由算式的最後一支給出；
     label＝用 TEXT 組字的標籤格（只供顯示；dims.csv 的標籤＝v22.6 算出的文字）；
     face＝L1 上另有運算的格（公式就地翻成 sens_rev 的算式）。
本段沒有凍結格。比對用 v22.6 基線：整棵上游以 tests/calc/baseline_v22_6 的基線輸入重算；基線模型整個檔只算一次。
"""
import csv
import os
import re
import subprocess
import sys

import openpyxl
import pytest

from calc import load
from test_textdb_2e import REPO, SRC_ADDR, WB, _is_formula, _rows, _want, baseline_model, same, value_at  # noqa: F401

CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_e3_cellmap.csv")
MOD, PAGE = "sens_rev", "Sens_Rev"
COUNTS = {"ok": 54, "input": 10, "input_echo": 9, "const_text": 8, "label": 5, "face": 10}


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
    """v22.6 基線（與活頁簿比對用）；只算一次。"""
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
    rows = [r for r in cellmap() if r["sheet"] == PAGE]
    assert {r["module"] for r in cellmap()} == {MOD}
    cells = {}
    for r in rows:
        cells.setdefault(r["cell"], []).append(r["status"])
    # 一格只對一次；例外：情境常數格同時記 input（輸入表）與 input_echo（算式取到的值）
    assert all(len(s) == 1 or sorted(s) == ["input", "input_echo"] for s in cells.values())
    ws = wbf[PAGE]
    miss = [c.coordinate for row in ws.iter_rows() for c in row
            if ((isinstance(c.value, (int, float)) and not isinstance(c.value, bool)) or _is_formula(c.value))
            and c.coordinate not in cells]
    assert not miss, f"{PAGE} 有數值或公式、但對照表沒有的格：{miss}"
    st = {}
    for r in cellmap():
        st[r["status"]] = st.get(r["status"], 0) + 1
    assert st == COUNTS
    # v22.6 Sens_Rev 的 59 個公式格＝算式算出的 54 格＋TEXT 標籤 5 格
    formula = {c.coordinate for row in ws.iter_rows() for c in row if _is_formula(c.value)}
    assert len(formula) == 59
    assert formula == {r["cell"] for r in rows if r["status"] in ("ok", "label")}
    assert all(not _is_formula(ws[r["cell"]].value) for r in rows if r["status"] in ("input", "const_text"))


def test_all_cells_match(wb, base):
    """Sens_Rev 每一個由算式算出的格、文字常數格、L1 上就地翻譯的每一格：數值相對誤差 ≤ 1e-9；文字逐字相同。"""
    bad, n = [], {"ok": 0, "const_text": 0, "input_echo": 0, "face": 0}
    for r in cellmap():
        if r["status"] not in n:
            continue
        want, got = _want(wb, r["sheet"], r["cell"]), value_at(base, r["name"], r["_coords"])
        n[r["status"]] += 1
        if r["status"] == "const_text":
            assert want == "—"
        if not same(got, want):
            bad.append(f"{r['sheet']}!{r['cell']} {MOD}.{r['name']}{r['_coords']}：新 {got!r} vs 活頁簿 {want!r}")
    assert n == {k: COUNTS[k] for k in n}
    assert not bad, "\n".join(bad[:30]) + f"\n共 {len(bad)} 格不一致"


def test_scenario_constants(wbf):
    """10 個情境常數：輸入表的值＝活頁簿該格；該格在活頁簿是常數；tag 留空並說明。"""
    rows = _rows(os.path.join(REPO, "data", "inputs", f"{MOD}.csv"))
    cm = {r["cell"]: r for r in cellmap() if r["status"] == "input"}
    assert len(rows) == len(cm) == 10
    for b in rows:
        sh, cell = SRC_ADDR.search(b["source"]).groups()
        assert sh == PAGE and cm[cell]["name"] == b["name"]
        v = wbf[PAGE][cell].value
        assert isinstance(v, (int, float)) and not isinstance(v, bool)
        assert float(b["value"]) == float(v)
        assert b["tag"] == "" and "tag 留空" in b["note_zh"]
    assert wbf.defined_names["CST_Eps"].attr_text == "Sens_Rev!$B$18" and cm["B18"]["name"] == "scn_cap_eps"


def test_labels_and_dims(wb, dims):
    """新維度：srscn（13 個情境，各對應到一個情境類別 srkind）、srkind（8 類）、srlife（壽命低、高）。
    情境標籤＝活頁簿 A 欄的文字；用 TEXT 組字的 5 個標籤格＝v22.6 算出的文字。"""
    scn = [k for d, k in dims if d == "srscn"]
    kinds = [k for d, k in dims if d == "srkind"]
    assert len(scn) == 13 and scn[0] == "base" and len(kinds) == 8
    assert [k for d, k in dims if d == "srlife"] == ["life_lo", "life_hi"]
    for i, k in enumerate(scn):
        m = dict(p.split("=") for p in dims[("srscn", k)]["map"].split(";"))
        assert list(m) == ["srkind"] and m["srkind"] in kinds
        assert str(wb[PAGE][f"A{5 + i}"].value).strip() == dims[("srscn", k)]["label_zh"]
    assert {dict([dims[("srscn", k)]["map"].split("=")])["srkind"] for k in scn} == set(kinds)
    n = 0
    for r in cellmap():
        if r["status"] == "label":
            _, d, k = r["note_zh"].split(":", 2)
            assert str(wb[PAGE][r["cell"]].value).strip() == dims[(d, k)]["label_zh"], r
            n += 1
    assert n == 5


def test_same_kind_rows_share_formula(wbf):
    """同一情境類別的列，D、F 欄公式逐字相同（只有列號不同）；C、E 欄整欄同一條公式；
    機隊欄沿用 Sol 欄寫法的四類（基準、利用率、折扣、量級），F 欄公式與 D 欄同列逐字相同。"""
    ws = wbf[PAGE]
    dm = {(r["dim"], r["key"]): r for r in _rows(os.path.join(REPO, "data", "dims.csv"))}
    by_kind = {}
    for i, k in enumerate(k for d, k in dm if d == "srscn"):
        row = 5 + i
        kind = dm[("srscn", k)]["map"].split("=")[1]

        def nz(col, row=row):
            v = ws[f"{col}{row}"].value
            return re.sub(rf"(?<=[A-Z]){row}(?!\d)", "{r}", v) if _is_formula(v) else v
        by_kind.setdefault(kind, set()).add((nz("D"), nz("F")))
        assert nz("C") == "=Theory_Rev!M33*D{r}"
        assert nz("E") in ("=Theory_Rev!M73*F{r}", "—")
        if kind in ("base", "util", "disc", "cap_mult"):
            assert nz("D") == nz("F")
    assert all(len(v) == 1 for v in by_kind.values()), by_kind


def test_nothing_frozen(base):
    """沒有凍結格、沒有橋接檔；上游只有已搬家的模組；沒有模組讀 sens_rev（不會成環）；本段不碰 *_prod 與橋接檔。"""
    assert set(COUNTS) == {r["status"] for r in cellmap()}
    reg = {r["module"]: r for r in _rows(os.path.join(REPO, "data", "modules.csv"))}
    assert not os.path.exists(os.path.join(REPO, "data", "inputs", f"{MOD}_bridge.csv"))
    assert reg[MOD]["bridges"] == "" and reg[MOD]["inputs"] == ""
    owner = [r for r in _rows(os.path.join(REPO, "data", "names", "_sheet_owner.csv")) if r["sheet"] == PAGE]
    assert [r["module"] for r in owner] == [MOD]
    assert set(base.ext) == {"theory_rev", "amortize", "price_frontier", "cap_in", "serving"}
    # 讀到的上游名稱都是算式或輸入表的值，不是橋接檔的凍結值
    text = open(os.path.join(REPO, "data", "formulas", f"{MOD}.csv"), encoding="utf-8").read()
    for mod, name in set(re.findall(r"(?<![a-z0-9_])(theory_rev|amortize|price_frontier|cap_in|serving)\.([a-z0-9_]+)", text)):
        up = base.ext[mod]
        if name in up.formulas:
            continue
        files = {os.path.basename(f) for f in up.inputs[name]["files"]}
        assert files and not any("bridge" in f for f in files), (mod, name, files)
    for r in _rows(os.path.join(REPO, "data", "modules.csv")):
        path = os.path.join(REPO, "data", "formulas", f"{r['module']}.csv")
        if r["module"] != MOD and os.path.exists(path):
            assert not re.search(r"(?<![a-z0-9_])sens_rev\.", open(path, encoding="utf-8").read()), r["module"]


def test_l1_names(base):
    """L1 第 26–29、151 列的低、高共 10 個名稱都在名稱對照；L1_RevGW_Fleet_VR200（下游名稱）已可由文字資料庫出值。"""
    names = _rows(os.path.join(REPO, "data", "names", f"{MOD}.csv"))
    want = sorted(f"L1_RevGW_{t}_VR200_{e}" for t in ("Luna", "Sol", "Astra", "Terra", "Fleet") for e in ("Lo", "Hi"))
    assert sorted(r["ext_name"] for r in names) == want
    assert all(r["name"] in base.formulas for r in names)
    face = sorted(r["cell"] for r in cellmap() if r["status"] == "face")
    assert face == sorted(f"{c}{r}" for c in "EF" for r in (26, 27, 28, 29, 151))
    imap = {r["ext_name"]: r for r in _rows(os.path.join(REPO, "data", "names", "_interface_map.csv"))}
    assert imap["L1_RevGW_Fleet_VR200"]["producible"] == "yes" and imap["L1_RevGW_Fleet_VR200"]["textdb_cells"] == "3/3"


def test_results_file_up_to_date(live):
    header, rows = live.result_rows()
    with open(live.results_path(), encoding="utf-8", newline="") as f:
        got = list(csv.reader(f))
    assert got[0] == header and got[1:] == rows, f"data/results/{MOD}.csv 與現況不一致，請重跑 python -m calc build {MOD}"


def test_warnings_are_only_blank_tags(live):
    """警告只有 10 個情境常數的 tag 空白（Sens_Rev 沒有標記欄；待 Project 判斷）。"""
    assert len(live.warnings) == 10 and all("tag 空白" in w for w in live.warnings)


def test_extract_tool_is_rerunnable():
    """重跑抽取工具：資料檔逐字不變（dims、modules、_sheet_owner 只追加，不動既有列）。"""
    files = ["data/dims.csv", "data/modules.csv", "data/names/_sheet_owner.csv", "tests/calc/textdb_e3_cellmap.csv"]
    files += [f"data/{k}/{MOD}.csv" for k in ("inputs", "formulas", "names")]
    before = {p: open(os.path.join(REPO, p), encoding="utf-8").read() for p in files}
    try:
        subprocess.run([sys.executable, os.path.join(REPO, "tools", "textdb_extract_e3.py")], check=True,
                       capture_output=True)
        after = {p: open(os.path.join(REPO, p), encoding="utf-8").read() for p in files}
    finally:
        for p, t in before.items():
            with open(os.path.join(REPO, p), "w", encoding="utf-8") as f:
                f.write(t)
    assert after == before
