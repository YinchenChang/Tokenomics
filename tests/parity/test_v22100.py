"""v22.1 專屬測試（Cap_In F 節能力指數換 Artificial Analysis Intelligence Index v5.0.2；新增 F2 節 Gemini 4 四款候選與 Price_Frontier A2 續表）。
讀 LibreOffice 重算後存檔的現行版（model/CURRENT）與封存的 v22.0。工作單 docs/workorders/20261203_v22.1_AA_v5換版與Gemini4.md。

  1. 逐格比較 v22.0 → v22.1（tools/cmp_v22100.py）：預期變動 CSV 的格全部命中；CSV 以外的數值差異只在治理與計數格。
  2. 名稱：舊名稱全留，只新增 B4_Mkt2*（10）、SRC_CAP_024–040、SRC_PRC_078–092；OpenAI 層級的牌價、混合、m、L、持有成本逐值不變。
  3. 四層級前緣（模型與牌價／有效價）、中國合格家數、Kimi K3 空白不合格、A／A2 並列規則、B 節公式涵蓋 A2。
  4. GOV 計數、版本、SRC 取代鏈、DB_Evidence E566–E570、Decisions SL71-01、README。"""
import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

import openpyxl
import pytest
from openpyxl.utils import range_boundaries

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "builder"))
sys.path.insert(0, str(REPO / "tools"))
import cmp_v22100  # noqa: E402
import v22100  # noqa: E402

V2200 = REPO / "model" / "archive" / "20261105_Tokenomics_v22.0.xlsx"
# v22.2：v22.1 已移到 archive；本檔改為看守封存的 v22.1 檔本身（v22.0 → v22.1 的改變）。現行 v22.2 對 v22.1 的比較由 test_v22200 看守。
V2210 = REPO / "model" / "archive" / "20261203_Tokenomics_v22.1.xlsx"


def model_path() -> Path:
    return V2210

CSV = REPO / "docs" / "workorders" / "20261203_v22.1_預期變動.csv"
NEW_MKT2 = {f"B4_Mkt2{x}" for x in ("Model", "Vendor", "Country", "Open", "In", "Cache", "Out", "Peak", "Index", "China")}
NEW_SRC = {f"SRC_CAP_{i:03d}" for i in range(24, 41)} | {f"SRC_PRC_{i:03d}" for i in range(78, 93)}
TIERS = ("Luna", "Sol", "Astra", "Terra")
# 與 OpenAI 層級有關、v22.1 必須逐值不變的名稱（牌價、混合、m、L、持有成本）
UNCHANGED = ([f"IF_{p}_{t}" for t in TIERS for p in ("PriceFresh", "PriceCached", "PriceThink", "PriceOut", "PriceRef", "MixPaid", "Life", "CacheStore",
                                                    "TokRack", "TokGW", "CostDec", "AmortTD", "HarR")]
             + ["IF_HoldEcon", "IF_HoldAcct", "IF_GPUhrEcon", "IF_RackPrice", "L1_MFleet", "L1_LReqFleet", "IF_PxEffMix", "B4_MixPaid", "B4_MixFree"])
NUM_EXTRA_OK = {"Checks", "Gov_Map", "SRC_Index", "Load_Bearing", "SRC_Cap", "SRC_Price"}
FRONT = {"Luna": ("GPT-6 Luna", 0.100444444444444, 0.0803555555555556),
         "Sol": ("GPT-6.1 Sol", 1.96, 1.568),
         "Astra": ("Gemini 4 Neon", 2.94, 2.352),
         "Terra": ("GPT-6.1 Terra", 0.98, 0.784)}


