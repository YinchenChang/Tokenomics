"""v22.4 專屬測試（修補版：Google 官方定價頁複核、來源等級 G0-7a 回溯、文字更正；不動任何模型數值）。
讀 LibreOffice 重算後存檔的現行版（model/CURRENT）與封存的 v22.3。工作單 docs/workorders/20261206_v22.4修補版_等級回溯與官方頁複核.md。

  1. 全部 IF_／IFW_／L1_ 名稱逐格與 v22.3 相同（0 個變動）；全部 SRC 值欄、Cap_In 與 Price_Frontier 數值格不變；名稱無增刪。
  2. 來源等級（r1：SRC_DC_018、SRC_PERF_074、SRC_PERF_081 逐字讀取後維持 1）：SRC_PRC_078–089 為 1、090–092 為 2；回溯 14 筆（HW、DC、MOD、PERF）；SRC_PRC_049 維持 1；其餘全部 SRC 紀錄等級不變；原等級逐字保留在同列 W 欄。
  3. Cap_In F2 標記、E576／E577／E578／E579、Decisions SL73-01 更正與 SL74-01、版本字串、GOV 計數。"""
from pathlib import Path

import openpyxl
import pytest
from openpyxl.utils import range_boundaries

REPO = Path(__file__).resolve().parents[2]
V2230 = REPO / "model" / "archive" / "20261205_Tokenomics_v22.3.xlsx"
# v22.5：v22.4 已移到 archive；本檔改為看守封存的 v22.4 檔本身（v22.3 → v22.4 的改變）。現行 v22.5 對 v22.4 的比較由 test_v22500 看守。
V2240 = REPO / "model" / "archive" / "20261206_Tokenomics_v22.4.xlsx"


def model_path() -> Path:
    return V2240

PREFIX = ("IF_", "IFW_", "L1_")
SRC_SHEETS = ("SRC_HW", "SRC_DC", "SRC_Model", "SRC_Perf", "SRC_Price", "SRC_Cap", "SRC_Harness", "SRC_Demand")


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
    return openpyxl.load_workbook(V2230), openpyxl.load_workbook(V2230, data_only=True)


def vals(wb, n):
    wbf, wbv = wb
    sh, rg = wbf.defined_names[n].attr_text.rsplit("!", 1)
    c1, r1, c2, r2 = range_boundaries(rg.replace("$", ""))
    return [wbv[sh.strip("'")].cell(r, c).value for r in range(r1, r2 + 1) for c in range(c1, c2 + 1)]


def _rows(ws):
    return {ws.cell(r, 1).value: r for r in range(5, ws.max_row + 1) if ws.cell(r, 1).value}


# ---------------------------------------------------------------- 1. 必須不變
def test_v22400_prefix_names_cell_for_cell_identical(new, old):
    names = [n for n in old[0].defined_names if n.startswith(PREFIX)]
    assert len(names) == 821, len(names)
    bad = []
    for n in names:
        assert n in new[0].defined_names, n
        a, b = vals(old, n), vals(new, n)
        if len(a) != len(b) or not all(same(x, y) for x, y in zip(a, b)):
            bad.append(n)
    assert bad == [], bad[:10]


def test_v22400_names_unchanged(new, old):
    assert set(new[0].defined_names) == set(old[0].defined_names)


def test_v22400_src_value_columns_and_model_numbers_unchanged(new, old):
    for sh in SRC_SHEETS:
        a, b = old[1][sh], new[1][sh]
        assert a.max_row == b.max_row, sh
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
G4 = {f"SRC_PRC_{i:03d}": 1 for i in range(78, 90)}
BACKFILL = {"SRC_HW_067": 2, "SRC_HW_068": 2, "SRC_HW_069": 2, "SRC_HW_070": 2,
            "SRC_MOD_055": 2, **{f"SRC_MOD_{i:03d}": 2 for i in range(57, 63)}, "SRC_PRC_090": 2, "SRC_PRC_091": 2, "SRC_PRC_092": 2}


def test_v22400_grades(new, old):
    nf, of = new[0], old[0]
    expect = {**G4, **BACKFILL}
    seen = set()
    for sh in SRC_SHEETS:
        rn, ro = _rows(nf[sh]), _rows(of[sh])
        for sid, r in rn.items():
            g_new, g_old = nf[sh].cell(r, 11).value, of[sh].cell(ro[sid], 11).value
            if sid in expect:
                seen.add(sid)
                assert g_new == expect[sid] and g_old != g_new, (sid, g_old, g_new)
                w = str(nf[sh].cell(r, 23).value)
                assert f"來源等級 {g_old} → {g_new}" in w and "G0-7a" in w and f"原等級 {g_old}" in w and "SL74-01" in w, sid
            else:
                assert g_new == g_old, (sid, g_old, g_new)      # 其餘全部 SRC 紀錄（含 SRC_PRC_049 維持 1、SRC_CAP_*）不變
    assert seen == set(expect)
    p = nf["SRC_Price"]
    assert p.cell(_rows(p)["SRC_PRC_049"], 11).value == 1 and "維持 1" in str(p.cell(_rows(p)["SRC_PRC_049"], 23).value)


