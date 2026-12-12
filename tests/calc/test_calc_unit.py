"""計算器單元測試（不依賴活頁簿）。"""
import csv
import os
import subprocess
import sys

import pytest

from calc import CalcError, load, parse
from calc.expr import evaluate

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

DIMS = [["dim", "key", "order", "label_zh"],
        ["chip", "A", "1", "甲"], ["chip", "B", "2", "乙"],
        ["tier", "X", "1", "低"], ["tier", "Y", "2", "高"]]
IN_HDR = ["name", "chip", "tier", "value", "unit", "tag", "low", "high", "source", "date", "note_zh"]


def _w(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)


def make(tmp_path, inputs, formulas, bridge=None):
    root = str(tmp_path)
    _w(os.path.join(root, "data", "dims.csv"), DIMS)
    _w(os.path.join(root, "data", "inputs", "m.csv"), [IN_HDR] + inputs)
    if bridge is not None:
        _w(os.path.join(root, "data", "inputs", "_bridge_Up.csv"), [IN_HDR] + bridge)
    _w(os.path.join(root, "data", "formulas", "m.csv"),
       [["name", "dims", "expr", "unit", "note_zh"]] + formulas)
    return root


def inp(name, value, chip="", tier="", tag="Verified", low="", high=""):
    return [name, chip, tier, str(value), "u", tag, low, high, "測試", "2026", ""]


BASE = [inp("a", 2, chip="A"), inp("a", 3, chip="B"),
        inp("b", 10, tier="X"), inp("b", 100, tier="Y"), inp("s", 0.5)]


def ev(text, env=None, coords=None):
    env = env or {}
    return evaluate(parse(text, ["chip"]), lambda n, sel, c: env[n], coords or {})


# ---------------------------------------------------------------- 語法
def test_precedence_and_power():
    assert ev("1+2*3") == 7
    assert ev("(1+2)*3") == 9
    assert ev("2^3^2") == 512          # 右結合
    assert ev("-2^2") == -4            # 次方先於負號（與 Excel 不同，規格 4.2）
    assert ev("10/4-1") == 1.5


def test_functions():
    assert ev("min(3, 1, 2)") == 1
    assert ev("max(3, 1, 2)") == 3
    assert ev("ceil(1.2)") == 2
    assert ev("floor(1.8)") == 1
    assert ev("sqrt(9)") == 3
    assert ev('concat("x", "y")') == "xy"
    assert ev("isnum(1)") is True
    assert ev('isnum("t")') is False
    assert ev("and(1 < 2, 2 < 3)") is True
    assert ev("or(1 > 2, 2 > 3)") is False
    assert ev("not(1 > 2)") is True


def test_where_is_lazy():
    # 未選到的分支即使會除以 0 也不求值
    assert ev("where(1 > 0, 5, 1/0)") == 5
    with pytest.raises(CalcError):
        ev("where(1 < 0, 5, 1/0)")


def test_compare_text_and_numbers():
    assert ev('"a" == "a"') is True
    assert ev('1 == "a"') is False
    with pytest.raises(CalcError):
        ev('1 < "a"')


def test_dim_variable():
    assert ev('chip == "A"', coords={"chip": "A"}) is True


@pytest.mark.parametrize("bad", ["INDEX(a,1)", "VLOOKUP(a)", "A1+1", "a +", "1 < 2 < 3", "sum(a)"])
def test_rejects_non_spec_syntax(bad):
    with pytest.raises(CalcError):
        ev(bad, env={"a": 1.0, "A1": 1.0})


# ---------------------------------------------------------------- 模組
def test_broadcast_and_selection(tmp_path):
    root = make(tmp_path, BASE, [
        ["c", "chip,tier", "a*b + s", "u", ""],
        ["d", "chip,tier", "c / c[chip=B]", "u", ""],
        ["e", "chip", 'where(chip == "A", 1, 0)', "u", ""],
    ])
    m = load("m", root)
    v = m.compute()
    assert v["c"][("A", "X")] == 20.5
    assert v["c"][("B", "Y")] == 300.5
    assert v["d"][("B", "X")] == 1.0
    assert v["d"][("A", "Y")] == 200.5 / 300.5
    assert v["e"] == {("A",): 1.0, ("B",): 0.0}
    m.write_results()
    with open(os.path.join(root, "data", "results", "m.csv"), encoding="utf-8") as f:
        rows = list(csv.reader(f))
    assert rows[0] == ["name", "chip", "tier", "value", "unit"]
    assert len(rows) == 1 + 4 + 4 + 2


