"""v22.5 專屬測試（次版：承重輸入來源逐字補讀、Epoch GPT-6 Astra 改值 9.4e26、vLLM 線索登錄、v22.4 文字待辦）。
讀 LibreOffice 重算後存檔的現行版（model/CURRENT）與封存的 v22.4。工作單 docs/workorders/20261206_v22.5_承重來源補讀與Epoch改值.md。

  1. 全部 IF_／IFW_ 名稱逐格與 v22.4 相同（0 變動）；L1_ 只有 Epoch 外部對照列的 5 個名稱變動（含連帶的 L1_AstraScale）且值符合；名稱無增刪。
  2. SRC_MOD_055＝9.4e26、低高不變、等級 1；SRC_HW_067–070 等級 1；其餘 SRC 等級不變。
  3. E580–E582、SL75-01、D360／W82 文字、E567 P 欄、版本字串、GOV 計數、IFC_* 不變。"""
from pathlib import Path

import openpyxl
import pytest
from openpyxl.utils import range_boundaries


REPO = Path(__file__).resolve().parents[2]
V2240 = REPO / "model" / "archive" / "20261206_Tokenomics_v22.4.xlsx"
# v22.6：v22.5 已移到 archive；本檔改為看守封存的 v22.5 檔本身（v22.4 → v22.5 的改變）。現行 v22.6 對 v22.5 的比較由 test_v22600 看守。
V2250 = REPO / "model" / "archive" / "20261206_Tokenomics_v22.5.xlsx"


def model_path() -> Path:
    return V2250
SRC_SHEETS = ("SRC_HW", "SRC_DC", "SRC_Model", "SRC_Perf", "SRC_Price", "SRC_Cap", "SRC_Harness", "SRC_Demand")
L1_CHANGED = {"L1_PretrainFLOP_Astra_Ext": 9.4e26, "L1_AstraExtTok_180B": 9.4e26 / (6 * 180e9) / 1e12,
              "L1_AstraExtTok_400B": 9.4e26 / (6 * 400e9) / 1e12, "L1_AstraExtTok_800B": 9.4e26 / (6 * 800e9) / 1e12}
L1_DERIVED = "L1_AstraScale"      # Ext ÷ bottom-up（L1_PretrainFLOP_Astra 6.84e25）；Ext 改值的機械連帶


def same(a, b, tol=1e-9):
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= 1e-12 or abs(a - b) <= tol * max(abs(a), abs(b))
    return a == b


@pytest.fixture(scope="module")
def new():
    return openpyxl.load_workbook(model_path()), openpyxl.load_workbook(model_path(), data_only=True)


@pytest.fixture(scope="module")
def old():
    return openpyxl.load_workbook(V2240), openpyxl.load_workbook(V2240, data_only=True)


def vals(wb, n):
    wbf, wbv = wb
    sh, rg = wbf.defined_names[n].attr_text.rsplit("!", 1)
    c1, r1, c2, r2 = range_boundaries(rg.replace("$", ""))
    return [wbv[sh.strip("'")].cell(r, c).value for r in range(r1, r2 + 1) for c in range(c1, c2 + 1)]


def _rows(ws):
    return {ws.cell(r, 1).value: r for r in range(5, ws.max_row + 1) if ws.cell(r, 1).value}


def _changed(new, old, prefixes):
    out = []
    for n in [n for n in old[0].defined_names if n.startswith(prefixes)]:
        assert n in new[0].defined_names, n
        a, b = vals(old, n), vals(new, n)
        if len(a) != len(b) or not all(same(x, y) for x, y in zip(a, b)):
            out.append(n)
    return out


# ---------------------------------------------------------------- 1. 必須不變／預期變動
def test_v22500_if_ifw_ifc_zero_change(new, old):
    assert len([n for n in old[0].defined_names if n.startswith(("IF_", "IFW_"))]) == 373
    assert _changed(new, old, ("IF_", "IFW_")) == []
    assert _changed(new, old, ("IFC_",)) == []


