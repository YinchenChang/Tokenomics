"""搬家驗收（段 F2）：生產折減複本組下半 vs v22.6 活頁簿（LibreOffice 重算後存檔的值）。

鏡像頁：Fleet_1GW_Prod、Amortize_Prod、Theory_Rev_Prod（各一個模組）；Interface_Prod 第 60、69、78 列＝amortize_prod.am_prog_cost。
其他讀 _Prod 的格：Alloc H 節（alloc_prod）、Theory_Rev 第 90–107 列（搬到 theory_rev_prod）、Interface／L1 上另有運算的格。
Cap_In 上等 _Prod 的格由段 B 的工具搬進 cap_in_b，由 tests/calc/test_textdb_capb.py 逐格比對。
對照表 tests/calc/textdb_prodf2_cellmap.csv（由 tools/textdb_extract_prodF2.py 產生）。狀態：
  ok＝由模組的算式算出（鏡像頁左半、Alloc H、Theory_Rev 搬來的列）；
  selfcheck＝鏡像頁右半（折減改回 Serving!C18）：把 perf_prod、perf_batch_prod 的折減開關換回去重算後比對；
  check＝Theory_Rev_Prod 第 90–96 列（右半副本 vs 主頁的自我檢查，0＝相同）：以「折減關」的結果照活頁簿同一條規則算出；
  pass＝Interface_Prod 的研發計畫成本列（值＝amortize_prod.am_prog_cost）；face＝Interface／L1 上就地翻成算式的格；
  hdr＝表頭與索引的轉接（=主頁!同一格）。
比對用 v22.6 基線：整棵上游以 tests/calc/baseline_v22_6 重算；整個檔只算兩棵樹（折減開：從 alloc_prod 往上；折減關：從 theory_rev_prod 往上）。
"""
import csv
import os
import re
import subprocess
import sys

import openpyxl
import pytest

from calc import load
from calc.expr import refs
from test_textdb_2e import REPO, WB, _is_formula, _rows, _want, same, value_at
from test_textdb_prodf1 import _compute_tree

CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_prodf2_cellmap.csv")
PAGE = {"fleet_1gw_prod": "Fleet_1GW_Prod", "amortize_prod": "Amortize_Prod", "theory_rev_prod": "Theory_Rev_Prod"}
MAIN = {"fleet_1gw_prod": "fleet_1gw", "amortize_prod": "amortize", "theory_rev_prod": "theory_rev"}
MIRROR = list(PAGE)
MODS = MIRROR + ["alloc_prod"]
PROD_OF = {"perf": "perf_prod", "perf_batch": "perf_batch_prod", "training": "training_prod", "unit_cost": "unit_cost_prod",
           "fleet_1gw": "fleet_1gw_prod", "amortize": "amortize_prod", "theory_rev": "theory_rev_prod"}
FACE = "Interface_Prod"
N_FORMULA = {"Fleet_1GW_Prod": 604, "Amortize_Prod": 604, "Theory_Rev_Prod": 739}
N_STATUS = {
    "Fleet_1GW_Prod": {"ok": 240, "selfcheck": 240, "hdr": 124},
    "Amortize_Prod": {"ok": 240, "selfcheck": 240, "hdr": 124},
    "Theory_Rev_Prod": {"ok": 255, "selfcheck": 255, "check": 105, "hdr": 124},
    FACE: {"pass": 45, "selfcheck": 45},
    "Theory_Rev": {"ok": 210},
    "Alloc": {"ok": 6},
    "Interface": {"face": 60},
    "L1": {"face": 25},
}
# 算式表的三種列：沿用（@主模組.名稱）、改讀（文字同主模組，只換 _Prod 鏈上的跨模組引用）、覆寫（連結名稱）
REUSE = {"fleet_1gw_prod": ["fl_servable", "fl_paid_tok_total", "fl_paid_tok", "fl_reach", "fl_paid_w_kept", "fl_free_w_kept",
                            "fl_paid_w"],
         "amortize_prod": ["am_amort_bu"],
         "theory_rev_prod": ["tr_tok_gw_util", "tr_rev_gw"]}
RETARGET = {"fleet_1gw_prod": [],
            "amortize_prod": ["am_prog_cost", "am_life_paid_tok", "am_serve_cost"],
            "theory_rev_prod": ["tr_serve_cost", "tr_full_cost_bu", "tr_fleet_rev_total"]}
