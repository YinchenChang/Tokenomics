#!/usr/bin/env python3
"""文字資料庫 段 2B-B2：名稱快照產生器（過渡期：文字資料庫＋v22.6 活頁簿）。

用法：
  python3 tools/textdb_snapshot.py --out <快照.json> [--names <名稱清單>] [--optional a,b] [--baseline]
         [--coverage data/results/_snapshot_coverage.csv]

輸出格式與 company-models `tools/tokenomics/import_tokenomics.py` 相同（頂層 source、items；每個名稱的
sheet、ref、label、unit、kind、values、cell／cells、L1 的 condition／range／external、SRC_ 的 record、
IFC_ 的 by_name），另加兩項：
  - 每個名稱的 `valueSource`：`textdb:<模組>.<名稱>`（多個以「;」分隔）或 `xlsx:v22.6`；
  - 頂層 `textdb`：產生工具、模式、各取值來源的名稱數。import_tokenomics 的讀者不讀這兩項。
取值規則：data/names/_interface_map.csv 中 producible=yes 的名稱，值（含 L1 的低／高、外部低／高，SRC_ 的同列紀錄）
取文字資料庫的結果（段 G3 起：RNG_StaleFlag 取 tools/textdb_gov.py 的程式檢查結果；治理欄名稱段起：IFC_ 四個名稱取 data/names/_interface_gov.csv 的資料欄）；其餘名稱、以及所有名稱的標籤、單位、條件、區間定義文字，取活頁簿（v22.6，LibreOffice 重算後的快取值）。
--baseline：文字模組一律以 tests/calc/baseline_v22_6/ 的基線輸入重算（有基線的是 training 與 perf；
其他模組的輸入表尚未改值，本身就是 v22.6）。段 2D-1 起：perf 以基線輸入資料夾載入，讀 perf 的模組（例 unit_cost）
在 --baseline 時也改讀這個基線 perf。段 2F 起：--baseline 時每個模組的整棵上游都換成基線
（perf 讀基線輸入、training 以基線覆寫）再由上游往下重算。
名稱清單：一行一個，`#` 之後為註解，行尾 `optional`＝活頁簿沒有時記 {"missing": true}。預設 data/names/_downstream_names.txt。
與 import_tokenomics 的差異：另接受 IF_Hdr*、RNG_（下游 tk_link 直接讀這些名稱；import_tokenomics 會拒收）。
"""
import argparse
import csv
import datetime
import json
import os
import re
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "tools"))

import openpyxl  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402

from textdb_interface_map import Workbook, gov_table, read_csv, src_records  # noqa: E402

GEN_CODES = [('Hopper', 'H100'), ('GB200', 'GB200'), ('GB300', 'GB300'), ('VR200', 'VR200'), ('Rubin Ultra', 'RU')]
SRC_FIELDS = {2: '指標', 4: '低', 5: '高', 6: '單位', 7: '口徑', 9: '日期', 10: '出處', 11: '來源等級', 15: '狀態'}
ALLOWED_PREFIX = ('IF_', 'IFW_', 'IFC_', 'L1_', 'SRC_', 'RNG_')
NOTE = '主值取「基準」成本情境；低成本／高成本只作敏感度。每 GW＝IT 關鍵電力（Tokenomics Interface 第 1 列）。'
XLSX_TAG = "xlsx:v22.6"


def rel(p):
    return os.path.join(REPO, p)


def gen_code(header):
    for key, code in GEN_CODES:
        if str(header).startswith(key):
            return code
    raise SystemExit(f'無法辨識的世代表頭：{header!r}')


def read_names(path):
    req, opt = [], []
    for ln in open(path, encoding='utf-8'):
        ln = ln.split('#', 1)[0].strip()
        if not ln:
            continue
        parts = ln.split()
        if not parts[0].startswith(ALLOWED_PREFIX):
            raise SystemExit(f'名稱不合規則：{parts[0]}')
        (opt if len(parts) > 1 and parts[1].lower() == 'optional' else req).append(parts[0])
    return req, opt


def src_typed(field, text):
    """data/src 的文字 → 活頁簿的型別（README：date 一律文字；其他能讀成數字的是數字）。"""
    if text == "":
        return None
    if field == "date":
        return text
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        return text


