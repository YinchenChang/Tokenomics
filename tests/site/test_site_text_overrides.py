"""網站讀法欄固定文字更正表（data/site/text_overrides.csv；2026-12-15）：textdb 現行模式套用、baseline 與 xlsx 不套用。"""
import csv
import sys
from pathlib import Path

import openpyxl
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from app.textdb_workbook import TextDBWorkbook  # noqa: E402
from app.workbook import Workbook  # noqa: E402

TABLE = ROOT / "data" / "site" / "text_overrides.csv"


def rows():
    with open(TABLE, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_table_original_text_verbatim_in_workbook():
    wb = Workbook()
    for r in rows():
        assert wb.get(r["sheet"], r["cell"]) == r["original_text"], r["cell"]
        assert r["new_text"].endswith("（2026-12-15 依現值更新）"), r["cell"]
        assert r["reason"] and r["basis"]


def test_live_applies_baseline_and_xlsx_do_not():
    live = TextDBWorkbook(label_date="t")
    base = TextDBWorkbook(baseline=True, label_date="t")
    x = Workbook()
    for r in rows():
        assert live.get(r["sheet"], r["cell"]) == r["new_text"]
        assert base.get(r["sheet"], r["cell"]) == r["original_text"]
        assert x.get(r["sheet"], r["cell"]) == r["original_text"]
    assert live.text_overrides_applied == {(r["sheet"], r["cell"]) for r in rows()}


def test_stale_original_fails_loudly(tmp_path, monkeypatch):
    live = TextDBWorkbook(label_date="t")
    r = rows()[0]
    live._text_over[(r["sheet"], r["cell"])] = dict(r, original_text="不是這句")
    live._memo.pop((r["sheet"], r["cell"]), None)
    with pytest.raises(RuntimeError):
        live.get(r["sheet"], r["cell"])
