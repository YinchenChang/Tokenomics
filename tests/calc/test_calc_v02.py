"""計算器 v0.2 新功能的單元測試（規格 v0.2 第 3.1、3.3、5.3、7.4、4.6 節）。"""
import csv
import os

import pytest

from calc import CalcError, load
from calc.model import parse_tag

HDR = ["name", "chip", "value", "unit", "tag", "low", "high", "source", "date", "note_zh"]


def _w(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)


def setup(tmp_path, dims=None, mods=None, modules=None):
    root = str(tmp_path)
    _w(os.path.join(root, "data", "dims.csv"), dims or [
        ["dim", "key", "order", "label_zh", "map"],
        ["chip", "A", "1", "", ""], ["chip", "B", "2", "", ""],
        ["pt", "p1", "1", "", "chip=A"], ["pt", "p2", "2", "", "chip=B"], ["pt", "p3", "3", "", ""]])
    for mod, (inputs, formulas, hdr) in (mods or {}).items():
        _w(os.path.join(root, "data", "inputs", f"{mod}.csv"), [hdr or HDR] + inputs)
        _w(os.path.join(root, "data", "formulas", f"{mod}.csv"),
           [["name", "dims", "expr", "unit", "note_zh"]] + formulas)
    if modules:
        _w(os.path.join(root, "data", "modules.csv"), [["module", "bridges", "inputs", "note_zh"]] + modules)
    return root


def row(name, v, chip="", tag="Verified", low="", high=""):
    return [name, chip, str(v), "u", tag, low, high, "測試", "", ""]


@pytest.mark.parametrize("text,prim,err,trans", [
    ("Verified", ["Verified"], False, False),
    ("Interested-party（NVIDIA）", ["Interested-party"], False, False),
    ("Interested-party(SemiAnalysis)", ["Interested-party"], False, False),
    ("Derived／Assumed", ["Derived", "Assumed"], False, False),
    ("Derived／Assumed（區間待補）", ["Derived", "Assumed"], False, False),
    ("待證據", [], False, True), ("—", [], False, True), ("", [], False, False),
    ("Guess", [], True, False), ("Derived／Guess", [], True, False),
    ("Verified／Derived／Assumed", [], True, False)])
def test_parse_tag(text, prim, err, trans):
    p, e, t = parse_tag(text)
    assert p == prim and bool(e) == err and t == trans


def test_optional_columns_are_not_dims(tmp_path):
    hdr = HDR + ["source2", "label_zh", "tag_note"]
    root = setup(tmp_path, mods={"m": ([row("a", 2) + ["第二來源", "甲", "說明"]], [["x", "", "a*2", "u", ""]], hdr)})
    m = load("m", root)
    assert m.inputs["a"]["dims"] == ()
    assert m.compute()["x"][()] == 4


def test_transitional_and_slash_range_warnings(tmp_path):
    inputs = [row("a", 1, tag="待證據"), row("b", 1, tag="—"),
              row("c", 1, tag="Derived／Assumed"), row("d", 1, tag="Derived／Assumed", low="0", high="2"),
              row("e", 1, tag="Analogy（GB300）")]
    root = setup(tmp_path, mods={"m": (inputs, [["x", "", "a+b+c+d+e", "u", ""]], None)})
    m = load("m", root)
    w = "\n".join(m.warnings)
    assert "a tag 為過渡值" in w and "b tag 為過渡值" in w
    assert "c 為 Derived／Assumed 但缺 low/high" in w
    assert "d 為" not in w
    assert "e 為 Analogy（GB300） 但缺 low/high" in w


def test_bad_tag_is_error(tmp_path):
    root = setup(tmp_path, mods={"m": ([row("a", 1, tag="Derived／Guess")], [["x", "", "a", "u", ""]], None)})
    with pytest.raises(CalcError) as e:
        load("m", root)
    assert "Guess" in str(e.value)


def test_cross_module_reference_and_mapping(tmp_path):
    up = ([row("k", 10, chip="A"), row("k", 20, chip="B")], [["k_dbl", "chip", "k*2", "u", ""]], None)
    dn = ([row("s", 1)],
          [["y", "pt", "where(pt == \"p3\", s, up.k_dbl)", "u", ""],   # p1→A、p2→B；p3 無對應但不被算到
           ["z", "chip", "up.k_dbl[chip=A] + up.k", "u", ""],
           ["w", "pt", "where(pt == \"p3\", \"無\", chip)", "", ""]], None)  # 對應過去的維度變數
    root = setup(tmp_path, mods={"up": up, "dn": dn})
    v = load("dn", root).compute()
    assert v["y"] == {("p1",): 20.0, ("p2",): 40.0, ("p3",): 1.0}
    assert v["z"] == {("A",): 30.0, ("B",): 40.0}
    assert v["w"][("p2",)] == "B"


def test_unmapped_key_is_runtime_error(tmp_path):
    up = ([row("k", 10, chip="A"), row("k", 20, chip="B")], [["k_dbl", "chip", "k*2", "u", ""]], None)
    dn = ([row("s", 1)], [["y", "pt", "up.k", "u", ""]], None)
    root = setup(tmp_path, mods={"up": up, "dn": dn})
    with pytest.raises(CalcError) as e:
        load("dn", root).compute()
    assert "p3" in str(e.value) and "chip" in str(e.value)


def test_cross_module_undefined_and_cycle(tmp_path):
    a = ([row("s", 1)], [["x", "", "b.y", "u", ""]], None)
    b = ([row("s", 1)], [["y", "", "a.x", "u", ""]], None)
    c = ([row("s", 1)], [["x", "", "a.nope", "u", ""]], None)
    root = setup(tmp_path, mods={"a": a, "b": b, "c": c})
    with pytest.raises(CalcError) as e:
        load("a", root)
    assert "跨模組循環" in str(e.value)
    with pytest.raises(CalcError) as e:
        load("c", root)
    assert "未定義的名稱 a.nope" in str(e.value)


def test_formula_reuse_resolves_locally(tmp_path):
    up = ([row("k", 10, chip="A"), row("k", 20, chip="B"), row("s", 3)],
          [["t", "chip", "k * s + 1", "u", ""]], None)
    dn = ([row("s", 100), row("kk", 5)],
          [["k", "pt", "kk", "u", ""], ["t", "pt", "@up.t", "u", "沿用"]], None)
    root = setup(tmp_path, mods={"up": up, "dn": dn})
    m = load("dn", root)
    assert m.formulas["t"]["reused_from"] == "up.t"
    assert m.formulas["t"]["expr"] == "k * s + 1"
    assert m.compute()["t"][("p1",)] == 501.0


def test_modules_registry_bridges_and_extra_inputs(tmp_path):
    root = setup(tmp_path, mods={"m": ([row("s", 1)], [["x", "", "s + ev", "u", ""]], None)},
                 modules=[["m", "", "evx", ""]])
    _w(os.path.join(root, "data", "inputs", "evx.csv"), [HDR, row("ev", 2)])
    _w(os.path.join(root, "data", "inputs", "_bridge_Up.csv"),
       [HDR, ["s", "", "9", "u", "Verified", "", "", "x", "", ""]])  # 不合橋接規則；未登記就不讀
    assert load("m", root).compute()["x"][()] == 3


def test_overrides(tmp_path):
    root = setup(tmp_path, mods={"m": ([row("s", 1)], [["x", "", "s*2", "u", ""], ["y", "", "x+1", "u", ""]], None)})
    m = load("m", root)
    assert m.compute(overrides={"x": {(): 10.0}})["y"][()] == 11
    assert m.compute(overrides={"s": {(): 5.0}})["y"][()] == 11
