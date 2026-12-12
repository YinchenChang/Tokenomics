"""搬家驗收（段 2F）：Theory_Rev 頁 vs v22.6 活頁簿（LibreOffice 重算後存檔的值），以及 Interface 上就地翻成算式的名稱。

對照表 tests/calc/textdb_2f_cellmap.csv（由 tools/textdb_extract_2f.py 產生）：活頁簿每一格 → 模組、name、維度鍵、狀態。
狀態：ok＝由 theory_rev 的算式算出（同一個數字寫在多格時，每一格都比）；
     bridge＝本頁凍結的格（讀尚未搬家的 _Prod 複本頁；值在 theory_rev_bridge.csv）；
     upstream＝上游格（Perf 第 98 列：彙整名稱 tr_tok_gw_year 須等於該格；Interface 的 IF_HoldEcon：公式已就地翻成 tr_hold_econ_year）；
     face＝Interface 上另有運算的下游名稱（IFW_RevGWFleet_100、IF_TrainCost_*）：公式已就地翻成算式，算出的值須等於 Interface 該格；
     label＝文字表頭（dims.csv 的標籤）；index＝版面索引常數。
比對用 v22.6 基線：整棵上游（含上游的上游）以 tests/calc/baseline_v22_6 的基線輸入重算（沿用段 2E 測試的做法）。
"""
import csv
import os
import re

import openpyxl
import pytest

from calc import load
from test_textdb_2e import BASELINE, REPO, SRC_ADDR, WB, _is_formula, _rows, _want, baseline_model, same, value_at  # noqa: F401

CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_2f_cellmap.csv")
MOD, PAGE = "theory_rev", "Theory_Rev"
FACE_MODS = ["theory_rev", "amortize"]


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
    return {m: baseline_model(m) for m in FACE_MODS}


@pytest.fixture(scope="module")
def dims():
    with open(os.path.join(REPO, "data", "dims.csv"), encoding="utf-8") as f:
        return {(r["dim"], r["key"]): r for r in csv.DictReader(f)}


def cellmap():
    rows = _rows(CELLMAP)
    for r in rows:
        r["_coords"] = dict(p.split("=") for p in r["coords"].split(";")) if r["coords"] else {}
    return rows


def test_cellmap_covers_every_number_and_formula(wbf):
    rows = [r for r in cellmap() if r["sheet"] == PAGE]
    mapped = {r["cell"] for r in rows}
    assert len(mapped) == len(rows), "對照表同一格出現兩次"
    miss = [c.coordinate for row in wbf[PAGE].iter_rows() for c in row
            if ((isinstance(c.value, (int, float)) and not isinstance(c.value, bool)) or _is_formula(c.value))
            and c.coordinate not in mapped]
    assert not miss, f"{PAGE} 有數值或公式、但對照表沒有的格：{miss}"
    assert not [a for a in mapped if wbf[PAGE][a].value is None]


def test_all_cells_match(wb, models):
    """每一個由算式算出的格：數值相對誤差 ≤ 1e-9；文字（「SLO 不可達」）逐字相同（v22.6 本頁沒有文字結果）。"""
    m, bad, n, ntext = models[MOD], [], 0, 0
    for r in cellmap():
        if r["status"] != "ok":
            continue
        assert r["sheet"] == PAGE and r["module"] == MOD
        want, got = _want(wb, PAGE, r["cell"]), value_at(m, r["name"], r["_coords"])
        n += 1
        ntext += isinstance(want, str)
        if not same(got, want):
            bad.append(f"{PAGE}!{r['cell']} {r['name']}{r['_coords']}：新 {got!r} vs 活頁簿 {want!r}")
    assert n == 1080
    assert ntext == 0, "v22.6 這一頁沒有文字結果（每個世代、層級都可達）；若出現，逐字比對已含在上面"
    assert not bad, "\n".join(bad[:30]) + f"\n共 {len(bad)} 格不一致（比對 {n} 格）"


def test_upstream_cells_match(wb, models):
    """上游格：Perf 第 98 列（20 格）與 Interface 的 IF_HoldEcon（15 格，公式就地翻成 tr_hold_econ_year）。"""
    n = {}
    for r in cellmap():
        if r["status"] == "upstream":
            assert same(value_at(models[MOD], r["name"], r["_coords"]), _want(wb, r["sheet"], r["cell"])), r
            n[r["sheet"]] = n.get(r["sheet"], 0) + 1
    assert n == {"Perf": 20, "Interface": 15}


@pytest.mark.parametrize("mod,name,expect", [("theory_rev", "tr_fleet_rev_full_util", 15), ("amortize", "am_train_cost", 60)])
def test_face_cells_match(wb, wbf, models, mod, name, expect):
    """Interface 上另有運算的下游名稱：就地翻譯的算式結果等於 Interface 的每一格；那些格在活頁簿確實是公式。"""
    n = 0
    for r in cellmap():
        if r["status"] == "face" and r["module"] == mod:
            assert r["name"] == name and r["sheet"] == "Interface"
            assert _is_formula(wbf[r["sheet"]][r["cell"]].value)
            assert same(value_at(models[mod], r["name"], r["_coords"]), _want(wb, r["sheet"], r["cell"])), r
            n += 1
    assert n == expect