def test_v22400_g4_official_source_and_original_kept(new, old):
    nf, of = new[0]["SRC_Price"], old[0]["SRC_Price"]
    rn, ro = _rows(nf), _rows(of)
    for sid in G4:
        j = str(nf.cell(rn[sid], 10).value)
        assert j.startswith("Google 官方定價頁 https://ai.google.dev/gemini-api/docs/pricing") and "2026-12-06" in j and "逐字讀取" in j, sid
        old_j = str(of.cell(ro[sid], 10).value)
        assert "｜原出處：" + old_j in j and old_j in str(nf.cell(rn[sid], 23).value), sid      # 原出處逐字保留（J 尾端與 W）
    for sid, old_phrase in (("SRC_PRC_082", "推導"), ("SRC_PRC_088", "推導")):
        w = str(nf.cell(rn[sid], 23).value)
        head, _, tail = w.partition("｜原（v22.4 前）：")
        assert "快取價口徑：官方頁直接列出" in head and "快取價口徑：推導" not in head and "快取價口徑：推導：新鮮輸入" in tail, sid


def test_v22400_prc049_and_older_grade_text_kept(new, old):
    # 先前版本留下的等級更正紀錄不被改動：W 欄舊內容全部仍在
    for sh in ("SRC_Price", "SRC_Cap", "SRC_HW", "SRC_DC", "SRC_Model", "SRC_Perf"):
        rn, ro = _rows(new[0][sh]), _rows(old[0][sh])
        for sid, r in ro.items():
            w_old = str(old[0][sh].cell(r, 23).value)
            w_new = str(new[0][sh].cell(rn[sid], 23).value)
            if w_old not in ("None", ""):
                if sid in ("SRC_PRC_082", "SRC_PRC_088"):
                    continue      # 快取價口徑句依工作單改寫（原句在格末）
                assert w_old in w_new, sid


# ---------------------------------------------------------------- 3. Cap_In F2
def test_v22400_cap_in_f2(new):
    ci = new[0]["Cap_In"]
    assert ci["L360"].value == "Verified"
    for r in (361, 362, 363):
        assert ci.cell(r, 12).value == "Verified", r
        m = str(ci.cell(r, 13).value)
        assert "官方定價頁 2026-12-06 逐字讀取相符" in m and "「Verified（待官方頁複核）」→「Verified」" in m and "待複核" in m, r      # 原來源文字與原標記保留
    m = str(ci["M360"].value)
    assert "deprecated" in m and "2026-12-15" in m and "Carbon 費率" in m and "不改數值" in m
    assert [ci.cell(r, 5).value for r in (360, 361, 362, 363)] == ["=SRC_PRC_078", "=SRC_PRC_081", "=SRC_PRC_084", "=SRC_PRC_087"]      # 公式不變


# ---------------------------------------------------------------- 4. DB_Evidence、Decisions
def test_v22400_evidence(new, old):
    db = new[0]["DB_Evidence"]
    ev = _rows(db)
    assert ev["E577"] < ev["E578"] < ev["E579"] == max(ev.values())
    r = ev["E577"]
    assert db.cell(r, 12).value == "已處理" and db.cell(r, 9).value.startswith("官方頁 $7.50，維持；9.00（justinmckelvey.com）與官方頁不符，不採用")
    assert db.cell(r, 9).value.endswith("｜原：未解；維持 7.50；兩值皆不改變任何前緣")
    assert db.cell(r, 5).value.startswith("Verified（Interested-party 一手；官方定價頁 2026-12-06 逐字讀取）｜原：Analogy（二手；官方定價頁未列）")
    assert "待判定" in str(db.cell(r, 11).value)
    r = ev["E576"]
    assert db.cell(r, 3).value.startswith("Gemini 4 Argon 每任務輸出 token 約 62K（AA 2026-09-30 文章；當時為指數 v4.x 口徑）；同文 Astra max 27K（證據原文未寫版次）")
    assert "同文 GPT-6 Astra max 27K" in db.cell(r, 3).value.split("｜原（v22.3）：")[1]
    a = db.cell(ev["E578"], 3).value + db.cell(ev["E578"], 8).value
    assert "deprecated" in a and "2026-12-15" in a and "Carbon" in a and "只並列" in db.cell(ev["E578"], 9).value and db.cell(ev["E578"], 12).value == "已處理"
    assert "摘要工具" in db.cell(ev["E579"], 3).value and db.cell(ev["E579"], 9).value == "紀錄"


def test_v22400_decisions(new):
    d = new[0]["Decisions"]
    ids = _rows(d)
    assert ids["SL73-01"] < ids["SL74-01"] == max(ids.values())
    t = d.cell(ids["SL73-01"], 4).value
    head, _, tail = t.partition("｜原句（v22.3）：")
    assert "SRC_PRC_081–089 於 v22.4 升 1、090–092 於 v22.4 改 2" in head and "SRC_PRC_081–092 不變（已符合 (ii)）" in tail and "SRC_PRC_081–092 不變（已符合 (ii)）" not in head
    s = d.cell(ids["SL74-01"], 4).value
    assert "G0-7a" in s and "SRC_PRC_078–089" in s and "約 255 筆" in s and "请按照建议及预设去执行" in d.cell(ids["SL74-01"], 6).value
    assert d.cell(ids["SL74-01"], 2).value == "v22.4"


