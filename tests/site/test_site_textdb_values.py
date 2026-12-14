"""輪 3：L1 推算格、比值與判讀、區間端點改讀文字資料庫，且沒有未重算的沿用格（audit 為 0）。"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from app.textdb_workbook import TextDBWorkbook  # noqa: E402


@pytest.fixture(scope="module")
def wb():
    w = TextDBWorkbook(baseline=False, label_date="test")
    return w


def near(a, b, tol):
    return abs(a - b) <= tol


def test_m1_l1_values(wb):
    assert near(wb.get("L1", "D42"), 0.08115, 5e-5)      # Ans6
    assert near(wb.get("L1", "D51"), 0.2276, 5e-5)       # Ans6_GPUh
    assert near(wb.get("L1", "D50"), 0.9023, 5e-5)       # FullMargin base


def test_m2_ratio_and_verdict(wb):
    assert near(wb.get("L1", "O33"), 0.1956, 5e-5)
    assert "差距 >20%" in str(wb.get("L1", "P33"))
    assert near(wb.get("L1", "O32"), 4.884, 2e-3)
    assert near(wb.get("L1", "O39"), 0.0783, 5e-5)
    assert near(wb.get("L1", "D68"), 12.78, 5e-3)


def test_m3_range_endpoints(wb):
    assert near(wb.get("Alloc", "C192"), 0.0878, 5e-5)
    assert near(wb.get("Alloc", "C194"), 0.1022, 5e-5)
    assert wb.get("Alloc", "C179") == 0


def test_audit_zero_after_pages(wb):
    for sh, cell in [("L1", "D42"), ("L1", "O33"), ("Alloc", "C179"), ("Checks", "D91")]:
        wb.get(sh, cell)
    assert wb.audit() == [] or not wb.audit()
