"""搬家驗收（段 E2）：Sens_Train 頁（訓練敏感度）與 L1 上由敏感度頁推出的格 vs v22.6 活頁簿（LibreOffice 重算後存檔的值）。

對照表 tests/calc/textdb_e2_cellmap.csv（由 tools/textdb_extract_e2.py 產生）：每一格 → 模組、name、維度鍵、狀態。
狀態：ok＝由 sens_train 的算式算出；input＝情境改動的常數（值在 data/inputs/sens_train.csv）；
     label＝文字表頭（dims.csv 的標籤）；index＝版面索引常數（世代索引、層級索引）；
     face＝L1 上另有運算的格（公式就地翻成 sens_perf_l1 或 sens_train 的算式；文字常數「—」對到 cap_in_px.l1_ext_none）。
本段沒有凍結格。比對用 v22.6 基線：整棵上游以 tests/calc/baseline_v22_6 的基線輸入重算（沿用段 2E 測試的做法）；
基線模型整個檔只算一次（module fixture）。
"""
import csv
import os
import re
import subprocess
import sys

import openpyxl
import pytest

from calc import load
from test_textdb_2e import REPO, SRC_ADDR, WB, _is_formula, _rows, _want, baseline_model, same, value_at  # noqa: F401

CELLMAP = os.path.join(REPO, "tests", "calc", "textdb_e2_cellmap.csv")
MOD, MOD_L1, PAGE = "sens_train", "sens_perf_l1", "Sens_Train"
N_SCN, N_COL = 16, 32
LOOKUP_ROWS = {84: ("pb_gpu_s_per_m_prefill", "perf_batch.gpu_s_per_m_prefill"),
               85: ("pb_flops_prefill_g", "perf_batch.flops_prefill_g"),
               95: ("pb_gpu_s_per_m_decode", "perf_batch.gpu_s_per_m_decode"),
               96: ("pb_flops_decode_g", "perf_batch.flops_decode_g")}
L1_NAMES = ["L1_TokMW_Gen_ratio_VR200", "L1_GenPxThr_Rev_VR200", "L1_GenPxThr_Pay_VR200"]


def _norm(f, col):
    return re.sub(r"(?<![A-Za-z$!_])" + col + r"(?=\$?\d)", "{c}", f)


def _split(cell):
    m = re.fullmatch(r"([A-Z]+)(\d+)", cell)
    return m.group(1), int(m.group(2))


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
def base():
    """v22.6 基線（與活頁簿比對用）；每個模組只算一次。"""
    return {m: baseline_model(m) for m in (MOD, MOD_L1, "cap_in_px")}


@pytest.fixture(scope="module")
def live():
    out = {}
    for m in (MOD, MOD_L1):
        out[m] = load(m, REPO)
        out[m].compute()
    return out


@pytest.fixture(scope="module")
def dims():
    return {(r["dim"], r["key"]): r for r in _rows(os.path.join(REPO, "data", "dims.csv"))}


def cellmap():
    rows = _rows(CELLMAP)
    for r in rows:
        r["_coords"] = dict(p.split("=") for p in r["coords"].split(";")) if r["coords"] else {}
    return rows


def rowmap():
    return {int(r["training_row"]): r["name"] for r in _rows(os.path.join(REPO, "tests", "calc", "training_rowmap.csv"))
            if r["kind"] == "data"}


def test_cellmap_covers_every_number_and_formula(wbf):
    rows = [r for r in cellmap() if r["sheet"] == PAGE]
    mapped = {r["cell"] for r in rows}
    assert len(mapped) == len(rows), "對照表同一格出現兩次"
    assert {r["module"] for r in rows} == {MOD}
    miss = [c.coordinate for row in wbf[PAGE].iter_rows() for c in row
            if ((isinstance(c.value, (int, float)) and not isinstance(c.value, bool)) or _is_formula(c.value))
            and c.coordinate not in mapped]
    assert not miss, f"{PAGE} 有數值或公式、但對照表沒有的格：{miss}"
    assert not [a for a in mapped if wbf[PAGE][a].value is None]
    n_formula = sum(_is_formula(c.value) for row in wbf[PAGE].iter_rows() for c in row)
    assert n_formula == 3662, "v22.6 Sens_Train 的公式格數"
    # 公式格＝ok 3,598 格＋世代、層級文字表頭 64 格；常數格＝情境常數 26＋索引 64（＋第 3 列的情境標籤文字 16）
    st = {}
    for r in rows:
        st[r["status"]] = st.get(r["status"], 0) + 1
    assert st == {"ok": 3598, "input": 26, "label": 80, "index": 64}