# ---------------------------------------------------------------- 文字資料庫的值
BASELINE_INPUT_MODULES = {"alloc"}


class TextDB:
    def __init__(self, baseline):
        from calc import load
        self.baseline = baseline
        self.models = {}
        self._load = load
        self.src = src_records()
        self.src_cols = {(r["sheet"], r["xlsx_col"]): r["field"] for r in read_csv(rel("data/src/_columns.csv"))}

    def _perf_baseline(self):
        if "perf@baseline" not in self.models:
            self.models["perf@baseline"] = self._load("perf", REPO, inputs_dir=rel("tests/calc/baseline_v22_6"))
        return self.models["perf@baseline"]

    @staticmethod
    def _shared_baseline(m):
        """共用輸入檔（rollout_ref.csv；2026-12-15）：training 以外的模組以基線值覆寫（見 training_cases.baseline_overrides）。"""
        from training_cases import baseline_overrides
        return baseline_overrides(m, rel("tests/calc/baseline_v22_6")) or None

    def _to_baseline(self, m):
        """把 m 的整棵上游（含上游的上游）換成 v22.6 基線並由最上游往下重算：perf 讀基線輸入、training 以基線覆寫。
        段 2F：theory_rev、amortize 等經 fleet_1gw、training 讀到改過值的輸入，只換 perf 不夠。"""
        from training_cases import baseline_overrides
        for k in list(m.ext):
            if k == "perf":
                m.ext[k] = self._perf_baseline()
                continue
            child = m.ext[k]
            self._to_baseline(child)
            if k == "training":
                child.compute(baseline_overrides(child, rel("tests/calc/baseline_v22_6")))
            else:
                child.compute(self._shared_baseline(child))

    def model(self, mod):
        if mod not in self.models:
            if self.baseline and mod == "perf":
                m = self._perf_baseline()
            elif self.baseline and mod in BASELINE_INPUT_MODULES:
                # 2026-12-13：輸入表已因區間端點重產而改值的模組，基線改讀 tests/calc/baseline_v22_6/<模組>.csv
                m = self._load(mod, REPO, inputs_dir=rel("tests/calc/baseline_v22_6"))
                self._to_baseline(m)
            else:
                m = self._load(mod, REPO)
                if self.baseline:
                    self._to_baseline(m)
            if self.baseline and mod == "training":
                from training_cases import baseline_overrides
                m.compute(baseline_overrides(m, rel("tests/calc/baseline_v22_6")))
            elif self.baseline:
                m.compute(self._shared_baseline(m))
            else:
                m.compute()
            self.models[mod] = m
        return self.models[mod]

    def value(self, target):
        """target：`模組.名稱[維度=鍵,…]`（_interface_map_cells.csv 的 textdb 欄）。"""
        m = re.fullmatch(r"([a-z0-9_]+)\.([A-Za-z0-9_.]+?)(?:\[(.*)\])?", target)
        mod, name, sel = m.group(1), m.group(2), m.group(3) or ""
        coords = dict(x.split("=", 1) for x in sel.split(",") if x)
        if mod == "dims":   # 介面層段：文字表頭 → dims.csv 該鍵的標籤
            if not hasattr(self, "_labels"):
                self._labels = {(r["dim"], r["key"]): r["label_zh"] for r in read_csv(rel("data/dims.csv"))}
            return self._labels[(name, coords["key"])]
        if mod == "gov":    # 治理欄名稱段：Interface 的治理標註欄 → data/names/_interface_gov.csv 的欄位（文字；空白＝空格）
            if not hasattr(self, "_gov"):
                self._gov = {r["ext_name"]: r for r in gov_table().values() if r["ext_name"]}
            return self._gov[coords["name"]][name] or None
        if mod == "rng":    # 段 G3：區間時效旗標等 → 程式檢查的結果（tools/textdb_gov.py；與本快照同一組輸入）
            if not hasattr(self, "_govcheck"):
                from textdb_gov import Gov
                self._govcheck = Gov(tdb=self)
            return self._govcheck.rng_status()[name]
        if mod == "src":
            sh, sid = name.split(".", 1)
            rec = next(r for (s, _), r in self.src.items() if s == sh and r["src_id"] == sid)
            if "col" in coords:
                fld = self.src_cols[(sh, coords["col"])]
            else:
                fld = coords["field"]
            return src_typed(fld, rec[fld])
        md = self.model(mod)
        dims = md.dims_of(name)
        return md.values[name][tuple(coords[d] for d in dims)]


