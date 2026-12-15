"""靜態網站（GitHub Pages 唯讀版，site/build_site.py）檢查。

1. 每一頁都產生（app/nav.py 的 11 頁 ＋ build.json）。
2. 左側導覽頁名＝Andy 核定的頁名（Block 2–5、Alloc 逐字），且與 Streamlit app/main.py 同一份清單。
3. 抽樣數字＝Excel 存值：本測試以 openpyxl 直接讀現行活頁簿（data_only=True，不經 app/ 的取數函式），
   依具名範圍與表頭找到儲存格，格式化（與網站相同的 fmt）後比對頁面上對應的表格格或 KPI 卡。
4. 不載入任何外部資源（無 http(s)／協定相對 URL 的 src、href、url()、@import、fetch）。
5. 刊頭的模型版本與 Excel 檔名＝model/CURRENT。
"""
from __future__ import annotations

import importlib.util
import json
import html as _html
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

import openpyxl
import pytest
from openpyxl.utils import range_boundaries

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from app.common import fmt, fmt_unit  # noqa: E402  # 只用顯示格式（與網站相同）；值由本測試自行讀 Excel
from app.nav import PAGES  # noqa: E402

APPROVED = {   # Andy 2026-11-05 核定（逐字）
    "overview": "總覽",
    "block2": "推論：每 GW 產能與單位成本",
    "block3": "訓練：算力與成本",
    "block4": "價格、營收與攤提",
    "block5": "任務成功率與每任務成本",
    "alloc": "算力分配：服務／訓練／研發",
}


