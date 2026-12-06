"""v22.3 專屬測試（修補版：來源等級規則 G0-7a 明文化並套用、文字更正、12-05 月度補登；不動任何模型數值）。
讀 LibreOffice 重算後存檔的現行版（model/CURRENT）與封存的 v22.2。工作單 docs/workorders/20261205_v22.2修補版_來源等級規則與文字更正.md。

  1. 全部 IF_／IFW_／L1_ 名稱逐格與 v22.2 相同（0 個變動）；全部 SRC 值欄、Cap_In 與 Price_Frontier 數值格不變；名稱無增刪。
  2. 來源等級：SRC_PRC_078–080、093–098 為 2；SRC_CAP_025／026 為 3；其餘 SRC_CAP_024–042、SRC_PRC_081–092 不變；原等級逐字保留在同列 W 欄。
  3. 文字：E573 K 現行句不含被撤回的推論（原句在格末）；Cap_In M51／M58 無多餘分號；G282 舊句為 v22.1 檔的逐字原文。
  4. DB_Evidence E575–E577、Decisions SL73-01、版本字串、GOV 計數。"""
import re
from pathlib import Path

import openpyxl
import pytest
from openpyxl.utils import range_boundaries

REPO = Path(__file__).resolve().parents[2]
# v22.4：v22.3 已移到 archive；本檔改為看守封存的 v22.3 檔本身（v22.2 → v22.3 的改變）。現行 v22.4 對 v22.3 的比較由 test_v22400 看守。
V2230 = REPO / "model" / "archive" / "20261205_Tokenomics_v22.3.xlsx"
V2220 = REPO / "model" / "archive" / "20261204_Tokenomics_v22.2.xlsx"
V2210 = REPO / "model" / "archive" / "20261203_Tokenomics_v22.1.xlsx"
PREFIX = ("IF_", "IFW_", "L1_")


def model_path() -> Path:
    return V2230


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
    return openpyxl.load_workbook(V2220), openpyxl.load_workbook(V2220, data_only=True)


def vals(wb, n):
    wbf, wbv = wb
    sh, rg = wbf.defined_names[n].attr_text.rsplit("!", 1)
    c1, r1, c2, r2 = range_boundaries(rg.replace("$", ""))
    return [wbv[sh.strip("'")].cell(r, c).value for r in range(r1, r2 + 1) for c in range(c1, c2 + 1)]


def _rows(ws):
    return {ws.cell(r, 1).value: r for r in range(5, ws.max_row + 1) if ws.cell(r, 1).value}


# ---------------------------------------------------------------- 1. 必須不變
def test_v22300_prefix_names_cell_for_cell_identical(new, old):
    names = [n for n in old[0].defined_names if n.startswith(PREFIX)]
    assert len(names) >= 800, len(names)
    bad = []
    for n in names:
        assert n in new[0].defined_names, n
        a, b = vals(old, n), vals(new, n)
        if len(a) != len(b) or not all(same(x, y) for x, y in zip(a, b)):
            bad.append(n)
    assert bad == [], bad[:10]


def test_v22300_names_unchanged(new, old):
    assert set(new[0].defined_names) == set(old[0].defined_names)


def test_v22300_src_value_columns_and_model_numbers_unchanged(new, old):
    for sh in ("SRC_Price", "SRC_Cap"):
        a, b = old[1][sh], new[1][sh]
        assert a.max_row == b.max_row
        for r in range(5, a.max_row + 1):
            for c in range(1, 10):      # A–I：ID、指標、數值、低、高、單位、口徑、適用對象、日期
                assert same(a.cell(r, c).value, b.cell(r, c).value), (sh, r, c)
            assert a.cell(r, 15).value == b.cell(r, 15).value, (sh, r, "狀態")
    for sh in ("Cap_In", "Price_Frontier"):
        a, b = old[1][sh], new[1][sh]
        for row in a.iter_rows():
            for c in row:
                if isinstance(c.value, (int, float)) and not isinstance(c.value, bool):
                    assert same(c.value, b[c.coordinate].value), (sh, c.coordinate)


# ---------------------------------------------------------------- 2. 來源等級
GRADE_EXPECT = {**{f"SRC_PRC_{i:03d}": 2 for i in (78, 79, 80)}, **{f"SRC_PRC_{i:03d}": 2 for i in range(93, 99)}, "SRC_CAP_025": 3, "SRC_CAP_026": 3}


def test_v22300_grades(new, old):
    nf = new[0]
    for sh, pre in (("SRC_Price", "SRC_PRC_"), ("SRC_Cap", "SRC_CAP_")):
        rn, ro = _rows(nf[sh]), _rows(old[0][sh])
        for sid, r in rn.items():
            if not str(sid).startswith(pre):
                continue
            g_new, g_old = nf[sh].cell(r, 11).value, old[0][sh].cell(ro[sid], 11).value
            if sid in GRADE_EXPECT:
                assert g_new == GRADE_EXPECT[sid] and g_old != g_new, (sid, g_old, g_new)
                w = str(nf[sh].cell(r, 23).value)
                assert f"來源等級 {g_old} → {g_new}" in w and "G0-7a" in w and "原等級" in w and "SL73-01" in w, sid
            else:
                assert g_new == g_old, (sid, g_old, g_new)      # 其餘 SRC_CAP_024–042、SRC_PRC_081–092 與所有舊紀錄不變
    # 原等級逐字保留：Superseded 的兩筆在 v22.1 為 1、v22.2 為 2，W 欄兩段更正紀錄都在
    w = str(nf["SRC_Cap"].cell(_rows(nf["SRC_Cap"])["SRC_CAP_025"], 23).value)
    assert "v22.2 D-1：來源等級 1 → 2" in w and "v22.3 G0-7a：來源等級 2 → 3" in w


