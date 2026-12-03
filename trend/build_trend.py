#!/usr/bin/env python3
"""Tokenomics 首頁趨勢帶的趨勢活頁簿產生與核對程式。

規格：repo YinchenChang/company-models `docs/plan/nomics趨勢圖規格.md`（v1.0，2026-12-03）；
同時適用同 repo `docs/plan/高不確定性預估工作原則.md`（證據到哪裡，判斷到哪裡）。

用法：
    python3 trend/build_trend.py                      # 讀 model/CURRENT ＋ trend/seed_actuals.csv → 寫趨勢活頁簿與 trend/CURRENT
    python3 trend/build_trend.py --openai-xlsx <路徑>  # 另把種子檔的 T1 比值點對回 OpenAI 個股模型 PxQ 頁（不同即停）
    python3 trend/build_trend.py --verify             # 把現行趨勢活頁簿逐點對回基準活頁簿（不同即結束碼 1）
    python3 trend/build_trend.py --verify --openai-xlsx <路徑>   # 一併對回 T1 的比值點

資料規則（每一點只有三種來源，來源欄逐點寫明）：
 (a) 現行基準活頁簿（model/CURRENT；openpyxl data_only 讀 LibreOffice 重算後存下的值）：具名範圍或「工作表!儲存格」。
 (b) 同一活頁簿 SRC_* 工作表已登錄、帶日期的證據列：SRC 編號。
 (c) T1 的 2026 回本比值：company-models 的 OpenAI 個股模型 PxQ 頁（展示層並列，不寫進 Tokenomics 基準）；
     值抄在 trend/seed_actuals.csv，每列寫明檔名與儲存格，--openai-xlsx 對回原檔。
本程式不估計、不內插、不回填活頁簿沒有登錄的歷史價格。唯一的計算是 T2「基準 g 延伸」
（最新中階單價 ×（1＋g）^年數；g 與其低／高取自 Cap_In），點標 Derived、來源欄寫算式。
本檔不含任何價格、規格或比例參數：圖卡文字裡的數字全部在執行時由活頁簿格式化。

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
from trend_svg import CHART_COLS, POINT_COLS, fmt, load_trend  # noqa: E402
from trend_xlsx import write_trend_xlsx  # noqa: E402

LAYER = "Tokenomics"
SEED = TREND_DIR / "seed_actuals.csv"
SEED_COLS = ["圖號", "序列", "期間", "x", "值", "單位", "性質", "標記", "來源", "備註"]
OPENAI_SRC = re.compile(r"^company-models openai/dist/(\S+) PxQ!([A-Z]+\d+)")
STANCE_TAG = {"利害關係方": "Interested-party"}      # SRC 立場欄 → 標記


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


def pt(chart, series, period, x, value, unit, kind, tag, source, note=""):
    return {"圖號": chart, "序列": series, "期間": period, "x": x, "值": value, "單位": unit, "性質": kind, "標記": tag,
            "來源": source, "備註": note}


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


# ── T2 中階 token 牌價 ────────────────────────────────────────────

def chart_t2(b: Base):
    cid, unit = "T2", "$/M"
    hist = "各代中階模型（參考請求、表列未折扣）"
    ws = b.wb["Cap_In"]
    pts, names = [], []
    for r in (258, 259, 260):                               # Cap_In J-3：2025 中階牌價三列
        label, text = str(ws.cell(r, 1).value), str(ws.cell(r, 7).value)
        model = re.search(r"：(.+?)（", label).group(1)
        y, m, _ = parse_date(re.search(r"（(\d{4}-\d{2})", text).group(1), f"Cap_In!G{r}")
        names.append(model)
        pts.append(pt(cid, hist, model.replace("GPT-", ""), date_x(y, m), num(ws.cell(r, 3).value, f"Cap_In!C{r}"), unit, "基準",
                      tag_of(ws.cell(r, 6).value, f"Cap_In!F{r}"), f"Cap_In!C{r}",
                      f"{model}；適用期間：2025 年在線 {fmt(num(ws.cell(r, 4).value, f'Cap_In!D{r}'))} 個月（Cap_In!D{r}）；說明欄原文：{text}。"
                      "x 取該模型在 2025 觀察窗內的第一個月，不是起售月；橫軸為等距類別。"
                      "承重輸入：牌價（等級 3）、參考請求形狀與快取命中率（Assumed）；活頁簿沒有輸出層低／高，未畫區間"))
    sol = str(ws.cell(47, 1).value)                         # Cap_In F 節：現行中階層級模型與價格日期
    y0, m0, d0 = parse_date(ws.cell(47, 11).value, "Cap_In!K47")
    p0 = num(ws.cell(261, 3).value, "Cap_In!C261")
    names.append(sol)
    pts.append(pt(cid, hist, sol.replace("GPT-", ""), date_x(y0, m0), p0, unit, "基準", tag_of(ws.cell(261, 6).value, "Cap_In!F261"),
                  "Cap_In!C261", f"{sol}；適用期間：{ym(y0, m0)}-{d0:02d} 牌價快照（Cap_In!K47；無在線月數）；＝IF_PriceRef_Sol ÷（1 − B4_Disc）。"
                                 "橫軸為等距類別。承重輸入：分項牌價為官方價目（SRC_PRC_006／049／008，Verified），"
                                 "請求形狀與快取命中率為 Assumed；活頁簿沒有輸出層低／高，未畫區間"))
    g = {k: num(ws.cell(226, c).value, f"Cap_In!{col}226") for k, c, col in (("基準", 3, "C"), ("區間低", 4, "D"), ("區間高", 5, "E"))}
    ext = f"基準 g 延伸（每年 {pct(g['基準'])}；區間 {pct(g['區間低'])}～{pct(g['區間高'])}）"
    gtag = tag_of(ws.cell(226, 6).value, "Cap_In!F226")
    for n in (1, 2):                                        # 只往後延伸兩年：再遠的點全由假設決定
        for kind, col in (("基準", "C"), ("區間低", "D"), ("區間高", "E")):
            pts.append(pt(cid, ext, f"+{n} 年", date_x(y0 + n, m0), p0 * (1 + g[kind]) ** n, unit, kind, "Derived",
                          f"算式（build_trend）：Cap_In!C261 ×（1＋Cap_In!{col}226）^{n}",
                          f"不是活頁簿的儲存格：由 {sol} 快照單價依 g 複利延伸 {n} 年；g 的標記為 {gtag}，承重輸入，新牌價出來即以實績取代"))
    gnote = str(ws.cell(226, 7).value)
    reg = re.search(r"三家合併各自截距回歸 (−[\d.]+%／年)；分廠商 OpenAI (−[\d.]+%)", gnote)       # Cap_In!G226 原文
    a25, a25lo, a25hi = (num(b.one(n), n) for n in ("CAP_Px25_Astra", "CAP_Px25_Astra_Lo", "CAP_Px25_Astra_Hi"))
    a26 = num(b.cell("Price_Frontier", "E24"), "Price_Frontier!E24")
    chart = {
        "圖號": cid, "標題": "中階 token 的牌價還在跌嗎？", "原理類別": "I", "屬性": "最需追蹤", "圖型": "stack", "單位": unit,
        "讀數": f"{fmt(p0)} $/M", "讀數說明": f"{ym(y0, m0)} 快照（{sol}；參考請求、表列未折扣）", "資料至": ym(y0, m0),
        "圖說": (f"同一個參考請求在各代中階模型的表列單價；橫軸是等距類別，不是時間比例。2025 年的 {len(names) - 1} 根為牌價等級 3、待一手確認，"
                 f"{len(names)} 根都未畫區間（請求形狀是假設），而且本身不單調。右邊 2 根是基準 g 的延伸，不是實績；"
                 f"g 不是由這 {len(names)} 根推得，是活頁簿的三家合併回歸 {reg.group(1)}（OpenAI 單獨 {reg.group(2)}；Cap_In!G226）。"
                 f"旗艦層方向相反：2025 年度 {fmt(a25)}（{fmt(a25lo)}–{fmt(a25hi)}）→ {ym(y0, m0)} 快照 {fmt(a26)}。"),
        "內頁錨點": "block4.html",
    }
    notes = ["T2：四根歷史柱取自 Cap_In J-3（第 258–261 列，參考請求混合單價、表列未折扣）；2025 三列活頁簿標「Derived（輸入；牌價等級 3）」，"
             "不是等級 1 的官方價目，所以性質標基準、不標實績。圖型用 stack 只是為了讓兩個序列各用一種顏色、柱寬相同（每個期間只有一個序列有值，沒有堆疊）。",
             "T2 的 g 延伸是本程式的計算（Cap_In!C261 ×（1＋g）^n，n＝1、2；g 取 Cap_In!C226、低 D226、高 E226），點標 Derived。"
             "圖說的旗艦層數字取自 CAP_Px25_Astra／_Lo／_Hi 與 Price_Frontier!E24，單位相同但量級不同，不入圖。"]
    return chart, pts, notes


# ── T3 GPU 租價 ───────────────────────────────────────────────────

# 取哪一家的規則：同機型有多家時一律取 Verda（五個機型都有掛牌、單位本來就是 $/GPU-hr，口徑一致）；
# Verda 沒有掛牌的 GB200 取 CoreWeave。其他家的同機型值寫在圖說作範圍（T3_OTHERS）。新增月度證據時在此加列。
T3_ROWS = [("SRC_PRC_057", "數值"), ("SRC_PRC_058", "數值"), ("SRC_PRC_001", "備註欄換算值"), ("SRC_PRC_059", "數值"),
           ("SRC_PRC_060", "數值"), ("SRC_PRC_061", "數值")]
T3_OTHERS = [("SRC_PRC_062", "數值"), ("SRC_PRC_063", "數值"), ("SRC_PRC_052", "口徑欄換算值")]


def src_value(row: dict, field: str, src_id: str) -> float:
    """SRC 列的值：數值／低／高欄，或備註欄裡活頁簿已寫好的每 GPU 換算值（本程式不自己除）。"""
    if field in ("備註欄換算值", "口徑欄換算值"):
        m = re.search(r"＝\s*([\d.]+)\s*\$/GPU-hr", str(row.get(field[:2]) or ""))
        if not m:
            raise ValueError(f"{src_id} {field[:3]}沒有每 GPU 換算值")
        return float(m.group(1))
    return num(row[field], f"{src_id} {field}")


def chart_t3(b: Base):
    cid, unit = "T3", "$/GPU-hr"
    pts = []
    for src_id, field in T3_ROWS:
        r = b.src(src_id)
        y, m, d = parse_date(r["日期"], src_id)
        seen = ""
        if "讀取" in str(r["出處"]) and re.match(r"\d{4}-\d{2}-\d{2}", str(r["審查日"] or "")):
            ry, rm, rd = parse_date(r["審查日"], src_id)        # 日期欄是轉述時的首見月；出處已改為直接讀官方價目，審查日＝讀取日
            if (ry, rm) != (y, m) and f"{ry:04d}-{rm:02d}-{rd:02d} 讀取" in str(r["出處"]):
                seen = f"；{ym(y, m)} 首見於轉述，{ry:04d}-{rm:02d}-{rd:02d} 讀官方價目確認，值不變（依該列出處欄、審查日與備註欄的升級紀錄）"
                y, m, d = ry, rm, rd
        target = str(r["適用對象"])
        mm = re.match(r"(.+?)（(.+?)）", target)             # 「B300（Verda）」→ 機型、供應商
        model, vendor = (mm.group(1).split()[0], mm.group(2)) if mm else (target, "")
        tag = STANCE_TAG[str(r["立場"])]
        kind = "實績" if r["來源等級"] == 1 else "自揭"        # 官方價目、來源等級 1：牌價本身即事實
        note = f"{r['指標']}；口徑：{r['口徑']}；來源等級 {r['來源等級']}、立場 {r['立場']}；Evidence {r['Evidence ID']}{seen}"
        if field == "備註欄換算值":
            tag = "Derived"
            note += f"；原值 {fmt(num(r['數值'], src_id))} {r['單位']}，每 GPU 值取活頁簿備註欄已寫的換算，不是本程式另算"
        pts.append(pt(cid, f"{model}（{vendor} 隨需）", ym(y, m), date_x(y, m, d), src_value(r, field, src_id), unit, kind, tag,
                      f"{src_id}（{field}）", note))
    top = max(pts, key=lambda p: (p["x"], p["值"]))
    per_series = max(sum(1 for q in pts if q["序列"] == p["序列"]) for p in pts)
    others = []
    for src_id, field in T3_OTHERS:
        r = b.src(src_id)
        mm = re.match(r"(?:HGX )?(.+?)（(.+?)）", str(r["適用對象"]))
        others.append(f"{mm.group(2)} {mm.group(1)} {fmt(src_value(r, field, src_id))}")
    hop, gb3 = (num(b.one(n), n) for n in ("L1_GPUhr_Hopper", "L1_GPUhr_GB300"))
    sb, sblo, sbhi = (num(b.one(n), n) for n in ("AL_SpendBasis", "AL_SpendBasis_Lo", "AL_SpendBasis_Hi"))
    chart = {
        "圖號": cid, "標題": "租一顆 GPU 一小時要多少錢？", "原理類別": "I", "屬性": "最需追蹤", "圖型": "bar", "單位": unit,
        "讀數": f"{fmt(top['值'])} $/GPU-hr", "讀數說明": f"{top['序列']}，{top['期間']}；單一供應商的掛牌價", "資料至": max(p["期間"] for p in pts),
        "圖說": (f"各機型的官方隨需掛牌價（不含承諾用量與長約折扣），每個機型只取一家、只有 {per_series} 個時點，還沒有趨勢，之後每月補點。"
                 f"同活頁簿其他家的同機型值：{'、'.join(others)}。"
                 f"對照：模型的每 GPU 小時持有成本為 Hopper {fmt(hop)}、GB300 {fmt(gb3)}；計價倍數基準 {fmt(sb)}（{fmt(sblo)}–{fmt(sbhi)}）。"),
        "內頁錨點": "governance.html",
    }
    notes = ["T3：取自 SRC_Price 的隨需牌價列。取哪一家的規則：同機型有多家時一律取 Verda（五個機型都有掛牌、單位本來就是 $/GPU-hr，口徑一致），"
             "Verda 沒有掛牌的 GB200 取 CoreWeave（SRC_PRC_001 原值是 4 顆 GPU 執行個體的 $/hr，每 GPU 值取該列備註欄已寫的換算；"
             "日期欄 2026-05 是轉述時的首見月，點畫在直接讀官方價目的審查日）。其他家的同機型值（SRC_PRC_062、063 Nebius；"
             "SRC_PRC_052 CoreWeave H200，每 GPU 值取口徑欄已寫的換算）只寫在圖說作範圍。spot 列（SRC_PRC_053–056）活頁簿沒有每 GPU 換算值，不畫。"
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
                              f"decode（含思考 token）每百萬 token 成本，經濟口徑、100% 利用率；橫軸＝世代服務起點（Cap_In 第 300 列，{xtag}）；{lim}"))
    first, last = gens[0][0], gens[-1][0]
    hold = b.name("IF_HoldEcon")
    h = {s: num(hold[next(k for k, (g_, c_) in enumerate(zip(hdr_gen, hdr_cost)) if str(g_).startswith(s) and c_ == "基準")], "IF_HoldEcon")
         for s, _ in gens}
    hold_txt = "、".join(f"{s} {fmt(v)}" for s, v in h.items())
    chart = {
        "圖號": cid, "標題": "每一代硬體把每百萬 token 的算力成本壓低多少？", "原理類別": "P", "屬性": "最重要", "圖型": "line-log", "單位": unit,
        "讀數": f"{fmt(base[('Sol', last, '基準')])} {unit}",
        "讀數說明": f"{last}、Sol 層基準（低／高成本情境 {fmt(base[('Sol', last, '區間低')])}–{fmt(base[('Sol', last, '區間高')])}）",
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

T5_ROWS = [("OpenAI API", "SRC_DEM_010"), ("OpenAI API", "SRC_DEM_011"), ("Google 第一方模型 API", "SRC_DEM_091")]


def chart_t5(b: Base):
    cid, unit = "T5", "B tok/min"
    pts, qual = [], {}
    for series, src_id in T5_ROWS:
        r = b.src(src_id)
        if r["單位"] != unit:
            raise ValueError(f"{src_id} 單位 {r['單位']} 不是 {unit}：不同單位不可同軸")
        y, m, d = parse_date(r["日期"], src_id)
        scope = str(r["口徑"])
        qual[src_id] = "超過 " if "「超過」" in scope else "近 " if "近（nearly）" in scope else ""      # 來源的限定詞（口徑欄原文）
        pts.append(pt(cid, series, ym(y, m), date_x(y, m, d), num(r["數值"], src_id), unit, "自揭", STANCE_TAG[str(r["立場"])],
                      f"{src_id}（數值）", f"{r['指標']}；口徑：{r['口徑']}；出處：{str(r['出處']).split('http')[0].strip('；｜ ')}；"
                                         f"來源等級 {r['來源等級']}；Evidence {r['Evidence ID']}"))
    oa = [p for p in pts if p["序列"] == T5_ROWS[0][0]]
    last, first, other = oa[-1], oa[0], pts[-1]
    q = lambda p: qual[p["來源"].split("（")[0]] + fmt(p["值"])
    chart = {
        "圖號": cid, "標題": "大家實際用掉多少 token？", "原理類別": "P", "屬性": "最需追蹤", "圖型": "line", "單位": unit,
        "讀數": f"{q(last)} B tok/min", "讀數說明": f"OpenAI API，{last['期間']} 時點值（{first['期間']} 為 {q(first)}）；限定詞照來源",
        "資料至": max(p["期間"] for p in pts),
        "圖說": (f"只涵蓋 OpenAI 與 Google 兩家的 API 每分鐘處理量，都是公司自己公布、沒有第二來源，不代表全市場。"
                 f"OpenAI 只有 {len(oa)} 個時點（{q(first)} → {q(last)}），ChatGPT 的 token 量沒有揭露；"
                 f"Google 只有 {other['期間']} 一點（{q(other)}），兩家口徑不同，不可連成一條線。"),
        "內頁錨點": "governance.html",
    }
    notes = ["T5：取自 SRC_Demand 單位為 B tok/min 的三列，單位相同，不做換算。SRC_DEM_013（Epoch 由算力推估的每日 token 區間）是第三方推估、"
             "SRC_DEM_088（Codex 每日 token，等級 3、原始出處待查）單位不同，本輪都不畫。"]
    return chart, pts, notes


# ── 組裝、寫檔、核對 ───────────────────────────────────────────────

def build(b: Base, seed: list[dict]):
    charts, points, notes = [], [], [
        "橫軸 x 只決定點的位置：年度與季度資料放在期末（2025 年度＝2026.0），帶日期的牌價與用量放在該日（只有月份時放月初），T4 放在世代服務起點。",
        "圖說與讀數裡的數字由 trend/build_trend.py 在產生時從基準活頁簿（T1 另含種子檔）格式化寫入，--verify 重新產生後逐欄比對。"]
    for fn in (lambda: chart_t1(b, seed), lambda: chart_t2(b), lambda: chart_t3(b), lambda: chart_t4(b), lambda: chart_t5(b)):
        c, p, n = fn()
        charts.append(c)
        points += p
        notes += n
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
        return abs(a - b_) <= 1e-12 * max(1.0, abs(a), abs(b_))
    return ("" if a is None else a) == ("" if b_ is None else b_)


def locate(b: Base, source: str):
    """獨立於產生程式的對回：只看來源欄的定位字串，到基準活頁簿取值。回傳 (種類, 值)；無法直接定位者回傳 (種類, None)。"""
    if OPENAI_SRC.match(source):
        return "OpenAI 個股模型", None
    if source.startswith("算式"):
        return "算式", None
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
    for e in errs:
        print("ERROR", e)
    print(f"verify：{trend_path.name} 對 {b.path.name}｜{len(got)} 點｜" + "、".join(f"{k} {v}" for k, v in sorted(counts.items())) +
          f"｜OpenAI 個股模型點{'已' if openai else '未'}對回原檔｜ERROR {len(errs)}")
    return 1 if errs else 0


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
    ver = re.search(r"_(v[\d.]+)\.xlsx$", b.path.name).group(1)
    name = f"{a.date}_{LAYER}_Trend_{ver}-t{a.serial}.xlsx"
    write_trend_xlsx(str(TREND_DIR / name), LAYER, b.path.name, charts, points, notes)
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
