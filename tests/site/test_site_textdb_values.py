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
    assert near(wb.get("L1", "D42"), 0.08127, 5e-5)      # Ans6（2026-12-15 rollout 參考輸入合一 ISL＋OSL：0.08115 → 0.08127）
    assert near(wb.get("L1", "D51"), 0.22810, 5e-5)      # Ans6_GPUh（2026-12-15 合一：0.2276 → 0.22810）
    assert near(wb.get("L1", "D50"), 0.9023, 5e-5)       # FullMargin base


def test_m2_ratio_and_verdict(wb):
    assert near(wb.get("L1", "O33"), 0.19469, 5e-5)  # 2026-12-15 合一：0.1956 → 0.19469
    assert "差距 >20%" in str(wb.get("L1", "P33"))
    assert near(wb.get("L1", "O32"), 4.8973, 2e-3)  # 4.884 → 4.8973
    assert near(wb.get("L1", "O39"), 0.07811, 5e-5)  # 0.0783 → 0.07811
    assert near(wb.get("L1", "D68"), 12.8022, 5e-3)  # 12.78 → 12.8022


def test_m3_range_endpoints(wb):
    assert near(wb.get("Alloc", "C192"), 0.0878, 5e-5)
    assert near(wb.get("Alloc", "C194"), 0.10205, 5e-5)  # 0.1022 → 0.10205（區間上緣重產）
    assert wb.get("Alloc", "C179") == 0


def test_audit_zero_after_pages(wb):
    for sh, cell in [("L1", "D42"), ("L1", "O33"), ("Alloc", "C179"), ("Checks", "D91")]:
        wb.get(sh, cell)
    assert wb.audit() == [] or not wb.audit()