OVERRIDE = {"fleet_1gw_prod": {"fl_tok_gw_year": "perf_prod.tok_gw_year"},
            "amortize_prod": {},
            "theory_rev_prod": {"tr_tok_gw_year": "perf_prod.tok_gw_year"}}
LINKS = {"fleet_1gw_prod": ["fl_paid_gw"], "amortize_prod": [], "theory_rev_prod": []}
MOVED_NAMES = ["tr_rev_gw_life_luna", "tr_rev_gw_life_sol", "tr_rev_gw_life_astra", "tr_fleet_rev_life",
               "tr_chk_life_alias_luna", "tr_chk_life_alias_sol", "tr_chk_life_alias_astra", "tr_chk_life_alias_fleet",
               "tr_chk_prod_rev_luna", "tr_chk_prod_rev_sol", "tr_chk_prod_rev_astra",
               "tr_chk_prod_front_luna", "tr_chk_prod_front_sol", "tr_chk_prod_front_astra"]


def _find(m, name, seen=None):
    """在已算好的樹裡找某個模組（第一個找到的那一份）。"""
    if m.module == name:
        return m
    seen = set() if seen is None else seen
    for child in m.ext.values():
        if id(child) in seen:
            continue
        seen.add(id(child))
        got = _find(child, name, seen)
        if got is not None:
            return got
    return None


def _tree(top, derate_off):
    sys.path.insert(0, os.path.join(REPO, "tools"))
    import training_cases
    m = load(top, REPO)
    _compute_tree(m, training_cases, derate_off)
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
def on():
    """v22.6 基線、折減開：從 alloc_prod 往上整棵重算；回傳 {模組: 已算好的模型}。"""
    top = _tree("alloc_prod", False)
    out = {mod: _find(top, mod) for mod in MODS + ["unit_cost_prod", "training_prod"]}
    assert all(v is not None for v in out.values())
    return out


@pytest.fixture(scope="module")
def off():
    """v22.6 基線、折減關（右半自我檢查副本）：從 theory_rev_prod 往上整棵重算。"""
    top = _tree("theory_rev_prod", True)
    out = {mod: _find(top, mod) for mod in MIRROR}
    assert all(v is not None for v in out.values())
    return out


@pytest.fixture(scope="module")
def cm():
    rows = _rows(CELLMAP)
    for r in rows:
        r["_coords"] = dict(p.split("=") for p in r["coords"].split(";")) if r["coords"] else {}
    return rows


def test_cellmap_status_counts(cm):
    st = {}
    for r in cm:
        st.setdefault(r["sheet"], {}).setdefault(r["status"], 0)
        st[r["sheet"]][r["status"]] += 1
    assert st == N_STATUS


@pytest.mark.parametrize("sheet", list(N_FORMULA))
def test_cellmap_covers_every_formula(wbf, cm, sheet):
    """每頁每一個公式格都在對照表；頁上沒有數值常數格。"""
    rows = [r for r in cm if r["sheet"] == sheet]
    mapped = {r["cell"] for r in rows}
    assert len(mapped) == len(rows), "對照表同一格出現兩次"
    ws = wbf[sheet]
    formulas = {c.coordinate for row in ws.iter_rows() for c in row if _is_formula(c.value)}
    consts = [c.coordinate for row in ws.iter_rows() for c in row
              if isinstance(c.value, (int, float)) and not isinstance(c.value, bool)]
    assert not consts, f"{sheet} 有數值常數格：{consts}"
    assert mapped == formulas
    assert len(formulas) == N_FORMULA[sheet]


def _compare(wb, rows, models):
    bad, n, ntext = [], 0, 0
    for r in rows:
        want, got = _want(wb, r["sheet"], r["cell"]), value_at(models[r["module"]], r["name"], r["_coords"])
        n += 1
        ntext += isinstance(want, str)
        if not same(got, want):
            bad.append(f"{r['sheet']}!{r['cell']} {r['module']}.{r['name']}{r['_coords']}：新 {got!r} vs 活頁簿 {want!r}")
    return bad, n, ntext


