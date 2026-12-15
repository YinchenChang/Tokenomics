"""首頁趨勢帶的資料檢查（trend/、site/trend_*.py、site/check_trend.py）。

1. site/ 的三個共用程式是 company-models `tools/trend_charts/` 的副本，**權威版在那裡**：內容被改動時本測試失敗。
   要改請改 company-models，再原樣複製過來並更新下列雜湊（同時在 CHANGELOG 記一筆）。
2. 現行趨勢活頁簿通過 check_trend（0 ERROR）。
3. 現行趨勢活頁簿逐點對回現行基準活頁簿（trend/build_trend.py --verify，結束碼 0）；基準升版而沒重產時本測試失敗。
4. 種子檔每一列都有來源；趨勢活頁簿不含公式。
5. v1.1：每張圖有摘要（≤120 字、不含儲存格位址）；T3 的每一點可由 trend/data/ 的週資料重算（本檔另寫一次算法），
   圖說含授權要求的出處文字；trend/data/ 的每一列都有來源網址、讀取日與來源等級；trend/ 只留現行一份趨勢活頁簿。
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import re
import subprocess
import sys
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "site"))

# 權威版：repo YinchenChang/company-models tools/trend_charts/（v2.0，2026-12-15，五圖五表；分支 claude/project-thread-5xfdjl）
SHARED_SHA256 = {
    "trend_svg.py": "72603ce0c113e999df19e6ef2e8ea1d172fc3c07c03f270aea4f6fb77d46992e",
    "trend_xlsx.py": "e97c9f291cafc8d75280e0c58175b4274432a518f185242bdef6c80885992957",
    "check_trend.py": "4641b8909566bc8c3848a9e0df13657b3b5c8dacd2936680167392713f2daef0",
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
    assert wb.sheetnames == ["README", "Trend_Charts", "Trend", "Trend_Tables", "Trend_TableRows", "Trend_TableCells"] and not list(wb.defined_names)   # v2.0：另有五張表與逐格算式
    for ws in wb.worksheets:
        for row in ws.iter_rows(values_only=True):
            assert not any(isinstance(v, str) and v.startswith("=") for v in row), ws.title


def _load():
    wb = openpyxl.load_workbook(_current(), data_only=True)
    def rows(name):
        it = wb[name].iter_rows(values_only=True)
        head = list(next(it))
        return [dict(zip(head, r)) for r in it if r[0]]
    return rows("Trend_Charts"), rows("Trend")


def test_every_chart_has_a_short_plain_summary():
    charts, _ = _load()
    for c in charts:
        text = str(c["摘要"] or "")
        assert 0 < len(text) <= 120, (c["圖號"], len(text))
        assert not re.search(r"[A-Za-z_]+![A-Z]+\d+|第 \d+ 列|SRC_|L1_|IF_|B4_|Cap_In|PxQ", text), (c["圖號"], text)     # 摘要不放儲存格位址與名稱
        assert str(c["圖說"] or "").strip()


def test_t3_points_recompute_from_weekly_csv():
    """T3：月平均＝該月各週（週一日期歸月）provider_median_price 的平均；3MA＝當月與前兩個月月平均的平均。"""
    weekly = {}
    with open(ROOT / "trend" / "data" / "getdeploying_gpu_weekly_ondemand.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            assert dt.date.fromisoformat(r["date"]).weekday() == 0 and r["billing_type"] == "ON_DEMAND"
            weekly.setdefault(r["gpu_slug"], {}).setdefault(r["date"][:7], []).append(float(r["provider_median_price"]))
    charts, pts = _load()
    t3 = next(c for c in charts if c["圖號"] == "T3")
    assert "GetDeploying, GPU rental price history, https://getdeploying.com/gpus, CC BY 4.0" in t3["圖說"]
    assert "2026-07-30 以前每週只有週一一次擷取" in t3["圖說"] and "不是成交價" in t3["圖說"]
    ref = [p for p in pts if p["圖號"] == "T3" and p["性質"] == "參照"]
    assert len(ref) == 4 * 10 and {p["序列"] for p in ref} == {"H100", "H200", "B200", "B300"}
    for p in ref:
        ms = weekly["nvidia-" + p["序列"].lower()]
        keys = sorted(ms)
        i = keys.index(p["期間"])
        assert i >= 2                                                         # 前兩個月不出 3MA 點
        want = sum(sum(ms[k]) / len(ms[k]) for k in keys[i - 2:i + 1]) / 3
        assert abs(want - p["值"]) < 1e-9, (p["序列"], p["期間"])
        assert p["標記"] == "Derived" and "CC BY 4.0" in p["來源"] and "不是成交價" in p["備註"]
    assert t3["資料至"] == max(p["期間"] for p in ref) and len({p["期間"] for p in ref}) == 10


def test_external_data_rows_are_sourced():
    for name, url_cols in (("token_list_prices.csv", ["價格來源網址", "日期來源網址"]), ("token_volume_disclosures.csv", ["來源網址"])):
        with open(ROOT / "trend" / "data" / name, encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        assert rows, name
        for r in rows:
            assert all(r[c].startswith("https://") for c in url_cols), (name, r)
            assert dt.date.fromisoformat(r["讀取日"]) <= dt.date.today() and r["來源等級"] in ("1", "2", "3"), (name, r)
    _, pts = _load()
    for p in pts:                                                             # 等級 2–3 的牌價不得標成實績
        if p["圖號"] == "T2" and "來源等級 2" in str(p["備註"]):
            assert p["性質"] == "自揭" and "待一手確認" in p["備註"]
    assert {p["性質"] for p in pts if p["圖號"] == "T5"} == {"自揭"}             # T5 全部是公司自揭
    assert len({p["單位"] for p in pts if p["圖號"] == "T5"}) == 1                # 同軸必須同單位


def test_only_current_trend_workbook_is_kept():
    assert [p.name for p in (ROOT / "trend").glob("*_Trend_*.xlsx")] == [_current().name]


def test_five_tables_recheck_cell_by_cell():
    """v2.0 五張表：每個數字格由 trend/build_tables.py 的獨立重算對回文字資料庫與個股模型。"""
    sys.path.insert(0, str(ROOT / "trend"))
    import build_tables
    wb = openpyxl.load_workbook(_current())
    assert len(list(wb["Trend_Tables"].iter_rows(min_row=2, values_only=True))) == 5
    hdr, *cells = list(wb["Trend_TableCells"].iter_rows(values_only=True))
    assert cells
    cm = ROOT.parent / "company-models"
    if not cm.exists():
        import pytest
        pytest.skip("company-models 不在同層，略過個股模型格的重算")
    assert build_tables.recheck_cells([dict(zip(hdr, c)) for c in cells], cm) == []
