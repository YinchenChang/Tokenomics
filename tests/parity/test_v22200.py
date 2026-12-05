"""v22.2 專屬測試（Astra／Sol 層級牌價與能力指數改取 GPT-6.2；v22.1 收尾）。
讀 LibreOffice 重算後存檔的現行版（model/CURRENT）與封存的 v22.1。工作單 docs/workorders/20261204_v22.2_GPT-6.2層級牌價與v22.1收尾.md。

  1. 逐格比較 v22.1 → v22.2（tools/cmp_v22200.py）：預期變動 CSV 的格全部命中；CSV 以外的數值差異只在治理、計數、區間端點與指紋格。
  2. 名稱：無增刪（只新增 SRC_PRC_093–098、SRC_CAP_041／042）；數值改變的契約名稱＝預檢的 80 個＋標籤 IF_FrontModel_Sol；80 個名稱首末格對預檢值（相對 1e-6）。
  3. 必須不變清單；Astra 前緣仍為 Gemini 4 Neon；層級門檻 Astra 62、Sol 57。
  4. 模型名、SRC 連結與取代鏈、來源等級、Gov_Map、DB_Evidence、Decisions、Interface 說明、版本。"""
import contextlib
import io
import json
import re
import sys
import tempfile
from pathlib import Path

import openpyxl
import pytest
from openpyxl.utils import range_boundaries

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "builder"))
sys.path.insert(0, str(REPO / "tools"))
import cmp_v22200  # noqa: E402
import v22200  # noqa: E402

V2210 = REPO / "model" / "archive" / "20261203_Tokenomics_v22.1.xlsx"
# v22.3：v22.2 已移到 archive；本檔改為看守封存的 v22.2 檔本身（v22.1 → v22.2 的改變）。現行 v22.3 對 v22.2 的比較由 test_v22300 看守。
V2220 = REPO / "model" / "archive" / "20261204_Tokenomics_v22.2.xlsx"


def model_path() -> Path:
    return V2220

CSV = REPO / "docs" / "workorders" / "20261204_v22.2_預期變動.csv"
PRERUN = json.loads((REPO / "docs" / "evidence" / "20261204_GPT-6.2_Astra_Sol" / "prerun_contract_diff.json").read_text(encoding="utf-8"))
PREFIX = ("IF_", "IFW_", "IFC_", "L1_", "CHK_", "CAP_")
NUM_EXTRA_OK = {"Gov_Map", "SRC_Index", "SRC_Cap", "SRC_Price", "Load_Bearing", "Alloc"}      # Alloc：RNG_IF_GMDefault_Astra 端點兩列（第 264、266 列）與指紋節
TIERS = ("Luna", "Sol", "Astra", "Terra")


def same(a, b, tol=1e-9):
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= 1e-12 or abs(a - b) <= tol * max(abs(a), abs(b))
    return a == b