def load_map():
    names = {r["ext_name"]: r for r in read_csv(rel("data/names/_interface_map.csv"))}
    cells = {}
    for r in read_csv(rel("data/names/_interface_map_cells.csv")):
        if r["textdb"]:
            cells[(r["ext_name"], r["cell"])] = r["textdb"]
    return names, cells


# ---------------------------------------------------------------- 快照
def extract(wb, names, optional, tdb, nmap, cmap):
    dn = wb.names
    plan, missing = {}, []
    for n in names:
        if n not in dn:
            if n in optional:
                missing.append(n)
                continue
            raise SystemExit(f'Tokenomics 沒有名稱 {n}（未列為 optional）')
        plan[n] = dn[n]
    ws_f = wb.wf
    ws_v = wb.wv

    gs, gc1, gr1, gc2, _ = dn['IF_HdrGen']
    cs, cc1, cr1, _, _ = dn['IF_HdrCost']
    gen_by_col = {c: ws_v[gs].cell(gr1, c).value for c in range(gc1, gc2 + 1)}
    cost_by_col = {c: ws_v[cs].cell(cr1, c).value for c in range(gc1, gc2 + 1)}
    generations = []
    for c in range(gc1, gc2 + 1):
        g = gen_by_col[c]
        if g not in [x['name'] for x in generations]:
            generations.append({'name': g, 'code': gen_code(g)})

    items = {}
    for n, (sh, c1, r1, c2, r2) in plan.items():
        use_tdb = nmap.get(n, {}).get("producible") == "yes"
        used = []

        def val(s, r, c, _n=n, _use=use_tdb, _used=used):
            key = (_n, f"{s}!{get_column_letter(c)}{r}")
            if _use and key in cmap:
                _used.append(cmap[key].split("[")[0])
                return tdb.value(cmap[key])
            return ws_v[s].cell(r, c).value

        ws = ws_v[sh]
        it = {'sheet': sh, 'ref': (f'{sh}!{get_column_letter(c1)}{r1}' if (c1, r1) == (c2, r2)
                                   else f'{sh}!{get_column_letter(c1)}{r1}:{get_column_letter(c2)}{r2}')}
        if n.startswith('IFC_'):
            row_name = {}
            for m, (msh, _, mr1, _, mr2) in dn.items():
                if m.startswith(('IF_', 'IFW_')) and not m.startswith('IF_Hdr') and msh == sh and mr1 == mr2 and r1 <= mr1 <= r2:
                    row_name.setdefault(mr1, m)
            it['label'] = next((ws.cell(r, c1).value for r in range(r1 - 1, 0, -1)
                                if ws.cell(r, c1).value not in (None, '')), None)
            it['unit'] = None
            it['kind'] = 'by_name'
            it['values'] = {row_name[r]: val(sh, r, c1) for r in sorted(row_name)}
            it['cells'] = {row_name[r]: f'{sh}!{get_column_letter(c1)}{r}' for r in sorted(row_name)}
        elif sh.startswith('SRC_'):
            rec = {k: (val(sh, r1, c) if c not in (2, 6) else ws.cell(r1, c).value) for c, k in SRC_FIELDS.items()}
            if use_tdb:  # 標籤與單位也取 data/src（同一筆紀錄，逐字相同）
                srow = tdb.src[(sh, r1)]
                rec['指標'], rec['單位'] = src_typed("metric", srow["metric"]), src_typed("unit", srow["unit"])
            if rec['狀態'] != 'Active':
                # import_tokenomics 在此報錯；下游 tk_link 直接讀活頁簿、不檢查狀態。照實輸出並警告。
                print(f'警告：{n} 狀態為 {rec["狀態"]!r}（契約只允許 Active；import_tokenomics 會拒收）', file=sys.stderr)
            it['label'] = rec.pop('指標')
            it['unit'] = rec.pop('單位')
            it['kind'] = 'single'
            it['values'] = val(sh, r1, c1)
            it['cell'] = f'{sh}!{get_column_letter(c1)}{r1}'
            it['record'] = rec
        elif sh == 'L1':
            it['label'] = ws.cell(r1, 2).value
            it['unit'] = ws.cell(r1, 7).value
            it['condition'] = ws.cell(r1, 3).value
            it['kind'] = 'single'
            it['values'] = val(sh, r1, c1)
            it['cell'] = f'{sh}!{get_column_letter(c1)}{r1}'
            it['range'] = {'低': val(sh, r1, 5), '高': val(sh, r1, 6), 'def': ws.cell(r1, 8).value,
                           'cells': {'低': f'{sh}!E{r1}', '高': f'{sh}!F{r1}'}}
            ext = {'srcId': ws.cell(r1, 12).value, '外部低': val(sh, r1, 13), '外部高': val(sh, r1, 14)}
            if ext['srcId'] and ext['srcId'] != '—':
                it['external'] = ext
        else:
            lab = ws.cell(r1, 1).value
            it['label'] = re.sub(r'\s*\[(IF|IFW|L1)_[^\]]*\]\s*$', '', str(lab)).strip() if lab is not None else None
            it['unit'] = ws.cell(r1, 2).value
            if r1 == r2 and c1 == c2:
                it['kind'] = 'single'
                it['values'] = val(sh, r1, c1)
                it['cell'] = f'{sh}!{get_column_letter(c1)}{r1}'
            elif r1 == r2 and (c1, c2) == (gc1, gc2) and sh == gs:
                it['kind'] = 'gen_cost'
                v, cells = {}, {}
                for c in range(c1, c2 + 1):
                    g, k = gen_by_col[c], cost_by_col[c]
                    v.setdefault(g, {})[k] = val(sh, r1, c)
                    cells.setdefault(g, {})[k] = f'{sh}!{get_column_letter(c)}{r1}'
                it['values'], it['cells'] = v, cells
            else:
                it['kind'] = 'vector'
                rng = [(r, c) for r in range(r1, r2 + 1) for c in range(c1, c2 + 1)]
                it['values'] = [val(sh, r, c) for r, c in rng]
                it['cells'] = [f'{sh}!{get_column_letter(c)}{r}' for r, c in rng]
        # 2026-12-13 下游切換：附該列 A、B、F、G 欄原文（活頁簿的標籤文字），以及多格名稱依儲存格順序的值，
        # 讓下游 tk_link 改讀本快照時，能照它原本讀活頁簿的規則逐字重現標籤、單位與值的順序
        # 只收文字（含空白）：數字格可能是活頁簿 v22.6 的舊值（例 L1 頁 F 欄＝高值），不可放進標籤欄
        it['rowText'] = {col: v for col, ci in (("A", 1), ("B", 2), ("F", 6), ("G", 7))
                         for v in [ws.cell(r1, ci).value] if not isinstance(v, (int, float)) or isinstance(v, bool)}
        if (c1, r1) != (c2, r2):
            fl = [(r, c) for r in range(r1, r2 + 1) for c in range(c1, c2 + 1)]
            it['flat'] = [val(sh, r, c) for r, c in fl]
            it['flatCells'] = [f'{sh}!{get_column_letter(c)}{r}' for r, c in fl]
        if n.startswith('RNG_') and n != 'RNG_StaleFlag':
            # 單位：取所屬名稱的單位（例 IF_AllocQ1 為 %、IF_AllocRDGW 為 GW·年）；原本寫成「下限 Lo／上限 Hi」
            base = n[4:].rsplit('_', 1)[0]
            if base in dn:
                bsh, _, br1, _, _ = dn[base]
                it['label'] = f"{ws.cell(r1, 1).value} {ws.cell(r1, 2).value or ''}".strip()
                it['unit'] = ws_v[bsh].cell(br1, 2).value
        if use_tdb and not used:
            raise SystemExit(f'{n}：對照表標為可由文字資料庫產生，但沒有任何格取到文字資料庫的值')
        it['valueSource'] = ("textdb:" + ";".join(dict.fromkeys(used))) if use_tdb else XLSX_TAG
        items[n] = it
    for n in missing:
        print(f'警告：Tokenomics 尚無名稱 {n}（optional），快照記為 missing', file=sys.stderr)
        items[n] = {'missing': True, 'valueSource': XLSX_TAG}
    return {n: items[n] for n in names}, generations