def test_v22400_gov_version_records(new):
    nf, nv = new
    assert (vals(new, "GOV_Errors")[0], vals(new, "GOV_Warnings")[0], vals(new, "GOV_Info")[0]) == (0, 136, 183)      # v22.3 為 0／136／184：I1 −1（E577 結案）；W2 維持 0（r1：SRC_PERF_074 等 3 筆逐字讀取後維持 1 級）
    assert vals(new, "GOV_Warnings")[0] == 136 and new[1]["Checks"]["D88"].value == 0      # W2 = 0
    assert vals(new, "RNG_StaleFlag")[0] == "一致" and vals(new, "RNG_OutCount")[0] == 0
    assert str(vals(new, "RNG_Version")[0]).endswith("v22.4") and str(vals(new, "RNG_Current")[0]).endswith("v22.4")
    assert model_path().name == "20261206_Tokenomics_v22.4.xlsx" and nf["Load_Bearing"]["C3"].value == "2026-12-06"
    rm = nf["README"]
    assert str(rm["A1"].value).startswith("Tokenomics v22.4") and str(rm["B5"].value).startswith("20261206_Tokenomics_v22.4")
    assert "官方定價頁" in str(rm["B5"].value) and "底版 v22.3" in str(rm["B5"].value)


# ---------------------------------------------------------------- r1：三筆逐字讀取維持 1、一致性欄位、IFC_* 不變
def test_v22400_r1_three_records_stay_grade_1(new, old):
    for sh, sid, url, quote in (("SRC_Perf", "SRC_PERF_074", "https://vllm.ai/blog/2026-02-03-dsr1-gb200-part1", "vLLM achieves 26.2K prefill TPGS and 10.1K decode TPGS"),
                                ("SRC_Perf", "SRC_PERF_081", "https://nvidia.github.io/TensorRT-LLM/0.21.0rc1/blogs/Best_perf_practice_on_DeepSeek-R1_in_TensorRT-LLM.html", "Per GPU Output Throughput (tokens/sec/gpu): 1436.1584"),
                                ("SRC_DC", "SRC_DC_018", "https://datacenters.google/efficiency/", "the average annual power usage effectiveness for our global fleet of data centers was 1.09.")):
        ws, wo = new[0][sh], old[0][sh]
        r, ro = _rows(ws)[sid], _rows(wo)[sid]
        assert ws.cell(r, 11).value == 1 == wo.cell(ro, 11).value
        j, n, w = str(ws.cell(r, 10).value), str(ws.cell(r, 14).value), str(ws.cell(r, 23).value)
        assert j.startswith(url) and "逐字讀取 2026-12-06" in j and n.startswith("一手（逐字讀取 2026-12-06）")
        assert str(wo.cell(ro, 10).value) in w and str(wo.cell(ro, 14).value) in w and quote in w      # 原出處、原一手／二手欄、逐字引文都在 W 欄
        assert "原讀取為摘要工具一次讀數；2026-12-06 內建瀏覽器逐字讀取相符，維持 1" in w


def test_v22400_r1_ifc_names_identical_to_v223(new, old):
    for n in [n for n in old[0].defined_names if n.startswith("IFC_")]:
        a, b = vals(old, n), vals(new, n)
        assert len(a) == len(b) and all(same(x, y) for x, y in zip(a, b)), n


def test_v22400_r1_consistency_fields(new, old):
    ws, wo = new[0]["SRC_Price"], old[0]["SRC_Price"]
    rn, ro = _rows(ws), _rows(wo)
    for i in range(78, 90):
        sid = f"SRC_PRC_{i:03d}"
        r = rn[sid]
        assert ws.cell(r, 14).value == "一手（官方定價頁逐字讀取 2026-12-06）" and ws.cell(r, 19).value == "2026-12-06", sid
        assert same(ws.cell(r, 9).value, wo.cell(ro[sid], 9).value), sid      # 價格日期不動
        w = str(ws.cell(r, 23).value)
        assert str(wo.cell(ro[sid], 14).value) in w and "→『2026-12-06』" in w, sid
    db = new[0]["DB_Evidence"]
    ev = _rows(db)
    assert db.cell(ev["E577"], 16).value == 1
    assert db.cell(ev["E567"], 12).value.startswith("已處理（官方頁複核已於 2026-12-06 完成）｜原：已處理（官方頁複核待辦）")
    assert "｜原：Verified（Argon）／Verified 待官方頁複核（其餘三款）" in db.cell(ev["E567"], 5).value
    d = new[0]["Decisions"]
    t = d.cell(_rows(d)["SL74-01"], 4).value
    assert "先降為 3" in t and "改回 1" in t and "SRC_HW_014" in t and "約 255 筆" in t
