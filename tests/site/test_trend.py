"""首頁趨勢帶的資料檢查（trend/、site/trend_*.py、site/check_trend.py）。

1. site/ 的三個共用程式是 company-models `tools/trend_charts/` 的副本，**權威版在那裡**：內容被改動時本測試失敗。
   要改請改 company-models，再原樣複製過來並更新下列雜湊（同時在 CHANGELOG 記一筆）。
2. 現行趨勢活頁簿通過 check_trend（0 ERROR）。
3. 現行趨勢活頁簿逐點對回現行基準活頁簿（trend/build_trend.py --verify，結束碼 0）；基準升版而沒重產時本測試失敗。
4. 種子檔每一列都有來源；趨勢活頁簿不含公式。
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import subprocess
import sys
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "site"))

# 權威版：repo YinchenChang/company-models tools/trend_charts/（2026-12-03，分支 trend-charts-core，commit 62b10f6）
SHARED_SHA256 = {
    "trend_svg.py": "869a7ff8f468bc50d04e2db0732773f98e9fb9be53283676e9e99200f07df989",
    "trend_xlsx.py": "24605f085b95e030eba9de3ce2ab48d566579761b605844a6eacc3aa2b429a3b",
    "check_trend.py": "445b6c1d9db79e2396347fda0bf1c0f78c145fb0ca4b5b3084a2d5718ddb465d",
}


def _current() -> Path:
    return ROOT / "trend" / (ROOT / "trend" / "CURRENT").read_text(encoding="utf-8").strip()


def test_shared_files_are_untouched_copies():
    for name, sha in SHARED_SHA256.items():
        got = hashlib.sha256((ROOT / "site" / name).read_bytes()).hexdigest()
        assert got == sha, f"site/{name} 與記錄的雜湊不同：這是 company-models tools/trend_charts/{name} 的副本，不得在本 repo 修改"


def test_trend_workbook_passes_check_trend():
    import check_trend
    path = _current()
    assert path.exists() and path.name.startswith(tuple("0123456789")) and "_Tokenomics_Trend_v" in path.name
    base = (ROOT / "model" / "CURRENT").read_text(encoding="utf-8").strip()
    assert f"_Trend_{base.rsplit('_', 1)[1][:-5]}-t" in path.name           # 檔名帶現行基準版號
    res = check_trend.check(str(path), dt.date.today())
    assert res["errors"] == [], res["errors"]


def test_trend_workbook_verifies_against_base():
    r = subprocess.run([sys.executable, str(ROOT / "trend" / "build_trend.py"), "--verify"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "ERROR 0" in r.stdout


def test_seed_rows_have_sources_and_workbook_has_no_formulas():
    with open(ROOT / "trend" / "seed_actuals.csv", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    assert rows and all(r["來源"].strip() and r["標記"].strip() and r["性質"].strip() for r in rows)
    wb = openpyxl.load_workbook(_current())                               # 不帶 data_only：公式會以 '=' 開頭的字串出現
    assert wb.sheetnames == ["README", "Trend_Charts", "Trend"] and not list(wb.defined_names)
    for ws in wb.worksheets:
        for row in ws.iter_rows(values_only=True):
            assert not any(isinstance(v, str) and v.startswith("=") for v in row), ws.title
