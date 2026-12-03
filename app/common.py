"""網站共用：讀取現行活頁簿（唯讀，見 app/workbook.py），並只經由具名範圍取 Excel 的資料。

規則（CLAUDE.md 第 1、6 節）：不含任何數值、價格或參數；標籤、單位、世代與層級名稱全部來自 Excel。
- IF_（非 IF_Hdr）：Interface 輸出，下游模型連結用。
- IF_HdrGen／IF_HdrCost：Interface 表頭（世代、成本情境）——僅供顯示。
- DRV_：Perf 推導鏈——僅供顯示。
- CAL_：Calib 校準值與驗證表——僅供顯示。
- TRN_：Training 推導鏈（Block 3）——僅供顯示。
- B4_：Block 4 顯示或內部用——下游模型不得連結（v5.8）。
列標籤與單位取具名範圍所在列的欄 A、欄 B（由名稱解析出列號，不搜尋標籤、不寫死位址）。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd
import streamlit as st
from openpyxl.utils import get_column_letter, range_boundaries

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.workbook import Workbook as Engine  # noqa: E402  # 唯讀讀值（修訂十一）；沿用 Engine 名稱，頁面不必改

# 欄位映射：Interface 具名範圍前綴（Block 2；依網站顯示順序）
BLOCK2_METRICS = ("TokRack", "TokRackD", "TokGW", "VReq", "CostPre", "CostCache", "CostDec", "CostDecAcct", "TokPerJ")
# 欄位映射：Interface 具名範圍前綴（Block 3；依網站顯示順序，與 Interface C 節列序一致）
BLOCK3_METRICS = ("TrainGPUh", "TrainCost", "PostShareFLOP", "PostShareGPUh", "RLMFU", "ProgGPUh", "ProgCost", "ProgGWyr")
# J13（Andy 決定）：下游預設訓練世代與並列世代。IF_TrainGenDefault／IF_TrainGenAlt 是世代索引（對應 Spec_Rack 世代列順序），
# IF_TrainGenDefaultName／IF_TrainGenAltName 是對應的世代名稱（v5.7）。網站讀名稱，只用來把這兩個世代排在最前面。
TRAIN_GEN_NAMES = ("IF_TrainGenDefault", "IF_TrainGenAlt")
TRAIN_GEN_LABEL_NAMES = ("IF_TrainGenDefaultName", "IF_TrainGenAltName")   # v5.7：世代名稱（Interface 世代名稱格）
# 推導鏈顯示順序（由物理量到成本；DRV_Gen、DRV_Tier 為欄名）。
# "CostDec" 不讀 DRV_CostDec（只有基準成本），改讀 IF_CostDec_<層級>，跟隨成本情境選擇器。
DRV_CHAIN = ("FlopDec", "FlopPre", "WeightGB", "TfixMs", "SeqMs", "SeqBind", "Batch", "Bind",
             "DecTokGPU", "PreTokGPU", "PreShare", "RackTok", "GWTok", "CostDec", "Close")
BLOCK3_SCALARS = ("IF_RDMult",)       # Block 3 的純量輸出（與 IF_Util 同為單格）；IF_TrainGen* 為世代索引，另見 TRAIN_GEN_NAMES
_BLOCK2_NAME = re.compile(r"^IF_(?P<metric>%s)_(?P<tier>\w+)$" % "|".join(BLOCK2_METRICS))


def is_downstream_name(name: str) -> bool:
    """下游模型只可連結 IF_ 開頭且非 IF_Hdr 的名稱。"""
    return name.startswith("IF_") and not name.startswith("IF_Hdr")


@st.cache_resource(show_spinner="載入現行活頁簿（LibreOffice 重算後存下的值，約 5 秒）…")
def get_engine() -> Engine:
    return Engine()


def _label(text: str) -> str:
    """去掉標籤尾端的 '　[IF_…]' 具名範圍標註。"""
    return re.sub(r"\s*\[IF[A-Z]?_\w+\]\s*$", "", text).strip("　 ")


def series(eng: Engine, name: str) -> dict:
    """具名範圍 → {label, unit, values, cols}；cols＝各值所在欄（0 起，相對工作表 A 欄），供對齊表頭。"""
    sheet, ref = eng.name_ref(name)
    c1, r1, c2, _ = range_boundaries(ref)
    label = _label(str(eng.get(sheet, f"A{r1}")))
    unit = eng.get(sheet, f"B{r1}")
    values = eng.get_name(name)
    values = values if isinstance(values, list) else [values]
    return {"label": label, "unit": unit, "values": values, "cols": list(range(c1, c1 + len(values)))}


def _by_col(eng: Engine, name: str) -> dict[int, object]:
    s = series(eng, name)
    return dict(zip(s["cols"], s["values"]))


def interface_series(eng: Engine, name: str) -> dict:
    """Interface 具名範圍，加上世代與成本情境（取自 IF_HdrGen、IF_HdrCost，依欄對齊）。"""
    s = series(eng, name)
    gens, cases = _by_col(eng, "IF_HdrGen"), _by_col(eng, "IF_HdrCost")
    if len(s["values"]) == 1 and s["cols"][0] not in gens:   # 純量（例：IF_Util）
        s["gens"], s["cases"] = [""], [""]
    else:
        s["gens"] = [gens[c] for c in s["cols"]]
        s["cases"] = [cases[c] for c in s["cols"]]
    return s


def tiers(eng: Engine) -> dict[str, str]:
    """層級 → 顯示標題（如 'Luna' → 'Luna（低層）'）；取自 DRV_Tier，順序＝Excel 欄順序。
    v21.11：DRV_Tier 有 4 個層級；只列出已有 IF_TokGW_<層級> 的層級（v22.0 起含 Terra，排在 Astra 之後＝Excel 欄順序；依價格排序是 B4）。"""
    out = {}
    for title in eng.get_name("DRV_Tier"):
        k = str(title).split("（")[0]
        if f"IF_TokGW_{k}" in eng.names:
            out.setdefault(k, str(title))
    return out


def cost_cases(eng: Engine) -> list[str]:
    return list(dict.fromkeys(eng.get_name("IF_HdrCost")))


def fmt(v) -> str:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return str(v)
    return f"{v:,.0f}" if abs(v) >= 1000 else f"{v:.4g}"


def fmt_unit(v, unit) -> str:
    """單位為 % 的格，Excel 存小數（0.6 ＝ 60%）；其餘沿用 fmt。"""
    if unit == "%" and isinstance(v, (int, float)) and not isinstance(v, bool):
        return f"{v * 100:.4g}%"
    return fmt(v)


def is_pct(unit) -> bool:
    """單位恰為「%」：Excel 存小數（0.6 ＝ 60%），顯示時 ×100 加 %（fmt_unit）。「%/年（小數）」等其他單位照原值顯示。"""
    return isinstance(unit, str) and unit.strip() == "%"


def fmt_rows(df: pd.DataFrame, units) -> pd.DataFrame:
    """逐列依單位格式化（units 與列對齊）：% 列 ×100 加 %，其餘沿用 fmt。已是字串的格不再處理（不會重複 ×100）。"""
    out = df.astype(object).copy()
    for i, u in enumerate(units):
        out.iloc[i] = [fmt_unit(v, u) for v in df.iloc[i]]
    return out


PCT_VALUE_COLS = ("基準值", "低", "高", "外部值（低）", "外部值（高）", "數值")


def pct_by_unit_col(df: pd.DataFrame, unit_col: str = "單位", value_cols=PCT_VALUE_COLS) -> pd.DataFrame:
    """表內有「單位」欄者（L1 頁、SRC 頁）：單位為 % 的列，其值欄（基準值／低／高、外部值、數值）改為百分比字串。"""
    if unit_col not in df.columns:
        return df
    df = df.copy()
    pct = df[unit_col].map(is_pct)
    for c in value_cols:
        if c in df.columns:
            col = [fmt_unit(v, "%") if p else v for v, p in zip(df[c], pct)]
            if pct.any():                    # 同欄混有數值與文字時全部轉為顯示字串，避免表格序列化失敗
                col = [fmt(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v for v in col]
            df[c] = col
    return df


def block2_table(eng: Engine, tier: str, case: str) -> pd.DataFrame:
    """列＝指標（Excel 標籤＋單位，前綴層級）；欄＝世代；只取所選成本情境。"""
    rows = {}
    for metric in BLOCK2_METRICS:
        s = interface_series(eng, f"IF_{metric}_{tier}")
        picked = {g: v for g, c, v in zip(s["gens"], s["cases"], s["values"]) if c == case}
        rows[f"{tier}｜{s['label']}（{s['unit']}）"] = picked
    return pd.DataFrame(rows).T


def drv_table(eng: Engine, tier: str, case: str) -> pd.DataFrame:
    """推導鏈：列＝中間量（依 DRV_CHAIN 順序），欄＝世代；只取所選層級的欄（欄名取 DRV_Gen、DRV_Tier）。
    物理量列讀 DRV_*；decode $/M 列讀 IF_CostDec_<層級>，取所選成本情境（依世代名稱對齊）。"""
    gens, tier_of = _by_col(eng, "DRV_Gen"), _by_col(eng, "DRV_Tier")
    keep = [c for c in gens if str(tier_of[c]).split("（")[0] == tier]
    rows = {}
    for key in DRV_CHAIN:
        if key == "CostDec":
            s = interface_series(eng, f"IF_CostDec_{tier}")
            by_gen = {g: v for g, c, v in zip(s["gens"], s["cases"], s["values"]) if c == case}
            label = f"{tier}｜{s['label']}（{s['unit']}）｜{case}"
            rows[label] = {gens[c]: fmt_unit(by_gen[gens[c]], s["unit"]) for c in keep}
            continue
        s = series(eng, f"DRV_{key}")
        by = dict(zip(s["cols"], s["values"]))
        unit = f"（{s['unit']}）" if s["unit"] not in (None, "") else ""
        rows[f"{s['label']}{unit}"] = {gens[c]: fmt_unit(by[c], s["unit"]) for c in keep}
    return pd.DataFrame(rows).T


def calib_scalars(eng: Engine) -> list[tuple[str, str]]:
    """校準值（CAL_EtaD、CAL_TlayerUs）：(標籤（單位）, 顯示值)。"""
    out = []
    for n in ("CAL_EtaD", "CAL_TlayerUs"):
        s = series(eng, n)
        out.append((f"{s['label']}（{s['unit']}）", fmt_unit(s["values"][0], s["unit"])))
    return out


# 驗證表欄位映射：顯示欄 → CAL_<節>_<名稱>（H 節沒有「軟體／日期」）
_CALIB_COLS = {
    "F": (("點位", "Label"), ("世代", "Gen"), ("軟體／日期", "Eng"), ("每用戶速度", "Speed"), ("實測", "Meas"),
          ("模型", "Model"), ("比值", "Ratio"), ("口徑", "Basis"), ("量測平台", "Platform")),
    "H": (("點位", "Label"), ("世代", "Gen"), ("每用戶速度", "Speed"), ("實測", "Meas"),
          ("模型", "Model"), ("比值", "Ratio"), ("口徑", "Basis"), ("量測平台", "Platform")),
}


def calib_validation(eng: Engine, sec: str) -> tuple[pd.DataFrame, dict]:
    """驗證表（sec＝'F'：模型 ÷ 實測／InferenceX；'H'：模型 ÷ MLPerf）。
    回傳 (表, 欄說明)；欄說明含各欄 Excel 列標籤與單位（表頭註明用）。每列都有「量測平台」與「口徑」。"""
    cols, meta = {}, {}
    for shown, key in _CALIB_COLS[sec]:
        s = series(eng, f"CAL_{sec}_{key}")
        cols[shown] = s["values"]
        meta[shown] = (s["label"], s["unit"])
    n = {len(v) for v in cols.values()}
    assert len(n) == 1, f"CAL_{sec}_* 長度不一致：{n}"
    return pd.DataFrame(cols), meta


def basis_note(df: pd.DataFrame) -> str:
    """該表口徑（取自 CAL_*_Basis 的不重複值）。"""
    return "、".join(dict.fromkeys(str(x) for x in df["口徑"]))


# ── Block 3（Training）─────────────────────────────────────────────

def is_block3_name(name: str) -> bool:
    """Block 3 的 Interface 名稱（IF_<指標>_<層級>）與純量 IF_RDMult、IF_TrainGen*。"""
    return name in BLOCK3_SCALARS or name in TRAIN_GEN_NAMES or name in TRAIN_GEN_LABEL_NAMES or any(name.startswith(f"IF_{m}_") for m in BLOCK3_METRICS)


def train_gens(eng: Engine) -> list[str]:
    """J13 的訓練世代名稱（預設、並列；依序）：直接讀 IF_TrainGenDefaultName／IF_TrainGenAltName。"""
    return [str(eng.get_name(n)) for n in TRAIN_GEN_LABEL_NAMES]


def order_gens(gens: list[str], first: list[str] | None = None) -> list[str]:
    """世代顯示順序：J13 的預設、並列世代排最前，其餘維持 Excel 順序。"""
    gens = list(dict.fromkeys(gens))
    head = [g for g in (first or []) if g in gens]
    return head + [g for g in gens if g not in head]


def block3_table(eng: Engine, tier: str, case: str) -> pd.DataFrame:
    """Block 3 產出：列＝指標（Excel 標籤＋單位，前綴層級）；欄＝世代（J13 預設世代在前）；只取所選成本情境。
    值依列單位格式化為字串（% 列由小數轉百分比）。"""
    first, rows = train_gens(eng), {}
    for metric in BLOCK3_METRICS:
        s = interface_series(eng, f"IF_{metric}_{tier}")
        picked = {g: fmt_unit(v, s["unit"]) for g, c, v in zip(s["gens"], s["cases"], s["values"]) if c == case}
        rows[f"{tier}｜{s['label']}（{s['unit']}）"] = {g: picked[g] for g in order_gens(list(picked), first)}
    return pd.DataFrame(rows).T


def post_share_table(eng: Engine, tier: str) -> pd.DataFrame:
    """後訓練占比兩種口徑與 RL 有效 MFU（數值；列＝指標，欄＝世代）。三者皆不隨成本情境改變，取第一個成本情境。"""
    first_case, first = cost_cases(eng)[0], train_gens(eng)
    rows = {}
    for metric in ("PostShareFLOP", "PostShareGPUh", "RLMFU"):
        s = interface_series(eng, f"IF_{metric}_{tier}")
        picked = {g: v * 100 for g, c, v in zip(s["gens"], s["cases"], s["values"]) if c == first_case}   # 小數 → %
        rows[f"{s['label']}（%）"] = {g: picked[g] for g in order_gens(list(picked), first)}
    return pd.DataFrame(rows).T


def trn_table(eng: Engine, tier: str) -> pd.DataFrame:
    """Block 3 推導鏈：列＝TRN_ 中間量（依其在 Training 頁的列序），欄＝世代（欄名取 TRN_Gen、TRN_Tier）；只取所選層級。"""
    gens, tier_of = _by_col(eng, "TRN_Gen"), _by_col(eng, "TRN_Tier")
    keep = [c for c in gens if str(tier_of[c]).split("（")[0] == tier]
    names = sorted((n for n in eng.names if n.startswith("TRN_") and n not in ("TRN_Gen", "TRN_Tier")),
                   key=lambda n: range_boundaries(eng.name_ref(n)[1])[1])
    rows = {}
    for n in names:
        s = series(eng, n)
        by = dict(zip(s["cols"], s["values"]))
        unit = f"（{s['unit']}）" if s["unit"] not in (None, "") else ""
        rows[f"{s['label']}{unit}"] = {gens[c]: fmt_unit(by[c], s["unit"]) for c in keep}
    df = pd.DataFrame(rows).T
    return df[order_gens(list(df.columns), train_gens(eng))]


def tier_titles_trn(eng: Engine) -> dict[str, str]:
    """層級 → 顯示標題；取自 TRN_Tier。"""
    out = {}
    for title in eng.get_name("TRN_Tier"):
        k = str(title).split("（")[0]
        if f"IF_TrainGPUh_{k}" in eng.names:      # v21.11：同 tiers()；v22.0 起含 Terra
            out.setdefault(k, str(title))
    return out


def _named_table(eng: Engine, prefix: str, names: list[str] | None = None) -> pd.DataFrame:
    """把 prefix 開頭的單欄具名範圍組成表：欄依其在工作表的欄序；欄名＝範圍正上方一格的表頭文字（讀自 Excel）。"""
    names = names or [n for n in eng.names if n.startswith(prefix)]
    cols = {}
    for n in sorted(names, key=lambda n: range_boundaries(eng.name_ref(n)[1])[0]):
        sheet, ref = eng.name_ref(n)
        c1, r1, _, _ = range_boundaries(ref)
        header = str(eng.get(sheet, f"{get_column_letter(c1)}{r1 - 1}"))
        cols[header] = eng.get_name(n)
    return pd.DataFrame(cols)


def registry_tables(eng: Engine) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Tech_Registry 唯讀表：(技術登錄表, 掛鉤彙總表)；分別讀 TR_（不含 TR_Hook*）與 TR_Hook* 具名範圍。不寫入、不提供開關。"""
    hooks = [n for n in eng.names if n.startswith("TR_Hook") and n != "TR_Hook"]   # TR_Hook＝技術的掛鉤代碼欄，屬登錄表
    reg = [n for n in eng.names if n.startswith("TR_") and n not in hooks]
    return _named_table(eng, "TR_", reg), _named_table(eng, "TR_Hook", hooks)


