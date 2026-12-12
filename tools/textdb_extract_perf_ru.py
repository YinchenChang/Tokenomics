"""把 v22.6 Perf 頁的 Rubin Ultra 4 欄（S:V）搬進 perf 模組（段 2D-1，搬家用；不改任何數值）。

用法：python3 tools/textdb_extract_perf_ru.py        （可重跑；只改 data/formulas/perf.csv 檔尾的 Rubin Ultra 區段）

為什麼這樣做：
- perf 的世代維度是 chip（4 鍵：H100～VR200），cap_in、校準台等模組也用 chip。把 Rubin Ultra 加進 chip 會讓
  那些模組的輸入缺格、結果表多出列，所以不動 chip；Rubin Ultra 在 perf 內以「同名加 _ru」的名稱表示（少一個 chip 維度）。
- v22.6 Perf 的 S:V 欄與 O:R 欄（VR200）逐格是同一條公式（只差世代索引 5），所以每個帶 chip 維度的算式，
  機械改寫出一條 _ru 算式：帶 chip 維度的名稱換成 <名稱>_ru；維度變數 chip 換成文字 "RubinUltra"；
  已用 [chip=鍵] 指定世代的引用（例 tok_gw_year[chip=VR200]）不動。測試會檢查 _ru 算式與機械改寫結果相同（不會走樣）。
- 帶 chip 維度的輸入（規格、機架數、校準效率）：上游頁 Spec_Rack、DC_Cost、Calib 都已搬家，Rubin Ultra 那一欄
  直接以跨模組引用讀 spec_rack、dc_cost、calib_v22（不再新增橋接列）。對應關係由 tools/textdb_extract_perf.py 的
  位址表（哪個名稱來自哪一頁哪一列）與各頁的格對照表機械查出。

本檔不含任何參數值。
"""
import csv
import glob
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "tools"))
from calc import load  # noqa: E402
from textdb_extract_perf import MAP  # noqa: E402

SUFFIX = "_ru"
GEN_KEY = "RubinUltra"
GEN_INDEX = 5          # v22.6 Perf 第 6 列的世代索引
MARK = "Rubin Ultra（v22.6 Perf S:V 欄；段 2D-1）"
FORMULAS = os.path.join(REPO, "data", "formulas", "perf.csv")
ROWMAP = os.path.join(REPO, "tests", "calc", "perf_rowmap.csv")
_TOK = re.compile(r'"[^"]*"|([A-Za-z_][A-Za-z0-9_.]*)(\[[^\]]*\])?')


def ru_name(name):
    return name + SUFFIX


def rewrite(expr, chip_names):
    """帶 chip 維度的名稱 → <名稱>_ru；維度變數 chip → "RubinUltra"；[chip=鍵] 的引用不動；函式名不動。"""
    def sub(m):
        ident, sel = m.group(1), m.group(2) or ""
        if ident is None:
            return m.group(0)
        if expr[m.end():].lstrip().startswith("(") and not sel:
            return m.group(0)
        if ident == "chip" and not sel:
            return f'"{GEN_KEY}"'
        if ident in chip_names and not re.search(r"(^|[\[,\s])chip\s*=", sel):
            return ru_name(ident) + sel
        return m.group(0)
    return _TOK.sub(sub, expr)


def upstream_index():
    """(頁, 格) → (模組, 名稱, {維度: 鍵})：各頁的格對照表（status=ok）。"""
    out = {}
    for path in sorted(glob.glob(os.path.join(REPO, "tests", "calc", "*cellmap*.csv"))):
        with open(path, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r.get("status") == "ok" and r.get("name"):
                    coords = dict(x.split("=", 1) for x in r["coords"].split(";") if x)
                    out.setdefault((r["sheet"], r["cell"]), (r["module"], r["name"], coords))
    return out


def base_rows():
    with open(FORMULAS, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    return [r for r in rows if MARK not in r["note_zh"]]


def build():
    base = base_rows()
    tmp = FORMULAS + ".tmp"          # 先寫回只有原有列的算式表，載入模組以取得每個名稱的維度
    write(base, tmp)
    os.replace(tmp, FORMULAS)
    m = load("perf", REPO)
    chip_names = {n for n in list(m.inputs) + list(m.formulas) if "chip" in m.dims_of(n)}
    with open(ROWMAP, encoding="utf-8") as f:
        row_of = {r["name"]: r["perf_row"] for r in csv.DictReader(f)}
    up = upstream_index()
    bymap = {x[0]: x for x in MAP}
    new = []
    for name in m.inputs:                       # 帶 chip 維度的輸入 → 跨模組引用
        if name not in chip_names:
            continue
        if name not in bymap or not callable(bymap[name][4]):
            raise SystemExit(f"perf 輸入 {name} 帶 chip 維度，但位址表找不到它的上游格")
        _, _, sheet, row, colfn, _, _, _ = bymap[name]
        cell = f"{colfn(GEN_INDEX)}{row}"
        if (sheet, cell) not in up:
            raise SystemExit(f"{name}：上游格 {sheet}!{cell} 不在任何已搬模組的格對照表")
        mod, uname, coords = up[(sheet, cell)]
        if coords.get("gen") != GEN_KEY:
            raise SystemExit(f"{name}：{sheet}!{cell} 對到 {mod}.{uname}{coords}，不是 Rubin Ultra")
        udims = load(mod, REPO).dims_of(uname)   # 對照表的格可能帶有名稱本身沒有的維度（例：成本情境三欄同值）
        sel = ", ".join(f"{d}={k}" for d, k in coords.items() if d in udims)
        dims = [d for d in m.dims_of(name) if d != "chip"]
        where = f"Perf 第 {row_of[name]} 列" if name in row_of else "上游值（不是 Perf 的一列）"
        new.append(dict(name=ru_name(name), dims=",".join(dims), expr=f"{mod}.{uname}[{sel}]",
                        unit=m.inputs[name]["unit"],
                        note_zh=f"{MARK}：{name} 的 Rubin Ultra 欄；讀已搬模組 {mod}（v22.6 {sheet}!{cell}）。{where}"))
    for r in base:                              # 帶 chip 維度的算式 → 機械改寫
        name = r["name"]
        if name not in chip_names:
            continue
        dims = [d for d in m.dims_of(name) if d != "chip"]
        new.append(dict(name=ru_name(name), dims=",".join(dims), expr=rewrite(r["expr"], chip_names), unit=r["unit"],
                        note_zh=f"{MARK}：算式由 {name} 機械改寫（帶 chip 維度的名稱換成 {SUFFIX} 名稱）。{r['note_zh']}"))
    clash = {r["name"] for r in new} & {r["name"] for r in base}
    if clash:
        raise SystemExit(f"名稱衝突：{sorted(clash)}")
    write(base + new, FORMULAS)
    print(f"perf：帶 chip 維度的輸入 {sum(1 for n in m.inputs if n in chip_names)} 個 → 跨模組引用；"
          f"帶 chip 維度的算式 {sum(1 for r in base if r['name'] in chip_names)} 條 → {SUFFIX} 算式；共新增 {len(new)} 列")


def write(rows, path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["name", "dims", "expr", "unit", "note_zh"], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    build()
