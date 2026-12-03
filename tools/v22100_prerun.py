"""v22.1 預期變動 CSV：在 v22.0 的暫存複本上預跑「AA v5.0.2 指數＋Gemini 4 四款」造成的前緣變動，以 LibreOffice 重算後逐格比較
（同 v22.0 的做法：與 builder 無關的獨立路徑，用來核對 builder 的結果）。

用法：python3 tools/v22100_prerun.py <v22.0.xlsx（LibreOffice 重算存檔）> <輸出 csv> [<暫存資料夾>]

暫存複本（不建 F2／A2 結構；數字取自證據檔 docs/evidence/20261203_AA_v5.0.2_Gemini4/README.md，不讀 builder 的表）：
  1. Cap_In I46:I59 寫入 v5.0.2 指數（Kimi K3 空白）。
  2. 前緣另以 Python 獨立計算（候選＝v22.0 的 14 列＋Gemini 4 四款；合格＝指數 ≥ 該層級 OpenAI 模型的門檻；混合單價＝
     (ISL×((1−χ)×新鮮＋χ×快取)＋OSL×輸出)÷(ISL＋OSL)，時段係數沿用 Price_Frontier D 欄），把 Price_Frontier B 節第 25–29、31–34 列的四個層級欄
     以常數覆蓋；其餘全部由 LibreOffice 重算。
輸出：v22.0 值與預檢值不同的每一格（相對容差 1e-9），欄位「工作表,儲存格,v22.0 值,預檢值（LibreOffice 重算）,來源」。"""
import csv
import shutil
import sys
import tempfile
from pathlib import Path

import openpyxl

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests" / "parity"))
from parity_lib import lo_recalc  # noqa: E402

SRC = "v22.1：AA v5.0.2 指數整表換版＋Gemini 4 四款進前緣（證據檔 20261203_AA_v5.0.2_Gemini4）"

# 證據檔第 1 節（Cap_In 第 46–59 列的順序）；Kimi K3（第 57 列）空白
INDEX = {46: 28, 47: 55, 48: 57, 49: 50, 50: 44, 51: 59, 52: 32, 53: 23, 54: 32, 55: 28, 56: 34, 57: None, 58: 19, 59: 51}
# 證據檔第 1、2 節：名稱、國別、(新鮮, 快取, 輸出)、指數
GEMINI = [("Gemini 4 Argon", "美國", (4.00, 0.20, 20.00), 51), ("Gemini 4 Carbon", "美國", (4.00, 0.20, 20.00), 60),
          ("Gemini 4 Neon", "美國", (3.00, 0.15, 15.00), 62), ("Gemini 4 Hydrogen", "美國", (1.50, 0.075, 7.50), 54)]
TIER_POS = (1, 2, 3, 14)      # Luna、Sol、Astra、Terra 在 Cap_In F 節的位置（第 46、47、48、59 列）


def same(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= 1e-12 or abs(a - b) <= 1e-9 * max(abs(a), abs(b))
    return a == b


def frontier(base_v):
    pf = base_v["Price_Frontier"]
    nm = lambda n: base_v[base_v.defined_names[n].attr_text.rsplit("!", 1)[0].strip("'")][base_v.defined_names[n].attr_text.rsplit("!", 1)[1].replace("$", "")].value
    chi = nm("B4_CacheHit")
    isl = [base_v["Serving"].cell(23, 3 + t).value for t in range(4)]
    osl = [base_v["Serving"].cell(24, 3 + t).value for t in range(4)]
    cands = []     # (name, country, peak factor, in, cache, out, index) — Price_Frontier E／F／G 已含時段係數
    for k in range(14):
        r = 6 + k
        cands.append((pf.cell(r, 1).value, pf.cell(r, 2).value, pf.cell(r, 4).value, pf.cell(r, 5).value, pf.cell(r, 6).value, pf.cell(r, 7).value, INDEX[46 + k]))
    for name, ctry, (a, b, c), idx in GEMINI:
        cands.append((name, ctry, 1.0, a, b, c, idx))     # 時段係數 1（無尖峰離峰價）；快取價已給
    out = {}
    for t in range(4):
        thr = INDEX[46 + TIER_POS[t] - 1]
        mix = lambda cd: (isl[t] * ((1 - chi) * cd[3] + chi * cd[4]) + osl[t] * cd[5]) / (isl[t] + osl[t])
        qual = [(mix(cd), i) for i, cd in enumerate(cands) if cd[6] is not None and thr is not None and cd[6] >= thr]
        own = cands[TIER_POS[t] - 1]
        if qual:
            p, i = min(qual)       # 並列：先 A 節（前 14 列）再 A2，同節取列號小者＝清單序
            row = cands[i]
        else:
            p, row = mix(own), own
        cn = [(mix(cd), i) for i, cd in enumerate(cands) if cd[6] is not None and thr is not None and cd[6] >= thr and cd[1] == "中國"]
        if cn:
            cp, ci = min(cn)
            cnm, cnk = cands[ci][0], len(cn)
        else:
            cp, cnm, cnk = "無合格", "—", 0
        out[t] = dict(p=p, model=row[0], fin=row[3], fc=row[4], fo=row[5],
                      cn=cp, cnm=cnm, cnk=cnk, oai=mix(own))
    return out


def main():
    base, out = Path(sys.argv[1]), Path(sys.argv[2])
    tmp = Path(sys.argv[3]) if len(sys.argv) > 3 else Path(tempfile.mkdtemp(prefix="v22100pre_"))
    tmp.mkdir(parents=True, exist_ok=True)
    s = tmp / base.name
    bv = openpyxl.load_workbook(base, data_only=True)
    fr = frontier(bv)
    wb = openpyxl.load_workbook(base)
    ci = wb["Cap_In"]
    for r, v in INDEX.items():
        ci.cell(r, 9).value = v
    pf = wb["Price_Frontier"]
    assert pf["A25"].value.startswith("前緣 混合單價") and pf["A26"].value == "前緣模型" and pf["A34"].value.startswith("中國廠商 合格家數"), (pf["A25"].value, pf["A26"].value)
    for t in range(4):
        col = 3 + t
        d = fr[t]
        pf.cell(25, col).value = d["p"]
        pf.cell(26, col).value = d["model"]
        pf.cell(27, col).value = d["fin"]
        pf.cell(28, col).value = d["fc"]
        pf.cell(29, col).value = d["fo"]
        pf.cell(31, col).value = d["cn"]
        pf.cell(32, col).value = d["cnm"]
        pf.cell(34, col).value = d["cnk"]
    wb.save(s)
    o = lo_recalc(s, tmp / "lo")
    a = openpyxl.load_workbook(base, data_only=True)
    b = openpyxl.load_workbook(o, data_only=True)
    rows = []
    for w in a.worksheets:
        wb2 = b[w.title]
        for row in w.iter_rows():
            for cell in row:
                y = wb2.cell(cell.row, cell.column).value
                if not same(cell.value, y):
                    rows.append((w.title, cell.coordinate, cell.value, y, SRC))
    with open(out, "w", encoding="utf-8-sig", newline="") as fh:
        wr = csv.writer(fh)
        wr.writerow(["工作表", "儲存格", "v22.0 值", "預檢值（LibreOffice 重算）", "來源"])
        wr.writerows(sorted(rows, key=lambda x: (x[0], x[1])))
    print("frontier:", {t: (fr[t]["model"], round(fr[t]["p"], 4)) for t in fr})
    print("cells", len(rows), "->", out)
    shutil.rmtree(tmp / "lo", ignore_errors=True)


if __name__ == "__main__":
    main()