def same(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= 1e-12 or abs(a - b) <= 1e-9 * max(abs(a), abs(b))
    return a == b


@pytest.fixture(scope="module")
def cmp():
    out = Path(tempfile.mkdtemp()) / "cmp.json"
    old_argv = sys.argv
    sys.argv = ["cmp_v22100.py", str(V2200), str(model_path()), str(CSV), str(out)]
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            cmp_v22100.main()
    finally:
        sys.argv = old_argv
    return json.loads(out.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def new():
    return openpyxl.load_workbook(model_path()), openpyxl.load_workbook(model_path(), data_only=True)


@pytest.fixture(scope="module")
def old():
    return openpyxl.load_workbook(V2200), openpyxl.load_workbook(V2200, data_only=True)


def val(wb, n):
    wbf, wbv = wb
    sh, rg = wbf.defined_names[n].attr_text.rsplit("!", 1)
    c1, r1, c2, r2 = range_boundaries(rg.replace("$", ""))
    v = [wbv[sh.strip("'")].cell(r, c).value for r in range(r1, r2 + 1) for c in range(c1, c2 + 1)]
    return v if len(v) > 1 else v[0]


def _isnum(z):
    return str(z).replace(".", "", 1).replace("-", "", 1).replace("e", "", 1).isdigit()


# ---------------------------------------------------------------- 1. 逐格比較
def test_v22100_cells_vs_expected_csv(cmp):
    assert len(cmp["hit"]) == 315, len(cmp["hit"])
    assert cmp.get("csv_off", []) == []
    # 預檢時過期旗標為 2、重產區間後回原值 0（Checks D83／D97、Gov_Map AC481／AC482）；Cap_In I51／I58／I59 舊檔為空白，算新增
    assert sorted((s, c) for s, c, *_ in cmp["csv_same"]) == [("Checks", "D83"), ("Checks", "D97"), ("Gov_Map", "AC481"), ("Gov_Map", "AC482")]
    assert sorted(map(tuple, cmp["csv_not_seen"])) == [("Cap_In", "I51"), ("Cap_In", "I58"), ("Cap_In", "I59")]
    for s, c, c2, x, y in cmp["extra"]:
        if _isnum(x) and _isnum(y):
            assert s in NUM_EXTRA_OK, (s, c, x, y)
    checks = {(c, x, y) for s, c, c2, x, y in cmp["extra"] if s == "Checks" and _isnum(x) and _isnum(y)}
    assert checks == {("D87", "130", "133"), ("D98", "133", "136")}, checks


# ---------------------------------------------------------------- 2. 名稱
def test_v22100_names(new, old):
    nf, of = set(new[0].defined_names), set(old[0].defined_names)
    assert of <= nf and nf - of == NEW_MKT2 | NEW_SRC and len(nf - of) == 42


def test_v22100_openai_tier_values_unchanged(new, old):
    for n in UNCHANGED:
        if n not in old[0].defined_names:
            continue
        a, b = val(old, n), val(new, n)
        a, b = (a if isinstance(a, list) else [a]), (b if isinstance(b, list) else [b])
        assert len(a) == len(b) and all(same(x, y) for x, y in zip(a, b)), n


# ---------------------------------------------------------------- 3. 前緣
def test_v22100_four_frontiers(new):
    for t, (model, lst, eff) in FRONT.items():
        assert val(new, f"IF_FrontModel_{t}") == model, t
        assert same(val(new, f"IF_FrontRef_{t}"), eff), (t, val(new, f"IF_FrontRef_{t}"))
    ref = val(new, "B4_FrontRef")
    assert all(same(a, FRONT[t][2]) for a, t in zip(ref, TIERS))
    pf = new[1]["Price_Frontier"]
    assert [pf.cell(26, c).value for c in range(3, 7)] == [FRONT[t][0] for t in TIERS]
    assert all(same(pf.cell(25, c).value, FRONT[t][1]) for c, t in zip(range(3, 7), TIERS))
    assert [pf.cell(34, c).value for c in range(3, 7)] == [4, 0, 0, 0]
    assert pf["C32"].value == "GLM-5.3-Flash"
    assert [pf.cell(31, c).value for c in range(4, 7)] == ["無合格"] * 3


def test_v22100_f2_a2_rows(new):
    assert val(new, "B4_Mkt2Model") == ["Gemini 4 Argon", "Gemini 4 Carbon", "Gemini 4 Neon", "Gemini 4 Hydrogen"]
    assert val(new, "B4_Mkt2Index") == [51, 60, 62, 54] and val(new, "B4_Mkt2In") == [4, 4, 3, 1.5]
    assert val(new, "B4_Mkt2Cache") == [0.2, 0.2, 0.15, 0.075] and val(new, "B4_Mkt2Out") == [20, 20, 15, 7.5]
    assert val(new, "B4_Mkt2China") == [0, 0, 0, 0] and val(new, "B4_Mkt2Vendor") == ["Google"] * 4
    nf = new[0]
    pf = nf["Price_Frontier"]
    for r in (25, 26, 27, 31, 32, 34):      # B 節同時涵蓋 A（6–19）與 A2（50–53）
        for c in range(3, 7):
            f = str(pf.cell(r, c).value)
            assert "$50:" in f.replace("$", "$") or "50:" in f, (r, c, f)
    assert "MIN($N$6:$N$19,$N$50:$N$53)" in pf["E25"].value
    assert str(pf["A54"].value).startswith("A2 節為續表")


def test_v22100_aa_v5_index_and_kimi(new):
    idx = val(new, "B4_MktIndex")
    assert idx == [28, 55, 57, 50, 44, 59, 32, 23, 32, 28, 34, None, 19, 51]
    ci = new[0]["Cap_In"]
    assert [ci.cell(r, 10).value for r in range(46, 60) if r != 57] == ["v5.0.2"] * 13
    assert ci["I57"].value in (None, "")      # Kimi K3：AA v5 未列，維持空白，不入前緣合格
    assert "Kimi K3" in str(ci["A57"].value)


# ---------------------------------------------------------------- 4. 治理、版本、紀錄
def test_v22100_gov_version_records(new):
    nf, nv = new
    assert (val(new, "GOV_Errors"), val(new, "GOV_Warnings"), val(new, "GOV_Info")) == (0, 136, 183)
    assert val(new, "RNG_StaleFlag") == "一致" and val(new, "RNG_OutCount") == 0
    assert str(val(new, "RNG_Version")).endswith("v22.1") and str(val(new, "RNG_Current")).endswith("v22.1")
    assert v22100.VERSION + ".xlsx" == model_path().name and nf["Load_Bearing"]["C3"].value == "2026-12-03"
    d = nf["Decisions"]
    ids = [d.cell(r, 1).value for r in range(5, d.max_row + 1)]
    assert "SL71-01" in ids
    db = nf["DB_Evidence"]
    assert {"E566", "E567", "E568", "E569", "E570"} <= {db.cell(r, 1).value for r in range(5, db.max_row + 1)}
    sp = {nf["SRC_Price"].cell(r, 1).value: nf["SRC_Price"].cell(r, 15).value for r in range(5, nf["SRC_Price"].max_row + 1)}
    assert all(sp[f"SRC_PRC_{i:03d}"] == "Active" for i in range(78, 90)) and all(sp[f"SRC_PRC_{i:03d}"] == "Alt" for i in (90, 91, 92))
    sc = nf["SRC_Cap"]
    st = {sc.cell(r, 1).value: sc.cell(r, 15).value for r in range(5, sc.max_row + 1)}
    assert all(st[f"SRC_CAP_{i:03d}"] == "Active" for i in list(range(24, 37)) + list(range(37, 41)))
    assert all(st[f"SRC_CAP_{i:03d}"] == "Superseded" for i in (1, 2, 3, 5, 6, 7, 8, 9, 10, 11, 22))
    assert nf["Cap_In"]["I46"].value == "=SRC_CAP_024" and nf["Cap_In"]["I360"].value == "=SRC_CAP_037"
    assert nf["Cap_In"]["E360"].value == "=SRC_PRC_078" or str(nf["Cap_In"]["E360"].value).startswith("=SRC_PRC_")
    rm = nf["README"]
    assert str(rm["A1"].value).startswith("Tokenomics v22.1") and str(rm["B5"].value).startswith("20261203_Tokenomics_v22.1")
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    assert "三層只給基準與輸入區間，情境只留在個股" in readme and "非 OpenAI 模型只進 Cap_In F／F2 前緣比較，不另建層級" in readme