def _load_builder():
    spec = importlib.util.spec_from_file_location("tokenomics_build_site", ROOT / "site" / "build_site.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("dist")
    meta = _load_builder().build(out, source="xlsx")      # 本檔核對「網站＝活頁簿存值」，故用 xlsx 來源；文字資料庫來源見 test_site_textdb.py
    return out, meta


@pytest.fixture(scope="module")
def xl():
    """獨立讀取：openpyxl 直接開 model/CURRENT 的活頁簿（存值）。"""
    name = (ROOT / "model" / "CURRENT").read_text(encoding="utf-8").strip()
    wb = openpyxl.load_workbook(ROOT / "model" / name, data_only=True)

    def get(defined: str):
        sheet, ref = next(iter(wb.defined_names[defined].destinations))
        ws = wb[sheet]
        c1, r1, c2, r2 = range_boundaries(ref.replace("$", ""))
        vals = [ws.cell(r, c).value for r in range(r1, r2 + 1) for c in range(c1, c2 + 1)]
        return vals[0] if len(vals) == 1 else vals

    def label(defined: str):
        sheet, ref = next(iter(wb.defined_names[defined].destinations))
        _, r1, _, _ = range_boundaries(ref.replace("$", ""))
        ws = wb[sheet]
        lab = re.sub(r"\s*\[IF[A-Z]?_\w+\]\s*$", "", str(ws.cell(r1, 1).value)).strip("　 ")
        return lab, ws.cell(r1, 2).value

    return {"name": name, "get": get, "label": label, "wb": wb}


class _Tables(HTMLParser):
    """收集頁面上的表格（含所在選擇器版本的 data-v-* 與表格 id）、KPI 卡與 meta。"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables, self.kpis, self.ids, self.nav = [], {}, {}, []
        self._stack, self._cell, self._row, self._tbl = [], None, None, None
        self._kpi, self._kpi_part, self._id, self._nav_a = None, None, None, False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag not in ("br", "meta", "input", "line", "rect", "path"):
            self._stack.append((tag, a))
        if tag == "table":
            dims = {k[7:]: v for _, at in self._stack for k, v in at.items() if k.startswith("data-v-")}
            self._tbl = {"id": a.get("id"), "dims": dims, "rows": []}
        elif tag == "tr" and self._tbl is not None:
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = ""
        elif tag == "div" and a.get("class") == "kpi":
            self._kpi = {}
        elif tag == "div" and self._kpi is not None and a.get("class") in ("k", "v num", "s"):
            self._kpi_part = a["class"].split()[0]
            self._kpi[self._kpi_part] = ""
        elif tag == "dd" and a.get("id"):
            self._id = a["id"]
            self.ids[self._id] = ""
        elif tag == "a" and any(t == "nav" for t, _ in self._stack):
            self._nav_a = True
            self.nav.append("")

    def handle_endtag(self, tag):
        while self._stack:
            t, _ = self._stack.pop()
            if t == tag:
                break
        if tag in ("td", "th") and self._cell is not None:
            self._row.append(self._cell.strip())
            self._cell = None
        elif tag == "tr" and self._row is not None:
            self._tbl["rows"].append(self._row)
            self._row = None
        elif tag == "table" and self._tbl is not None:
            self.tables.append(self._tbl)
            self._tbl = None
        elif tag == "div" and self._kpi_part:
            self._kpi_part = None
        elif tag == "div" and self._kpi is not None and self._kpi_part is None and "k" in self._kpi and "v" in self._kpi:
            self.kpis[self._kpi["k"]] = self._kpi["v"]
            self._kpi = None
        elif tag == "dd":
            self._id = None
        elif tag == "a":
            self._nav_a = False

    def handle_data(self, data):
        if self._cell is not None:
            self._cell += data
        if self._kpi is not None and self._kpi_part:
            self._kpi[self._kpi_part] += data
        if self._id:
            self.ids[self._id] += data
        if self._nav_a:
            self.nav[-1] += data


def _parse(out: Path, fn: str) -> _Tables:
    p = _Tables()
    p.feed((out / fn).read_text(encoding="utf-8"))
    return p


def _file(key: str) -> str:
    path = dict((k, p) for k, _, p in PAGES)[key]
    return "index.html" if path == PAGES[0][2] else f"{path}.html"


def _short(label: str) -> str:
    """網站列首的短標籤：去掉「[IF_…]」起的口徑說明，保留結尾單位（完整文字在 title）。"""
    m = re.search(r"\s*\[IF[A-Z]?_\w+\]", label)
    if not m:
        return label
    unit = re.search(r"（[^（）]*）$", label)
    return label[:m.start()].rstrip() + (unit.group(0) if unit else "") + "…"


def _cell(tables, row_start: str, col: str, dims: dict | None = None, tid: str | None = None) -> str:
    """在符合選擇器版本（dims）或 id 的表格中，找列首以 row_start 開頭、欄名＝col 的格。"""
    for t in tables:
        if dims is not None and t["dims"] != dims:
            continue
        if tid is not None and t["id"] != tid:
            continue
        head = t["rows"][0]
        if col not in head:
            continue
        j = head.index(col)
        for r in t["rows"][1:]:
            if r and r[0].startswith(row_start):
                return r[j]
    raise AssertionError(f"找不到格：列「{row_start}」欄「{col}」dims={dims} id={tid}")


# ── 1. 每一頁都產生 ───────────────────────────────────────────────

def test_every_page_exists(site):
    out, meta = site
    files = [_file(k) for k, _, _ in PAGES]
    assert len(files) == 11 and files[0] == "index.html"
    for f in files:
        assert (out / f).stat().st_size > 5000, f
    assert [p["file"] for p in meta["pages"]] == files
    assert json.loads((out / "build.json").read_text(encoding="utf-8"))["pages"] == meta["pages"]


# ── 2. 導覽頁名 ───────────────────────────────────────────────────

def test_nav_names_as_approved(site):
    out, _ = site
    titles = dict((k, t) for k, t, _ in PAGES)
    for k, v in APPROVED.items():
        assert titles[k] == v
    expected = [t for _, t, _ in PAGES]
    for k, _, _ in PAGES:
        p = _parse(out, _file(k))
        assert p.nav == expected, k
        html = (out / _file(k)).read_text(encoding="utf-8")
        assert f'<h2 class="pt">{titles[k]}</h2>' in html
        assert len(re.findall(r'<a href="[^"]+" aria-current="page">', html)) == 1


def test_streamlit_uses_same_titles():
    src = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
    assert "from app.nav import PAGES" in src and "title=title" in src
    assert not re.search(r'title="Block \d"|title="Alloc"', src)


# ── 3. 抽樣數字＝Excel 存值 ───────────────────────────────────────

def _gen_case_value(xl, name, gen, case):
    vals, gens, cases = xl["get"](name), xl["get"]("IF_HdrGen"), xl["get"]("IF_HdrCost")
    return next(v for v, g, c in zip(vals, gens, cases) if g == gen and c == case)


def test_meta_matches_current(site, xl):
    out, _ = site
    p = _parse(out, "index.html")
    assert p.ids["meta-excel"] == xl["name"]
    assert p.ids["meta-version"] == re.search(r"_(v[\d.]+)\.xlsx$", xl["name"]).group(1) == "v22.6"      # v22.4；v22.3；v22.2；v22.1；v22.0（B3）；v21.12（v22.0 B2）；v21.11（v22.0 B1）：現行版版本字串
    assert re.fullmatch(r"[0-9a-f]{7}.*", p.ids["meta-commit"])
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", p.ids["meta-date"])


def test_sample_kpis_equal_excel(site, xl):
    out, _ = site
    pay = _parse(out, _file("payback"))
    for n in ("L1_M", "L1_LTotalFleetVDisc", "L1_RevGW_PQ_VR200"):
        key = next(k for k in pay.kpis if k.startswith(n + "（"))
        assert pay.kpis[key] == fmt(xl["get"](n)), n
    ov = _parse(out, _file("overview"))
    for n in ("GOV_Errors", "GOV_Warnings", "GOV_Info", "CTL_GW"):
        assert ov.kpis[n] == fmt(xl["get"](n)), n
    assert ov.kpis["IF_Util"] == fmt_unit(xl["get"]("IF_Util"), "%")
    b5 = _parse(out, _file("block5"))
    lab, unit = xl["label"]("IF_PFloor")
    assert b5.kpis[f"{lab}（{unit}）"] == fmt_unit(xl["get"]("IF_PFloor"), unit)


@pytest.mark.parametrize("name,tier_i,case_i,gen", [
    ("IF_TokGW_Luna", 0, 1, "VR200 NVL72"),
    ("IF_CostDec_Sol", 1, 0, "GB300 NVL72"),
    ("IF_VReq_Astra", 2, 2, "Rubin Ultra（MGX NVL 單架，72 GPU）"),
    ("IF_TokPerJ_Luna", 0, 2, "Hopper H100"),
])
def test_block2_cells_equal_excel(site, xl, name, tier_i, case_i, gen):
    out, _ = site
    tier = name.rsplit("_", 1)[1]
    case = ["低成本", "基準", "高成本"][case_i]
    lab, unit = xl["label"](name)
    got = _cell(_parse(out, _file("block2")).tables, f"{tier}｜{lab}（{unit}）", gen, dims={"tier": str(tier_i), "case": str(case_i)})
    assert got == fmt(_gen_case_value(xl, name, gen, case))


@pytest.mark.parametrize("name,tier_i,case_i,gen", [
    ("IF_RevGW_Astra", 2, 1, "VR200 NVL72"),
    ("IF_AmortDefault_Sol", 1, 0, "GB200 NVL72"),
])
def test_block4_cells_equal_excel(site, xl, name, tier_i, case_i, gen):
    out, _ = site
    tier = name.rsplit("_", 1)[1]
    case = ["低成本", "基準", "高成本"][case_i]
    lab, unit = xl["label"](name)
    p = _parse(out, _file("block4"))
    got = _cell(p.tables, _short(f"{tier}｜{lab}（{unit}）"), gen, dims={"tier": str(tier_i), "case": str(case_i)})
    assert got == fmt(_gen_case_value(xl, name, gen, case))
    price = p.tables[0]                                     # 單價表：列＝層級、欄＝token 類型
    plab, _ = xl["label"]("IF_PriceFresh_Sol")
    col = next(i for i, h in enumerate(price["rows"][0]) if h.startswith(plab))
    row = next(r for r in price["rows"][1:] if r[0].startswith("Sol"))
    assert row[col] == fmt(xl["get"]("IF_PriceFresh_Sol"))


@pytest.mark.parametrize("name", ["IF_CapexTotal", "IF_DeprIT", "IF_AvgDraw", "IF_GMDefault_Luna", "IF_AmortRevShare", "IF_TrainInferShare_Sol"])
def test_overview_block1_row_equals_excel(site, xl, name):
    """總覽 Block 1 表（兩層表頭：世代 × 成本情境）的整列 15 格＝Excel。"""
    out, _ = site
    t = next(t for t in _parse(out, _file("overview")).tables if len(t["rows"]) > 3 and len(t["rows"][1]) == 15)
    lab, unit = xl["label"](name)
    row = next(r for r in t["rows"][2:] if r[0] == _short(f"{lab}（{unit}）"))
    assert row[1:] == [fmt_unit(v, unit) for v in xl["get"](name)]
    assert t["rows"][1] == [str(c) for c in xl["get"]("IF_HdrCost")]


def test_lookup_and_alloc_values_equal_excel(site, xl):
    out, _ = site
    p = _parse(out, _file("lookup"))
    for n in ("IF_Util", "AL_Q1", "GOV_Errors", "L1_M"):
        got = _cell(p.tables, n, "值", tid="lk")
        unit = xl["label"](n)[1] if not n.startswith("L1_") else ""     # L1 頁的單位在 G 欄；此處 L1_M 單位為 x
        assert got == fmt_unit(xl["get"](n), unit), n
    assert _cell(p.tables, "AL_Q1", "值", tid="lk") == "18.41%"
    a = _parse(out, _file("alloc"))
    lab, unit = xl["label"]("AL_Q1")
    col = "值（多格者逐格標明世代；表頭取自 Excel）"
    assert _cell(a.tables, lab, col) == fmt_unit(xl["get"]("AL_Q1"), unit) == "18.41%"
    lab, unit = xl["label"]("AL_ShareGen")                 # 多格：Alloc!C:F ＝ Hopper／GB200／GB300／VR200（表頭第 15 列）
    gens = [xl["wb"]["Alloc"].cell(15, c).value for c in range(3, 7)]
    assert gens[0].startswith("Hopper") and gens[3].startswith("VR200")
    assert _cell(a.tables, lab, col) == " ｜ ".join(f"{g}：{fmt_unit(v, unit)}" for g, v in zip(gens, xl["get"]("AL_ShareGen")))


# ── 4. 不載入外部資源 ─────────────────────────────────────────────

EXTERNAL = [
    re.compile(r"""\b(?:src|href|action|poster|data)\s*=\s*["']?\s*(?:https?:)?//""", re.I),
    re.compile(r"url\(\s*['\"]?\s*(?:https?:)?//", re.I),
    re.compile(r"@import", re.I),
    re.compile(r"<(?:link|iframe|img|object|embed|source|video|audio)\b", re.I),
    re.compile(r"<script\b[^>]*\bsrc\s*=", re.I),
    re.compile(r"\bfetch\s*\(|XMLHttpRequest|navigator\.sendBeacon|new\s+WebSocket|import\s*\(", re.I),
]