@pytest.mark.parametrize("mod", MIRROR)
def test_left_half_matches(wb, cm, on, mod):
    """左半（套上生產折減）：每一格數值相對誤差 ≤ 1e-9、文字逐字相同。"""
    rows = [r for r in cm if r["sheet"] == PAGE[mod] and r["status"] == "ok"]
    assert {r["module"] for r in rows} == {mod}
    bad, n, _ = _compare(wb, rows, on)
    assert n == N_STATUS[PAGE[mod]]["ok"]
    assert not bad, "\n".join(bad[:30]) + f"\n共 {len(bad)} 格不一致（比對 {n} 格）"


@pytest.mark.parametrize("mod", MIRROR)
def test_selfcheck_half_matches(wb, cm, off, mod):
    """右半（自我檢查副本，折減改回 Serving!C18）：把折減開關換回去重算，每一格等於活頁簿。"""
    rows = [r for r in cm if r["sheet"] == PAGE[mod] and r["status"] == "selfcheck"]
    bad, n, _ = _compare(wb, rows, off)
    assert n == N_STATUS[PAGE[mod]]["selfcheck"]
    assert not bad, "\n".join(bad[:30]) + f"\n共 {len(bad)} 格不一致（比對 {n} 格）"


def test_theory_rev_prod_check_rows(wb, wbf, cm, off):
    """Theory_Rev_Prod 第 90–96 列：右半副本 vs 主頁（容差 1e-12 × max(1, |主頁|)；都不是數值算相同）。
    以折減關的 theory_rev_prod 與主模組 theory_rev 照同一條規則算出，須等於活頁簿的值（0）。"""
    m = off["theory_rev_prod"]
    main = m.ext["theory_rev"]
    n = 0
    for r in cm:
        if r["status"] != "check":
            continue
        assert r["sheet"] == "Theory_Rev_Prod" and re.fullmatch(r"Theory_Rev![A-Z]+\d+", r["note_zh"])
        x, y = value_at(m, r["name"], r["_coords"]), value_at(main, r["name"], r["_coords"])
        sh, cell = r["note_zh"].split("!")
        assert same(y, _want(wb, sh, cell)), r                        # 主模組的值就是活頁簿主頁那一格
        xn, yn = not isinstance(x, str), not isinstance(y, str)
        got = (0 if abs(x - y) <= 1e-12 * max(1, abs(y)) else 1) if (xn and yn) else (0 if (not xn and not yn) else 1)
        want = _want(wb, r["sheet"], r["cell"])
        assert got == want == 0, (r["cell"], got, want)
        n += 1
    assert n == 105


def test_interface_prod_program_cost_rows(wb, cm, on, off):
    """Interface_Prod 第 60、69、78 列（段 F1 留下的 45 格與右半 45 格）＝amortize_prod.am_prog_cost。"""
    n = {"pass": 0, "selfcheck": 0}
    bad = []
    for r in cm:
        if r["sheet"] != FACE:
            continue
        assert (r["module"], r["name"]) == ("amortize_prod", "am_prog_cost")
        got = value_at((off if r["status"] == "selfcheck" else on)["amortize_prod"], r["name"], r["_coords"])
        want = _want(wb, FACE, r["cell"])
        n[r["status"]] += 1
        if not same(got, want):
            bad.append(f"{FACE}!{r['cell']}：新 {got!r} vs 活頁簿 {want!r}")
    assert n == {"pass": 45, "selfcheck": 45}
    assert not bad, "\n".join(bad[:30])
    f1 = [r for r in _rows(os.path.join(REPO, "tests", "calc", "textdb_prodf1_cellmap.csv"))
          if r["sheet"] == FACE and r["status"] == "pass_calc"]
    assert {r["cell"] for r in f1} == {r["cell"] for r in cm if r["sheet"] == FACE and r["status"] == "pass"}


def test_header_cells_forward_main_page(wb, wbf, cm):
    n = 0
    for r in cm:
        if r["status"] != "hdr":
            continue
        assert wbf[r["sheet"]][r["cell"]].value == "=" + r["note_zh"], r
        sh, cell = r["note_zh"].split("!")
        assert wb[r["sheet"]][r["cell"]].value == wb[sh][cell].value, r
        n += 1
    assert n == 124 * 3


@pytest.mark.parametrize("mod", MIRROR)
def test_derate_off_equals_main_module(off, mod):
    """折減關：每個模組鏈上的名稱都等於主模組的同名值（活頁簿 Checks X1 的文字資料庫版）。"""
    m = off[mod]
    main = m.ext[MAIN[mod]]
    n = 0
    for name in REUSE[mod] + RETARGET[mod] + list(OVERRIDE[mod]):
        f = m.formulas[name]
        for co, got in m.values[name].items():
            coords = dict(zip(f["dims"], co))
            want = main.values[name][tuple(coords[d] for d in main.dims_of(name))]
            assert same(got, want), (mod, name, coords, got, want)
            n += 1
    assert n > 0


