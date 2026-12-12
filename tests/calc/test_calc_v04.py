"""計算器 v0.4 的單元測試：ln、exp、min_over、max_over、prod_over（規格 v0.4 第 4.3 節）。"""
import math

import pytest

from calc import CalcError, load
from tests.calc.test_calc_v02_a import row, setup

GRID = [row("g", v, chip=c, tier=t) for (c, t), v in
        {("A", "X"): 1, ("A", "Y"): 2, ("A", "Z"): 3, ("B", "X"): 10, ("B", "Y"): 20, ("B", "Z"): 30}.items()] + \
       [row("w", v, tier=t) for t, v in {"X": 0.5, "Y": 0.3, "Z": 0.2}.items()] + [row("p", 2.5), row("z", 0)]


def test_ln_exp(tmp_path):
    root = setup(tmp_path, {"m": (GRID, [
        ["a", "", "ln(p)", "u", ""],
        ["b", "", "exp(p)", "u", ""],
        ["c", "", "exp(ln(p))", "u", ""],
        ["d", "tier", "exp(sum_over(ln(g), chip) / 2)", "u", "幾何平均"],
        ["e", "", "exp(z)", "u", ""]])})
    v = load("m", root).compute()
    assert v["a"][()] == math.log(2.5) and v["b"][()] == math.exp(2.5)
    assert v["c"][()] == pytest.approx(2.5, rel=1e-15)
    assert v["d"][("Y",)] == pytest.approx(math.sqrt(2 * 20), rel=1e-15)
    assert v["e"][()] == 1.0


@pytest.mark.parametrize("expr,msg", [("ln(z)", "ln 的引數須大於 0"), ("ln(0 - p)", "ln 的引數須大於 0"),
                                      ("exp(p * 1000)", "exp 溢位"), ('ln("a")', "需要數值")])
def test_ln_exp_errors_name_cell(tmp_path, expr, msg):
    root = setup(tmp_path, {"m": (GRID, [["x", "", expr, "u", ""]])})
    with pytest.raises(CalcError) as e:
        load("m", root).compute()
    assert "m.csv:2" in str(e.value) and msg in str(e.value)


@pytest.mark.parametrize("bad", ["ln()", "ln(p, p)", "exp()", "exp(p, p)"])
def test_ln_exp_arity(tmp_path, bad):
    root = setup(tmp_path, {"m": (GRID, [["x", "", bad, "u", ""]])})
    with pytest.raises(CalcError) as e:
        load("m", root)
    assert "參數數目不對" in str(e.value)


def test_over_one_and_two_dims(tmp_path):
    root = setup(tmp_path, {"m": (GRID, [
        ["mn_chip", "chip", "min_over(g, tier)", "u", ""],
        ["mx_chip", "chip", "max_over(g, tier)", "u", ""],
        ["pr_chip", "chip", "prod_over(g, tier)", "u", ""],
        ["mn", "", "min_over(g, chip, tier)", "u", ""],
        ["mx", "", "max_over(g, chip, tier)", "u", ""],
        ["pr", "", "prod_over(g, chip, tier)", "u", ""],
        ["mn_expr", "chip", "min_over(g * w, tier)", "u", "x 可以是算式"],
        ["rel", "chip,tier", "g / max_over(g, tier)", "u", "外層維度仍可用"],
        ["sel", "", "max_over(g[chip=B], tier)", "u", "x 內可指定其他維度"],
        ["cnt", "chip", "sum_over(where(g < 15, 1, 0), tier)", "u", "計數"]])})
    v = load("m", root).compute()
    assert v["mn_chip"] == {("A",): 1.0, ("B",): 10.0} and v["mx_chip"] == {("A",): 3.0, ("B",): 30.0}
    assert v["pr_chip"] == {("A",): 6.0, ("B",): 6000.0}
    assert v["mn"][()] == 1.0 and v["mx"][()] == 30.0 and v["pr"][()] == 36000.0
    assert v["mn_expr"][("A",)] == pytest.approx(0.5) and v["mn_expr"][("B",)] == pytest.approx(5.0)
    assert v["rel"][("B", "X")] == pytest.approx(1 / 3)
    assert v["sel"][()] == 30.0
    assert v["cnt"] == {("A",): 3.0, ("B",): 1.0}


def test_over_matches_listed_terms_exactly(tmp_path):
    """沿維度彙總與「明列每一項」的寫法逐位元相同（段 2D-1 以此把段 2C 展開的算式改寫回一行）。"""
    root = setup(tmp_path, {"m": (GRID, [
        ["s1", "chip", "sum_over(g * w, tier)", "u", ""],
        ["s2", "chip", "g[tier=X] * w[tier=X] + g[tier=Y] * w[tier=Y] + g[tier=Z] * w[tier=Z]", "u", ""],
        ["m1", "chip", "min_over(g * w, tier)", "u", ""],
        ["m2", "chip", "min(g[tier=X] * w[tier=X], g[tier=Y] * w[tier=Y], g[tier=Z] * w[tier=Z])", "u", ""]])})
    v = load("m", root).compute()
    assert v["s1"] == v["s2"] and v["m1"] == v["m2"]


@pytest.mark.parametrize("fn", ["min_over", "max_over", "prod_over"])
def test_over_result_dims_checked(tmp_path, fn):
    root = setup(tmp_path, {"m": (GRID, [["x", "chip,tier", f"{fn}(g, tier)", "u", ""],
                                          ["y", "", f"{fn}(g, tier)", "u", ""]])})
    with pytest.raises(CalcError) as e:
        load("m", root)
    assert "m.csv:3" in str(e.value) and "維度不符" in str(e.value) and "m.csv:2" not in str(e.value)


@pytest.mark.parametrize("fn", ["min_over", "max_over", "prod_over"])
def test_over_dim_not_in_x(tmp_path, fn):
    root = setup(tmp_path, {"m": (GRID, [["x", "", f"{fn}(w, chip)", "u", ""]])})
    with pytest.raises(CalcError) as e:
        load("m", root)
    assert "m.csv:2" in str(e.value) and "不在 x 的維度" in str(e.value)


@pytest.mark.parametrize("fn", ["min_over", "max_over", "prod_over"])
@pytest.mark.parametrize("args", ["g", "g, 1", "g, w", "g, tier, tier"])
def test_over_syntax(tmp_path, fn, args):
    root = setup(tmp_path, {"m": (GRID, [["x", "", f"{fn}({args})", "u", ""]])})
    with pytest.raises(CalcError):
        load("m", root)


@pytest.mark.parametrize("fn", ["min_over", "max_over", "prod_over"])
def test_over_text_cell_names_cell(tmp_path, fn):
    root = setup(tmp_path, {"m": (GRID, [["t", "chip,tier", 'where(g > 15, "SLO 不可達", g)', "u", ""],
                                          ["x", "chip", f"{fn}(t, tier)", "u", ""]])})
    with pytest.raises(CalcError) as e:
        load("m", root).compute()
    assert "m.csv:3" in str(e.value) and "tier=Y" in str(e.value) and "不是數值" in str(e.value)