def evidence_table(eng: Engine) -> pd.DataFrame:
    """DB_Evidence（證據登錄表，純輸入、無公式）：唯讀。本頁沒有具名範圍，以工作表直接讀取：
    欄 A 表頭「ID」所在列為表頭，其下連續非空列為資料；A:K 以外的欄不讀。已列入報告（建議補 EV_ 具名範圍）。"""
    grid = eng.get("DB_Evidence", "A1:K500")
    start = next(i for i, r in enumerate(grid) if r[0] == "ID")
    header = [str(h) for h in grid[start]]
    rows = [r for r in grid[start + 1:] if any(x != "" for x in r)]
    return pd.DataFrame(rows, columns=header)


# ── Block 4（價格、理論營收、成本與攤提）──────────────────────────
# 欄位映射：Interface D 節（v5.8）。形狀兩種：單格（含文字）與 15 欄（5 世代 × 3 成本情境，與 IF_HdrGen 同寬）。
# B4_ 名稱屬顯示或內部用，下游模型不得連結；網站只讀不寫。
B4_PRICE_TYPES = (   # (Interface 名稱前綴, 欄位簡稱)；每一列都帶層級，欄＝token 類型（CLAUDE.md 1a）
    "PriceFresh", "PriceCached", "PriceThink", "PriceOut", "PriceRef", "FrontRef", "FrontModel")