def test_no_external_resources(site):
    out, _ = site
    pages = {_file(k) for k, _, _ in PAGES}
    for f in pages:
        html = (out / f).read_text(encoding="utf-8")
        for rx in EXTERNAL:
            m = rx.search(html)
            assert not m, f"{f}: {rx.pattern} → {html[max(0, m.start() - 60):m.end() + 60]!r}"
        for href in re.findall(r'href="([^"]*)"', html):     # 站內連結只指向本站各頁
            assert href in pages, (f, href)


# ── 5. 單位為 % 的值一律 ×100 加 %（不重複 ×100） ───────────────────────

_BARE = re.compile(r"^[-+−]?(?:\d[\d,]*\.?\d*|\.\d+)(?:e[-+]?\d+)?$", re.I)     # 沒有 % 的純數字
_VALUE_COLS = ("基準值", "低", "高", "值", "數值", "外部值（低）", "外部值（高）", "基準")


def _parts(cell: str):
    """多值格（「、」或「｜」分隔；「世代：值」）拆成各個值。"""
    for p in re.split(r"[、｜]", cell):
        yield p.split("：")[-1].strip()


def test_every_percent_cell_has_percent_sign(site):
    out, _ = site
    bad, n = [], 0
    for k, _, _ in PAGES:
        p = _parse(out, _file(k))
        for t in p.tables:
            head = t["rows"][0] if t["rows"] else []
            ucol = head.index("單位") if "單位" in head else None
            for r in t["rows"][1:]:
                if not r:
                    continue
                cols = []
                if ucol is not None and ucol < len(r) and r[ucol] == "%":
                    cols = [j for j, h in enumerate(head) if j < len(r) and (h in _VALUE_COLS or h.startswith("值"))]
                elif r[0].endswith("（%）") or r[0].endswith("（%）…"):
                    cols = range(1, len(r))
                for j in cols:
                    for v in _parts(r[j]):
                        n += 1
                        if _BARE.match(v):
                            bad.append((k, r[0][:40], head[j] if j < len(head) else j, v))
        for label, v in p.kpis.items():
            if label.endswith("（%）") and _BARE.match(v.strip()):
                bad.append((k, label, "KPI", v))
    assert n > 500, n
    assert not bad, f"{len(bad)} 個 % 值缺 %，例：{bad[:10]}"