def test_all_cells_match(wb, base):
    """Sens_Train 每一個由算式算出的格、L1 上就地翻譯的每一格：數值相對誤差 ≤ 1e-9；文字逐字相同。"""
    bad, n = [], {"ok": 0, "face": 0}
    for r in cellmap():
        if r["status"] not in n:
            continue
        want, got = _want(wb, r["sheet"], r["cell"]), value_at(base[r["module"]], r["name"], r["_coords"])
        n[r["status"]] += 1
        if not same(got, want):
            bad.append(f"{r['sheet']}!{r['cell']} {r['module']}.{r['name']}{r['_coords']}：新 {got!r} vs 活頁簿 {want!r}")
    assert n == {"ok": 3598, "face": 17}
    assert not bad, "\n".join(bad[:30]) + f"\n共 {len(bad)} 格不一致"


def test_scenario_constants(wb, wbf, base):
    """情境改動的 26 個常數：輸入表的值＝活頁簿該格；該格在活頁簿是常數；
    第 10 列以後的常數，算式在該格取到的就是這個常數；第 8 列的情境倍數確實乘進第 53、93 列。"""
    rows = _rows(os.path.join(REPO, "data", "inputs", f"{MOD}.csv"))
    cm = {r["cell"]: r for r in cellmap() if r["status"] == "input"}
    assert len(rows) == len(cm) == 26
    rm = rowmap()
    n8 = 0
    for b in rows:
        sh, cell = SRC_ADDR.search(b["source"]).groups()
        assert sh == PAGE and cm[cell]["name"] == b["name"]
        v = wbf[PAGE][cell].value
        assert isinstance(v, (int, float)) and not _is_formula(v)
        assert float(b["value"]) == float(v)
        assert b["tag"] == "" and "tag 留空" in b["note_zh"]
        co = dict(p.split("=") for p in cm[cell]["note_zh"].split(";"))
        assert b["sttier"] == co["sttier"]
        row = _split(cell)[1]
        if row == 8:
            n8 += 1
            target = "rl_rollout_out_tokens" if co["stscn"].startswith("rl_tok") else "synth_tokens"
            got = value_at(base[MOD], target, co)
            ref = value_at(base[MOD], target, {"stscn": "base", "sttier": co["sttier"]})
            assert same(got, ref * float(v)), (cell, got, ref)
        else:
            assert value_at(base[MOD], rm[row], co) == float(v)
    assert n8 == 8


def test_labels_and_index(wb, dims):
    """文字表頭＝dims.csv 的標籤；世代索引＝VR200 的順序；層級索引＝dims.csv tier 說明欄記的 v22.6 層級索引。"""
    n = {"label": 0, "index": 0}
    for r in cellmap():
        co = r["_coords"]
        if r["status"] == "label":
            _, d, k = r["note_zh"].split(":", 2)
            assert str(wb[PAGE][r["cell"]].value).strip() == dims[(d, k)]["label_zh"], r
            if d in ("gen", "tier"):
                assert f"{d}={k}" in dims[("sttier", co["sttier"])]["map"].split(";")
            n["label"] += 1
        elif r["status"] == "index":
            m = dict(p.split("=") for p in dims[("sttier", co["sttier"])]["map"].split(";"))
            if r["note_zh"] == "gen_order":
                want = int(dims[("gen", m["gen"])]["order"])
            else:
                want = int(re.search(r"層級索引 (\d+)", dims[("tier", m["tier"])]["note_zh"]).group(1))
            assert wb[PAGE][r["cell"]].value == want, r
            n["index"] += 1
    assert n == {"label": 80, "index": 64}


