"""計算器 v0.2 A 段的單元測試：選用欄、標記解析、sum_over（規格 v0.2 第 3.1、3.3、4.3 節）。"""
import csv
import os

import pytest

from calc import CalcError, load
from calc.model import parse_tag

HDR = ["name", "chip", "tier", "value", "unit", "tag", "low", "high", "source", "date", "note_zh"]
DIMS = [["dim", "key", "order", "label_zh"],
        ["chip", "A", "1", ""], ["chip", "B", "2", ""],
        ["tier", "X", "1", ""], ["tier", "Y", "2", ""], ["tier", "Z", "3", ""]]


def _w(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)


def setup(tmp_path, mods, hdr=None):
    root = str(tmp_path)
    _w(os.path.join(root, "data", "dims.csv"), DIMS)
    for mod, (inputs, formulas) in mods.items():
        _w(os.path.join(root, "data", "inputs", f"{mod}.csv"), [hdr or HDR] + inputs)
        _w(os.path.join(root, "data", "formulas", f"{mod}.csv"),
           [["name", "dims", "expr", "unit", "note_zh"]] + formulas)
    return root


def row(name, v, chip="", tier="", tag="Verified", low="", high=""):
    return [name, chip, tier, str(v), "u", tag, low, high, "測試", "", ""]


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
    root = setup(tmp_path, {"m": ([row("a", 2) + ["第二來源", "甲", "說明"]], [["x", "", "a*2", "u", ""]])}, hdr)
    m = load("m", root)
    assert m.inputs["a"]["dims"] == ()
    assert m.compute()["x"][()] == 4


def test_transitional_and_slash_range_warnings(tmp_path):
    inputs = [row("a", 1, tag="待證據"), row("b", 1, tag="—"),
              row("c", 1, tag="Derived／Assumed"), row("d", 1, tag="Derived／Assumed", low="0", high="2"),
              row("e", 1, tag="Analogy（GB300）")]
    root = setup(tmp_path, {"m": (inputs, [["x", "", "a+b+c+d+e", "u", ""]])})
    m = load("m", root)
    w = "\n".join(m.warnings)
    assert "a tag 為過渡值" in w and "b tag 為過渡值" in w
    assert "c 為 Derived／Assumed 但缺 low/high" in w
    assert "d 為" not in w
    assert "e 為 Analogy（GB300） 但缺 low/high" in w


def test_bad_tag_is_error(tmp_path):
    root = setup(tmp_path, {"m": ([row("a", 1, tag="Derived／Guess")], [["x", "", "a", "u", ""]])})
    with pytest.raises(CalcError) as e:
        load("m", root)
    assert "Guess" in str(e.value)




GRID = [row("g", 1, "A", "X"), row("g", 2, "A", "Y"), row("g", 3, "A", "Z"),
        row("g", 10, "B", "X"), row("g", 20, "B", "Y"), row("g", 30, "B", "Z"), row("w", 2, tier="X"),
        row("w", 0, tier="Y"), row("w", 1, tier="Z")]


def test_sum_over_one_and_two_dims(tmp_path):
    root = setup(tmp_path, {"m": (GRID, [
        ["by_chip", "chip", "sum_over(g, tier)", "u", ""],
        ["total", "", "sum_over(g, chip, tier)", "u", ""],
        ["weighted", "chip", "sum_over(g * w, tier) / sum_over(w, tier)", "u", "加權平均"],
        ["share", "chip,tier", "g / sum_over(g, tier)", "u", "外層維度仍可用"]])})
    v = load("m", root).compute()
    assert v["by_chip"] == {("A",): 6.0, ("B",): 60.0}
    assert v["total"][()] == 66.0
    assert v["weighted"][("B",)] == (10 * 2 + 30 * 1) / 3
    assert v["share"][("A", "Z")] == 0.5


def test_sum_over_result_dims_checked(tmp_path):
    root = setup(tmp_path, {"m": (GRID, [["x", "chip,tier", "sum_over(g, tier)", "u", ""],
                                          ["y", "", "sum_over(g, tier)", "u", ""]])})
    with pytest.raises(CalcError) as e:
        load("m", root)
    msg = str(e.value)
    assert "m.csv:3" in msg and "維度不符" in msg  # y 少宣告 chip
    assert "m.csv:2" not in msg                    # x 多宣告 tier 允許（規格 5.2 第 5 條）


def test_sum_over_dim_not_in_x(tmp_path):
    root = setup(tmp_path, {"m": (GRID, [["x", "", "sum_over(w, chip)", "u", ""]])})
    with pytest.raises(CalcError) as e:
        load("m", root)
    assert "m.csv:2" in str(e.value) and "被加總的維度" in str(e.value)


@pytest.mark.parametrize("bad", ["sum_over(g)", "sum_over(g, 1)", "sum_over(g, w)", "sum_over(g, tier, tier)"])
def test_sum_over_syntax(tmp_path, bad):
    root = setup(tmp_path, {"m": (GRID, [["x", "chip", bad, "u", ""]])})
    with pytest.raises(CalcError):
        load("m", root)


def test_sum_over_text_cell_names_cell(tmp_path):
    root = setup(tmp_path, {"m": (GRID, [["t", "chip,tier", 'where(g == 20, "不可達", g)', "", ""],
                                          ["x", "chip", "sum_over(t, tier)", "u", ""]])})
    with pytest.raises(CalcError) as e:
        load("m", root).compute()
    msg = str(e.value)
    assert "m.csv:3" in msg and "tier=Y" in msg and "B" in msg and "不可達" in msg