def test_percent_values_equal_excel_once(site, xl):
    """抽樣：% 值＝Excel 小數 ×100（不重複 ×100）。"""
    out, _ = site
    qa = (out / _file("qa")).read_text(encoding="utf-8")
    m = re.search(r"L1_Ans1</p>.*?答案（基準值）</div><div class=\"v num\">([^<]+)<", qa)
    assert m and m.group(1) == "18.41%" == fmt_unit(xl["get"]("L1_Ans1"), "%")
    lk = _parse(out, _file("lookup"))
    assert _cell(lk.tables, "L1_FinalTrainShare", "基準值", tid="l1") == fmt_unit(xl["get"]("L1_FinalTrainShare"), "%")
    assert _cell(lk.tables, "IF_Util", "值", tid="lk") == "60%"
    b4 = _parse(out, _file("block4"))
    util = next(r for t in b4.tables if t["dims"] == {"tier": "0", "case": "1", "gen": "0"} for r in t["rows"] if r[0] == "2 利用率")
    assert "60%" in util
    b2 = _parse(out, _file("block2"))                      # 推導鏈 prefill 占比：DRV_PreShare（% 單位，Excel 小數）
    lab, unit = xl["label"]("DRV_PreShare")
    row = next(r for t in b2.tables if t["dims"] == {"tier": "0", "case": "1"} for r in t["rows"] if r[0].startswith(lab))
    assert row[1] == fmt_unit(xl["get"]("DRV_PreShare")[0], unit) and row[1].endswith("%") and float(row[1][:-1]) < 100


