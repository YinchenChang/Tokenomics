"""文字資料庫 段 G3：治理類頁面（Alloc O／P 節、Checks、Gov_Map、SRC_Index）改成資料表＋程式檢查。

驗收分兩種：
  (甲) 寫成規則算式的格：以 v22.6 基線重算，與活頁簿逐格相同（數值相對誤差 ≤ 1e-9、文字逐字）。
  (乙) 改成程式檢查的部分：只比「結論相同」（筆數、旗標文字、通過／失敗），並逐列比 Gov_Map 的旗標欄。
資料表的原值（端點、指紋、判斷欄、決策登錄）與活頁簿逐字相同。
"""
import csv
import os
import sys

import openpyxl
import pytest
from openpyxl.utils import column_index_from_string

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "tools"))

import textdb_extract_g3 as X  # noqa: E402
import textdb_gov as TG  # noqa: E402
import textdb_govmap as GM  # noqa: E402

XLSX = os.path.join(REPO, "model", "20261212_Tokenomics_v22.6.xlsx")
TOL = 1e-9


def _rows(path):
    with open(os.path.join(REPO, path), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _same(a, b):
    if TG.isnum(a) and TG.isnum(b):
        return abs(a - b) <= TOL * max(abs(a), abs(b)) or abs(a - b) < 1e-12
    return a == b


@pytest.fixture(scope="module")
def wv():
    return openpyxl.load_workbook(XLSX, data_only=True)


@pytest.fixture(scope="module")
def wf():
    return openpyxl.load_workbook(XLSX)


@pytest.fixture(scope="module")
def gov():
    return TG.Gov(baseline=True)


# ---------------------------------------------------------------- A. Alloc O、P 節與 RNG_StaleFlag
def test_rng_endpoints_verbatim_and_complete(wv, wf):
    """端點表：活頁簿 O 節每一個有值的下限、上限都在表裡，數值逐位元相同；每個名稱三列齊全。"""
    ws = wv["Alloc"]
    ends = _rows("data/gov/v22_6/rng_endpoints.csv")
    seen = set()
    for e in ends:
        cell = e["cell"].split("!")[1]
        col = column_index_from_string("".join(ch for ch in cell if ch.isalpha()))
        r = int("".join(ch for ch in cell if ch.isdigit()))
        assert ws.cell(r, 1).value == e["name"] and ws.cell(r, 2).value == "基準（即時）"
        assert float(e["lo"]) == ws.cell(r - 1, col).value and float(e["hi"]) == ws.cell(r + 1, col).value, e["cell"]
        seen.add((r, col))
    want = {(r, c) for r in range(183, 444) for c in range(3, 18)
            if ws.cell(r, 2).value == "基準（即時）" and wf["Alloc"].cell(r, c).value is not None}
    assert seen == want and len(ends) == 871 and len({e["name"] for e in ends}) == 87
    meta = {r["key"]: r["value"] for r in _rows("data/gov/v22_6/rng_meta.csv")}
    assert meta["rng_version"] == ws["C177"].value


def test_rng_live_values_cellwise(wv, gov):
    """(甲) 871 格「基準（即時）」由文字資料庫重算，與 v22.6 逐格相同；全部落在區間內（RNG_OutCount＝0）。"""
    ws = wv["Alloc"]
    ends = gov.rng_endpoints()
    bad = [(e["cell"], e["live"], ws[e["cell"].split("!")[1]].value, e["error"]) for e in ends
           if e["error"] or not _same(e["live"], ws[e["cell"].split("!")[1]].value)]
    assert not bad, bad[:5]
    assert sum(1 for e in ends if e["outside"]) == ws["C179"].value == 0


def test_rng_fingerprint(wv, wf, gov):
    """(乙) 指紋 925 格：記錄值與活頁簿 D 欄逐位元相同；能對到輸入表的格以基線輸入比對，不符 0（＝活頁簿 C452）。"""
    ws = wv["Alloc"]
    rows = _rows("data/gov/v22_6/rng_fingerprint.csv")
    assert len(rows) == ws["C451"].value == 925
    for i, r in enumerate(rows):
        x = 455 + i
        assert (ws.cell(x, 1).value, ws.cell(x, 2).value) == (r["sheet"], r["cell"])
        assert float(r["recorded"]) == ws.cell(x, 4).value
        assert r["kind"] in ("input", "layout", "verify_band") and bool(r["textdb"]) == (r["kind"] == "input")
    fps = gov.rng_fingerprint()
    assert sum(1 for f in fps if f["mismatch"]) == ws["C452"].value == 0
    assert sum(1 for f in fps if f["mismatch"] is not None) == sum(1 for r in rows if r["kind"] != "layout") == 686
    assert sum(1 for r in rows if r["kind"] == "input") == 638
    # 驗證項目的通過帶（48 格）不走輸入表：比對 checks_verify.csv 的 lo／hi 欄
    ver = {int(v["xlsx_row"]): v for v in _rows("data/gov/checks_verify.csv")}
    n = 0
    for r in rows:
        if r["kind"] == "verify_band":
            v = ver[int(r["cell"][1:])]
            assert float(v["lo" if r["cell"][0] == "H" else "hi"]) == float(r["recorded"]), r
            n += 1
    assert n == 48
    # 其餘 239 格是版面常數（表頭的世代、層級索引等），文字資料庫沒有可改的輸入：只保留記錄值
    assert sum(1 for r in rows if r["kind"] == "layout") == 239


def test_rng_stale_flag_baseline(wv, gov):
    """RNG_StaleFlag 在 v22.6 基線下逐字等於活頁簿；RG1–RG3 的結論相同。"""
    ws, rs = wv["Alloc"], gov.rng_status()
    assert rs["stale_flag"] == ws["C180"].value == "一致"
    assert rs["rng_current"] == ws["C178"].value and rs["rng_version"] == ws["C177"].value
    ch = wv["Checks"]
    assert int(rs["rng_version"] != rs["rng_current"]) == ch["D178"].value
    assert int(rs["out_count"] > 0) == ch["D179"].value and int(rs["fp_mismatch"] > 0) == ch["D180"].value


def test_rng_stale_flag_reacts():
    """旗標會動：端點版本、任一格出界、任一輸入指紋不符，三者任一成立就是「區間過期」。"""
    class Fake(TG.Gov):
        def __init__(self, ends, fps):
            self._e, self._f = ends, fps

        def rng_endpoints(self):
            return self._e

        def rng_fingerprint(self):
            return self._f
    ok_e, bad_e = [{"outside": False}], [{"outside": True}]
    ok_f, bad_f, na_f = [{"mismatch": False}], [{"mismatch": True}], [{"mismatch": None}]
    assert Fake(ok_e, ok_f + na_f).rng_status()["stale_flag"] == "一致"
    assert Fake(bad_e, ok_f).rng_status()["stale_flag"] == "區間過期"
    assert Fake(ok_e, bad_f).rng_status()["stale_flag"] == "區間過期"
    g = Fake(ok_e, ok_f)
    orig = TG.read_csv
    try:
        TG.read_csv = lambda p: [{"key": "rng_version", "value": "舊版"}] if p.endswith("rng_meta.csv") else orig(p)
        assert g.rng_status()["stale_flag"] == "區間過期"
    finally:
        TG.read_csv = orig


def test_stale_flag_producible_and_all_names():
    """對照表：RNG_StaleFlag 由程式檢查出值；259 個下游名稱全部可出值。"""
    names = _rows("data/names/_interface_map.csv")
    row = next(r for r in names if r["ext_name"] == "RNG_StaleFlag")
    assert row["producible"] == "yes" and row["textdb_names"] == "rng.stale_flag"
    assert len(names) == 260 and all(r["producible"] == "yes" for r in names)


# ---------------------------------------------------------------- B. Checks
def test_checks_rules_cellwise(wv, gov):
    """(甲) Checks 頁寫成規則算式的格，與 v22.6 逐格相同。"""
    ws = wv["Checks"]
    res = gov.checks()
    bad = [(c["cell"], c["value"], ws[c["cell"].split("!")[1]].value, c["error"]) for c in res
           if c["error"] or not _same(c["value"], ws[c["cell"].split("!")[1]].value)]
    assert not bad, bad[:5]
    assert len(res) == len(_rows("data/gov/checks_rules.csv")) >= 148


def test_verify_items_and_counts(wv, gov):
    """V 節 26 個驗證項目：E 逐格相同、F（通過／失敗／警示／文字）逐字相同；四個計數相同。"""
    ws = wv["Checks"]
    items = gov.verify_items()
    assert len(items) == 26
    ver = {v["id"]: v for v in _rows("data/gov/checks_verify.csv")}
    for i in items:
        r = int(ver[i["id"]]["xlsx_row"])
        assert i["error"] is None, i
        assert _same(i["e"], ws.cell(r, 5).value), (i["id"], i["e"], ws.cell(r, 5).value)
        assert _same(i["result"], ws.cell(r, 6).value), (i["id"], i["result"], ws.cell(r, 6).value)
        for fld, col in (("lo", 8), ("hi", 9)):
            assert TG.typed(ver[i["id"]][fld]) == ws.cell(r, col).value
    vc = gov.verify_counts()
    assert (vc["verify_total"], vc["verify_pass"], vc["verify_fail"], vc["verify_warn"]) == tuple(
        ws[f"F{r}"].value for r in (144, 145, 146, 147)) == (21, 13, 7, 1)


def test_checks_map_covers_every_check(wv, wf):
    """對照表：Checks 頁每一列有公式（或有等級）的檢查都有一列；記下的 v22.6 結論與活頁簿相同；狀態欄只有六種。"""
    ws, wsf = wv["Checks"], wf["Checks"]
    cmap = _rows("data/names/_checks_map.csv")
    rows = {int(r["xlsx_row"]) for r in cmap}
    for r in range(4, wsf.max_row + 1):
        has_f = any(isinstance(wsf.cell(r, c).value, str) and wsf.cell(r, c).value.startswith("=") for c in range(2, 10))
        if has_f and r != 100:
            assert r in rows, f"Checks 第 {r} 列沒有對照"
    for r in cmap:
        assert r["status"] in ("rule", "program", "covered", "not_applicable", "partial", "pending")
        assert r["status"] in ("rule", "program", "covered") and r["program"] or r["why"], r
        sh_cell = r["wb_cell"].split("!")[1]
        assert X.txt(ws[sh_cell].value) == r["wb_result_v22_6"], r["check_id"]
    assert sorted(r["check_id"] for r in cmap if r["status"] in ("pending", "partial")) == ["B65", "B68", "H3", "I1", "I2", "K6"]


# ---------------------------------------------------------------- C. Gov_Map、SRC_Index、依賴清單
def test_govmap_table_verbatim(wv):
    """Gov_Map 判斷欄：721 列逐字相同（原值不得遺失或改寫）。"""
    ws = wv["Gov_Map"]
    rows = _rows("data/gov/gov_map.csv")
    assert len(rows) == 721
    for r in rows:
        x = int(r["xlsx_row"])
        for col, fld in X.GM_COLS:
            assert X.txt(ws.cell(x, column_index_from_string(col)).value) == r[fld], (x, fld)
    used = {column_index_from_string(c) for c, _ in X.GM_COLS} | set(range(17, 37))   # Q–AJ 是公式欄（由程式重算）
    extra = [(x, c) for x in range(5, ws.max_row + 1) for c in range(1, ws.max_column + 1)
             if c not in used and ws.cell(x, c).value is not None]
    assert not extra, extra[:5]


def test_govmap_low_high_rules(wv, wf, gov):
    """(甲) Gov_Map 的低、高在活頁簿是公式的 266 格：264 格寫成規則，以基線重算與 v22.6 逐格相同（其餘 2 格用表裡的原值）。"""
    ws = wv["Gov_Map"]
    n = left = 0
    for r in _rows("data/gov/gov_map.csv"):
        for fld, col in (("low", 11), ("high", 12)):
            raw = wf["Gov_Map"].cell(int(r["xlsx_row"]), col).value
            if isinstance(raw, str) and raw.startswith("="):
                if r[f"{fld}_rule"]:
                    v, err = gov.try_eval(r[f"{fld}_rule"])
                    assert err is None and _same(v, ws.cell(int(r["xlsx_row"]), col).value), (r["gm_id"], fld, v, err)
                    n += 1
                else:
                    left += 1
            else:
                assert not r[f"{fld}_rule"]
    assert (n, left) == (264, 2)


def test_decisions_verbatim(wv):
    ws = wv["Decisions"]
    rows = _rows("data/gov/decisions.csv")
    assert len(rows) == sum(1 for r in range(5, ws.max_row + 1) if any(ws.cell(r, c).value is not None for c in range(1, 11)))
    for r in rows:
        for i, fld in enumerate(X.DEC_COLS):
            assert X.txt(ws.cell(int(r["xlsx_row"]), i + 1).value) == r[fld]


def test_src_index_matches_workbook(wv):
    """SRC 索引由 data/src 產生：每個 SRC_ID 的頁、列、狀態、等級、審查日與活頁簿 SRC_Index 頁相同。"""
    ws = wv["SRC_Index"]
    idx = GM.src_index()
    seen = 0
    for r in range(5, ws.max_row + 1):
        sid, sh = ws.cell(r, 1).value, ws.cell(r, 2).value
        if not sid or sid == "—" or not str(sh).startswith("SRC_"):
            continue
        assert idx[sid] == (sh, ws.cell(r, 3).value, ws.cell(r, 4).value, ws.cell(r, 5).value, ws.cell(r, 6).value), sid
        seen += 1
    assert seen == len(idx) == 572


def test_govmap_flags_rowwise(wv, gov):
    """(乙，但逐列比) Gov_Map 的 S、T 與 14 個旗標／日期欄：721 列全部與 v22.6 相同；能取到的模型值（Q 欄）逐格相同。"""
    ws = wv["Gov_Map"]
    cols = {"S": "src_status", "T": "src_grade", "V": "V", "W": "W", "X": "X", "Y": "Y", "Z": "Z", "AA": "AA", "AB": "AB",
            "AC": "AC", "AD": "AD", "AE": "AE", "AG": "AG", "AH": "AH", "AI": "AI", "AJ": "AJ"}
    fl = GM.flags(gov)
    assert len(fl) == 721
    nq = 0
    for f in fl:
        x = f["xlsx_row"]
        for col, key in cols.items():
            assert f[key] == ws.cell(x, column_index_from_string(col)).value, (x, col, f[key])
        q = ws.cell(x, 17).value
        if f["model_value"] is not None and TG.isnum(q):
            assert _same(f["model_value"], q), (x, f["model_value"], q)
            nq += 1
    assert nq >= 500


def test_govmap_counts_same_conclusion(wv, gov):
    """(乙) Checks G、K 節由登錄資料算的 21 條筆數：與 v22.6 相同。
    活頁簿的計數範圍只寫到 Gov_Map 第 700 列（實際登錄到第 725 列），所以比對時也只算到第 700 列；
    全部 721 列的筆數另外檢查：ERROR 類仍為 0，INFO 類 I6、I7 比活頁簿多（活頁簿漏數第 701–725 列）。"""
    ws = wv["Checks"]
    rows = {"E1": 74, "E2": 75, "E3": 76, "E4": 77, "E5": 78, "E6": 79, "E8": 81, "E9": 82, "E10": 83, "E12": 85, "W1": 87,
            "W2": 88, "I4": 92, "I5": 93, "I6": 94, "I7": 95, "I8": 96, "K1": 118, "K2": 119, "K5": 122}
    c700 = GM.counts(gov, max_row=700)
    for k, r in rows.items():
        assert c700[k] == ws[f"D{r}"].value, (k, c700[k], ws[f"D{r}"].value)
    assert GM.src_same_key_count() == ws["D80"].value == 0
    full = GM.counts(gov)
    assert all(full[k] == 0 for k in ("E1", "E2", "E3", "E4", "E5", "E6", "E8", "E9", "E10", "E12", "W2", "K1", "K2"))
    diff = {k: (full[k], c700[k]) for k in rows if full[k] != c700[k]}
    assert diff == {"I6": (30, 26), "I7": (4, 3)}


def test_gov_input_map_and_bridge_targets():
    """登錄格 ↔ 輸入表列的對照：721 列都有一筆；對到的位置都是計算器認得的名稱。"""
    from calc import load
    imap = _rows("data/names/_gov_input_map.csv")
    assert len(imap) == 721
    st = {}
    for r in imap:
        st[r["status"]] = st.get(r["status"], 0) + 1
    assert st == {"matched": 696, "unmatched": 24, "unparsed": 1}
    mods = {}
    for r in imap + _rows("data/names/_bridge_targets.csv"):
        for t in (r["textdb"] or "").split(";"):
            if not t or t.startswith("src."):
                continue
            mod, name = t.split("[")[0].split(".", 1)
            if mod not in mods:
                mods[mod] = load(mod, REPO)
            assert mods[mod].has_name(name), t


def test_deps_table_is_current():
    """依賴清單：由計算器的讀取關係重產，必須與存檔逐字相同。
    哪天有人改了算式、讓某個介面名稱改讀別的輸入，這一項會失敗——提醒檢查該名稱的信心、用途、更新日
    （data/names/_interface_gov.csv），確認後以 `python3 tools/textdb_govmap.py --write-deps` 重產。"""
    cur = [{k: str(v) for k, v in r.items()} for r in GM.deps_table()]
    assert cur == _rows("data/names/_interface_gov_deps_calc.csv")
    assert len(cur) == 357
    both, old = sum(int(r["n_both"]) for r in cur), sum(int(r["n_v22_6"]) for r in cur)
    assert both / old > 0.96      # v22.6 清單的 96% 以上由計算器的讀取關係重現；差異的分類見報告


def test_rerun_extraction_is_stable():
    """重跑抽取工具：資料檔逐字不變。"""
    files = ["data/gov/v22_6/rng_meta.csv", "data/gov/v22_6/rng_endpoints.csv", "data/gov/v22_6/rng_fingerprint.csv", "data/gov/checks_rules.csv",
             "data/gov/checks_verify.csv", "data/gov/gov_map.csv", "data/gov/decisions.csv", "data/names/_gov_input_map.csv",
             "data/names/_checks_map.csv", "data/names/_interface_gov_targets.csv", "data/names/_bridge_targets.csv",
             "tests/calc/textdb_g3_cellmap.csv"]
    before = {f: open(os.path.join(REPO, f), "rb").read() for f in files}
    assert X.main([]) == 0
    changed = [f for f in files if open(os.path.join(REPO, f), "rb").read() != before[f]]
    assert not changed, changed


def test_gov_totals_same_conclusion(wv, gov):
    """(乙) GOV_Errors／GOV_Warnings／GOV_Info：已有程式檢查的項目合計，加上還沒有程式檢查的項目在 v22.6 的值，等於活頁簿合計。"""
    ws = wv["Checks"]
    row = {"I1": 89, "I2": 90, "K6": 123}
    tot = GM.gov_totals(gov, max_row=700)
    want = {"GOV_Errors": ws["D97"].value, "GOV_Warnings": ws["D98"].value, "GOV_Info": ws["D99"].value}
    assert want == {"GOV_Errors": 0, "GOV_Warnings": 136, "GOV_Info": 183}
    for name, (got, missing) in tot.items():
        assert got + sum(ws[f"D{row[m]}"].value for m in missing) == want[name], (name, got, missing)
    assert tot["GOV_Errors"] == (0, []) and tot["GOV_Warnings"] == (136, []) and tot["GOV_Info"][1] == ["I1", "I2", "K6"]


def test_live_inputs_no_governance_errors():
    """現行輸入（不是基線）下：ERROR 級治理檢查合計必須是 0（取代活頁簿時代「GOV_Errors＝0 才可合併」的門檻）；
    每條規則都算得出來。區間時效旗標在現行輸入下可以是「區間過期」（輸入已改而端點未重產），這裡只檢查它與三個條件一致。"""
    g = TG.Gov(baseline=False)
    assert not [c for c in g.checks() if c["error"]]
    assert not [i for i in g.verify_items() if i["error"]]
    tot = GM.gov_totals(g)
    assert tot["GOV_Errors"] == (0, []), tot
    rs = g.rng_status()
    assert (rs["stale_flag"] == "一致") == (rs["rng_version"] == rs["rng_current"] and rs["out_count"] == 0 and rs["fp_mismatch"] == 0)