TABLES_CFG = "data/names/_snapshot_tables.csv"


def load_cellmaps():
    """tests/calc/*cellmap*.csv：活頁簿格 → 文字資料庫名稱（status ok／data 才算有對應）。"""
    import glob
    out = {}
    for path in sorted(glob.glob(rel("tests/calc/*cellmap*.csv"))):
        for r in read_csv(path):
            st = r.get("status") or r.get("kind")      # 1f 的欄名是 kind（data＝輸入格）
            if st in ("ok", "data") and r.get("module") and r.get("name"):
                sel = ",".join(x for x in (r.get("coords") or "").split(";") if x)
                out.setdefault((r["sheet"], r["cell"]), f'{r["module"]}.{r["name"]}' + (f"[{sel}]" if sel else ""))
    return out


def extract_tables(wb, tdb):
    """下游以列標籤讀的表（非具名；_snapshot_tables.csv）：A、B 欄全部文字、宣告的表頭列、宣告標籤所在列的全部格。
    數字格：有 cellmap 對應的取文字資料庫值；沒有對應的照活頁簿（記在 xlsxNumeric，給下游與測試看得見）。"""
    cmap = load_cellmaps()
    out = {}
    for cfg in read_csv(rel(TABLES_CFG)):
        sh = cfg["sheet"]
        ws = wb.wv[sh]
        t = out.setdefault(sh, {"max_row": ws.max_row, "max_column": ws.max_column, "cells": {}, "source": {}, "xlsxNumeric": [],
                                "consumers": []})
        t["consumers"].append(cfg["consumer"])
        for dn_ in (x for x in cfg.get("defined_names", "").split("|") if x):
            t.setdefault("definedNames", {})[dn_] = wb.wv.defined_names[dn_].attr_text
        labels = set(x for x in cfg["row_labels"].split("|") if x)
        rows = set(int(x) for x in cfg["header_rows"].split("|") if x)
        for r in range(1, ws.max_row + 1):
            for c in (1, 2):
                v = ws.cell(r, c).value
                if v is not None:
                    t["cells"][f"{get_column_letter(c)}{r}"] = v
            if str(ws.cell(r, 1).value).strip() in labels:
                rows.add(r)
        for r in sorted(rows):
            for c in range(1, ws.max_column + 1):
                a = f"{get_column_letter(c)}{r}"
                v = ws.cell(r, c).value
                key = (sh, a)
                if key in cmap:
                    v = tdb.value(cmap[key])
                    t["source"][a] = "textdb:" + cmap[key]
                elif isinstance(v, (int, float)) and not isinstance(v, bool):
                    t["xlsxNumeric"].append(a)
                if v is not None:
                    t["cells"][a] = v
    for t in out.values():
        t["consumers"] = sorted(set(t["consumers"]))
    return out