def test_order_independent_of_rows(tmp_path):
    root = make(tmp_path, BASE, [["y", "", "x*2", "u", ""], ["x", "", "s+1", "u", ""]])
    assert load("m", root).compute()["y"][()] == 3.0


def test_cycle_reports_rows(tmp_path):
    root = make(tmp_path, BASE, [["x", "", "y+1", "u", ""], ["y", "", "x+1", "u", ""]])
    with pytest.raises(CalcError) as e:
        load("m", root)
    msg = str(e.value)
    assert "循環相依" in msg and "m.csv:2" in msg and "m.csv:3" in msg


def test_undefined_name_reports_row(tmp_path):
    root = make(tmp_path, BASE, [["x", "", "s+1", "u", ""], ["y", "", "nope*2", "u", ""]])
    with pytest.raises(CalcError) as e:
        load("m", root)
    assert "未定義的名稱 nope" in str(e.value) and "m.csv:3" in str(e.value)


def test_dim_mismatch_reports_row(tmp_path):
    root = make(tmp_path, BASE, [["x", "chip", "a*b", "u", ""]])
    with pytest.raises(CalcError) as e:
        load("m", root)
    assert "維度不符" in str(e.value) and "m.csv:2" in str(e.value)


def test_bad_selection(tmp_path):
    root = make(tmp_path, BASE, [["x", "", "a[tier=X]", "u", ""]])
    with pytest.raises(CalcError):
        load("m", root)


def test_missing_input_cell(tmp_path):
    root = make(tmp_path, BASE[:1] + BASE[2:], [["x", "", "s", "u", ""]])
    with pytest.raises(CalcError) as e:
        load("m", root)
    assert "缺格" in str(e.value)


def test_duplicate_and_unit_conflict(tmp_path):
    with pytest.raises(CalcError):
        load("m", make(tmp_path, BASE + [inp("s", 1)], [["x", "", "s", "u", ""]]))


def test_division_by_zero_names_cell(tmp_path):
    root = make(tmp_path, BASE + [inp("z", 0)], [["x", "chip", "a/z", "u", ""]])
    m = load("m", root)
    with pytest.raises(CalcError) as e:
        m.compute()
    assert "m.csv:2" in str(e.value) and "除以 0" in str(e.value)


def test_bridge_rules(tmp_path):
    good = ["up", "", "", "1", "u", "Derived", "", "", "v22.6 活頁簿 Up!C5", "", ""]
    root = make(tmp_path, BASE, [["x", "", "up+s", "u", ""]], bridge=[good])
    assert load("m", root).compute()["x"][()] == 1.5
    bad = ["up", "", "", "1", "u", "Verified", "", "", "某處", "", ""]
    root2 = make(tmp_path / "b", BASE, [["x", "", "up", "u", ""]], bridge=[bad])
    with pytest.raises(CalcError) as e:
        load("m", root2)
    assert "Derived" in str(e.value)


def test_range_tags_warn(tmp_path):
    root = make(tmp_path, BASE + [inp("q", 1, tag="Assumed"), inp("r", 1, tag="")],
                [["x", "", "q+r", "u", ""]])
    m = load("m", root)
    assert any("缺 low/high" in w for w in m.warnings)
    assert any("tag 空白" in w for w in m.warnings)


def test_cli_build(tmp_path):
    root = make(tmp_path, BASE, [["x", "", "s*2", "u", ""]])
    r = subprocess.run([sys.executable, "-m", "calc", "build", "m", "--root", root],
                       cwd=REPO, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert os.path.exists(os.path.join(root, "data", "results", "m.csv"))