def test_face_names_in_names_map(wbf):
    """就地翻譯的下游名稱都寫進該模組的名稱對照，且範圍就是對照表的 face 格。"""
    want = {"theory_rev": {"IFW_RevGWFleet_100"},
            "amortize": {"IF_TrainCost_Luna", "IF_TrainCost_Sol", "IF_TrainCost_Astra", "IF_TrainCost_Terra"}}
    face = {(r["sheet"], r["cell"]): r for r in cellmap() if r["status"] == "face"}
    for mod, names in want.items():
        rows = {r["ext_name"]: r for r in _rows(os.path.join(REPO, "data", "names", f"{mod}.csv"))}
        for n in names:
            assert n in rows, f"data/names/{mod}.csv 缺 {n}（重跑 2e 工具後須再跑 tools/textdb_extract_2f.py）"
            sh, ref = wbf.defined_names[n].attr_text.replace("$", "").split("!")
            for row in wbf[sh][ref]:
                for c in row:
                    hit = face[(sh, c.coordinate)]
                    assert (hit["module"], hit["name"]) == (mod, rows[n]["name"])
                    for part in filter(None, rows[n]["select"].split(",")):
                        d, k = part.split("=")
                        assert hit["_coords"][d] == k


def test_bridge_file(wb, wbf):
    """凍結的是本頁讀 _Prod 複本頁的 14 列（210 格）：值等於活頁簿該格；tag Derived；note 寫原算式與待哪一頁搬家。"""
    rows = _rows(os.path.join(REPO, "data", "inputs", f"{MOD}_bridge.csv"))
    frozen = {r["cell"]: r for r in cellmap() if r["status"] == "bridge"}
    assert len(rows) == len(frozen) == 210
    for b in rows:
        sh, cell = SRC_ADDR.search(b["source"]).groups()
        assert sh == PAGE and frozen[cell]["name"] == b["name"]
        assert same(float(b["value"]), _want(wb, sh, cell)), b
        assert b["tag"] == "Derived" and "待 Theory_Rev_Prod 搬家後改成算式" in b["note_zh"], b
        assert f"活頁簿算式 {wbf[sh][cell].value}" in b["note_zh"], b
    assert {int(re.sub("[A-Z]", "", c)) for c in frozen} == {90, 91, 92, 93, 96, 97, 98, 99, 102, 103, 104, 105, 106, 107}
    assert _rows(os.path.join(REPO, "data", "inputs", f"{MOD}.csv")) == [], "本頁沒有常數輸入"


def test_labels_and_layout_index(wb, dims):
    ncost = len([k for k in dims if k[0] == "cost"])
    n = 0
    for r in cellmap():
        if r["status"] == "label":
            _, d, k = r["note_zh"].split(":", 2)
            assert str(wb[PAGE][r["cell"]].value) == dims[(d, k)]["label_zh"], r
            n += 1
        elif r["status"] == "index":
            g = int(dims[("gen", r["_coords"]["gen"])]["order"])
            c = int(dims[("cost", r["_coords"]["cost"])]["order"])
            assert wb[PAGE][r["cell"]].value == (g if r["note_zh"] == "gen_order" else (g - 1) * ncost + c), r
            n += 1
    assert n == 65


def test_statuses():
    assert {r["status"] for r in cellmap()} == {"ok", "bridge", "upstream", "face", "label", "index"}


@pytest.mark.parametrize("mod", FACE_MODS)
def test_results_file_up_to_date(mod):
    m = load(mod, REPO)
    m.compute()
    header, rows = m.result_rows()
    with open(m.results_path(), encoding="utf-8") as f:
        on_disk = list(csv.reader(f))
    assert on_disk[0] == header
    assert on_disk[1:] == [[str(x) for x in r] for r in rows], f"data/results/{mod}.csv 未更新"


def test_strict_check_has_no_warnings():
    assert load(MOD, REPO).warnings == []


def test_names_map_resolves_and_names_descriptive(models):
    m = models[MOD]
    rows = _rows(os.path.join(REPO, "data", "names", f"{MOD}.csv"))
    assert rows
    for r in rows:
        assert r["name"] in m.formulas, r
        for part in filter(None, r["select"].split(",")):
            d, k = part.split("=")
            assert d in m.dims_of(r["name"]) and k in m.dim_keys[d], r
    for n in list(m.formulas) + list(m.inputs):
        assert not re.search(r"_r\d+", n), f"{n} 用列號命名"


def test_module_registry():
    reg = [r for r in _rows(os.path.join(REPO, "data", "modules.csv")) if r["module"] == MOD]
    assert len(reg) == 1 and reg[0]["bridges"] == "" and reg[0]["inputs"] == "theory_rev_bridge"


def test_no_module_cycle_and_reads():
    """theory_rev 讀的都是已搬模組（跨模組引用）；沒有任何既有模組回頭讀 theory_rev（沒有循環，所以沒有為打斷循環而凍結的格）。"""
    m = load(MOD, REPO)
    assert set(m.ext) == {"perf", "serving", "price_frontier", "dc_cost", "inputs_global", "amortize", "fleet_1gw"}
    # 段 B 起：排在 theory_rev 之後的模組（例 cap_in_b）可以讀它；不可以讀它的是它的上游（直接與間接），否則才是循環
    up, todo = set(), [m]
    while todo:
        for name, child in todo.pop().ext.items():
            if name not in up:
                up.add(name)
                todo.append(child)
    for mod in sorted(up):
        text = " ".join(x["expr"] for x in _rows(os.path.join(REPO, "data", "formulas", f"{mod}.csv")))
        assert "theory_rev." not in text, mod