B4_REV_TIER = ("RevGW", "RevGWFront")                 # 依層級：每 GW 理論營收（理想上限）
B4_REV_FLEET = ("RevGWFleet", "RevGWFleetFront")      # 機隊（付費服務）：各層級貢獻 IF_<名稱>_<層級> ＋合計 IF_<名稱>（合計為層級組合）
# 成本與攤提列序：快取儲存；K6 下游預設 (c)（IF_AmortDefault、IF_FullCostDefault）；其餘為對照（自下而上、由上而下、(d)、全成本＝自下而上口徑）
B4_COST_DEFAULT = ("CacheStore", "AmortDefault", "FullCostDefault")
B4_COST_COMPARE = ("AmortBU", "AmortTD", "AmortRev", "FullCost")
B4_COST_METRICS = B4_COST_DEFAULT + B4_COST_COMPARE
# 市場候選表：B4_Mkt* 欄序（依工作表欄序排列，欄名取範圍正上方一格的表頭文字）
B4_MKT_NAMES = ("B4_MktModel", "B4_MktVendor", "B4_MktCountry", "B4_MktOpen", "B4_MktIn", "B4_MktCache",
                "B4_MktOut", "B4_MktPeak", "B4_MktIndex")   # B4_MktChina（1＝中國廠商）另作標記欄