# ── 6. 首頁趨勢帶（trend/CURRENT 的趨勢活頁簿；規格：company-models docs/plan/nomics趨勢圖規格.md） ─────────

def _trend_charts():
    """獨立讀取：openpyxl 直接開 trend/CURRENT 的趨勢活頁簿（不經 site/trend_svg.py）。"""
    name = (ROOT / "trend" / "CURRENT").read_text(encoding="utf-8").strip()
    wb = openpyxl.load_workbook(ROOT / "trend" / name, data_only=True)
    rows = list(wb["Trend_Charts"].iter_rows(values_only=True))
    head = list(rows[0])
    charts = [dict(zip(head, r)) for r in rows[1:] if r[0]]
    kind = [c.value for c in wb["Trend"][1]].index("性質")
    npts = sum(1 for r in wb["Trend"].iter_rows(min_row=2, values_only=True) if r[0] and r[kind] not in ("區間低", "區間高"))
    return name, charts, npts


def test_index_has_trend_band_and_other_pages_do_not(site):
    out, meta = site
    name, charts, npts = _trend_charts()
    assert 3 <= len(charts) <= 5 and meta["trend"] == name
    html = (out / "index.html").read_text(encoding="utf-8")
    assert html.count("id='trend-band'") == 1 and name in html
    assert len(re.findall(r"<article class='tb-card' id='tb-T", html)) == len(charts)   # 圖數＝趨勢活頁簿
    assert [m for m in re.findall(r"<article class='tb-card' id='tb-(T\w+)'", html)] == [c["圖號"] for c in charts]
    assert re.findall(r"<article class='tb-card' id='tb-(表\d)'", html) == [f"表{i}" for i in range(1, 6)]   # v2.0：五張表接在五張圖之後
    assert html.index("id='tb-T5'") < html.index("id='tb-表1'")
    for c in charts:                                                                  # 標題與讀數逐字取自趨勢活頁簿
        assert f"<p class='tb-read'>{c['讀數']}<small>" in html, c["圖號"]
        assert c["標題"] in html, c["圖號"]
    # 區間以外的每一點一個提示；v1.1 每張圖有寬、窄兩版 SVG，所以是兩倍（頁面本身另有一個 <title>）；區間點畫成色帶或誤差線
    assert len(re.findall(r"<title>", html)) - 1 == 2 * npts
    assert html.count("<div class='tb-wide'>") == html.count("<div class='tb-narrow'>") == len(charts)
    assert html.count("<details class='tb-more'><summary>詳細說明與限制</summary>") == len(charts)      # 詳細說明預設折疊
    assert "<details class='tb-more' open" not in html and "grid-template-columns:repeat(auto-fit" not in html.split("id='trend-band'")[0][-400:]
    for c in charts:                                                                  # 摘要逐字取自趨勢活頁簿，且不超過 120 字
        assert 0 < len(c["摘要"]) <= 120 and f"<p class='tb-sum'>{_html.escape(c['摘要'], quote=True)}</p>" in html, c["圖號"]
    # 位置：頁面標題之後、既有第一節（事實來源說明與四張卡）之前
    assert html.index('<h2 class="pt">') < html.index("id='trend-band'") < html.index('<p class="note">事實來源') < html.index('<div class="kpis">')
    for k, _, _ in PAGES[1:]:                                                         # 其他十頁沒有趨勢帶
        other = (out / _file(k)).read_text(encoding="utf-8")
        assert "trend-band" not in other and "tb-card" not in other and "trendwrap" not in other, k


def test_no_trend_band_without_current(tmp_path):
    """trend/CURRENT 不存在時不插入（首頁照常建置）。"""
    assert _load_builder().trend_band(tmp_path / "CURRENT") == ""