@pytest.fixture(scope="module")
def cmp():
    out = Path(tempfile.mkdtemp()) / "cmp.json"
    old_argv = sys.argv
    sys.argv = ["cmp_v22200.py", str(V2210), str(model_path()), str(CSV), str(out)]
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            cmp_v22200.main()
    finally:
        sys.argv = old_argv
    return json.loads(out.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def new():
    return openpyxl.load_workbook(model_path()), openpyxl.load_workbook(model_path(), data_only=True)


@pytest.fixture(scope="module")
def old():
    return openpyxl.load_workbook(V2210), openpyxl.load_workbook(V2210, data_only=True)


def vals(wb, n):
    wbf, wbv = wb
    sh, rg = wbf.defined_names[n].attr_text.rsplit("!", 1)
    c1, r1, c2, r2 = range_boundaries(rg.replace("$", ""))
    return [wbv[sh.strip("'")].cell(r, c).value for r in range(r1, r2 + 1) for c in range(c1, c2 + 1)]


def val(wb, n):
    v = vals(wb, n)
    return v if len(v) > 1 else v[0]


def _isnum(z):
    return str(z).replace(".", "", 1).replace("-", "", 1).replace("e", "", 1).isdigit()


# ---------------------------------------------------------------- 1. 逐格比較
def test_v22200_cells_vs_expected_csv(cmp):
    assert len(cmp["hit"]) == 943, len(cmp["hit"])
    assert cmp.get("csv_off", []) == []
    # 預檢時區間過期旗標為 1、重產區間端點後回原值 0（Alloc C179／C180／R265／C452、Checks D98／D179／D180）；SRC_Price C13–C15、SRC_Cap C29／C30 預檢直接改值，
    # 建置版保留原值（Superseded）並改連新紀錄
    assert sorted((s, c) for s, c, *_ in cmp["csv_same"]) == sorted([("Alloc", "C179"), ("Alloc", "C180"), ("Alloc", "R265"), ("Alloc", "C452"), ("Checks", "D98"), ("Checks", "D179"),
                                                                    ("Checks", "D180"), ("SRC_Price", "C13"), ("SRC_Price", "C14"), ("SRC_Price", "C15"), ("SRC_Cap", "C29"), ("SRC_Cap", "C30")])
    assert sorted(map(tuple, cmp["csv_not_seen"])) == [("Alloc", f"{c}{r}") for c in "CE" for r in (1365, 1366, 1367)]      # 指紋節（SRC_Price C13–C15 的指紋列改為新紀錄）
    for s, c, c2, x, y in cmp["extra"]:
        if _isnum(x) and _isnum(y):
            assert s in NUM_EXTRA_OK, (s, c, x, y)
    alloc = sorted({int(re.sub(r"\D", "", c)) for s, c, c2, x, y in cmp["extra"] if s == "Alloc" and _isnum(x) and _isnum(y)})
    assert alloc == [264, 266], alloc
    assert not [e for e in cmp["extra"] if e[0] in ("Interface", "Theory_Rev", "L1", "Price_Frontier") and _isnum(e[3]) and _isnum(e[4])]
    # 公式文字改變：Cap_In 14 格（層級牌價與指數連結）；SRC 頁與 SRC_Index 為列位移／範圍端點
    assert sum(1 for e in cmp["formula"] if e[0] == "Cap_In") == 14


# ---------------------------------------------------------------- 2. 名稱
def test_v22200_names(new, old):
    nf, of = set(new[0].defined_names), set(old[0].defined_names)
    assert of <= nf and nf - of == {f"SRC_PRC_{i:03d}" for i in range(93, 99)} | {"SRC_CAP_041", "SRC_CAP_042"}


def test_v22200_80_names_vs_prerun(new, old):
    assert len(PRERUN) == 80
    for n, (f0, f1, l0, l1) in PRERUN.items():
        a, b = vals(old, n), vals(new, n)
        assert same(a[0], f0, 1e-6) and same(a[-1], l0, 1e-6), (n, "舊值")
        assert same(b[0], f1, 1e-6) and same(b[-1], l1, 1e-6), (n, b[0], f1, b[-1], l1)


def test_v22200_changed_contract_names_are_the_prerun_set(new, old):
    changed = set()
    for n in old[0].defined_names:
        if n.startswith(PREFIX) and n in new[0].defined_names:
            a, b = vals(old, n), vals(new, n)
            if len(a) != len(b) or not all(same(x, y) for x, y in zip(a, b)):
                changed.add(n)
    assert changed == set(PRERUN) | {"IF_FrontModel_Sol"}      # IF_FrontModel_Sol：標籤 GPT-6.1 Sol → GPT-6.2 Sol（模型名）


# ---------------------------------------------------------------- 3. 必須不變
def test_v22200_must_not_change(new, old):
    pats = [r"L1_RevGW_PQ_", r"IF_HoldEcon", r"IF_TokGW_", r"IF_FullCost", r"IF_FrontRef_"]
    exact = {"L1_LReqFleet_Full", "L1_LTotalFleetVDisc", "L1_M_2025", "GOV_Errors"}
    for n in old[0].defined_names:
        if n not in new[0].defined_names:
            continue
        hit = n in exact or any(re.match(p, n) for p in pats) or "NonNV" in n or (re.match(r"IF_Price\w*_(Luna|Terra)$", n)) or re.match(r"IF_FrontModel_(Luna|Astra|Terra)$", n)
        if hit:
            a, b = vals(old, n), vals(new, n)
            assert len(a) == len(b) and all(same(x, y) for x, y in zip(a, b)), n
    assert val(new, "GOV_Errors") == 0


def test_v22200_l1_m_series_mechanical(new, old):
    """L1_M*_Ser：2025 欄不變，2026 各欄隨 L1_M 機械上升（工作單「必須不變」清單與預檢本身矛盾處，見報告待 Project 判斷）。"""
    ratio = val(new, "L1_M") / val(old, "L1_M")
    assert same(ratio, 1.68717434481552 / 1.4426825180199, 1e-9)
    for n in ("L1_MAPI_Ser", "L1_MFleet_Ser", "L1_MImplied_Ser", "L1_MSeat_Ser", "L1_MSub_Ser"):
        a, b = vals(old, n), vals(new, n)
        assert same(a[0], b[0]), n
        assert all(1.0 < y / x <= ratio * (1 + 1e-9) for x, y in zip(a[1:], b[1:])), n      # 同向上升、幅度不超過 L1_M 的 +16.9%（部分欄為混合）
    assert same(val(new, "L1_M") * val(new, "IF_PxEffMix"), val(old, "L1_M") * val(old, "IF_PxEffMix"), 1e-3)


def test_v22200_frontier_and_thresholds(new):
    assert val(new, "IF_FrontModel_Luna") == "GPT-6 Luna" and val(new, "IF_FrontModel_Sol") == "GPT-6.2 Sol"
    assert val(new, "IF_FrontModel_Astra") == "Gemini 4 Neon" and val(new, "IF_FrontModel_Terra") == "GPT-6.1 Terra"
    assert same(val(new, "IF_FrontRef_Astra"), 2.352)
    idx = val(new, "B4_MktIndex")
    assert idx[1] == 57 and idx[2] == 62 and idx[0] == 28 and idx[13] == 51      # Luna 28、Sol 57、Astra 62、Terra 51
    pf = new[1]["Price_Frontier"]
    assert [pf.cell(26, c).value for c in range(3, 7)] == ["GPT-6 Luna", "GPT-6.2 Sol", "Gemini 4 Neon", "GPT-6.1 Terra"]
    assert [pf.cell(34, c).value for c in range(3, 7)] == [4, 0, 0, 0]


def test_v22200_tier_prices(new):
    ci = new[1]["Cap_In"]
    assert [ci[f"{c}{r}"].value for r in (6, 7, 8) for c in "E"] == [8, 0.4, 40] and [ci[f"{c}{r}"].value for r in (6, 7, 8) for c in "D"] == [2, 0.1, 10]
    assert [ci.cell(48, c).value for c in (5, 6, 7)] == [8, 0.4, 40] and [ci.cell(47, c).value for c in (5, 6, 7)] == [2, 0.1, 10]
    assert ci["I47"].value == 57 and ci["I48"].value == 62 and ci["K47"].value == "2026-11-17" and ci["K48"].value == "2026-11-17"
    assert same(val(new, "IF_PriceRef_Astra")[0] if isinstance(val(new, "IF_PriceRef_Astra"), list) else val(new, "IF_PriceRef_Astra"), 6.272)


def test_v22200_architecture_cost_side_unchanged(new, old):
    for n in ("B4_Disc", "B4_MixPaid", "B4_MixFree", "B4_MixPaid25"):
        if n in old[0].defined_names:
            assert vals(old, n) == vals(new, n), n
    for n in old[0].defined_names:
        if re.match(r"IF_(CostDec|CostPre|CostCache|TokRack|TokGW|Life|AmortTD|HarR)_", n) or n.startswith(("ARCH_", "TRN_")):
            a, b = vals(old, n), vals(new, n)
            assert len(a) == len(b) and all(same(x, y) for x, y in zip(a, b)), n


# ---------------------------------------------------------------- 4. 模型名、SRC、紀錄、版本
def test_v22200_labels_and_links(new):
    nf, nv = new
    ci = nf["Cap_In"]
    assert ci["A47"].value == "GPT-6.2 Sol" and ci["A48"].value == "GPT-6.2 Astra"
    assert [ci[f"{c}{r}"].value for r, c in [(6, "D"), (7, "D"), (8, "D"), (6, "E"), (7, "E"), (8, "E")]] == ["=SRC_PRC_096", "=SRC_PRC_097", "=SRC_PRC_098", "=SRC_PRC_093", "=SRC_PRC_094", "=SRC_PRC_095"]
    assert [ci.cell(47, c).value for c in (5, 6, 7, 9)] == ["=SRC_PRC_096", "=SRC_PRC_097", "=SRC_PRC_098", "=SRC_CAP_041"]
    assert [ci.cell(48, c).value for c in (5, 6, 7, 9)] == ["=SRC_PRC_093", "=SRC_PRC_094", "=SRC_PRC_095", "=SRC_CAP_042"]
    # 沒有其他格還讀 Superseded 的舊紀錄
    pat = re.compile(r"SRC_PRC_(006|008|009|010|011|049)\b|SRC_CAP_(025|026)\b")
    for ws in nf.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str) and c.value.startswith("=") and pat.search(c.value):
                    raise AssertionError((ws.title, c.coordinate, c.value))
    assert "GPT-6.2" in str(nv["Price_Frontier"]["A7"].value) and str(nv["Price_Frontier"]["A8"].value) == "GPT-6.2 Astra"


