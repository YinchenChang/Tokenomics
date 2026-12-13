"""計算器的載入快取（calc/model.py，測試整理段 2026-12-12）：證明有無快取的結果逐位元相同、物件互不共用、檔案一變就失效。

快取做什麼：深的模組樹裡同一個上游模組會被載入很多次（cap_in_b 一棵樹 2,020 個物件，其實只有 40 多個不同模組）；
同一個模組載入並檢查通過一次之後，只要它讀過的每個檔（含上游的上游）內容沒變，再載入時直接複製那份狀態。

本檔的檢查：
1. 關掉快取（CALC_LOAD_CACHE=0）整棵樹從頭載入、計算，與開著快取的結果比：每個物件的載入狀態相同、算出的每個值逐位元相同。
   預設比樹不大的模組（整棵樹 ≤ 30 個物件；BIG 以外的全部，新模組預設會比）；
   設環境變數 CALC_LOAD_CACHE_FULL_CHECK=1 時比全部模組（約 2 分鐘）。
2. 每一個模組：「自己從檔案重新載入」的狀態與快取裡記的那份相同；複製出來的上游與快取記的相同（逐層保證）。
3. 複製出來的物件互不共用：改其中一個不影響下一次載入，樹裡沒有兩個位置共用同一個物件。
4. 失效：改輸入值、改上游、增刪橋接檔、上游刪掉被引用的名稱、載入失敗——行為都與沒有快取時相同。
"""
import csv
import os

import pytest

import calc.model as cm
from calc import CalcError, load

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# 整棵樹超過 30 個物件的模組（2026-12-12 量測：33 到 2,020 個）；關掉快取從頭載入、整棵比對要幾秒到 20 多秒，預設不做從頭比對
BIG = {"unit_cost_prod", "rl_engine_check", "training_prod", "cache_store", "fleet_1gw", "rl_compute",
       "cap_in_px", "sens_train", "fleet_1gw_prod", "rl_validate", "rl_validate_step", "harness", "alloc", "alloc_sens",
       "amortize", "alloc_in_b", "sens_perf_l1", "theory_rev", "amortize_prod", "sens_rev", "theory_rev_prod",
       "alloc_prod", "cap_in_b",
       # 2026-12-13 training 改讀 perf_batch（橋接改引用）後，下列五個模組的樹變成 31–40 個物件
       "cap_in", "price_frontier", "rl_inputs", "training", "training_cards"}
FULL = os.environ.get("CALC_LOAD_CACHE_FULL_CHECK") == "1"
MODULES = sorted(f[:-4] for f in os.listdir(os.path.join(REPO, "data", "formulas")) if f.endswith(".csv"))


def canon(x):
    """可比較的標準形：浮點數用十六進位字串（逐位元；區分 0.0 與 -0.0），集合排序，字典保留順序。"""
    if isinstance(x, bool) or x is None or isinstance(x, (int, str)):
        return x
    if isinstance(x, float):
        return ("f", x.hex())
    if isinstance(x, dict):
        return ("d", [(canon(k), canon(v)) for k, v in x.items()])
    if isinstance(x, (set, frozenset)):
        return ("s", sorted(canon(v) for v in x))
    if isinstance(x, (list, tuple)):
        return (type(x).__name__, [canon(v) for v in x])
    raise TypeError(type(x))


def own_state(m):
    return canon({
        "module": m.module, "root": m.root, "inputs_dir": m.inputs_dir, "stack": m._stack,
        "dim_keys": m.dim_keys, "dim_map": m.dim_map, "dim_maps_to": m.dim_maps_to, "dim_labels": m.dim_labels,
        "errors": m.errors, "warnings": m.warnings, "inputs": m.inputs, "formulas": m.formulas, "order": m.order,
        "ext": list(m.ext),
    })


