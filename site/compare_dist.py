#!/usr/bin/env python3
"""比對兩份 site/dist（例：--source xlsx 與 --source textdb）：逐頁逐 token 比較，列出差異。

用法：python3 site/compare_dist.py <A資料夾> <B資料夾> [--csv 輸出.csv] [--rel 1e-9]
分類：來源標示（含活頁簿檔名、「資料來源」、LibreOffice、頁尾）／圖形（SVG 內的座標與刻度）／尾數（相對誤差 ≤ --rel）／數值（其餘）。
以 <tag> 與文字為 token 對位；token 數不同時以 difflib 對齊。每筆差異附上所在表格的表頭、列標籤（取同列第一個文字格）以便定位。
"""
import argparse, csv, difflib, re, sys
from pathlib import Path

TOK = re.compile(r"<[^>]*>|[^<]+")
NUM = re.compile(r"^\s*([+-]?[\d,]*\.?\d+(?:[eE][+-]?\d+)?)\s*(%|[A-Za-z$/·]*)\s*$")
SRC_MARK = ("Tokenomics_v22", "資料來源", "LibreOffice", "文字資料庫", "版面與文字", "模型版本", "沿用 v22.6", "model/CURRENT", "改值一律改", "建置自分支", "Excel", "具名範圍位置", "p_min 為輸入")


def tokens(text):
    return TOK.findall(text)


def num(s):
    m = NUM.match(s.replace("−", "-"))
    if not m:
        return None
    try:
        return float(m.group(1).replace(",", "")), m.group(2)
    except ValueError:
        return None


def svg_flags(toks):
    """每個 token 是否位於 <svg>…</svg> 內（圖的座標與刻度由數字推得，單獨分類）。"""
    out, depth = [], 0
    for t in toks:
        if t.startswith("<svg"):
            depth += 1
        out.append(depth > 0)
        if t.startswith("</svg"):
            depth -= 1
    return out


def context(toks, i):
    """往前找最近的 <tr 之後的第一個文字 token（列標籤）與所在 section 標題。"""
    row = sec = ""
    j = i
    while j > 0 and not toks[j].startswith("<tr"):
        j -= 1
    for k in range(j + 1, min(j + 40, len(toks))):
        if not toks[k].startswith("<") and toks[k].strip():
            row = toks[k].strip()[:60]
            break
    for k in range(i, 0, -1):
        if toks[k].startswith("<h3") or toks[k].startswith("<h2"):
            sec = "".join(t for t in toks[k + 1:k + 4] if not t.startswith("<")).strip()[:60]
            break
    return row, sec


def _sysdiff(ta, tb):
    import subprocess, tempfile, os
    with tempfile.TemporaryDirectory() as d:
        pa, pb = os.path.join(d, "a"), os.path.join(d, "b")
        for p, t in ((pa, ta), (pb, tb)):
            with open(p, "w", encoding="utf-8") as f:
                f.write("\n".join(x.replace("\n", "\\n") for x in t) + "\n")
        r = subprocess.run(["diff", pa, pb], capture_output=True, text=True).stdout
    ops = []
    for ln in r.splitlines():
        m = re.match(r"^(\d+)(?:,(\d+))?([acd])(\d+)(?:,(\d+))?$", ln)
        if not m:
            continue
        a1, a2, op, b1, b2 = m.groups()
        a1, b1 = int(a1), int(b1)
        a2, b2 = int(a2 or a1), int(b2 or b1)
        if op == "a":
            ops.append((op, a1, a1, b1 - 1, b2))
        elif op == "d":
            ops.append((op, a1 - 1, a2, b1, b1))
        else:
            ops.append((op, a1 - 1, a2, b1 - 1, b2))
    return ops


def compare(a_dir, b_dir, rel):
    out = []
    for fa in sorted(Path(a_dir).glob("*.html")):
        fb = Path(b_dir) / fa.name
        ta, tb = tokens(fa.read_text(encoding="utf-8")), tokens(fb.read_text(encoding="utf-8"))
        sa, sb = svg_flags(ta), svg_flags(tb)
        pairs = []
        if len(ta) == len(tb):
            pairs = [(i, i) for i in range(len(ta)) if ta[i] != tb[i]]
        else:                                           # token 數不同：用系統 diff（Myers，快）對齊
            for op, i1, i2, j1, j2 in _sysdiff(ta, tb):
                for k in range(max(i2 - i1, j2 - j1)):
                    pairs.append((i1 + k if i1 + k < i2 else None, j1 + k if j1 + k < j2 else None))
        for i, j in pairs:
            x = ta[i] if i is not None else ""
            y = tb[j] if j is not None else ""
            if any(m in x or m in y for m in SRC_MARK):
                kind = "來源標示"
            elif (i is not None and sa[i]) or (j is not None and sb[j]):
                kind = "圖形"
            else:
                nx, ny = num(x), num(y)
                if nx and ny and nx[1] == ny[1]:
                    d = abs(nx[0] - ny[0])
                    kind = "尾數" if d <= rel * max(abs(nx[0]), abs(ny[0]), 1e-300) else "數值"
                else:
                    kind = "數值" if (nx or ny) else "文字"
            row, sec = context(tb, j) if j is not None else ("", "")
            out.append({"page": fa.name, "kind": kind, "section": sec, "row": row, "a": x.strip()[:120], "b": y.strip()[:120]})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("a"); ap.add_argument("b")
    ap.add_argument("--csv"); ap.add_argument("--rel", type=float, default=1e-9)
    a = ap.parse_args()
    d = compare(a.a, a.b, a.rel)
    from collections import Counter
    c = Counter((r["page"], r["kind"]) for r in d)
    for k, v in sorted(c.items()):
        print(k, v)
    print("合計", Counter(r["kind"] for r in d))
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(d[0].keys()) if d else ["page"])
            w.writeheader(); w.writerows(d)
    return 0


if __name__ == "__main__":
    sys.exit(main())