def test_v22200_src_records(new):
    nf, _ = new
    sp = nf["SRC_Price"]
    rows = {sp.cell(r, 1).value: [sp.cell(r, c).value for c in range(1, 24)] for r in range(5, sp.max_row + 1)}
    for sid, v in zip([f"SRC_PRC_{i:03d}" for i in range(93, 99)], (8, 0.4, 40, 2, 0.1, 10)):
        r = rows[sid]
        assert r[2] == v and r[14] == "Active" and r[10] == 1 and r[11] == "利害關係方" and r[8] == "2026-11-17" and r[9].startswith("https://openai.com/index/introducing-gpt-6-2-astra-sol/")
        assert str(r[17]).startswith("免（C1")
    old_new = {"SRC_PRC_009": "SRC_PRC_093", "SRC_PRC_010": "SRC_PRC_094", "SRC_PRC_011": "SRC_PRC_095", "SRC_PRC_006": "SRC_PRC_096", "SRC_PRC_049": "SRC_PRC_097", "SRC_PRC_008": "SRC_PRC_098"}
    orig = {"SRC_PRC_009": 10, "SRC_PRC_010": 1, "SRC_PRC_011": 50, "SRC_PRC_006": 2, "SRC_PRC_049": 0.1, "SRC_PRC_008": 10}
    for o, n in old_new.items():
        assert rows[o][14] == "Superseded" and rows[o][15] == n and rows[o][2] == orig[o], o      # 原值保留
    sc = nf["SRC_Cap"]
    cap = {sc.cell(r, 1).value: [sc.cell(r, c).value for c in range(1, 24)] for r in range(5, sc.max_row + 1)}
    assert cap["SRC_CAP_041"][2] == 57 and cap["SRC_CAP_042"][2] == 62 and cap["SRC_CAP_041"][14] == cap["SRC_CAP_042"][14] == "Active"
    assert cap["SRC_CAP_025"][14] == cap["SRC_CAP_026"][14] == "Superseded" and cap["SRC_CAP_025"][15] == "SRC_CAP_041" and cap["SRC_CAP_026"][2] == 57 and cap["SRC_CAP_025"][2] == 55
    assert cap["SRC_CAP_042"][9].startswith("https://artificialanalysis.ai/models/gpt-6-2-astra") and cap["SRC_CAP_041"][9].startswith("https://artificialanalysis.ai/models/gpt-6-2-sol")
    for i in range(24, 43):      # D-1：G0-7 → 2 級
        assert cap[f"SRC_CAP_{i:03d}"][10] == 2, i
    assert "原等級 1" in str(cap["SRC_CAP_030"][22]) and "G0-7" in str(cap["SRC_CAP_030"][22])