def tree_state(m, with_values):
    out = [own_state(m)]
    if with_values:
        # 自己算出的值與輸入值；上游的值在上游自己的節點比
        out.append(canon({n: v for n, v in m.values.items() if "." not in n}))
        assert all(m.values[f"{mod}.{n}"] is c.values[n] for mod, c in m.ext.items() for n in c.values)
    return [out] + [tree_state(c, with_values) for c in m.ext.values()]


def nodes(m):
    yield m
    for c in m.ext.values():
        yield from nodes(c)


def tree_size(m):
    return sum(1 for _ in nodes(m))


def uncached(monkeypatch, mod, root=REPO, **kw):
    monkeypatch.setenv("CALC_LOAD_CACHE", "0")
    try:
        return load(mod, root, **kw)
    finally:
        monkeypatch.delenv("CALC_LOAD_CACHE")


END_TO_END = [mod for mod in MODULES if FULL or mod not in BIG]


def test_module_list():
    """清單涵蓋 data/modules.csv 的每個模組；預設做從頭比對的至少 21 個（2026-12-13 起；原 26）。"""
    with open(os.path.join(REPO, "data", "modules.csv"), encoding="utf-8") as f:
        registered = {r["module"] for r in csv.DictReader(f)}
    assert registered == set(MODULES)
    assert len(MODULES) >= 49
    assert BIG <= set(MODULES) and len(set(MODULES) - BIG) >= 21


@pytest.mark.parametrize("mod", END_TO_END)
def test_cached_equals_uncached_end_to_end(mod, monkeypatch):
    """關掉快取從頭載入整棵樹並計算 vs 開著快取（第二次載入＝整棵由快取複製）：狀態與每個值逐位元相同。"""
    a = uncached(monkeypatch, mod)
    a.compute()
    load(mod, REPO)
    b = load(mod, REPO)
    b.compute()
    assert tree_size(a) == tree_size(b) and (FULL or tree_size(a) <= 30)
    assert tree_state(a, True) == tree_state(b, True)


def test_uncached_baseline_inputs_dir(monkeypatch):
    """指定輸入資料夾（v22.6 基線的 perf）也一樣；且與預設資料夾的 perf 各記各的。"""
    base = os.path.join(REPO, "tests", "calc", "baseline_v22_6")
    a = uncached(monkeypatch, "perf", inputs_dir=base)
    a.compute()
    load("perf", REPO)
    load("perf", REPO, inputs_dir=base)
    b = load("perf", REPO, inputs_dir=base)
    b.compute()
    assert tree_state(a, True) == tree_state(b, True)
    live = load("perf", REPO)
    assert live.inputs_dir != b.inputs_dir
    assert own_state(live) == own_state(uncached(monkeypatch, "perf"))


STATE_FIELDS = ("dim_keys", "dim_map", "dim_maps_to", "dim_labels", "warnings", "inputs", "formulas", "order")


@pytest.mark.parametrize("mod", MODULES)
def test_own_reload_equals_cached_state(mod):
    """每個模組：快取裡記的載入狀態 vs 把自己那份快取丟掉後重新讀檔（上游仍由快取複製）——狀態相同、上游清單相同；
    從快取複製出來的物件（重新載入後樹裡的每個上游）狀態＝快取裡記的那份。"""
    default_inputs = os.path.join(REPO, "data", "inputs")
    key = (REPO, mod, default_inputs)
    if key not in cm._PROTO:
        load(mod, REPO)
    old = cm._PROTO.pop(key)
    fresh = load(mod, REPO)
    assert cm._PROTO[key] is not old
    for proto in (old, cm._PROTO[key]):
        assert set(proto["state"]) == set(STATE_FIELDS)
        assert all(canon(getattr(fresh, f)) == canon(proto["state"][f]) for f in STATE_FIELDS)
        assert list(fresh.ext) == [m for m, _ in proto["ext"]]
    assert fresh.errors == [] and fresh._stack == (mod,)
    for name, child in fresh.ext.items():     # 直接上游是複製出來的：與快取記的狀態相同，且各自獨立
        proto = cm._PROTO[(REPO, name, default_inputs)]
        assert all(canon(getattr(child, f)) == canon(proto["state"][f]) for f in STATE_FIELDS)
        assert list(child.ext) == [m for m, _ in proto["ext"]] and child._stack == (mod, name)
        assert all(getattr(child, f) is not proto["state"][f] for f in STATE_FIELDS)


