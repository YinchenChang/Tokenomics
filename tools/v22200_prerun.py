"""v22.2 預期變動 CSV：在 v22.1 的暫存複本上只改 5 個來源值（與證據檔 docs/evidence/20261204_GPT-6.2_Astra_Sol/README.md 第 3 節相同的預檢），
以 LibreOffice 重算後逐格比較（與 builder 無關的獨立路徑，用來核對 builder 的結果）。

用法：python3 tools/v22200_prerun.py <v22.1.xlsx（LibreOffice 重算存檔）> <輸出 csv> [<暫存資料夾>]

改動：SRC_PRC_009 10 → 8、SRC_PRC_010 1 → 0.4、SRC_PRC_011 50 → 40、SRC_CAP_025 55 → 57、SRC_CAP_026 57 → 62。
輸出：v22.1 值與預檢值不同的每一格（相對容差 1e-9），欄位「工作表,儲存格,v22.1 值,預檢值（LibreOffice 重算）,來源」。"""
import csv
import shutil
import sys
import tempfile
from pathlib import Path

import openpyxl

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests" / "parity"))
from parity_lib import lo_recalc  # noqa: E402

SRC = "v22.2：GPT-6.2 牌價與能力指數預檢（只改 SRC_PRC_009／010／011、SRC_CAP_025／026 五個值；證據檔 20261204_GPT-6.2_Astra_Sol）"
CHANGES = {("SRC_Price", "SRC_PRC_009"): 8, ("SRC_Price", "SRC_PRC_010"): 0.4, ("SRC_Price", "SRC_PRC_011"): 40,
           ("SRC_Cap", "SRC_CAP_025"): 57, ("SRC_Cap", "SRC_CAP_026"): 62}


def same(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= 1e-12 or abs(a - b) <= 1e-9 * max(abs(a), abs(b))
    return a == b


def main():
    base, out = Path(sys.argv[1]), Path(sys.argv[2])
    tmp = Path(sys.argv[3]) if len(sys.argv) > 3 else Path(tempfile.mkdtemp(prefix="v22200pre_"))
    tmp.mkdir(parents=True, exist_ok=True)
    s = tmp / base.name
    wb = openpyxl.load_workbook(base)
    for (sh, sid), v in CHANGES.items():
        ws = wb[sh]
        r = next(r for r in range(5, ws.max_row + 1) if ws.cell(r, 1).value == sid)
        ws.cell(r, 3).value = v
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
        wr.writerow(["工作表", "儲存格", "v22.1 值", "預檢值（LibreOffice 重算）", "來源"])
        wr.writerows(sorted(rows, key=lambda x: (x[0], x[1])))
    print("cells", len(rows), "->", out)
    shutil.rmtree(tmp / "lo", ignore_errors=True)


if __name__ == "__main__":
    main()
