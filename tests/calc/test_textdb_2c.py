"""搬家驗收（段 2C）：NonNV、Workload、Alloc_In、Cap_In、Price_Frontier 五頁 vs v22.6 活頁簿（LibreOffice 重算後存檔的值）。

對照表 tests/calc/textdb_2c_cellmap.csv（由 tools/textdb_extract_2c.py 產生）：活頁簿每一格 → 模組、name、維度鍵、狀態。
狀態：ok＝由新模組算出（輸入或算式）；bridge＝凍結（讀未搬的頁或計算器表達不了），值在 <模組>_bridge.csv，
     note 開頭 B＝依賴鏈碰到 Alloc（Cap_In B 段）、frozen＝其他原因；text／label＝文字（dims.csv 標籤或說明、
     同列名稱的說明，或表頭）；untranslated＝沒搬（文字結果的公式；報告列出原因）。
覆蓋檢查獨立於抽取工具：每頁「每一個數值常數格與每一個公式格」都必須在對照表。
"""
import csv
import glob
import os
import re

import openpyxl
import pytest

from calc import load

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WB = os.path.join(REPO, "model", "20261212_Tokenomics_v22.6.xlsx")
CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_2c_cellmap.csv")
RTOL = 1e-9
PAGE = {"nonnv_v22": "NonNV", "workload": "Workload", "alloc_in": "Alloc_In", "cap_in": "Cap_In",
        "price_frontier": "Price_Frontier"}
MODULE_OF = {v: k for k, v in PAGE.items()}
SRC_ADDR = re.compile(r"v22\.6 活頁簿 ([A-Za-z_0-9]+)!([A-Z]+[0-9]+)")
PRESENT = [m for m in PAGE if os.path.exists(os.path.join(REPO, "data", "formulas", f"{m}.csv"))]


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
    out = {}
    for m in PRESENT:
        mod = load(m, REPO)
        mod.compute()
        out[m] = mod
    return out


