"""段 2B-B：下游名稱對照表與名稱快照產生器的驗收。

1. 對照表可由工具重產（tools/textdb_interface_map.py 輸出＝repo 內的兩個 CSV）；259 個名稱一個不少。
2. --baseline 快照：259 個名稱的值全部等於 v22.6 活頁簿（相對誤差 ≤ 1e-9），含 L1 的低／高與 SRC_ 的同列紀錄；
   文字資料庫出值的每一格另外逐格對活頁簿。
3. 與 company-models import_tokenomics.py 的取值邏輯對 v22.6 活頁簿的結果一致（company-models 沒有 v22.6 的快照，
   所以直接執行它的 extract()；它不接受的 IF_Hdr*、RNG_ 與非 Active 的 SRC_ 名稱只做第 2 項）。
   找不到 company-models clone（環境變數 COMPANY_MODELS_DIR 或預設路徑）時略過第 3 項。
4. 覆蓋報告 data/results/_snapshot_coverage.csv 與快照一致。
"""
import csv
import importlib.util
import os
import sys

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "tools"))
WB = os.path.join(REPO, "model", "20261212_Tokenomics_v22.6.xlsx")
RTOL = 1e-9
CM_DIRS = [os.environ.get("COMPANY_MODELS_DIR"), os.path.join(os.path.dirname(REPO), "company-models"),
           os.path.join(os.path.dirname(REPO), "w-b0-cm")]

pytestmark = pytest.mark.skipif(not os.path.exists(WB), reason="找不到 v22.6 活頁簿")


def read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def strip(x):
    if isinstance(x, dict):
        # rowText、flat、flatCells：2026-12-13 起給下游 tk_link 改讀快照用的附加欄（import_tokenomics 沒有）
        return {k: strip(v) for k, v in x.items() if k not in ("valueSource", "rowText", "flat", "flatCells")}
    if isinstance(x, list):
        return [strip(v) for v in x]
    return x


def diff(a, b, path=""):
    if isinstance(a, dict) and isinstance(b, dict):
        out = [f"{path}{k}：鍵不同" for k in set(a) ^ set(b)]
        for k in set(a) & set(b):
            out += diff(a[k], b[k], f"{path}{k}.")
        return out
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return [f"{path}長度不同"]
        return [d for i, (x, y) in enumerate(zip(a, b)) for d in diff(x, y, f"{path}{i}.")]
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        if a == b or abs(a - b) <= RTOL * max(abs(a), abs(b)):
            return []
        return [f"{path.rstrip('.')}：{a!r} ≠ {b!r}"]
    return [] if a == b else [f"{path.rstrip('.')}：{a!r} ≠ {b!r}"]


@pytest.fixture(scope="module")
def snap():
    import textdb_snapshot
    return textdb_snapshot.build_snapshot(baseline=True)


@pytest.fixture(scope="module")
def xsnap():
    """同一套讀法，但所有名稱都取活頁簿的值（對照組）。"""
    import textdb_snapshot as ts
    req, opt = ts.read_names(os.path.join(REPO, "data", "names", "_downstream_names.txt"))
    wb = ts.Workbook(WB)
    items, gens = ts.extract(wb, req + opt, set(opt), ts.TextDB(True), {}, {})
    return items, gens


def test_map_regenerates():
    import textdb_interface_map as tm
    names, cells = tm.build(WB)
    for fn, rows, header in (("_interface_map.csv", names, tm.NAME_HEADER), ("_interface_map_cells.csv", cells, tm.CELL_HEADER)):
        have = read(os.path.join(REPO, "data", "names", fn))
        want = [{k: str(r.get(k, "")) for k in header} for r in rows]
        assert have == want, f"{fn} 與工具輸出不同，請重跑 tools/textdb_interface_map.py"


def test_map_complete():
    names = [ln.split("#")[0].strip() for ln in open(os.path.join(REPO, "data", "names", "_downstream_names.txt"), encoding="utf-8")]
    names = [n for n in names if n]
    assert len(names) == len(set(names)) == 260   # 2026-12-14 加 IF_TokGW_Terra
    rows = read(os.path.join(REPO, "data", "names", "_interface_map.csv"))
    assert [r["ext_name"] for r in rows] == names
    assert all(r["class"] in ("常數", "轉接", "另有運算", "來源紀錄") for r in rows)


def test_baseline_snapshot_equals_workbook(snap, xsnap):
    items, gens = xsnap
    assert snap["source"]["generations"] == gens
    assert list(snap["items"]) == list(items)
    bad = []
    for n in items:
        bad += diff(strip(snap["items"][n]), strip(items[n]), f"{n}.")
    assert not bad, bad[:20]
    srcs = {it["valueSource"].split(":")[0] for it in snap["items"].values()}
    assert srcs <= {"textdb", "xlsx"}
    assert any(it["valueSource"].startswith("textdb:") for it in snap["items"].values())


def test_textdb_cells_equal_workbook():
    """文字資料庫出值的每一格，逐格等於活頁簿快取值（獨立於快照組裝）。"""
    import openpyxl
    import textdb_snapshot as ts
    wv = openpyxl.load_workbook(WB, data_only=True)
    tdb = ts.TextDB(True)
    names = {r["ext_name"]: r for r in read(os.path.join(REPO, "data", "names", "_interface_map.csv"))}
    bad, n = [], 0
    for r in read(os.path.join(REPO, "data", "names", "_interface_map_cells.csv")):
        if not r["textdb"] or names[r["ext_name"]]["producible"] != "yes":
            continue
        sh, cell = r["cell"].split("!")
        n += 1
        bad += diff(tdb.value(r["textdb"]), wv[sh][cell].value, f"{r['ext_name']} {r['cell']} ")
    assert n > 0
    assert not bad, bad[:20]


def test_producible_flag_matches_snapshot(snap):
    for r in read(os.path.join(REPO, "data", "names", "_interface_map.csv")):
        it = snap["items"][r["ext_name"]]
        assert it["valueSource"].startswith("textdb:") == (r["producible"] == "yes"), r["ext_name"]


def test_coverage_file(snap):
    rows = read(os.path.join(REPO, "data", "results", "_snapshot_coverage.csv"))
    assert [(x["ext_name"], x["value_source"]) for x in rows] == [(n, it["valueSource"]) for n, it in snap["items"].items()]


def _import_tokenomics():
    for d in CM_DIRS:
        if d and os.path.exists(os.path.join(d, "tools", "tokenomics", "import_tokenomics.py")):
            p = os.path.join(d, "tools", "tokenomics", "import_tokenomics.py")
            spec = importlib.util.spec_from_file_location("cm_import_tokenomics", p)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
    pytest.skip("找不到 company-models clone（COMPANY_MODELS_DIR）")


def test_same_as_import_tokenomics(snap):
    it = _import_tokenomics()
    accepted = []
    for n, x in snap["items"].items():
        if n.startswith("IF_Hdr") or not n.startswith(it.ALLOWED_PREFIX):
            continue
        if n.startswith("SRC_") and x.get("record", {}).get("狀態") != "Active":
            continue
        accepted.append(n)
    assert len(accepted) >= 250
    items, gens, recalculated = it.extract(WB, accepted, set())
    assert not recalculated, "v22.6 活頁簿有快取值缺漏（import_tokenomics 改用 LibreOffice 重算）"
    assert gens == snap["source"]["generations"]
    bad = []
    for n in accepted:
        bad += diff(strip(snap["items"][n]), items[n], f"{n}.")
    assert not bad, bad[:20]