def test_new_dims(dims):
    """本段新增的維度：stscn（16 個情境）與 sttier（Sol、Astra；對應到 tier、gen=VR200 與 perf_batch_fp8 的 pbx）。"""
    keys = [k for d, k in dims if d == "stscn"]
    assert len(keys) == N_SCN and keys[0] == "base" and all(dims[("stscn", k)]["map"] == "" for k in keys)
    assert [k for d, k in dims if d == "sttier"] == ["Sol", "Astra"]
    for t in ("Sol", "Astra"):
        m = dict(p.split("=") for p in dims[("sttier", t)]["map"].split(";"))
        assert m == {"tier": t, "gen": "VR200", "pbx": f"VR200_{t}_fp8"}
        assert dims[("pbx", m["pbx"])]["map"] == f"gen=VR200;tier={t}"


def test_reused_formulas_are_training_formulas(base, wbf):
    """沿用的算式文字與 training 相同；那些列在活頁簿的 32 欄公式與 Training 同列 C 欄逐字相同（僅欄名不同）。
    查表的四列：算式＝training 同名算式把 pb_ 名稱換成 perf_batch 的名稱。"""
    tr = load("training", REPO)
    rm = {v: k for k, v in rowmap().items()}
    m = base[MOD]
    reused = {n: f for n, f in m.formulas.items() if f["reused_from"]}
    assert len(reused) == 66          # 頁上 65 列＋中間算式 rl_trainer_gpuh_eff
    ws, tp = wbf[PAGE], wbf["Training"]
    for n, f in reused.items():
        assert f["reused_from"] == f"training.{n}" and f["expr"] == tr.formulas[n]["expr"]
        if n == "rl_trainer_gpuh_eff":
            continue
        row = rm[n]
        want = _norm(tp.cell(row, 3).value, "C")
        for c in range(3, 3 + N_COL):
            cell = ws.cell(row, c)
            assert _norm(cell.value, cell.column_letter) == want, cell.coordinate
    for row, (old, new) in LOOKUP_ROWS.items():
        n = rowmap()[row]
        assert m.formulas[n]["expr"] == tr.formulas[n]["expr"].replace(old, new) != tr.formulas[n]["expr"]


def test_rows_same_formula_as_training(wbf):
    """第 10–129 列：不是情境常數的格，公式與 Training 同列 C 欄逐字相同；
    例外只有情境改讀另一格的 14 格（第 10、53、59–62、93 列）。第 131–133 列是本頁自己的比值列。"""
    ws, tp = wbf[PAGE], wbf["Training"]
    diff = {}
    for r in cellmap():
        if r["status"] != "ok" or r["sheet"] != PAGE:
            continue
        col, row = _split(r["cell"])
        if row >= 130:
            assert row in (131, 132, 133)
            continue
        p = tp.cell(row, 3).value
        if not (_is_formula(p) and _norm(ws[r["cell"]].value, col) == _norm(p, "C")):
            diff.setdefault(row, []).append(col)
    assert diff == {10: ["I", "J"], 53: ["O", "P", "Q", "R"], 59: ["W", "X"], 60: ["W", "X"], 61: ["W", "X"],
                    62: ["W", "X"], 93: ["Y", "Z", "AA", "AB"]}


def test_base_scenario_equals_training(base):
    """基準情境（C、D 欄）＝ Training 頁 VR200 的 Sol、Astra 欄：同名的每一個值相同（v22.6 基線）。"""
    m = base[MOD]
    tr = m.ext["training"]
    n = 0
    for name in rowmap().values():
        if name not in tr.values or name not in m.values:
            continue
        td = tr.dims_of(name)
        for t in ("Sol", "Astra"):
            got = value_at(m, name, {"stscn": "base", "sttier": t})
            want = tr.values[name][tuple({"gen": "VR200", "tier": t}[d] for d in td)]
            assert same(got, want), (name, t, got, want)
            n += 1
    assert n == 2 * 110, n   # 第 10–129 列共 110 個名稱（第 131–133 列是本頁自己的比值列）