def test_v22300_second_reading_notes(new):
    sc = new[0]["SRC_Cap"]
    rows = _rows(sc)
    for sid in ("SRC_CAP_027", "SRC_CAP_028", "SRC_CAP_034"):
        r = rows[sid]
        assert sc.cell(r, 11).value == 2 and "12-05 第二次讀數相符" in str(sc.cell(r, 23).value), sid


def test_v22300_all_prc_and_cap_grades_in_range(new):
    """SRC_CAP_024–042、SRC_PRC_078–098 沒有 1 級——除 SRC_PRC_090–092（Argon 推廣價，Alt；工作單未列入，等級維持 1，列入報告「待 Project 判斷」）。"""
    left_as_is = {"SRC_PRC_090", "SRC_PRC_091", "SRC_PRC_092"}
    for sh, pre, lo, hi in (("SRC_Price", "SRC_PRC_", 78, 98), ("SRC_Cap", "SRC_CAP_", 24, 42)):
        ws = new[0][sh]
        for sid, r in _rows(ws).items():
            if str(sid).startswith(pre) and lo <= int(str(sid)[-3:]) <= hi and sid not in left_as_is:
                assert ws.cell(r, 11).value in (2, 3), (sid, ws.cell(r, 11).value)
    ws = new[0]["SRC_Price"]
    assert all(ws.cell(_rows(ws)[i], 11).value == 1 for i in left_as_is)


# ---------------------------------------------------------------- 3. 文字更正
def test_v22300_e573_retracted_inference(new, old):
    db = new[0]["DB_Evidence"]
    r = _rows(db)["E573"]
    k = str(db.cell(r, 11).value)
    head, _, tail = k.partition("｜原（v22.2，已撤回）：")
    bad = "若屬實則成本側應下降、毛利不會轉負那麼多"
    assert bad not in head and bad in tail
    assert "token 效率是每任務 token 數，與每百萬 token 的毛利不同口徑，不能據此推論成本側" in head
    ro = _rows(old[0]["DB_Evidence"])["E573"]
    assert tail == "官方稱 6.2 token 效率較高（E572，未量化），若屬實則成本側應下降、毛利不會轉負那麼多。"      # 原句逐字
    assert str(old[0]["DB_Evidence"].cell(ro, 11).value).count(bad) == 1
    assert k.endswith(tail)


def test_v22300_cap_in_text(new):
    ci = new[0]["Cap_In"]
    for ref in ("M51", "M58"):
        s = ci[ref].value
        assert "｜原（v22.1 前）：；" not in s and "｜原（v22.1 前）：指數未取得" in s, ref
    v221 = openpyxl.load_workbook(V2210)["Cap_In"]["G282"].value
    g = ci["G282"].value
    assert "｜原（v22.1 前）：" + v221 + "｜v22.3 註：" in g      # 舊句為 v22.1 檔逐字原文，新註另起
    assert g.startswith("主要差距來自 Astra：GPT-6.2 Astra（8／40）比 2025 下半年的頂層")
    assert "v22.2 起現行 Astra 牌價為 GPT-6.2 的 8／40；本句其餘論斷不變）" not in g.split("｜v22.3 註：")[0]


# ---------------------------------------------------------------- 4. 補登、Decisions、版本、GOV
def test_v22300_evidence_and_decision(new):
    nf, _ = new
    db = nf["DB_Evidence"]
    ev = _rows(db)
    assert ev["E574"] < ev["E575"] < ev["E576"] < ev["E577"] == max(ev.values()) or ev["E577"] == db.max_row
    assert db.cell(ev["E575"], 9).value == "促銷到期（類 d），不作 L 反方證據" and db.cell(ev["E575"], 16).value == 2
    assert "introductory price" in db.cell(ev["E575"], 3).value or "推廣價" in db.cell(ev["E575"], 3).value
    assert "只並列（Block 5 對照）" in db.cell(ev["E576"], 9).value and "62K" in db.cell(ev["E576"], 3).value and "113M" in db.cell(ev["E576"], 9).value + db.cell(ev["E576"], 8).value + db.cell(ev["E576"], 11).value
    assert db.cell(ev["E577"], 9).value.startswith("未解；維持 7.50") and "9.00" in db.cell(ev["E577"], 3).value and db.cell(ev["E577"], 12).value == "待判定"
    d = nf["Decisions"]
    ids = _rows(d)
    t = d.cell(ids["SL73-01"], 4).value
    assert "G0-7a" in t and "SRC_PRC_078–080" in t and "SRC_CAP_025／026" in t and "照预设继续做" in d.cell(ids["SL73-01"], 6).value
    assert d.cell(ids["SL73-01"], 2).value == "v22.3" and ids["SL73-01"] == max(ids.values())


def test_v22300_gov_version_records(new):
    nf, nv = new
    assert (vals(new, "GOV_Errors")[0], vals(new, "GOV_Warnings")[0], vals(new, "GOV_Info")[0]) == (0, 136, 184)      # v22.2 為 0／136／183：I1「DB_Evidence 待判定」+1（E577）；W1 持平
    assert vals(new, "RNG_StaleFlag")[0] == "一致" and vals(new, "RNG_OutCount")[0] == 0
    assert str(vals(new, "RNG_Version")[0]).endswith("v22.3") and str(vals(new, "RNG_Current")[0]).endswith("v22.3")
    assert model_path().name == "20261205_Tokenomics_v22.3.xlsx" and nf["Load_Bearing"]["C3"].value == "2026-12-05"
    rm = nf["README"]
    assert str(rm["A1"].value).startswith("Tokenomics v22.3") and str(rm["B5"].value).startswith("20261205_Tokenomics_v22.3")
    assert "G0-7a" in str(rm["B5"].value)
