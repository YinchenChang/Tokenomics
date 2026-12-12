"""搬家驗收（介面層段）：Interface、L1 兩頁上「另有運算」的下游名稱就地翻成算式 vs v22.6 活頁簿（LibreOffice 重算後存檔的值）。

對照表 tests/calc/textdb_iface_cellmap.csv（由 tools/textdb_extract_iface.py 產生）：
  face ＝Interface／L1 上另有運算的格：公式已就地翻成某個模組的算式，算出的值須等於該格（數值相對誤差 ≤ 1e-9、文字逐字相同）；
  label＝文字表頭（IF_HdrGen、IF_HdrCost、IF_HdrTask 的格或其轉接到的來源頁表頭格）：文字須等於 dims.csv 該鍵的標籤。
比對用 v22.6 基線：整棵上游以 tests/calc/baseline_v22_6 的基線輸入重算（沿用段 2E 測試的做法）。
"""
import csv
import os
import re
import sys

import openpyxl
import pytest

from calc import load
from test_textdb_2e import REPO, WB, _is_formula, _rows, _want, baseline_model, same, value_at

CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_iface_cellmap.csv")
FACE_MODS = ["dc_cost", "alloc_in", "fleet_1gw"]
EXT_NONE_MOD = "cap_in_px"     # L1 外部低／高欄的文字常數「—」：對到段 A 的文字常值 cap_in_px.l1_ext_none
EXPECT = {"dc_cost": 279, "alloc_in": 6, "fleet_1gw": 3, EXT_NONE_MOD: 4}       # 各模組的格數
NTEXT = {"fleet_1gw": 2, EXT_NONE_MOD: 4}      # 文字結果：L1!E127、F127 的「無區間」；M73、N73、M127、N127 的「—」
# 本段解開的下游名稱（由文字資料庫出值）
UNLOCKED = """IF_CapexFacility IF_CapexIT IF_CapexTotal IF_DeprFac IF_DeprIT IF_FacilityGW IF_GPUsPerGW IF_HdrCost IF_HdrGen
IF_HdrTask IF_HoldAcct IF_HoldEcon IF_MaintFac IF_MaintIT IF_MaintITPost IF_MaintITWarr IF_OpexGW IF_PowerCost IF_RacksPerGW
IF_StaffSW IF_TaxIns L1_FacCapexMW L1_GPUhr_GB200_vsCW L1_GPUhr_GB300_vsBE L1_GapISL L1_GapISL_Hi L1_GapISL_Lo L1_GapUtil
L1_GapUtil_Hi L1_GapUtil_Lo L1_HoldEconGW_GB200 L1_HoldEconGW_GB300 L1_HoldEconGW_Hopper L1_HoldEconGW_VR200
L1_HoldEconGW_VR200_Hi L1_HoldEconGW_VR200_Lo L1_HoldEconMW_GB200 L1_HoldEconMW_GB300 L1_HoldEconMW_Hopper L1_HoldEconMW_VR200
L1_NvContentGW_VR200 L1_TokGW_PaidCap_VR200""".split()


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
    return {m: baseline_model(m) for m in FACE_MODS + [EXT_NONE_MOD]}


def cellmap():
    rows = _rows(CELLMAP)
    for r in rows:
        r["_coords"] = dict(p.split("=") for p in r["coords"].split(";")) if r["coords"] else {}
    return rows


def test_statuses_and_no_duplicate_cells():
    rows = cellmap()
    assert {r["status"] for r in rows} == {"face", "label"}
    assert len({(r["sheet"], r["cell"]) for r in rows}) == len(rows)
    assert {r["sheet"] for r in rows if r["status"] == "face"} == {"Interface", "L1"}


@pytest.mark.parametrize("mod", FACE_MODS + [EXT_NONE_MOD])
def test_face_cells_match(wb, wbf, models, mod):
    """就地翻譯的算式結果等於 Interface／L1 的每一格；那些格在活頁簿確實是公式。"""
    n, ntext, bad = 0, 0, []
    for r in cellmap():
        if r["status"] != "face" or r["module"] != mod:
            continue
        assert _is_formula(wbf[r["sheet"]][r["cell"]].value) or (mod == EXT_NONE_MOD and r["name"] == "l1_ext_none"), r
        co = {d: k for d, k in r["_coords"].items() if d in models[mod].dims_of(r["name"])}
        want, got = _want(wb, r["sheet"], r["cell"]), value_at(models[mod], r["name"], co)
        n += 1
        ntext += isinstance(want, str)
        if not same(got, want):
            bad.append(f"{r['sheet']}!{r['cell']} {r['name']}{co}：新 {got!r} vs 活頁簿 {want!r}")
    assert not bad, "\n".join(bad[:30]) + f"\n共 {len(bad)} 格不一致（比對 {n} 格）"
    assert n == EXPECT[mod]
    assert ntext == NTEXT.get(mod, 0)