B4_IF_TIER_METRICS = (B4_PRICE_TYPES + ("Life",) + B4_COST_METRICS + B4_REV_TIER + B4_REV_FLEET)
B4_IF_SCALARS = tuple(f"IF_{n}" for n in B4_REV_FLEET) + ("IF_ServeShare", "IF_FreeShare")


def is_block4_name(name: str) -> bool:
    """Block 4 的 Interface 名稱（Interface D 節）：IF_<指標>_<層級> 與機隊、占比純量。"""
    return name in B4_IF_SCALARS or any(name.startswith(f"IF_{m}_") for m in B4_IF_TIER_METRICS)


def scalar(eng: Engine, name: str) -> dict:
    """單格具名範圍（數值或文字）→ {label, unit, value}；標籤與單位取該列欄 A、欄 B。"""
    sheet, ref = eng.name_ref(name)
    _, r1, _, _ = range_boundaries(ref)
    return {"label": _label(str(eng.get(sheet, f"A{r1}"))), "unit": eng.get(sheet, f"B{r1}"), "value": eng.get_name(name)}


def pick(s: dict, gen: str, case: str):
    """15 欄序列中，取指定世代與成本情境的值。"""
    for g, c, v in zip(s["gens"], s["cases"], s["values"]):
        if g == gen and c == case:
            return v
    raise KeyError((gen, case))