def test_v22200_gov_version_records(new):
    nf, nv = new
    assert (val(new, "GOV_Errors"), val(new, "GOV_Warnings"), val(new, "GOV_Info")) == (0, 136, 183)      # v22.1 為 0／136／183：W1 持平（新六筆牌價 R 欄＝免，與 SRC_PRC_009–011 相同）
    assert val(new, "RNG_StaleFlag") == "一致" and val(new, "RNG_OutCount") == 0
    assert str(val(new, "RNG_Version")).endswith("v22.2") and str(val(new, "RNG_Current")).endswith("v22.2")
    assert v22200.VERSION + ".xlsx" == model_path().name and nf["Load_Bearing"]["C3"].value == "2026-12-04"
    rm = nf["README"]
    assert str(rm["A1"].value).startswith("Tokenomics v22.2") and str(rm["B5"].value).startswith("20261204_Tokenomics_v22.2")
    gm = nf["Gov_Map"]
    rows = {gm.cell(r, 4).value: r for r in range(5, gm.max_row + 1) if gm.cell(r, 3).value == "Cap_In"}
    for cell, lo, hi in (("I53", 20, 26), ("I56", 31, 37)):
        r = rows[cell]
        assert gm.cell(r, 6).value == "原始數據" and (gm.cell(r, 11).value, gm.cell(r, 12).value) == (lo, hi)
        assert "原類別 Analogy" in gm.cell(r, 15).value and "v22.2 更正" in gm.cell(r, 15).value and "追認" in gm.cell(r, 13).value
    d = nf["Decisions"]
    ids = {d.cell(r, 1).value: r for r in range(5, d.max_row + 1)}
    assert "SL72-01" in ids and "GM720" in d.cell(ids["SL71-01"], 8).value and "GM721" in d.cell(ids["SL71-01"], 8).value
    t = d.cell(ids["SL72-01"], 4).value
    assert "J1" in t and "J2" in t and "可撤回" in t and "不是對 OpenAI Astra 毛利的判斷" in t and "照建議繼續" in d.cell(ids["SL72-01"], 6).value
    db = nf["DB_Evidence"]
    ev = {db.cell(r, 1).value: r for r in range(5, db.max_row + 1)}
    assert {"E571", "E572", "E573", "E574"} <= set(ev)
    assert str(db.cell(ev["E568"], 3).value).startswith("AA 每任務成本：Gemini 4 四款高於 GPT-6.2 Astra／Sol（GPT-6 Astra、GPT-6.1 Sol 未讀到）｜原（v22.1）")
    assert "只並列" in db.cell(ev["E574"], 9).value and "65.8M" in db.cell(ev["E574"], 3).value and "60.9M" in db.cell(ev["E574"], 3).value
    assert "採納" in db.cell(ev["E571"], 9).value and "只並列" in db.cell(ev["E572"], 9).value and "不是對 OpenAI Astra 毛利的判斷" in db.cell(ev["E573"], 3).value
    r = [r for r in range(5, nf["Interface"].max_row + 1) if str(nf["Interface"].cell(r, 1).value).endswith("[IF_GMDefault_Astra]")][0]
    assert "不是對 OpenAI Astra 毛利的判斷" in nf["Interface"].cell(r, 26).value
    assert "牌價與能力指數自 v22.2 起取 GPT-6.2" in nf["Arch"]["A2"].value


def test_v22200_stale_text_fixed(new):
    nf, _ = new
    M = "｜原（v22.1 前）："
    ci = nf["Cap_In"]
    for ref, old_frag in (("M51", "指數未取得（Anthropic 自稱達 Fable 5.1 水準"), ("M58", "指數未取得"), ("A60", "Terra 能力指數暫空白"), ("A60", "本表全部取 v4.3／v4.3.2")):
        s = ci[ref].value
        assert M in s and old_frag in s.split(M, 1)[1], ref
        assert old_frag not in s.split(M, 1)[0], ref
    s = nf["Price_Frontier"]["A2"].value
    assert "Terra 能力指數空白，J7 (b)" in s.split(M, 1)[1] and "Terra 能力指數空白" not in s.split(M, 1)[0]
    assert "AA v5.0.2 單一設定 19" in ci["M58"].value and "AA v5.0.2 Max 59" in ci["M51"].value