def value_overrides():
    """搬家後改過值的單格（tests/calc/baseline_v22_6/value_overrides.csv）：{(模組, 名稱): {座標: v22.6 值}}。"""
    out = {}
    with open(os.path.join(REPO, "tests", "calc", "baseline_v22_6", "value_overrides.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out.setdefault((r["module"], r["name"]), {})[tuple(x for x in r["coords"].split(";") if x)] = float(r["value"])
    return out


@pytest.fixture(scope="module")
def base_models():
    """與 v22.6 活頁簿比對用：改過值的單格回到 v22.6 值，上游由上往下重算。"""
    ov = value_overrides()

    def to_base(m):
        for c in m.ext.values():
            to_base(c)
        m.compute({n: v for (mod, n), v in ov.items() if mod == m.module})

    out = {}
    for m in PRESENT:
        out[m] = load(m, REPO)
        to_base(out[m])
    return out


@pytest.fixture(scope="module")
def dims():
    with open(os.path.join(REPO, "data", "dims.csv"), encoding="utf-8") as f:
        return {(r["dim"], r["key"]): r for r in csv.DictReader(f)}


def cellmap():
    with open(CELLMAP, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["_coords"] = dict(p.split("=") for p in r["coords"].split(";")) if r["coords"] else {}
    return rows


def same(a, b):
    if isinstance(b, str) or isinstance(a, str):
        return a == b
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    if b == 0:
        return abs(a) <= 1e-300
    return abs(a - b) / abs(b) <= RTOL


def value_at(m, name, coords):
    dims = m.dims_of(name)
    return m.values[name][tuple(coords[d] for d in dims)]


def _want(wb, sheet, cell):
    v = wb[sheet][cell].value
    if isinstance(v, int) and not isinstance(v, bool):
        v = float(v)
    return v


def _rows(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _is_formula(v):
    return isinstance(v, str) and v.startswith("=")


@pytest.mark.parametrize("mod", PRESENT)
def test_cellmap_covers_every_number_and_formula(wbf, mod):
    sheet = PAGE[mod]
    rows = [r for r in cellmap() if r["module"] == mod]
    mapped = {r["cell"] for r in rows}
    assert len(mapped) == len(rows), "對照表同一格出現兩次"
    miss = []
    for row in wbf[sheet].iter_rows():
        for c in row:
            v = c.value
            if (isinstance(v, (int, float)) and not isinstance(v, bool)) or _is_formula(v):
                if c.coordinate not in mapped:
                    miss.append(c.coordinate)
    assert not miss, f"{sheet} 有數值或公式、但對照表沒有的格：{miss}"
    empty = [a for a in mapped if wbf[sheet][a].value is None]
    assert not empty, f"對照表有、但活頁簿是空白的格：{empty}"


@pytest.mark.parametrize("mod", PRESENT)
def test_all_cells_match(wb, base_models, mod):
    """數值相對誤差 ≤ 1e-9、文字（算式產生的文字）逐字相同。"""
    sheet, m = PAGE[mod], base_models[mod]
    bad, n = [], 0
    for r in cellmap():
        if r["module"] != mod or r["status"] != "ok":
            continue
        want = _want(wb, sheet, r["cell"])
        got = value_at(m, r["name"], r["_coords"])
        n += 1
        if not same(got, want):
            bad.append(f"{sheet}!{r['cell']} {r['name']}{r['_coords']}：新 {got!r} vs 活頁簿 {want!r}")
    assert n > 0
    assert not bad, "\n".join(bad[:30]) + f"\n共 {len(bad)} 格不一致（比對 {n} 格）"


@pytest.mark.parametrize("mod", PRESENT)
def test_bridge_cells_equal_bridge_file_and_model(wb, models, mod):
    rows = _rows(os.path.join(REPO, "data", "inputs", f"{mod}_bridge.csv"))
    byaddr = {SRC_ADDR.search(r["source"]).group(2): r for r in rows}
    n = 0
    for r in cellmap():
        if r["module"] == mod and r["status"] == "bridge":
            b = byaddr[r["cell"]]
            assert same(float(b["value"]), _want(wb, PAGE[mod], r["cell"]))
            assert same(value_at(models[mod], r["name"], r["_coords"]), _want(wb, PAGE[mod], r["cell"]))
            assert b["tag"] == "Derived" and "活頁簿算式 =" in b["note_zh"] and "搬家後改成算式" in b["note_zh"], b
            n += 1
    assert n == len(rows)


def test_cap_in_b_segment_reaches_alloc(wbf):
    """Cap_In 凍結格標 B 者，原因（含遞移）須碰到 Alloc；A 段（ok 的公式格）不得直接引用 Alloc。"""
    if "cap_in" not in PRESENT:
        pytest.skip()
    names = {n: d.attr_text for n, d in wbf.defined_names.items()}
    for r in cellmap():
        if r["module"] != "cap_in":
            continue
        f = wbf["Cap_In"][r["cell"]].value
        if r["status"] == "ok" and _is_formula(f):
            assert "Alloc!" not in f, r["cell"]
            for n in re.findall(r"\b([A-Z][A-Za-z0-9]*_[A-Za-z0-9_]+)\b", f):
                assert not (names.get(n) or "").startswith("Alloc!"), (r["cell"], n)


@pytest.mark.parametrize("mod", PRESENT)
def test_text_cells_verbatim(wb, dims, mod):
    """文字格：dims.csv 的標籤或說明逐字相同；同列名稱的說明（meta）或 names 檔內含原文；表頭只檢查有對應。"""
    sheet = PAGE[mod]
    hay = []
    for path in [os.path.join(REPO, "data", d, f"{mod}{x}.csv") for d, x in
                 (("inputs", ""), ("inputs", "_bridge"), ("formulas", ""), ("names", ""))]:
        for r in _rows(path):
            hay.append(" ".join(str(v) for v in r.values()))
    hay = " ".join(hay)
    for r in cellmap():
        if r["module"] != mod or r["status"] not in ("text", "label"):
            continue
        text = str(wb[sheet][r["cell"]].value)
        dest = r["note_zh"]
        if dest == "header":
            continue
        if dest == "meta":
            assert " ".join(text.split()) in hay, r["cell"]
            continue
        _, d, k = dest.split(":", 2)
        row = dims[(d, k)]
        if r["status"] == "label":
            assert text in (row["label_zh"],) or " ".join(text.split()) in row["note_zh"], (r["cell"], text)
        else:
            assert " ".join(text.split()) in " ".join([k, row["label_zh"], row["note_zh"]]), (r["cell"], text)


def _input_files(mod):
    files = [os.path.join(REPO, "data", "inputs", f"{mod}.csv")]
    with open(os.path.join(REPO, "data", "modules.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["module"] == mod:
                files += [os.path.join(REPO, "data", "inputs", f"{x}.csv") for x in (r["inputs"] or "").split(";") if x]
    return files


@pytest.mark.parametrize("mod", PRESENT)
def test_inputs_equal_their_source_cells(wb, mod):
    n = 0
    changed = {name for (m_, name) in value_overrides() if m_ == mod}
    for path in _input_files(mod):
        for row in _rows(path):
            if row["name"] in changed and "TD-2026" in row["note_zh"] + row["source"]:
                continue        # 改過值、且指向決策紀錄的格；它的 v22.6 值由 test_all_cells_match 比對
            m = SRC_ADDR.search(row["source"])
            assert m, f"{path}：{row['name']} source 沒有活頁簿位址"
            want = wb[m.group(1)][m.group(2)].value
            assert same(float(row["value"]), float(want)), (row["name"], m.groups())
            n += 1
    assert n > 0


@pytest.mark.parametrize("mod", PRESENT)
def test_results_file_up_to_date(models, mod):
    m = models[mod]
    header, rows = m.result_rows()
    with open(m.results_path(), encoding="utf-8") as f:
        on_disk = list(csv.reader(f))
    assert on_disk[0] == header
    assert on_disk[1:] == [[str(x) for x in r] for r in rows], f"data/results/{mod}.csv 未更新"


@pytest.mark.parametrize("mod", PRESENT)
def test_names_map_resolves(models, mod):
    m = models[mod]
    for r in _rows(os.path.join(REPO, "data", "names", f"{mod}.csv")):
        if not r["name"]:
            continue
        assert r["name"] in m.formulas or r["name"] in m.inputs, r
        for part in filter(None, r["select"].split(",")):
            d, k = part.split("=")
            assert d in m.dims_of(r["name"]) and k in m.dim_keys[d], r


def test_existing_copies_consistency(models):
    """既有模組的輸入表與橋接表中，來源位址落在五頁的每個值，等於新模組的對應結果。"""
    own = {f"{m}{x}.csv" for m in PAGE for x in ("", "_bridge")}
    cm = {(r["sheet"], r["cell"]): r for r in cellmap() if r["status"] in ("ok", "bridge")}
    bad, n = [], 0
    for path in sorted(glob.glob(os.path.join(REPO, "data", "inputs", "*.csv"))):
        if os.path.basename(path) in own:
            continue
        for r in _rows(path):
            m = SRC_ADDR.search(r.get("source", "") or "")
            if not m or m.group(1) not in MODULE_OF or MODULE_OF[m.group(1)] not in models:
                continue
            hit = cm.get((m.group(1), m.group(2)))
            assert hit, f"{os.path.basename(path)} {r['name']} 的來源 {m.group(1)}!{m.group(2)} 不在對照表"
            got = value_at(models[hit["module"]], hit["name"], hit["_coords"])
            n += 1
            if not same(got, float(r["value"])):
                bad.append(f"{os.path.basename(path)} {r['name']} = {r['value']}；{hit['module']}.{hit['name']} = {got!r}")
    assert not bad, "\n".join(bad)
    print(f"既有模組抄自五頁的值：{n} 格")