def generations(eng: Engine) -> list[str]:
    return list(dict.fromkeys(eng.get_name("IF_HdrGen")))


def price_table(eng: Engine, tier_map: dict[str, str]) -> pd.DataFrame:
    """單價表：列＝層級；欄＝token 類型（新鮮輸入、快取輸入、思考、可見輸出、參考請求混合、前緣混合、前緣模型）。
    欄名取 Excel 標籤（去掉層級以外的共同尾綴）與單位；單價不隨世代與成本情境改變（K9：一份價格快照）。"""
    cols: dict[str, dict] = {}
    for key in B4_PRICE_TYPES:
        for tier, title in tier_map.items():
            s = scalar(eng, f"IF_{key}_{tier}")
            head = s["label"] if s["unit"] in (None, "") or str(s["unit"]) in s["label"] else f"{s['label']}（{s['unit']}）"
            cols.setdefault(head, {})[title] = fmt(s["value"]) if not isinstance(s["value"], str) else s["value"]
    return pd.DataFrame(cols)


def market_table(eng: Engine) -> pd.DataFrame:
    """市場候選表（Cap_In F 節）：來源 B4_Mkt*；中國廠商以標記欄區分；空值顯示為「（空白）」。"""
    df = _named_table(eng, "B4_Mkt", list(B4_MKT_NAMES))
    df = df.map(lambda v: "（空白）" if v == "" else fmt(v))   # 全部轉字串（欄內數值與「（空白）」並存）
    df.insert(0, "標記", ["中國廠商" if f == 1 else "" for f in eng.get_name("B4_MktChina")])   # 旗標讀 B4_MktChina（1＝中國廠商）
    if "B4_Mkt2Model" in eng.names:      # v22.1：F2 節（Gemini 4 四款，續表）接在 F 節各列之後；欄位與標記規則同 F 節
        d2 = _named_table(eng, "B4_Mkt2", [n.replace("B4_Mkt", "B4_Mkt2", 1) for n in B4_MKT_NAMES])
        d2 = d2.map(lambda v: "（空白）" if v == "" else fmt(v))
        d2.insert(0, "標記", ["中國廠商" if f == 1 else "" for f in eng.get_name("B4_Mkt2China")])
        d2.columns = df.columns
        df = pd.concat([df, d2], ignore_index=True)
    return df


def rev_table(eng: Engine, tier: str, case: str, tier_titles: list[str]) -> pd.DataFrame:
    """理論營收（理想上限）：列＝IF_RevGW_<層級>、IF_RevGWFront_<層級>、機隊（三層級貢獻＋合計，各兩種單價）；欄＝世代；只取所選成本情境。
    機隊「合計」是 Luna／Sol／Astra 依付費 token 組合（B4_MixPaid）加權的層級組合，列標籤取自 Excel。"""
    rows = {}

    def row(name, label_prefix=""):
        s = interface_series(eng, name)
        rows[f"{label_prefix}{s['label']}（{s['unit']}）"] = {g: v for g, c, v in zip(s["gens"], s["cases"], s["values"]) if c == case}

    for key in B4_REV_TIER:
        row(f"IF_{key}_{tier}", f"{tier}｜")
    for key in B4_REV_FLEET:
        for t in tier_titles:
            row(f"IF_{key}_{t}")
        row(f"IF_{key}")
    return pd.DataFrame(rows).T


def cost_table(eng: Engine, tier: str, case: str) -> pd.DataFrame:
    """成本與攤提：列＝快取儲存、K6 下游預設 (c)（攤提與全成本）、對照（自下而上、由上而下、(d)、全成本＝自下而上口徑）；欄＝世代；每列前綴層級；只取所選成本情境。"""
    rows = {}
    for key in B4_COST_METRICS:
        s = interface_series(eng, f"IF_{key}_{tier}")
        tag = "【對照】" if key in B4_COST_COMPARE else ""          # K6 下游預設 (c) 與快取儲存不加標記
        rows[f"{tier}｜{tag}{s['label']}（{s['unit']}）"] = {g: v for g, c, v in zip(s["gens"], s["cases"], s["values"]) if c == case}
    return pd.DataFrame(rows).T


