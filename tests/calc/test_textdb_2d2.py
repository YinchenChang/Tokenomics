"""搬家驗收（段 2D-2）：Fleet_1GW、Cache_Store 兩頁 vs v22.6 活頁簿（LibreOffice 重算後存檔的值）。

對照表 tests/calc/textdb_2d2_cellmap.csv（由 tools/textdb_extract_2d2.py 產生）：活頁簿每一格 → 模組、name、維度鍵、狀態。
狀態：ok＝由新模組的算式算出（值與成本情境或世代無關的列，同列多欄指到同一個名稱，逐格都比）；
     upstream＝上游格（Perf 第 98 列）：本模組的彙整名稱 fl_tok_gw_year 須等於該格
               （段 2F：Unit_Cost 第 8 列與 Perf 的 Rubin Ultra 欄原為橋接值，已改成跨模組引用，橋接檔移除）；
     label＝文字表頭（dims.csv 的標籤）；index＝版面索引常數（世代索引、欄索引；由維度順序取代）；
     untranslated＝沒搬（文字結果的公式；報告列出原因）。
覆蓋檢查獨立於抽取工具：每頁「每一個數值常數格與每一個公式格」都必須在對照表。
"""
import csv
import glob
import os
import re
import sys

import openpyxl
import pytest

from calc import load

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WB = os.path.join(REPO, "model", "20261212_Tokenomics_v22.6.xlsx")
CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_2d2_cellmap.csv")
RTOL = 1e-9
PAGE = {"fleet_1gw": "Fleet_1GW", "cache_store": "Cache_Store"}
MODULE_OF = {v: k for k, v in PAGE.items()}
SRC_ADDR = re.compile(r"v22\.6 活頁簿 ([A-Za-z_0-9]+)!([A-Z]+[0-9]+)")
MODS = list(PAGE)
BASELINE = os.path.join(REPO, "tests", "calc", "baseline_v22_6")
# 「應為 0」的檢查格：活頁簿（LibreOffice）把相減後只剩浮點尾數的結果顯示為 0，新程式照實算出約 1e-17 的尾數。
# 這類格改用絕對誤差：|新值| ≤ 1e-9 × 被減數（名稱 → 被減數名稱）。只列這一個名稱；其他格照 1e-9 相對誤差、活頁簿為 0 時須為 0。
ZERO_CHECK = {"fl_serve_gw_check": "fl_serve_gw"}


def baseline_model(mod):
    """以 v22.6 基線輸入重算上游（training、perf 在搬家後已改值；基線檔在 tests/calc/baseline_v22_6），再算本模組。"""
    sys.path.insert(0, os.path.join(REPO, "tools"))
    from training_cases import baseline_overrides
    m = load(mod, REPO)
    if "training" in m.ext:
        t = m.ext["training"]
        for k, c in t.ext.items():
            if k != "perf":
                c.compute(baseline_overrides(c, BASELINE))  # 2026-12-15：perf_batch 等共用 rollout_ref_isl 的子模組
        t.compute(baseline_overrides(t, BASELINE))
    if "perf" in m.ext:
        p = load("perf", REPO, inputs_dir=BASELINE)
        p.compute()
        m.ext["perf"] = p
    m.compute()
    return m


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
    """v22.6 基線（與活頁簿比對用）。"""
    return {m: baseline_model(m) for m in MODS}


@pytest.fixture(scope="module")
def live():
    """現行輸入（結果檔用）。"""
    out = {}
    for m in MODS:
        mod = load(m, REPO)
        mod.compute()
        out[m] = mod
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
    return m.values[name][tuple(coords[d] for d in m.dims_of(name))]


def _want(wb, sheet, cell):
    v = wb[sheet][cell].value
    if isinstance(v, int) and not isinstance(v, bool):
        v = float(v)
    return v