def test_labels_match_dims(wb):
    with open(os.path.join(REPO, "data", "dims.csv"), encoding="utf-8") as f:
        dims = {(r["dim"], r["key"]): r["label_zh"] for r in csv.DictReader(f)}
    n = 0
    for r in cellmap():
        if r["status"] == "label":
            _, d, k = r["note_zh"].split(":", 2)
            assert str(wb[r["sheet"]][r["cell"]].value) == dims[(d, k)], r
            n += 1
    assert n == 25        # Interface 成本情境表頭 15 格、Spec_Rack 世代表頭 5 格、Workload 任務表頭 5 格


def test_names_map(wbf, models):
    """就地翻譯的下游名稱都寫進該模組的名稱對照；名稱存在、選取的維度鍵合法；沒有用列號命名。"""
    seen = set()
    for mod in FACE_MODS:
        m = models[mod]
        mine = {r["name"] for r in cellmap() if r["status"] == "face" and r["module"] == mod}
        for r in _rows(os.path.join(REPO, "data", "names", f"{mod}.csv")):
            if r["name"] not in mine:
                continue
            seen.add(r["ext_name"])
            assert r["ext_name"] in wbf.defined_names and r["name"] in m.formulas, r
            for part in filter(None, r["select"].split(",")):
                d, k = part.split("=")
                assert d in m.dims_of(r["name"]) and k in m.dim_keys[d], r
        for n in mine:
            assert not re.search(r"_r\d+", n), f"{n} 用列號命名"
    assert set(UNLOCKED) - {"IF_HdrCost", "IF_HdrGen", "IF_HdrTask", "L1_FacCapexMW", "L1_GPUhr_GB200_vsCW",
                            "L1_GPUhr_GB300_vsBE"} <= seen, sorted(set(UNLOCKED) - seen)


def test_unlocked_names_producible():
    rows = {r["ext_name"]: r for r in _rows(os.path.join(REPO, "data", "names", "_interface_map.csv"))}
    assert [n for n in UNLOCKED if rows[n]["producible"] != "yes"] == []


def test_src_operand_inputs_equal_src(wb):
    """SRC_ 運算元輸入的值等於活頁簿 SRC 頁該格（來源欄寫明位址）。"""
    n = 0
    for r in _rows(os.path.join(REPO, "data", "inputs", "dc_cost.csv")):
        if r["name"].startswith("dcc_src_"):
            sh, cell = re.search(r"活頁簿 ([A-Za-z_]+)!([A-Z]+\d+)", r["source"]).groups()
            assert same(float(r["value"]), _want(wb, sh, cell)), r
            n += 1
    assert n == 6


@pytest.mark.parametrize("mod", FACE_MODS)
def test_results_file_up_to_date(mod):
    m = load(mod, REPO)
    m.compute()
    header, rows = m.result_rows()
    with open(m.results_path(), encoding="utf-8") as f:
        on_disk = list(csv.reader(f))
    assert on_disk[0] == header
    assert on_disk[1:] == [[str(x) for x in r] for r in rows], f"data/results/{mod}.csv 未更新"


def test_no_new_module_cycle():
    """就地翻譯新增的跨模組引用：dc_cost → inputs_global、alloc_in → serving；被讀的兩個模組都不讀別的模組，所以不成環。"""
    assert set(load("inputs_global", REPO).ext) == set() and set(load("serving", REPO).ext) == set()
    assert set(load("dc_cost", REPO).ext) == {"spec_rack", "inputs_global"}
    assert set(load("alloc_in", REPO).ext) == {"serving"}


def test_tool_is_rerunnable():
    """重跑工具後，對照表與三個模組的算式表、名稱對照、輸入表不變。"""
    import subprocess
    files = [CELLMAP] + [os.path.join(REPO, "data", k, f"{m}.csv") for m in FACE_MODS for k in ("formulas", "names", "inputs")]
    before = {p: open(p, encoding="utf-8").read() for p in files}
    try:
        subprocess.run([sys.executable, os.path.join(REPO, "tools", "textdb_extract_iface.py")], check=True, capture_output=True)
        assert {p: open(p, encoding="utf-8").read() for p in files} == before
    finally:
        for p, s in before.items():
            with open(p, "w", encoding="utf-8", newline="") as f:
                f.write(s)