def git_head():
    try:
        return subprocess.run(['git', '-C', REPO, 'rev-parse', 'HEAD'], capture_output=True, text=True,
                              check=True).stdout.strip()
    except Exception:
        return None


TEXT_OVERRIDES = "data/names/_snapshot_text_overrides.csv"


def apply_text_overrides(items):
    """現行快照的標籤／條件文字更正（2026-12-26）：文字取自凍結的 v22.6 活頁簿，改值或改算式後文字可能不成立。
    原文不符即中止，避免更正套到別的文字上；基線快照不套用（要與活頁簿逐字相同）。"""
    for r in read_csv(rel(TEXT_OVERRIDES)):
        it = items.get(r["ext_name"])
        if it is None:
            continue
        if it[r["field"]] != r["old"]:
            raise SystemExit(f'文字更正表 {r["ext_name"]}.{r["field"]} 的原文與活頁簿不符：{it[r["field"]]!r}')
        it[r["field"]] = r["new"]


def build_snapshot(names=None, optional=(), baseline=False, xlsx=None, publish_tables=False):
    cur = open(rel("model/CURRENT"), encoding="utf-8").read().strip()
    xlsx = xlsx or rel(f"model/{cur}")
    if names is None:
        req, opt = read_names(rel("data/names/_downstream_names.txt"))
        names, optional = req + opt, set(opt)
    wb = Workbook(xlsx)
    nmap, cmap = load_map()
    tdb = TextDB(baseline)
    items, gens = extract(wb, names, set(optional), tdb, nmap, cmap)
    if not baseline:
        apply_text_overrides(items)
    fname = os.path.basename(xlsx)
    m = re.search(r'_v(\d+\.\d+)\.xlsx$', fname)
    counts = {}
    for it in items.values():
        k = it['valueSource'].split(':')[0]
        counts[k] = counts.get(k, 0) + 1
    snap = {'source': {'file': fname, 'current': cur, 'version': 'v' + m.group(1) if m else None,
                       'commit': git_head(), 'extractedAt': datetime.date.today().isoformat(),
                       'repo': 'YinchenChang/Tokenomics', 'recalculated': False,
                       'optional': [n for n in names if n in optional], 'generations': gens, 'note': NOTE},
            'items': items,
            'tables': extract_tables(wb, tdb) if publish_tables else {},
            'textdb': {'generator': 'Tokenomics tools/textdb_snapshot.py（文字資料庫 段 2B）',
                       'mode': 'baseline' if baseline else 'live',
                       'map': 'data/names/_interface_map.csv',
                       'valueSourceCounts': counts}}
    return snap