def test_v22500_l1_only_epoch_rows_change(new, old):
    ch = set(_changed(new, old, ("L1_",)))
    assert ch == set(L1_CHANGED) | {L1_DERIVED}, ch
    for n, want in L1_CHANGED.items():
        assert same(vals(new, n)[0], want, 1e-9), (n, vals(new, n))
    assert same(vals(new, "L1_PretrainFLOP_Astra_Ext_Lo")[0], 5e26) and same(vals(new, "L1_PretrainFLOP_Astra_Ext_Hi")[0], 2e27)
    for n in ("L1_AstraExtTok_180B", "L1_AstraExtTok_400B", "L1_AstraExtTok_800B"):      # 區間未變，_Lo／_Hi 不變
        assert vals(new, n + "_Lo") == vals(old, n + "_Lo") and vals(new, n + "_Hi") == vals(old, n + "_Hi")
    assert same(vals(new, L1_DERIVED)[0], 9.4e26 / vals(new, "L1_PretrainFLOP_Astra")[0])
    assert round(vals(new, "L1_AstraExtTok_180B")[0]) == 870 and round(vals(new, "L1_AstraExtTok_400B")[0]) == 392 and round(vals(new, "L1_AstraExtTok_800B")[0]) == 196


def test_v22500_names_unchanged_and_other_sheets(new, old):
    assert set(new[0].defined_names) == set(old[0].defined_names)
    for sh in ("Calib", "Spec_Rack", "Price_Frontier", "Interface"):
        a, b = old[1][sh], new[1][sh]
        for row in a.iter_rows():
            for c in row:
                if isinstance(c.value, (int, float)) and not isinstance(c.value, bool):
                    assert same(c.value, b[c.coordinate].value), (sh, c.coordinate)


# ---------------------------------------------------------------- 2. SRC 等級與 Epoch
def test_v22500_epoch_row(new, old):
    ws, wo = new[0]["SRC_Model"], old[0]["SRC_Model"]
    r, ro = _rows(ws)["SRC_MOD_055"], _rows(wo)["SRC_MOD_055"]
    assert ws.cell(r, 3).value == 9.4e26 and ws.cell(r, 4).value == 5e26 and ws.cell(r, 5).value == 2e27 and ws.cell(r, 11).value == 1 and wo.cell(ro, 11).value == 2
    j, w = str(ws.cell(r, 10).value), str(ws.cell(r, 23).value)
    assert "Training compute (FLOP)＝9.4e+26" in j and "2026-12-06" in j
    assert "This suggests around 9e26 FLOP" in w.split("｜v22.5：Epoch 改值")[0] and "This suggests around 1e27 FLOP" not in w.split("｜v22.5：Epoch 改值")[0]
    tail = w.split("｜v22.5：Epoch 改值", 1)[1]
    assert "This suggests around 1e27 FLOP" in tail and "1.0001e+27" in tail and str(wo.cell(ro, 10).value) in tail and "原等級 2" in tail and "改值日期不明" in tail


def test_v22500_grades(new, old):
    expect = {"SRC_HW_067": 1, "SRC_HW_068": 1, "SRC_HW_069": 1, "SRC_HW_070": 1, "SRC_MOD_055": 1}
    for sh in SRC_SHEETS:
        rn, ro = _rows(new[0][sh]), _rows(old[0][sh])
        assert set(rn) == set(ro), sh
        for sid, r in rn.items():
            g_new, g_old = new[0][sh].cell(r, 11).value, old[0][sh].cell(ro[sid], 11).value
            assert g_new == expect.get(sid, g_old), (sid, g_old, g_new)
            for c in range(3, 10):
                if sid == "SRC_MOD_055" and c == 3:
                    continue
                assert same(new[0][sh].cell(r, c).value, old[0][sh].cell(ro[sid], c).value), (sid, c)
    for sid in ("SRC_HW_067", "SRC_HW_068", "SRC_HW_069", "SRC_HW_070"):
        ws, wo = new[0]["SRC_HW"], old[0]["SRC_HW"]
        r, ro = _rows(ws)[sid], _rows(wo)[sid]
        assert "2026-12-06 內建瀏覽器逐字讀取相符" in str(ws.cell(r, 10).value) and str(wo.cell(ro, 10).value) in str(ws.cell(r, 10).value)
        assert str(wo.cell(ro, 23).value) in str(ws.cell(r, 23).value) and "來源等級 2 → 1" in str(ws.cell(r, 23).value)
    for sh, sid in (("SRC_Demand", "SRC_DEM_001"), ("SRC_Demand", "SRC_DEM_014"), ("SRC_Perf", "SRC_PERF_036"), ("SRC_Perf", "SRC_PERF_037"), ("SRC_Perf", "SRC_PERF_041")):
        w = str(new[0][sh].cell(_rows(new[0][sh])[sid], 23).value)
        assert "v22.5：2026-12-06 內建瀏覽器逐字複核相符（原句：" in w and "等級維持 1" in w, sid
    for sh, sid in (("SRC_Demand", "SRC_DEM_012"), ("SRC_Perf", "SRC_PERF_009")):      # 不動
        assert new[0][sh].cell(_rows(new[0][sh])[sid], 23).value == old[0][sh].cell(_rows(old[0][sh])[sid], 23).value, sid


