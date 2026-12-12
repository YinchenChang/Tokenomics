#!/usr/bin/env python3
"""文字資料庫 段 2B-A：把 v22.6 活頁簿的來源登錄頁（SRC_*，SRC_Index 除外）原樣搬成 CSV。

用法：python3 tools/textdb_extract_src.py [--xlsx model/<活頁簿>.xlsx]

產出（全部可重跑覆寫）：
  data/src/<頁名>.csv       一列一筆來源紀錄（活頁簿第 5 列起的每一列），欄名見 _columns.csv
  data/src/_columns.csv     每頁每一欄：活頁簿欄字母、英文欄名、中文表頭（第 4 列原文）
  data/src/_sheet_notes.csv 每頁第 1–3 列的說明文字（原文）

規則（CLAUDE.md 第 6 節：不得刪除或改寫來源、標記、查核狀態欄）：
  - 每格照抄，不改任何字；數字以最短可還原寫法（int 照寫、float 用 repr）；空格寫空字串。
  - 公式格（各頁右側的檢查欄、同指標鍵欄）：值欄存 LibreOffice 重算後的快取值，原公式逐欄寫在 formula_note
    （格式「欄名=公式」，多欄以「 ｜ 」分隔）。
  - 第一欄 xlsx_row 記活頁簿列號，方便回查。
本檔只含欄名對照（表頭文字 → 英文欄名），沒有任何數值參數。
"""
import argparse
import csv
import os
import sys

import openpyxl
from openpyxl.utils import get_column_letter

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HEADER_ROW = 4
FIRST_DATA_ROW = 5
NOTE_ROWS = (1, 2, 3)
EXCLUDE = {"SRC_Index"}

# 活頁簿第 4 列表頭（原文）→ 英文欄名。表頭不在此表時報錯（不猜）。
FIELD = {
    "SRC_ID": "src_id",
    "指標": "metric",
    "數值": "value",
    "低": "low",
    "高": "high",
    "單位": "unit",
    "口徑": "basis",
    "適用對象": "applies_to",
    "日期": "date",
    "出處": "source",
    "來源等級": "grade",
    "立場": "stance",
    "立場說明": "stance_note",
    "一手／二手": "hand",
    "狀態": "status",
    "取代者": "superseded_by",
    "Evidence ID": "evidence_id",
    "第二來源 SRC_ID": "second_src_id",
    "審查日": "review_date",
    "Andy 原話": "andy_quote",
    "原 S 編號": "orig_s_id",
    "模型使用位置": "model_use",
    "備註": "note",
    "同指標同口徑 Active 數（公式）": "chk_active_same_key",
    "缺 Evidence（公式）": "chk_missing_evidence",
    "利害關係方缺第二來源（公式）": "chk_interested_no_second",
    "同指標鍵（公式；X 欄用，v5.12）": "same_metric_key",
    # SRC_Perf 的量測條件欄
    "平台": "platform",
    "軟體／日期": "software_date",
    "ISL": "isl",
    "OSL": "osl",
    "每用戶速度 tok/s": "user_tps",
    "MTP（1＝有）": "mtp",
    "token 口徑": "token_basis",
    # SRC_Price 的價格分層欄（v5.29）
    "價格層（隨需／預留／長約）": "price_tier",
    "合約期（月）": "contract_months",
    "客戶規模": "customer_size",
    "可中斷性（是／否）": "interruptible",
    "計價單位（token／GPU-hr／MW-year）": "pricing_unit",
}


def fmt(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return repr(v)
    if isinstance(v, str):
        return v
    raise SystemExit(f"未預期的儲存格型別 {type(v).__name__}：{v!r}")


def src_sheets(wb):
    return [ws.title for ws in wb.worksheets if ws.title.startswith("SRC_") and ws.title not in EXCLUDE]


def columns_of(ws):
    """回傳 [(欄號, 欄字母, 英文欄名, 中文表頭)]，依欄序。"""
    out = []
    for c in range(1, ws.max_column + 1):
        h = ws.cell(HEADER_ROW, c).value
        if h is None:
            continue
        if h not in FIELD:
            raise SystemExit(f"{ws.title}!{get_column_letter(c)}{HEADER_ROW} 表頭 {h!r} 不在欄名對照表")
        out.append((c, get_column_letter(c), FIELD[h], h))
    names = [x[2] for x in out]
    if len(set(names)) != len(names):
        raise SystemExit(f"{ws.title}：英文欄名重複 {names}")
    return out


def extract_sheet(wf, wv, sheet):
    ws, vs = wf[sheet], wv[sheet]
    cols = columns_of(ws)
    used = {c for c, *_ in cols}
    rows = []
    for r in range(FIRST_DATA_ROW, ws.max_row + 1):
        if all(ws.cell(r, c).value is None for c in range(1, ws.max_column + 1)):
            continue
        stray = [f"{get_column_letter(c)}{r}" for c in range(1, ws.max_column + 1)
                 if c not in used and ws.cell(r, c).value is not None]
        if stray:
            raise SystemExit(f"{sheet}：表頭外有值的格 {stray}")
        rec = {"xlsx_row": str(r)}
        notes = []
        for c, letter, field, _ in cols:
            raw = ws.cell(r, c).value
            if isinstance(raw, str) and raw.startswith("="):
                rec[field] = fmt(vs.cell(r, c).value)
                notes.append(f"{field}={raw}")
            else:
                rec[field] = fmt(raw)
        rec["formula_note"] = " ｜ ".join(notes)
        rows.append(rec)
    header = ["xlsx_row"] + [x[2] for x in cols] + ["formula_note"]
    return header, rows, cols


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--xlsx", default=None, help="預設 model/CURRENT 指的活頁簿")
    a = ap.parse_args(argv)
    xlsx = a.xlsx or os.path.join(REPO, "model", open(os.path.join(REPO, "model", "CURRENT")).read().strip())
    wf = openpyxl.load_workbook(xlsx)
    wv = openpyxl.load_workbook(xlsx, data_only=True)
    out_dir = os.path.join(REPO, "data", "src")
    os.makedirs(out_dir, exist_ok=True)
    col_rows, note_rows = [], []
    for sheet in src_sheets(wf):
        header, rows, cols = extract_sheet(wf, wv, sheet)
        with open(os.path.join(out_dir, f"{sheet}.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=header, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        for c, letter, field, zh in cols:
            col_rows.append([sheet, letter, field, zh])
        for r in NOTE_ROWS:
            v = wf[sheet].cell(r, 1).value
            if v is not None:
                note_rows.append([sheet, r, fmt(v)])
        print(f"{sheet}：{len(rows)} 列、{len(cols)} 欄")
    with open(os.path.join(out_dir, "_columns.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["sheet", "xlsx_col", "field", "header_zh"])
        w.writerows(col_rows)
    with open(os.path.join(out_dir, "_sheet_notes.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["sheet", "xlsx_row", "text"])
        w.writerows(note_rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