def test_copies_are_independent():
    """複製出來的物件各自獨立：樹裡每個位置是不同物件；把一份改壞，不影響下一次載入與另一份的計算。"""
    mod = "cap_in"
    a, b = load(mod, REPO), load(mod, REPO)
    ids = [id(n) for n in nodes(a)] + [id(n) for n in nodes(b)]
    assert len(set(ids)) == len(ids) == 2 * tree_size(a) and tree_size(a) > 10
    want = tree_state(b, False)
    for n in nodes(a):          # 把 a 整棵樹能改的容器都改掉
        for ent in n.inputs.values():
            ent["files"].add("x")
            for row in ent["cells"].values():
                row["_value"] = -1.0
                row["_tags"].append("x")
                row["note_zh"] = "x"
        for f in n.formulas.values():
            f["expr"] = "x"
        n.inputs["zz_new"] = {}
        n.formulas.pop(next(iter(n.formulas)), None)
        n.order.clear()
        n.warnings.append("x")
        for k in n.dim_keys.values():
            k.append("x")
        for mp in n.dim_map.values():
            mp["x"] = "x"
        n.dim_labels.clear()
        n.ext.clear()
    assert tree_state(b, False) == want
    c = load(mod, REPO)
    assert tree_state(c, False) == want
    b.compute()
    c.compute()
    assert tree_state(b, True) == tree_state(c, True)


def test_switch_off(monkeypatch):
    monkeypatch.setenv("CALC_LOAD_CACHE", "0")
    cm.clear_load_cache()
    load("training", REPO)
    assert cm._PROTO == {}
    monkeypatch.delenv("CALC_LOAD_CACHE")
    load("training", REPO)
    assert (REPO, "training", os.path.join(REPO, "data", "inputs")) in cm._PROTO


# ---------------------------------------------------------------- 失效（小型假資料）
HDR = ["name", "chip", "value", "unit", "tag", "low", "high", "source", "date", "note_zh"]
FHDR = ["name", "dims", "expr", "unit", "note_zh"]


def _w(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)


def row(name, v, chip="", tag="Verified", source="測試"):
    return [name, chip, str(v), "u", tag, "", "", source, "", ""]


def put(root, mod, inputs, formulas):
    _w(os.path.join(root, "data", "inputs", f"{mod}.csv"), [HDR] + inputs)
    _w(os.path.join(root, "data", "formulas", f"{mod}.csv"), [FHDR] + formulas)


@pytest.fixture
def root(tmp_path):
    r = str(tmp_path)
    _w(os.path.join(r, "data", "dims.csv"), [["dim", "key", "order", "label_zh", "map"],
                                              ["chip", "A", "1", "甲", ""], ["chip", "B", "2", "乙", ""]])
    put(r, "up", [row("k", 1)], [["kdbl", "", "k*2", "u", ""]])
    put(r, "mid", [row("s", 1)], [["y", "", "up.kdbl + s", "u", ""]])
    put(r, "dn", [row("t", 1)], [["z", "", "mid.y + up.kdbl + t", "u", ""]])
    return r


def both(monkeypatch, mod, root):
    """開快取與關快取各載入、計算一次，結果必須相同；回傳值。"""
    a = load(mod, root)
    a.compute()
    b = uncached(monkeypatch, mod, root)
    b.compute()
    assert tree_state(a, True) == tree_state(b, True)
    return a.values


def test_input_change_same_size_is_seen(root, monkeypatch):
    assert both(monkeypatch, "dn", root)["z"][()] == 6.0
    put(root, "up", [row("k", 5)], [["kdbl", "", "k*2", "u", ""]])       # 檔案大小不變、只改一個字
    assert both(monkeypatch, "dn", root)["z"][()] == 22.0
    put(root, "dn", [row("t", 9)], [["z", "", "mid.y + up.kdbl + t", "u", ""]])
    assert both(monkeypatch, "dn", root)["z"][()] == 30.0
    assert both(monkeypatch, "mid", root)["y"][()] == 11.0