PUBLISH_LIVE = "data/results/names_snapshot.json"
PUBLISH_BASE = "data/results/names_snapshot_v22_6.json"


def write_snapshot(snap, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(snap, f, ensure_ascii=False, indent=1)
        f.write('\n')


def write_coverage(snap, path):
    nmap, _ = load_map()
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["ext_name", "value_source", "class", "textdb_cells", "blocking_sheets"])
        for n, it in snap["items"].items():
            r = nmap.get(n, {})
            w.writerow([n, it["valueSource"], r.get("class", ""), r.get("textdb_cells", ""), r.get("blocking_sheets", "")])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', help='輸出路徑；與 --publish 擇一')
    ap.add_argument('--publish', action='store_true',
                    help=f'寫出下游讀的兩份快照：{PUBLISH_LIVE}（現行）與 {PUBLISH_BASE}（v22.6 基線）')
    ap.add_argument('--names')
    ap.add_argument('--optional', help='逗號分隔')
    ap.add_argument('--baseline', action='store_true')
    ap.add_argument('--coverage', help='另寫覆蓋報告 CSV（例 data/results/_snapshot_coverage.csv）')
    a = ap.parse_args(argv)
    if a.publish:
        for path, bl in ((PUBLISH_LIVE, False), (PUBLISH_BASE, True)):
            snap = build_snapshot(None, set(), bl, publish_tables=True)
            write_snapshot(snap, rel(path))
            print(f"快照：{path}（{len(snap['items'])} 個名稱；模式 {snap['textdb']['mode']}）")
        return 0
    if not a.out:
        ap.error('需要 --out 或 --publish')
    names, optional = None, set()
    if a.names:
        req, opt = read_names(a.names)
        names, optional = req + opt, set(opt)
    if a.optional:
        extra = [x.strip() for x in a.optional.split(',') if x.strip()]
        names = (names or read_names(rel("data/names/_downstream_names.txt"))[0])
        names += [x for x in extra if x not in names]
        optional |= set(extra)
    snap = build_snapshot(names, optional, a.baseline)
    write_snapshot(snap, a.out)
    if a.coverage:
        write_coverage(snap, a.coverage)
    print(f"快照：{a.out}（{snap['source']['file']}；{len(snap['items'])} 個名稱；模式 {snap['textdb']['mode']}；"
          f"取值來源 {snap['textdb']['valueSourceCounts']}）")
    return 0


if __name__ == '__main__':
    sys.exit(main())
