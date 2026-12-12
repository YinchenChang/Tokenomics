"""搬家驗收（段 2A）：Tech_Registry、Har_In、Calib 三頁 vs v22.6 活頁簿（LibreOffice 重算後存檔的值）。

對照表 tests/calc/textdb_2a_cellmap.csv（由 tools/textdb_extract_2a.py 產生）：活頁簿每一格 → 模組、name、維度鍵、狀態。
狀態：ok＝由新模組算出（輸入或算式）；bridge＝計算器表達不了，值在 <模組>_bridge.csv；
     code＝文字分類欄改為 0／1 輸入（逐格解碼回原文比對）；text／label＝文字，存在 dims.csv 的標籤或說明
     （逐字比對）或為表頭；untranslated＝沒搬（報告列出原因）。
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
CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_2a_cellmap.csv")
RTOL = 1e-9
PAGE = {"tech_registry": "Tech_Registry", "har_in": "Har_In", "calib_v22": "Calib"}
MODULE_OF = {v: k for k, v in PAGE.items()}
SRC_ADDR = re.compile(r"v22\.6 活頁簿 ([A-Za-z_0-9]+)!([A-Z]+[0-9]+)")


def _cols(a, b):
    return [chr(c) for c in range(ord(a), ord(b) + 1)]


# 資料區（列範圍 → 欄）：標籤欄 A、單位欄 B 與說明／用途欄不在內（Tech_Registry 的 A、B、D、Q、R、S 是條目屬性，在內）
REGION = {
    "Tech_Registry": [(range(5, 17), _cols("A", "T")), (range(17, 18), ["J"]), (range(20, 31), ["E"])],
    "Har_In": [(range(5, 81), _cols("C", "G"))],
    "Calib": [(range(5, 258), _cols("C", "I"))],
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


@pytest.mark.parametrize("mod", PRESENT)
def test_cellmap_covers_every_cell_with_value(wbf, mod):
    sheet = PAGE[mod]
    mapped = {r["cell"] for r in cellmap() if r["module"] == mod}
    ws = wbf[sheet]
    miss, extra, region = [], [], set()
    for rows, cs in REGION[sheet]:
        for r in rows:
            for c in cs:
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
    """數值相對誤差 ≤ 1e-9、文字（算式產生的文字狀態）逐字相同。"""
    sheet, m = PAGE[mod], models[mod]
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
def test_bridge_cells_equal_bridge_file(wb, mod):
    rows = _rows(os.path.join(REPO, "data", "inputs", f"{mod}_bridge.csv"))
    byaddr = {SRC_ADDR.search(r["source"]).group(2): r for r in rows}
    for r in cellmap():
        if r["module"] == mod and r["status"] == "bridge":
            assert r["cell"] in byaddr, r
            assert same(float(byaddr[r["cell"]]["value"]), _want(wb, PAGE[mod], r["cell"]))


def test_cycle_bridge_recalc_equals_frozen_value(models):
    """名稱層級循環的一格（Calib D156）：凍結的橋接值等於用原算式重算的值。"""
    if "calib_v22" not in models:
        pytest.skip()
    m = models["calib_v22"]
    for r in _rows(os.path.join(REPO, "data", "inputs", "calib_v22_bridge.csv")):
        rec = r["name"] + "_recalc"
        if rec in m.formulas:
            assert same(value_at(m, rec, {}), float(r["value"])), r["name"]


@pytest.mark.parametrize("mod", PRESENT)
def test_text_cells_verbatim(wbf, wb, dims, models, mod):
    """文字格：存在 dims.csv 的標籤或說明者逐字相同；表頭與 meta（標記文字已帶入輸入列）只檢查有地方放。"""
    sheet = PAGE[mod]
    meta = " ".join(" ".join([r["tag"], r["source"], r["note_zh"]])
                    for r in _rows(os.path.join(REPO, "data", "inputs", f"{mod}.csv")))
    for r in cellmap():
        if r["module"] != mod or r["status"] not in ("text", "label"):
            continue
        text = str(wb[sheet][r["cell"]].value)
        dest = r["note_zh"]
        if dest == "header":
            continue
        if dest == "meta":
            assert " ".join(text.split()) in meta, r["cell"]
            continue
        _, d, k = dest.split(":", 2)
        row = dims[(d, k)]
        if r["status"] == "label":
            assert text == row["label_zh"], (r["cell"], text, row["label_zh"])
        else:
            hay = " ".join([k, row["label_zh"], row["note_zh"]])
            assert " ".join(text.split()) in hay, (r["cell"], text)


def test_tech_registry_codes_decode_to_text(wb, models):
    """Tech_Registry 的文字分類欄（C 掛鉤代碼、I 狀態、M 已在基準）：0／1 輸入解碼回去等於原文。"""
    if "tech_registry" not in models:
        pytest.skip()
    m = models["tech_registry"]
    stat = {"main": "主流", "early": "早期採用", "research": "研究", "tracking": "追蹤中"}
    n = 0
    for r in cellmap():
        if r["module"] != "tech_registry" or r["status"] != "code":
            continue
        t = r["_coords"]["tech"]
        text = wb["Tech_Registry"][r["cell"]].value
        col = r["cell"][0]
        if col == "C":
            on = [h for h in m.dim_keys["hook"] if m.values["tr_hook_is"][(t, h)] == 1]
            assert (on[0] if on else "—") == text, r["cell"]
        elif col == "I":
            on = [s for s in m.dim_keys["trstat"] if m.values["tr_status_is"][(t, s)] == 1]
            assert len(on) == 1 and stat[on[0]] == text, r["cell"]
        else:
            assert {1.0: "是", 0.0: "否"}[m.values["tr_in_base"][(t,)]] == text, r["cell"]
        n += 1
    assert n == 36


def test_units_match_column_b(wbf, models):
    for mod in PRESENT:
        if mod == "tech_registry":
            continue   # B 欄是技術名稱，不是單位
        sheet, m = PAGE[mod], models[mod]
        for r in cellmap():
            if r["module"] != mod or r["status"] != "ok":
                continue
            row = int(re.sub(r"[A-Z]", "", r["cell"]))
            want = wbf[sheet][f"B{row}"].value
            if want is None or row in (51, 61, 62, 63, 64, 65, 66, 77, 78, 79, 80) and mod == "har_in":
                continue
            unit = (m.inputs[r["name"]]["unit"] if r["name"] in m.inputs else m.formulas[r["name"]]["unit"]) or ""
            assert unit == want, f"{sheet}!{r['cell']} {r['name']}：單位 {unit!r} vs {want!r}"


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
    for path in _input_files(mod):
        for row in _rows(path):
            m = SRC_ADDR.search(row["source"])
            assert m, f"{path}：{row['name']} source 沒有活頁簿位址"
            want = wb[m.group(1)][m.group(2)].value
            if row["name"] in ("tr_hook_is", "tr_status_is", "tr_in_base", "tr_override_main", "tr_override_nonmain"):
                continue   # 文字欄編碼，另由 test_tech_registry_codes_decode_to_text 檢查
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


def _existing_bridge_cells():
    """master 上既有模組的橋接表與輸入表中，來源位址落在三頁的每一格。

    perf 的校準值在另一個尚未合併的分支上已改值；master 上 tests/calc/baseline_v22_6/ 沒有 perf 的基線檔，
    因此比對 master 現有的 perf 橋接檔（_bridge_Calib、_bridge_Tech_Registry）與 training 的
    _bridge_Tech_Registry_training。若日後有 tests/calc/baseline_v22_6/perf*.csv，改讀基線檔。
    """
    own = {f"{m}{x}.csv" for m in PAGE for x in ("", "_bridge")}
    files = sorted(p for p in glob.glob(os.path.join(REPO, "data", "inputs", "*.csv"))
                   if os.path.basename(p) not in own)
    base = sorted(glob.glob(os.path.join(REPO, "tests", "calc", "baseline_v22_6", "perf*.csv")))
    out = []
    for path in files + base:
        for r in _rows(path):
            m = SRC_ADDR.search(r.get("source", "") or "")
            if not m or m.group(1) not in MODULE_OF:
                continue
            out.append((os.path.basename(path), r["name"], float(r["value"]), m.group(1), m.group(2)))
    return out


def test_existing_bridge_consistency(models):
    """perf、training 現有橋接表中來自三頁的每個值，等於新模組算出的對應結果（之後可改成跨模組引用）。"""
    cm = {(r["sheet"], r["cell"]): r for r in cellmap() if r["status"] == "ok"}
    bad, n = [], 0
    for base, name, val, sheet, cell in _existing_bridge_cells():
        mod = MODULE_OF[sheet]
        if mod not in models:
            continue
        hit = cm.get((sheet, cell))
        assert hit, f"{base} {name} 的來源 {sheet}!{cell} 不在對照表"
        got = value_at(models[mod], hit["name"], hit["_coords"])
        n += 1
        if not same(got, val):
            bad.append(f"{base} {name} = {val!r}；{mod}.{hit['name']}{hit['_coords']} = {got!r}")
    assert not bad, "\n".join(bad)
    if len(PRESENT) == len(PAGE):
        assert n >= 41, n   # 2026-12-12 master：perf 17 格（_bridge_Calib 12、_bridge_Tech_Registry 5）、training 4（_bridge_Tech_Registry_training）、perf_batch 20（_bridge_Calib_perf_batch）
