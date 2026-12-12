"""搬家驗收（段 1D）：Spec_Rack、DC_Cost、Arch、Serving 四頁 vs v22.6 活頁簿（LibreOffice 重算後存檔的值）。

對照表 tests/calc/upstream_cellmap.csv（由 tools/textdb_extract_upstream.py 產生）：活頁簿每一格 → 模組、name、維度鍵。
本測試另行定義每頁的「資料區」，獨立檢查對照表涵蓋資料區內每一個有值的格。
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
CELLMAP = os.path.join(REPO, "tests", "calc", "upstream_cellmap.csv")
RTOL = 1e-9
PAGE = {"spec_rack": "Spec_Rack", "dc_cost": "DC_Cost", "arch": "Arch", "serving": "Serving"}
MODULE_OF = {v: k for k, v in PAGE.items()}
SRC_ADDR = re.compile(r"v22\.6 活頁簿 ([A-Za-z_0-9]+)!([A-Z]+[0-9]+)")


def _cols(a, b):
    return [chr(c) for c in range(ord(a), ord(b) + 1)]


# 每頁的資料區（列範圍 → 欄）：標籤欄 A、單位欄 B、標記／說明／用途欄不在內
REGION = {
    "Spec_Rack": [(range(4, 51), _cols("C", "G"))],
    "Arch": [(range(4, 39), _cols("C", "F"))],
    "Serving": [(range(4, 19), ["C"]), (range(19, 27), _cols("C", "F")), (range(27, 29), ["C"])],
    "DC_Cost": [(range(4, 63), _cols("C", "Q"))],
}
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


def cellmap():
    with open(CELLMAP, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["_coords"] = dict(p.split("=") for p in r["coords"].split(";")) if r["coords"] else {}
    return rows


def same(a, b):
    if isinstance(b, str) or isinstance(a, str):
        return a == b
    if b == 0:
        return abs(a) <= 1e-300
    return abs(a - b) / abs(b) <= RTOL


def value_at(m, name, coords):
    dims = m.dims_of(name)
    return m.values[name][tuple(coords[d] for d in dims)]


def unit_of(m, name):
    return (m.inputs[name]["unit"] if name in m.inputs else m.formulas[name]["unit"]) or ""


@pytest.mark.parametrize("mod", PRESENT)
def test_cellmap_covers_every_cell_with_value(wbf, mod):
    sheet = PAGE[mod]
    mapped = {r["cell"] for r in cellmap() if r["module"] == mod}
    ws = wbf[sheet]
    miss, extra = [], []
    region = set()
    for rows, cols in REGION[sheet]:
        for r in rows:
            for c in cols:
                region.add(f"{c}{r}")
                if ws[f"{c}{r}"].value is not None and f"{c}{r}" not in mapped:
                    miss.append(f"{c}{r}")
    for a in mapped:
        if a not in region or ws[a].value is None:
            extra.append(a)
    assert not miss, f"{sheet} 有值但對照表沒有的格：{miss}"
    assert not extra, f"對照表有、但不在資料區或活頁簿是空白的格：{extra}"


@pytest.mark.parametrize("mod", PRESENT)
def test_all_cells_match(wb, models, mod):
    sheet, m = PAGE[mod], models[mod]
    bad, n, ntext = [], 0, 0
    for r in cellmap():
        if r["module"] != mod:
            continue
        want = wb[sheet][r["cell"]].value
        if r["status"] == "text":
            assert isinstance(want, str), f"{sheet}!{r['cell']} 標為文字但活頁簿值為 {want!r}"
            ntext += 1
            continue
        if isinstance(want, int) and not isinstance(want, bool):
            want = float(want)
        got = value_at(m, r["name"], r["_coords"])
        n += 1
        if not same(got, want):
            bad.append(f"{sheet}!{r['cell']} {r['name']}{r['_coords']}：新 {got!r} vs 活頁簿 {want!r}")
    assert n > 0
    assert not bad, "\n".join(bad[:20]) + f"\n共 {len(bad)} 格不一致（比對 {n} 格）"


@pytest.mark.parametrize("mod", PRESENT)
def test_units_match_column_b(wbf, models, mod):
    sheet, m = PAGE[mod], models[mod]
    for r in cellmap():
        if r["module"] != mod or r["status"] != "ok":
            continue
        row = int(re.sub(r"[A-Z]", "", r["cell"]))
        want = wbf[sheet][f"B{row}"].value
        if want is None:
            continue
        assert unit_of(m, r["name"]) == want, f"{sheet}!{r['cell']} {r['name']}：單位 {unit_of(m, r['name'])!r} vs {want!r}"


def _input_files(mod):
    files = [os.path.join(REPO, "data", "inputs", f"{mod}.csv")]
    with open(os.path.join(REPO, "data", "modules.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["module"] == mod:
                files += [os.path.join(REPO, "data", "inputs", f"_bridge_{b}.csv")
                          for b in (r["bridges"] or "").split(";") if b.strip()]
    return files


@pytest.mark.parametrize("mod", PRESENT)
def test_inputs_equal_their_source_cells(wb, mod):
    n = 0
    for path in _input_files(mod):
        with open(path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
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
    with open(os.path.join(REPO, "data", "names", f"{mod}.csv"), encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        if not r["name"]:
            continue
        assert r["name"] in m.formulas or r["name"] in m.inputs, r
        for part in filter(None, r["select"].split(",")):
            d, k = part.split("=")
            assert d in m.dims_of(r["name"]) and k in m.dim_keys[d], r


def _perf_upstream_cells(include_inputs):
    """perf 橋接表（以及 perf.csv）中，來源位址落在四頁的每一格：(檔, name, 座標, 值, 頁, 格)。"""
    files = sorted(glob.glob(os.path.join(REPO, "data", "inputs", "_bridge_*.csv")))
    if include_inputs:
        files = [os.path.join(REPO, "data", "inputs", "perf.csv")] + files
    out = []
    for path in files:
        base = os.path.basename(path)
        if base.startswith("_bridge_") and base[len("_bridge_"):-4] not in MODULE_OF:
            continue
        with open(path, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                m = SRC_ADDR.search(r["source"])
                if not m or m.group(1) not in MODULE_OF:
                    continue
                coords = {d: r[d] for d in ("chip", "tier") if r.get(d)}
                out.append((base, r["name"], coords, float(r["value"]), m.group(1), m.group(2)))
    return out


def _check_perf_cells(models, include_inputs):
    cm = {(r["sheet"], r["cell"]): r for r in cellmap() if r["status"] == "ok"}
    bad, n, skipped = [], 0, []
    for base, name, coords, val, sheet, cell in _perf_upstream_cells(include_inputs):
        mod = MODULE_OF[sheet]
        if mod not in models:
            skipped.append((base, name))
            continue
        hit = cm.get((sheet, cell))
        assert hit, f"{base} {name}{coords} 的來源 {sheet}!{cell} 不在對照表"
        got = value_at(models[mod], hit["name"], hit["_coords"])
        n += 1
        if not same(got, val):
            bad.append(f"{base} {name}{coords} = {val!r}；{mod}.{hit['name']}{hit['_coords']} = {got!r}")
    return n, bad, skipped


def test_perf_bridge_consistency(models):
    """perf 橋接表中來自四頁的每個值，等於新模組算出的對應結果（之後可改成跨模組引用）。"""
    n, bad, skipped = _check_perf_cells(models, include_inputs=False)
    assert not bad, "\n".join(bad)
    if len(PRESENT) == len(PAGE):
        assert not skipped and n > 0, (n, skipped)


def test_perf_inputs_from_upstream_consistency(models):
    """perf.csv 中直接抄自四頁的常數（含 SRC 引用），也等於新模組的對應值。"""
    n, bad, _ = _check_perf_cells(models, include_inputs=True)
    assert not bad, "\n".join(bad)
    assert n > 0