def b4_chain(eng: Engine, tier: str, gen: str, case: str) -> pd.DataFrame:
    """推導鏈（單一層級、世代、成本情境）：每 GW 產出 → 利用率 → 有效單價 → 理論營收 → 服務成本 → 快取儲存 → 攤提 → 全成本。
    全部讀既有 IF_ 具名範圍（不新增計算）；每列標明層級與 token 類型。"""
    steps: list[tuple[str, str, str, str, object]] = []

    def add_series(step, name, tokens):
        s = interface_series(eng, name)
        steps.append((step, tokens, s["label"], s["unit"], pick(s, gen, case)))

    def add_scalar(step, name, tokens):
        s = scalar(eng, name)
        steps.append((step, tokens, s["label"], s["unit"], s["value"]))

    add_series("1 每 GW 產出", f"IF_TokGW_{tier}", "總 token（100%）")
    add_scalar("2 利用率", "IF_Util", "（不分 token 類型）")
    for key, tokens in (("PriceFresh", "新鮮輸入"), ("PriceCached", "快取輸入"), ("PriceThink", "思考"), ("PriceOut", "可見輸出"),
                        ("PriceRef", "參考請求混合"), ("FrontRef", "參考請求混合（前緣）")):
        add_scalar("3 有效單價", f"IF_{key}_{tier}", tokens)
    add_series("4 理論營收（理想上限）", f"IF_RevGW_{tier}", "參考請求混合（OpenAI 有效）")
    add_series("4 理論營收（理想上限）", f"IF_RevGWFront_{tier}", "參考請求混合（前緣）")
    add_series("5 服務成本", f"IF_CostPre_{tier}", "新鮮輸入（prefill）")
    add_series("5 服務成本", f"IF_CostCache_{tier}", "快取輸入（prefill）")
    add_series("5 服務成本", f"IF_CostDec_{tier}", "思考＋可見輸出（decode）")
    add_series("6 快取儲存", f"IF_CacheStore_{tier}", "快取輸入")
    add_scalar("7 攤提", f"IF_Life_{tier}", "（商業壽命）")
    add_series("7 攤提", f"IF_AmortDefault_{tier}", "參考請求混合（K6 下游預設 (c)）")
    add_series("7 攤提", f"IF_AmortBU_{tier}", "參考請求混合（自下而上，對照）")
    add_series("7 攤提", f"IF_AmortTD_{tier}", "參考請求混合（由上而下，對照）")
    add_series("7 攤提", f"IF_AmortRev_{tier}", "參考請求混合（(d) 營收權重，對照）")
    add_series("8 全成本", f"IF_FullCostDefault_{tier}", "參考請求混合（K6 下游預設攤提）")
    add_series("8 全成本", f"IF_FullCost_{tier}", "參考請求混合（自下而上攤提，對照）")
    return pd.DataFrame([(a, tier, b, c, d, e) for a, b, c, d, e in steps],
                        columns=["步驟", "層級", "token 類型", "項目（Excel 標籤）", "單位", "值"])


# ── Block 5（Harness：任務層成功率與每成功任務成本）──────────────────
# 只讀 Interface E 節（IF_HdrTask 為任務表頭，欄 C:G＝Workload 任務）。基準 w＝0，現行＝標準 harness；選定檔案為情境。
B5_TASK_SHARED = ("TaskLen", "TaskTokFresh", "TaskTokCached", "TaskTokDec", "TaskTokSel", "HarTokRatio")   # 不分層級
B5_TASK_TIER = ("TaskSucc", "TaskSuccSel", "CostSuccVR", "CostSuccGB", "RevSucc", "HarR")                   # 依層級
B5_V510 = ("CostAttVR", "HzEff", "FrontSuccVR", "PFloor")                                                  # v5.10 新增（5 欄任務層與前緣、p_min 單格）；漏列會使總覽頁崩潰
B5_IF_PREFIXES = tuple(f"IF_{m}" for m in B5_TASK_SHARED + B5_TASK_TIER + B5_V510 + ("HarW", "HarProfile"))


def is_block5_name(name: str) -> bool:
    """Block 5 的 Interface 名稱（Interface E 節）：任務層（5 欄）與 harness 單格。"""
    return name.startswith(B5_IF_PREFIXES)


def is_block6_name(name: str) -> bool:
    """Block 6（v5.15）的 Interface 名稱（Interface F 節 IF_Alloc*，單格，數值或文字「SLO 不可達」）；由 Alloc 頁與問答頁呈現，不列入 Block 1 總覽表。"""
    return name.startswith("IF_Alloc")


def task_names(eng: Engine) -> list[str]:
    return [str(x) for x in eng.get_name("IF_HdrTask")]


def b5_task_series(eng: Engine, name: str) -> dict:
    """任務層具名範圍（欄 C:G）→ {label, unit, values}；標籤與單位取自該列欄 A、欄 B。"""
    s = series(eng, name)
    assert len(s["values"]) == len(task_names(eng)), f"{name} 欄數與 IF_HdrTask 不一致"
    return s


