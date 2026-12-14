"""自我檢查：網站（文字資料庫來源）Training 頁的推導鏈，以頁上讀到的輸入照算式重算，與頁上最終值相符（相對誤差 1e-9）。

讀值走 TextDBWorkbook（與網站取值同一路徑；Training 頁 C:V 共 20 個世代×層級欄）。算式取自 data/formulas/training.csv 的算式表。
"""
import csv
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from app.textdb_workbook import TextDBWorkbook  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402

ROW = {r["name"]: int(r["training_row"]) for r in csv.DictReader(open(ROOT / "tests/calc/training_rowmap.csv", encoding="utf-8"))
       if r["kind"] == "data"}


@pytest.fixture(scope="module")
def wb():
    return TextDBWorkbook(baseline=False, label_date="test")


def col(wb, c, name):
    return wb.get("Training", f"{get_column_letter(c)}{ROW[name]}")


def close(a, b):
    return abs(a - b) <= 1e-9 * max(abs(a), abs(b), 1e-300)


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


# (最終列, 重算函式（輸入列名稱依序）)
CHAINS = {
    "final_gpuh": (("pre_side_gpuh", "post_gpuh", "synth_eval_gpuh"), lambda a, b, c: a + b + c),
    "pre_side_gpuh": (("pre_gpuh", "lc_gpuh"), lambda a, b: a + b),
    "post_share_gpuh": (("pre_side_gpuh", "post_gpuh"), lambda a, b: b / (a + b)),
    "infer_share": (("infer_gpuh", "final_gpuh"), lambda a, b: a / b),
    "prog_gpuh": (("final_gpuh", "rd_mult"), lambda a, b: a * b),
    "rd_exp_gpuh": (("prog_gpuh", "final_gpuh"), lambda a, b: a - b),
    "final_cost_econ": (("final_gpuh", "gpu_hr_cost_econ"), lambda a, b: a * b / 1e6),
    "prog_cost_econ": (("prog_gpuh", "gpu_hr_cost_econ"), lambda a, b: a * b / 1e6),
    "final_gw_year_share": (("final_gpuh", "gpus_per_gw"), lambda a, b: a / (b * 8760)),
}


@pytest.mark.parametrize("final", list(CHAINS))
def test_chain(wb, final):
    ins, fn = CHAINS[final]
    n = 0
    for c in range(3, 23):
        vals = [col(wb, c, i) for i in ins]
        want = col(wb, c, final)
        if not (all(num(v) for v in vals) and num(want)):
            continue                      # 「SLO 不可達」等文字格不算
        n += 1
        assert close(fn(*vals), want), (final, get_column_letter(c), vals, want)
    assert n >= 10, (final, n)
