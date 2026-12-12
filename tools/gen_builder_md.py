#!/usr/bin/env python3
"""由 builder/*.py 重新產生 docs/builder/Tokenomics_builder_v5.md（CLAUDE.md 第 4a 節第 4 點；標題與各檔區塊格式不變）。
用法：python3 tools/gen_builder_md.py [--note "<本版變動說明>"] [--title "<新標題>"]
只重排檔案內容，不改內容；檔案順序依現有 md，新檔插入指定位置。"""
import argparse
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MD = REPO / "docs" / "builder" / "Tokenomics_builder_v5.md"
AFTER = {"block6.py": "block5.py", "gov_seed3.py": "gov_seed2.py", "gov_seed4.py": "gov_seed3.py", "v518.py": "gov_seed4.py", "v519.py": "v518.py", "v520.py": "v519.py", "v521.py": "v520.py", "v522.py": "v521.py", "v523.py": "v522.py", "v524.py": "v523.py", "v525.py": "v524.py", "v526.py": "v525.py", "v527.py": "v526.py", "v529.py": "v527.py", "deps.py": "v529.py", "v530.py": "deps.py", "v531.py": "v530.py", "v532.py": "v531.py", "v533.py": "v532.py", "v534.py": "v533.py", "v535.py": "v534.py", "v536.py": "v535.py", "v600.py": "v536.py", "v601.py": "v600.py", "v602.py": "v601.py", "v603.py": "v602.py", "v700.py": "v603.py", "v800.py": "v700.py",
         "v810.py": "v800.py", "v1000.py": "v810.py", "v1010.py": "v1000.py", "v1010_gov.py": "v1010.py", "v1010_marks.py": "v1010_gov.py", "v1010_text.py": "v1010_marks.py",
         "v1020.py": "v1010_text.py", "v1030.py": "v1020.py", "v1100.py": "v1030.py", "v1200.py": "v1100.py", "v1300.py": "v1200.py", "v1310.py": "v1300.py", "v1400.py": "v1310.py", "v1410.py": "v1400.py", "v1420.py": "v1410.py", "v1500.py": "v1420.py", "v1510.py": "v1500.py", "v1520.py": "v1510.py", "v1530.py": "v1520.py", "v1600.py": "v1530.py", "v1700.py": "v1600.py", "v1710.py": "v1700.py", "v1720.py": "v1710.py", "v1800.py": "v1720.py", "v1900.py": "v1800.py", "v1910.py": "v1900.py", "v2000.py": "v1910.py", "v2010.py": "v2000.py", "v2100.py": "v2010.py", "v2110.py": "v2100.py", "v2120.py": "v2110.py", "v2130.py": "v2120.py", "v2140.py": "v2130.py", "v2150.py": "v2140.py", "v2160.py": "v2150.py", "v2170.py": "v2160.py", "v2180.py": "v2170.py", "v2190.py": "v2180.py", "v21100.py": "v2190.py", "tiers.py": "common.py", "v21110.py": "v21100.py", "v21120.py": "v21110.py", "v22000.py": "v21120.py", "v22100.py": "v22000.py", "v22200.py": "v22100.py", "v22300.py": "v22200.py", "v22400.py": "v22300.py", "v22500.py": "v22400.py", "v22600.py": "v22500.py"}      # 新檔放在哪個檔之後（v12.0：補上 v810 起漏列的 9 檔與 v1200）


def parse(text):
    parts = re.split(r"^## (\S+\.py)\n\n```python\n", text, flags=re.M)
    head, blocks = parts[0], {}
    order = []
    for name, body in zip(parts[1::2], parts[2::2]):
        code = body[: body.rindex("\n```")]
        blocks[name] = code; order.append(name)
    return head, order, blocks


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--note", default=""); ap.add_argument("--title", default="")
    a = ap.parse_args()
    head, order, _ = parse(MD.read_text(encoding="utf-8"))
    for new, after in AFTER.items():
        if new not in order and (REPO / "builder" / new).exists(): order.insert(order.index(after) + 1, new)
    if a.title:
        head = re.sub(r"\A# .*\n", a.title + "\n", head, count=1)
    if a.note and a.note not in head:
        lines = head.split("\n"); i = max(k for k, l in enumerate(lines) if l.startswith("- v5."))
        lines.insert(i + 1, a.note); head = "\n".join(lines)
    out = [head.rstrip("\n") + "\n"]
    for n in order:
        out.append(f"## {n}\n\n```python\n{(REPO / 'builder' / n).read_text(encoding='utf-8').rstrip(chr(10))}\n```\n")
    MD.write_text("\n".join(out), encoding="utf-8")
    print("written", MD, len(order), "files")


if __name__ == "__main__":
    main()