def b5_table(eng: Engine, tier: str) -> pd.DataFrame:
    """Block 5 任務表：列＝任務；欄＝每次嘗試 token（新鮮／快取／decode；總 token 與選定檔案比）、
    成功率（現行、選定檔案）、每成功任務成本（VR200、GB300）、每成功任務營收、R。依層級的欄前綴層級；值依列單位格式化。"""
    cols: dict[str, list] = {}
    for key in B5_TASK_SHARED:
        s = b5_task_series(eng, f"IF_{key}")
        cols[f"{s['label']}（{s['unit']}）"] = [fmt_unit(v, s["unit"]) for v in s["values"]]
    for key in B5_TASK_TIER:
        s = b5_task_series(eng, f"IF_{key}_{tier}")
        cols[f"{tier}｜{s['label']}（{s['unit']}）"] = [fmt_unit(v, s["unit"]) for v in s["values"]]
    return pd.DataFrame(cols, index=task_names(eng))


def b5_chain(eng: Engine, tier: str, tiers_order: list[str], task: str) -> pd.DataFrame:
    """Block 5 推導鏈（單一層級、任務）：任務長度 → 50% 時間範圍 → 成功率 → 每次嘗試（token）→ 每成功任務成本（÷ p 後）→ 每成功任務營收。
    只讀既有名稱（IF_、B5_ 顯示名稱）；v5.10 起每次嘗試成本（IF_CostAttVR_*）與有效時間範圍（IF_HzEff_*）由 Excel 提供，不在此計算。"""
    k = task_names(eng).index(task)
    steps = []

    def add(step, tokens, label, unit, value):
        steps.append((step, tier, tokens, label, unit, value))

    def task_val(name, step, tokens):
        s = b5_task_series(eng, name)
        add(step, tokens, s["label"], s["unit"], s["values"][k])

    task_val("IF_TaskLen", "1 任務長度", "（人類完成時間）")
    task_val(f"IF_HzEff_{tier}", "2 時間範圍（有效值）", "（不分 token 類型；現行）")
    h = series(eng, "B5_H50")
    add("2 時間範圍（層級基準，對照）", "（不分 token 類型）", h["label"], h["unit"], h["values"][tiers_order.index(tier)])
    task_val(f"IF_TaskSucc_{tier}", "3 成功率", "（現行＝標準 harness）")
    task_val(f"IF_TaskSuccSel_{tier}", "3 成功率", "（選定檔案全採用；情境）")
    task_val("IF_TaskTokFresh", "4 每次嘗試（token）", "新鮮輸入")
    task_val("IF_TaskTokCached", "4 每次嘗試（token）", "快取輸入")
    task_val("IF_TaskTokDec", "4 每次嘗試（token）", "思考＋可見輸出（decode）")
    task_val(f"IF_CostAttVR_{tier}", "5 每次嘗試成本（$）", "全 token 類型（VR200）")
    task_val(f"IF_CostSuccVR_{tier}", "6 ÷ p → 每成功任務成本", "全 token 類型（VR200）")
    task_val(f"IF_CostSuccGB_{tier}", "6 ÷ p → 每成功任務成本", "全 token 類型（GB300）")
    task_val(f"IF_RevSucc_{tier}", "7 每成功任務營收", "全 token 類型（OpenAI 有效單價）")
    task_val(f"IF_HarR_{tier}", "8 R（選定 ÷ 標準）", "全 token 類型（VR200）")
    return pd.DataFrame([(a, t, b, c, d, e) for a, t, b, c, d, e in steps],
                        columns=["步驟", "層級", "token 類型", "項目（Excel 標籤）", "單位", "值"])


def b5_front(eng: Engine) -> pd.DataFrame:
    """成功任務成本前緣（VR200）：欄＝任務；列＝最低每成功任務成本、組合（層級｜檔案）、組合成功率。
    只讀 IF_FrontSuccVR／Name／P；『無合格』原樣顯示；不在此重算前緣。"""
    rows = {}
    for name in ("IF_FrontSuccVR", "IF_FrontSuccVRName", "IF_FrontSuccVRP"):
        s = b5_task_series(eng, name)
        rows[f"{s['label']}（{s['unit']}）" if s["unit"] else s["label"]] = [fmt_unit(v, s["unit"]) for v in s["values"]]
    return pd.DataFrame(rows, index=task_names(eng)).T


# ── 治理（v5.11：第 0 層 Source、第 1 層 L1、Checks G 節）──────────────────
# 只讀 GOV_*、L1_*、SRC_* 具名範圍；表頭、列範圍與文字全部來自 Excel（由具名範圍解析列號，不寫死位址或數值）。
SRC_SHEET_PREFIXES = ("SRC_HW_", "SRC_DC_", "SRC_MOD_", "SRC_PERF_", "SRC_PRC_", "SRC_CAP_", "SRC_HAR_", "SRC_DEM_")        # SRC 紀錄名稱前綴（v5.13 加後 4 個；A–W 欄為紀錄、X–Z 欄為檢查公式，不讀）
SRC_LAST_COL = "W"
L1_LAST_COL = "S"


def gov_status(eng: Engine) -> dict[str, object]:
    """Checks G 節合計：GOV_Errors（CI 讀取）、GOV_Warnings、GOV_Info。"""
    return {n: eng.get_name(n) for n in ("GOV_Errors", "GOV_Warnings", "GOV_Info")}


