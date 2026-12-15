#!/usr/bin/env python3
"""Tokenomics 首頁趨勢帶的趨勢活頁簿產生與核對程式。

規格：repo YinchenChang/company-models `docs/plan/nomics趨勢圖規格.md`（v1.1，2026-12-04）；
同時適用同 repo `docs/plan/高不確定性預估工作原則.md`（證據到哪裡，判斷到哪裡）。

用法：
    python3 trend/build_trend.py                      # 讀 model/CURRENT ＋ trend/seed_actuals.csv → 寫趨勢活頁簿與 trend/CURRENT
    python3 trend/build_trend.py --openai-xlsx <路徑>  # 另把種子檔的 T1 比值點對回 OpenAI 個股模型 PxQ 頁（不同即停）
    python3 trend/build_trend.py --verify             # 把現行趨勢活頁簿逐點對回基準活頁簿（不同即結束碼 1）
    python3 trend/build_trend.py --verify --openai-xlsx <路徑>   # 一併對回 T1 的比值點

資料規則（每一點只有四種來源，來源欄逐點寫明）：
 (a) 現行基準活頁簿（model/CURRENT；openpyxl data_only 讀 LibreOffice 重算後存下的值）：具名範圍或「工作表!儲存格」。
 (b) 同一活頁簿 SRC_* 工作表已登錄、帶日期的證據列：SRC 編號。
 (c) T1 的 2026 回本比值：company-models 的 OpenAI 個股模型 PxQ 頁（展示層並列，不寫進 Tokenomics 基準）；
     值抄在 trend/seed_actuals.csv，每列寫明檔名與儲存格，--openai-xlsx 對回原檔。
 (d) trend/data/ 的外部原始資料（v1.1；Andy 2026-12-04「缺資料的請自行搜尋新增」）：GetDeploying GPU 租價週資料（T3）、
     OpenAI 官方牌價（T2）、公司公開揭露的 token 量（T5）。各檔的來源、授權、讀取日見 trend/data/README.md；
     這些資料不寫進基準活頁簿（那是每月證據更新的事）。
本程式不估計、不內插。計算只有四種，點都標 Derived 或在備註寫算式，--verify 以另一段程式由原始檔重算：
 T2 參考請求單價（官方牌價三項 × 基準活頁簿的參考請求權重 B4_ISL、B4_OSL、B4_CacheHit；月底有效牌價）與「基準 g 延伸」；
 T3 月平均與三個月移動平均；T5 每分鐘 → 每月的單位換算。
本檔不含任何價格、規格或比例參數：圖卡文字裡的數字全部在執行時由活頁簿與資料檔格式化。

趨勢活頁簿不是基準：不含公式、不新增具名範圍；基準活頁簿與其版號不因趨勢圖變動。
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import re
import sys
from pathlib import Path

import openpyxl
from openpyxl.utils import range_boundaries

ROOT = Path(__file__).resolve().parent.parent
TREND_DIR = ROOT / "trend"
sys.path.insert(0, str(ROOT / "site"))
sys.path.insert(0, str(ROOT / "trend"))
from trend_svg import CHART_COLS, POINT_COLS, fmt, load_trend  # noqa: E402
from trend_xlsx import write_trend_xlsx  # noqa: E402

LAYER = "Tokenomics"
SEED = TREND_DIR / "seed_actuals.csv"
SEED_COLS = ["圖號", "序列", "期間", "x", "值", "單位", "性質", "標記", "來源", "備註"]
OPENAI_SRC = re.compile(r"^company-models openai/dist/(\S+) PxQ!([A-Z]+\d+)")
STANCE_TAG = {"利害關係方": "Interested-party"}      # SRC 立場欄 → 標記
DATA_DIR = TREND_DIR / "data"
GPU_CSV = DATA_DIR / "getdeploying_gpu_weekly_ondemand.csv"
PRICE_CSV = DATA_DIR / "token_list_prices.csv"
VOLUME_CSV = DATA_DIR / "token_volume_disclosures.csv"
GPU_ATTRIBUTION = "GetDeploying, GPU rental price history, https://getdeploying.com/gpus, CC BY 4.0"      # 授權要求的出處文字
SUMMARY_MAX = 120                                    # 摘要字數上限（規格 v1.1；check_trend [8]）


# ── 讀基準活頁簿 ───────────────────────────────────────────────────

class Base:
    """基準活頁簿的唯讀取值（存值；不重算）。"""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.wb = openpyxl.load_workbook(self.path, data_only=True)
        self._src = None

    def cell(self, sheet: str, ref: str):
        return self.wb[sheet][ref].value

    def name(self, defined: str) -> list:
        """具名範圍 → 值的清單（依列、欄順序）。"""
        sheet, ref = next(iter(self.wb.defined_names[defined].destinations))
        ws = self.wb[sheet]
        c1, r1, c2, r2 = range_boundaries(ref.replace("$", ""))
        return [ws.cell(r, c).value for r in range(r1, r2 + 1) for c in range(c1, c2 + 1)]

    def one(self, defined: str):
        v = self.name(defined)
        if len(v) != 1:
            raise ValueError(f"{defined} 不是單格具名範圍")
        return v[0]

    def src(self, src_id: str) -> dict:
        """SRC_* 工作表的一列（欄名取自第 4 列表頭）。"""
        if self._src is None:
            self._src = {}
            for ws in self.wb.worksheets:
                if not ws.title.startswith("SRC_") or ws.title == "SRC_Index":
                    continue
                hdr = [c.value for c in ws[4]]
                for row in ws.iter_rows(min_row=5, values_only=True):
                    if row[0]:
                        self._src[str(row[0])] = {h: v for h, v in zip(hdr, row) if h}
        return self._src[src_id]


def num(v, what: str) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError(f"{what} 不是數字：{v!r}")
    return float(v)


def parse_date(v, what: str) -> tuple[int, int, int | None]:
    """'2026-11-01'、'2026-05'、'2026-10-20（讀取日）'、datetime → (年, 月, 日或 None)。"""
    if isinstance(v, (dt.datetime, dt.date)):
        return v.year, v.month, v.day
    m = re.match(r"(\d{4})-(\d{2})(?:-(\d{2}))?", str(v or ""))
    if not m:
        raise ValueError(f"{what} 的日期無法解析：{v!r}")
    return int(m.group(1)), int(m.group(2)), int(m.group(3)) if m.group(3) else None


def date_x(y: int, m: int, d: int | None = None) -> float:
    """日期 → 以年為單位的小數（只決定點在橫軸的位置）：月初＝年＋(月−1)/12，有日再加 (日−1)/365。"""
    return round(y + (m - 1) / 12 + ((d - 1) / 365 if d else 0), 4)


def ym(y: int, m: int) -> str:
    return f"{y:04d}-{m:02d}"


def pct(v: float) -> str:
    """比例 → 帶正負號的百分比文字（顯示用）。"""
    return (("+" if v > 0 else "") + fmt(v * 100) + "%").replace("-", "−")


def pt(chart, series, period, x, value, unit, kind, tag, source, note="", label="", axis="", draw=""):
    return {"圖號": chart, "序列": series, "期間": period, "x": x, "值": value, "單位": unit, "性質": kind, "標記": tag,
            "軸": axis, "畫法": draw, "標籤": label, "來源": source, "備註": note}


def read_data(path: Path) -> list[dict]:
    """trend/data/ 的 csv（UTF-8）；每列加上 _row＝檔內列號（表頭為第 1 列）。"""
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for i, r in enumerate(rows, 2):
        r["_row"] = i
    return rows


def summary(text: str, cid: str) -> str:
    if len(text) > SUMMARY_MAX:
        raise ValueError(f"{cid} 摘要 {len(text)} 字，超過 {SUMMARY_MAX}：{text}")
    return text


def months(a: str, b_: str) -> list[str]:
    """'2025-12'～'2026-02' → ['2025-12', '2026-01', '2026-02']。"""
    y, m = int(a[:4]), int(a[5:7])
    out = []
    while ym(y, m) <= b_:
        out.append(ym(y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def tag_of(text, what: str) -> str:
    """活頁簿標記欄文字 → 五種標記之一（取開頭的英文標記）。"""
    m = re.match(r"(Verified|Interested-party|Analogy|Assumed|Derived)", str(text or ""))
    if not m:
        raise ValueError(f"{what} 的標記欄無法對應：{text!r}")
    return m.group(1)


# ── T1 回本比值 ───────────────────────────────────────────────────

def read_seed(path: Path = SEED) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for i, r in enumerate(rows, 2):
        if list(r.keys()) != SEED_COLS:
            raise ValueError(f"{path.name} 表頭須為 {SEED_COLS}")
        if not (r["來源"] or "").strip():
            raise ValueError(f"{path.name} 第 {i} 列沒有來源")
        r["x"], r["值"] = float(r["x"]), float(r["值"])
    return rows


def chart_t1(b: Base, seed: list[dict]):
    cid, unit = "T1", "倍"
    main = next(r["序列"] for r in seed if r["圖號"] == cid)          # 種子檔第一個序列＝主線（口徑一）
    l1 = {r[0].value: r for r in b.wb["L1"].iter_rows(min_row=5) if r[0].value}
    rng_def = f"{l1['L1_HoldFleet25'][2].value}；{l1['L1_HoldFleet25'][18].value}"       # L1 頁「條件」「未能回答的部分」原文
    note25 = ("＝2025 營收（SRC_DEM_007，Interested-party）÷ 全部算力年持有成本 L1_HoldFleet25；"
              f"區間定義（L1 頁原文）：{l1['L1_PayRatio25'][7].value}；{rng_def}；與 OpenAI 個股模型 PxQ!F12 同值")
    pts = [pt(cid, main, "2025", 2026.0, num(b.one("L1_PayRatio25"), "L1_PayRatio25"), unit, "基準", "Derived", "L1_PayRatio25", note25),
           pt(cid, main, "2025", 2026.0, num(b.one("L1_PayRatio25_Lo"), "L1_PayRatio25_Lo"), unit, "區間低", "Derived", "L1_PayRatio25_Lo", note25),
           pt(cid, main, "2025", 2026.0, num(b.one("L1_PayRatio25_Hi"), "L1_PayRatio25_Hi"), unit, "區間高", "Derived", "L1_PayRatio25_Hi", note25)]
    cap = {r["來源"][-3:]: r for r in seed if r["圖號"] == cid and r["性質"] == "圖說"}      # 只供圖說引用的格（不畫）
    mine = [r for r in seed if r["圖號"] == cid and r["性質"] != "圖說"]
    pts += [dict(r) for r in mine]
    for p in pts:
        p.setdefault("軸", ""), p.setdefault("畫法", "")
        p["標籤"] = "是" if p["性質"] == "基準" else ""          # 四個基準點在圖上直接標數字
    q2 = next(r for r in mine if r["序列"] == main and r["性質"] == "基準")
    q2lo = next(r for r in mine if r["序列"] == main and r["性質"] == "區間低")
    q2hi = next(r for r in mine if r["序列"] == main and r["性質"] == "區間高")
    asof = max(r["期間"] for r in mine if re.fullmatch(r"\d{4}-\d{2}", r["期間"]))
    n_main = len({p["x"] for p in pts if p["序列"] == main})
    lo25, hi25 = pts[1]["值"], pts[2]["值"]
    if q2lo["值"] >= lo25 and q2hi["值"] <= hi25:
        overlap = (f"兩點區間重疊（{q2['期間']} 的 {fmt(q2lo['值'])}–{fmt(q2hi['值'])} 落在 2025 的 {fmt(lo25)}–{fmt(hi25)} 之內），升降分不出來")
    elif q2lo["值"] <= hi25 and q2hi["值"] >= lo25:
        overlap = "兩點區間重疊，升降分不出來"
    else:
        overlap = "兩點區間不重疊"
    mult = (f"OpenAI 模型自算的倍數（{q2['期間']} ÷ 2025）為 {fmt(cap['E15']['值'])}（{fmt(cap['F15']['值'])}–{fmt(cap['D15']['值'])}；PxQ!E15、F15、D15）")
    m25, m25lo, m25hi = (num(b.one(n), n) for n in ("L1_M_2025", "L1_M_2025_Lo", "L1_M_2025_Hi"))
    mq2, mq2lo, mq2hi = (num(b.one(n), n) for n in ("L1_M_2026Q2", "L1_M_2026Q2_Lo", "L1_M_2026Q2_Hi"))
    chart = {
        "圖號": cid, "標題": "賣 token 的錢夠付算力嗎？", "原理類別": "A", "屬性": "最重要", "圖型": "line", "單位": unit,
        "讀數": f"{fmt(q2['值'])} 倍",
        "讀數說明": f"{q2['期間']} 年化（口徑一基準；區間 {fmt(q2lo['值'])}–{fmt(q2hi['值'])}）；2025 年度 {fmt(pts[0]['值'])}，兩者區間重疊" if "重疊" in overlap and "不重疊" not in overlap
                    else f"{q2['期間']} 年化（口徑一基準；區間 {fmt(q2lo['值'])}–{fmt(q2hi['值'])}）；2025 年度 {fmt(pts[0]['值'])}",
        "右軸單位": None,
        "摘要": summary(f"OpenAI 的營收 ÷ 全部算力的持有成本，大於 1 表示收入蓋得過算力。2025 年度 {fmt(pts[0]['值'])}、{q2['期間']} 年化 {fmt(q2['值'])}，"
                        f"都略高於 1。限制：只有 {n_main} 個時點，區間重疊，升降分不出來；另外兩點含預測，不能和主線連著讀。", cid),
        "資料至": asof,
        "圖說": (f"回本比值＝OpenAI 營收 ÷ 全部算力持有成本，大於 1 表示蓋得過。主線只有 {n_main} 個時間點，{overlap}；{mult}。"
                 "色帶只反映上線 GW 的端點，不含每 GW 持有成本的不確定；口徑二、三含預測，不可與主線連讀。"
                 f"收入面 m 為 2025 年度 {fmt(m25)}（{fmt(m25lo)}–{fmt(m25hi)}）、2026Q2 {fmt(mq2)}（{fmt(mq2lo)}–{fmt(mq2hi)}），兩年口徑不同，不入圖。"),
        "內頁錨點": None,
    }
    notes = ["T1：2025 點取自基準活頁簿 L1_PayRatio25（含 _Lo／_Hi）；2026 三個口徑取自 company-models OpenAI 個股模型 PxQ 頁「主輸出（一）」"
             "（trend/seed_actuals.csv 逐列寫明檔名與儲存格），是展示層並列，不寫進 Tokenomics 基準。PxQ 的「低／基準／高」欄指 GW 情境，"
             "GW 低時比值高，所以區間高取「低」欄、區間低取「高」欄。",
             "T1 圖說的 m 取自 L1_M_2025／_Lo／_Hi 與 L1_M_2026Q2／_Lo／_Hi；m 與比值單位相同、量級相近，但 2025 的 m 用 2025 牌價、"
             "分母為模型需求面 token（已知偏低），與 2026 不同口徑，畫成同一條線會被讀成變現率腰斬，所以只寫在圖說。"]
    return chart, pts, notes


# ── T2 OpenAI token 牌價（月底有效牌價；參考請求單價） ─────────────────

T2_LINES = [("主力", "主力模型（GPT-6 起為 Sol）"), ("最高階", "最高階模型（GPT-6 起為 Astra）")]
T2_SOL = 1                                           # B4_ISL／B4_OSL 四欄依 Cap_In 第 5 列表頭：Luna、Sol、Astra、Terra；取 Sol 欄
T2_CROSS = {"gpt-4o": 258, "gpt-5": 259, "gpt-5.2": 260, "gpt-6.1-sol": 261}     # 與 Cap_In J-3 既有列互核（模型 → 列號）


def ref_price(b: Base, fresh: float, cached: float, out: float) -> float:
    """參考請求單價（$/M 總 token；表列未折扣）。算式與 Price_Frontier 第 45 列相同，權重全部取自基準活頁簿。"""
    isl, osl = num(b.name("B4_ISL")[T2_SOL], "B4_ISL"), num(b.name("B4_OSL")[T2_SOL], "B4_OSL")
    chi = num(b.one("B4_CacheHit"), "B4_CacheHit")
    return (isl * ((1 - chi) * fresh + chi * cached) + osl * out) / (isl + osl)


def chart_t2(b: Base):
    cid, unit = "T2", "$/M"
    rows = read_data(PRICE_CSV)
    ws = b.wb["Cap_In"]
    isl, osl, chi = b.name("B4_ISL")[T2_SOL], b.name("B4_OSL")[T2_SOL], b.one("B4_CacheHit")
    for r in rows:
        r["_lvl"] = int(r["來源等級"])
        r["_ref"] = (ref_price(b, float(r["輸入價"]), float(r["快取輸入價"]), float(r["輸出價"])) if r["快取輸入價"].strip() else None)
        row = T2_CROSS.get(r["模型"])
        if row and r["_ref"] is not None:               # 新算的值必須重現活頁簿既有的參考請求單價（258–260 列存到小數三位）
            have = num(ws.cell(row, 3).value, f"Cap_In!C{row}")
            if abs(have - r["_ref"]) > (1e-9 if row == 261 else 5e-4):
                raise ValueError(f"{r['模型']} 參考請求單價 {r['_ref']!r} ≠ Cap_In!C{row} {have!r}：權重或牌價與活頁簿不一致")
    end = max(r["日期"][:7] for r in rows)
    pts, ends, skipped, weak = [], {}, [], []
    for key, series in T2_LINES:
        ev = sorted((r for r in rows if r["線"] == key), key=lambda r: r["日期"])
        prev = None
        mine = []
        for mth in months(ev[0]["日期"][:7], end):
            cur = [r for r in ev if r["日期"][:7] <= mth][-1]             # 月底有效＝當月（含）以前最後一次上市或調價
            if cur["_ref"] is None:
                skipped.append(f"{mth} 的 {cur['模型']}（{cur['日期']} 起 {fmt(float(cur['輸入價']))}／{fmt(float(cur['輸出價']))}，快取輸入價未載）")
                continue
            lvl1 = cur["_lvl"] == 1
            if not lvl1 and cur["模型"] not in weak:
                weak.append(cur["模型"])
            y, m, _ = parse_date(mth, "T2")
            mine.append(pt(cid, series, mth, date_x(y, m), cur["_ref"], unit, "實績" if lvl1 else "自揭", "Derived",
                           f"trend/data/{PRICE_CSV.name} 第 {cur['_row']} 列｜{cur['價格來源網址']}",
                           f"月底有效牌價：{cur['模型']}（{cur['日期']} 起；輸入 {fmt(float(cur['輸入價']))}／快取輸入 {fmt(float(cur['快取輸入價']))}／"
                           f"輸出 {fmt(float(cur['輸出價']))} $/M，來源等級 {cur['_lvl']}{'' if lvl1 else '，待一手確認'}）。"
                           f"參考請求單價＝（{fmt(isl)} ×（(1 − {fmt(chi)}) × 輸入＋{fmt(chi)} × 快取輸入）＋{fmt(osl)} × 輸出）÷（{fmt(isl)}＋{fmt(osl)}）；"
                           "權重取自基準活頁簿 B4_ISL、B4_OSL 的 Sol 欄與 B4_CacheHit（請求形狀與快取命中率為 Assumed，固定權重）。"
                           f"日期來源：{cur['日期來源網址']}；讀取日 {cur['讀取日']}。{cur['備註']}",
                           label="是" if prev is None or abs(cur["_ref"] - prev) > 1e-9 else ""))
            prev = cur["_ref"]
        mine[-1]["標籤"] = "是"
        pts += mine
        ends[key] = (mine, ev)
    sol = str(ws.cell(47, 1).value)                         # Cap_In F 節：現行中階層級模型與價格日期
    y0, m0, d0 = parse_date(ws.cell(47, 11).value, "Cap_In!K47")
    p0 = num(ws.cell(261, 3).value, "Cap_In!C261")
    g = {k: num(ws.cell(226, c).value, f"Cap_In!{col}226") for k, c, col in (("基準", 3, "C"), ("區間低", 4, "D"), ("區間高", 5, "E"))}
    ext = f"基準 g 延伸（每年 {pct(g['基準'])}；區間 {pct(g['區間低'])}～{pct(g['區間高'])}）"
    gtag = tag_of(ws.cell(226, 6).value, "Cap_In!F226")
    for kind in ("基準", "區間低", "區間高"):               # 起點＝活頁簿的 Sol 快照單價（三種性質同值，讓色帶從這一點展開）
        pts.append(pt(cid, ext, ym(y0, m0), date_x(y0, m0), p0, unit, kind, "Derived", "Cap_In!C261",
                      f"延伸的起點：{sol} {ym(y0, m0)}-{d0:02d} 牌價快照的參考請求單價（Cap_In!K47；＝IF_PriceRef_Sol ÷（1 − B4_Disc））"))
    for kind, col in (("基準", "C"), ("區間低", "D"), ("區間高", "E")):      # 只往後延伸一年：再遠的點全由假設決定
        pts.append(pt(cid, ext, ym(y0 + 1, m0), date_x(y0 + 1, m0), p0 * (1 + g[kind]), unit, kind, "Derived",
                      f"算式（build_trend）：Cap_In!C261 ×（1＋Cap_In!{col}226）^1",
                      f"不是活頁簿的儲存格：由 {sol} 快照單價依 g 延伸 1 年；g 的標記為 {gtag}，承重輸入，新牌價出來即以實績取代",
                      label="是" if kind == "基準" else ""))
    gnote = str(ws.cell(226, 7).value)
    reg = re.search(r"三家合併各自截距回歸 (−[\d.]+%／年)；分廠商 OpenAI (−[\d.]+%)", gnote)       # Cap_In!G226 原文
    a25, a25lo, a25hi = (num(b.one(n), n) for n in ("CAP_Px25_Astra", "CAP_Px25_Astra_Lo", "CAP_Px25_Astra_Hi"))
    a26 = num(b.cell("Price_Frontier", "E24"), "Price_Frontier!E24")
    main, main_ev = ends["主力"]
    top, top_ev = ends["最高階"]
    low = min(main, key=lambda p: p["值"])
    peak = max(top, key=lambda p: p["值"])
    if not (top[0]["x"] < peak["x"] < top[-1]["x"]):
        raise ValueError("T2 最高階線的最高點已不在中間，請更新摘要")
    chart = {
        "圖號": cid, "標題": "OpenAI 的 token 牌價往哪個方向走？", "原理類別": "I", "屬性": "最需追蹤", "圖型": "line", "單位": unit, "右軸單位": None,
        "讀數": f"{fmt(main[-1]['值'])} $/M",
        "讀數說明": f"{main[-1]['期間']} 主力模型（{main_ev[-1]['模型']}）；最高階 {fmt(top[-1]['值'])}（{top_ev[-1]['模型']}）；參考請求、表列未折扣",
        "摘要": summary(f"OpenAI 表列單價（同一參考請求）。主力 {main[0]['期間'][2:]} {fmt(main[0]['值'])}、最低 {fmt(low['值'])}（{low['期間'][2:]}）、"
                        f"{main[-1]['期間'][2:]} {fmt(main[-1]['值'])}；最高階 {top[0]['期間'][2:]} {fmt(top[0]['值'])} → {fmt(peak['值'])}（{peak['期間'][2:]}）→ "
                        f"{fmt(top[-1]['值'])}。限制：權重固定，模型歸類是本圖整理。", cid),
        "資料至": end,
        "圖說": (f"畫法：每個月取月底仍有效的官方牌價（輸入、快取輸入、輸出三項），用基準活頁簿的參考請求權重（輸入 {fmt(isl)}、輸出 {fmt(osl)} token，"
                 f"快取命中率 {fmt(chi)}；B4_ISL、B4_OSL、B4_CacheHit）合成一個單價；{'、'.join(T2_CROSS)} 四個值與 Cap_In 第 258–261 列既有值相同（四位有效數字）。"
                 "牌價取自 OpenAI 開發者文件的模型頁與定價頁（部分取自 changelog 條目），上市與調價日期取自官方 changelog（網址逐列在 trend/data/token_list_prices.csv，"
                 f"{rows[0]['讀取日']} 讀取）。兩條線怎麼分是本圖的整理，不是 OpenAI 的分類：主力線＝各時期的一般用途主模型，GPT-5.6 為 Terra、GPT-6 起為 Sol；"
                 f"最高階線自 {top[0]['期間']} 的 {top_ev[0]['模型']} 起，GPT-5.6 為 Sol、GPT-6 起為 Astra。"
                 "這個歸類會改變 2026-04 到 2026-08 的方向（獨立核對 2026-12-04）：OpenAI 模型頁自述 Terra 約相當於前代的 mini 層級、GPT-5.6 Sol 相當於無後綴層級，"
                 "gpt-5.5 也被稱為旗艦；主力線 2026-07、2026-08 的下降因此含層級切換（由無後綴的 gpt-5.4 換到 Terra），不是同層級降價。"
                 "若改把 gpt-5.5、gpt-5.6-sol 接在主力線，這幾個月主力單價會是上升。歸類待 Andy 決定，未定前照現狀畫。"
                 f"限制：(1) 權重是假設且固定，實際請求形狀會變；(2) 空心點（{'、'.join(weak)}）的價格與日期對應未在官方頁讀到，待一手確認；"
                 f"(3) 未畫：{'；'.join(skipped)}；gpt-6-sol 上市一週即被 gpt-6.1-sol 接替，沒有落在月底；(4) 表列價不含 Batch、企業議價等折扣；"
                 f"(5) {main_ev[-1]['模型']}、{top_ev[-1]['模型']} {'已於 v22.2 起登錄基準活頁簿（Cap_In 第 47、48 列；牌價取自 OpenAI 官方公告 2026-11-17）' if sol.lower().replace(' ', '-') == main_ev[-1]['模型'] and str(ws.cell(48, 1).value).lower().replace(' ', '-') == top_ev[-1]['模型'] else '尚未登錄基準活頁簿'}。"
                 f"虛線是基準 g 的一年延伸，不是實績；g 是活頁簿的三家合併回歸 {reg.group(1)}（OpenAI 單獨 {reg.group(2)}；Cap_In!G226）。"
                 f"活頁簿的旗艦層口徑：2025 年度 {fmt(a25)}（{fmt(a25lo)}–{fmt(a25hi)}）→ {ym(y0, m0)} 快照 {fmt(a26)}。"),
        "內頁錨點": "block4.html",
    }
    notes = ["T2：官方牌價逐筆在 trend/data/token_list_prices.csv（模型、上市或調價日、輸入／快取輸入／輸出價、來源網址、讀取日、來源等級）。"
             "每月取月底有效牌價，以參考請求權重（基準活頁簿 B4_ISL、B4_OSL 的 Sol 欄與 B4_CacheHit）合成單價；算式同 Price_Frontier 第 45 列（不乘折扣）。"
             "來源等級 1 的月份性質標實績，等級 2 標自揭並在備註寫「待一手確認」；值是算出來的，標記一律 Derived。"
             "產生時核對 gpt-4o、gpt-5、gpt-5.2、gpt-6.1-sol 的算得值與 Cap_In!C258–C261 相同。兩條線的歸類是本程式的整理（T2_LINES 與 csv 的「線」欄）。",
             "T2 的 g 延伸是本程式的計算（Cap_In!C261 ×（1＋g），只延伸一年；g 取 Cap_In!C226、低 D226、高 E226），點標 Derived；起點三列同為 Cap_In!C261。"
             "圖說的旗艦層數字取自 CAP_Px25_Astra／_Lo／_Hi 與 Price_Frontier!E24，不入圖。"]
    return chart, pts, notes


# ── T3 GPU 隨需租價（一年、月頻、三個月移動平均） ───────────────────

T3_MODELS = [("nvidia-h100", "H100", "SRC_PRC_061"), ("nvidia-h200", "H200", "SRC_PRC_060"),
             ("nvidia-b200", "B200", "SRC_PRC_059"), ("nvidia-b300", "B300", "SRC_PRC_058")]       # 資料集代號、圖上名稱、同機型 Verda 官方牌價列
T3_OTHERS = [("SRC_PRC_057", "數值"), ("SRC_PRC_001", "備註欄換算值"), ("SRC_PRC_062", "數值"), ("SRC_PRC_063", "數值"),
             ("SRC_PRC_052", "口徑欄換算值")]           # 只寫在詳細說明的其他官方掛牌點
T3_SINGLE_SCRAPE_BEFORE = "2026-07-30"               # 資料集說明：這一天以前每週只有週一一次擷取（trend/data/README.md）


def src_value(row: dict, field: str, src_id: str) -> float:
    """SRC 列的值：數值／低／高欄，或備註欄裡活頁簿已寫好的每 GPU 換算值（本程式不自己除）。"""
    if field in ("備註欄換算值", "口徑欄換算值"):
        m = re.search(r"＝\s*([\d.]+)\s*\$/GPU-hr", str(row.get(field[:2]) or ""))
        if not m:
            raise ValueError(f"{src_id} {field[:3]}沒有每 GPU 換算值")
        return float(m.group(1))
    return num(row[field], f"{src_id} {field}")


def gpu_monthly(path: Path = GPU_CSV) -> dict:
    """週資料 → {代號: {月份: {'avg': 月平均, 'weeks': [週一日期], 'lo': 最少家數, 'hi': 最多家數}}}。
    月平均＝該月內各週 provider_median_price 的平均；週歸屬以週一日期所在月份。"""
    out = {}
    for r in read_data(path):
        if r["billing_type"] != "ON_DEMAND":
            continue
        out.setdefault(r["gpu_slug"], {}).setdefault(r["date"][:7], []).append((r["date"], float(r["provider_median_price"]), int(r["provider_count"])))
    return {g: {mth: {"avg": sum(v for _, v, _ in w) / len(w), "weeks": sorted(d for d, _, _ in w),
                      "lo": min(c for _, _, c in w), "hi": max(c for _, _, c in w)} for mth, w in sorted(ms.items())} for g, ms in out.items()}


def chart_t3(b: Base):
    cid, unit = "T3", "$/GPU-hr"
    data = gpu_monthly()
    pts, ma, verda = [], {}, []
    for slug, name, src_id in T3_MODELS:
        ms = data[slug]
        keys = list(ms)
        if keys != months(keys[0], keys[-1]):
            raise ValueError(f"{slug} 月份不連續：{keys}")
        ma[name] = []
        for i in range(2, len(keys)):                       # 前兩個月不足三個月，不出 3MA 點
            win = keys[i - 2:i + 1]
            v = sum(ms[k]["avg"] for k in win) / 3
            y, m, _ = parse_date(keys[i], slug)
            wk = [d for k in win for d in ms[k]["weeks"]]
            ma[name].append((keys[i], v))
            pts.append(pt(cid, name, keys[i], date_x(y, m), v, unit, "參照", "Derived",
                          f"trend/data/{GPU_CSV.name}｜{slug} {win[0]}～{win[-1]}｜GetDeploying GPU rental price history（CC BY 4.0）",
                          f"三個月移動平均＝（{'＋'.join(f'{k} 月平均 {fmt(ms[k]['avg'])}' for k in win)}）÷ 3；月平均＝該月各週 provider_median_price 的平均"
                          f"（週以週一日期歸月；當月 {len(ms[keys[i]]['weeks'])} 週）。涵蓋 {len(wk)} 週（{wk[0]}～{wk[-1]}），"
                          f"有掛牌的供應商 {min(ms[k]['lo'] for k in win)}–{max(ms[k]['hi'] for k in win)} 家。隨需掛牌價的各家中位數，不是成交價；"
                          f"{T3_SINGLE_SCRAPE_BEFORE} 以前每週只有週一一次擷取。出處：{GPU_ATTRIBUTION}",
                          label="是" if i == len(keys) - 1 or (i == 2 and name in (T3_MODELS[0][1], T3_MODELS[-1][1])) else ""))
        r = b.src(src_id)                                   # 同機型的官方掛牌價（單一供應商）：不入圖（v1.1：線是多家中位數，單家牌價混在同一序列會誤讀），只在圖說列值
        y, m, d = parse_date(r["日期"], src_id)
        vendor = re.match(r"(.+?)（(.+?)）", str(r["適用對象"])).group(2)
        verda.append((name, vendor, num(r["數值"], src_id), ym(y, m)))
    first, last = ma["H100"][0], ma["H100"][-1]
    up = all(v[-1][1] > v[0][1] for v in ma.values())
    others = []
    for src_id, field in T3_OTHERS:
        r = b.src(src_id)
        mm = re.match(r"(?:HGX )?(.+?)（(.+?)）", str(r["適用對象"]))
        others.append(f"{mm.group(2)} {mm.group(1).split()[0]} {fmt(src_value(r, field, src_id))}")
    hop, gb3 = (num(b.one(n), n) for n in ("L1_GPUhr_Hopper", "L1_GPUhr_GB300"))
    sb, sblo, sbhi = (num(b.one(n), n) for n in ("AL_SpendBasis", "AL_SpendBasis_Lo", "AL_SpendBasis_Hi"))
    raw = data[T3_MODELS[0][0]]
    allm = list(raw)
    span = "、".join(f"{n} {fmt(ma[n][0][1])}→{fmt(ma[n][-1][1])}" for n in (T3_MODELS[0][1], T3_MODELS[-1][1]))
    chart = {
        "圖號": cid, "標題": "租一顆 GPU 一小時的掛牌價，這一年往哪個方向走？", "原理類別": "I", "屬性": "最需追蹤", "圖型": "line", "單位": unit, "右軸單位": None,
        "讀數": f"{fmt(last[1])} $/GPU-hr",
        "讀數說明": f"H100 隨需掛牌價（多家中位數）{last[0]} 的三個月移動平均；{first[0]} 為 {fmt(first[1])}；第三方資料",
        "摘要": summary(f"四種 GPU 的隨需租價（多家掛牌價中位數，三個月移動平均），{first[0]} 到 {last[0]} {'期末都高於期初' if up else '走勢不一'}："
                        f"{span}。限制：掛牌價不是成交價，也不是本庫基準。", cid),
        "資料至": last[0],
        "圖說": (f"資料來源：{GPU_ATTRIBUTION}（第三方資料集，匯總多家供應商的公開掛牌價；本圖作參照，不是本庫基準）。"
                 f"畫法：週資料 {allm[0]}～{allm[-1]}（各機型 {sum(len(v['weeks']) for v in raw.values())} 週）先算月平均（該月各週 provider_median_price 的平均，"
                 "週以週一日期歸月），再取當月與前兩個月的平均；前兩個月不足三個月，所以線從 "
                 f"{first[0]} 開始。各月月平均與涵蓋週數、供應商家數寫在每一點的備註。"
                 f"限制：(1) 是隨需掛牌價，不是成交價，不含承諾用量與長約折扣；(2) {T3_SINGLE_SCRAPE_BEFORE} 以前每週只有週一一次擷取；"
                 f"(3) 最後一週（{raw[allm[-1]]['weeks'][-1]} 起）讀取時尚未結束，且以週一歸月算進 {allm[-1]}，資料集日後會更新該週的值；"
                 "H100、H200 在前幾個月持平或微降，年中起才上升；"
                 "(4) 供應商家數逐月增加（B300 早期只有 2–5 家），中位數的變動有一部分來自樣本組成改變；(5) GB200、GB300 供應商太少，未收。"
                 f"單家對照（未畫）：基準活頁簿已登錄的 {verda[0][1]} 官方隨需牌價（{verda[0][3]}；{'、'.join(f'{n} {fmt(v)}' for n, _, v, _ in verda)}），"
                 f"單一供應商，高於中位數。同活頁簿其他官方掛牌值（未畫）：{'、'.join(others)}。"
                 f"對照：模型的每 GPU 小時持有成本為 Hopper {fmt(hop)}、GB300 {fmt(gb3)}；計價倍數基準 {fmt(sb)}（{fmt(sblo)}–{fmt(sbhi)}）。"),
        "內頁錨點": "governance.html",
    }
    table = "；".join(f"{name}：" + "、".join(f"{k} {fmt(v['avg'])}" for k, v in data[slug].items()) for slug, name, _ in T3_MODELS)
    notes = [f"T3：{GPU_ATTRIBUTION}。原始週資料在 trend/data/{GPU_CSV.name}（H100、H200、B200、B300 隨需租價）。"
             "月平均＝該月各週 provider_median_price 的平均（週以週一日期歸月）；三個月移動平均＝當月與前兩個月月平均的平均，前兩個月不出點。"
             "性質標參照（第三方）；值是本程式算的，標記 Derived。標記不用 Interested-party：資料集提供者不是出租方，"
             "但底層是各供應商自己的掛牌價，所以備註逐點寫明「掛牌價，非成交價」。",
             f"T3 各機型月平均（$/GPU-hr；未畫，供核對）：{table}。",
             "T3 圖說列的 Verda 官方隨需牌價取自 SRC_Price（SRC_PRC_058–061），單一供應商，不入圖（共用繪圖程式 v1.1 已能讓多條參照線各自上色，不再需要把單家牌價點混進同機型序列）。"
             "圖說的持有成本取自 L1_GPUhr_Hopper、L1_GPUhr_GB300，計價倍數取自 AL_SpendBasis／_Lo／_Hi（倍數，單位不同，不入圖）。"]
    return chart, pts, notes


# ── T4 各世代每百萬 token 的算力成本 ──────────────────────────────

T4_TIERS = ("Astra", "Sol", "Terra", "Luna")


def chart_t4(b: Base):
    cid, unit = "T4", "$/M tok"
    a2 = str(b.cell("Interface", "A2"))                     # Interface 頁首說明：各世代吞吐的驗證狀態
    hop_lim = re.search(r"Hopper 欄的吞吐與營收為保守下界（(模型約為獨立實測的 [\d.–]+ 倍)", a2)
    oth_lim = re.search(r"(GB200、GB300、VR200、Rubin Ultra 欄的吞吐與營收亦屬『未獨立驗證』)", a2)
    ws = b.wb["Cap_In"]
    gens = [(str(ws.cell(299, c).value), num(ws.cell(300, c).value, f"Cap_In row 300 col {c}")) for c in range(3, 7)]   # 世代服務起點
    xtag = tag_of(ws.cell(300, 7).value, "Cap_In!G300")
    hdr_gen, hdr_cost = b.name("IF_HdrGen"), b.name("IF_HdrCost")
    pts, base = [], {}
    for tier in T4_TIERS:
        vals = b.name(f"IF_CostDec_{tier}")
        for short, x in gens:
            for kind, case in (("基準", "基準"), ("區間低", "低成本"), ("區間高", "高成本")):
                i = next(k for k, (g_, c_) in enumerate(zip(hdr_gen, hdr_cost)) if str(g_).startswith(short) and c_ == case)
                v = num(vals[i], f"IF_CostDec_{tier}[{i + 1}]")
                base[(tier, short, kind)] = v
                lim = (f"Interface!A2 原文：「Hopper 欄的吞吐與營收為保守下界（{hop_lim.group(1)}…）」——吞吐偏低，所以本點的單位成本是偏高的上界"
                       if short == gens[0][0] else f"Interface!A2 原文：「{oth_lim.group(1)}」")
                pts.append(pt(cid, f"{tier} 層", short, x, v, unit, kind, "Derived", f"IF_CostDec_{tier}[{i + 1}]（{hdr_gen[i]}／{case}）",
                              f"decode（含思考 token）每百萬 token 成本，經濟口徑、100% 利用率；橫軸＝世代服務起點（Cap_In 第 300 列，{xtag}）；{lim}",
                              label="是" if kind == "基準" and short in (gens[0][0], gens[-1][0]) else ""))
    first, last = gens[0][0], gens[-1][0]
    order = [g_ for g_, _ in gens]
    falling = "，四個層級都逐代下降" if all(base[(t_, a_, "基準")] > base[(t_, b2, "基準")] for t_ in T4_TIERS for a_, b2 in zip(order, order[1:])) else ""
    hold = b.name("IF_HoldEcon")
    h = {s: num(hold[next(k for k, (g_, c_) in enumerate(zip(hdr_gen, hdr_cost)) if str(g_).startswith(s) and c_ == "基準")], "IF_HoldEcon")
         for s, _ in gens}
    hold_txt = "、".join(f"{s} {fmt(v)}" for s, v in h.items())
    chart = {
        "圖號": cid, "標題": "每一代硬體把每百萬 token 的算力成本壓低多少？", "原理類別": "P", "屬性": "最重要", "圖型": "line-log", "單位": unit,
        "讀數": f"{fmt(base[('Sol', last, '基準')])} {unit}",
        "讀數說明": f"{last}、Sol 層基準（低／高成本情境 {fmt(base[('Sol', last, '區間低')])}–{fmt(base[('Sol', last, '區間高')])}）",
        "右軸單位": None,
        "摘要": summary(f"同一個模型放在四代硬體上，每百萬 token 的算力成本（對數軸，全是模型推算）。Sol 層由 {first} 的 {fmt(base[('Sol', first, '基準')])} "
                        f"降到 {last} 的 {fmt(base[('Sol', last, '基準')])}{falling}。限制：{first} 的值偏高、其餘未獨立驗證，降幅被放大。", cid),
        "資料至": f"{b.path.name[:4]}-{b.path.name[4:6]}",
        "圖說": (f"限制：{first} 各點是偏高的上界（活頁簿註明 {first} 吞吐為保守下界，{hop_lim.group(1)}），其餘世代未獨立驗證，"
                 "跨代降幅因此被放大，不可直接讀成「降了幾倍」。"
                 f"圖為同一個模型放在各世代硬體上的每百萬 decode token 算力成本（{unit}；100% 利用率、對數軸），色帶是低／高成本情境；"
                 f"全部是模型推得值，橫軸的世代起點為 {xtag}。各代每 GW 年持有成本（$B）為 {hold_txt}，先降後升。"),
        "內頁錨點": "block2.html",
    }
    notes = ["T4：值取自 Interface 的 IF_CostDec_<層級>（世代 × 成本情境 15 欄；取 Hopper、GB200、GB300、VR200 的基準、低成本、高成本欄），"
             "橫軸取自 Cap_In 第 300 列世代服務起點（表頭第 299 列；Assumed，另有較早／較晚兩列未畫）。Rubin Ultra 沒有服務起點，不畫。"
             "圖說的每 GW 年持有成本取自 IF_HoldEcon 四個世代的基準欄。Interface!A2 註明 Hopper 欄吞吐為保守下界、其餘世代未獨立驗證（原文引在各點備註）；"
             "圖上只放活頁簿的值，不放活頁簿外的修正值。"]
    return chart, pts, notes


# ── T5 公開揭露的 token 用量 ──────────────────────────────────────

T5_OPENAI = ("OpenAI API", ["SRC_DEM_010", "SRC_DEM_011"])      # 基準活頁簿已登錄的兩個時點（B tok/min）
T5_UNIT = "兆 token／月"
MIN_PER_MONTH = 365.25 * 1440 / 12                   # 曆法常數：平均每月分鐘數（43,830）
T5_QUAL = {"超過": "超過 ", "近": "近 ", "約": "約 ", "": ""}


def per_month(v: float, unit: str) -> float:
    """→ 兆（10^12）token／月。B tok/min 以平均每月分鐘數換算；T tok/月 不換算。"""
    if unit == "B tok/min":
        return v * MIN_PER_MONTH / 1000
    if unit == "T tok/月":
        return v
    raise ValueError(f"單位 {unit} 無法換成 {T5_UNIT}：不同單位不可同軸")


def chart_t5(b: Base):
    cid = "T5"
    conv = f"× {fmt(MIN_PER_MONTH)} 分鐘（365.25 日 × 1,440 ÷ 12）÷ 1,000"
    pts, by, skipped, oai_q = [], {}, [], {}
    for r in read_data(VOLUME_CSV):
        if r["公司"] == "OpenAI" and r["單位"] == "B tok/min":      # 對照列：原話的限定詞（基準活頁簿的口徑欄未必帶到）
            oai_q[(r["期間"], float(r["數值"]))] = (T5_QUAL[r["限定詞"]], r["_row"])
        if r["入圖"] != "是":
            if r["公司"] == "Google" and r["單位"] == "T tok/月":
                skipped.append(f"{r['期間']} {T5_QUAL[r['限定詞']]}{fmt(float(r['數值']))}")
            continue
        y, m, _ = parse_date(r["日期"], f"{VOLUME_CSV.name} 第 {r['_row']} 列")
        v = float(r["數值"])
        native = f"{T5_QUAL[r['限定詞']]}{fmt(v)} {r['單位']}"
        calc = f"＝{fmt(v)} {conv}" if r["單位"] == "B tok/min" else "原始單位即每月，不換算"
        p = pt(cid, r["序列"], r["期間"], date_x(y, m), per_month(v, r["單位"]), T5_UNIT, "自揭", "Interested-party",
               f"trend/data/{VOLUME_CSV.name} 第 {r['_row']} 列｜{r['來源網址']}",
               f"原始揭露：{native}（{r['日期']}；口徑：{r['口徑']}）；{calc}。原話與出處：{r['原話']}；來源等級 {r['來源等級']}，讀取日 {r['讀取日']}。"
               "公司自己公布、沒有第二來源")
        p["_q"] = T5_QUAL[r["限定詞"]]
        by.setdefault(r["序列"], []).append(p)
    series, ids = T5_OPENAI
    for src_id in ids:
        r = b.src(src_id)
        if r["單位"] != "B tok/min":
            raise ValueError(f"{src_id} 單位 {r['單位']} 不是 B tok/min")
        y, m, _ = parse_date(r["日期"], src_id)
        scope = str(r["口徑"])
        q = "超過 " if "「超過」" in scope else "近 " if "近（nearly）" in scope else ""      # 來源的限定詞（口徑欄原文）
        v = num(r["數值"], src_id)
        qnote = ""
        if not q and (ym(y, m), v) in oai_q and oai_q[(ym(y, m), v)][0]:
            q, qrow = oai_q[(ym(y, m), v)]
            qnote = f"限定詞「{q.strip()}」取自 trend/data/{VOLUME_CSV.name} 第 {qrow} 列的原話（{src_id} 的口徑欄沒有帶到限定詞）。"
        p = pt(cid, series, ym(y, m), date_x(y, m), per_month(v, r["單位"]), T5_UNIT, "自揭", STANCE_TAG[str(r["立場"])],
               f"算式（build_trend）：{src_id}（數值）{conv}",
               f"原始揭露：{q}{fmt(v)} {r['單位']}（{r['日期']}；口徑：{r['口徑']}）；＝{fmt(v)} {conv}。{r['指標']}；"
               f"出處：{str(r['出處']).split('http')[0].strip('；｜ ')}；來源等級 {r['來源等級']}；Evidence {r['Evidence ID']}。{qnote}公司自己公布、沒有第二來源")
        p["_q"] = q
        by.setdefault(series, []).append(p)
    for ps in by.values():
        ps.sort(key=lambda p: p["x"])
        ps[0]["標籤"] = ps[-1]["標籤"] = "是"
        pts += ps
    rising = all(ps[-1]["值"] > ps[0]["值"] for ps in by.values())
    q = lambda p: p.pop("_q") + fmt(p["值"])
    txt = {s_: (ps[0]["期間"], q(ps[0]), ps[-1]["期間"], q(ps[-1]), len(ps)) for s_, ps in by.items()}
    for p in pts:
        p.pop("_q", None)
    gs, ga, oa = txt["Google 全產品介面"], txt["Google 第一方模型 API"], txt[series]
    chart = {
        "圖號": cid, "標題": "大家實際用掉多少 token？", "原理類別": "P", "屬性": "最需追蹤", "圖型": "line-log", "單位": T5_UNIT, "右軸單位": None,
        "讀數": f"{ga[3]} 兆／月", "讀數說明": f"Google 第一方模型 API，{ga[2]}（由每分鐘處理量換算）；{ga[0]} 為 {ga[1]}；公司自揭",
        "摘要": summary(f"公司自揭的每月 token 量（兆）：Google API {ga[1]}→{ga[3]}、Google 全產品{gs[1]}→{gs[3]}、"
                        f"OpenAI API {oa[1]}→{oa[3]}{'，都在增加' if rising else ''}。限制：口徑不同，不能相加或比大小。", cid),
        "資料至": max(p["期間"] for p in pts),
        "圖說": (f"三條線口徑不同，不連線、不相加：Google 全產品介面（搜尋、Gemini App 等所有產品，公司原本就以每月公布；{gs[4]} 個時點）、"
                 f"Google 第一方模型 API（客戶直接呼叫；{ga[4]} 個時點）、OpenAI API（{oa[4]} 個時點，{oa[2]} 之後沒有找到新的官方數字；"
                 "ChatGPT 的 token 量沒有揭露）。API 兩條線原始單位是每分鐘處理量（B tok/min），本圖以平均每月 "
                 f"{fmt(MIN_PER_MONTH)} 分鐘換成每月，等於假設公布的時點速率維持整個月；原始數字與原話逐點寫在備註與 trend/data/token_volume_disclosures.csv。"
                 "限制：(1) 全部是公司自己公布、沒有第二來源，有呈現成長的誘因；(2)「超過」「近」「約」等限定詞照來源，圖上取該數字本身；"
                 "(3) token 數不等於收入或算力：模型越便宜、思考 token 越多，量就越大；(4) 不代表全市場。"
                 f"未畫：Google 全產品介面 {'、'.join(skipped)}（I/O 2026 回顧時只說「兩年前」，日期不精確）；"
                 "Microsoft 近四季法說只給「Foundry 上年處理量超過 1 兆 token 的客戶數」，沒有總量，不入圖。"),
        "內頁錨點": "governance.html",
    }
    notes = ["T5：Google 兩條線取自 trend/data/token_volume_disclosures.csv（Alphabet 各季法說 CEO 講稿與 I/O 講稿，官方部落格逐筆讀取）；"
             "OpenAI API 取自基準活頁簿 SRC_DEM_010、SRC_DEM_011。全部是公司自揭（空心點）、標記 Interested-party。"
             f"單位統一為兆（10^12）token／月：B tok/min {conv}（本程式換算，算式逐點寫在備註）；Google 全產品介面原本就是每月，不換算。"
             "SRC_DEM_013（Epoch 由算力推估的每日 token 區間）是第三方推估、SRC_DEM_088（Codex 每日 token，等級 3）口徑不同，本輪都不畫。"]
    return chart, pts, notes


# ── 組裝、寫檔、核對 ───────────────────────────────────────────────

def build(b: Base, seed: list[dict]):
    charts, points, notes = [], [], [
        "橫軸 x 只決定點的位置：年度與季度資料放在期末（2025 年度＝2026.0），月頻的牌價、租價與用量放在該月（年＋(月−1)/12），T4 放在世代服務起點。",
        "摘要、圖說與讀數裡的數字由 trend/build_trend.py 在產生時從基準活頁簿、種子檔與 trend/data/ 的原始資料格式化寫入，--verify 重新產生後逐欄比對；"
        "trend/data/ 的點另由一段獨立的程式從原始檔重算。外部資料不寫進基準活頁簿。"]
    for fn in (lambda: chart_t1(b, seed), lambda: chart_t2(b), lambda: chart_t3(b), lambda: chart_t4(b), lambda: chart_t5(b)):
        c, p, n = fn()
        charts.append(c)
        points += p
        notes += n
    for p in points:                                        # 種子檔沒有 v1.1 的三欄：補空白
        for col in ("軸", "畫法", "標籤"):
            p.setdefault(col, "")
    return charts, points, notes


def check_openai(seed: list[dict], b: Base, path: Path) -> list[str]:
    """種子檔的 T1 點對回 OpenAI 個股模型 PxQ 頁；另核對 2025 主值與每 GW 持有成本和基準活頁簿一致。"""
    errs = []
    owb = openpyxl.load_workbook(path, data_only=True)
    ws = owb["PxQ"]
    n = 0
    snap = str(owb["TK_Link"]["B4"].value)
    for r in seed:
        if OPENAI_SRC.match(r["來源"]) and f"Tokenomics 快照為 {snap}（TK_Link!B4）" not in r["備註"]:
            errs.append(f"{r['圖號']}／{r['序列']}／{r['期間']}／{r['性質']}：備註寫的 Tokenomics 快照版號 ≠ TK_Link!B4 {snap}")
    for r in seed:
        m = OPENAI_SRC.match(r["來源"])
        if not m:
            continue
        n += 1
        if m.group(1) != Path(path).name:
            errs.append(f"種子檔寫的檔名 {m.group(1)} ≠ 提供的 {Path(path).name}（現行檔換版時請更新 trend/seed_actuals.csv）")
        v = ws[m.group(2)].value
        if not same(v, r["值"]):
            errs.append(f"{r['圖號']}／{r['序列']}／{r['期間']}／{r['性質']}：種子檔 {r['值']!r} ≠ PxQ!{m.group(2)} {v!r}")
    if not n:
        errs.append("種子檔沒有任何取自 OpenAI 個股模型的點")
    if not same(ws["F12"].value, b.one("L1_PayRatio25")):
        errs.append(f"2025 回本比：PxQ!F12 {ws['F12'].value!r} ≠ 基準活頁簿 L1_PayRatio25 {b.one('L1_PayRatio25')!r}")
    hold, gens, cost = b.name("IF_HoldEcon"), b.name("IF_HdrGen"), b.name("IF_HdrCost")
    for row in range(39, 43):                                # PxQ 第二節：各世代每 GW 年持有成本（OpenAI 模型抄錄的 Tokenomics 快照）
        gen = ws.cell(row, 3).value
        v = next(h for h, g_, c_ in zip(hold, gens, cost) if g_ == gen and c_ == "基準")
        if not same(ws.cell(row, 4).value, v):
            errs.append(f"OpenAI 模型抄錄的 {gen} 每 GW 持有成本 {ws.cell(row, 4).value!r} ≠ 現行基準 IF_HoldEcon {v!r}（OpenAI 模型的快照已舊）")
    print(f"OpenAI 個股模型對回：{n} 點｜2025 主值與 4 個世代持有成本和現行基準比對｜不符 {len(errs)}")
    return errs


def same(a, b_) -> bool:
    if isinstance(a, (int, float)) and isinstance(b_, (int, float)) and not isinstance(a, bool):
        return abs(a - b_) <= 1e-11 * max(1.0, abs(a), abs(b_))
    return ("" if a is None else a) == ("" if b_ is None else b_)


def locate(b: Base, source: str):
    """獨立於產生程式的對回：只看來源欄的定位字串，到基準活頁簿取值。回傳 (種類, 值)；無法直接定位者回傳 (種類, None)。"""
    if OPENAI_SRC.match(source):
        return "OpenAI 個股模型", None
    if source.startswith("算式"):
        return "算式", None
    if source.startswith("trend/data/"):
        return "外部資料檔", None
    m = re.match(r"(SRC_[A-Z]+_\d+)（(數值|低|高|備註欄換算值|口徑欄換算值)）", source)
    if m:
        return "SRC 列", src_value(b.src(m.group(1)), m.group(2), m.group(1))
    m = re.match(r"([A-Za-z_0-9]+)!([A-Z]+\d+)", source)
    if m:
        return "儲存格", b.cell(m.group(1), m.group(2))
    m = re.match(r"([A-Za-z][A-Za-z0-9_]*)(?:\[(\d+)\])?", source)
    if m and m.group(1) in b.wb.defined_names:
        vals = b.name(m.group(1))
        return "具名範圍", vals[int(m.group(2)) - 1] if m.group(2) else (vals[0] if len(vals) == 1 else None)
    raise ValueError(f"來源欄無法定位：{source!r}")


def recompute_external(b: Base) -> dict:
    """獨立於 chart_t2／t3／t5 的重算：只讀 trend/data/ 的原始檔（T2 另讀三個權重格），回傳 {(圖號, 序列, 期間): 值}。"""
    out = {}
    # T3：週 → 月平均 → 三個月移動平均
    wk = {}
    with open(GPU_CSV, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            wk.setdefault((r["gpu_slug"], r["date"][:7]), []).append(float(r["provider_median_price"]))
    avg = {k: sum(v) / len(v) for k, v in wk.items()}
    for slug, name, _ in T3_MODELS:
        ms = sorted(m for g_, m in avg if g_ == slug)
        for a_, b2, c_ in zip(ms, ms[1:], ms[2:]):
            out[("T3", name, c_)] = (avg[(slug, a_)] + avg[(slug, b2)] + avg[(slug, c_)]) / 3
    # T2：月底有效牌價 × 參考請求權重（直接讀儲存格，不經具名範圍）
    isl, osl, chi = b.cell("Serving", "D23"), b.cell("Serving", "D24"), b.cell("Cap_In", "C13")
    with open(PRICE_CSV, encoding="utf-8-sig", newline="") as f:
        prices = list(csv.DictReader(f))
    end = max(r["日期"] for r in prices)[:7]
    for key, series in T2_LINES:
        ev = sorted((r for r in prices if r["線"] == key), key=lambda r: r["日期"])
        for mth in months(ev[0]["日期"][:7], end):
            cur = [r for r in ev if r["日期"][:7] <= mth][-1]
            if cur["快取輸入價"].strip():
                i_, c_, o_ = float(cur["輸入價"]), float(cur["快取輸入價"]), float(cur["輸出價"])
                out[("T2", series, mth)] = (isl * (1 - chi) * i_ + isl * chi * c_ + osl * o_) / (isl + osl)
    # T5：單位換算
    with open(VOLUME_CSV, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["入圖"] == "是":
                v = float(r["數值"])
                out[("T5", r["序列"], r["期間"])] = v * 43830 / 1000 if r["單位"] == "B tok/min" else v
    return out


def verify(b: Base, seed: list[dict], trend_path: Path, openai: Path | None) -> int:
    errs = []
    t = load_trend(str(trend_path))
    if t["meta"].get("基準活頁簿") != b.path.name:
        errs.append(f"趨勢活頁簿記錄的基準 {t['meta'].get('基準活頁簿')!r} ≠ 現行 {b.path.name}（基準升版後須重產）")
    got = [p for c in t["charts"] for p in c["points"]]
    # 一、逐點獨立對回：依來源欄到基準活頁簿取值
    counts = {}
    for p in got:
        tagp = f"{p['圖號']}／{p['序列']}／{p['期間']}／{p['性質']}"
        try:
            kind, v = locate(b, str(p["來源"]))
        except Exception as ex:
            errs.append(f"{tagp}：{ex}")
            continue
        counts[kind] = counts.get(kind, 0) + 1
        if kind in ("SRC 列", "儲存格", "具名範圍"):
            if v is None or not same(v, p["值"]):
                errs.append(f"{tagp}：趨勢活頁簿 {p['值']!r} ≠ 基準活頁簿 {p['來源']} {v!r}")
    # 一之二、trend/data/ 的點：由原始檔獨立重算（T3 月平均與 3MA、T2 參考請求單價、T5 單位換算）
    ext = recompute_external(b)
    seen = set()
    for p in got:
        if not str(p["來源"]).startswith("trend/data/"):
            continue
        key = (p["圖號"], p["序列"], p["期間"])
        seen.add(key)
        if key not in ext or not same(ext[key], p["值"]):
            errs.append(f"{'／'.join(key)}：趨勢活頁簿 {p['值']!r} ≠ 由 trend/data/ 重算 {ext.get(key)!r}")
    for key in sorted(set(ext) - seen):
        errs.append(f"{'／'.join(key)}：trend/data/ 算得出這一點，但趨勢活頁簿沒有")
    # 二、重新產生後逐欄比對（涵蓋算式點、x、標記、備註、圖卡文字）
    charts, points, _ = build(b, seed)
    if len(points) != len(got):
        errs.append(f"點數不同：趨勢活頁簿 {len(got)}、重新產生 {len(points)}")
    for want, have in zip(points, got):
        for col in POINT_COLS:
            if not same(want[col], have[col]):
                errs.append(f"{want['圖號']}／{want['序列']}／{want['期間']}／{want['性質']}「{col}」：趨勢活頁簿 {have[col]!r} ≠ 重新產生 {want[col]!r}")
    if [c["圖號"] for c in charts] != [c["圖號"] for c in t["charts"]]:
        errs.append("圖號清單不同")
    for want, have in zip(charts, t["charts"]):
        for col in CHART_COLS:
            if not same(want[col], have[col]):
                errs.append(f"{want['圖號']} 圖卡「{col}」：趨勢活頁簿 {have[col]!r} ≠ 重新產生 {want[col]!r}")
    if openai:
        errs += check_openai(seed, b, openai)
    # 三、v2.0 五張表：Trend_TableCells 逐格重讀來源重算；再重新產生表，逐欄比對 Trend_TableRows
    errs += verify_tables(trend_path, t, charts)
    for e in errs:
        print("ERROR", e)
    print(f"verify：{trend_path.name} 對 {b.path.name}｜{len(got)} 點｜" + "、".join(f"{k} {v}" for k, v in sorted(counts.items())) +
          f"｜OpenAI 個股模型點{'已' if openai else '未'}對回原檔｜ERROR {len(errs)}")
    return 1 if errs else 0


CM_ROOT = ROOT.parent / "company-models"


def t1_reading(charts) -> str:
    return next(c["讀數"] for c in charts if c["圖號"] == "T1")


def verify_tables(trend_path: Path, t: dict, charts) -> list[str]:
    from build_tables import build_tables, recheck_cells
    from trend_svg import TROW_COLS, TABLE_COLS
    errs = []
    if not t.get("tables"):
        return ["v2.0：趨勢活頁簿沒有 Trend_Tables"]
    wb = openpyxl.load_workbook(trend_path, data_only=True)
    if "Trend_TableCells" not in wb.sheetnames:
        return ["v2.0：趨勢活頁簿沒有 Trend_TableCells"]
    hdr, *body = list(wb["Trend_TableCells"].iter_rows(values_only=True))
    cells = [dict(zip(hdr, r)) for r in body if r and r[0]]
    errs += recheck_cells(cells, CM_ROOT)
    tabs, trows, intro, _ = build_tables(CM_ROOT, t1_reading(charts))
    have = [r for x in t["tables"] for r in x["rows"]]
    if len(have) != len(trows):
        errs.append(f"表列數不同：活頁簿 {len(have)}、重新產生 {len(trows)}")
    for want, got in zip(trows, have):
        for col in TROW_COLS:
            if not same(want.get(col), got.get(col)):
                errs.append(f"{want['表號']}／第 {want['列序']} 列「{col}」：活頁簿 {got.get(col)!r} ≠ 重新產生 {want.get(col)!r}")
    for want, got in zip(tabs, t["tables"]):
        for col in TABLE_COLS:
            if not same(want.get(col), got.get(col)):
                errs.append(f"{want['表號']}「{col}」：活頁簿與重新產生不同")
    if t["meta"].get("導讀") != intro:
        errs.append("導讀與重新產生不同")
    print(f"verify 表：{len(cells)} 個數字格逐格重算、{len(have)} 列逐欄比對｜ERROR {len(errs)}")
    return errs


def write_cells_sheet(path: Path, cells: list[dict]):
    wb = openpyxl.load_workbook(path)
    ws = wb.create_sheet("Trend_TableCells")
    cols = ["表號", "列序", "欄", "值", "算式", "來源"]
    ws.append(cols)
    for c in cells:
        ws.append([c[k] for k in cols])
    wb.save(path)


def main():
    ap = argparse.ArgumentParser(description="Tokenomics 趨勢活頁簿：產生與核對")
    ap.add_argument("--base", type=Path, help="基準活頁簿（預設 model/CURRENT）")
    ap.add_argument("--seed", type=Path, default=SEED)
    ap.add_argument("--openai-xlsx", type=Path, help="company-models openai/dist/ 現行的 OpenAI收支模型 xlsx（對回 T1 比值點）")
    ap.add_argument("--verify", nargs="?", const="CURRENT", metavar="趨勢活頁簿", help="核對（預設 trend/CURRENT 指向的檔）")
    ap.add_argument("--date", default=dt.date.today().strftime("%Y%m%d"), help="檔名日期 YYYYMMDD")
    ap.add_argument("--serial", type=int, default=1, help="同一基準版號下的趨勢序號 t<N>")
    a = ap.parse_args()
    base = a.base or ROOT / "model" / (ROOT / "model" / "CURRENT").read_text(encoding="utf-8").strip()
    b = Base(base)
    seed = read_seed(a.seed)
    if a.verify:
        path = TREND_DIR / (TREND_DIR / "CURRENT").read_text(encoding="utf-8").strip() if a.verify == "CURRENT" else Path(a.verify)
        sys.exit(verify(b, seed, path, a.openai_xlsx))
    if a.openai_xlsx:
        errs = check_openai(seed, b, a.openai_xlsx)
        if errs:
            print(*("ERROR " + e for e in errs), sep="\n")
            sys.exit(1)
    charts, points, notes = build(b, seed)
    from build_tables import build_tables
    tables, trows, intro, cells = build_tables(CM_ROOT, t1_reading(charts))
    notes = notes + ["v2.0 五張表（2026-12-15）：表上數字取自文字資料庫名稱快照 data/results/names_snapshot.json、結果表與輸入表 data/*/、"
                     "company-models 兩家個股模型 dist 活頁簿 PL 頁；Trend_TableCells 逐格記來源與算式，--verify 逐格重算。"
                     "五張圖仍由 v22.6 活頁簿產生（圖的資料在重建後未變；T1 讀 OpenAI 個股模型 PxQ 頁）。"]
    ver = re.search(r"_(v[\d.]+)\.xlsx$", b.path.name).group(1)
    name = f"{a.date}_{LAYER}_Trend_{ver}-t{a.serial}.xlsx"
    write_trend_xlsx(str(TREND_DIR / name), LAYER, b.path.name, charts, points, notes, tables=tables, table_rows=trows, intro=intro)
    write_cells_sheet(TREND_DIR / name, cells)
    (TREND_DIR / "CURRENT").write_text(name + "\n", encoding="utf-8")
    print(f"已寫 trend/{name}（{len(charts)} 張圖、{len(points)} 點；基準 {b.path.name}）；trend/CURRENT 已更新")
    for c in charts:
        n = [p for p in points if p["圖號"] == c["圖號"]]
        kinds = {}
        for p in n:
            kinds[p["性質"]] = kinds.get(p["性質"], 0) + 1
        print(f"  {c['圖號']} {c['原理類別']}／{c['屬性']}｜{len(n)} 點（" + "、".join(f"{k} {v}" for k, v in kinds.items()) + f"）｜讀數 {c['讀數']}")


if __name__ == "__main__":
    main()