# ---------------------------------------------------------------- 3. 文字、E580–E582、SL75-01、E567、D360
def test_v22500_current_texts(new):
    ci, l1 = new[0]["Cap_In"], new[0]["L1"]
    assert "Epoch 9.4e26 為 GPT-6 Astra" in ci["A290"].value and "｜原（v22.4）：" in ci["A290"].value
    for ref in ("G294", "G295", "G296"):
        head, _, tail = str(ci[ref].value).partition("｜原（v22.4）：")
        assert "180B 基準 870T（463–1,852T）、400B 392T、800B 196T" in head and "926T" in tail
    for ref in ("C66", "C108", "C109", "C110", "U108", "U109", "U110"):
        head, _, tail = str(l1[ref].value).partition("｜原（v22.4）：")
        assert "Epoch 9.4e26" in head and "Epoch 1.0e27" not in head and "Epoch 1.0e27" in tail, ref


def test_v22500_evidence_decisions_text(new, old):
    db = new[0]["DB_Evidence"]
    ev = _rows(db)
    assert ev["E579"] < ev["E580"] < ev["E581"] < ev["E582"] == max(ev.values())
    assert "9.4e26" in db.cell(ev["E580"], 9).value and "0.068 → 0.073" in db.cell(ev["E580"], 9).value and db.cell(ev["E580"], 16).value == 1
    assert "4 筆升 1" in db.cell(ev["E581"], 3).value and db.cell(ev["E581"], 9).value == "紀錄" and "255" in db.cell(ev["E581"], 11).value
    assert db.cell(ev["E582"], 9).value == "只登錄、不採用、不連結任何模型格" and db.cell(ev["E582"], 17).value == "利害關係方" and "2.41" in db.cell(ev["E582"], 7).value
    assert db.cell(ev["E567"], 16).value == 1 and "來源等級欄（P）2 → 1" in db.cell(ev["E567"], 11).value
    d = new[0]["Decisions"]
    ids = _rows(d)
    assert ids["SL74-01"] < ids["SL75-01"] == max(ids.values()) and d.cell(ids["SL75-01"], 2).value == "v22.5"
    t = d.cell(ids["SL73-01"], 4).value
    head, _, tail = t.partition("｜原句（v22.4）：")
    assert "其餘 SRC_CAP_024–042 不變；SRC_PRC_081–089 於 v22.4 升 1；090–092 於 v22.4 改 2" in head and "SRC_CAP_024–042、SRC_PRC_081–089 於 v22.4 升 1、090–092" in tail
    assert "DB_Evidence E567" in d.cell(ids["SL74-01"], 8).value
    ws = new[0]["SRC_Price"]
    for i in range(78, 90):
        w = str(ws.cell(_rows(ws)[f"SRC_PRC_{i:03d}"], 23).value)
        assert "原一手／二手欄（N）未改；" not in w and "→『一手（官方定價頁逐字讀取 2026-12-06）』" in w, i


def test_v22500_gov_version_records(new):
    nf = new[0]
    assert (vals(new, "GOV_Errors")[0], vals(new, "GOV_Warnings")[0], vals(new, "GOV_Info")[0]) == (0, 136, 183)
    assert vals(new, "RNG_StaleFlag")[0] == "一致" and vals(new, "RNG_OutCount")[0] == 0
    assert str(vals(new, "RNG_Version")[0]).endswith("v22.5") and str(vals(new, "RNG_Current")[0]).endswith("v22.5")
    assert model_path().name == "20261206_Tokenomics_v22.5.xlsx" and nf["Load_Bearing"]["C3"].value == "2026-12-06"
    rm = nf["README"]
    assert str(rm["A1"].value).startswith("Tokenomics v22.5") and str(rm["B5"].value).startswith("20261206_Tokenomics_v22.5") and "底版 v22.4" in str(rm["B5"].value)
