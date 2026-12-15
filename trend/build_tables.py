#!/usr/bin/env python3
"""Tokenomics 頁首「五張表」與導讀（nomics 規格 v2.0，2026-12-15）。

由 trend/build_trend.py 呼叫：build_tables(...) 回傳 (tables, table_rows, intro, cells)。
資料規則（每一格只有三種來源，Trend_TableCells 逐格寫明，--verify 以 recheck_cells 另行重讀對回）：
 (a) 文字資料庫的名稱快照 data/results/names_snapshot.json（現行輸入；下游 260 名稱）：「SNAP:名稱[世代|成本情境]」。
 (b) 文字資料庫的結果表 data/results/<表>.csv 與輸入表 data/inputs/<表>.csv：「RES:表|欄=值,...|value」「IN:表|name=...|欄」。
 (c) company-models 兩家模型商個股模型 dist 活頁簿（展示層並列，不寫進 Tokenomics 基準）：「CM:openai|PL!E6」。
表上的換算只有兩種，算式寫在 Trend_TableCells：單位換算（M tok → 萬兆 token：÷ 1e10）與兩格相除（標 Derived）。
本檔不含任何價格、規格或比例參數。
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
SNAP = ROOT / "data" / "results" / "names_snapshot.json"
RES = ROOT / "data" / "results"
INP = ROOT / "data" / "inputs"
GENS = [("Hopper H100", "H100"), ("GB200 NVL72", "GB200"), ("GB300 NVL72", "GB300"), ("VR200 NVL72", "VR200"),
        ("Rubin Ultra（MGX NVL 單架，72 GPU）", "Rubin Ultra")]
TIERS = [("Astra", "一級 Astra"), ("Sol", "二級 Sol"), ("Terra", "三級 Terra"), ("Luna", "四級 Luna")]
NONNV = [("TPUv7", "Google TPU v7"), ("Trn3", "AWS Trainium3"), ("Trn2", "AWS Trainium2")]
CM_FILES = {"openai": "openai/dist", "anthropic": "anthropic/dist"}
MTOK_TO_WANZHAO = 1e10          # 1 萬兆 token＝1e16 token＝1e10 M token（單位換算，不是參數）


class Src:
    def __init__(self, cm_root: Path | None):
        d = json.load(open(SNAP, encoding="utf-8"))
        self.snap, self.snap_src = d["items"], d.get("textdb", {})
        self.cm_root = cm_root
        self._csv, self._wb = {}, {}

    def snap_v(self, name: str, gen: str | None = None, case: str = "基準"):
        v = self.snap[name]["values"]
        if isinstance(v, dict) and gen:
            v = v[gen]
            if isinstance(v, dict):
                v = v[case]
        return v

    def table(self, kind: str, t: str) -> list[dict]:
        key = (kind, t)
        if key not in self._csv:
            p = (RES if kind == "RES" else INP) / f"{t}.csv"
            self._csv[key] = list(csv.DictReader(open(p, encoding="utf-8-sig", newline="")))
        return self._csv[key]

    def row(self, kind: str, t: str, cond: dict) -> dict:
        hit = [r for r in self.table(kind, t) if all(r.get(k) == v for k, v in cond.items())]
        if len(hit) != 1:
            raise ValueError(f"{kind}:{t} {cond} 找到 {len(hit)} 列（須剛好 1 列）")
        return hit[0]

    def cm_file(self, co: str) -> Path:
        ds = sorted((self.cm_root / CM_FILES[co]).glob("*.xlsx"))
        if len(ds) != 1:
            raise ValueError(f"company-models {CM_FILES[co]} 應剛好一個 xlsx，現有 {len(ds)}")
        return ds[0]

    def cm(self, co: str, ref: str):
        if co not in self._wb:
            self._wb[co] = openpyxl.load_workbook(self.cm_file(co), data_only=True, read_only=True)
        sh, cell = ref.split("!")
        return self._wb[co][sh][cell].value

    def get(self, src: str):
        """依定位字串取值（--verify 與產生共用同一個解析器，但 verify 另外重開檔案）。"""
        m = re.fullmatch(r"SNAP:([A-Za-z0-9_]+)(?:\[(.+?)(?:\|(.+))?\])?", src)
        if m:
            return self.snap_v(m.group(1), m.group(2), m.group(3) or "基準")
        m = re.fullmatch(r"(RES|IN):([a-z0-9_]+)\|(.+)\|([a-z_]+)", src)
        if m:
            cond = dict(kv.split("=", 1) for kv in m.group(3).split(","))
            v = self.row(m.group(1), m.group(2), cond)[m.group(4)]
            try:
                return float(v)
            except ValueError:
                return v
        m = re.fullmatch(r"CM:(openai|anthropic)\|(.+)", src)
        if m:
            return self.cm(m.group(1), m.group(2))
        raise ValueError(f"無法定位：{src}")


def _f(v, what):
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    raise ValueError(f"{what} 不是數字：{v!r}")


def build_tables(cm_root: Path, t1_reading: str | None = None):
    S = Src(cm_root)
    cells = []           # 每個數字格：表號、列序、欄、值、算式、來源
    tables, rows = [], []

    def cell(tid, r, col, val, formula, srcs):
        cells.append({"表號": tid, "列序": r, "欄": col, "值": val, "算式": formula, "來源": "；".join(srcs)})
        return val

    def g(tid, r, col, src, div=None, scale=None, nd=None):
        """取一格：src 直接值；div＝分母來源（兩格相除）；scale＝單位換算除數。"""
        v = S.get(src)
        if isinstance(v, str):
            return cell(tid, r, col, v, "原文", [src])
        v = _f(v, src)
        if div:
            d = _f(S.get(div), div)
            out = v / d
            return cell(tid, r, col, out, f"{src} ÷ {div}", [src, div])
        if scale:
            return cell(tid, r, col, v / scale, f"{src} ÷ {scale:g}", [src])
        return cell(tid, r, col, v, "直接", [src])

    snapv = S.snap_src.get("mode", "")
    # ── 表1 一 GW 一年能產出多少 token（各晶片 × 各等級） ─────────────────
    tid = "表1"
    tables.append(dict(表號=tid, 標題="一 GW 一年能產出多少 token？各晶片、各等級怎麼比？", 原理類別="P", 屬性="最重要",
                       摘要="每一列是同一 GW 電力換成不同晶片，四個等級一年各能產出多少 token（滿載）。VR200 是「標準 GW」的定義；最後一欄＝該晶片的二級產出 ÷ VR200 的二級產出。",
                       欄名="晶片｜一級 Astra（萬兆 token／GW／年）｜二級 Sol（萬兆）｜三級 Terra（萬兆）｜四級 Luna（萬兆）｜等於幾個標準 GW（二級）", 資料至="2026-12",
                       圖說=("單位：萬兆 token／GW／年（1 萬兆＝10¹⁶ token），滿載（100% 利用率）、IT 關鍵電力口徑。NVIDIA 五列取自 Tokenomics 文字資料庫名稱快照 IF_TokGW_<等級>（"
                             "每種晶片各自由下而上：一顆晶片 → 機架 → 1 GW）；TPU v7、Trainium3、Trainium2 取自文字資料庫 perf_nonnv 結果表的 nx_tok_gw_year_mid（中心值；"
                             "Trainium2 一級在延遲要求下『TTFT 不可達』＝做不到，不是 0）。非 NVIDIA 晶片節在網站上仍標「v22.6 凍結」，本表讀的是文字資料庫現值（含 12-12 #250 的 8 位元等價基準），"
                             "與網站內頁可能不同。標準 GW 一欄是兩個由下而上結果相除（規則第 27 條：比例只能是算出來的結果，兩個絕對數字寫在旁邊）。"
                             "區間（各晶片產出 v2 報告）：Trainium3 二級 3.86–17.01（下緣保留舊 4 位元基準，Andy 12-13 決定；data/results/range_decisions.csv）、Trainium2 二級 0.64–7.82、TPU v7 二級 1.57–5.70，本表只列中心值。"),
                       內頁錨點="block2.html"))
    base_sol = "SNAP:IF_TokGW_Sol[VR200 NVL72]"
    r = 0
    for gname, short in GENS:
        r += 1
        row = dict(表號=tid, 列序=r, 欄1=short + ("（標準）" if short == "VR200" else ""), 強調="是" if short == "VR200" else "",
                   標記="Derived", 來源=f"names_snapshot.json IF_TokGW_<等級>（{gname}）", 備註="")
        for i, (tier, _) in enumerate(TIERS, 2):
            row[f"欄{i}"] = g(tid, r, f"欄{i}", f"SNAP:IF_TokGW_{tier}[{gname}]", scale=MTOK_TO_WANZHAO)
        row["欄6"] = g(tid, r, "欄6", f"SNAP:IF_TokGW_Sol[{gname}]", div=base_sol)
        rows.append(row)
    for key, label in NONNV:
        r += 1
        row = dict(表號=tid, 列序=r, 欄1=label, 強調="", 標記="Derived、Assumed",
                   來源=f"data/results/perf_nonnv.csv nx_tok_gw_year_mid（nx_chip={key}）", 備註="非 NVIDIA 晶片的效率借用與 8 位元等價基準為假設；區間見圖說")
        for i, (tier, _) in enumerate(TIERS, 2):
            src = f"RES:perf_nonnv|name=nx_tok_gw_year_mid,tier={tier},nx_chip={key}|value"
            v = S.get(src)
            row[f"欄{i}"] = cell(tid, r, f"欄{i}", v, "原文", [src]) if isinstance(v, str) else g(tid, r, f"欄{i}", src, scale=MTOK_TO_WANZHAO)
        sol_src = f"RES:perf_nonnv|name=nx_tok_gw_year_mid,tier=Sol,nx_chip={key}|value"
        v = _f(S.get(sol_src), sol_src) / _f(S.get(base_sol), base_sol)
        row["欄6"] = cell(tid, r, "欄6", v, f"{sol_src} ÷ {base_sol}", [sol_src, base_sol])
        rows.append(row)

    # ── 表2 每 GW 要花多少錢、一年持有成本多少 ─────────────────────────
    tid = "表2"
    tables.append(dict(表號=tid, 標題="蓋 1 GW 要花多少錢？一年的持有成本是多少？", 原理類別="A", 屬性="最重要",
                       摘要="每列是一個世代、1 GW（IT 關鍵電力）。資本支出＝IT 設備＋廠房；持有成本＝每年要付的折舊或資金成本、維護與電費。每 GW 資本支出不是逐代上升：GB200 比 H100 低，之後各代再升。",
                       欄名="世代｜每 GW GPU 顆數｜IT 設備（億美元）｜廠房（億美元）｜資本支出合計（億美元）｜年持有成本：會計（億美元）｜年持有成本：經濟（億美元）｜其中年電費（億美元）",
                       資料至="2026-12",
                       圖說=("取自 Tokenomics 文字資料庫名稱快照（基準成本情境）：IF_GPUsPerGW、IF_CapexIT、IF_CapexFacility、IF_CapexTotal、IF_HoldAcct、IF_HoldEcon、IF_PowerCost；"
                             "原單位 $B，表上 ×10 換成億美元（單位換算）。會計口徑＝直線折舊＋營運費用；經濟口徑＝含資金成本（單一 WACC 假設 10%，區間 8–13%）的年金化。"
                             "廠房與電費各世代同值，是本庫假設（每 GW 廠房 126.7 億美元）。下游公司模型以自身 WACC 覆寫。"),
                       內頁錨點="block3.html"))
    for r, (gname, short) in enumerate(GENS, 1):
        row = dict(表號=tid, 列序=r, 欄1=short, 強調="是" if short == "VR200" else "", 標記="Derived、Assumed",
                   來源=f"names_snapshot.json IF_GPUsPerGW／IF_Capex*／IF_Hold*／IF_PowerCost（{gname}，基準）", 備註="")
        row["欄2"] = g(tid, r, "欄2", f"SNAP:IF_GPUsPerGW[{gname}]")
        for i, n in enumerate(["IF_CapexIT", "IF_CapexFacility", "IF_CapexTotal", "IF_HoldAcct", "IF_HoldEcon", "IF_PowerCost"], 3):
            row[f"欄{i}"] = g(tid, r, f"欄{i}", f"SNAP:{n}[{gname}]", scale=0.1)
        rows.append(row)

    # ── 表3 賣一百萬 token 收多少、成本多少 ───────────────────────────
    tid = "表3"
    tables.append(dict(表號=tid, 標題="賣一百萬個 token 收多少錢？用 VR200 與 H100 生產各要多少成本？", 原理類別="I", 屬性="最需追蹤",
                       摘要="牌價是 OpenAI 有效牌價（表列 × (1 − 折扣)），全成本含服務、快取儲存與訓練攤提，利用率 60%；兩者都是參考請求（多輸入、少輸出）的混合單價。最後兩欄大於 1 表示這個等級賣 token 賺得回成本。",
                       欄名="等級｜有效牌價（美元／百萬 token，參考請求混合）｜全成本 VR200（美元／百萬 token）｜全成本 H100（美元／百萬 token）｜牌價 ÷ 全成本（VR200）｜牌價 ÷ 全成本（H100）",
                       資料至="2026-12",
                       圖說=("參考請求＝16,384 輸入＋2,048 輸出 token；輸入便宜，所以混合單價比圖 T4 的每百萬輸出 token 成本（滿載、只算算力）低。取自名稱快照 IF_PriceRef_<等級>（參考請求混合單價，OpenAI 有效）與 IF_FullCostDefault_<等級>（全成本＝服務＋快取儲存＋訓練攤提；基準利用率 IF_Util；"
                             "機隊占比口徑沿用 v15.0 O12）。比值是兩格相除（Derived）。牌價採 OpenAI，Anthropic 同級牌價約為兩倍（Claude Opus 5.5 4／0.20／20 對 GPT-6.2 Sol 2／0.10／10），"
                             "所以同一顆晶片賣給誰、賣哪一家的模型，比值差很多——公司差異放在兩家個股模型。"
                             "三級 Terra 的全成本高於二級 Sol，不是錯誤：Terra 的服務成本較低（VR200 約 0.040 對 0.064），但訓練與研發攤提到每 token 較高（約 0.157 對 0.089，data/results/amortize.csv am_serve_cost、am_amort_default），合計反而較貴。"
                             "付費組合一列：牌價＝IF_PxEffMix（四個等級依付費占比 0.40／0.30／0.15／0.15 加權），不另算全成本。"),
                       內頁錨點="block4.html"))
    r = 0
    for tier, label in TIERS:
        r += 1
        row = dict(表號=tid, 列序=r, 欄1=label, 強調="", 標記="Derived、Interested-party",
                   來源=f"names_snapshot.json IF_PriceRef_{tier}、IF_FullCostDefault_{tier}", 備註="牌價為 OpenAI 公告（利害關係方）；全成本由下而上推得")
        p = f"SNAP:IF_PriceRef_{tier}"
        row["欄2"] = g(tid, r, "欄2", p)
        row["欄3"] = g(tid, r, "欄3", f"SNAP:IF_FullCostDefault_{tier}[VR200 NVL72]")
        row["欄4"] = g(tid, r, "欄4", f"SNAP:IF_FullCostDefault_{tier}[Hopper H100]")
        row["欄5"] = g(tid, r, "欄5", p, div=f"SNAP:IF_FullCostDefault_{tier}[VR200 NVL72]")
        row["欄6"] = g(tid, r, "欄6", p, div=f"SNAP:IF_FullCostDefault_{tier}[Hopper H100]")
        rows.append(row)
    r += 1
    rows.append(dict(表號=tid, 列序=r, 欄1="付費組合（四級加權）", 欄2=g(tid, r, "欄2", "SNAP:IF_PxEffMix"), 欄3="—", 欄4="—", 欄5="—", 欄6="—",
                     強調="是", 標記="Derived、Assumed", 來源="names_snapshot.json IF_PxEffMix（付費占比 IF_MixPaid_* 為假設）", 備註=""))

    # ── 表4 兩家模型商 ───────────────────────────────────────────────
    tid = "表4"
    of, af = S.cm_file("openai").name, S.cm_file("anthropic").name
    tables.append(dict(表號=tid, 標題="兩家模型商的營收、毛利與虧損，個股模型怎麼估？", 原理類別="A", 屬性="最需追蹤",
                       摘要="重建後的核心輸入。2025 年為實績，2026、2027 年為個股模型基準情境。2025 年 OpenAI 營收較大；個股模型估 2026 年起 Anthropic 超過 OpenAI，且毛利率較高、虧損較小。",
                       欄名="項目｜OpenAI｜Anthropic", 資料至="2026-12",
                       圖說=(f"取自 company-models 個股模型 dist 活頁簿的 PL 頁（OpenAI：{of}；Anthropic：{af}）。金額單位億美元，毛利率單位 %。"
                             "OpenAI 2025 年為外流財報經二手轉載；Anthropic 2025 年為上市申報（S-1/A）。2026、2027 年為各模型基準情境（Anthropic 情境 B），不是公司指引。"
                             "兩家年度不完全同口徑（OpenAI 為 FY 欄、Anthropic 為曆年）。時點讀數另見頁內證據：OpenAI 11 月底年化營收約 500 億美元、比內部目標低近 20%；"
                             "Anthropic 10 月底年化約 810 億美元——年化是當月 × 12，不能和全年營收直接比。規則第 23 條：兩家說法矛盾時先過物理檢查，其餘以 Anthropic 為主。"),
                       內頁錨點=""))
    items = [("營收 2025（實績；OpenAI 為外流財報；億美元）", "PL!E6", "PL!E7", "Verified、Interested-party"),
             ("營收 2026（模型；億美元）", "PL!F6", "PL!G7", "Derived"),
             ("營收 2027（模型；億美元）", "PL!G6", "PL!H7", "Derived"),
             ("毛利率 2026（模型；%）", "PL!F10", "PL!G11", "Derived"),
             ("營業利益 2026（模型；億美元）", "PL!F12", "PL!G13", "Derived"),
             ("營業利益 2027（模型；億美元）", "PL!G12", "PL!H13", "Derived")]
    for r, (lab, oref, aref, tag) in enumerate(items, 1):
        rows.append(dict(表號=tid, 列序=r, 欄1=lab, 欄2=g(tid, r, "欄2", f"CM:openai|{oref}", scale=0.01 if "%" in lab else 0.1), 欄3=g(tid, r, "欄3", f"CM:anthropic|{aref}", scale=0.01 if "%" in lab else 0.1),
                         強調="是" if r == 2 else "", 標記=tag, 來源=f"OpenAI {of} {oref}；Anthropic {af} {aref}", 備註=""))

    # ── 表5 承重輸入 ─────────────────────────────────────────────────
    tid = "表5"
    tables.append(dict(表號=tid, 標題="哪些假設最撐結論？區間多寬？", 原理類別="I", 屬性="最需追蹤",
                       摘要="這幾個輸入一動，每 GW 營收或成本就跟著大動，而且多數沒有直接量測。最承重的是實際利用率：每 GW 實際產出＝產能 × 利用率 × 生產折減。",
                       欄名="輸入｜基準｜低｜高｜單位｜它影響什麼", 資料至="2026-12",
                       圖說=("取自 Tokenomics 文字資料庫輸入表（data/inputs/*.csv 的 value、low、high 欄；標記照該列）。實際利用率 0.41：無直接量測，類比 Azure 尖峰／平均換算 0.25–0.59；"
                             "折扣 0.2：Batch 半價為已證實、企業折扣為類比；免費占比 0.46：OpenAI 2025 年非付費用戶推論支出 39 億 ÷ 84 億美元（The Information 轉述）；"
                             "牌價年變動 −9%：由歷史牌價推得；WACC 10%：與擁有者無關的單一假設，下游覆寫。"),
                       內頁錨點="governance.html"))
    inputs = [("實際利用率", "alloc_in", "al_utilactual", "比例（1＝滿載）", "每 GW 實際產出與營收", "Assumed"),
              ("生產折減（重解延遲要求後）", "cap_in", "al_prodderate", "比例（1＝不折減）", "每 GW 實際產出", "Assumed"),
              ("企業折扣", "cap_in", "b4_disc", "比例", "有效牌價", "Assumed"),
              ("免費占服務算力", "cap_in", "b4_free", "比例", "付費 token 量", "Interested-party"),
              ("對外服務占機隊", "cap_in", "b4_serve", "比例", "可賣 token 的 GW", "Derived"),
              ("牌價年變動 g", "cap_in", "ci_r226", "每年", "壽命期營收路徑", "Derived"),
              ("WACC（資金成本）", "inputs_global", "ig_wacc", "每年", "經濟口徑持有成本", "Assumed")]
    for r, (lab, t, n, unit, eff, tag) in enumerate(inputs, 1):
        cond = f"name={n}" + (",cost=Base" if t == "inputs_global" else "")
        row = dict(表號=tid, 列序=r, 欄1=lab, 欄5=unit, 欄6=eff, 強調="是" if r == 1 else "", 標記=tag,
                   來源=f"data/inputs/{t}.csv（{cond}）", 備註="")
        if n == "al_prodderate":      # 基準在 CTL_ProdDerate（名稱快照 IF_ProdDerate），低高在輸入表 _lo／_hi
            row["欄2"] = g(tid, r, "欄2", "SNAP:IF_ProdDerate")
            row["欄3"] = g(tid, r, "欄3", f"IN:{t}|name={n}_lo|value")
            row["欄4"] = g(tid, r, "欄4", f"IN:{t}|name={n}_hi|value")
            row["來源"] = "names_snapshot.json IF_ProdDerate；data/inputs/cap_in.csv al_prodderate_lo／_hi"
        else:
            row["欄2"] = g(tid, r, "欄2", f"IN:{t}|{cond}|value")
            row["欄3"] = g(tid, r, "欄3", f"IN:{t}|{cond}|low")
            row["欄4"] = g(tid, r, "欄4", f"IN:{t}|{cond}|high")
        rows.append(row)

    # ── 導讀（數字全部取自上面的格） ────────────────────────────────────
    def cv(tid, r, col):
        return next(c["值"] for c in cells if c["表號"] == tid and c["列序"] == r and c["欄"] == col)
    from trend_svg import fmt
    vr_sol, h_sol = cv("表1", 4, "欄3"), cv("表1", 1, "欄3")
    capex_vr = cv("表2", 4, "欄5")
    util = cv("表5", 1, "欄2")
    intro = (f"VR200 滿載時 1 GW 一年產出約 {fmt(vr_sol)} 萬兆個二級 token（H100 {fmt(h_sol)} 萬兆），建置約 {fmt(capex_vr)} 億美元。"
             + (f"OpenAI 2026Q2 年化營收 ÷ 全部算力持有成本約 {t1_reading}。" if t1_reading else "")
             + f"最承重的實際利用率 {fmt(util)} 沒有直接量測；乘上生產折減，實際產出約為滿載的 {fmt(util * cv('表5', 2, '欄2') * 100)}%。")
    return tables, rows, intro, cells


def recheck_cells(cells: list[dict], cm_root: Path) -> list[str]:
    """--verify：另開一個 Src，逐格依「來源」與「算式」重算，比對表上的值。"""
    S = Src(cm_root)
    errs = []
    for c in cells:
        srcs = c["來源"].split("；")
        f = c["算式"]
        try:
            if f in ("直接", "原文"):
                want = S.get(srcs[0])
            elif " ÷ " in f and len(srcs) == 2:
                want = _f(S.get(srcs[0]), srcs[0]) / _f(S.get(srcs[1]), srcs[1])
            elif " ÷ " in f:
                want = _f(S.get(srcs[0]), srcs[0]) / float(f.split(" ÷ ")[1])
            else:
                raise ValueError(f"未知算式 {f}")
        except Exception as ex:
            errs.append(f"{c['表號']}／第 {c['列序']} 列／{c['欄']}：{ex}")
            continue
        have = c["值"]
        same = (abs(want - have) <= 1e-9 * max(1.0, abs(want))) if isinstance(want, float) and isinstance(have, (int, float)) else want == have
        if not same:
            errs.append(f"{c['表號']}／第 {c['列序']} 列／{c['欄']}：表上 {have!r} ≠ 重算 {want!r}（{f}）")
    return errs
