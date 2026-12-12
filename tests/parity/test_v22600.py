"""v22.6 專屬測試（修補版：OpenAI 2026 Q3 實績、11 月營收落後內部目標、GPT-6.3 Astra——只登錄證據；不動任何模型數值）。
讀 LibreOffice 重算後存檔的現行版（model/CURRENT）與封存的 v22.5。工作單 docs/workorders/20261212_v22.6修補版_OpenAI營收證據登錄.md。

  1. 全部 IF_／IFW_／IFC_／L1_ 名稱逐格與 v22.5 相同（0 個變動）；名稱無增刪；全部 SRC 值欄與等級不變；除 README、DB_Evidence、Decisions 外，
     公式文字逐格相同，值只有版本字串與建置日的機械連帶（Load_Bearing C3／N 欄、Alloc C177／C178）。
  2. DB_Evidence E583–E586（接在 E582 之後；其餘列與 v22.5 完全相同）、Decisions SL76-01（末列；其餘列相同）。
  3. E584 的 5% 規則落在「只並列」；GOV 0／136／183 不變；版本字串。"""
from pathlib import Path

import openpyxl
import pytest
from openpyxl.utils import range_boundaries

from conftest import model_path

REPO = Path(__file__).resolve().parents[2]
V2250 = REPO / "model" / "archive" / "20261206_Tokenomics_v22.5.xlsx"
PREFIX = ("IF_", "IFW_", "IFC_", "L1_")
SRC_SHEETS = ("SRC_HW", "SRC_DC", "SRC_Model", "SRC_Perf", "SRC_Price", "SRC_Cap", "SRC_Harness", "SRC_Demand")
TEXT_SHEETS = {"README", "DB_Evidence", "Decisions"}
MECHANICAL = {("Load_Bearing", "C3"), ("Alloc", "C177"), ("Alloc", "C178")}      # 版本字串與建置日；Load_Bearing N 欄（距建置日天數）另列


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
    return openpyxl.load_workbook(V2250), openpyxl.load_workbook(V2250, data_only=True)


def vals(wb, n):
    wbf, wbv = wb
    sh, rg = wbf.defined_names[n].attr_text.rsplit("!", 1)
    c1, r1, c2, r2 = range_boundaries(rg.replace("$", ""))
    return [wbv[sh.strip("'")].cell(r, c).value for r in range(r1, r2 + 1) for c in range(c1, c2 + 1)]


def _rows(ws):
    return {ws.cell(r, 1).value: r for r in range(5, ws.max_row + 1) if ws.cell(r, 1).value}


# ---------------------------------------------------------------- 1. 必須不變
def test_v22600_prefix_names_cell_for_cell_identical(new, old):
    names = [n for n in old[0].defined_names if n.startswith(PREFIX)]
    assert len(names) == 825, len(names)           # IF_ 307、IFW_ 66、IFC_ 4、L1_ 448
    bad = [n for n in names if n not in new[0].defined_names or len(vals(old, n)) != len(vals(new, n))
           or not all(same(a, b) for a, b in zip(vals(old, n), vals(new, n)))]
    assert bad == [], bad[:10]
    assert set(new[0].defined_names) == set(old[0].defined_names)


def test_v22600_src_values_and_grades_unchanged(new, old):
    for sh in SRC_SHEETS:
        wn, wo = new[0][sh], old[0][sh]
        assert wn.max_row == wo.max_row, sh
        for r in range(5, wo.max_row + 1):
            for c in range(1, wo.max_column + 1):
                assert same(wn.cell(r, c).value, wo.cell(r, c).value), (sh, r, c)


def test_v22600_every_other_cell_unchanged(new, old):
    """除 README／DB_Evidence／Decisions 外：公式文字全部相同；值只有機械連帶。"""
    diffs = []
    for ws in old[0].worksheets:
        if ws.title in TEXT_SHEETS:
            continue
        wn, vo, vn = new[0][ws.title], old[1][ws.title], new[1][ws.title]
        assert wn.max_row == ws.max_row and wn.max_column == ws.max_column, ws.title
        for row in ws.iter_rows():
            for c in row:
                cn = wn[c.coordinate]
                if (ws.title, c.coordinate) in MECHANICAL or (ws.title == "Load_Bearing" and c.column_letter == "N"):
                    continue
                if c.value != cn.value or not same(vo[c.coordinate].value, vn[c.coordinate].value):
                    diffs.append((ws.title, c.coordinate))
    assert diffs == [], diffs[:10]


# ---------------------------------------------------------------- 2. DB_Evidence、Decisions
def test_v22600_evidence_rows(new, old):
    db, dbo = new[0]["DB_Evidence"], old[0]["DB_Evidence"]
    ev, evo = _rows(db), _rows(dbo)
    assert max(evo) == "E582" or evo["E582"] == max(evo.values())
    assert [e for e in ev if e not in evo] == ["E583", "E584", "E585", "E586"]
    assert evo["E582"] < ev["E583"] < ev["E584"] < ev["E585"] < ev["E586"] == max(ev.values())
    for e, r in evo.items():                                              # 舊列逐格相同
        for c in range(1, 19):
            assert db.cell(ev[e], c).value == dbo.cell(r, c).value, (e, c)
    for e in ("E583", "E584", "E585", "E586"):
        r = ev[e]
        assert db.cell(r, 2).value == "2026-12-12" and db.cell(r, 10).value == "v22.6" and db.cell(r, 14).value == "—"
        assert db.cell(r, 17).value == "利害關係方" and db.cell(r, 16).value == 2
        assert "v22.6 新增列" in str(db.cell(r, 11).value) and "v22.6 新增列" in str(db.cell(r, 18).value)
        assert db.cell(r, 12).value == "已處理" and str(db.cell(r, 15).value) == "—"