@pytest.mark.parametrize("mod", MIRROR)
def test_formula_table_shape(on, mod):
    """鏡像的算式只有四種列：沿用、改讀（只換模組名）、覆寫、讀主模組同名值的轉接；沒有輸入、沒有橋接。"""
    m = on[mod]
    main = load(MAIN[mod], REPO)
    assert not m.inputs
    assert sorted(n for n, f in m.formulas.items() if f["reused_from"]) == sorted(REUSE[mod])
    for n in REUSE[mod]:
        f = m.formulas[n]
        assert f["reused_from"] == f"{MAIN[mod]}.{n}" and f["expr"] == main.formulas[n]["expr"]
        # 沿用的算式若有跨模組引用，讀的都不是 _Prod 鏈上的名稱
        for _, rn, _sel in refs(f["ast"]):
            if "." in rn:
                pm, x = rn.split(".", 1)
                assert not (pm in PROD_OF and _on_chain(PROD_OF[pm], x)), (mod, n, rn)
    for n in RETARGET[mod]:
        e = m.formulas[n]["expr"]
        back, k = re.subn(r"(?<![a-z0-9_.])([a-z0-9_]+)_prod\.", lambda z: z.group(1) + ".", e)
        assert k > 0 and back == main.formulas[n]["expr"], (mod, n)
        for _, rn, _sel in refs(m.formulas[n]["ast"]):                 # 換過之後，沒有漏換的
            if "." in rn:
                pm, x = rn.split(".", 1)
                assert not (pm in PROD_OF and _on_chain(PROD_OF[pm], x)), (mod, n, rn)
    for n, expr in OVERRIDE[mod].items():
        assert m.formulas[n]["expr"] == expr and not m.formulas[n]["reused_from"]
    for n in LINKS[mod]:
        assert m.formulas[n]["expr"] == f"{MAIN[mod]}.{n}"
    known = set(REUSE[mod]) | set(RETARGET[mod]) | set(OVERRIDE[mod]) | set(LINKS[mod])
    extra = set(m.formulas) - known
    assert extra == (set(MOVED_NAMES) if mod == "theory_rev_prod" else set()), extra
    assert not os.path.exists(os.path.join(REPO, "data", "inputs", f"{mod}_bridge.csv"))
    reg = {r["module"]: r for r in _rows(os.path.join(REPO, "data", "modules.csv"))}[mod]
    assert reg["bridges"] == "" and reg["inputs"] == ""


_CHAIN = {}


def _on_chain(mod, name):
    if mod not in _CHAIN:
        m = load(mod, REPO)
        main = mod[:-5]
        _CHAIN[mod] = {n for n, f in m.formulas.items()
                       if not (f["expr"] == f"{main}.{n}" or f["expr"] == f'where(gen == "RubinUltra", perf.{n}_ru, perf.{n})')}
    return name in _CHAIN[mod]


def test_translated_cells_match(wb, cm, on):
    """Alloc H 節 6 格、Theory_Rev 第 90–107 列 210 格、Interface／L1 上就地翻成算式的 85 格：每一格等於活頁簿。"""
    rows = [r for r in cm if r["sheet"] in ("Alloc", "Theory_Rev", "Interface", "L1")]
    bad, n, ntext = _compare(wb, rows, on)
    assert n == 6 + 210 + 85
    assert ntext == 10                                               # L1 外部低／高欄的「—」
    assert not bad, "\n".join(bad[:30]) + f"\n共 {len(bad)} 格不一致（比對 {n} 格）"