def _rows(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _is_formula(v):
    return isinstance(v, str) and v.startswith("=")


@pytest.mark.parametrize("mod", MODS)
def test_cellmap_covers_every_number_and_formula(wbf, mod):
    sheet = PAGE[mod]
    rows = [r for r in cellmap() if r["module"] == mod and r["sheet"] == sheet]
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


@pytest.mark.parametrize("mod,expect", [("fleet_1gw", 570), ("cache_store", 180)])
def test_all_cells_match(wb, models, mod, expect):
    """每一個數值公式格：相對誤差 ≤ 1e-9；算式產生的文字逐字相同。"""
    sheet, m = PAGE[mod], models[mod]
    bad, n = [], 0
    for r in cellmap():
        if r["module"] != mod or r["status"] != "ok":
            continue
        assert r["sheet"] == sheet
        want = _want(wb, sheet, r["cell"])
        got = value_at(m, r["name"], r["_coords"])
        n += 1
        if r["name"] in ZERO_CHECK and want == 0:
            scale = value_at(m, ZERO_CHECK[r["name"]], r["_coords"])
            ok = abs(got) <= RTOL * abs(scale)
        else:
            ok = same(got, want)
        if not ok:
            bad.append(f"{sheet}!{r['cell']} {r['name']}{r['_coords']}：新 {got!r} vs 活頁簿 {want!r}")
    assert n == expect
    assert not bad, "\n".join(bad[:30]) + f"\n共 {len(bad)} 格不一致（比對 {n} 格）"


@pytest.mark.parametrize("mod,expect", [("fleet_1gw", 20), ("cache_store", 0)])
def test_upstream_cells_match(wb, models, mod, expect):
    """上游格（不屬本頁）：本模組的彙整名稱等於活頁簿的那一格（段 2F 起沒有橋接值）。"""
    n = 0
    for r in cellmap():
        if r["module"] == mod and r["status"] == "upstream":
            assert same(value_at(models[mod], r["name"], r["_coords"]), _want(wb, r["sheet"], r["cell"])), r
            n += 1
    assert n == expect


@pytest.mark.parametrize("mod,reads", [("fleet_1gw", ["perf.tok_gw_year_ru", "perf.tok_gw_year"]), ("cache_store", ["unit_cost.uc_gpu_hr_econ"])])
def test_no_bridge_reads_migrated_modules(mod, reads):
    """段 2F：上游（Unit_Cost、Perf 的 Rubin Ultra 欄）已搬家，橋接檔移除；原本讀橋接值的算式改成跨模組引用，模組登記表不再列橋接檔。"""
    assert not os.path.exists(os.path.join(REPO, "data", "inputs", f"{mod}_bridge.csv"))
    reg = [r for r in _rows(os.path.join(REPO, "data", "modules.csv")) if r["module"] == mod]
    assert len(reg) == 1 and reg[0]["bridges"] == "" and reg[0]["inputs"] == ""
    text = " ".join(r["expr"] for r in _rows(os.path.join(REPO, "data", "formulas", f"{mod}.csv")))
    for ref in reads:
        assert ref in text, f"{mod} 的算式應讀 {ref}"
    assert not re.search(r"\b(fl_perf_ru_|cs_uc_|am_uc_|ha_uc_)", text), "仍有橋接名稱"
    assert _rows(os.path.join(REPO, "data", "inputs", f"{mod}.csv")) == [], "兩頁沒有常數輸入"


@pytest.mark.parametrize("mod", MODS)
def test_labels_and_layout_index(wb, dims, mod):
    """文字表頭＝dims.csv 的標籤；世代索引＝gen 的順序；欄索引＝(世代順序−1)×成本情境數＋成本情境順序。"""
    sheet = PAGE[mod]
    ncost = len([k for k in dims if k[0] == "cost"])
    n = 0
    for r in cellmap():
        if r["module"] != mod:
            continue
        if r["status"] == "label":
            _, d, k = r["note_zh"].split(":", 2)
            assert str(wb[sheet][r["cell"]].value) == dims[(d, k)]["label_zh"], r
            n += 1
        elif r["status"] == "index":
            g = int(dims[("gen", r["_coords"]["gen"])]["order"])
            c = int(dims[("cost", r["_coords"]["cost"])]["order"])
            want = g if r["note_zh"] == "gen_order" else (g - 1) * ncost + c
            assert wb[sheet][r["cell"]].value == want, r
            n += 1
    assert n == 60


def test_untranslated_is_only_the_excluded_tier_text(wbf):
    un = [r for r in cellmap() if r["status"] == "untranslated"]
    assert {r["module"] for r in un} == {"fleet_1gw"} and len(un) == 15
    for r in un:
        assert re.fullmatch(r"[C-Q]43", r["cell"]) and "TRIM(" in wbf["Fleet_1GW"][r["cell"]].value


@pytest.mark.parametrize("mod", MODS)
def test_results_file_up_to_date(live, mod):
    m = live[mod]
    header, rows = m.result_rows()
    with open(m.results_path(), encoding="utf-8") as f:
        on_disk = list(csv.reader(f))
    assert on_disk[0] == header
    assert on_disk[1:] == [[str(x) for x in r] for r in rows], f"data/results/{mod}.csv 未更新"


@pytest.mark.parametrize("mod", MODS)
def test_strict_check_has_no_warnings(mod):
    assert load(mod, REPO).warnings == []


@pytest.mark.parametrize("mod", MODS)
def test_names_map_resolves(models, mod):
    m = models[mod]
    for r in _rows(os.path.join(REPO, "data", "names", f"{mod}.csv")):
        assert r["name"] in m.formulas, r
        for part in filter(None, r["select"].split(",")):
            d, k = part.split("=")
            assert d in m.dims_of(r["name"]) and k in m.dim_keys[d], r


def test_fleet_perf_helper_reads_perf_for_migrated_generations(models):
    """fl_tok_gw_year 的前四個世代就是 perf.tok_gw_year（不是另抄一份）。"""
    m = models["fleet_1gw"]
    perf = m.ext["perf"]
    n = 0
    for (chip, tier), v in perf.values["tok_gw_year"].items():
        got = value_at(m, "fl_tok_gw_year", {"gen": chip, "tier": tier})
        assert got == v
        n += 1
    assert n == 16


def test_existing_copies_consistency(models):
    """既有模組的輸入表中，來源位址落在這兩頁的每個值，等於新模組的對應結果。"""
    own = {f"{m}{x}.csv" for m in PAGE for x in ("", "_bridge")}
    cm = {(r["sheet"], r["cell"]): r for r in cellmap() if r["status"] == "ok"}
    bad, n = [], 0
    for path in sorted(glob.glob(os.path.join(REPO, "data", "inputs", "*.csv"))):
        if os.path.basename(path) in own:
            continue
        for r in _rows(path):
            m = SRC_ADDR.search(r.get("source", "") or "")
            if not m or m.group(1) not in MODULE_OF:
                continue
            hit = cm.get((m.group(1), m.group(2)))
            assert hit, f"{os.path.basename(path)} {r['name']} 的來源 {m.group(1)}!{m.group(2)} 不在對照表"
            got = value_at(models[hit["module"]], hit["name"], hit["_coords"])
            n += 1
            if not same(got, float(r["value"])):
                bad.append(f"{os.path.basename(path)} {r['name']} = {r['value']}；{hit['module']}.{hit['name']} = {got!r}")
    assert not bad, "\n".join(bad)
    print(f"既有模組抄自兩頁的值：{n} 格")