def test_v22600_evidence_values_read_from_v225(new, old):
    db = new[0]["DB_Evidence"]
    ev = _rows(db)
    G = {e: str(db.cell(ev[e], 7).value) for e in ev if e in ("E583", "E584", "E585", "E586")}
    l1m = vals(old, "L1_M")[0]
    assert f"{l1m:.4f}" in G["E583"] and f"{vals(old, 'L1_M_2026Q1')[0]:.4f}" in G["E583"] and f"{vals(old, 'L1_M_FY2026')[0]:.4f}" in G["E583"]
    assert "無 Q3 欄" in G["E583"] and "Q3 季營收 10" in str(db.cell(ev["E583"], 8).value)
    ci = old[1]["Cap_In"]
    assert ci["F187"].value == 35 and ci["F185"].value == 36 and ci["F186"].value == 1
    assert "第 187 列 F 欄" in G["E584"] and "＝35 " in G["E584"] and "36" in G["E584"] and f"{vals(old, 'L1_RevGW_PQ_VR200_FY')[0]:.2f}" in G["E584"]
    assert ci["C226"].value == -0.09 and "0.15" in G["E585"] and "−0.09" in G["E585"] and vals(old, "IF_MixPaid_Astra")[0] == 0.15
    assert [ci["E6"].value, ci["E7"].value, ci["E8"].value] == [8, 0.4, 40] and "8.00／0.40／40.00" in G["E586"]
    assert f"{vals(old, 'L1_M_Sub')[0]:.4f}" in G["E586"] and db.cell(ev["E586"], 13).value == "SRC_PRC_093–095"


def test_v22600_e584_rule(new):
    """5% 規則：含廣告同口徑 36 對推得 34.9 ＝ +3.2%（≤ 5%）→ 只並列、狀態已處理。"""
    db = new[0]["DB_Evidence"]
    r = _rows(db)["E584"]
    assert abs(36 / 34.9 - 1) < 0.05
    assert db.cell(r, 9).value == "只並列（現值在推得區間附近，不改值）" and db.cell(r, 12).value == "已處理"
    k = str(db.cell(r, 11).value)
    assert "+3.2%" in k and "+0.3%" in k and "第 186 列" in k and "含廣告" in k
    h = str(db.cell(r, 8).value)
    assert "Q3 取 9.9–10.05" in h and "49–51" in h and "0–6%" in h and "34.4–35.3" in h and "34.8–35.0" in h and "來源未寫" in h
    ev = _rows(db)
    assert "季增一倍（為 Q2 的 2 倍）" in str(db.cell(ev["E583"], 8).value) and "OpenRouter 份額流失一項部分為摘要工具讀數（等級 3）" in str(db.cell(ev["E585"], 11).value)


def test_v22600_decisions(new, old):
    d, do = new[0]["Decisions"], old[0]["Decisions"]
    ids, ido = _rows(d), _rows(do)
    assert [i for i in ids if i not in ido] == ["SL76-01"] and ids["SL76-01"] == max(ids.values()) and ids["SL75-01"] == ido["SL75-01"]
    assert d.cell(ids["SL76-01"], 2).value == "v22.6" and d.cell(ids["SL76-01"], 7).value == "v22.6 已建"
    for i, r in ido.items():
        for c in range(1, 11):
            assert d.cell(ids[i], c).value == do.cell(r, c).value, (i, c)
    t = str(d.cell(ids["SL76-01"], 4).value)
    assert "L1_M_2026Q3" in t and "E583–E586" in t and "不改任何值" in t


# ---------------------------------------------------------------- 3. GOV、版本字串
def test_v22600_gov_version_records(new):
    nf = new[0]
    assert (vals(new, "GOV_Errors")[0], vals(new, "GOV_Warnings")[0], vals(new, "GOV_Info")[0]) == (0, 136, 183)
    assert vals(new, "RNG_StaleFlag")[0] == "一致" and vals(new, "RNG_OutCount")[0] == 0
    assert str(vals(new, "RNG_Version")[0]).endswith("v22.6") and str(vals(new, "RNG_Current")[0]).endswith("v22.6")
    assert model_path().name == "20261212_Tokenomics_v22.6.xlsx" and nf["Load_Bearing"]["C3"].value == "2026-12-12"
    rm = nf["README"]
    assert str(rm["A1"].value).startswith("Tokenomics v22.6") and str(rm["B5"].value).startswith("20261212_Tokenomics_v22.6")
    assert "底版 v22.5" in str(rm["B5"].value) and "以下為 v22.5（次版，底版 v22.4：" in str(rm["B5"].value)
