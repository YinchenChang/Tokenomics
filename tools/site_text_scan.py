#!/usr/bin/env python3
"""網站固定文字掃描（2026-12-15）：textdb 現行模式下，網站各頁讀到的「固定文字格」（活頁簿 v22.6 非公式的文字）裡出現的數字
與定性比較，和同列「文字資料庫現行值 ≠ v22.6 存值」的格比對，列出可能已不符的句子。

做法：(1) 以 textdb 現行模式建置全部頁面（暫不套用更正表），記錄讀到的非公式文字格（含數字者）；
(2) 每個文字格取同列數字格，若某格 v22.6 存值四捨五入到句中寫的位數後等於句中某個數字（百分比先乘 100），而現值不等，列為「數字命中」；
(3) 句中有「同量級、約…、…分之…、1/N、N 倍、N%、數量級」等量級說法、且同列有格改值者，列為「量級說法」，供人工判定。
輸出 CSV：頁、頁名、格、原句、命中數字、命中格 v22.6→現值、是否量級說法。判定與更正在 data/site/text_overrides.csv。
用法：python3 tools/site_text_scan.py [--out docs/reports/....csv]   （建置約 1 分鐘，記憶體約 3 GB，不可與其他重算並行）
"""
import argparse
import csv
import importlib.util
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "site"))
sys.path.insert(0, str(ROOT / "tools"))

from openpyxl.utils import get_column_letter  # noqa: E402

from app import textdb_workbook as T  # noqa: E402

NUM = re.compile(r"(?<![A-Za-z_\d.])(\d[\d,]*\.?\d*)(%?)")
QUAL = re.compile(r"同量級|同一量級|約\s*\d|分之|1/\d+|\d+\s*倍|約\s*[\d.]+%|數量級")


def scan():
    rec = {}
    orig = T.TextDBWorkbook._cell
    T.TextDBWorkbook._load_text_overrides = staticmethod(lambda: {})     # 掃描看原文

    def hook(self, sheet, cell):
        v = orig(self, sheet, cell)
        if isinstance(v, str) and any(ch.isdigit() for ch in v):
            f = self._tim.wf[sheet][cell].value
            key = (sheet, cell)
            if not (isinstance(f, str) and f.startswith("=")) and key not in self._over and key not in self._const and key not in self._live:
                rec.setdefault(key, {"text": v, "pages": set()})["pages"].add(self.page)
        return v
    T.TextDBWorkbook._cell = hook
    spec = importlib.util.spec_from_file_location("bs", ROOT / "site" / "build_site.py")
    b = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    out = Path(tempfile.mkdtemp())
    holder = {}
    orig_init = T.TextDBWorkbook.__init__

    def init(self, *a, **k):
        orig_init(self, *a, **k)
        holder["wb"] = self
    T.TextDBWorkbook.__init__ = init
    b.build(out, source="textdb")
    wb = holder["wb"]
    cache = {}

    def changed_in_row(sh, r):
        if (sh, r) in cache:
            return cache[(sh, r)]
        ws, res = wb._wb[sh], []
        for c in range(1, ws.max_column + 1):
            L = get_column_letter(c)
            ov = ws[f"{L}{r}"].value
            if isinstance(ov, (int, float)) and not isinstance(ov, bool):
                try:
                    nv = wb._cell(sh, f"{L}{r}")
                except Exception:
                    continue
                if isinstance(nv, (int, float)) and abs(nv - ov) > 1e-9 * max(abs(ov), abs(nv), 1e-300):
                    res.append((L, ov, nv))
        cache[(sh, r)] = res
        return res

    rows = []
    for (sh, cell), e in sorted(rec.items()):
        r = int(re.sub(r"[A-Z]", "", cell))
        ch = changed_in_row(sh, r)
        if not ch:
            continue
        hits = []
        for m in NUM.finditer(e["text"]):
            s = m.group(1).replace(",", "")
            try:
                x = float(s)
            except ValueError:
                continue
            dec = len(s.split(".")[1]) if "." in s else 0
            sc = 100 if m.group(2) else 1
            for L, ov, nv in ch:
                if round(ov * sc, dec) == round(x, dec) and round(nv * sc, dec) != round(x, dec):
                    hits.append(f"{m.group(0)}｜{L}{r}：{ov:.6g}→{nv:.6g}")
        q = bool(QUAL.search(e["text"]))
        if hits or q:
            rows.append([",".join(sorted(e["pages"])), sh, cell, e["text"], "；".join(hits), "是" if q else ""])
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs" / "reports" / "20261215_網站讀法文字更正_掃描.csv"))
    a = ap.parse_args()
    rows = scan()
    with open(a.out, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["頁", "活頁簿頁", "格", "原句", "數字命中（句中數字｜同列格 v22.6→現值）", "量級說法"])
        w.writerows(rows)
    print(f"候選 {len(rows)} 句 → {a.out}")


if __name__ == "__main__":
    main()