def test_formula_and_dims_change_is_seen(root, monkeypatch):
    both(monkeypatch, "dn", root)
    put(root, "up", [row("k", 1)], [["kdbl", "", "k*3", "u", ""]])
    assert both(monkeypatch, "dn", root)["z"][()] == 8.0
    _w(os.path.join(root, "data", "dims.csv"), [["dim", "key", "order", "label_zh", "map"],
                                                 ["chip", "A", "1", "改", ""], ["chip", "B", "2", "乙", ""]])
    m = load("dn", root)
    assert all(n.dim_labels[("chip", "A")] == "改" for n in nodes(m))


def test_upstream_name_removed_gives_same_error(root, monkeypatch):
    both(monkeypatch, "dn", root)
    put(root, "up", [row("k", 1)], [["ktri", "", "k*2", "u", ""]])       # 下游引用的 up.kdbl 不見了
    msgs = []
    for cached in (True, False):
        with pytest.raises(CalcError) as e:
            load("dn", root) if cached else uncached(monkeypatch, "dn", root)
        msgs.append(str(e.value))
    assert msgs[0] == msgs[1] and "up.kdbl" in msgs[0]
    put(root, "up", [row("k", 1)], [["kdbl", "", "k*2", "u", ""]])       # 改回來：失敗的載入沒有被記住
    assert both(monkeypatch, "dn", root)["z"][()] == 6.0


def test_new_cycle_is_still_reported(root, monkeypatch):
    both(monkeypatch, "dn", root)
    put(root, "up", [row("k", 1)], [["kdbl", "", "k*2 + dn.z", "u", ""]])
    msgs = []
    for cached in (True, False):
        with pytest.raises(CalcError) as e:
            load("dn", root) if cached else uncached(monkeypatch, "dn", root)
        msgs.append(str(e.value))
    assert msgs[0] == msgs[1] and "跨模組循環" in msgs[0]


def test_bridge_files_added_and_removed(root, monkeypatch):
    """沒有登記的模組讀全部橋接檔：橋接檔新增、刪除、改值都要看得到。"""
    assert set(both(monkeypatch, "up", root)) == {"k", "kdbl"}
    bridge = os.path.join(root, "data", "inputs", "_bridge_X.csv")
    _w(bridge, [HDR, row("bx", 7, tag="Derived", source="v1.0 活頁簿 X!A1")])
    assert both(monkeypatch, "dn", root)["up.bx"][()] == 7.0
    _w(bridge, [HDR, row("bx", 8, tag="Derived", source="v1.0 活頁簿 X!A1")])
    assert both(monkeypatch, "dn", root)["up.bx"][()] == 8.0
    os.remove(bridge)
    assert "up.bx" not in both(monkeypatch, "dn", root)


def test_registry_change_is_seen(root, monkeypatch):
    extra = os.path.join(root, "data", "inputs", "more.csv")
    _w(extra, [HDR, row("ev", 3)])
    assert "ev" not in both(monkeypatch, "up", root)
    reg = os.path.join(root, "data", "modules.csv")
    _w(reg, [["module", "bridges", "inputs", "note_zh"], ["up", "", "more", ""]])
    assert both(monkeypatch, "dn", root)["up.ev"][()] == 3.0
    os.remove(extra)                                                   # 登記的檔不存在：兩邊同樣報錯
    msgs = []
    for cached in (True, False):
        with pytest.raises(CalcError) as e:
            load("dn", root) if cached else uncached(monkeypatch, "dn", root)
        msgs.append(str(e.value))
    assert msgs[0] == msgs[1] and "不存在" in msgs[0]
    os.remove(reg)
    assert "ev" not in both(monkeypatch, "up", root)