def gov_table(eng: Engine) -> pd.DataFrame:
    """Checks G 節表格（GOV_Table）；表頭取範圍正上一列。"""
    sheet, ref = eng.name_ref("GOV_Table")
    c1, r1, c2, r2 = range_boundaries(ref)
    head = eng.get(sheet, f"{get_column_letter(c1)}{r1 - 1}:{get_column_letter(c2)}{r1 - 1}")[0]
    rows = eng.get_name("GOV_Table")
    return pd.DataFrame(rows, columns=[str(h) for h in head])


def _table_by_names(eng: Engine, sheet: str, row_names: list[str], last_col: str) -> pd.DataFrame:
    """以具名範圍所在列決定資料列，表頭＝首列的上一列；讀 A:last_col。"""
    rows = sorted({range_boundaries(eng.name_ref(n)[1])[1] for n in row_names})
    first, last = rows[0], rows[-1]
    grid = eng.get(sheet, f"A{first - 1}:{last_col}{last}")
    df = pd.DataFrame(grid[1:], columns=[str(h) for h in grid[0]])
    return df[(df.iloc[:, 0].astype(str) != "")].reset_index(drop=True)


def l1_table(eng: Engine) -> pd.DataFrame:
    """L1 頁（第 1 層常用推算值）：列由 L1_ 具名範圍（不含 _Lo／_Hi）決定。"""
    names = [n for n in eng.names if n.startswith("L1_") and not n.endswith(("_Lo", "_Hi"))]
    df = pct_by_unit_col(_table_by_names(eng, eng.name_ref(names[0])[0], names, L1_LAST_COL))   # 單位 % 的列以百分比顯示
    for c in df.columns:                      # 同欄混有數值與文字（例：外部值「—」）時轉為文字，避免表格序列化失敗
        if df[c].map(lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)).nunique() > 1:
            df[c] = df[c].map(lambda v: fmt(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else str(v))
    return df


def src_tables(eng: Engine) -> dict[str, pd.DataFrame]:
    """SRC_* 八頁（唯讀，A–W 欄）：頁名由具名範圍解析。"""
    out = {}
    for p in SRC_SHEET_PREFIXES:
        names = [n for n in eng.names if n.startswith(p)]
        if names:
            out[eng.name_ref(names[0])[0]] = pct_by_unit_col(_table_by_names(eng, eng.name_ref(names[0])[0], names, SRC_LAST_COL))
    return out


# ── 2026-10-24 恢復網站：回本判讀頁與名稱查詢頁（唯讀；只讀具名範圍與 L1 表） ─────────────

L1_COLS = ("L1_ID", "指標或問題", "條件", "基準值", "低", "高", "單位", "區間的定義", "讀法", "主要驅動", "最弱輸入的標記")


@st.cache_data(show_spinner=False)
def l1_rows(_eng: Engine, path_key: str) -> pd.DataFrame:
    """L1 頁全表（第 4 列為表頭；A 欄為 L1_ID）。欄名取自 Excel 第 4 列。path_key 只用於快取失效。"""
    header = [str(x) for x in _eng.row_values("L1", 4, len(L1_COLS))]
    rows = []
    for r in range(5, _eng.max_row("L1") + 1):
        vals = _eng.row_values("L1", r, len(L1_COLS))
        if str(vals[0]).startswith("L1_"):
            rows.append(vals)
    return pd.DataFrame(rows, columns=header)


def l1_lookup(eng: Engine) -> dict[str, dict]:
    df = l1_rows(eng, str(eng.path))
    return {row[df.columns[0]]: dict(row) for _, row in df.iterrows()}


def input_row(eng: Engine, name: str) -> dict:
    """輸入頁（Cap_In、Alloc_In 等；A 標籤、B 單位、C 基準、D 低、E 高、F 標記、G 來源）的整列。"""
    sheet, ref = eng.name_ref(name)
    _, r, _, _ = range_boundaries(ref)
    v = eng.row_values(sheet, r, 7)
    return {"名稱": name, "標籤": v[0], "單位": v[1], "基準": v[2], "低": v[3], "高": v[4], "標記": v[5], "來源／決策": v[6],
            "位置": f"{sheet}!{ref}"}


def header_above(eng: Engine, name: str) -> list:
    """多格具名範圍的欄名：往上找第一列在同一組欄全部有文字的表頭（例：世代名稱）。"""
    sheet, ref = eng.name_ref(name)
    c1, r1, c2, _ = range_boundaries(ref)
    for r in range(r1 - 1, max(r1 - 40, 0), -1):
        vals = eng.row_values(sheet, r, c2)[c1 - 1:c2]
        if all(isinstance(x, str) and x for x in vals):
            return vals
    return [f"欄{i + 1}" for i in range(c2 - c1 + 1)]


def name_label(eng: Engine, name: str) -> tuple[str, str]:
    """任一具名範圍的 (標籤, 單位)：L1 頁取 B／G 欄，其他頁取 A／B 欄（與舊版 series 相同規則）。"""
    sheet, ref = eng.name_ref(name)
    _, r, _, _ = range_boundaries(ref)
    if sheet == "L1":
        v = eng.row_values("L1", r, 7)
        return _label(str(v[1])), str(v[6])
    return _label(str(eng.get(sheet, f"A{r}"))), str(eng.get(sheet, f"B{r}"))
