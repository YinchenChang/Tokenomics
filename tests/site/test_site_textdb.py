"""網站改讀文字資料庫（2026-12-14）檢查。

1. 等價：--source textdb 的 baseline 模式（v22.6 凍結輸入）與 --source xlsx 建出的各頁，除來源標示（與頁尾分行）外 0 差異。
2. 現行模式：KPI 與抽樣表格值＝names_snapshot.json（下游公司模型讀的同一份）；與 baseline 的差異只落在已知會改值的頁。
3. 標示：刊頭寫「資料來源：Tokenomics 文字資料庫（commit、日期）；版面與文字沿用 v22.6」，每頁頁尾寫沿用活頁簿值的格數；
   build.json 記每頁格數；fallback_cells.json 列出清單。
建置三份約 1 分鐘；記憶體峰值約 3 GB，不可與其他重算並行。
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "site"))

import compare_dist  # noqa: E402
from app.common import fmt_unit  # noqa: E402
from app.nav import PAGES  # noqa: E402


def _builder():
    spec = importlib.util.spec_from_file_location("tokenomics_build_site_td", ROOT / "site" / "build_site.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def dists(tmp_path_factory):
    b = _builder()
    out = {}
    for key, kw in (("xlsx", dict(source="xlsx")), ("base", dict(source="textdb", baseline=True)), ("live", dict(source="textdb"))):
        d = tmp_path_factory.mktemp(key)
        out[key] = (d, b.build(d, **kw))
    return out


def _tail_only(a: str, b: str, rel: float = 1e-9) -> bool:
    """多值格（「、」分隔）逐值比對，相對誤差 ≤ rel 視為尾數。"""
    pa, pb = a.split("、"), b.split("、")
    if len(pa) != len(pb):
        return False
    for x, y in zip(pa, pb):
        if x == y:
            continue
        nx, ny = compare_dist.num(x), compare_dist.num(y)
        if not (nx and ny and nx[1] == ny[1] and abs(nx[0] - ny[0]) <= rel * max(abs(nx[0]), abs(ny[0]))):
            return False
    return True


INSERT_OK = ("<br>", '<p class="lede">', "</p>", "本節為 v22.6 凍結值，尚未反映 12-12 的 8 位元基準改值（#250）。")


def test_baseline_equals_xlsx(dists):
    """除來源標示、頁尾分行、NonNV 節說明句（純插入）與 ≤1e-9 的尾數差外，0 差異。"""
    diffs = compare_dist.compare(dists["xlsx"][0], dists["base"][0], 1e-9)
    bad = []
    for d in diffs:
        if d["kind"] in ("來源標示", "尾數"):
            continue
        if d["a"] == "" and d["b"] in INSERT_OK:
            continue
        if d["kind"] == "文字" and _tail_only(d["a"], d["b"]):
            continue
        bad.append(d)
    assert not bad, f"{len(bad)} 項差異，例：{bad[:5]}"


def test_live_differs_only_where_values_changed(dists):
    diffs = compare_dist.compare(dists["base"][0], dists["live"][0], 1e-9)
    pages = {d["page"] for d in diffs if d["kind"] in ("數值",)}
    assert pages <= {"index.html", "alloc.html", "block3.html", "block4.html", "governance.html", "lookup.html", "qa.html", "overview.html"}, pages
    assert any(d["kind"] == "數值" for d in diffs)          # 現行輸入確實改過值（12-12 訓練頁、#250、#251、#256、#258；12-26 token 帳與 OpenAI 全年營收，會到首頁 KPI）


def test_labels_and_footer(dists):
    for key in ("base", "live"):
        d, meta = dists[key]
        assert meta["source"] == "textdb" and meta["layout"] == "v22.6"
        assert meta["version"].startswith("資料來源：Tokenomics 文字資料庫（commit ")
        assert "版面與文字沿用 v22.6" in meta["version"]
        for k, _, path in PAGES:
            fn = "index.html" if path == PAGES[0][2] else f"{path}.html"
            html = (d / fn).read_text(encoding="utf-8")
            m = re.search(r"本頁有 (\d+) 個數字沿用 v22\.6 活頁簿（尚未搬入文字資料庫）", html)
            assert m and int(m.group(1)) == meta["fallback"][k], (key, k)
        fb = json.loads((d / "fallback_cells.json").read_text(encoding="utf-8"))
        assert {k: len(v) for k, v in fb.items()} == meta["fallback"]
        assert meta["conflicts"] == 0
    assert dists["xlsx"][1]["source"] == "xlsx"
    assert "沿用" not in (dists["xlsx"][0] / "alloc.html").read_text(encoding="utf-8").split("<footer>")[1]


def test_live_kpis_equal_names_snapshot(dists):
    """現行模式的 KPI 與下游讀的快照同一個值（L1 與 Interface 單格名稱）。"""
    snap = json.loads((ROOT / "data/results/names_snapshot.json").read_text(encoding="utf-8"))["items"]
    d, _ = dists["live"]
    html = (d / "index.html").read_text(encoding="utf-8")
    for n in ("L1_M", "L1_LTotalFleetVDisc", "L1_RevGW_PQ_VR200"):
        it = snap[n]
        m = re.search(re.escape(n) + r"（([^）]*)）</div><div class=\"v num\">([^<]+)<", html)
        assert m, n
        assert m.group(2) == fmt_unit(it["values"], m.group(1)), (n, m.group(2), it["values"])