def test_nothing_frozen(base):
    """沒有凍結格、沒有橋接檔；模組登記不讀橋接；上游只有已搬家的模組。"""
    assert {r["status"] for r in cellmap()} == {"ok", "input", "label", "index", "face"}
    reg = {r["module"]: r for r in _rows(os.path.join(REPO, "data", "modules.csv"))}
    for mod in (MOD, MOD_L1):
        assert not os.path.exists(os.path.join(REPO, "data", "inputs", f"{mod}_bridge.csv"))
        assert reg[mod]["bridges"] == "" and reg[mod]["inputs"] == ""
    owner = [r for r in _rows(os.path.join(REPO, "data", "names", "_sheet_owner.csv")) if r["sheet"] == PAGE]
    assert [r["module"] for r in owner] == [MOD]
    assert set(base[MOD].ext) == {"training", "spec_rack", "dc_cost", "arch", "tech_registry", "inputs_global",
                                  "perf_batch", "perf_batch_fp8"}
    assert set(base[MOD_L1].ext) == {"sens_perf", "perf", "alloc", "cap_in", "dc_cost", "calib_v22", "inputs_global"}
    assert not _rows(os.path.join(REPO, "data", "inputs", f"{MOD_L1}.csv"))


def test_nobody_reads_new_modules():
    """sens_perf_l1 排在最後（讀 alloc 與 sens_perf）；目前沒有模組讀 sens_train、sens_perf_l1，所以不會成環。"""
    for r in _rows(os.path.join(REPO, "data", "modules.csv")):
        if r["module"] in (MOD, MOD_L1):
            continue
        path = os.path.join(REPO, "data", "formulas", f"{r['module']}.csv")
        if os.path.exists(path):
            text = open(path, encoding="utf-8").read()
            assert not re.search(r"(?<![a-z0-9_])(sens_train|sens_perf_l1)\.", text), r["module"]


def test_l1_names(base):
    """9 個下游名稱都在名稱對照；L1 各格的原算式記在算式表說明欄；「—」格對到段 A 的文字常值。"""
    names = _rows(os.path.join(REPO, "data", "names", f"{MOD_L1}.csv"))
    assert sorted(r["ext_name"] for r in names) == sorted(n + s for n in L1_NAMES for s in ("", "_Lo", "_Hi"))
    assert all(r["name"] in base[MOD_L1].formulas and r["select"] == "" for r in names)
    face = [r for r in cellmap() if r["status"] == "face"]
    assert sorted(r["cell"] for r in face if r["module"] == "cap_in_px") == ["M101", "M98", "N101", "N98"]
    assert sorted(r["cell"] for r in face if r["module"] == MOD) == ["E34", "F34"]
    assert len([r for r in face if r["module"] == MOD_L1]) == 11
    imap = {r["ext_name"]: r for r in _rows(os.path.join(REPO, "data", "names", "_interface_map.csv"))}
    for r in names:
        assert imap[r["ext_name"]]["producible"] == "yes", r["ext_name"]


def test_results_files_up_to_date(live):
    for mod, m in live.items():
        header, rows = m.result_rows()
        with open(m.results_path(), encoding="utf-8", newline="") as f:
            got = list(csv.reader(f))
        assert got[0] == header and got[1:] == rows, f"data/results/{mod}.csv 與現況不一致，請重跑 python -m calc build {mod}"


def test_warnings_are_only_blank_tags(live):
    """警告只有 26 個情境常數的 tag 空白（Sens_Train 沒有標記欄；待 Project 判斷）。"""
    assert len(live[MOD].warnings) == 26 and all("tag 空白" in w for w in live[MOD].warnings)
    assert not live[MOD_L1].warnings


def test_extract_tool_is_rerunnable():
    """重跑抽取工具：資料檔逐字不變（dims、modules、_sheet_owner 只追加，不動既有列）。"""
    files = ["data/dims.csv", "data/modules.csv", "data/names/_sheet_owner.csv", "tests/calc/textdb_e2_cellmap.csv"]
    files += [f"data/{k}/{m}.csv" for m in (MOD, MOD_L1) for k in ("inputs", "formulas", "names")]
    before = {p: open(os.path.join(REPO, p), encoding="utf-8").read() for p in files}
    try:
        subprocess.run([sys.executable, os.path.join(REPO, "tools", "textdb_extract_e2.py")], check=True,
                       capture_output=True)
        after = {p: open(os.path.join(REPO, p), encoding="utf-8").read() for p in files}
    finally:
        for p, t in before.items():
            with open(os.path.join(REPO, p), "w", encoding="utf-8") as f:
                f.write(t)
    assert after == before