def test_theory_rev_rows_moved_out(wbf, cm):
    """Theory_Rev 第 90–107 列（210 格）：段 2F 的凍結值檔已移除；段 2F 對照表標 moved；theory_rev 沒有這些名稱；
    第 90–93 列是 Interface 的 IFW_*_Life 列的轉接（同一個名稱）。"""
    assert not os.path.exists(os.path.join(REPO, "data", "inputs", "theory_rev_bridge.csv"))
    old = [r for r in _rows(os.path.join(REPO, "tests", "calc", "textdb_2f_cellmap.csv")) if r["status"] == "moved"]
    mine = {r["cell"]: r for r in cm if r["sheet"] == "Theory_Rev"}
    assert {r["cell"] for r in old} == set(mine) and len(mine) == 210
    assert {r["name"] for r in mine.values()} == set(MOVED_NAMES)
    tr = load("theory_rev", REPO)
    assert not (set(MOVED_NAMES) & (set(tr.formulas) | set(tr.inputs)))
    face = {(r["cell"]): r for r in cm if r["sheet"] == "Interface"}
    n = 0
    for cell, r in mine.items():
        m = re.fullmatch(r"=INDEX\((IFW_[A-Za-z_]+_Life),1,(\d+)\)", str(wbf["Theory_Rev"][cell].value))
        if not m:
            continue
        ref = wbf.defined_names[m.group(1)].attr_text                 # Interface!$C$236:$Q$236
        row = re.search(r"\$(\d+)$", ref).group(1)
        col = openpyxl.utils.get_column_letter(2 + int(m.group(2)))
        tgt = face[f"{col}{row}"]
        assert (tgt["name"], tgt["coords"]) == (r["name"], r["coords"]), cell
        n += 1
    assert n == 60


def test_module_graph(on):
    """讀取方向：alloc、theory_rev、cap_in、cap_in_px 與各主模組都不讀 _Prod 模組；alloc_prod 排在最後（只有 cap_in_b 讀它）。"""
    assert set(on["fleet_1gw_prod"].ext) == {"fleet_1gw", "perf_prod", "serving", "cap_in"}
    assert {"amortize", "training_prod", "unit_cost_prod", "fleet_1gw_prod"} <= set(on["amortize_prod"].ext)
    assert {"theory_rev", "perf_prod", "amortize_prod", "fleet_1gw_prod"} <= set(on["theory_rev_prod"].ext)
    assert {"alloc", "fleet_1gw", "fleet_1gw_prod", "theory_rev", "theory_rev_prod"} <= set(on["alloc_prod"].ext)
    new = [m + "." for m in MODS]
    for path in sorted(os.listdir(os.path.join(REPO, "data", "formulas"))):
        mod = path[:-4]
        text = " ".join(r["expr"] for r in _rows(os.path.join(REPO, "data", "formulas", path)))
        readers = [n for n in new if re.search(rf"(?<![a-z0-9_]){re.escape(n)}", text)]
        if mod == "cap_in_b":
            assert readers == ["alloc_prod."], readers
        elif mod not in MODS:
            assert not readers, f"{mod} 讀了 {readers}"
    for mod in MIRROR:                                               # _Prod 模組不讀 alloc_prod、cap_in_b
        text = " ".join(f["expr"] for f in on[mod].formulas.values())
        assert "alloc_prod." not in text and "cap_in_b." not in text


@pytest.mark.parametrize("mod", MODS)
def test_results_file_up_to_date(mod):
    m = load(mod, REPO)
    m.compute()
    header, rows = m.result_rows()
    with open(m.results_path(), encoding="utf-8", newline="") as f:
        got = list(csv.reader(f))
    assert got[0] == header and got[1:] == rows, f"data/results/{mod}.csv 與現況不一致，請重跑 python -m calc build {mod}"
    assert not m.warnings


def test_extract_tool_is_rerunnable():
    """重跑抽取工具：資料檔逐字不變。"""
    files = ["data/dims.csv", "data/modules.csv", "data/names/_sheet_owner.csv", "tests/calc/textdb_prodf2_cellmap.csv",
             "tests/calc/textdb_2f_cellmap.csv"]
    for mod in MODS:
        files += [f"data/inputs/{mod}.csv", f"data/formulas/{mod}.csv", f"data/names/{mod}.csv"]
    before = {p: open(os.path.join(REPO, p), encoding="utf-8").read() for p in files}
    try:
        subprocess.run([sys.executable, os.path.join(REPO, "tools", "textdb_extract_prodF2.py")], check=True,
                       capture_output=True)
        after = {p: open(os.path.join(REPO, p), encoding="utf-8").read() for p in files}
    finally:
        for p, t in before.items():
            with open(os.path.join(REPO, p), "w", encoding="utf-8") as f:
                f.write(t)
    assert after == before
    assert not os.path.exists(os.path.join(REPO, "data", "inputs", "theory_rev_bridge.csv"))
